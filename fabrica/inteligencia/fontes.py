"""Fontes públicas da varredura: um adaptador por fonte.

Cada fonte declara com honestidade a situação MEDIDA na prova de acesso de 11/12/2026:
- `funciona`: respondeu sem login nem chave, desta máquina, hoje;
- `precisa_de_chave`: só responde com chave/conta (tarefa do dono; nada é pago);
- `pago`: ferramenta paga (só registro; nada é assinado);
- `barrado`: recusou o acesso sem login (captcha, desafio de robô, dado montado por
  JavaScript com assinatura). Não tentamos contornar.

Os leitores (`ler_*`) são funções puras: recebem o texto da resposta e devolvem itens. Assim os
testes usam respostas gravadas, sem internet.
"""

from __future__ import annotations

import html
import json
import re
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, quote_plus

import httpx

from fabrica.inteligencia.nichos import sem_acento
from fabrica.inteligencia.rede import Barrado, PrecisaDeChave, Rede

PROVA_DE_ACESSO_EM = "2026-12-11"

FUNCIONA = "funciona"
PRECISA_DE_CHAVE = "precisa_de_chave"
PAGO = "pago"
BARRADO = "barrado"
INSTAVEL = "instavel"  # respondeu às vezes; não roda sozinha (só quando pedida pelo nome)
SITUACOES = (FUNCIONA, PRECISA_DE_CHAVE, PAGO, BARRADO, INSTAVEL)

PUBLICADO = "publicado pela fonte"
ESTIMADO = "estimado pela fonte"


@dataclass
class Item:
    tipo: str  # produto | busca | video
    id_externo: str
    titulo: str
    link: str = ""
    categoria: str = ""
    autor: str = ""
    miniatura_url: str = ""
    publicado_em: datetime | None = None
    posicao: int | None = None
    visualizacoes: int | None = None
    curtidas: int | None = None
    comentarios: int | None = None
    compartilhamentos: int | None = None
    avaliacoes: int | None = None
    nota: float | None = None
    preco: float | None = None
    moeda: str = ""
    valor: float | None = None
    valor_rotulo: str = ""
    vendas_estimadas: float | None = None
    evidencia: str = PUBLICADO
    grupo: str = ""  # perfil ou consulta: base da "vezes a mediana"
    duracao: float | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class Contexto:
    """O que a fonte precisa saber numa varredura."""

    rede: Rede
    perfis: list[dict[str, str]] = field(default_factory=list)  # {endereco, plataforma, pais}
    consultas: dict[str, list[str]] = field(default_factory=dict)  # país -> buscas
    limite_por_lista: int = 30
    avisos: list[str] = field(default_factory=list)
    # endereço do perfil -> "" (respondeu) ou o motivo da falha; a varredura anota no perfil
    resultado_perfis: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Fonte:
    id: str
    nome: str
    paises: tuple[str, ...]
    tipo: str
    situacao: str
    entrega: str
    custo: str
    limite: str
    prova: str  # o que a prova de acesso de hoje mostrou
    coletar: Callable[[Contexto, str], list[Item]] | None = None
    endereco: str = ""
    chaves: tuple[str, ...] = ()  # nomes das variáveis do .env (nunca o valor)


def segredo(nome: str) -> str | None:
    """Valor de uma variável do .env (ou do ambiente) que a configuração geral não conhece.
    Nunca é impresso nem gravado; os testes não leem o .env de verdade."""
    import os

    from fabrica.config import Settings

    valor = os.environ.get(nome)
    if valor is None:
        arquivo = Settings.model_config.get("env_file")
        if arquivo:
            try:
                from dotenv import dotenv_values

                valor = dotenv_values(arquivo).get(nome)
            except Exception:  # noqa: BLE001 - .env ilegível = sem chave
                valor = None
    return (valor or "").strip() or None


def tem_chaves(fonte: Fonte) -> bool:
    return bool(fonte.chaves) and all(segredo(n) for n in fonte.chaves)


# ---------------------------------------------------------------- números


def numero(texto: Any) -> float | None:
    """'1.234' (pt) / '1,234' (en) / '4,8' / '200+' / '2 mil+' / '10K+' / '1.5M' -> número."""
    if texto is None:
        return None
    if isinstance(texto, int | float) and not isinstance(texto, bool):
        return float(texto)
    t = sem_acento(str(texto)).strip().replace("+", "").replace("\xa0", " ")
    mult = 1.0
    for sufixo, m in (("mil", 1e3), ("mi", 1e6), ("k", 1e3), ("m", 1e6), ("b", 1e9)):
        if re.search(rf"\d\s*{sufixo}\b", t):
            mult = m
            t = re.sub(rf"\s*{sufixo}\b.*", "", t)
            break
    achado = re.search(r"\d[\d.,]*", t)
    if not achado:
        return None
    bruto = achado.group(0).rstrip(".,")
    if "," in bruto and "." in bruto:
        # o separador que aparece por último é o decimal
        if bruto.rfind(",") > bruto.rfind("."):
            bruto = bruto.replace(".", "").replace(",", ".")
        else:
            bruto = bruto.replace(",", "")
    elif "," in bruto:
        partes = bruto.split(",")
        bruto = (
            bruto.replace(",", "")
            if len(partes[-1]) == 3 and mult == 1
            else bruto.replace(",", ".")
        )
    elif "." in bruto:
        partes = bruto.split(".")
        if len(partes) > 2 or (len(partes[-1]) == 3 and mult == 1):
            bruto = bruto.replace(".", "")
    try:
        return round(float(bruto) * mult, 4)
    except ValueError:
        return None


def inteiro(texto: Any) -> int | None:
    valor = numero(texto)
    return None if valor is None else int(round(valor))


# ---------------------------------------------------------------- Google Trends (RSS)

GTRENDS_URL = "https://trends.google.com/trending/rss?geo={pais}"
_HT = "{https://trends.google.com/trending/rss}"


def ler_google_trends(texto: str, pais: str) -> list[Item]:
    raiz = ET.fromstring(texto.encode("utf-8") if isinstance(texto, str) else texto)
    itens: list[Item] = []
    for i, el in enumerate(raiz.iter("item")):
        titulo = (el.findtext("title") or "").strip()
        if not titulo:
            continue
        trafego = el.findtext(f"{_HT}approx_traffic") or ""
        data = el.findtext("pubDate")
        try:
            publicado = parsedate_to_datetime(data).astimezone(UTC) if data else None
        except (TypeError, ValueError):
            publicado = None
        noticias = [
            {"titulo": (n.findtext(f"{_HT}news_item_title") or "").strip(),
             "fonte": (n.findtext(f"{_HT}news_item_source") or "").strip(),
             "link": (n.findtext(f"{_HT}news_item_url") or "").strip()}
            for n in el.findall(f"{_HT}news_item")
        ][:3]  # fmt: skip
        itens.append(Item(
            tipo="busca",
            id_externo=sem_acento(titulo),
            titulo=titulo,
            link=f"https://trends.google.com/trends/explore?geo={pais}&date=now%207-d&q="
                 + quote_plus(titulo),
            categoria="buscas em alta no Google (dia)",
            miniatura_url=(el.findtext(f"{_HT}picture") or "").strip(),
            publicado_em=publicado,
            posicao=i + 1,
            valor=numero(trafego),
            valor_rotulo=f"buscas no Google (faixa aproximada: {trafego.strip() or '?'})",
            extra={"trafego_texto": trafego.strip(), "noticias": noticias},
        ))  # fmt: skip
    return itens


def _coletar_google_trends(ctx: Contexto, pais: str) -> list[Item]:
    r = ctx.rede.obter(GTRENDS_URL.format(pais=pais))
    return ler_google_trends(r.texto, pais)


# ---------------------------------------------------------------- Mercado Livre Tendências

ML_TENDENCIAS_URL = "https://tendencias.mercadolivre.com.br/"
ML_LISTAS = {
    "increasedSearchGrowthTrends": (
        "buscas que mais cresceram (Mercado Livre)",
        "índice de crescimento de busca do ML (unidade não documentada)",
    ),
    "higherRevenueTrends": (
        "buscas que mais faturam (Mercado Livre)",
        "índice de faturamento do ML (unidade não documentada)",
    ),
    "shortTailTrends": (
        "buscas mais procuradas (Mercado Livre)",
        "índice de volume de busca do ML (unidade não documentada)",
    ),
    "featuredTrends": ("buscas em destaque (Mercado Livre)", "índice do ML"),
}


def _json_balanceado(texto: str, inicio: int) -> Any:
    j = texto.find("{", inicio)
    if j < 0:
        raise ValueError("sem objeto JSON")
    profundidade, dentro, escapado = 0, False, False
    for k in range(j, len(texto)):
        c = texto[k]
        if dentro:
            if escapado:
                escapado = False
            elif c == "\\":
                escapado = True
            elif c == '"':
                dentro = False
            continue
        if c == '"':
            dentro = True
        elif c == "{":
            profundidade += 1
        elif c == "}":
            profundidade -= 1
            if profundidade == 0:
                return json.loads(texto[j : k + 1])
    raise ValueError("objeto JSON incompleto")


def ler_mercadolivre(texto: str) -> list[Item]:
    inicio = texto.find('"pageProps"')
    if inicio < 0:
        raise Barrado("a página de tendências do Mercado Livre mudou (sem 'pageProps')")
    props = _json_balanceado(texto, inicio)
    itens: list[Item] = []
    for chave, (categoria, rotulo) in ML_LISTAS.items():
        for i, t in enumerate((props.get(chave) or {}).get("trends") or []):
            palavra = str(t.get("keyword") or "").strip()
            if not palavra:
                continue
            imagens = t.get("images") or []
            itens.append(Item(
                tipo="busca",
                id_externo=f"{chave}:{sem_acento(palavra)}",
                titulo=palavra,
                link=str(t.get("url") or ""),
                categoria=categoria,
                miniatura_url=str(imagens[0]) if imagens else "",
                posicao=i + 1,
                valor=numero(t.get("filter_result")),
                valor_rotulo=rotulo,
                extra={"lista": chave, "categoria_ml": t.get("previous_category_id"),
                       "origem_palavra": t.get("keyword_source")},
            ))  # fmt: skip
    return itens


def _coletar_mercadolivre(ctx: Contexto, pais: str) -> list[Item]:
    return ler_mercadolivre(ctx.rede.obter(ML_TENDENCIAS_URL).texto)


# ---------------------------------------------------------------- Amazon: mais vendidos

AMAZON = {
    "BR": ("https://www.amazon.com.br", "R$", {
        "kitchen": "Cozinha", "home": "Casa", "beauty": "Beleza",
        "hpc": "Saúde e Cuidados Pessoais", "fashion": "Moda", "sports": "Esportes",
        "pet-products": "Pet Shop", "electronics": "Eletrônicos",
    }),
    "US": ("https://www.amazon.com", "US$", {
        "kitchen": "Kitchen", "home-garden": "Home", "beauty": "Beauty",
        "hpc": "Health & Household", "fashion": "Fashion", "sporting-goods": "Sports",
        "pet-supplies": "Pet Supplies", "electronics": "Electronics",
    }),
}  # fmt: skip


def _texto_limpo(trecho: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", trecho))).strip()


def ler_amazon(texto: str, pais: str, categoria: str) -> list[Item]:
    base, moeda, _ = AMAZON[pais]
    blocos = re.split(r'<div data-asin="', texto)[1:]
    itens: list[Item] = []
    vistos: set[str] = set()
    for bloco in blocos:
        asin = bloco.split('"', 1)[0]
        if not re.fullmatch(r"[A-Z0-9]{10}", asin) or asin in vistos:
            continue
        vistos.add(asin)
        pos = re.search(r'zg-bdg-text">#(\d+)<', bloco)
        titulo = re.search(r'line-clamp[^"]*">(.*?)</div>', bloco, re.S)
        alt = re.search(r'<img alt="([^"]*)"', bloco)
        nome = (
            _texto_limpo(titulo.group(1)) if titulo else html.unescape(alt.group(1) if alt else "")
        )
        imagem = re.search(r'<img[^>]+src="(https://[^"]+)"', bloco)
        nota = re.search(r'a-icon-alt">([\d.,]+) (?:de|out of) 5', bloco)
        avaliacoes = re.search(r'aria-label="[\d.,]+ (?:de|out of) 5[^,"]*, ([\d.,]+) ', bloco)
        preco = re.search(r'p13n-sc-price[^"]*">([^<]+)<', bloco)
        itens.append(Item(
            tipo="produto",
            id_externo=asin,
            titulo=nome or asin,
            link=f"{base}/dp/{asin}",
            categoria=f"Amazon mais vendidos: {categoria}",
            miniatura_url=imagem.group(1) if imagem else "",
            posicao=int(pos.group(1)) if pos else len(itens) + 1,
            avaliacoes=inteiro(avaliacoes.group(1)) if avaliacoes else None,
            nota=numero(nota.group(1)) if nota else None,
            preco=numero(preco.group(1)) if preco else None,
            moeda=moeda,
            valor_rotulo="posição no ranking de mais vendidos da Amazon (atualiza de hora em hora)",
        ))  # fmt: skip
    return itens


def _coletar_amazon(ctx: Contexto, pais: str) -> list[Item]:
    base, _, categorias = AMAZON[pais]
    itens: list[Item] = []
    falhas: list[str] = []
    for slug, nome in categorias.items():
        try:
            r = ctx.rede.obter(
                f"{base}/gp/bestsellers/{slug}",
                idioma="pt-BR,pt;q=0.9" if pais == "BR" else "en-US,en;q=0.9",
            )
        except Barrado as exc:
            falhas.append(f"{nome}: {exc}")
            if "verificação" in str(exc) or "limite" in str(exc):
                break  # barrado de verdade: para a fonte
            continue
        achados = ler_amazon(r.texto, pais, nome)
        if not achados:
            falhas.append(f"{nome}: página sem lista (formato mudou?)")
        itens.extend(achados)
    if falhas:
        ctx.avisos.extend(f"amazon-{pais.lower()} {f}" for f in falhas)
    if not itens and falhas:
        raise Barrado("; ".join(falhas[:3]))
    return itens


# ---------------------------------------------------------------- vídeos (yt-dlp pelo catálogo)


def _listar_pelo_catalogo(
    endereco: str, plataforma: str, limite: int, detalhar: bool = False
) -> dict[str, Any]:
    """Lista de vídeos pelo coletor do catálogo (`collect.list`, hoje o yt-dlp), sem baixar
    nada. Rasa por padrão; `detalhar` abre vídeo por vídeo (um pedido cada, com pausa), o que
    só se usa na aba Shorts do YouTube, que vem sem visualizações na lista rasa. Os testes
    trocam esta função."""
    from fabrica import catalog
    from fabrica.providers import get_provider
    from fabrica.providers.base import Cap, RunContext

    entrada = catalog.choose(Cap.COLLECT_LIST)
    provedor = get_provider(entrada.provider)
    with tempfile.TemporaryDirectory(prefix="intel_") as pasta:
        ctx = RunContext(
            capability=Cap.COLLECT_LIST,
            params={"endereco": endereco, "plataforma": plataforma, "limite": limite,
                    "detalhar": detalhar, "pausa_s": 2.0},
            inputs={}, workdir=Path(pasta), entry=entrada.raw,
        )  # fmt: skip
        resultado = provedor.run(ctx)
        return json.loads(resultado.outputs["lista"].read_text(encoding="utf-8"))


# yt-dlp só tem tempo limite por conexão (30 s): um perfil travado (muitas páginas, rede lenta)
# podia segurar a varredura inteira. Este é o tempo TOTAL máximo por perfil ou busca.
TEMPO_MAXIMO_POR_PERFIL_S = 240.0


class TempoEsgotado(RuntimeError):
    """A leitura de um perfil passou do tempo total máximo."""


def _com_tempo_maximo(funcao: Callable[..., Any], *args: Any, limite_s: float) -> Any:
    """Roda ``funcao`` num fio à parte e desiste depois de ``limite_s`` segundos. O fio que
    passou do tempo é abandonado (o resultado dele é descartado)."""
    resultado: dict[str, Any] = {}

    def alvo() -> None:
        try:
            resultado["ok"] = funcao(*args)
        except BaseException as exc:  # noqa: BLE001 - devolvido a quem chamou
            resultado["erro"] = exc

    fio = threading.Thread(target=alvo, daemon=True, name="inteligencia-perfil")
    fio.start()
    fio.join(limite_s)
    if fio.is_alive():
        raise TempoEsgotado(f"a leitura passou de {limite_s:.0f} s sem terminar e foi pulada "
                            "(tenta de novo na próxima varredura)")  # fmt: skip
    if "erro" in resultado:
        raise resultado["erro"]
    return resultado["ok"]


def _data_iso(valor: Any) -> datetime | None:
    if not valor:
        return None
    try:
        data = datetime.fromisoformat(str(valor))
    except ValueError:
        return None
    return data.replace(tzinfo=UTC) if data.tzinfo is None else data.astimezone(UTC)


def _miniatura(plataforma: str, id_externo: str) -> str:
    if plataforma == "youtube" and id_externo:
        return f"https://i.ytimg.com/vi/{id_externo}/hqdefault.jpg"
    return ""


def ler_lista_de_videos(dados: dict[str, Any], plataforma: str, grupo: str,
                        categoria: str) -> list[Item]:  # fmt: skip
    itens: list[Item] = []
    autor_perfil = str((dados.get("perfil") or {}).get("nome") or "")
    for i, v in enumerate(dados.get("videos") or []):
        vid = str(v.get("id_externo") or "")
        if not vid:
            continue
        itens.append(Item(
            tipo="video",
            id_externo=f"{plataforma}:{vid}",
            titulo=str(v.get("titulo") or ""),
            link=str(v.get("endereco") or ""),
            categoria=categoria,
            autor=str(v.get("autor") or autor_perfil),
            miniatura_url=_miniatura(plataforma, vid),
            publicado_em=_data_iso(v.get("publicado_em")),
            posicao=i + 1,
            visualizacoes=v.get("visualizacoes"),
            curtidas=v.get("curtidas"),
            comentarios=v.get("comentarios"),
            duracao=v.get("duracao"),
            grupo=grupo,
            extra={"plataforma": plataforma,
                   "seguidores_do_perfil": (dados.get("perfil") or {}).get("seguidores")},
        ))  # fmt: skip
    return itens


LIMITE_SHORTS_POR_CANAL = 8


def aba_shorts(endereco: str) -> str:
    """https://www.youtube.com/@canal (ou /videos) -> https://www.youtube.com/@canal/shorts"""
    base = endereco.rstrip("/")
    for fim in ("/videos", "/shorts", "/featured", "/streams"):
        if base.endswith(fim):
            base = base[: -len(fim)]
    return base + "/shorts"


def _coletar_perfis(ctx: Contexto, pais: str) -> list[Item]:
    itens: list[Item] = []
    perfis = [p for p in ctx.perfis if p.get("pais", "BR") == pais]
    if not perfis:
        ctx.avisos.append(
            f"perfis-{pais.lower()}: nenhum perfil acompanhado neste país. Cadastre com "
            "`fabrica inteligencia perfil <endereço>` ou na Mineração de um projeto."
        )
        return []
    falhas = 0
    for perfil in perfis:
        endereco, detalhar, limite = perfil["endereco"], False, ctx.limite_por_lista
        if perfil["plataforma"] == "youtube":
            # Aba Shorts do canal; a lista rasa vem sem visualizações, então abre cada vídeo
            # (poucos por canal, com pausa).
            endereco = aba_shorts(endereco)
            detalhar, limite = True, LIMITE_SHORTS_POR_CANAL
        try:
            if itens or falhas:
                time.sleep(ctx.rede.pausa_s)
            dados = _com_tempo_maximo(_listar_pelo_catalogo, endereco, perfil["plataforma"],
                                      limite, detalhar, limite_s=TEMPO_MAXIMO_POR_PERFIL_S)
        except Exception as exc:  # noqa: BLE001 - um perfil ruim não derruba os outros
            falhas += 1
            ctx.avisos.append(f"perfil {perfil['endereco']}: {str(exc)[:200]}")
            ctx.resultado_perfis[perfil["endereco"]] = str(exc)[:300] or "falhou"
            continue
        novos = ler_lista_de_videos(
            dados, perfil["plataforma"], perfil["endereco"],
            f"vídeos de perfil acompanhado ({perfil['plataforma']})",
        )  # fmt: skip
        ctx.resultado_perfis[perfil["endereco"]] = "" if novos else "nenhum vídeo listado"
        itens.extend(novos)
    if not itens and falhas:
        raise Barrado(f"nenhum dos {falhas} perfis respondeu")
    return itens


def _consultas_padrao() -> dict[str, list[str]]:
    from fabrica.inteligencia.nichos import BUSCAS_POR_NICHO

    base = {
        "BR": [
            "achadinhos casa e cozinha",
            "achadinhos shopee utilidades",
            "produto viral tiktok shop",
            "achadinhos beleza maquiagem",
        ],
        "US": [
            "tiktok made me buy it",
            "amazon kitchen finds",
            "tiktok shop finds",
        ],
    }
    # moda praia, fitness, plus size, pet e bebê (nichos que o dono quer poder escolher)
    for por_pais in BUSCAS_POR_NICHO.values():
        for pais, termos in por_pais.items():
            for termo in termos:
                if termo not in base.setdefault(pais, []):
                    base[pais].append(termo)
    return base


CONSULTAS_PADRAO = _consultas_padrao()


def _coletar_youtube_busca(ctx: Contexto, pais: str) -> list[Item]:
    consultas = ctx.consultas.get(pais) or CONSULTAS_PADRAO.get(pais, [])
    itens: list[Item] = []
    for i, consulta in enumerate(consultas):
        if i:
            time.sleep(ctx.rede.pausa_s)
        # O filtro "menos de 4 minutos" do YouTube devolveu só 1 vídeo na lista rasa (os Shorts
        # vêm numa prateleira que o yt-dlp não lê): busca normal, e o ranking pune vídeo longo.
        endereco = "https://www.youtube.com/results?search_query=" + quote(consulta)
        try:
            dados = _com_tempo_maximo(_listar_pelo_catalogo, endereco, "youtube",
                                      ctx.limite_por_lista, limite_s=TEMPO_MAXIMO_POR_PERFIL_S)
        except Exception as exc:  # noqa: BLE001
            ctx.avisos.append(f"busca no YouTube '{consulta}': {str(exc)[:200]}")
            continue
        itens.extend(ler_lista_de_videos(dados, "youtube", f"busca: {consulta}",
                                         f"busca no YouTube: {consulta}"))  # fmt: skip
    if not itens:
        raise Barrado("nenhuma busca do YouTube respondeu")
    return itens


# ---------------------------------------------------------------- Cruvalytics (TikTok Shop)

CRUVA_URL = "https://www.cruvalytics.com/top/{tipo}/{pais}"
CRUVA_PAISES = {"BR": "br", "US": "us", "GB": "uk", "MX": "mx"}
CRUVA_MOEDA = {"BR": "R$", "US": "US$", "GB": "£", "MX": "MX$"}


def _celulas(linha: str) -> list[str]:
    return [_texto_limpo(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", linha, re.S)]


def _janela_cruva(texto: str) -> str:
    m = re.search(r"last 30 days ending (\d{4}-\d{2}-\d{2})", texto)
    return m.group(1) if m else ""


def ler_cruvalytics_produtos(texto: str, pais: str) -> list[Item]:
    """Top 10 produtos do TikTok Shop no país (receita dos últimos 30 dias, ESTIMADA)."""
    fim = _janela_cruva(texto)
    itens: list[Item] = []
    for linha in re.findall(r"<tr[^>]*>(.*?)</tr>", texto, re.S):
        cel = _celulas(linha)
        if len(cel) < 7 or not cel[0].isdigit():
            continue
        pid = re.search(r"products%2F(\d+)", linha)
        nome = re.search(r'<img[^>]+alt="([^"]*)"', linha)
        loja = re.search(r'text-ink-4">([^<]*)<', linha)
        imagem = re.search(r'<img[^>]+src="(https://[^"]+)"', linha)
        titulo = html.unescape(nome.group(1)) if nome else cel[1]
        itens.append(Item(
            tipo="produto",
            id_externo=pid.group(1) if pid else sem_acento(titulo)[:80],
            titulo=titulo,
            link=CRUVA_URL.format(tipo="products", pais=CRUVA_PAISES[pais]),
            categoria="TikTok Shop: produtos que mais faturaram (30 dias)",
            autor=html.unescape(loja.group(1)).strip() if loja else "",
            miniatura_url=imagem.group(1) if imagem else "",
            posicao=int(cel[0]),
            preco=numero(cel[3]),
            moeda=CRUVA_MOEDA[pais],
            valor=numero(cel[2]),
            valor_rotulo=f"receita no TikTok Shop em 30 dias até {fim} (estimada pela Cruvalytics)",
            vendas_estimadas=numero(cel[4]),
            evidencia=ESTIMADO,
            extra={"videos": inteiro(cel[5]), "criadores": inteiro(cel[6]), "janela_fim": fim,
                   "fonte_dos_numeros": "Cruvalytics (estimativa de terceiros)"},
        ))  # fmt: skip
    return itens


def ler_cruvalytics_criadores(texto: str, pais: str) -> list[Item]:
    """Top 10 criadores (afiliados) do TikTok Shop no país por receita em 30 dias."""
    fim = _janela_cruva(texto)
    itens: list[Item] = []
    for linha in re.findall(r"<tr[^>]*>(.*?)</tr>", texto, re.S):
        cel = _celulas(linha)
        if len(cel) < 6 or not cel[0].isdigit():
            continue
        arroba = re.search(r"@([A-Za-z0-9_.]{2,40})", cel[1])
        if not arroba:
            continue
        handle = arroba.group(1).rstrip(".")
        nome = cel[1].replace("@" + handle, "").strip()
        itens.append(Item(
            tipo="criador",
            id_externo=handle.lower(),
            titulo=f"@{handle}" + (f" ({nome})" if nome else ""),
            link=f"https://www.tiktok.com/@{handle}",
            categoria="TikTok Shop: criadores que mais faturaram (30 dias)",
            autor=f"@{handle}",
            posicao=int(cel[0]),
            valor=numero(cel[2]),
            moeda=CRUVA_MOEDA[pais],
            valor_rotulo=f"receita gerada no TikTok Shop em 30 dias até {fim} "
                         "(estimada pela Cruvalytics)",
            vendas_estimadas=numero(cel[3]),
            evidencia=ESTIMADO,
            extra={"seguidores": inteiro(cel[4]), "media_visualizacoes": inteiro(cel[5]),
                   "janela_fim": fim},
        ))  # fmt: skip
    return itens


def _coletar_cruvalytics(ctx: Contexto, pais: str) -> list[Item]:
    codigo = CRUVA_PAISES[pais]
    produtos = ler_cruvalytics_produtos(
        ctx.rede.obter(CRUVA_URL.format(tipo="products", pais=codigo), idioma="en").texto, pais)
    criadores = ler_cruvalytics_criadores(
        ctx.rede.obter(CRUVA_URL.format(tipo="creators", pais=codigo), idioma="en").texto, pais)
    if not produtos and not criadores:
        raise Barrado("a página da Cruvalytics mudou de formato (nenhuma linha lida)")
    return produtos + criadores


# ---------------------------------------------------------------- fontes com chave do dono
# Prontas para quando o dono criar a conta. Sem a chave no .env elas não rodam (e dizem qual
# variável falta). O formato das respostas segue a documentação pública lida em 11/12/2026.

ECHOTIK_CHAVES = ("ECHOTIK_USUARIO", "ECHOTIK_SENHA")


def _sem_chave(fonte_id: str, nomes: tuple[str, ...]) -> PrecisaDeChave:
    return PrecisaDeChave(
        f"{fonte_id}: falta {' e '.join(nomes)} no .env. Crie a conta (tarefa do dono) e cole "
        "a chave no .env; nada é cobrado por esta fonte."
    )


def _json_ou_erro(resposta: httpx.Response, fonte_id: str) -> Any:
    if resposta.status_code in (401, 403):
        raise PrecisaDeChave(f"{fonte_id}: a chave foi recusada (HTTP {resposta.status_code}); "
                             "confira o .env")  # fmt: skip
    if resposta.status_code == 429:
        raise Barrado(f"{fonte_id}: limite de pedidos da conta atingido (HTTP 429)")
    if resposta.status_code >= 400:
        raise Barrado(f"{fonte_id}: erro HTTP {resposta.status_code}")
    return resposta.json()


# ---------------------------------------------------------------- EchoTik (TikTok Shop)
# Formato conferido com chamadas reais em 12/12/2026 (respostas cruas guardadas em
# dados/insumos/echotik/2026-12-12/). O que a resposta real mostrou:
# - BR existe e vem com dados (produtos, vídeos e criadores);
# - preço médio (spu_avg_price), mínimo/máximo e GMV vêm em DÓLAR, também no Brasil; o preço em
#   reais de cada variação está em `skus` (real_price.sale_price_decimal);
# - `cover_url` (servidor da EchoTik) não abre direto; `original_cover_url` (servidor de imagem
#   do TikTok) abre: é dali que saem as fotos do produto;
# - nos rankings, o número do período vem em total_*_cnt e o acumulado em total_*_history_cnt;
# - capa de vídeo só abre pelo /batch/cover/download (grátis pela documentação; link vale 3 dias).
# Economia de cota (plano grátis = cerca de 100 chamadas no total): cada resposta fica guardada
# em disco; produtos valem pelo dia, rankings mensais valem pelo mês inteiro. Há um teto de
# chamadas por dia (FABRICA_ECHOTIK_CHAMADAS_DIA, padrão 6).

ECHOTIK_API = "https://open.echotik.live/api/v3/echotik"
ECHOTIK_URL = f"{ECHOTIK_API}/product/list"
ECHOTIK_LIMITE_PADRAO = 6
ECHOTIK_HOST_CAPA = "echosell-images.tos-ap-southeast-1.volces.com"
ECHOTIK_PLANO_PAGO = (
    "o plano pago mais barato da API é o Pro, US$ 199 por mês com 100 mil chamadas (página "
    "echotik.live/mcp lida em 12/12/2026; a tela de compra echotik.live/platform/pricing só abre "
    "no navegador). Nada é assinado sem o dono decidir"
)
ECHOTIK_PAUSA_DA_COTA_DIAS = 7
_PALAVRAS_DE_COTA = (
    "quota", "limit", "insufficient", "balance", "exceed", "credit", "expire", "times",
    "次数", "额度", "余额", "不足", "上限", "过期",
)  # fmt: skip
_TENDENCIA: dict[int | None, str] = {0: "estável", 1: "subindo", 2: "caindo"}


class CotaEchotik(Barrado):
    """A cota acabou (no plano ou no limite diário da fábrica)."""


def echotik_limite_dia() -> int:
    bruto = segredo("FABRICA_ECHOTIK_CHAMADAS_DIA")
    try:
        return max(int(bruto), 0) if bruto is not None else ECHOTIK_LIMITE_PADRAO
    except ValueError:
        return ECHOTIK_LIMITE_PADRAO


def _echotik_raiz() -> Path:
    from fabrica.config import get_settings

    return get_settings().data_dir / "insumos" / "echotik"


def _echotik_hoje() -> str:
    return datetime.now().date().isoformat()


def _echotik_registro(pasta: Path) -> list[dict[str, Any]]:
    arquivo = pasta / "_chamadas.json"
    if not arquivo.exists():
        return []
    try:
        return list(json.loads(arquivo.read_text(encoding="utf-8")))
    except (ValueError, OSError):
        return []


def echotik_chamadas_hoje() -> int:
    """Chamadas que gastam cota feitas hoje (as grátis, como a de capas, não contam)."""
    return sum(1 for r in _echotik_registro(_echotik_raiz() / _echotik_hoje()) if r.get("conta"))


def _echotik_guardado(nome: str, valido_hoje: bool) -> dict[str, Any] | None:
    """Resposta já guardada: a de hoje (produtos) ou a de qualquer dia (ranking do período)."""
    raiz = _echotik_raiz()
    candidatos = (
        [raiz / _echotik_hoje() / f"{nome}.json"] if valido_hoje
        else sorted(raiz.glob(f"*/{nome}.json"), reverse=True)
    )  # fmt: skip
    for arquivo in candidatos:
        if not arquivo.exists():
            continue
        try:
            corpo = json.loads(arquivo.read_text(encoding="utf-8")).get("corpo")
        except (ValueError, OSError, AttributeError):
            continue
        if isinstance(corpo, dict) and int(corpo.get("code", -1) or 0) == 0:
            return corpo
    return None


def _echotik_cota_esgotada() -> str | None:
    arquivo = _echotik_raiz() / "cota_esgotada.json"
    if not arquivo.exists():
        return None
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        quando = datetime.fromisoformat(dados["em"])
    except (ValueError, OSError, KeyError, TypeError):
        return None
    if (datetime.now(UTC) - quando).days >= ECHOTIK_PAUSA_DA_COTA_DIAS:
        return None  # tenta de novo uma vez por semana (o dono pode ter assinado)
    return str(dados.get("mensagem") or "")


def _echotik_mensagem_cota(detalhe: str) -> str:
    return (f"echotik: barrada: cota do plano grátis acabou ({detalhe}). As respostas já "
            f"guardadas continuam valendo; {ECHOTIK_PLANO_PAGO}.")  # fmt: skip


def _echotik_marcar_cota(mensagem: str) -> None:
    raiz = _echotik_raiz()
    raiz.mkdir(parents=True, exist_ok=True)
    (raiz / "cota_esgotada.json").write_text(json.dumps(
        {"em": datetime.now(UTC).isoformat(), "mensagem": mensagem}, ensure_ascii=False),
        encoding="utf-8")  # fmt: skip


def _echotik_pedir(
    ctx: Contexto, nome: str, caminho: str, params: dict[str, Any], *,
    valido_hoje: bool = True, gratis: bool = False,
) -> dict[str, Any]:  # fmt: skip
    """Uma chamada à API, com resposta guardada e teto diário. `nome` identifica a resposta
    guardada; `gratis` = não gasta cota pela documentação (não entra no teto)."""
    guardado = _echotik_guardado(nome, valido_hoje)
    if guardado is not None:
        return guardado
    esgotada = _echotik_cota_esgotada()
    if esgotada is not None:
        raise CotaEchotik(esgotada)
    pasta = _echotik_raiz() / _echotik_hoje()
    registro = _echotik_registro(pasta)
    limite = echotik_limite_dia()
    if not gratis and sum(1 for r in registro if r.get("conta")) >= limite:
        raise CotaEchotik(
            f"echotik: limite da fábrica de {limite} chamadas por dia atingido "
            "(FABRICA_ECHOTIK_CHAMADAS_DIA no .env); amanhã volta. O que já foi lido hoje "
            "continua no painel."
        )
    usuario, senha = (segredo(n) for n in ECHOTIK_CHAVES)
    if not usuario or not senha:
        raise _sem_chave("echotik", ECHOTIK_CHAVES)
    url = f"{ECHOTIK_API}{caminho}"
    ctx.rede.pedidos.append(url)
    r = httpx.get(url, params=params, auth=(usuario, senha), timeout=30)
    try:
        corpo: Any = r.json()
    except ValueError:
        corpo = {"_texto": r.text[:2000]}
    pasta.mkdir(parents=True, exist_ok=True)
    code = corpo.get("code") if isinstance(corpo, dict) else None
    registro.append({
        "n": len(registro) + 1, "nome": nome, "caminho": caminho, "params": params,
        "status": r.status_code, "code": code,
        "message": str(corpo.get("message") or "")[:200] if isinstance(corpo, dict) else "",
        "em": datetime.now(UTC).isoformat(), "conta": not gratis,
    })  # fmt: skip
    (pasta / "_chamadas.json").write_text(json.dumps(registro, ensure_ascii=False, indent=1),
                                         encoding="utf-8")  # fmt: skip
    if r.status_code in (402, 429):
        mensagem = _echotik_mensagem_cota(f"HTTP {r.status_code}")
        _echotik_marcar_cota(mensagem)
        raise CotaEchotik(mensagem)
    corpo = _json_ou_erro(r, "echotik")
    if not isinstance(corpo, dict):
        raise Barrado("echotik: resposta fora do formato (não é um objeto JSON)")
    if int(corpo.get("code", 0) or 0) != 0:
        texto = str(corpo.get("message") or "erro")[:200]
        if any(p in texto.lower() for p in _PALAVRAS_DE_COTA):
            mensagem = _echotik_mensagem_cota(f"a API disse: {texto}")
            _echotik_marcar_cota(mensagem)
            raise CotaEchotik(mensagem)
        raise Barrado(f"echotik: a API recusou o pedido (código {corpo.get('code')}): {texto}")
    (pasta / f"{nome}.json").write_text(json.dumps(
        {"status": r.status_code, "url": url, "params": params, "corpo": corpo},
        ensure_ascii=False), encoding="utf-8")  # fmt: skip
    return corpo


def _lista_json(valor: Any) -> list[Any]:
    """Campos da EchoTik que vêm como texto com JSON dentro ('[{...}]')."""
    if isinstance(valor, list):
        return valor
    if not isinstance(valor, str) or not valor.strip().startswith("["):
        return []
    try:
        dados = json.loads(valor)
    except ValueError:
        return []
    return dados if isinstance(dados, list) else []


def _preco_local(p: dict[str, Any]) -> tuple[float | None, str]:
    """Menor preço de venda entre as variações, na moeda da loja (ex.: R$ 19,63)."""
    precos, simbolo = [], ""
    for sku in _lista_json(p.get("skus")):
        real = (sku or {}).get("real_price") or {}
        valor = numero(real.get("sale_price_decimal") or real.get("price_val"))
        if valor:
            precos.append(valor)
            simbolo = simbolo or str(real.get("currency_symbol") or real.get("currency") or "")
    return (min(precos) if precos else None), simbolo


def _checar_echotik(dados: dict[str, Any]) -> list[dict[str, Any]]:
    if int(dados.get("code", 0) or 0) not in (0, 200):
        raise Barrado(f"echotik: {str(dados.get('message') or 'erro')[:200]}")
    linhas = dados.get("data") or []
    return [x for x in linhas if isinstance(x, dict)] if isinstance(linhas, list) else []


def ler_echotik(dados: dict[str, Any], pais: str) -> list[Item]:
    """Produtos do TikTok Shop mais vendidos em 30 dias (product/list, ordem 5 = vendas 30 d)."""
    itens: list[Item] = []
    for p in _checar_echotik(dados):
        pid = str(p.get("product_id") or "")
        if not pid:
            continue
        fotos = [str(u) for u in _lista_json(p.get("original_cover_url")) if str(u).startswith(
            "https://")]  # fmt: skip
        capas = [str(c.get("url")) for c in _lista_json(p.get("cover_url"))
                 if isinstance(c, dict) and c.get("url")]  # fmt: skip
        if not capas and isinstance(p.get("cover_url"), str) and p["cover_url"].startswith("http"):
            capas = [p["cover_url"]]  # formato antigo da documentação: texto simples
        local, simbolo = _preco_local(p)
        itens.append(Item(
            tipo="produto",
            id_externo=pid,
            titulo=str(p.get("product_name") or pid).strip(),
            link=f"https://shop.tiktok.com/view/product/{pid}",
            categoria=f"EchoTik: mais vendidos do TikTok Shop em 30 dias ({pais})",
            miniatura_url=(fotos or [c for c in capas if ECHOTIK_HOST_CAPA not in c] or [""])[0],
            posicao=len(itens) + 1,
            preco=numero(p.get("spu_avg_price") or p.get("min_price")),
            moeda="US$",
            avaliacoes=inteiro(p.get("review_count")),
            nota=numero(p.get("product_rating")),
            valor=numero(p.get("total_sale_gmv_30d_amt")),
            valor_rotulo="faturamento (GMV) em 30 dias, em dólar (estimado pela EchoTik)",
            vendas_estimadas=numero(p.get("total_sale_30d_cnt")),
            evidencia=ESTIMADO,
            extra={
                "fotos": fotos[:12], "fotos_echotik": capas[:12],
                "preco_local": local, "moeda_local": simbolo,
                "preco_rotulo": "preço médio em dólar (EchoTik); preço na loja em preco_local",
                "comissao": numero(p.get("product_commission_rate")),
                "videos": inteiro(p.get("total_video_cnt")),
                "videos_30d": inteiro(p.get("total_video_30d_cnt")),
                "criadores": inteiro(p.get("total_ifl_cnt")),
                "visualizacoes": inteiro(p.get("total_views_cnt")),
                "vendas_7d": numero(p.get("total_sale_7d_cnt")),
                "gmv_7d": numero(p.get("total_sale_gmv_7d_amt")),
                "vendas_total": numero(p.get("total_sale_cnt")),
                "vendas_por_video_30d": numero(p.get("total_video_sale_30d_cnt")),
                "tendencia_7d": _TENDENCIA.get(inteiro(p.get("sales_trend_flag"))),
                "desconto": p.get("discount") or "",
                "categoria_id": p.get("category_id"), "loja_id": p.get("seller_id"),
                "primeira_vez": p.get("first_crawl_dt"),
                "fonte_dos_numeros": "EchoTik (estimativa de terceiros)",
            },
        ))  # fmt: skip
    return itens


def _quando_epoch(valor: Any) -> datetime | None:
    segundos = inteiro(valor)
    if not segundos or segundos < 1_000_000_000:
        return None
    try:
        return datetime.fromtimestamp(segundos, UTC)
    except (OverflowError, OSError, ValueError):
        return None


def _periodo_ou_total(v: dict[str, Any], campo: str) -> int | None:
    """Nos rankings, o número do período vem zerado quando a EchoTik não mediu; aí vale o
    acumulado (`*_history_*`)."""
    periodo = inteiro(v.get(f"total_{campo}_cnt"))
    if periodo:
        return periodo
    total = inteiro(v.get(f"total_{campo}_history_cnt"))
    return total if total is not None else periodo


def ler_echotik_videos(dados: dict[str, Any], pais: str, periodo: str = "") -> list[Item]:
    """Vídeos que mais venderam: ranking de vídeos (video/ranklist, ordem 2 = vendas) ou vídeos de
    um produto (product/video/list). Venda e faturamento do vídeo são ESTIMADOS pela EchoTik."""
    itens: list[Item] = []
    for v in _checar_echotik(dados):
        vid = str(v.get("video_id") or "")
        if not vid:
            continue
        arroba = str(v.get("unique_id") or "").strip().lstrip("@")
        produtos = [str(x) for x in _lista_json(v.get("video_products"))] or (
            [str(v["product_id"])] if v.get("product_id") else [])  # fmt: skip
        categorias = [str(c.get("category_name")) for c in _lista_json(
            v.get("product_category_list")) if isinstance(c, dict)]  # fmt: skip
        descricao = re.sub(r"\s+", " ", str(v.get("video_desc") or "")).strip()
        quando = f"em {periodo}" if periodo else "no total"
        grupo = f"echotik:{pais}:" + (
            "ranking" if periodo else f"produto {produtos[0] if produtos else ''}".strip())
        itens.append(Item(
            tipo="video",
            id_externo=vid,
            titulo=descricao or (f"Vídeo de @{arroba}" if arroba else f"Vídeo {vid}"),
            link=(f"https://www.tiktok.com/@{arroba}/video/{vid}" if arroba
                  else f"https://m.tiktok.com/v/{vid}.html"),
            categoria=(f"EchoTik: vídeos que mais venderam no TikTok Shop ({pais}"
                       + (f", {periodo})" if periodo else ")")),
            autor=f"@{arroba}" if arroba else "",
            miniatura_url="",  # preenchida pela troca de capa (a capa crua não abre)
            publicado_em=_quando_epoch(v.get("create_time")),
            posicao=len(itens) + 1,
            visualizacoes=_periodo_ou_total(v, "views"),
            curtidas=_periodo_ou_total(v, "digg"),
            comentarios=_periodo_ou_total(v, "comments"),
            compartilhamentos=_periodo_ou_total(v, "shares"),
            moeda="US$",
            valor=numero(v.get("total_video_sale_gmv_amt")),
            valor_rotulo=f"faturamento atribuído ao vídeo {quando}, em dólar (estimado pela "
                         "EchoTik)",
            vendas_estimadas=numero(v.get("total_video_sale_cnt")),
            evidencia=ESTIMADO,
            grupo=grupo,
            duracao=numero(v.get("duration")),
            extra={
                "plataforma": "tiktok", "produtos": produtos, "categorias_produto": categorias,
                "capa_echotik": str(v.get("reflow_cover") or ""),
                "vendas_total": numero(v.get("total_video_sale_history_cnt")),
                "gmv_total": numero(v.get("total_video_sale_gmv_history_amt")),
                "criado_por_ia": str(v.get("created_by_ai") or "").lower() == "true",
                "anuncio": inteiro(v.get("is_ad")) == 1 if v.get("is_ad") is not None else None,
                "criador_id": v.get("user_id"), "periodo": periodo,
                "fonte_dos_numeros": "EchoTik (estimativa de terceiros)",
            },
        ))  # fmt: skip
    return itens


def ler_echotik_criadores(dados: dict[str, Any], pais: str, periodo: str = "") -> list[Item]:
    """Criadores que mais venderam no período (influencer/ranklist, ordem 2 = vendas)."""
    itens: list[Item] = []
    for c in _checar_echotik(dados):
        arroba = str(c.get("unique_id") or "").strip().lstrip("@")
        if not arroba:
            continue
        nome = str(c.get("nick_name") or "").strip()
        itens.append(Item(
            tipo="criador",
            id_externo=arroba.lower(),
            titulo=f"@{arroba}" + (f" ({nome})" if nome else ""),
            link=f"https://www.tiktok.com/@{arroba}",
            categoria=f"EchoTik: criadores que mais venderam no TikTok Shop ({pais}, {periodo})",
            autor=f"@{arroba}",
            posicao=len(itens) + 1,
            moeda="US$",
            valor=numero(c.get("total_sale_gmv_amt")),
            valor_rotulo=f"faturamento gerado em {periodo}, em dólar (estimado pela EchoTik)",
            vendas_estimadas=numero(c.get("total_sale_cnt")),
            evidencia=ESTIMADO,
            extra={
                "seguidores": inteiro(c.get("total_followers_history_cnt")),
                "seguidores_ganhos": inteiro(c.get("total_followers_cnt")),
                "videos_no_periodo": inteiro(c.get("total_post_video_cnt")),
                "produtos_no_periodo": inteiro(c.get("total_product_cnt")),
                "lives_no_periodo": inteiro(c.get("total_live_cnt")),
                "criador_id": c.get("user_id"), "periodo": periodo,
            },
        ))  # fmt: skip
    return itens


def ler_echotik_capas(dados: dict[str, Any]) -> dict[str, str]:
    """Resposta do /batch/cover/download: lista de {capa crua: link temporário que abre}."""
    if int(dados.get("code", 0) or 0) != 0:
        return {}
    troca: dict[str, str] = {}
    linhas = dados.get("data") or []
    for par in linhas if isinstance(linhas, list) else [linhas]:
        if isinstance(par, dict):
            for origem, destino in par.items():
                if str(origem).startswith("https://") and str(destino).startswith("https://"):
                    troca[str(origem)] = str(destino)
    return troca


def echotik_periodo_mensal(hoje: datetime | None = None) -> str:
    """O ranking mensal mais novo já fechado: 1º dia do mês anterior (T+1: nos dois primeiros
    dias do mês ainda vale o de dois meses atrás)."""
    dia = (hoje or datetime.now()).date()
    ano, mes = dia.year, dia.month - (2 if dia.day <= 2 else 1)
    while mes <= 0:
        ano, mes = ano - 1, mes + 12
    return f"{ano:04d}-{mes:02d}-01"


def _trocar_capas(ctx: Contexto, videos: list[Item], nome: str) -> None:
    cruas = [v.extra["capa_echotik"] for v in videos
             if ECHOTIK_HOST_CAPA in v.extra.get("capa_echotik", "")][:10]  # fmt: skip
    if not cruas:
        return
    troca = ler_echotik_capas(_echotik_pedir(ctx, f"capas_{nome}", "/batch/cover/download",
                                             {"cover_urls": ",".join(cruas)}, valido_hoje=False,
                                             gratis=True))  # fmt: skip
    for v in videos:
        v.miniatura_url = troca.get(v.extra.get("capa_echotik", ""), "")


def _coletar_echotik(ctx: Contexto, pais: str) -> list[Item]:
    """Produtos (do dia), vídeos que mais venderam e criadores que mais venderam (do mês)."""
    usuario, senha = (segredo(n) for n in ECHOTIK_CHAVES)
    if not usuario or not senha:
        raise _sem_chave("echotik", ECHOTIK_CHAVES)
    sigla = pais.lower()
    periodo = echotik_periodo_mensal()
    mes = f"{periodo[5:7]}/{periodo[:4]}"
    itens: list[Item] = []
    falhas: list[str] = []
    primeira: Barrado | None = None
    partes: list[tuple[str, Callable[[], list[Item]]]] = [
        ("produtos", lambda: ler_echotik(_echotik_pedir(
            ctx, f"produtos_{sigla}", "/product/list",
            {"region": pais, "page_num": 1, "page_size": 10, "product_sort_field": 5,
             "sort_type": 1, "off_mark": 0}), pais)),
        ("vídeos", lambda: _videos_do_mes(ctx, pais, sigla, periodo, mes)),
        ("criadores", lambda: ler_echotik_criadores(_echotik_pedir(
            ctx, f"criadores_rank_{sigla}_{periodo}", "/influencer/ranklist",
            {"date": periodo, "region": pais, "influencer_rank_field": 2, "rank_type": 3,
             "page_num": 1, "page_size": 10}, valido_hoje=False), pais, mes)),
    ]  # fmt: skip
    for rotulo, parte in partes:
        try:
            itens.extend(parte())
        except Barrado as exc:
            falhas.append(f"{rotulo}: {exc}")
            primeira = primeira or exc
            if isinstance(exc, CotaEchotik) and "plano grátis" in str(exc):
                break  # a cota do plano acabou: não adianta tentar as outras partes
    if falhas:
        ctx.avisos.extend(f"echotik-{sigla} {f}" for f in falhas)
    if not itens and primeira is not None:
        raise primeira
    return itens


def _videos_do_mes(ctx: Contexto, pais: str, sigla: str, periodo: str, mes: str) -> list[Item]:
    nome = f"videos_rank_{sigla}_{periodo}"
    videos = ler_echotik_videos(_echotik_pedir(
        ctx, nome, "/video/ranklist",
        {"date": periodo, "region": pais, "video_rank_field": 2, "rank_type": 3,
         "page_num": 1, "page_size": 10}, valido_hoje=False), pais, mes)  # fmt: skip
    try:
        _trocar_capas(ctx, videos, nome)
    except Barrado as exc:  # sem capa o vídeo continua valendo
        ctx.avisos.append(f"echotik-{sigla} capas: {exc}")
    return videos


SHOPEE_URL = "https://open-api.affiliate.shopee.com.br/graphql"
SHOPEE_CHAVES = ("SHOPEE_AFILIADO_APP_ID", "SHOPEE_AFILIADO_SECRET")
SHOPEE_CONSULTA = (
    "{productOfferV2(listType: 2, sortType: 2, page: 1, limit: 50){nodes{itemId productName "
    "commissionRate price sales ratingStar imageUrl productLink offerLink shopName}}}"
)


def assinatura_shopee(app_id: str, segredo_: str, carimbo: int, corpo: str) -> str:
    """Cabeçalho de autorização da Shopee: SHA256(AppId + Timestamp + Payload + Secret)."""
    import hashlib

    assinatura = hashlib.sha256(f"{app_id}{carimbo}{corpo}{segredo_}".encode()).hexdigest()
    return f"SHA256 Credential={app_id}, Timestamp={carimbo}, Signature={assinatura}"


def ler_shopee(dados: dict[str, Any]) -> list[Item]:
    if dados.get("errors"):
        raise Barrado(f"shopee: {str(dados['errors'])[:200]}")
    nos = (((dados.get("data") or {}).get("productOfferV2") or {}).get("nodes")) or []
    return [Item(
        tipo="produto", id_externo=str(n.get("itemId")), titulo=str(n.get("productName") or ""),
        link=str(n.get("offerLink") or n.get("productLink") or ""),
        categoria="Shopee afiliados: ofertas mais vendidas", autor=str(n.get("shopName") or ""),
        miniatura_url=str(n.get("imageUrl") or ""), posicao=i + 1, preco=numero(n.get("price")),
        moeda="R$", nota=numero(n.get("ratingStar")), vendas_estimadas=numero(n.get("sales")),
        valor_rotulo="vendas informadas pela Shopee", evidencia=PUBLICADO,
        extra={"comissao": numero(n.get("commissionRate"))},
    ) for i, n in enumerate(nos) if n.get("itemId")]  # fmt: skip


def _coletar_shopee(ctx: Contexto, pais: str) -> list[Item]:
    app_id, chave = (segredo(n) for n in SHOPEE_CHAVES)
    if not app_id or not chave:
        raise _sem_chave("shopee-afiliado-api", SHOPEE_CHAVES)
    corpo = json.dumps({"query": SHOPEE_CONSULTA})
    carimbo = int(time.time())
    ctx.rede.pedidos.append(SHOPEE_URL)
    r = httpx.post(SHOPEE_URL, content=corpo, timeout=30, headers={
        "Content-Type": "application/json",
        "Authorization": assinatura_shopee(app_id, chave, carimbo, corpo)})  # fmt: skip
    return ler_shopee(_json_ou_erro(r, "shopee-afiliado-api"))


ML_API = "https://api.mercadolibre.com"
ML_CHAVES = ("MERCADOLIVRE_TOKEN",)


def ler_ml_trends(dados: list[dict[str, Any]]) -> list[Item]:
    return [Item(
        tipo="busca", id_externo=f"api-trends:{sem_acento(str(t.get('keyword')))}",
        titulo=str(t.get("keyword") or ""), link=str(t.get("url") or ""),
        categoria="Mercado Livre API: buscas em alta", posicao=i + 1,
        valor_rotulo="posição na lista oficial de tendências do ML",
    ) for i, t in enumerate(dados or []) if t.get("keyword")]  # fmt: skip


def _coletar_ml_api(ctx: Contexto, pais: str) -> list[Item]:
    (token,) = (segredo(n) for n in ML_CHAVES)
    if not token:
        raise _sem_chave("mercadolivre-api", ML_CHAVES)
    ctx.rede.pedidos.append(f"{ML_API}/trends/MLB")
    r = httpx.get(f"{ML_API}/trends/MLB", headers={"Authorization": f"Bearer {token}"},
                  timeout=30)  # fmt: skip
    return ler_ml_trends(_json_ou_erro(r, "mercadolivre-api"))


# ---------------------------------------------------------------- a lista de fontes

_SEM_CHAVE = "grátis"

FONTES: tuple[Fonte, ...] = (
    Fonte(
        "google-trends",
        "Google Trends: buscas em alta do dia (RSS)",
        ("BR", "US"),
        "busca",
        FUNCIONA,
        "Os assuntos mais buscados no Google nas últimas horas, com faixa de buscas e notícias.",
        _SEM_CHAVE,
        "Lista curta (10 a 30 assuntos por país); muito futebol e notícia.",
        "HTTP 200 para BR e US, XML com tráfego aproximado ('200+', '1000+').",
        _coletar_google_trends,
        "https://trends.google.com/trending/rss?geo=BR",
    ),
    Fonte(
        "mercadolivre-tendencias",
        "Mercado Livre Tendências (página pública)",
        ("BR",),
        "busca",
        FUNCIONA,
        "Três listas: buscas que mais cresceram, que mais faturam e as mais procuradas.",
        _SEM_CHAVE,
        "Uma página por varredura. O número de cada busca é um índice do ML sem unidade "
        "documentada: use a posição para comparar.",
        "HTTP 200; dados dentro da página (pageProps). A API oficial deu 403/401 sem token.",
        _coletar_mercadolivre,
        ML_TENDENCIAS_URL,
    ),
    Fonte(
        "amazon-mais-vendidos",
        "Amazon: mais vendidos por categoria",
        ("BR", "US"),
        "produto",
        INSTAVEL,
        "Os 30 mais vendidos de cada categoria (posição, preço, nota e nº de avaliações); "
        "a Amazon atualiza de hora em hora.",
        _SEM_CHAVE,
        "8 categorias por país = 8 páginas por varredura, com pausa. Venda não é publicada: "
        "a posição é o sinal.",
        "INTERMITENTE: nas sondas avulsas, HTTP 200 sem captcha em BR e US (Cozinha: 30 "
        "produtos); nas 2 varreduras de 11/12 a Amazon devolveu captcha logo no 1º pedido e a "
        "fonte parou (não contornamos). 'Produtos em alta' (movers) vem por JavaScript.",
        _coletar_amazon,
        "https://www.amazon.com.br/gp/bestsellers/kitchen",
    ),
    Fonte(
        "perfis-acompanhados",
        "Perfis acompanhados (TikTok, YouTube, Instagram) pelo yt-dlp",
        ("BR", "US"),
        "video",
        FUNCIONA,
        "Últimos vídeos de cada perfil com visualizações, curtidas e data: dá 'vezes a "
        "mediana' do perfil.",
        _SEM_CHAVE,
        "Só perfis cadastrados para a inteligência (não há busca no TikTok sem login). Rodízio: "
        "uma parte dos perfis por varredura, um pedido por perfil do TikTok e até 8 por canal "
        "de Shorts do YouTube (a lista rasa dos Shorts vem sem visualizações).",
        "TikTok de perfil: OK, com visualizações, curtidas e data. Hashtag do TikTok: falhou "
        "('No working app info'). Aba Shorts do YouTube: OK abrindo vídeo por vídeo.",
        _coletar_perfis,
    ),
    Fonte(
        "youtube-busca",
        "YouTube: busca por nicho (yt-dlp, lista rasa)",
        ("BR", "US"),
        "video",
        FUNCIONA,
        "Vídeos de cada busca com visualizações e duração (sem data na lista rasa).",
        _SEM_CHAVE,
        "5 buscas BR + 3 EUA por varredura; 30 resultados cada.",
        "OK: 'achadinhos shopee casa cozinha' devolveu 15 vídeos com visualizações.",
        _coletar_youtube_busca,
    ),
    Fonte(
        "cruvalytics-tiktok-shop",
        "Cruvalytics: produtos e criadores que mais faturam no TikTok Shop (página pública)",
        ("BR", "US", "GB"),
        "produto",
        FUNCIONA,
        "Top 10 produtos (receita, preço, itens vendidos, nº de vídeos e criadores) e top 10 "
        "criadores (receita, itens, seguidores, média de visualizações) dos últimos 30 dias.",
        _SEM_CHAVE,
        "Só o top 10 sem conta; a página muda 1 vez por semana; receita ESTIMADA por terceiros "
        "(Cruva). 2 páginas por país. O robots.txt da Cruvalytics libera /top.",
        "HTTP 200 em BR, US, UK e MX (11/12/2026), janela de 30 dias até 08/12/2026.",
        _coletar_cruvalytics,
        "https://www.cruvalytics.com/top/products/br",
    ),
    Fonte(
        "tiktok-creative-center",
        "TikTok Creative Center (anúncios campeões, produtos, hashtags e músicas em alta)",
        ("BR", "US"),
        "anuncio",
        BARRADO,
        "Top Ads, Top Products, hashtags, músicas e criadores em alta por país.",
        "grátis (pelo navegador)",
        "Leitura manual no navegador; sem API pública.",
        "As páginas carregam (HTTP 200), mas os dados vêm por JavaScript; a API interna "
        "respondeu 'no permission' (40101) sem a assinatura do navegador. Não contornamos.",
        None,
        "https://ads.tiktok.com/business/creativecenter/inspiration/topads/pc/pt",
    ),
    Fonte(
        "meta-biblioteca-anuncios",
        "Biblioteca de Anúncios da Meta (Facebook/Instagram)",
        ("BR", "US"),
        "anuncio",
        BARRADO,
        "Anúncios ativos e há quanto tempo rodam (anúncio antigo ativo = escalado).",
        "grátis (pelo navegador)",
        "API oficial (ads_archive) fora da União Europeia só devolve anúncio político; exige "
        "token de app.",
        "Página: HTTP 403 com desafio de robô. API sem token: erro OAuth.",
        None,
        "https://www.facebook.com/ads/library/",
    ),
    Fonte(
        "shopee-mais-vendidos",
        "Shopee: mais vendidos",
        ("BR",),
        "produto",
        BARRADO,
        "Mais vendidos por categoria.",
        "grátis (pelo navegador)",
        "API de afiliado (ofertas + comissão) precisa de conta de afiliado aprovada do dono.",
        "Página de mais vendidos devolveu captcha. Sugestão de busca: lista vazia.",
        None,
        "https://shopee.com.br/top_products",
    ),
    Fonte(
        "shopee-afiliado-api",
        "Shopee Affiliate Open API",
        ("BR",),
        "produto",
        PRECISA_DE_CHAVE,
        "Ofertas com comissão, link curto de afiliado, relatório de conversão.",
        "grátis",
        "Precisa de App ID e segredo da conta de afiliado do dono (no .env: "
        "SHOPEE_AFILIADO_APP_ID e SHOPEE_AFILIADO_SECRET).",
        "Adaptador pronto e testado com resposta gravada; sem chave, não roda.",
        _coletar_shopee,
        SHOPEE_URL,
        SHOPEE_CHAVES,
    ),
    Fonte(
        "mercadolivre-api",
        "Mercado Livre API (/trends, /highlights)",
        ("BR",),
        "produto",
        PRECISA_DE_CHAVE,
        "50 buscas que mais crescem e 20 mais vendidos por categoria.",
        "grátis",
        "Precisa de token de aplicativo do Mercado Livre (conta de desenvolvedor do dono).",
        "/trends: HTTP 403; /highlights: HTTP 401 'unspecified_token'; página 'mais "
        "vendidos': manda para verificação de conta. Adaptador de /trends pronto (no .env: "
        "MERCADOLIVRE_TOKEN).",
        _coletar_ml_api,
        f"{ML_API}/trends/MLB",
        ML_CHAVES,
    ),
    Fonte(
        "youtube-data-api",
        "YouTube Data API v3 (vídeos em alta por país)",
        ("BR", "US"),
        "video",
        PRECISA_DE_CHAVE,
        "Vídeos em alta (mostPopular) por país, com números oficiais.",
        "grátis (10.000 unidades/dia)",
        "Precisa de chave de API com o YouTube Data API ativado (projeto Google do dono).",
        "A chave do Gemini existente respondeu 403 'Permission denied on the service': o "
        "YouTube não está ativado nela.",
        None,
    ),
    Fonte(
        "kalodata",
        "Kalodata (TikTok Shop)",
        ("BR", "US"),
        "produto",
        PAGO,
        "Produtos, vídeos, criadores e lojas do TikTok Shop com vendas ESTIMADAS.",
        "R$ 229,90/mês Brazil Basic (App Store, R20); site exige cadastro para mostrar preço",
        "Sem API conhecida.",
        "Página de preços: HTTP 403 para leitura automática.",
        None,
    ),
    Fonte(
        "fastmoss",
        "FastMoss (TikTok Shop)",
        ("US",),
        "produto",
        PAGO,
        "Ranking de mais vendidos, vídeos e criadores do TikTok Shop; 20+ países.",
        "MCP/CLI: US$ 16 (Basic), 49 (Pro), 109 (Max) por mês",
        "API REST só no Enterprise; MCP e CLI em todos os planos. Brasil não citado.",
        "Página de preços lida hoje (developers.fastmoss.com/mcp/pricing.html).",
        None,
    ),
    Fonte(
        "echotik",
        "EchoTik API (TikTok Shop)",
        ("BR", "US"),
        "produto",
        PRECISA_DE_CHAVE,
        "Top 10 produtos do TikTok Shop por vendas em 30 dias (vendas, GMV em dólar, comissão, nº "
        "de vídeos e criadores, fotos do produto e preço na loja), top 10 vídeos que mais "
        "venderam no mês (link, visualizações, vendas e duração) e top 10 criadores que mais "
        "venderam. Vendas e GMV ESTIMADOS pela EchoTik.",
        "Plano grátis: cerca de 100 chamadas de teste no total. Pago mais barato da API: Pro "
        "US$ 199/mês (100 mil chamadas), pela página echotik.live/mcp em 12/12/2026",
        "Autenticação Basic (no .env: ECHOTIK_USUARIO e ECHOTIK_SENHA). 10 itens por chamada. "
        "Economia de cota: produtos 1 chamada por país por dia; rankings mensais 1 chamada por "
        "país por mês (guardados em dados/insumos/echotik); teto de "
        f"{ECHOTIK_LIMITE_PADRAO} chamadas por dia (FABRICA_ECHOTIK_CHAMADAS_DIA). Troca de capa "
        "de vídeo é grátis.",
        "Chamadas reais em 12/12/2026 com a conta grátis: product/list, video/ranklist, "
        "influencer/ranklist, product/video/list e batch/cover/download responderam code 0 "
        "com 10 linhas, no Brasil e nos EUA. Preço médio e GMV vêm em dólar também no Brasil.",
        _coletar_echotik,
        ECHOTIK_URL,
        ECHOTIK_CHAVES,
    ),
)


def por_id(fonte_id: str) -> Fonte:
    for fonte in FONTES:
        if fonte.id == fonte_id:
            return fonte
    raise KeyError(fonte_id)


def que_funcionam() -> list[Fonte]:
    """As que rodam sozinhas na varredura: as que funcionam e as de chave que já têm a chave.
    Instável e barrada não rodam sozinhas (instável roda só se pedida pelo nome)."""
    return [
        f for f in FONTES
        if f.coletar is not None
        and (f.situacao == FUNCIONA or (f.situacao == PRECISA_DE_CHAVE and tem_chaves(f)))
    ]  # fmt: skip


def fonte_dict(fonte: Fonte) -> dict[str, Any]:
    return {
        "id": fonte.id, "nome": fonte.nome, "paises": list(fonte.paises), "tipo": fonte.tipo,
        "situacao": fonte.situacao, "entrega": fonte.entrega, "custo": fonte.custo,
        "limite": fonte.limite, "prova_de_acesso": fonte.prova,
        "prova_de_acesso_em": PROVA_DE_ACESSO_EM, "endereco": fonte.endereco,
        "automatica": fonte in que_funcionam(),
        "chaves_no_env": {n: bool(segredo(n)) for n in fonte.chaves},
    }  # fmt: skip

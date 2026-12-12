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

ECHOTIK_URL = "https://open.echotik.live/api/v3/echotik/product/list"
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


def ler_echotik(dados: dict[str, Any], pais: str) -> list[Item]:
    if int(dados.get("code", 0) or 0) not in (0, 200):
        raise Barrado(f"echotik: {str(dados.get('message') or 'erro')[:200]}")
    itens: list[Item] = []
    for i, p in enumerate(dados.get("data") or []):
        pid = str(p.get("product_id") or "")
        if not pid:
            continue
        itens.append(Item(
            tipo="produto",
            id_externo=pid,
            titulo=str(p.get("product_name") or pid),
            link=f"https://shop.tiktok.com/view/product/{pid}",
            categoria=f"EchoTik: produtos do TikTok Shop ({pais})",
            miniatura_url=str(p.get("cover_url") or ""),
            posicao=i + 1,
            preco=numero(p.get("spu_avg_price") or p.get("min_price")),
            moeda="R$" if pais == "BR" else "US$",
            avaliacoes=inteiro(p.get("review_count")),
            nota=numero(p.get("product_rating")),
            valor=numero(p.get("total_sale_gmv_30d_amt")),
            valor_rotulo="GMV de 30 dias (estimado pela EchoTik)",
            vendas_estimadas=numero(p.get("total_sale_30d_cnt")),
            evidencia=ESTIMADO,
            extra={"comissao": numero(p.get("product_commission_rate")),
                   "videos": inteiro(p.get("total_video_cnt")),
                   "criadores": inteiro(p.get("total_ifl_cnt")),
                   "visualizacoes": inteiro(p.get("total_views_cnt")),
                   "vendas_7d": numero(p.get("total_sale_7d_cnt")),
                   "primeira_vez": p.get("first_crawl_dt")},
        ))  # fmt: skip
    return itens


def _coletar_echotik(ctx: Contexto, pais: str) -> list[Item]:
    usuario, senha = (segredo(n) for n in ECHOTIK_CHAVES)
    if not usuario or not senha:
        raise _sem_chave("echotik", ECHOTIK_CHAVES)
    ctx.rede.pedidos.append(ECHOTIK_URL)
    r = httpx.get(ECHOTIK_URL, params={"region": pais, "page_num": 1, "page_size": 10},
                  auth=(usuario, senha), timeout=30)  # fmt: skip
    return ler_echotik(_json_ou_erro(r, "echotik"), pais)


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
        "Produtos do TikTok Shop com vendas e GMV de 30 dias ESTIMADOS, comissão, nº de "
        "vídeos e de criadores.",
        "Plano grátis (100 chamadas de teste no cadastro); Basic US$ 6,9, Pro US$ 13,4, "
        "Enterprise US$ 20,4 por mês (anual)",
        "Autenticação Basic (usuário e senha da API; no .env: ECHOTIK_USUARIO e ECHOTIK_SENHA). "
        "page_size máximo 10. Brasil não citado por nome na página.",
        "Documentação (espelho apifox) lida em 11/12/2026: GET /api/v3/echotik/product/list, "
        "parâmetros region, page_num, page_size. opendoc.echotik.live respondeu 402. "
        "Adaptador testado só com resposta gravada.",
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

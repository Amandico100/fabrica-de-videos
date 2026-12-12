"""Sinais e ranking: o que está em alta, o que vale modelar e quais nichos sugerir.

Regras simples e explicadas (nada de caixa-preta):
- VEZES A MEDIANA: visualizações do vídeo ÷ mediana do mesmo perfil (ou da mesma busca). É a
  conta da Mineração (SPEC-010): ≥ 5× "estourou", ≥ 2× "acima do normal".
- CRESCIMENTO: diferença entre a foto de hoje e a do último dia anterior (visualizações a mais,
  posições que subiu no ranking).
- TEMPO NO AR / PERSISTÊNCIA: dias desde a publicação; para produto, quantos dias diferentes ele
  apareceu no ranking (produto que fica semanas no topo vende de verdade).
- REPETIÇÃO: o mesmo produto aparecendo em fontes diferentes (Amazon, Mercado Livre, Google,
  títulos de vídeos de perfis diferentes) = demanda confirmada.
Todo número sai com a fonte e a classe de evidência.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import select

from fabrica.coleta import pontuar
from fabrica.db import session_scope
from fabrica.inteligencia.modelos import Descoberta, FotoDiaria, PerfilVigiado
from fabrica.inteligencia.nichos import (
    BUSCAS_GENERICAS,
    OUTRO,
    nicho_de,
    palavras_chave,
    sem_acento,
)

NOMES_DAS_FONTES = {
    "google-trends": "Google Trends",
    "mercadolivre-tendencias": "Mercado Livre Tendências",
    "amazon-mais-vendidos": "Amazon mais vendidos",
    "perfis-acompanhados": "perfil acompanhado",
    "youtube-busca": "busca no YouTube",
    "cruvalytics-tiktok-shop": "TikTok Shop via Cruvalytics",
    "echotik": "TikTok Shop via EchoTik",
    "shopee-afiliado-api": "Shopee afiliados",
    "mercadolivre-api": "Mercado Livre API",
}
# Fontes que medem o TikTok Shop (o canal de venda principal): pesam mais no ranking.
FONTES_TIKTOK_SHOP = ("cruvalytics-tiktok-shop", "echotik")

FORMATO_POR_NICHO = {
    "casa e cozinha": "produto sendo usado (só as mãos + narração) ou 'achadinhos' com várias "
    "coisinhas",
    "beleza e cuidados com a pele": "UGC: pessoa falando de perto e aplicando o produto (sem "
    "promessa de resultado)",
    "perfumes": "unboxing com as mãos (caixa, borrifada) + narração, como o vídeo do carro",
    "moda feminina": "provador ou peças dobradas mostradas com as mãos, com música ou efeitos",
    "moda plus size": "manequim ou provador plus size (sem rosto), com texto na tela",
    "moda praia": "manequim ou provador de biquíni (sem rosto), com música",
    "moda fitness": "peça mostrada nas mãos e vestida no provador, com música",
    "fitness e suplementos": "especialista falando de perto (sem promessa de cura)",
    "infoproduto: emagrecimento": "especialista falando de perto, com dica rápida e chamada",
    "infoproduto: finanças": "especialista falando de perto, com número na tela e chamada",
    "infoproduto: idiomas": "professor(a) falando de perto, uma dica por vídeo",
    "eletrônicos": "unboxing e demonstração com as mãos + narração",
    "pet": "produto em uso com o bicho + narração",
    "bebê e infantil": "demonstração com as mãos + narração",
    "ferramentas e carro": "demonstração com as mãos + narração",
}
FORMATO_PADRAO = "produto sendo mostrado na prática + narração"
MAX_DURACAO_CURTO_S = 90
MAX_DURACAO_MODELAVEL_S = 180


def _fonte(d: Descoberta) -> str:
    base = NOMES_DAS_FONTES.get(d.fonte, d.fonte)
    return f"{base} ({d.pais})"


def _num(nome: str, valor: Any, d: Descoberta, evidencia: str, dia: str) -> dict[str, Any]:
    return {"nome": nome, "valor": valor, "fonte": _fonte(d), "link": d.link,
            "evidencia": evidencia, "dia": dia}  # fmt: skip


def _carregar(dias_atras: int = 30) -> tuple[list[Descoberta], dict[str, list[FotoDiaria]]]:
    """Descobertas e fotos dos últimos ``dias_atras`` dias (foto mais velha não entra)."""
    corte = (datetime.now(UTC).date() - timedelta(days=dias_atras)).isoformat()
    with session_scope() as session:
        descobertas = session.scalars(
            select(Descoberta).where(Descoberta.estado != "nao_interessa")
        ).all()
        fotos: dict[str, list[FotoDiaria]] = defaultdict(list)
        for f in session.scalars(
            select(FotoDiaria).where(FotoDiaria.dia >= corte).order_by(FotoDiaria.dia)
        ):
            fotos[f.descoberta_id].append(f)
        # perfil que o dono deixou de seguir sai do ranking (o histórico fica no banco)
        vigiados = set(session.scalars(select(PerfilVigiado.endereco).where(
            PerfilVigiado.removido_em.is_(None))))  # fmt: skip
        session.expunge_all()
    # Vídeo de perfil só conta se o perfil é (ou foi) da inteligência: perfis da Mineração
    # de projetos (ex.: o canal do Blender da Bancada) não entram no ranking de mercado.
    descobertas = [
        d for d in descobertas
        if d.fonte != "perfis-acompanhados" or (d.meta or {}).get("grupo") in vigiados
    ]  # fmt: skip
    for d in descobertas:
        # A regra de nicho melhora com o tempo: vale a de hoje, menos para vídeo de perfil
        # sem pista no título (aí fica o nicho do perfil, dado na varredura).
        novo = nicho_de(d.titulo, d.categoria)
        if novo != OUTRO or d.fonte != "perfis-acompanhados":
            d.nicho = novo
    return list(descobertas), fotos


def _hoje_e_antes(lista: list[FotoDiaria]) -> tuple[FotoDiaria | None, FotoDiaria | None]:
    if not lista:
        return None, None
    return lista[-1], (lista[-2] if len(lista) > 1 else None)


# ---------------------------------------------------------------- ainda vale? (R7)


def _lista_da_fonte(d: Descoberta) -> tuple[str, str, str]:
    """A "lista" em que a descoberta aparece: o vídeo, no perfil (ou busca) de onde veio; o
    produto, na lista da fonte naquele país (ex.: Amazon Cozinha BR, ML buscas que crescem)."""
    if d.tipo == "video":
        return d.fonte, d.pais, str((d.meta or {}).get("grupo") or d.autor or "")
    return d.fonte, d.pais, d.categoria or ""


def ainda_valem(descobertas: list[Descoberta], fotos: dict[str, list[FotoDiaria]]
                ) -> tuple[list[Descoberta], int]:  # fmt: skip
    """Só fica o que apareceu na ÚLTIMA leitura da lista dele. Produto visto semanas atrás que
    não veio na leitura mais recente da mesma fonte e país "saiu do ranking" (não é mais "em
    alta"). Devolve (as que valem, quantas saíram)."""
    ultimo: dict[tuple[str, str, str], str] = {}
    for d in descobertas:
        lista = fotos.get(d.id)
        if lista:
            chave = _lista_da_fonte(d)
            ultimo[chave] = max(ultimo.get(chave, ""), lista[-1].dia)
    valem, sairam = [], 0
    for d in descobertas:
        lista = fotos.get(d.id)
        if not lista:
            continue
        if lista[-1].dia != ultimo[_lista_da_fonte(d)]:
            sairam += 1
            continue
        valem.append(d)
    return valem, sairam


def _dia_br(dia: str) -> str:
    try:
        return date.fromisoformat(dia).strftime("%d/%m")
    except ValueError:
        return dia


def _dias_entre(antes: str, depois: str) -> int:
    try:
        return max((date.fromisoformat(depois) - date.fromisoformat(antes)).days, 1)
    except ValueError:
        return 1


# ---------------------------------------------------------------- repetição entre fontes


def _termos_do_produto(d: Descoberta) -> list[str]:
    palavras = palavras_chave(d.titulo)
    return palavras[:3] if d.tipo == "produto" else palavras[:4]


def _aparece(termos: list[str], alvo: set[str]) -> bool:
    if not termos:
        return False
    achadas = sum(1 for t in termos if t in alvo)
    precisa = len(termos) if len(termos) <= 2 else 2
    return achadas >= precisa


def indice_de_palavras(todas: list[Descoberta]) -> dict[str, set[str]]:
    return {d.id: set(palavras_chave(d.titulo, minimo=3)) for d in todas}


def repeticoes(d: Descoberta, todas: list[Descoberta],
               indice: dict[str, set[str]] | None = None) -> dict[str, Any]:  # fmt: skip
    indice = indice if indice is not None else indice_de_palavras(todas)
    termos = _termos_do_produto(d)
    fontes: set[str] = set()
    perfis: set[str] = set()
    exemplos: list[str] = []
    for outra in todas:
        if outra.id == d.id or outra.fonte == d.fonte and outra.tipo == d.tipo:
            continue
        if _aparece(termos, indice.get(outra.id, set())):
            fontes.add(_fonte(outra))
            if outra.tipo == "video":
                perfis.add(outra.autor or (outra.meta or {}).get("grupo", ""))
            if len(exemplos) < 3:
                exemplos.append(f"{_fonte(outra)}: {outra.titulo[:80]}")
    return {
        "termos": termos,
        "outras_fontes": sorted(fontes),
        "perfis": sorted(p for p in perfis if p),
        "exemplos": exemplos,
    }


# ---------------------------------------------------------------- produtos em alta


def produtos_em_alta(descobertas: list[Descoberta], fotos: dict[str, list[FotoDiaria]],
                     limite: int = 30) -> list[dict[str, Any]]:  # fmt: skip
    linhas: list[dict[str, Any]] = []
    indice = indice_de_palavras(descobertas)
    for d in descobertas:
        if d.tipo not in ("produto", "busca"):
            continue
        if d.fonte == "google-trends" and d.nicho == OUTRO:
            continue  # assunto de notícia/futebol: não é produto
        if d.tipo == "busca" and sem_acento(d.titulo).strip() in BUSCAS_GENERICAS:
            continue  # "produtos", "presente": genérico demais
        hoje, antes = _hoje_e_antes(fotos.get(d.id, []))
        if hoje is None:
            continue
        numeros = []
        pontos = 0.0
        motivo: list[str] = []
        if hoje.posicao:
            pontos += max(0, 31 - hoje.posicao) / 30 * 50
            numeros.append(_num(f"posição em '{d.categoria}'", hoje.posicao, d,
                                "publicado pela fonte", hoje.dia))  # fmt: skip
            motivo.append(f"{hoje.posicao}º em {d.categoria}")
        if antes and antes.posicao and hoje.posicao:
            subiu = antes.posicao - hoje.posicao
            if subiu:
                pontos += max(min(subiu, 15), -15) * 2
                numeros.append(_num(f"posições que subiu desde {antes.dia}", subiu, d,
                                    "calculado aqui", hoje.dia))  # fmt: skip
                motivo.append(f"{'subiu' if subiu > 0 else 'caiu'} {abs(subiu)} posições")
        dias = len({f.dia for f in fotos.get(d.id, [])})
        if dias > 1:
            pontos += min(dias, 14)
            numeros.append(_num("dias diferentes no ranking", dias, d, "calculado aqui", hoje.dia))
        if hoje.valor is not None and d.fonte == "google-trends":
            numeros.append(_num("buscas no Google (faixa)", hoje.extra.get("trafego_texto"), d,
                                "publicado pela fonte (faixa aproximada)", hoje.dia))  # fmt: skip
        if hoje.valor is not None and hoje.evidencia == "estimado pela fonte":
            moeda = hoje.moeda or ""
            numeros.append(_num(f"{hoje.valor_rotulo} ({moeda})", hoje.valor, d,
                                "estimado pela fonte", hoje.dia))  # fmt: skip
        if hoje.vendas_estimadas is not None:
            numeros.append(_num("itens vendidos (30 dias)", hoje.vendas_estimadas, d,
                                hoje.evidencia, hoje.dia))  # fmt: skip
        if d.fonte in FONTES_TIKTOK_SHOP:
            pontos += 15
            motivo.append("vende no TikTok Shop")
        if hoje.avaliacoes is not None:
            numeros.append(_num("avaliações", hoje.avaliacoes, d, "publicado pela fonte", hoje.dia))
            pontos += min(math.log10(max(hoje.avaliacoes, 1)), 5)
        if hoje.preco is not None:
            numeros.append(_num(f"preço ({hoje.moeda})", hoje.preco, d, "publicado pela fonte",
                                hoje.dia))  # fmt: skip
        if (
            d.fonte == "mercadolivre-tendencias"
            and (hoje.extra or {}).get("lista") == "increasedSearchGrowthTrends"
        ):
            pontos += 10
            motivo.append("entre as buscas que mais cresceram no Mercado Livre")
        rep = repeticoes(d, descobertas, indice)
        if rep["outras_fontes"]:
            pontos += 15 * len(rep["outras_fontes"])
            numeros.append(_num("outras fontes onde aparece", len(rep["outras_fontes"]), d,
                                "calculado aqui", hoje.dia))  # fmt: skip
            motivo.append(f"aparece também em {', '.join(rep['outras_fontes'][:3])}")
        if (d.primeira_vez_em and dias == 1 and antes is None and hoje.posicao
                and hoje.posicao <= 10 and _ja_havia_fonte(d, descobertas)):  # fmt: skip
            pontos += 8
            motivo.append("novo no top 10 hoje")
        linhas.append({
            "id": d.id, "tipo": d.tipo, "titulo": d.titulo, "nicho": d.nicho, "pais": d.pais,
            "fonte": _fonte(d), "categoria": d.categoria, "link": d.link,
            "miniatura": d.miniatura_arquivo or d.miniatura_url, "pontos": round(pontos, 1),
            "motivo": "; ".join(motivo), "numeros": numeros, "repeticao": rep,
            "estado": d.estado, "dia": hoje.dia, "acao": acao_de_produto(d, hoje),
        })  # fmt: skip
    linhas.sort(key=lambda x: (-x["pontos"], x["titulo"]))
    return linhas[:limite]


def acao_de_produto(d: Descoberta, hoje: FotoDiaria) -> dict[str, Any]:
    """O dado pronto para o botão "criar oferta" (nada é criado sozinho)."""
    acao: dict[str, Any] = {
        "tipo": "criar_oferta", "nome": d.titulo[:120], "preco": hoje.preco,
        "moeda": hoje.moeda or None, "link": d.link, "fonte": _fonte(d), "nicho": d.nicho,
        "descoberta_id": d.id,
        "preco_rotulo": "publicado pela fonte" if hoje.preco is not None else None,
    }  # fmt: skip
    if hoje.vendas_estimadas is not None:
        acao["vendas_30_dias"] = hoje.vendas_estimadas
        acao["vendas_rotulo"] = hoje.evidencia  # "estimado pela fonte" quando for o caso
    if hoje.evidencia == "estimado pela fonte" and hoje.valor is not None:
        acao["valor_estimado"] = {"valor": hoje.valor, "rotulo": "estimado pela fonte",
                                  "o_que_e": hoje.valor_rotulo}  # fmt: skip
    if d.tipo == "busca":
        acao["observacao"] = ("é uma busca em alta, não um produto: escolha o produto exato "
                              "(e o link de afiliado) antes de criar a oferta")  # fmt: skip
    return acao


def _ja_havia_fonte(d: Descoberta, todas: list[Descoberta]) -> bool:
    """'Novo no top' só faz sentido se a fonte já tinha sido varrida antes de hoje."""
    return any(o.fonte == d.fonte and o.pais == d.pais and o.primeira_vez_em < d.primeira_vez_em
               for o in todas)  # fmt: skip


# ---------------------------------------------------------------- vídeos para modelar


def videos_para_modelar(
    descobertas: list[Descoberta],
    fotos: dict[str, list[FotoDiaria]],
    limite: int = 30,
    agora: datetime | None = None,
) -> list[dict[str, Any]]:
    agora = agora or datetime.now(UTC)
    grupos: dict[str, list[tuple[Descoberta, FotoDiaria | None, FotoDiaria | None]]] = defaultdict(
        list
    )
    for d in descobertas:
        if d.tipo != "video":
            continue
        hoje, antes = _hoje_e_antes(fotos.get(d.id, []))
        if hoje is None:
            continue
        grupos[(d.meta or {}).get("grupo") or d.autor or d.fonte].append((d, hoje, antes))
    linhas: list[dict[str, Any]] = []
    for grupo, membros in grupos.items():
        notas = pontuar([(h.visualizacoes, d.publicado_em) for d, h, _ in membros], agora)
        for (d, hoje, antes), nota in zip(membros, notas, strict=True):
            assert hoje is not None
            numeros = []
            if hoje.visualizacoes is not None:
                numeros.append(_num("visualizações", hoje.visualizacoes, d,
                                    "publicado pela fonte", hoje.dia))  # fmt: skip
            if nota.vezes_a_mediana is not None:
                numeros.append(_num("vezes a mediana do grupo", nota.vezes_a_mediana, d,
                                    "calculado aqui", hoje.dia))  # fmt: skip
            if hoje.curtidas is not None:
                numeros.append(_num("curtidas", hoje.curtidas, d, "publicado pela fonte", hoje.dia))
            if hoje.dias_no_ar is not None:
                numeros.append(_num("dias no ar", hoje.dias_no_ar, d, "calculado aqui", hoje.dia))
            ganho = None  # visualizações a mais POR DIA desde a leitura anterior
            if antes and antes.visualizacoes is not None and hoje.visualizacoes is not None:
                # o rodízio lê cada perfil a cada 2 a 5 dias: divide pelo intervalo de verdade
                total = hoje.visualizacoes - antes.visualizacoes
                ganho = round(total / _dias_entre(antes.dia, hoje.dia))
                numeros.append(_num(f"visualizações a mais desde {antes.dia}", total, d,
                                    "calculado aqui", hoje.dia))  # fmt: skip
                numeros.append(_num(f"visualizações a mais por dia desde {antes.dia}", ganho, d,
                                    "calculado aqui", hoje.dia))  # fmt: skip
            duracao = (d.meta or {}).get("duracao")
            curto = duracao is not None and duracao <= MAX_DURACAO_CURTO_S
            vezes = nota.vezes_a_mediana or 0.0
            views = hoje.visualizacoes or 0
            pontos = min(math.log2(vezes), 4) * 12 if vezes > 1 else 0
            pontos += min(math.log10(max(views, 1)), 8) * 4
            pontos += 8 if curto else 0
            longo = duracao is not None and duracao > MAX_DURACAO_MODELAVEL_S
            if longo:
                pontos -= 25  # vídeo longo (resenha, vlog) não é formato de vídeo curto de venda
            if ganho and ganho > 0:
                pontos += min(math.log10(ganho), 7) * 3
            if hoje.dias_no_ar is not None and hoje.dias_no_ar < 2:
                pontos -= 6  # menos de 48 h: ainda não provou
            motivo = []
            if hoje.vendas_estimadas:  # vídeo de TikTok Shop com venda atribuída (EchoTik)
                numeros.append(_num("vendas atribuídas ao vídeo", hoje.vendas_estimadas, d,
                                    hoje.evidencia, hoje.dia))  # fmt: skip
                if hoje.valor is not None:
                    numeros.append(_num(f"{hoje.valor_rotulo} ({hoje.moeda})", hoje.valor, d,
                                        hoje.evidencia, hoje.dia))  # fmt: skip
                pontos += min(math.log10(max(hoje.vendas_estimadas, 1)), 6) * 5
                vendas = f"{round(hoje.vendas_estimadas):,}".replace(",", ".")
                motivo.append(f"vendeu cerca de {vendas} unidades ({hoje.evidencia})")
            if nota.selo == "estourou":
                motivo.append(f"{vezes:g}× a mediana de {nome_do_grupo(grupo)}")
            elif nota.selo == "acima_do_normal":
                motivo.append(f"{vezes:g}× a mediana (acima do normal)")
            if curto:
                motivo.append(f"curto ({duracao:.0f} s)")
            elif longo:
                motivo.append(f"longo ({duracao / 60:.0f} min): serve de ideia, não de molde")
            if ganho and antes is not None:
                numero = f"{ganho:,}".replace(",", ".")
                motivo.append(f"+{numero} visualizações por dia, desde {_dia_br(antes.dia)}")
            linhas.append({
                "id": d.id, "titulo": d.titulo, "autor": d.autor, "nicho": d.nicho,
                "pais": d.pais, "fonte": _fonte(d), "grupo": grupo, "link": d.link,
                "miniatura": d.miniatura_arquivo or d.miniatura_url,
                "visualizacoes": hoje.visualizacoes, "vezes_a_mediana": nota.vezes_a_mediana,
                "selo": nota.selo, "duracao": duracao, "curto": curto, "longo": longo,
                "publicado_em": d.publicado_em.isoformat() if d.publicado_em else None,
                "pontos": round(pontos, 1), "motivo": "; ".join(motivo) or nota.motivo,
                "numeros": numeros, "estado": d.estado, "dia": hoje.dia,
                "acao": {"tipo": "modelar_video", "url": d.link, "duracao_s": duracao,
                         "titulo": d.titulo[:120], "descoberta_id": d.id,
                         "plataforma": (d.meta or {}).get("plataforma"),
                         "rota": f"/api/inteligencia/descobertas/{d.id}/modelar"},
            })  # fmt: skip
    linhas.sort(key=lambda x: (-x["pontos"], -(x["visualizacoes"] or 0)))
    return linhas[:limite]


def nome_do_grupo(grupo: str) -> str:
    """Nome de gente para o motivo: o endereço cru do perfil vira `@perfil` (ou o nome do canal)."""
    texto = str(grupo or "").strip()
    if "://" not in texto:
        return texto
    caminho = texto.split("://", 1)[1].split("?", 1)[0].split("#", 1)[0].rstrip("/")
    pedacos = [p for p in caminho.split("/")[1:] if p]
    if not pedacos:
        return caminho.split("/", 1)[0].removeprefix("www.")
    arroba = next((p for p in pedacos if p.startswith("@")), None)
    return arroba or pedacos[-1]


def por_nicho(videos: list[dict[str, Any]], *, por_grupo: int = 3,
              so_curtos: bool = True) -> dict[str, list[dict[str, Any]]]:  # fmt: skip
    """Os melhores vídeos escalados de cada nicho (só curtos, até 90 s, por padrão)."""
    grupos: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for v in videos:
        if so_curtos and not v["curto"]:
            continue
        if v.get("selo") not in ("estourou", "acima_do_normal"):
            continue
        if len(grupos[v["nicho"]]) < por_grupo:
            grupos[v["nicho"]].append(v)
    return dict(grupos)


# ---------------------------------------------------------------- nichos


def nichos_sugeridos(produtos: list[dict[str, Any]], videos: list[dict[str, Any]],
                     limite: int = 12) -> list[dict[str, Any]]:  # fmt: skip
    por_nicho: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "produtos": [], "buscas": [], "videos": [], "paises": set()})  # fmt: skip
    for p in produtos:
        if p["nicho"] == OUTRO:
            continue
        chave = "produtos" if p["tipo"] == "produto" else "buscas"
        por_nicho[p["nicho"]][chave].append(p)
        por_nicho[p["nicho"]]["paises"].add(p["pais"])
    for v in videos:
        if v["nicho"] == OUTRO or v.get("selo") not in ("estourou", "acima_do_normal"):
            continue
        por_nicho[v["nicho"]]["videos"].append(v)
        por_nicho[v["nicho"]]["paises"].add(v["pais"])
    linhas = []
    for nicho, g in por_nicho.items():
        n_prod, n_busca, n_vid = len(g["produtos"]), len(g["buscas"]), len(g["videos"])
        views = sum(v["visualizacoes"] or 0 for v in g["videos"])
        repetidos = [p for p in g["produtos"] + g["buscas"] if p["repeticao"]["outras_fontes"]]
        # Produto que já vende no TikTok Shop (o canal principal) pesa muito mais.
        n_tts = sum(1 for x in g["produtos"] if "TikTok Shop" in x["fonte"])
        pontos = (
            n_tts * 25
            + n_prod * 3
            + n_busca * 4
            + n_vid * 6
            + len(repetidos) * 8
            + (math.log10(views) * 3 if views > 0 else 0)
        )
        motivo = []
        numeros = []
        if n_prod:
            exemplo = g["produtos"][0]
            motivo.append(
                f"{n_prod} produtos no top de mais vendidos (ex.: {exemplo['titulo'][:60]})"
            )
            numeros.append({"nome": "produtos no top", "valor": n_prod,
                            "fonte": ", ".join(sorted({x["fonte"] for x in g["produtos"]})),
                            "evidencia": "calculado aqui"})  # fmt: skip
        if n_busca:
            motivo.append(f"{n_busca} buscas em alta (ex.: '{g['buscas'][0]['titulo'][:40]}')")
            numeros.append({"nome": "buscas em alta", "valor": n_busca,
                            "fonte": ", ".join(sorted({b["fonte"] for b in g["buscas"]})),
                            "evidencia": "calculado aqui"})  # fmt: skip
        if n_vid:
            motivo.append(f"{n_vid} vídeos acima do normal somando {views:,} visualizações"
                          .replace(",", "."))  # fmt: skip
            numeros.append({"nome": "visualizações dos vídeos acima do normal", "valor": views,
                            "fonte": ", ".join(sorted({v["fonte"] for v in g["videos"]})),
                            "evidencia": "publicado pela fonte (soma calculada aqui)"})  # fmt: skip
        if repetidos:
            motivo.append(f"{len(repetidos)} itens aparecem em mais de uma fonte")
        formato = FORMATO_POR_NICHO.get(nicho, FORMATO_PADRAO)
        linhas.append({
            "nicho": nicho, "pontos": round(pontos, 1), "paises": sorted(g["paises"]),
            "motivo": "; ".join(motivo), "numeros": numeros, "formato": formato,
            "acao": {"tipo": "criar_projeto", "nicho": nicho, "formato": formato,
                     "paises": sorted(g["paises"])},
            "exemplos_produtos": [p["titulo"][:80] for p in (g["produtos"] + g["buscas"])[:4]],
            "exemplos_videos": [{"titulo": v["titulo"][:80], "link": v["link"],
                                 "visualizacoes": v["visualizacoes"]} for v in g["videos"][:3]],
        })  # fmt: skip
    linhas.sort(key=lambda x: -x["pontos"])
    return linhas[:limite]


# ---------------------------------------------------------------- tudo junto


def ranking(
    *, pais: str | None = None, nicho: str | None = None, limite: int = 30
) -> dict[str, Any]:
    descobertas, fotos = _carregar()
    descobertas, sairam = ainda_valem(descobertas, fotos)
    if pais:
        descobertas = [d for d in descobertas if d.pais == pais.upper()]
    produtos = produtos_em_alta(descobertas, fotos, limite=200)
    todos_videos = videos_para_modelar(descobertas, fotos, limite=1000)
    # "Vídeos escalados para modelar" = só vídeo curto (até 90 s). Longo serve de ideia.
    videos = [v for v in todos_videos if v["curto"]]
    ideias_longas = [v for v in todos_videos if not v["curto"]][:10]
    nichos = nichos_sugeridos(produtos, videos)
    if nicho:
        alvo = sem_acento(nicho)
        produtos = [p for p in produtos if sem_acento(p["nicho"]) == alvo]
        videos = [v for v in videos if sem_acento(v["nicho"]) == alvo]
    ultimo_dia = max((f[-1].dia for f in fotos.values() if f), default=None)
    return {
        "gerado_em": datetime.now(UTC).isoformat(),
        "ultimo_dia_com_dados": ultimo_dia,
        "produtos_em_alta": produtos[:limite],
        "videos_para_modelar": videos[:limite],
        "nichos_sugeridos": nichos,
        "videos_por_nicho": por_nicho(videos),
        "ideias_em_videos_longos": ideias_longas,
        "sairam_do_ranking": sairam,
        "como_ler": (
            "pontos = soma simples dos sinais (posição, subida, persistência, repetição entre "
            "fontes, vezes a mediana, visualizações). Compare itens entre si; não é venda real. "
            "Só entra o que veio na leitura mais recente da sua lista; o resto saiu do ranking."
        ),
    }


# ---------------------------------------------------------------- resumo da tela inicial


def _uma_frase(motivo: str, partes: int = 2) -> str:
    frase = "; ".join(p for p in (motivo or "").split("; ")[:partes] if p)
    return (frase[:1].upper() + frase[1:] + ".") if frase else ""


def situacao_das_fontes(ultima: dict[str, Any] | None) -> dict[str, Any]:
    """Quantas fontes funcionaram na última varredura, quantas estão barradas e quantas
    esperam chave do dono (as pagas e as instáveis ficam à parte)."""
    from fabrica.inteligencia import fontes as F

    resultado = (ultima or {}).get("resultado") or {}
    automaticas = {f.id for f in F.que_funcionam()}
    detalhe = []
    for fonte in F.FONTES:
        respostas = [r.get("situacao") for k, r in resultado.items()
                     if k.startswith(f"{fonte.id}:") and isinstance(r, dict)]  # fmt: skip
        if fonte.id in automaticas or respostas:
            if any(r in ("ok", "vazia") for r in respostas):
                situacao = "funcionando"
            elif "barrado" in respostas:
                situacao = "barrada"
            elif "precisa_de_chave" in respostas:
                situacao = "esperando_chave"
            elif respostas:
                situacao = "com_erro"
            else:
                situacao = "nao_varrida"
        elif fonte.situacao == F.PRECISA_DE_CHAVE:
            situacao = "esperando_chave"
        elif fonte.situacao == F.BARRADO:
            situacao = "barrada"
        elif fonte.situacao == F.PAGO:
            situacao = "paga"
        else:
            situacao = "instavel"
        detalhe.append({"id": fonte.id, "nome": fonte.nome, "situacao": situacao})
    contagem = defaultdict(int)
    for d in detalhe:
        contagem[d["situacao"]] += 1
    return {"funcionando": contagem["funcionando"], "barradas": contagem["barrada"],
            "esperando_chave": contagem["esperando_chave"], "com_erro": contagem["com_erro"],
            "nao_varridas": contagem["nao_varrida"], "pagas": contagem["paga"],
            "instaveis": contagem["instavel"], "detalhe": detalhe}  # fmt: skip


def resumo(*, nichos: int = 3, produtos: int = 5, videos: int = 5) -> dict[str, Any]:
    """Para a tela inicial: os melhores nichos, produtos em alta e vídeos para modelar que
    ainda valem (só o que veio na leitura mais recente da sua lista), cada um com o motivo em
    uma frase e a ``acao`` pronta para o botão; mais a última varredura e as fontes."""
    from fabrica.inteligencia.varredura import ultimas_varreduras

    rank = ranking(limite=60)
    so_produtos = [p for p in rank["produtos_em_alta"] if p["tipo"] == "produto"]
    buscas = [p for p in rank["produtos_em_alta"] if p["tipo"] != "produto"]
    lista_produtos = (so_produtos + buscas)[:produtos]
    terminadas = [v for v in ultimas_varreduras(10) if v["terminada_em"]]
    ultima = terminadas[0] if terminadas else None
    return {
        "ultima_varredura": ({"id": ultima["id"], "terminada_em": ultima["terminada_em"],
                              "situacao": ultima["situacao"]} if ultima else None),
        "ultimo_dia_com_dados": rank["ultimo_dia_com_dados"],
        "fontes": situacao_das_fontes(ultima),
        "nichos": [{"nicho": n["nicho"], "motivo": _uma_frase(n["motivo"]),
                    "formato": n["formato"], "paises": n["paises"], "pontos": n["pontos"],
                    "acao": n["acao"]} for n in rank["nichos_sugeridos"][:nichos]],
        "produtos": [{"id": p["id"], "titulo": p["titulo"], "tipo": p["tipo"],
                      "nicho": p["nicho"], "fonte": p["fonte"], "miniatura": p["miniatura"],
                      "motivo": _uma_frase(p["motivo"]) or f"em alta em {p['fonte']}.",
                      "pontos": p["pontos"], "acao": p["acao"]} for p in lista_produtos],
        "videos": [{"id": v["id"], "titulo": v["titulo"], "autor": v["autor"],
                    "nicho": v["nicho"], "fonte": v["fonte"], "miniatura": v["miniatura"],
                    "visualizacoes": v["visualizacoes"], "duracao": v["duracao"],
                    "motivo": _uma_frase(v["motivo"]), "pontos": v["pontos"],
                    "acao": v["acao"]} for v in rank["videos_para_modelar"][:videos]],
        "sairam_do_ranking": rank["sairam_do_ranking"],
    }  # fmt: skip

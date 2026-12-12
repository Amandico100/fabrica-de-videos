"""Copy dos formatos de loja: 3 variações de gancho + narração + textos de tela + chamada
final + legenda de postagem com hashtags, em português do Brasil.

Três jeitos de escrever, todos na mesma capacidade (`text.copy`) e no mesmo formato de saída:
- `copy-modelo` (campeão, grátis, nesta máquina): monta as 3 variações com modelos de frase do
  R23 (preço, curiosidade, POV/identificação) e os dados da oferta. Não é IA: rótulo montagem.
- `openai-copy` / `claude-copy` (candidatos, pagos por token): a IA escreve as 3 variações
  seguindo as regras do R23 (gancho nos 2 primeiros segundos, sem promessa enganosa, sem
  depoimento inventado, sem número sem fonte, sem "cura").
- Copy escrita pelo dono (`copy_pronta` no trabalho; `copy_editada` editada na prévia antes de
  criar o trabalho ou numa refação): qualquer provedor devolve o texto dele sem chamar nada
  pago; rótulo "externo" (texto do dono, não IA). Refazer a copy só com uma nota apaga a
  edição e volta a chamar quem escreve (`engine.redo_task`).

Toda copy passa pela MESMA conferência (`validar_copy`), venha de onde vier.

Saídas da etapa:
- `roteiro`: versão legível para o portão de texto do painel (mesmo formato do roteiro);
- `copy`: tudo, estruturado (as receitas leem daqui);
- `fala1`..`fala3`: {"texto": narração da variação} (a etapa de voz lê daqui).
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from fabrica.db import Evidence
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult

CAP_COPY = Cap.COPY
FORMATOS = ("produto_narrado", "achadinhos")
VARIACOES = 3
GANCHO_MAX_PALAVRAS = 8
TEXTO_TELA_MAX_PALAVRAS = 7
ITENS_MIN, ITENS_MAX = 3, 7
DURACAO_MIN_S, DURACAO_MAX_S = 12, 30
# Faixa de letras por segundo de fala em português (narração de rede social).
LETRAS_POR_SEGUNDO = (10, 18)
HASHTAGS_MIN, HASHTAGS_MAX = 3, 8
AVISO_PUBLI = "#publi"  # guia do CONAR: post de afiliado leva aviso de publicidade

# Promessas proibidas (regras das redes, CONAR e R23). Comparação sem acento e em minúsculas.
PROIBIDAS = (
    (r"garantid", "promessa de resultado garantido"),
    (r"100\s*%", "promessa de 100%"),
    (r"\bcura", "promessa de cura"),
    (r"\bcurar\b", "promessa de cura"),
    (r"milagr", "promessa milagrosa"),
    (r"sem esforco", "promessa 'sem esforço'"),
    (r"resultado imediato", "promessa de resultado imediato"),
    (r"emagrec", "promessa de emagrecimento"),
    (r"anvisa", "selo ou aprovação que não foi informada"),
    (r"recomendad[oa] por medic", "recomendação médica inventada"),
    (r"(minhas?|meus|nossas?|nossos) clientes", "depoimento ou cliente inventado"),
    (r"antes e depois", "antes e depois (só com filmagem real, e a máquina não confere isso)"),
)


class CopyInvalida(ValueError):
    """A copy não passou na conferência (o motivo diz o que corrigir)."""


# ------------------------------------------------------------------ texto


def _sem_acento(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn"
    )


def palavras(texto: str) -> list[str]:
    return [p for p in str(texto or "").split() if re.search(r"\w", p)]


def cortar_palavras(texto: str, limite: int) -> str:
    partes = str(texto or "").split()
    if len(partes) <= limite:
        return " ".join(partes)
    return " ".join(partes[:limite]).rstrip(",;:.") + "…"


def linhas(texto: Any) -> list[str]:
    """Texto com um item por linha (ou lista) → itens limpos, sem marcadores."""
    itens = [str(t) for t in texto] if isinstance(texto, list) else str(texto or "").splitlines()
    limpos = []
    for item in itens:
        item = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", item).strip()
        if item:
            limpos.append(item)
    return limpos


def promessa_proibida(texto: str) -> str | None:
    base = _sem_acento(texto)
    for padrao, motivo in PROIBIDAS:
        if re.search(padrao, base):
            return motivo
    return None


def _numeros(texto: str) -> list[str]:
    return re.findall(r"\d+(?:[.,]\d+)*", texto)


def numeros_sem_fonte(texto: str, fontes: str, *, contagem_max: int = 10) -> list[str]:
    """Números do texto que não aparecem nos dados da oferta (contagens até 10 valem)."""
    conhecidos = {n.replace(".", "").replace(",", "") for n in _numeros(fontes)}
    faltam = []
    for numero in _numeros(texto):
        limpo = numero.replace(".", "").replace(",", "")
        if limpo in conhecidos:
            continue
        if "," not in numero and "." not in numero and int(limpo) <= contagem_max:
            continue
        faltam.append(numero)
    return faltam


_PRECO = re.compile(r"R\$\s*(\d[\d.,]*)")


def centavos(texto: Any) -> int | None:
    """'R$ 1.299,90' / '49,9' / '49.90' / 49.9 -> centavos (None = não é preço)."""
    if isinstance(texto, int | float) and not isinstance(texto, bool):
        return round(float(texto) * 100)
    achado = _PRECO.search(str(texto or ""))
    bruto = (achado.group(1) if achado else str(texto or "").strip()).rstrip(".,")
    if not bruto or not re.fullmatch(r"\d[\d.,]*", bruto):
        return None
    if "," in bruto:
        inteiro, decimal = bruto.rsplit(",", 1)
        inteiro = inteiro.replace(".", "")
    elif "." in bruto and len(bruto.rsplit(".", 1)[1]) != 3:
        inteiro, decimal = bruto.rsplit(".", 1)
    else:
        inteiro, decimal = bruto.replace(".", ""), "0"
    try:
        return int(inteiro or "0") * 100 + round(int((decimal + "00")[:2]))
    except ValueError:
        return None


def _reais(valor: int) -> str:
    return f"R$ {valor // 100},{valor % 100:02d}"


def conferir_precos(texto: str, oferta: dict[str, Any]) -> None:
    """Achado E9: todo preço escrito na copy ("R$ ...") tem de ser igual ao da oferta (ou ao
    de um dos produtos dos achadinhos). Vale para a copy do dono, editada ou da IA."""
    citados = [c for c in (centavos(m.group(0)) for m in _PRECO.finditer(texto)) if c is not None]
    if not citados:
        return
    fontes = [oferta.get("preco"), *[i.get("preco") for i in oferta.get("itens") or []]]
    permitidos = {c for c in (centavos(f) for f in fontes if f) if c is not None}
    for citado in citados:
        if citado in permitidos:
            continue
        if not permitidos:
            raise CopyInvalida(
                f"a copy cita o preço {_reais(citado)}, mas a oferta não tem preço: informe o "
                "preço na oferta (ou tire o preço da copy)"
            )
        oficial = " ou ".join(_reais(p) for p in sorted(permitidos))
        raise CopyInvalida(
            f"o preço da sua copy ({_reais(citado)}) é diferente do da oferta ({oficial}); "
            "corrija o preço"
        )


# ------------------------------------------------------------------ oferta


def oferta_dos_params(params: dict[str, Any]) -> dict[str, Any]:
    """Os dados da oferta que a copy pode usar (só o que o dono informou)."""
    formato = str(params.get("formato") or "produto_narrado")
    if formato not in FORMATOS:
        raise NotCharged(f"formato '{formato}' não existe: use {' ou '.join(FORMATOS)}")
    oferta: dict[str, Any] = {"formato": formato}
    for nome in ("produto", "nome_curto", "preco", "chamada_final", "publico", "nicho", "tema",
                 "detalhes", "tom"):  # fmt: skip
        valor = " ".join(str(params.get(nome) or "").split())
        if valor:
            oferta[nome] = valor
    beneficios = linhas(params.get("beneficios"))
    if beneficios:
        oferta["beneficios"] = beneficios
    proibido = linhas(params.get("nao_pode_dizer"))
    if proibido:  # da oferta (SPEC-020): frases que a copy nunca pode dizer
        oferta["nao_pode_dizer"] = proibido
    if formato == "achadinhos":
        itens = itens_dos_params(params)
        oferta["itens"] = itens
    elif not oferta.get("produto"):
        raise NotCharged("diga o nome do produto (campo 'produto')")
    return oferta


def itens_dos_params(params: dict[str, Any]) -> list[dict[str, str]]:
    """Achadinhos: uma linha por produto, "Nome | benefício | preço" (benefício e preço
    opcionais). Também aceita a lista pronta em `itens`."""
    brutos = params.get("itens")
    itens: list[dict[str, str]] = []
    if isinstance(brutos, list) and brutos and isinstance(brutos[0], dict):
        for b in brutos:
            nome = " ".join(str(b.get("nome") or "").split())
            if nome:
                itens.append({k: " ".join(str(v).split()) for k, v in b.items() if v})
    else:
        for linha in linhas(params.get("produtos")):
            partes = [p.strip() for p in linha.split("|")]
            item = {"nome": partes[0]}
            if len(partes) > 1 and partes[1]:
                item["beneficio"] = partes[1]
            if len(partes) > 2 and partes[2]:
                item["preco"] = partes[2]
            if len(partes) > 3 and partes[3]:
                item["trecho"] = partes[3]
            itens.append(item)
    if not ITENS_MIN <= len(itens) <= ITENS_MAX:
        raise NotCharged(
            f"achadinhos precisa de {ITENS_MIN} a {ITENS_MAX} produtos, um por linha no campo "
            f"'produtos' (veio {len(itens)})"
        )
    return itens


def texto_das_fontes(oferta: dict[str, Any]) -> str:
    """Tudo o que o dono informou, numa string (fonte dos números permitidos)."""
    return json.dumps(oferta, ensure_ascii=False)


def duracao_alvo(params: dict[str, Any]) -> tuple[float, float]:
    """Faixa de duração da narração. Achadinhos: ~3 s por produto + abertura e chamada."""
    if str(params.get("formato") or "") == "achadinhos":
        n = len(itens_dos_params(params))
        return 2.0 * n + 3.5, 4.0 * n + 6.0
    alvo = params.get("duracao_alvo_s")
    if alvo in (None, ""):
        return float(DURACAO_MIN_S), float(DURACAO_MAX_S)
    try:
        valor = float(alvo)
    except (TypeError, ValueError):
        raise NotCharged(f"'duracao_alvo_s' precisa ser um número (veio {alvo!r})") from None
    if not DURACAO_MIN_S <= valor <= DURACAO_MAX_S:
        raise NotCharged(
            f"'duracao_alvo_s' precisa estar entre {DURACAO_MIN_S} e {DURACAO_MAX_S} segundos"
        )
    return max(DURACAO_MIN_S, valor - 4), min(DURACAO_MAX_S, valor + 4)


# ------------------------------------------------------------------ conferência


def _normalizar_hashtags(valor: Any, publi: bool) -> list[str]:
    brutas = valor if isinstance(valor, list) else str(valor or "").split()
    tags: list[str] = []
    for tag in brutas:
        tag = re.sub(r"\s+", "", str(tag))
        if not tag:
            continue
        tag = tag if tag.startswith("#") else f"#{tag}"
        if tag.lower() not in {t.lower() for t in tags}:
            tags.append(tag)
    if publi and AVISO_PUBLI not in {t.lower() for t in tags}:
        tags.append(AVISO_PUBLI)
    return tags


def validar_variacao(
    var: dict[str, Any],
    oferta: dict[str, Any],
    *,
    faixa_s: tuple[float, float] | None,
    conferir_numeros: bool = True,
    publi: bool = True,
) -> dict[str, Any]:
    """Confere e normaliza UMA variação. Erro = CopyInvalida com o que corrigir."""
    formato = oferta["formato"]
    gancho = " ".join(str(var.get("gancho_tela") or "").split())
    if not gancho:
        raise CopyInvalida("a variação veio sem gancho de tela")
    if len(palavras(gancho)) > GANCHO_MAX_PALAVRAS:
        raise CopyInvalida(
            f"o gancho '{gancho}' tem {len(palavras(gancho))} palavras; o máximo é "
            f"{GANCHO_MAX_PALAVRAS} (precisa ser lido em 2 segundos)"
        )
    falas = [" ".join(str(f).split()) for f in var.get("falas") or []]
    falas = [f for f in falas if f]
    textos = [" ".join(str(t).split()) for t in var.get("textos_de_tela") or []]
    if formato == "achadinhos":
        esperado = len(oferta["itens"]) + 2
        if len(falas) != esperado:
            raise CopyInvalida(
                f"achadinhos com {len(oferta['itens'])} produtos precisa de exatamente "
                f"{esperado} falas (abertura, uma por produto, chamada); vieram {len(falas)}"
            )
    elif not 3 <= len(falas) <= 8:
        raise CopyInvalida(f"a narração precisa de 3 a 8 falas curtas; vieram {len(falas)}")
    if len(textos) != len(falas):
        raise CopyInvalida(
            f"precisa de um texto de tela por fala ({len(falas)}); vieram {len(textos)}"
        )
    textos[0] = gancho  # a primeira tela é sempre o gancho
    for i, texto in enumerate(textos[1:], start=1):
        if len(palavras(texto)) > TEXTO_TELA_MAX_PALAVRAS:
            raise CopyInvalida(
                f"o texto de tela {i + 1} ('{texto}') passa de {TEXTO_TELA_MAX_PALAVRAS} palavras"
            )
    chamada = " ".join(str(var.get("chamada_final") or "").split())
    if not chamada:
        raise CopyInvalida("a variação veio sem chamada final")
    if len(palavras(chamada)) > 10:
        raise CopyInvalida(f"a chamada final '{chamada}' passa de 10 palavras")
    legenda = " ".join(str(var.get("legenda_post") or "").split())
    if not legenda:
        raise CopyInvalida("a variação veio sem legenda de postagem")
    if len(legenda) > 300:
        raise CopyInvalida("a legenda de postagem passa de 300 caracteres")
    hashtags = _normalizar_hashtags(var.get("hashtags"), publi)
    if not HASHTAGS_MIN <= len(hashtags) <= HASHTAGS_MAX + (1 if publi else 0):
        raise CopyInvalida(
            f"use de {HASHTAGS_MIN} a {HASHTAGS_MAX} hashtags (vieram {len(hashtags)})"
        )
    tudo = " ".join([gancho, *falas, *textos, chamada, legenda])
    if motivo := promessa_proibida(tudo):
        raise CopyInvalida(f"a copy tem {motivo}; reescreva sem isso")
    for frase in oferta.get("nao_pode_dizer") or []:
        if _sem_acento(frase) and _sem_acento(frase) in _sem_acento(tudo):
            raise CopyInvalida(f"a copy diz '{frase}', que a oferta proíbe; reescreva sem isso")
    if conferir_numeros and (faltam := numeros_sem_fonte(tudo, texto_das_fontes(oferta))):
        raise CopyInvalida(
            f"a copy cita número que não está nos dados da oferta ({', '.join(faltam)}); "
            "use só números informados (preço, medidas) ou contagens até 10"
        )
    conferir_precos(tudo, oferta)
    narracao = " ".join(falas)
    if faixa_s is not None:
        letras = len(narracao)
        minimo = faixa_s[0] * LETRAS_POR_SEGUNDO[0]
        maximo = faixa_s[1] * LETRAS_POR_SEGUNDO[1]
        if not minimo <= letras <= maximo:
            raise CopyInvalida(
                f"a narração tem {letras} letras; para {faixa_s[0]:g} a {faixa_s[1]:g} segundos "
                f"precisa ter de {minimo:g} a {maximo:g}"
            )
    return {
        "tipo_gancho": " ".join(str(var.get("tipo_gancho") or "livre").split()).lower(),
        "gancho_tela": gancho,
        "falas": falas,
        "textos_de_tela": textos,
        "chamada_final": chamada,
        "legenda_post": legenda,
        "hashtags": hashtags,
        "narracao": narracao,
    }


def validar_copy(
    dados: Any, oferta: dict[str, Any], *, faixa_s: tuple[float, float] | None,
    quantas: int = VARIACOES, conferir_numeros: bool = True, publi: bool = True,
) -> list[dict[str, Any]]:  # fmt: skip
    if not isinstance(dados, dict) or not isinstance(dados.get("variacoes"), list):
        raise CopyInvalida("a resposta não trouxe a lista 'variacoes'")
    brutas = dados["variacoes"]
    if len(brutas) != quantas:
        raise CopyInvalida(f"precisa de exatamente {quantas} variações; vieram {len(brutas)}")
    variacoes = [
        validar_variacao(v, oferta, faixa_s=faixa_s, conferir_numeros=conferir_numeros,
                         publi=publi)
        for v in brutas
    ]  # fmt: skip
    if quantas > 1:
        tipos = [v["tipo_gancho"] for v in variacoes]
        if len(set(tipos)) != len(tipos):
            raise CopyInvalida(f"as variações precisam de tipos de gancho diferentes ({tipos})")
        ganchos = [_sem_acento(v["gancho_tela"]) for v in variacoes]
        primeiras = [_sem_acento(v["falas"][0]) for v in variacoes]
        if len(set(ganchos)) != len(ganchos) or len(set(primeiras)) != len(primeiras):
            raise CopyInvalida("cada variação precisa de gancho e primeira fala diferentes")
    return variacoes


# ------------------------------------------------------------------ modelos de frase (grátis)


def _curto(oferta: dict[str, Any], nome: str | None = None, limite: int = 3) -> str:
    base = nome or oferta.get("nome_curto") or oferta.get("produto") or "produto"
    return cortar_palavras(base, limite).rstrip("…")


def _hashtags_base(oferta: dict[str, Any]) -> list[str]:
    tags = ["#achadinhos", "#tiktokshop", "#comprinhas"]
    for campo in ("nicho", "tema"):
        valor = _sem_acento(str(oferta.get(campo) or ""))
        palavra = re.sub(r"[^a-z0-9]", "", valor.replace("de ", "").replace("da ", ""))
        if palavra:
            tags.append(f"#{palavra[:24]}")
    return tags


def copy_por_modelo(oferta: dict[str, Any]) -> list[dict[str, Any]]:
    """3 variações montadas com modelos de frase do R23 (sem IA). Tipos: preço ou novidade,
    curiosidade e POV/identificação."""
    chamada = oferta.get("chamada_final") or "Toque no carrinho e confira"
    tags = _hashtags_base(oferta)
    preco = oferta.get("preco")
    if oferta["formato"] == "achadinhos":
        itens = oferta["itens"]
        n = len(itens)
        tema = oferta.get("tema") or oferta.get("nicho") or ""
        tema_txt = f" {tema}" if tema else ""
        def cabe(*opcoes: str) -> str:
            return next((o for o in opcoes if len(palavras(o)) <= GANCHO_MAX_PALAVRAS), opcoes[-1])

        aberturas = [
            ("lista", cabe(f"{n} achadinhos{tema_txt} que salvam o dia",
                           f"{n} achadinhos{tema_txt}"),
             f"Separei {n} achadinhos{tema_txt} que fazem diferença de verdade."),
            ("arrependimento", "Devia ter comprado isso antes",
             f"Coisas{tema_txt} que eu devia ter comprado antes. Olha só."),
            ("pov", cabe(f"POV: você achou {n} achadinhos{tema_txt}",
                         f"POV: achei {n} achadinhos{tema_txt}", f"POV: {n} achadinhos{tema_txt}"),
             f"Se você gosta de praticidade, esses {n} vão te ganhar."),
        ]
        variacoes = []
        for tipo, gancho, abertura in aberturas:
            falas, textos = [abertura], [gancho]
            for i, item in enumerate(itens, start=1):
                ben = item.get("beneficio") or "Prático e fácil de usar"
                falas.append(f"Número {i}: {item['nome']}. {ben.rstrip('.')}.")
                # Nome e preço na tela (o formato promete "nome, preço e uma frase"; achado do
                # passeio de 12/12: o preço não aparecia no vídeo). Cabe em 7 palavras.
                preco_item = f" – {item['preco']}" if item.get("preco") else ""
                textos.append(f"{i}. {_curto(oferta, item['nome'], 4)}{preco_item}")
            falas.append(f"{chamada.rstrip('.')}.")
            textos.append(cortar_palavras(chamada, TEXTO_TELA_MAX_PALAVRAS))
            variacoes.append({
                "tipo_gancho": tipo, "gancho_tela": cortar_palavras(gancho, GANCHO_MAX_PALAVRAS),
                "falas": falas, "textos_de_tela": textos, "chamada_final": chamada,
                "legenda_post": f"{n} achadinhos{tema_txt} que valem cada centavo. Qual você "
                "levaria primeiro?",
                "hashtags": tags,
            })  # fmt: skip
        return variacoes
    nome = _curto(oferta)
    beneficios = oferta.get("beneficios") or [f"O {nome} resolve o dia a dia"]
    corpo = [f"{b.rstrip('.')}." for b in beneficios[:4]]
    # Até o limite da tela (7 palavras): com 5, "Quebra o ovo sem deixar casca" virava "Quebra o
    # ovo sem deixar…" no vídeo (achado do passeio de 12/12 nos dados reais).
    telas = [cortar_palavras(b, TEXTO_TELA_MAX_PALAVRAS) for b in beneficios[:4]]
    preco_fala = [f"E sai por {preco}."] if preco else []
    preco_tela = [f"Só {preco}"] if preco else []
    ganchos = [
        ("preco", f"SIM, isso custou só {preco}", f"Sim, esse {nome} custou só {preco}.")
        if preco else
        ("novidade", f"Achei o {nome} que resolve isso", f"Achei o {nome} que resolve isso."),
        ("curiosidade", f"Ninguém fala desse {nome}…", f"Ninguém fala desse {nome}, olha isso."),
        ("pov", f"POV: você achou o {nome} perfeito",
         f"Se você ainda não conhece o {nome}, presta atenção."),
    ]  # fmt: skip
    variacoes = []
    for k, (tipo, gancho, fala0) in enumerate(ganchos):
        # Cada variação abre de um jeito e passa pelos benefícios numa ordem diferente.
        ordem = corpo[k % len(corpo):] + corpo[: k % len(corpo)]
        ordem_tela = telas[k % len(telas):] + telas[: k % len(telas)]
        falas = [fala0, *ordem, *preco_fala, f"{chamada.rstrip('.')}."]
        textos = [gancho, *ordem_tela, *preco_tela, cortar_palavras(chamada, 7)]
        variacoes.append({
            "tipo_gancho": tipo, "gancho_tela": cortar_palavras(gancho, GANCHO_MAX_PALAVRAS),
            "falas": falas, "textos_de_tela": textos, "chamada_final": chamada,
            "legenda_post": f"{_curto(oferta, limite=6)}: {beneficios[0].rstrip('.')}. "
            "Link no carrinho.",
            "hashtags": tags,
        })  # fmt: skip
    return variacoes


def copy_do_dono(params: dict[str, Any], oferta: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Copy escrita pelo dono. `copy_editada` (refação): {"variacoes": [...]} no formato da
    saída. `copy_pronta` (criação): uma fala por linha; a 1ª linha é o gancho."""
    editada = params.get("copy_editada")
    if editada:
        if isinstance(editada, str):
            try:
                editada = json.loads(editada)
            except ValueError:
                raise NotCharged("a copy editada não é um JSON válido") from None
        brutas = editada.get("variacoes") if isinstance(editada, dict) else None
        if not isinstance(brutas, list) or not brutas:
            raise NotCharged("a copy editada precisa de 'variacoes' (lista)")
        return brutas
    pronta = linhas(params.get("copy_pronta"))
    if not pronta:
        return None
    chamada = oferta.get("chamada_final") or pronta[-1]
    gancho = cortar_palavras(pronta[0], GANCHO_MAX_PALAVRAS).rstrip("…")
    textos = [gancho, *(cortar_palavras(f, 6) for f in pronta[1:])]
    return [{
        "tipo_gancho": "do dono", "gancho_tela": gancho, "falas": pronta,
        "textos_de_tela": textos, "chamada_final": cortar_palavras(chamada, 10),
        "legenda_post": " ".join(oferta.get("beneficios", [])[:1]) or pronta[0],
        "hashtags": _hashtags_base(oferta),
    }]  # fmt: skip


# ------------------------------------------------------------------ saída


def gravar_saidas(
    workdir: Path, oferta: dict[str, Any], variacoes: list[dict[str, Any]], origem: str
) -> dict[str, Path]:
    workdir.mkdir(parents=True, exist_ok=True)
    copy = {"formato": oferta["formato"], "idioma": "pt-BR", "origem": origem,
            "oferta": oferta, "variacoes": variacoes}  # fmt: skip
    saidas: dict[str, Path] = {}
    # Versão legível para o portão de texto do painel (mesmo formato do roteiro). O painel
    # mostra o número da cena e "Imagem:" para `descricao_visual`: aqui o número diz a
    # variação ("1.2" = variação 1, fala 2), a descrição fica vazia (não aparece) e a legenda
    # do post entra como uma última linha "1.P" de cada variação.
    cenas = []
    for k, var in enumerate(variacoes, start=1):
        for i, (fala, tela) in enumerate(zip(var["falas"], var["textos_de_tela"], strict=True)):
            prefixo = f"Variação {k} (gancho {var['tipo_gancho']}): " if i == 0 else ""
            cenas.append({"numero": f"{k}.{i + 1}", "fala": prefixo + fala,
                          "descricao_visual": "", "texto_de_tela": tela,
                          "variacao": k})  # fmt: skip
        cenas.append({"numero": f"{k}.P", "variacao": k, "descricao_visual": "",
                      "fala": f"Legenda do post: {var['legenda_post']} "
                      f"{' '.join(var['hashtags'])}", "texto_de_tela": ""})  # fmt: skip
    roteiro = {
        "base": f"copy de loja ({origem}), {len(variacoes)} variação(ões)",
        "cenas": cenas,
        "chamada_final": " | ".join(dict.fromkeys(v["chamada_final"] for v in variacoes)),
        "texto": variacoes[0]["narracao"],
    }
    for nome, dados in (("roteiro", roteiro), ("copy", copy)):
        caminho = workdir / f"{nome}.json"
        caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
        saidas[nome] = caminho
    for k, var in enumerate(variacoes, start=1):
        caminho = workdir / f"fala{k}.json"
        caminho.write_text(json.dumps({"texto": var["narracao"], "variacao": k},
                                      ensure_ascii=False), encoding="utf-8")  # fmt: skip
        saidas[f"fala{k}"] = caminho
    return saidas


def ler_copy(path: Path) -> dict[str, Any]:
    try:
        dados = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ProviderError(f"não consegui ler a copy ({exc}); refaça a etapa da copy") from exc
    if not isinstance(dados, dict) or not dados.get("variacoes"):
        raise ProviderError("a copy não tem variações; refaça a etapa da copy")
    return dados


def _com_dono(ctx: RunContext, oferta: dict[str, Any]) -> RunResult | None:
    """Copy do dono: conferida e gravada sem chamar nada pago (rótulo externo)."""
    brutas = copy_do_dono(ctx.params, oferta)
    if brutas is None:
        return None
    try:
        variacoes = validar_copy({"variacoes": brutas}, oferta, faixa_s=None, quantas=len(brutas),
                                 conferir_numeros=False,
                                 publi=bool(ctx.params.get("aviso_publi", True)))  # fmt: skip
    except CopyInvalida as exc:
        raise NotCharged(f"a sua copy não passou na conferência: {exc}") from None
    saidas = gravar_saidas(ctx.workdir, oferta, variacoes, "escrita pelo dono")
    return RunResult(
        outputs=saidas, evidence=Evidence.EXTERNAL, model="copy do dono",
        cost_basis={"tipo": "texto do dono", "variacoes": len(variacoes),
                    "o_que_e": "copy escrita ou editada pelo dono; só conferida pela fábrica"},
    )  # fmt: skip


# ------------------------------------------------------------------ provedores


class CopyModelo:
    """Campeão grátis: modelos de frase + dados da oferta, nesta máquina."""

    id = "copy-modelo"

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != CAP_COPY:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        oferta = oferta_dos_params(ctx.params)
        if (dono := _com_dono(ctx, oferta)) is not None:
            return dono
        try:
            variacoes = validar_copy(
                {"variacoes": copy_por_modelo(oferta)}, oferta, faixa_s=None,
                conferir_numeros=False, publi=bool(ctx.params.get("aviso_publi", True)),
            )  # fmt: skip
        except CopyInvalida as exc:
            raise ProviderError(
                f"os dados da oferta não passaram na conferência: {exc}. Corrija o nome, os "
                "benefícios ou a chamada e refaça"
            ) from None
        saidas = gravar_saidas(ctx.workdir, oferta, variacoes, "modelo pronto (sem IA)")
        return RunResult(
            outputs=saidas, evidence=Evidence.DETERMINISTIC, model="modelos de frase do R23",
            cost_basis={"tipo": "cpu-local", "variacoes": len(variacoes),
                        "o_que_e": "copy montada com modelos de frase prontos (sem IA)"},
        )  # fmt: skip


SYSTEM_COPY = """Você escreve copy de vídeos curtos de venda de produto para TikTok Shop, \
Shopee, Reels e Shorts, em português do Brasil, para afiliados.

Devolva EXATAMENTE 3 variações, cada uma com um TIPO de gancho diferente (ex.: preço, \
curiosidade, erro/problema, POV/identificação, arrependimento, novidade). Use preço só se \
ele foi informado.

Cada variação:
- gancho_tela: até 8 palavras, lido em 2 segundos, aparece em letras grandes desde o 1º quadro;
- falas: a narração, em falas curtas e naturais (como gente falando, não locutor). A 1ª fala \
diz o gancho em voz alta nos 2 primeiros segundos. Depois mostre o produto em uso e o \
benefício, depois o preço (se informado), e a última fala é a chamada final;
- textos_de_tela: um por fala, até 6 palavras, resumem a fala (o vídeo precisa funcionar sem \
som); o 1º é o próprio gancho;
- chamada_final: o que fazer agora (ex.: toque no carrinho), até 10 palavras;
- legenda_post: legenda da postagem, 1 ou 2 frases, até 220 caracteres, sem hashtags;
- hashtags: de 3 a 7, em minúsculas, do nicho e do produto.

Formato "achadinhos": a 1ª fala abre a lista, depois EXATAMENTE uma fala por produto, na \
ordem dada (comece por "Número 1", "Número 2"...), com nome curto e o benefício em 6 a 12 \
palavras, e a última fala é a chamada. Nos textos de tela dos produtos use "1. Nome curto".

Regras de honestidade (obrigatório; regras das redes e do CONAR):
- nada de promessa garantida, "100%", "cura", "milagre", "sem esforço", emagrecimento;
- nada de depoimento, cliente, avaliação ou história inventada;
- nada de número, estatística, prazo, "esgotou" ou "mais vendido" que não esteja nos dados;
- nunca use nenhuma frase da lista "nao_pode_dizer" da oferta, nem parecida;
- só fatos dos dados da oferta; não invente medidas, material nem função.
Responda só no esquema pedido."""

SCHEMA_COPY = {
    "type": "object",
    "properties": {
        "variacoes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "tipo_gancho": {"type": "string"},
                    "gancho_tela": {"type": "string"},
                    "falas": {"type": "array", "items": {"type": "string"}},
                    "textos_de_tela": {"type": "array", "items": {"type": "string"}},
                    "chamada_final": {"type": "string"},
                    "legenda_post": {"type": "string"},
                    "hashtags": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["tipo_gancho", "gancho_tela", "falas", "textos_de_tela",
                             "chamada_final", "legenda_post", "hashtags"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["variacoes"],
    "additionalProperties": False,
}  # fmt: skip


class CopyComum:
    """Parte comum dos provedores de copy por IA (OpenAI e Claude); trocáveis entre si."""

    capability = CAP_COPY
    max_tokens = 6000

    def _pedido(self, ctx: RunContext) -> dict[str, Any]:
        oferta = oferta_dos_params(ctx.params)
        if copy_do_dono(ctx.params, oferta) is not None:
            return {"vazio": "copy escrita pelo dono: nada é pedido à IA"}
        faixa = duracao_alvo(ctx.params)
        corpo: dict[str, Any] = {
            "formato": oferta["formato"],
            "oferta": {k: v for k, v in oferta.items() if k != "formato"},
            "duracao_da_narracao_s": {"minimo": faixa[0], "maximo": faixa[1]},
            "idioma": "pt-BR",
        }
        if oferta["formato"] == "achadinhos":
            corpo["numero_de_falas"] = len(oferta["itens"]) + 2
        if ctx.note:
            corpo["pedido_do_editor"] = ctx.note[:1000]
        texto = json.dumps(corpo, ensure_ascii=False)
        return {
            "system": SYSTEM_COPY,
            "conteudo": [self._bloco_texto(texto)],  # type: ignore[attr-defined]
            "schema": SCHEMA_COPY,
            "nome_schema": "copy_loja",
            "max_tokens": self.max_tokens,
            "oferta": oferta,
            "faixa": faixa,
        }

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != CAP_COPY:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")  # type: ignore[attr-defined]
        oferta = oferta_dos_params(ctx.params)
        if (dono := _com_dono(ctx, oferta)) is not None:
            return dono
        pedido = self._pedido(ctx)
        publi = bool(ctx.params.get("aviso_publi", True))

        def validar(dados: Any) -> list[dict[str, Any]]:
            return validar_copy(dados, pedido["oferta"], faixa_s=pedido["faixa"], publi=publi)

        variacoes, custo = self._chamar(ctx, pedido, validar)  # type: ignore[attr-defined]
        saidas = gravar_saidas(ctx.workdir, oferta, variacoes, "IA")
        extra = {"variacoes": len(variacoes),
                 "tipos_de_gancho": [v["tipo_gancho"] for v in variacoes]}  # fmt: skip
        return self._resultado(saidas, custo, extra)  # type: ignore[attr-defined]


def _provedores_de_ia() -> list[Any]:
    from fabrica.providers.claude_texto import _ClaudeBase
    from fabrica.providers.openai_texto import _OpenAITextoBase

    class OpenAICopy(CopyComum, _OpenAITextoBase):
        """GPT-5.6 Sol, esforço baixo: texto de venda pesa na qualidade, e a tarefa é curta
        e bem definida (o esforço baixo segura o custo do raciocínio)."""

        id = "openai-copy"
        modelo = "gpt-5.6-sol"
        esforco = "low"

    class ClaudeCopy(CopyComum, _ClaudeBase):
        id = "claude-copy"
        modelo = "claude-opus-5-5"
        esforco = "medium"

    return [OpenAICopy(), ClaudeCopy()]


def registrar_provedores() -> None:
    from fabrica.providers import register

    register(CopyModelo())
    for provedor in _provedores_de_ia():
        register(provedor)


# ------------------------------------------------------------------ edição pelo dono


def editar_copy(session: Any, job_id: str, variacoes: list[dict[str, Any]],
                task_key: str = "copy/escrever") -> list[str]:  # fmt: skip
    """O dono edita a copy (depois de ler no portão): a etapa é refeita com o texto dele,
    sem chamar a IA, e tudo o que depende dela (voz, vídeo) roda de novo."""
    from fabrica import engine

    if not isinstance(variacoes, list) or not variacoes:
        raise ValueError("mande a lista de variações editadas")
    return engine.redo_task(
        session, job_id, task_key, note="copy editada pelo dono",
        params={"copy_editada": {"variacoes": variacoes}},
    )  # fmt: skip

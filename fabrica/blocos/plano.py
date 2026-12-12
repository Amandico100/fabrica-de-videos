"""Plano de vídeo: o vídeo como uma sequência de blocos (fatia F1).

Formato (JSON; o painel e a API mandam como objeto ou como texto JSON):

    {"formato": "ugc",
     "global": {"estilo": "classico", "trilha": "", "chamada": "", "qualidade": "padrao"},
     "blocos": [
       {"id": "abre", "tipo": "cartela_de_texto", "duracao_s": 2.5, "movel": false,
        "fonte": {"tomadas": [3, 4]} | {"trecho": [2.0, 5.5]} | {"roteiro": "..."}
                 | {"material": "art_..." | ["art_...", "art_..."]},
        "elementos": {"personagem": "", "produto": "<oferta_id>", "cenario": "", "roupa": "",
                      "luz": "", "voz": ""},
        "texto": {"fala": "", "tela": "Você sabia?"},
        "estilo": {"legenda": "impacto", "transicao": "fusao", "camera": "aproximar",
                   "entrada": "pop"},
        "sobreposicoes": [{"imagem": "art_...", "de_s": 0.5, "ate_s": 2.0,
                           "posicao": "centro"}],
        "variar": ["texto", "camera"],
        "instrucao": "segurando o pote na mão direita",   # opcional (blocos animados)
        "revisar": {"confianca": "media", "aviso": "..."}}]}  # opcional (decompositor)

Imagem sobreposta é uma CAMADA dentro do bloco (aparece por cima do que o bloco mostra), não um
bloco próprio. `normalizar` confere tudo e devolve o plano completo (com os padrões
preenchidos); qualquer problema vira `PlanoInvalido` com a lista de erros em português, cada um
dizendo o que fazer.
"""

from __future__ import annotations

import json
import re
from typing import Any

from fabrica import blocos as registro

# ------------------------------------------------------------------ limites e listas

BLOCOS_MAX = 40
DURACAO_MIN_S, DURACAO_MAX_S = 0.5, 60.0
TOTAL_MAX_S = 180.0
QUALIDADES = ("rascunho", "padrao", "maximo")
TRANSICOES = ("corte", "fusao")
CAMERAS = ("parado", "aproximar", "afastar", "deslizar-direita", "deslizar-esquerda")
ENTRADAS = ("pop", "deslize", "subir")
QUADROS = ("celular", "inteira")  # tela de aplicativo
COMPARACOES = ("cortina", "lado_a_lado")  # antes e depois
POSICOES = ("centro", "topo", "baixo", "canto_esquerdo", "canto_direito", "tela_cheia")
POSICOES_TEXTO = ("topo", "meio", "baixo")
VARIAVEIS = ("texto", "camera", "transicao", "entrada", "legenda", "material", "ordem",
             "personagem", "cenario", "roupa", "luz", "voz")  # fmt: skip
_CHAVES_PLANO = ("formato", "global", "blocos", "eixos", "variacao")  # eixos/variacao: F6
_CHAVES_GLOBAL = ("estilo", "trilha", "chamada", "qualidade", "largura", "altura", "fps",
                  "legendas", "resolucao_placa")  # fmt: skip
_CHAVES_BLOCO = ("id", "tipo", "duracao_s", "movel", "fonte", "elementos", "texto", "estilo",
                 "sobreposicoes", "variar", "instrucao", "revisar")  # fmt: skip
# `revisar`: o que o decompositor (ou quem montou o plano) pede para o humano conferir.
_CHAVES_REVISAR = ("confianca", "aviso")
CONFIANCAS = ("alta", "media", "baixa")
INSTRUCAO_MAX = 600
AVISO_MAX = 400
_CHAVES_FONTE = ("tomadas", "trecho", "roteiro", "material")
_CHAVES_ELEMENTOS = ("personagem", "produto", "cenario", "roupa", "luz", "voz")
_CHAVES_TEXTO = ("fala", "tela")
_CHAVES_ESTILO = ("legenda", "transicao", "camera", "entrada", "fundo", "quadro", "comparacao",
                  "posicao_texto")  # fmt: skip
_CHAVES_SOBREPOSICAO = ("imagem", "de_s", "ate_s", "posicao", "largura")
_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,29}$")
_COR = re.compile(r"^#[0-9a-fA-F]{6}$")
TEXTO_TELA_MAX = 120
FALA_MAX = 600
ROTEIRO_MAX = 4000
CHAMADA_MAX = 80


class PlanoInvalido(ValueError):
    """Plano com problemas. `erros`: um texto por problema, já dizendo o que fazer."""

    def __init__(self, erros: list[str]) -> None:
        self.erros = list(erros)
        if len(erros) == 1:
            texto = f"O plano do vídeo tem um problema: {erros[0]}"
        else:
            texto = f"O plano do vídeo tem {len(erros)} problemas:\n" + "\n".join(
                f"- {e}" for e in erros
            )
        super().__init__(texto)


# ------------------------------------------------------------------ ajudantes


def _numero(valor: Any) -> float | None:
    """Número de verdade (aceita "2,5"); None se não for número. Verdadeiro/falso não vale."""
    if isinstance(valor, bool) or valor is None:
        return None
    if isinstance(valor, int | float):
        return float(valor)
    try:
        return float(str(valor).strip().replace(",", "."))
    except ValueError:
        return None


def _texto(valor: Any) -> str:
    return "" if valor is None else str(valor).strip()


def _sobra(dado: dict[str, Any], permitidas: tuple[str, ...], onde: str, erros: list[str]) -> None:
    sobrando = sorted(set(dado) - set(permitidas))
    if sobrando:
        erros.append(
            f"{onde}: campo(s) que não existem: {', '.join(sobrando)} (use só: "
            f"{', '.join(permitidas)})"
        )


def _dicionario(valor: Any, onde: str, erros: list[str]) -> dict[str, Any]:
    if valor in (None, ""):
        return {}
    if not isinstance(valor, dict):
        erros.append(f"{onde} precisa ser um objeto {{...}}")
        return {}
    return valor


def _opcao(valor: Any, opcoes: tuple[str, ...], onde: str, erros: list[str],
           padrao: str = "") -> str:  # fmt: skip
    texto = _texto(valor).lower()
    if not texto:
        return padrao
    if texto not in opcoes:
        erros.append(f"{onde}: '{valor}' não existe; use {', '.join(opcoes)}")
        return padrao
    return texto


def _rotulo(i: int, bloco: dict[str, Any]) -> str:
    nome = _texto(bloco.get("id")) if isinstance(bloco, dict) else ""
    return f"bloco {i}" + (f" ('{nome}')" if nome else "")


# ------------------------------------------------------------------ partes do bloco


def _fonte(bruto: Any, onde: str, erros: list[str]) -> dict[str, Any]:
    dado = _dicionario(bruto, f"{onde}, fonte", erros)
    _sobra(dado, _CHAVES_FONTE, f"{onde}, fonte", erros)
    fonte: dict[str, Any] = {}
    if dado.get("tomadas") not in (None, "", []):
        tomadas = dado["tomadas"]
        if not isinstance(tomadas, list) or not all(
            isinstance(t, int) and not isinstance(t, bool) and t >= 0 for t in tomadas
        ):
            erros.append(f"{onde}: 'tomadas' é uma lista de números de tomada, ex.: [3, 4]")
        else:
            fonte["tomadas"] = list(tomadas)
    if dado.get("trecho") not in (None, "", []):
        trecho = dado["trecho"]
        partes = [_numero(x) for x in trecho] if isinstance(trecho, list) else []
        if len(partes) != 2 or None in partes:
            erros.append(f"{onde}: 'trecho' é [início, fim] em segundos, ex.: [2, 5.5]")
        elif not 0 <= partes[0] < partes[1]:  # type: ignore[operator]
            erros.append(f"{onde}: no trecho, o início precisa ser 0 ou mais e menor que o fim "
                         f"(veio {trecho})")  # fmt: skip
        else:
            fonte["trecho"] = [round(partes[0], 3), round(partes[1], 3)]  # type: ignore[arg-type]
    if _texto(dado.get("roteiro")):
        roteiro = _texto(dado["roteiro"])
        if len(roteiro) > ROTEIRO_MAX:
            erros.append(f"{onde}: o roteiro passa de {ROTEIRO_MAX} letras; divida em blocos")
        fonte["roteiro"] = roteiro
    if dado.get("material") not in (None, "", []):
        material = dado["material"]
        lista = material if isinstance(material, list) else [material]
        ids = [_texto(m) for m in lista]
        if not ids or not all(ids) or not all(isinstance(m, str) for m in lista):
            erros.append(f"{onde}: 'material' é o id de um arquivo do projeto (art_...) ou uma "
                         "lista deles")  # fmt: skip
        else:
            fonte["material"] = ids if isinstance(material, list) else ids[0]
    if "tomadas" in fonte and ("trecho" in fonte or "material" in fonte):
        erros.append(f"{onde}: use 'tomadas' OU 'trecho'/'material' na fonte, não os dois")
    return fonte


def _elementos(bruto: Any, onde: str, erros: list[str]) -> dict[str, str]:
    dado = _dicionario(bruto, f"{onde}, elementos", erros)
    _sobra(dado, _CHAVES_ELEMENTOS, f"{onde}, elementos", erros)
    return {k: _texto(dado[k]) for k in _CHAVES_ELEMENTOS if _texto(dado.get(k))}


def _textos(bruto: Any, onde: str, erros: list[str]) -> dict[str, str]:
    dado = _dicionario(bruto, f"{onde}, texto", erros)
    _sobra(dado, _CHAVES_TEXTO, f"{onde}, texto", erros)
    fala, tela = _texto(dado.get("fala")), _texto(dado.get("tela"))
    if len(tela) > TEXTO_TELA_MAX:
        erros.append(f"{onde}: o texto de tela tem {len(tela)} letras; o máximo é "
                     f"{TEXTO_TELA_MAX} (texto longo não dá tempo de ler)")  # fmt: skip
    if len(fala) > FALA_MAX:
        erros.append(f"{onde}: a fala passa de {FALA_MAX} letras; divida em blocos")
    return {"fala": fala, "tela": tela}


def _estilo(bruto: Any, onde: str, erros: list[str]) -> dict[str, str]:
    from fabrica.media import estilos_loja

    dado = _dicionario(bruto, f"{onde}, estilo", erros)
    _sobra(dado, _CHAVES_ESTILO, f"{onde}, estilo", erros)
    estilo: dict[str, str] = {}
    legenda = _texto(dado.get("legenda")).lower()
    if legenda:
        if legenda not in estilos_loja.ESTILOS:
            erros.append(f"{onde}: estilo de texto '{legenda}' não existe; use "
                         f"{', '.join(estilos_loja.ESTILOS)}")  # fmt: skip
        else:
            estilo["legenda"] = legenda
    estilo["transicao"] = _opcao(dado.get("transicao"), TRANSICOES, f"{onde}, transição", erros,
                                 "corte")  # fmt: skip
    estilo["camera"] = _opcao(dado.get("camera"), CAMERAS, f"{onde}, câmera", erros)
    estilo["entrada"] = _opcao(dado.get("entrada"), ENTRADAS, f"{onde}, entrada do texto", erros)
    estilo["quadro"] = _opcao(dado.get("quadro"), QUADROS, f"{onde}, quadro", erros)
    estilo["comparacao"] = _opcao(dado.get("comparacao"), COMPARACOES, f"{onde}, comparação",
                                  erros)  # fmt: skip
    estilo["posicao_texto"] = _opcao(dado.get("posicao_texto"), POSICOES_TEXTO,
                                     f"{onde}, posição do texto", erros)  # fmt: skip
    fundo = _texto(dado.get("fundo"))
    if fundo:
        cores = [c.strip() for c in fundo.split(",")]
        if not (1 <= len(cores) <= 2 and all(_COR.match(c) for c in cores)):
            erros.append(f"{onde}: fundo '{fundo}' inválido; use uma cor (#1A1A2E) ou duas "
                         "para gradiente (#1A1A2E,#E94560)")  # fmt: skip
        else:
            estilo["fundo"] = ",".join(c.upper() for c in cores)
    return {k: v for k, v in estilo.items() if v}


def _sobreposicoes(bruto: Any, duracao: float | None, onde: str,
                   erros: list[str]) -> list[dict[str, Any]]:  # fmt: skip
    if bruto in (None, "", []):
        return []
    if not isinstance(bruto, list):
        erros.append(f"{onde}: 'sobreposicoes' é uma lista de imagens por cima")
        return []
    saida = []
    for k, item in enumerate(bruto, start=1):
        aqui = f"{onde}, imagem por cima {k}"
        if not isinstance(item, dict):
            erros.append(f"{aqui}: precisa ser um objeto com imagem, de_s e ate_s")
            continue
        _sobra(item, _CHAVES_SOBREPOSICAO, aqui, erros)
        imagem = _texto(item.get("imagem"))
        if not imagem:
            erros.append(f"{aqui}: falta 'imagem' (o id da imagem do projeto, art_...)")
        de, ate = _numero(item.get("de_s", 0)), _numero(item.get("ate_s", duracao))
        if de is None or ate is None:
            erros.append(f"{aqui}: 'de_s' e 'ate_s' são segundos dentro do bloco")
            continue
        if not 0 <= de < ate:
            erros.append(f"{aqui}: precisa começar em 0 ou depois e terminar depois de começar "
                         f"(veio de {de:g} a {ate:g} s)")  # fmt: skip
            continue
        if duracao is not None and ate > duracao + 1e-6:
            erros.append(f"{aqui}: termina em {ate:g} s, mas o bloco dura {duracao:g} s; a "
                         "imagem por cima fica dentro do bloco")  # fmt: skip
            continue
        if ate - de < 0.3:
            erros.append(f"{aqui}: fica só {ate - de:.2f} s na tela; o mínimo é 0,3 s")
            continue
        posicao = _opcao(item.get("posicao"), POSICOES, f"{aqui}, posição", erros, "centro")
        nova: dict[str, Any] = {"imagem": imagem, "de_s": round(de, 3), "ate_s": round(ate, 3),
                                "posicao": posicao}  # fmt: skip
        if item.get("largura") not in (None, ""):
            largura = _numero(item["largura"])
            if largura is None or not 0.1 <= largura <= 1.0:
                erros.append(f"{aqui}: 'largura' é a fração da largura do vídeo, de 0,1 a 1")
            else:
                nova["largura"] = round(largura, 3)
        saida.append(nova)
    return saida


def _variar(bruto: Any, onde: str, erros: list[str]) -> list[str]:
    if bruto in (None, "", []):
        return []
    lista = bruto if isinstance(bruto, list) else [bruto]
    nomes = [_texto(v).lower() for v in lista]
    errados = [n for n in nomes if n not in VARIAVEIS]
    if errados:
        erros.append(f"{onde}: não sei variar {', '.join(errados)}; use {', '.join(VARIAVEIS)}")
    return list(dict.fromkeys(n for n in nomes if n in VARIAVEIS))


def _revisar(bruto: Any, onde: str, erros: list[str]) -> dict[str, str]:
    dado = _dicionario(bruto, f"{onde}, revisar", erros)
    _sobra(dado, _CHAVES_REVISAR, f"{onde}, revisar", erros)
    saida = {}
    confianca = _opcao(dado.get("confianca"), CONFIANCAS, f"{onde}, confiança", erros)
    if confianca:
        saida["confianca"] = confianca
    aviso = _texto(dado.get("aviso"))
    if len(aviso) > AVISO_MAX:
        erros.append(f"{onde}: o aviso para revisar passa de {AVISO_MAX} letras; encurte")
    if aviso:
        saida["aviso"] = aviso
    return saida


def _bloco(i: int, bruto: Any, erros: list[str]) -> dict[str, Any] | None:
    if not isinstance(bruto, dict):
        erros.append(f"bloco {i}: precisa ser um objeto {{...}} com tipo e duracao_s")
        return None
    onde = _rotulo(i, bruto)
    _sobra(bruto, _CHAVES_BLOCO, onde, erros)
    bloco_id = _texto(bruto.get("id")).lower() or f"b{i}"
    if not _ID.match(bloco_id):
        erros.append(f"{onde}: o id '{bloco_id}' só pode ter letras minúsculas sem acento, "
                     "números, - e _ (até 30)")  # fmt: skip
    tipo = _texto(bruto.get("tipo")).lower()
    if not tipo:
        erros.append(f"{onde}: falta o tipo ({', '.join(registro.TIPOS_PREVISTOS)})")
    elif tipo not in registro.TIPOS_PREVISTOS:
        erros.append(f"{onde}: o tipo '{tipo}' não existe; use "
                     f"{', '.join(registro.TIPOS_PREVISTOS)}")  # fmt: skip
    duracao = _numero(bruto.get("duracao_s"))
    if duracao is None:
        erros.append(f"{onde}: falta 'duracao_s' (quantos segundos o bloco dura, ex.: 3)")
    elif not DURACAO_MIN_S <= duracao <= DURACAO_MAX_S:
        erros.append(f"{onde}: dura {duracao:g} s; cada bloco dura de {DURACAO_MIN_S:g} a "
                     f"{DURACAO_MAX_S:g} s")  # fmt: skip
        duracao = None
    movel = bruto.get("movel", True)
    if not isinstance(movel, bool):
        erros.append(f"{onde}: 'movel' é true ou false (se o bloco pode trocar de lugar)")
        movel = True
    bloco = {
        "id": bloco_id,
        "tipo": tipo,
        "duracao_s": round(duracao, 3) if duracao is not None else 0.0,
        "movel": movel,
        "fonte": _fonte(bruto.get("fonte"), onde, erros),
        "elementos": _elementos(bruto.get("elementos"), onde, erros),
        "texto": _textos(bruto.get("texto"), onde, erros),
        "estilo": _estilo(bruto.get("estilo"), onde, erros),
        "sobreposicoes": _sobreposicoes(bruto.get("sobreposicoes"), duracao, onde, erros),
        "variar": _variar(bruto.get("variar"), onde, erros),
    }
    # Opcionais: só aparecem quando vêm preenchidos (o plano de sempre fica igual).
    instrucao = _texto(bruto.get("instrucao"))
    if len(instrucao) > INSTRUCAO_MAX:
        erros.append(f"{onde}: a instrução passa de {INSTRUCAO_MAX} letras; encurte")
    if instrucao:
        bloco["instrucao"] = instrucao
    revisar = _revisar(bruto.get("revisar"), onde, erros)
    if revisar:
        bloco["revisar"] = revisar
    return bloco


def _global(bruto: Any, erros: list[str]) -> dict[str, Any]:
    from fabrica.media import estilos_loja

    dado = _dicionario(bruto, "global", erros)
    _sobra(dado, _CHAVES_GLOBAL, "global", erros)
    estilo = _texto(dado.get("estilo")).lower() or estilos_loja.ESTILO_PADRAO
    if estilo not in estilos_loja.ESTILOS:
        erros.append(f"global: estilo '{estilo}' não existe; use {', '.join(estilos_loja.ESTILOS)}")
        estilo = estilos_loja.ESTILO_PADRAO
    qualidade = _opcao(dado.get("qualidade"), QUALIDADES, "global, qualidade", erros, "padrao")
    chamada = _texto(dado.get("chamada"))
    if len(chamada) > CHAMADA_MAX:
        erros.append(f"global: a chamada final passa de {CHAMADA_MAX} letras; encurte")
    rascunho = qualidade == "rascunho"
    saida: dict[str, Any] = {
        "estilo": estilo, "trilha": _texto(dado.get("trilha")), "chamada": chamada,
        "qualidade": qualidade, "largura": 540 if rascunho else 1080,
        "altura": 960 if rascunho else 1920, "fps": 30, "legendas": False,
    }  # fmt: skip
    for nome, minimo, maximo in (("largura", 64, 2160), ("altura", 64, 3840), ("fps", 10, 60)):
        if dado.get(nome) in (None, ""):
            continue
        valor = _numero(dado[nome])
        if valor is None or not minimo <= valor <= maximo:
            erros.append(f"global: '{nome}' precisa ser um número de {minimo} a {maximo}")
        elif nome != "fps" and int(valor) % 2:
            erros.append(f"global: '{nome}' precisa ser um número par (o vídeo exige)")
        else:
            saida[nome] = int(valor) if nome != "fps" else valor
    legendas = dado.get("legendas", False)
    if not isinstance(legendas, bool):
        erros.append("global: 'legendas' é true ou false (legenda da fala no vídeo todo)")
    else:
        saida["legendas"] = legendas
    # Opcional (blocos animados): resolução da geração na placa, 480 (padrão) ou 720. Só aparece
    # quando vem preenchida (o plano de sempre fica igual).
    resolucao = dado.get("resolucao_placa")
    if resolucao not in (None, ""):
        from fabrica.placa import custo

        try:
            saida["resolucao_placa"] = str(custo.lado_curto_da_placa(resolucao))
        except ValueError as exc:
            erros.append(f"global: {exc}")
    return saida


# ------------------------------------------------------------------ entrada pública


def ler(bruto: Any) -> dict[str, Any]:
    """Aceita o plano como objeto ou como texto JSON (o campo do painel é texto)."""
    if isinstance(bruto, str):
        if not bruto.strip():
            raise PlanoInvalido(["o plano está vazio; mande o JSON com 'blocos'"])
        try:
            bruto = json.loads(bruto)
        except json.JSONDecodeError as exc:
            raise PlanoInvalido([
                f"o plano não é um JSON válido (linha {exc.lineno}, coluna {exc.colno}: "
                f"{exc.msg}); confira vírgulas, aspas e chaves"
            ]) from None
    if not isinstance(bruto, dict):
        raise PlanoInvalido(["o plano precisa ser um objeto JSON com 'blocos'"])
    return bruto


def normalizar(bruto: Any, *, exigir_construidos: bool = True) -> dict[str, Any]:
    """Confere o plano e devolve a versão completa (padrões preenchidos).

    `exigir_construidos`: recusa blocos de tipos que ainda não funcionam (padrão). Desligado,
    só confere a forma (útil para planos de rascunho, antes de existir o tipo).
    """
    dado = ler(bruto)
    erros: list[str] = []
    _sobra(dado, _CHAVES_PLANO, "plano", erros)
    formato = _texto(dado.get("formato")) or "livre"
    if len(formato) > 60:
        erros.append("o nome do formato passa de 60 letras; encurte")
    global_ = _global(dado.get("global"), erros)
    brutos = dado.get("blocos")
    if not isinstance(brutos, list) or not brutos:
        erros.append("o plano precisa de 'blocos': uma lista com pelo menos um bloco")
        brutos = []
    elif len(brutos) > BLOCOS_MAX:
        erros.append(f"o plano tem {len(brutos)} blocos; o máximo é {BLOCOS_MAX}")
    lista = [b for i, bruto in enumerate(brutos, start=1)
             if (b := _bloco(i, bruto, erros)) is not None]  # fmt: skip
    vistos: set[str] = set()
    for i, bloco in enumerate(lista, start=1):
        if bloco["id"] in vistos:
            erros.append(f"bloco {i}: o id '{bloco['id']}' se repete; cada bloco tem um id único")
        vistos.add(bloco["id"])
    total = sum(b["duracao_s"] for b in lista)
    if total > TOTAL_MAX_S:
        erros.append(f"o vídeo somaria {total:g} s; o máximo é {TOTAL_MAX_S:g} s (divida em mais "
                     "vídeos)")  # fmt: skip
    pendentes: list[str] = []
    for i, bloco in enumerate(lista, start=1):
        if bloco["tipo"] not in registro.TIPOS_PREVISTOS:
            continue
        tipo = registro.obter(bloco["tipo"])
        if not tipo.construido:
            pendentes.append(f"bloco {i} ('{bloco['id']}') é '{tipo.id}'")
            continue
        if tipo.conferir is not None:
            erros += [f"{_rotulo(i, bloco)}: {e}" for e in tipo.conferir(bloco)]
    if pendentes and exigir_construidos:
        prontos = ", ".join(registro.construidos()) or "nenhum ainda"
        erros.append(
            f"{'; '.join(pendentes)}, um tipo que ainda não foi construído. Troque por um "
            f"tipo que já funciona: {prontos}"
        )
    # F6 (fabrica/blocos/variar.py): eixos de variação e o que a variação escolheu. Aqui só a
    # forma; quem confere o conteúdo dos eixos é o variar.
    extras = {k: dado[k] for k in ("eixos", "variacao") if dado.get(k) not in (None, {})}
    for chave, valor in extras.items():
        if not isinstance(valor, dict):
            erros.append(f"'{chave}' precisa ser um objeto {{...}}")
    if erros:
        raise PlanoInvalido(erros)
    return {"formato": formato, "global": global_, "blocos": lista, **extras}


def duracao_total(plano: dict[str, Any]) -> float:
    return round(sum(float(b["duracao_s"]) for b in plano["blocos"]), 3)


def inicios(plano: dict[str, Any]) -> list[float]:
    """Onde cada bloco começa no vídeo final (a transição não come tempo: total = soma)."""
    saida, t = [], 0.0
    for bloco in plano["blocos"]:
        saida.append(round(t, 3))
        t += float(bloco["duracao_s"])
    return saida


def tipos_usados(plano: dict[str, Any]) -> list[str]:
    return list(dict.fromkeys(b["tipo"] for b in plano["blocos"]))

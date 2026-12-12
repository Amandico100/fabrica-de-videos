"""Variação por eixos (fatia F6): N planos diferentes e reprodutíveis a partir de um plano.

O plano leva os eixos em `plano["eixos"]` (vêm do arquivo do formato, chave `variar`):

    {"textos": {"gancho": ["Opção 1", "Opção 2"]},   # texto de tela de um bloco
     "legenda": ["impacto", "neon"],                  # estilo do texto (gira bloco a bloco)
     "transicao": ["corte", "fusao"], "camera": ["aproximar", "afastar"],
     "entrada": ["pop", "subir"],
     "fundo": ["#111111,#3A3A3A", "#0B0221,#2A0A4A"], # fundo das cartelas e da tela de app
     "comparacao": ["cortina", "lado_a_lado"],        # antes e depois
     "ordem": true,                                   # troca de lugar os blocos "movel": true
     "duracao": {"gancho": [1.5, 3]},                 # segundos, dentro da faixa
     "opcionais": ["prova"],                          # bloco que pode entrar ou sair
     "mesma_cara": false}                             # true: só o texto varia

Quem recebe cada eixo de estilo: os blocos que pedem o eixo em `variar` (ex.: ["legenda"]);
se nenhum bloco pede, todos os blocos onde o eixo faz sentido. Estilo de texto e fundo giram
bloco a bloco (cada bloco com a sua cara, como no reel do "bloco 1, 2, 3").

Regras: mesma semente → mesmos planos; enquanto houver combinações, as N saem todas
diferentes (e, quando acabam, duas vizinhas nunca saem iguais). Cada plano gerado leva
`variacao: {semente, indice, escolhas, resumo, combinacoes}` para o painel mostrar o que mudou.
"""

from __future__ import annotations

import copy
import json
import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fabrica.blocos import plano as pl

MAX_VARIACOES = 30
_ENUMERAR_ATE = 5000  # até aqui, sorteia sem repetir sobre a lista inteira de combinações
CHAVES_EIXOS = ("textos", "legenda", "transicao", "camera", "entrada", "fundo", "comparacao",
                "ordem", "duracao", "opcionais", "mesma_cara")  # fmt: skip
_TIPOS_COM_CAMERA = ("close_do_produto", "b_roll", "cartela_de_texto")
_TIPOS_COM_FUNDO = ("cartela_de_texto", "tela_de_aplicativo")


# ------------------------------------------------------------------ conferência dos eixos


def _lista_de(valor: Any, opcoes: tuple[str, ...] | dict, nome: str, erros: list[str]
              ) -> None:  # fmt: skip
    if not isinstance(valor, list) or not valor:
        exemplo = ", ".join(list(opcoes)[:2])
        erros.append(f"variar, {nome}: mande uma lista de opções, ex.: [{exemplo}]")
        return
    errados = [str(v) for v in valor if str(v).strip().lower() not in opcoes]
    if errados:
        erros.append(f"variar, {nome}: {', '.join(errados)} não existe(m); use "
                     f"{', '.join(opcoes)}")  # fmt: skip


def conferir_eixos(eixos: Any, ids_dos_blocos: list[str]) -> list[str]:
    """Erros (em português) dos eixos de variação; lista vazia = tudo certo."""
    from fabrica.media import estilos_loja

    if eixos in (None, {}):
        return []
    if not isinstance(eixos, dict):
        return ["'variar' precisa ser um objeto com os eixos (textos, legenda, ordem...)"]
    erros: list[str] = []
    sobrando = sorted(set(eixos) - set(CHAVES_EIXOS))
    if sobrando:
        erros.append(f"variar: eixo(s) que não existem: {', '.join(sobrando)} (use só: "
                     f"{', '.join(CHAVES_EIXOS)})")  # fmt: skip
    ids = set(ids_dos_blocos)
    textos = eixos.get("textos")
    if textos not in (None, {}):
        if not isinstance(textos, dict):
            erros.append("variar, textos: mande {id_do_bloco: [opção 1, opção 2]}")
        else:
            for bloco_id, opcoes in textos.items():
                if bloco_id not in ids:
                    erros.append(f"variar, textos: o bloco '{bloco_id}' não existe no plano")
                elif not isinstance(opcoes, list) or not all(isinstance(o, str) for o in opcoes):
                    erros.append(f"variar, textos do bloco '{bloco_id}': mande uma lista de textos")
                elif any(len(o.strip()) > pl.TEXTO_TELA_MAX for o in opcoes):
                    erros.append(f"variar, textos do bloco '{bloco_id}': cada opção tem até "
                                 f"{pl.TEXTO_TELA_MAX} letras")  # fmt: skip
    for nome, opcoes in (("legenda", estilos_loja.ESTILOS), ("transicao", pl.TRANSICOES),
                         ("camera", pl.CAMERAS), ("entrada", pl.ENTRADAS),
                         ("comparacao", pl.COMPARACOES)):  # fmt: skip
        if eixos.get(nome) not in (None, []):
            _lista_de(eixos[nome], opcoes, nome, erros)
    if eixos.get("fundo") not in (None, []):
        fundos = eixos["fundo"]
        if not isinstance(fundos, list) or not all(
            isinstance(f, str) and 1 <= len(f.split(",")) <= 2
            and all(pl._COR.match(c.strip()) for c in f.split(",")) for f in fundos
        ):  # fmt: skip
            erros.append("variar, fundo: mande uma lista de cores (#1A1A2E) ou pares para "
                         "gradiente (#1A1A2E,#E94560)")  # fmt: skip
    for nome in ("ordem", "mesma_cara"):
        if eixos.get(nome) is not None and not isinstance(eixos[nome], bool):
            erros.append(f"variar, {nome}: é true ou false")
    duracao = eixos.get("duracao")
    if duracao not in (None, {}):
        if not isinstance(duracao, dict):
            erros.append("variar, duracao: mande {id_do_bloco: [mínimo, máximo]} em segundos")
        else:
            for bloco_id, faixa in duracao.items():
                partes = [pl._numero(x) for x in faixa] if isinstance(faixa, list) else []
                if bloco_id not in ids:
                    erros.append(f"variar, duracao: o bloco '{bloco_id}' não existe no plano")
                elif len(partes) != 2 or None in partes or not (
                    pl.DURACAO_MIN_S <= partes[0] <= partes[1] <= pl.DURACAO_MAX_S  # type: ignore[operator]
                ):
                    erros.append(f"variar, duracao do bloco '{bloco_id}': mande [mínimo, "
                                 f"máximo] entre {pl.DURACAO_MIN_S:g} e "
                                 f"{pl.DURACAO_MAX_S:g} s")  # fmt: skip
    opcionais = eixos.get("opcionais")
    if opcionais not in (None, []):
        if not isinstance(opcionais, list):
            erros.append("variar, opcionais: mande a lista de ids dos blocos que podem sair")
        else:
            faltam = [str(o) for o in opcionais if o not in ids]
            if faltam:
                erros.append(f"variar, opcionais: o(s) bloco(s) {', '.join(faltam)} não "
                             "existe(m) no plano")  # fmt: skip
            elif len(set(opcionais)) >= len(ids):
                erros.append("variar, opcionais: pelo menos um bloco tem de ficar sempre")
    return erros


# ------------------------------------------------------------------ eixos ativos


@dataclass
class _Eixo:
    nome: str
    tamanho: int
    valor: Callable[[int], Any]
    aplicar: Callable[[dict[str, Any], Any, dict[str, Any]], None]


def _blocos_por_id(plano: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {b["id"]: b for b in plano["blocos"]}


def _alvos(plano: dict[str, Any], eixo: str, aceita: Callable[[dict[str, Any]], bool]
           ) -> list[str]:  # fmt: skip
    """Blocos que recebem o eixo: os que o pedem em `variar`; se nenhum pede, os que aceitam."""
    pedem = [b["id"] for b in plano["blocos"] if eixo in (b.get("variar") or [])]
    return pedem or [b["id"] for b in plano["blocos"] if aceita(b)]


def _tem_texto(bloco: dict[str, Any]) -> bool:
    return bool((bloco.get("texto") or {}).get("tela")) or bloco.get("tipo") == "antes_e_depois"


def _sem_fonte(bloco: dict[str, Any]) -> bool:
    fonte = bloco.get("fonte") or {}
    return not (fonte.get("material") or fonte.get("trecho") or fonte.get("tomadas"))


def _estilo(bloco: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(bloco.get("estilo"), dict):
        bloco["estilo"] = {}
    return bloco["estilo"]


def _permutacao(indice: int, itens: list[str]) -> list[str]:
    """A permutação de número `indice` (0 = ordem original), pelo código de Lehmer."""
    restantes, saida = list(itens), []
    for k in range(len(itens), 0, -1):
        posicao, indice = divmod(indice, math.factorial(k - 1))
        saida.append(restantes.pop(posicao))
    return saida


def _eixos_ativos(base: dict[str, Any], eixos: dict[str, Any], mesma_cara: bool
                  ) -> list[_Eixo]:  # fmt: skip
    """Os eixos que de fato mudam alguma coisa neste plano (cada um com o seu tamanho)."""
    ativos: list[_Eixo] = []
    por_id = _blocos_por_id(base)

    for bloco_id, opcoes in (eixos.get("textos") or {}).items():
        if bloco_id not in por_id:
            continue
        atual = ((por_id[bloco_id].get("texto") or {}).get("tela") or "").strip()
        lista = list(dict.fromkeys(t for t in [atual, *(o.strip() for o in opcoes)] if t))
        if len(lista) > 1:
            def aplicar_texto(p: dict, v: str, e: dict, _id: str = bloco_id) -> None:
                bloco = _blocos_por_id(p).get(_id)
                if bloco is not None:
                    bloco.setdefault("texto", {})["tela"] = v
                    e.setdefault("textos", {})[_id] = v
            ativos.append(_Eixo(f"texto:{bloco_id}", len(lista), lista.__getitem__, aplicar_texto))
    if mesma_cara:
        return ativos

    def eixo_de_estilo(nome: str, chave: str, aceita: Callable[[dict], bool], girar: bool
                       ) -> None:  # fmt: skip
        opcoes = list(dict.fromkeys(str(v).strip() for v in (eixos.get(nome) or [])))
        if nome != "fundo":
            opcoes = [o.lower() for o in opcoes]
        alvos = _alvos(base, nome, aceita)
        if len(opcoes) < 2 or not alvos:
            return

        def aplicar(p: dict, indice: int, e: dict) -> None:
            blocos = _blocos_por_id(p)
            por_bloco = {}
            for k, bloco_id in enumerate(alvos):
                if bloco_id not in blocos:
                    continue
                valor = opcoes[(indice + k) % len(opcoes)] if girar else opcoes[indice]
                _estilo(blocos[bloco_id])[chave] = valor
                por_bloco[bloco_id] = valor
            if nome == "legenda":
                p.setdefault("global", {})["estilo"] = opcoes[indice]
            e[nome] = por_bloco if girar else opcoes[indice]

        ativos.append(_Eixo(nome, len(opcoes), lambda i: i, aplicar))

    eixo_de_estilo("legenda", "legenda", _tem_texto, True)
    eixo_de_estilo("fundo", "fundo", lambda b: b.get("tipo") in _TIPOS_COM_FUNDO and (
        _sem_fonte(b) or b.get("tipo") == "tela_de_aplicativo"), True)
    eixo_de_estilo("transicao", "transicao", lambda b: b is not base["blocos"][0], False)
    eixo_de_estilo("camera", "camera", lambda b: b.get("tipo") in _TIPOS_COM_CAMERA, True)
    eixo_de_estilo("entrada", "entrada", lambda b: bool((b.get("texto") or {}).get("tela")),
                   False)  # fmt: skip
    eixo_de_estilo("comparacao", "comparacao", lambda b: b.get("tipo") == "antes_e_depois", False)

    moveis = [b["id"] for b in base["blocos"] if b.get("movel", True) is not False]
    if eixos.get("ordem") and len(moveis) >= 2:
        def aplicar_ordem(p: dict, nova: list[str], e: dict) -> None:
            blocos = _blocos_por_id(p)
            fila = iter(blocos[i] for i in nova if i in blocos)
            p["blocos"] = [next(fila) if b["id"] in moveis else b for b in p["blocos"]]
            e["ordem"] = [b["id"] for b in p["blocos"]]

        ativos.append(_Eixo("ordem", math.factorial(len(moveis)),
                            lambda i: _permutacao(i, moveis), aplicar_ordem))  # fmt: skip
    for bloco_id in eixos.get("opcionais") or []:
        if bloco_id not in por_id:
            continue

        def aplicar_opcional(p: dict, entra: bool, e: dict, _id: str = bloco_id) -> None:
            e.setdefault("opcionais", {})[_id] = entra
            if not entra:
                p["blocos"] = [b for b in p["blocos"] if b["id"] != _id]

        ativos.append(_Eixo(f"opcional:{bloco_id}", 2, lambda i: i == 0, aplicar_opcional))
    return ativos


# ------------------------------------------------------------------ sorteio sem repetir


def _decodificar(numero: int, tamanhos: list[int]) -> tuple[int, ...]:
    saida = []
    for t in tamanhos:
        numero, resto = divmod(numero, t)
        saida.append(resto)
    return tuple(saida)


def _sequencia(n: int, total: int, rng: random.Random) -> list[int]:
    """N números de combinação: todos diferentes enquanto houver; vizinhos nunca iguais."""
    if total <= 1:
        return [0] * n
    saida: list[int] = []
    if total <= _ENUMERAR_ATE:
        while len(saida) < n:
            rodada = list(range(total))
            rng.shuffle(rodada)
            if saida and rodada[0] == saida[-1]:
                rodada[0], rodada[1] = rodada[1], rodada[0]
            saida += rodada
        return saida[:n]
    vistos: set[int] = set()
    while len(saida) < n:
        numero = rng.randrange(total)
        if numero in vistos:
            continue
        vistos.add(numero)
        saida.append(numero)
    return saida


def combinacoes(plano: Any, *, mesma_cara: bool | None = None) -> int:
    """Quantas versões diferentes o plano tem (sem contar a duração, que é contínua)."""
    base = pl.normalizar(plano, exigir_construidos=False)
    eixos = base.get("eixos") or {}
    cara = bool(eixos.get("mesma_cara")) if mesma_cara is None else mesma_cara
    return math.prod(e.tamanho for e in _eixos_ativos(base, eixos, cara))


# ------------------------------------------------------------------ resumo para o painel


def _resumo(escolhas: dict[str, Any]) -> list[str]:
    nomes = {"legenda": "estilo do texto", "fundo": "fundo", "transicao": "transição",
             "camera": "câmera", "entrada": "entrada do texto", "comparacao": "comparação"}
    linhas = [f"texto do bloco '{b}': \"{t}\"" for b, t in (escolhas.get("textos") or {}).items()]
    for chave, nome in nomes.items():
        valor = escolhas.get(chave)
        if isinstance(valor, dict):
            linhas.append(f"{nome}: " + ", ".join(f"{b} = {v}" for b, v in valor.items()))
        elif valor:
            linhas.append(f"{nome}: {valor}")
    if escolhas.get("ordem"):
        linhas.append("ordem: " + " → ".join(escolhas["ordem"]))
    for bloco_id, entra in (escolhas.get("opcionais") or {}).items():
        linhas.append(f"bloco '{bloco_id}': {'entra' if entra else 'fica de fora'}")
    if escolhas.get("duracao"):
        linhas.append("duração: " + ", ".join(f"{b} {s:g} s"
                                              for b, s in escolhas["duracao"].items()))
    return linhas


# ------------------------------------------------------------------ entrada pública


def _com_ids(bruto: dict[str, Any]) -> dict[str, Any]:
    """Cópia do plano com o id de cada bloco preenchido como o `normalizar` faz (b1, b2...)."""
    plano = copy.deepcopy(bruto)
    for i, bloco in enumerate(plano.get("blocos") or [], start=1):
        if isinstance(bloco, dict):
            bloco["id"] = pl._texto(bloco.get("id")).lower() or f"b{i}"
    return plano


def _duracoes(p: dict[str, Any], faixas: dict[str, list], rng: random.Random,
              escolhas: dict[str, Any]) -> None:  # fmt: skip
    for bloco_id, faixa in faixas.items():
        minimo, maximo = (float(pl._numero(x)) for x in faixa)  # type: ignore[arg-type]
        nova = round(rng.uniform(minimo, maximo), 1)
        bloco = _blocos_por_id(p).get(bloco_id)
        if bloco is None:
            continue
        antiga = pl._numero(bloco.get("duracao_s")) or nova
        bloco["duracao_s"] = nova
        fator = nova / antiga if antiga else 1.0
        for s in bloco.get("sobreposicoes") or []:  # as imagens por cima acompanham o bloco
            de = (pl._numero(s.get("de_s", 0)) or 0.0) * fator
            ate = (pl._numero(s.get("ate_s", antiga)) or antiga) * fator
            s["de_s"], s["ate_s"] = round(de, 2), round(min(ate, nova), 2)
        escolhas.setdefault("duracao", {})[bloco_id] = nova


def _montar(bruto: dict[str, Any], ativos: list[_Eixo], tamanhos: list[int], numero: int
            ) -> tuple[dict[str, Any], dict[str, Any]]:  # fmt: skip
    novo = copy.deepcopy(bruto)
    novo.pop("variacao", None)
    escolhas: dict[str, Any] = {}
    for eixo, posicao in zip(ativos, _decodificar(numero, tamanhos), strict=True):
        eixo.aplicar(novo, eixo.valor(posicao), escolhas)
    return novo, escolhas


def _conteudo(plano: dict[str, Any]) -> str:
    return json.dumps({k: v for k, v in plano.items() if k != "variacao"}, sort_keys=True,
                      ensure_ascii=False, default=str)  # fmt: skip


def variar(plano: Any, n: int, semente: int | None = None, *,
           mesma_cara: bool | None = None) -> list[dict[str, Any]]:  # fmt: skip
    """N planos diferentes e reprodutíveis (mesma semente, mesmo resultado).

    `mesma_cara`: None = o que o plano diz em `eixos.mesma_cara`; True = só o texto varia.
    Plano ou eixos com problema viram `PlanoInvalido` com todos os erros em português.
    """
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MAX_VARIACOES:
        raise pl.PlanoInvalido([f"quantas versões: de 1 a {MAX_VARIACOES}"])
    if semente is None:
        semente = random.randint(1, 999_999)
    if isinstance(semente, bool) or not isinstance(semente, int):
        raise pl.PlanoInvalido(["a semente é um número inteiro (ex.: 1)"])
    bruto = _com_ids(pl.ler(plano))
    base = pl.normalizar(bruto, exigir_construidos=False)  # confere a forma antes de variar
    eixos = base.get("eixos") or {}
    erros = conferir_eixos(eixos, [b["id"] for b in base["blocos"]])
    if erros:
        raise pl.PlanoInvalido(erros)
    cara = bool(eixos.get("mesma_cara")) if mesma_cara is None else bool(mesma_cara)
    ativos = _eixos_ativos(base, eixos, cara)
    tamanhos = [e.tamanho for e in ativos]
    total = math.prod(tamanhos)
    rng = random.Random(semente)
    numeros = _sequencia(n, total, rng)
    faixas = {} if cara else dict(eixos.get("duracao") or {})
    saida = []
    anterior: str | None = None
    vistos: set[str] = set()
    for indice, numero in enumerate(numeros, start=1):
        novo, escolhas = _montar(bruto, ativos, tamanhos, numero)
        # Combinações diferentes podem dar o mesmo vídeo (ex.: a ordem de um bloco que saiu):
        # tenta outra para não repetir conteúdo; a vizinha igual nunca passa se houver saída.
        tentativas = 0
        while total > 1 and tentativas < 60:
            chave = _conteudo(novo)
            if chave != anterior and (chave not in vistos or tentativas >= 30):
                break
            tentativas += 1
            novo, escolhas = _montar(bruto, ativos, tamanhos, rng.randrange(total))
        anterior = _conteudo(novo)
        vistos.add(anterior)
        _duracoes(novo, faixas, rng, escolhas)
        novo["variacao"] = {
            "semente": semente, "indice": indice, "de": n, "mesma_cara": cara,
            "combinacoes": total, "escolhas": escolhas, "resumo": _resumo(escolhas),
        }  # fmt: skip
        pl.normalizar(novo, exigir_construidos=False)  # cada versão sai válida na forma
        saida.append(novo)
    return saida

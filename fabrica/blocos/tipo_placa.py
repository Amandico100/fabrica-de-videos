"""Tipos de bloco ANIMADOS na placa alugada (fatia F4): `fala_para_camera` e `produto_na_mao`.

O bloco aponta para tomadas ou um trecho do vídeo de origem (`fonte.tomadas` / `fonte.trecho`):
é de lá que vêm o movimento, a expressão e a fala. Por trecho, as MESMAS etapas da `modelar` na
placa (`recipes._quadro_chave_da_tomada`): recortar → quadro0 → [rosto-original] → imagem-base
(quadro-chave, com portão: o dono aprova a imagem barata antes de gastar placa).

A animação NÃO é uma etapa por bloco: cada trecho vira um item de placa (`itens_de_placa`), e a
receita `blocos` junta todos os itens do plano em UMA etapa `placa/animar` (uma sessão de placa
por trabalho, com teto) — `etapa_da_placa` abaixo. O vídeo do bloco sai dessa etapa
(`video_<chave>`); com mais de um trecho no bloco, uma etapa `bloco/<id>` cola os pedaços.

Som: o da fala do trecho de origem, convertido na placa para o timbre do personagem (Seed-VC,
igual à `modelar`; nível rascunho sai mudo). Nunca voz criada do texto, e nunca o som gravado do
original.

Diferença entre os dois tipos: `produto_na_mao` exige `elementos.produto` (oferta `of_...` ou
referência de produto da biblioteca `ref_...`) e manda as fotos do produto como referência para a
imagem-base; `fala_para_camera` aceita produto opcional.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from fabrica import blocos as registro
from fabrica import recipes
from fabrica.blocos.contexto import Contexto
from fabrica.db import Rights
from fabrica.providers.base import Cap, RunContext
from fabrica.recipes import TaskSpec, ref

ANIMADOS = ("fala_para_camera", "produto_na_mao")
CHAVE_PLACA = "placa/animar"
FOLGA_DURACAO_S = 0.25  # o bloco pode durar até isto a mais que os trechos (arredondamento)
FOTOS_DO_PRODUTO_MAX = 3  # fotos do produto que vão para a imagem-base
# O que vem do trabalho (o personagem do projeto e o que a API já resolveu) para a imagem-base.
_PARAMS_DO_TRABALHO = ("ficha", "referencia_artifact", "referencias", "referencias_por_papel",
                       "dentes", "referencias_personagem", "qualidade_imagem", "teto_imagem_usd",
                       "aprovar_quadro", "referencia_expressao", "modo", "semente",
                       "prompt_completo", "roupa", "cenario", "instrucao", "variacao",
                       "personagem_id", "ficha_versao")  # fmt: skip


@dataclass
class _Trecho:
    """Uma tomada (ou um trecho) da fonte, com a cara de `Shot` que os ajudantes da modelar leem."""

    id: str | None
    index: int
    start: float
    end: float
    meta: dict[str, Any] = field(default_factory=dict)


# ------------------------------------------------------------------ conferências (sem custo)


def _conferir(bloco: dict[str, Any]) -> list[str]:
    erros = []
    fonte = bloco.get("fonte") or {}
    elementos = bloco.get("elementos") or {}
    if not (fonte.get("tomadas") or fonte.get("trecho")):
        erros.append("o bloco animado parte do vídeo de origem: aponte as tomadas "
                     "(fonte.tomadas, ex.: [3]) ou um trecho (fonte.trecho, ex.: [2, 5.5]); é de "
                     "lá que vêm o movimento e a fala")  # fmt: skip
    if fonte.get("material"):
        erros.append("o bloco animado não usa 'material'; use fonte.tomadas ou fonte.trecho do "
                     "vídeo de origem (foto ou vídeo da biblioteca entram como referência em "
                     "elementos.cenario, elementos.roupa ou elementos.produto)")  # fmt: skip
    if fonte.get("roteiro"):
        erros.append("o bloco animado usa a fala do trecho de origem, não roteiro (voz criada do "
                     "texto não convence; o roteiro fica para a cena gerada)")  # fmt: skip
    if bloco.get("tipo") == "produto_na_mao" and not elementos.get("produto"):
        erros.append("o produto na mão precisa do produto: ponha em elementos.produto a oferta "
                     "(of_...) ou a referência de produto da biblioteca (ref_...)")  # fmt: skip
    if elementos.get("voz"):
        erros.append("elementos.voz ainda não é lido no bloco animado: a voz é a amostra do "
                     "personagem (ficha dele) ou a voz_alvo do trabalho; tire o campo voz")
    return erros


# ------------------------------------------------------------------ planejar


def _trechos(bloco: dict[str, Any], contexto: Contexto, onde: str) -> list[tuple[_Trecho, str]]:
    """(trecho, sufixo) de cada pedaço do bloco, na ordem."""
    source = contexto.source
    fonte = bloco["fonte"]
    if source is None:
        raise ValueError(f"{onde}: o bloco animado precisa do vídeo de origem; escolha o vídeo "
                         "(fonte_id) ao criar o trabalho")  # fmt: skip
    if fonte.get("tomadas"):
        por_indice = {s.index: s for s in contexto.shots}
        faltam = [t for t in fonte["tomadas"] if t not in por_indice]
        if faltam:
            existem = ", ".join(str(i) for i in sorted(por_indice)) or "nenhuma"
            raise ValueError(f"{onde}: a(s) tomada(s) {faltam} não existe(m) no vídeo de origem "
                             f"(existem: {existem})")  # fmt: skip
        saida = []
        for t in fonte["tomadas"]:
            s = por_indice[t]
            saida.append((_Trecho(s.id, s.index, round(s.start, 3), round(s.end, 3),
                                  dict(s.meta or {})), f"t{s.index:03d}"))  # fmt: skip
        return saida
    a, b = fonte["trecho"]
    duracao = float((source.probe or {}).get("duration") or 0)
    if duracao and a >= duracao:
        raise ValueError(f"{onde}: o trecho começa em {a:g} s, mas o vídeo de origem tem "
                         f"{duracao:.1f} s")  # fmt: skip
    if duracao:
        b = min(b, round(duracao, 3))
    # O enquadramento do trecho é o da tomada que mais se sobrepõe a ele (escolhe a imagem da
    # ficha pelo enquadramento, como na modelar).
    melhor = max(contexto.shots, key=lambda s: min(s.end, b) - max(s.start, a), default=None)
    meta = dict(melhor.meta or {}) if melhor is not None and min(melhor.end, b) > max(
        melhor.start, a) else {}
    return [(_Trecho(None, -1, float(a), float(b), meta), "trecho")]


def _referencia_da_biblioteca(valor: str, papel: str, contexto: Contexto,
                              onde: str) -> tuple[str, bool] | None:  # fmt: skip
    """`ref_...` (biblioteca) ou `art_...` (arquivo do projeto) → (artefato, de terceiros).
    Texto livre → None (vira descrição escrita para a imagem-base)."""
    from fabrica import referencias
    from fabrica.services import ServiceError

    if valor.startswith("ref_"):
        if contexto.session is None:
            raise ValueError(f"{onde}: a referência só é lida ao criar o trabalho pelo painel "
                             "ou pela API")  # fmt: skip
        try:
            item = referencias.obter(contexto.session, valor)
        except ServiceError as exc:
            raise ValueError(f"{onde}: {exc}; escolha uma da biblioteca do projeto") from None
        if item.project_id != contexto.project_id:
            raise ValueError(f"{onde}: a referência '{item.nome}' é de outro projeto")
        if item.tipo != papel:
            raise ValueError(f"{onde}: a referência '{item.nome}' é de {item.tipo}, e aqui vai "
                             f"uma de {papel}")  # fmt: skip
        artifact_id = item.artifact_id
    elif valor.startswith("art_"):
        artifact_id = valor
    else:
        return None
    tipo, terceiros = contexto.artefato(artifact_id, f"{onde}, {papel}")
    if tipo != "foto":
        raise ValueError(f"{onde}: a referência de {papel} precisa ser uma foto (veio um vídeo)")
    return artifact_id, terceiros


def _fotos_do_produto(produto: str, contexto: Contexto, onde: str) -> tuple[list[str], bool]:
    """Fotos do produto (oferta ou referência da biblioteca) para a imagem-base."""
    if produto.startswith(("ref_", "art_")):
        achado = _referencia_da_biblioteca(produto, "produto", contexto, onde)
        assert achado is not None
        return [achado[0]], achado[1]
    oferta = contexto.oferta(produto, onde)
    fotos = [m for m in oferta.get("material") or []
             if m.get("artifact") and m.get("tipo") != "video"]  # fmt: skip
    if not fotos:
        raise ValueError(f"{onde}: a oferta '{oferta.get('nome')}' não tem foto do produto; envie "
                         "pelo menos uma foto (a imagem-base copia o produto dela)")  # fmt: skip
    fotos = fotos[:FOTOS_DO_PRODUTO_MAX]
    return ([str(m["artifact"]) for m in fotos],
            any(m.get("origem") == "terceiros" for m in fotos))  # fmt: skip


def _params_do_bloco(bloco: dict[str, Any], contexto: Contexto,
                     onde: str) -> tuple[dict[str, Any], bool]:  # fmt: skip
    """Os parâmetros que a imagem-base da `modelar` leria, montados para este bloco."""
    from fabrica.placa import custo

    job = contexto.job
    assert job is not None
    params = {k: job.params[k] for k in _PARAMS_DO_TRABALHO if k in job.params}
    grupos: dict[str, list[str]] = {k: [str(a) for a in v] for k, v in
                                    (params.get("referencias_por_papel") or {}).items()}
    terceiros = False
    elementos = bloco.get("elementos") or {}
    personagem = elementos.get("personagem")
    if personagem and personagem != params.get("personagem_id"):
        params |= _personagem(personagem, contexto, onde)
        params.pop("referencia_artifact", None)
    for papel in ("roupa", "cenario"):
        valor = elementos.get(papel)
        if not valor:
            continue
        achado = _referencia_da_biblioteca(valor, papel, contexto, onde)
        if achado is None:
            params[papel] = valor  # descrição escrita
        else:
            grupos.setdefault(papel, []).append(achado[0])
            terceiros = terceiros or achado[1]
    if elementos.get("produto"):
        fotos, de_terceiros = _fotos_do_produto(elementos["produto"], contexto, onde)
        grupos.setdefault("produto", []).extend(f for f in fotos if f not in grupos.get(
            "produto", []))
        terceiros = terceiros or de_terceiros
    partes = [bloco.get("instrucao") or params.get("instrucao") or ""]
    if elementos.get("luz"):
        partes.append(f"luz: {elementos['luz']}")
    instrucao = "; ".join(p for p in partes if p)
    if instrucao:
        params["instrucao"] = instrucao
    if grupos:
        params["referencias_por_papel"] = grupos
    params.pop("aprovar_sozinho", None)
    nivel = custo.nivel(contexto.global_.get("qualidade"))
    # Na placa, nível de qualidade = imagem-base pelo laço (rascunho no vídeo rascunho).
    params |= {"motor_video": "placa", "qualidade": nivel.id, "juiz": "nenhum"}
    return params, terceiros


def _personagem(personagem_id: str, contexto: Contexto, onde: str) -> dict[str, Any]:
    from fabrica import ficha, personagens
    from fabrica.db import Character

    if contexto.session is None:
        raise ValueError(f"{onde}: o personagem só é lido ao criar o trabalho pelo painel ou pela "
                         "API")  # fmt: skip
    character = contexto.session.get(Character, personagem_id)
    if character is None:
        raise ValueError(f"{onde}: o personagem '{personagem_id}' não existe; escolha um "
                         "personagem do projeto")  # fmt: skip
    if character.project_id != contexto.project_id:
        raise ValueError(f"{onde}: o personagem '{character.name}' é de outro projeto")
    params = personagens.params_do_personagem(character)
    if ficha.MESTRE not in params["ficha"]:
        raise ValueError(f"{onde}: o personagem '{character.name}' ainda não tem imagem de "
                         "referência; crie a ficha dele antes")  # fmt: skip
    return params


def _voz_do_bloco(bloco: dict[str, Any], contexto: Contexto) -> str:
    from fabrica.placa import voz as placa_voz

    job = contexto.job
    assert job is not None
    voz = str(job.params.get("voz_alvo_artifact") or "").strip()
    if voz:
        return voz
    personagem = (bloco.get("elementos") or {}).get("personagem") or job.params.get(
        "personagem_id")
    return placa_voz.amostra_do_personagem(contexto.session, personagem) or ""


def _planejar(bloco: dict[str, Any], contexto: Contexto) -> registro.SaidaDoTipo:
    bid = bloco["id"]
    onde = f"bloco '{bid}'"
    if contexto.job is None:
        raise ValueError(f"{onde}: o bloco animado só é planejado ao criar o trabalho")
    source = contexto.source
    # Trava de terceiros por projeto: igual à `modelar` na placa.
    recipes.recusar_terceiros_com_trava_fechada(contexto.job, source)
    trechos = _trechos(bloco, contexto, onde)
    params, terceiros = _params_do_bloco(bloco, contexto, onde)
    q = recipes._preparo_do_quadro(params)
    if not q["with_keyframe"]:
        raise ValueError(f"{onde}: o bloco animado anima uma imagem-base e não há de quem: escolha "
                         "o personagem do projeto (ou elementos.personagem), uma referência "
                         "(cenário, roupa, produto) ou escreva a instrução do bloco")  # fmt: skip
    assert source is not None
    voz = _voz_do_bloco(bloco, contexto)
    source_ref = {"artifact": source.artifact_id}
    specs: list[TaskSpec] = []
    itens: list[dict[str, Any]] = []
    for trecho, sufixo in trechos:
        prefix = f"bloco/{bid}/{sufixo}"
        cut_key = f"{prefix}/recortar"
        specs.append(TaskSpec(key=cut_key, capability=Cap.CUT, inputs={"video": source_ref},
                              params={"start": trecho.start, "end": trecho.end},
                              shot_id=trecho.id))  # fmt: skip
        kf_specs, key_key, kf_deps, _ = recipes._quadro_chave_da_tomada(
            trecho, prefix, cut_key, q, params)  # type: ignore[arg-type]
        specs += kf_specs
        itens.append({
            "chave": f"{bid}_{sufixo}", "duracao": round(trecho.end - trecho.start, 3),
            "guia": ref(cut_key), "imagem": ref(key_key, "imagem"),
            "deps": [cut_key, *kf_deps], "voz": voz, "bloco": bid,
        })  # fmt: skip
    soma = round(sum(i["duracao"] for i in itens), 3)
    if bloco["duracao_s"] > soma + FOLGA_DURACAO_S:
        raise ValueError(f"{onde}: o bloco dura {bloco['duracao_s']:g} s, mas o trecho de origem "
                         f"tem só {soma:g} s (o vídeo animado tem o tempo da fala original); "
                         f"use duracao_s até {soma:g} ou aponte mais tomadas")  # fmt: skip
    if len(itens) == 1:
        video = ref(CHAVE_PLACA, f"video_{itens[0]['chave']}")
    else:
        g = contexto.global_
        chave = f"bloco/{bid}"
        specs.append(TaskSpec(
            key=chave, capability=Cap.CONCAT,
            inputs={"partes": [ref(CHAVE_PLACA, f"video_{i['chave']}") for i in itens]},
            params={"width": g["largura"], "height": g["altura"], "fps": g["fps"]},
            depends_on=[CHAVE_PLACA],
        ))  # fmt: skip
        video = ref(chave)
    terceiros = terceiros or (source.rights == Rights.REFERENCE)
    return registro.SaidaDoTipo(specs=specs, video=video, itens_de_placa=itens,
                                terceiros=terceiros, gerado_por_ia=True)  # fmt: skip


# ------------------------------------------------------------------ a etapa única da placa


def etapa_da_placa(itens: list[dict[str, Any]], contexto: Contexto) -> TaskSpec:
    """UMA etapa `placa/animar` para todos os blocos animados do plano (uma sessão de placa por
    trabalho, com teto). Mesmos parâmetros e entradas da `modelar` na placa."""
    from fabrica.placa import custo

    job, source = contexto.job, contexto.source
    assert job is not None and source is not None and itens
    g = contexto.global_
    nivel = custo.nivel(g.get("qualidade"))
    vozes = list(dict.fromkeys(i["voz"] for i in itens if i["voz"]))
    if nivel.voz and len(vozes) > 1:
        raise ValueError("os blocos animados deste vídeo têm personagens com vozes diferentes, e "
                         "a placa troca a fala para UMA voz por vídeo: use o mesmo personagem nos "
                         "blocos ou mande voz_alvo no trabalho")  # fmt: skip
    if nivel.voz and not vozes:
        blocos_ = ", ".join(dict.fromkeys(i["bloco"] for i in itens))
        raise ValueError(
            f"o nível {nivel.nome} troca a fala dos blocos animados ({blocos_}) pela voz do "
            "personagem e não há amostra de voz: envie uma (10 a 30 s) para o personagem (painel: "
            "POST /api/personagens/<id>/voz; linha de comando: fabrica placa voz <personagem> "
            "<arquivo>) ou mande voz_alvo neste vídeo. Sem voz, use a qualidade rascunho (os "
            "blocos animados saem sem som)."
        )  # fmt: skip
    params: dict[str, Any] = {
        "qualidade": nivel.id,
        "tomadas": [{"chave": i["chave"], "duracao": i["duracao"]} for i in itens],
        "semente": int(job.params.get("semente") or 42),
        "fps_saida": g["fps"],
        "largura_saida": g["largura"],
        "altura_saida": g["altura"],
        "espelhar": False,
        # Procedência: o trabalho guarda de que fonte veio cada coisa (para parar de usar uma).
        "fonte": {"id": source.id, "direitos": source.rights, "titulo": source.title},
        "blocos": list(dict.fromkeys(i["bloco"] for i in itens)),
        **recipes._pick(job.params, *recipes._PARAMS_DA_PLACA),
    }  # fmt: skip
    # Resolução da placa: a do plano (`global.resolucao_placa`) vale; senão, a do trabalho.
    resolucao = g.get("resolucao_placa") or job.params.get("resolucao_placa")
    params.pop("resolucao_placa", None)
    if resolucao not in (None, ""):
        params["resolucao_placa"] = str(custo.lado_curto_da_placa(resolucao))
    inputs: dict[str, Any] = {"guias": [i["guia"] for i in itens],
                              "imagens": [i["imagem"] for i in itens]}  # fmt: skip
    if nivel.voz:
        inputs["voz_alvo"] = {"artifact": vozes[0]}
    deps = list(dict.fromkeys(d for i in itens for d in i["deps"]))
    return TaskSpec(key=CHAVE_PLACA, capability=Cap.ANIMATE_BASE, inputs=inputs, params=params,
                    depends_on=deps)  # fmt: skip


def _renderizar(ctx: RunContext) -> tuple[dict[str, Any], dict[str, Any]]:
    raise ValueError("o bloco animado não é feito nesta máquina: o vídeo dele sai da etapa "
                     "placa/animar; refaça o trabalho a partir do plano")  # fmt: skip


def provedores_padrao(plano_bruto: Any) -> dict[str, str]:
    """Imagem-base dos blocos animados pelo laço de qualidade (como a `modelar` na placa)."""
    from fabrica.blocos import plano as plano_mod

    try:
        plano = plano_mod.ler(plano_bruto)
    except ValueError:
        return {}
    blocos_ = plano.get("blocos") if isinstance(plano.get("blocos"), list) else []
    if not any(isinstance(b, dict) and str(b.get("tipo") or "").strip().lower() in ANIMADOS
               for b in blocos_):  # fmt: skip
        return {}
    return recipes._provedores_da_modelar({"motor_video": "placa"})


# ------------------------------------------------------------------ registro

registro.registrar(registro.TipoDeBloco(
    "fala_para_camera", "Fala para a câmera",
    "O personagem do projeto falando para a câmera, com o movimento e a fala de um trecho do "
    "vídeo de origem (imagem-base aprovada por você + placa alugada; a fala vira a voz do "
    "personagem). Produto opcional.",
    construido=True, gratis=False, conferir=_conferir, planejar=_planejar,
    renderizar=_renderizar,
))  # fmt: skip
registro.registrar(registro.TipoDeBloco(
    "produto_na_mao", "Produto na mão",
    "O personagem segurando e mostrando o produto real (as fotos do produto vão para a "
    "imagem-base), com o movimento e a fala de um trecho do vídeo de origem (placa alugada).",
    construido=True, gratis=False, conferir=_conferir, planejar=_planejar,
    renderizar=_renderizar,
))  # fmt: skip

"""Receitas: cada receita é um "app" da fábrica.

Uma receita recebe o trabalho (fonte + tomadas + parâmetros) e devolve o PLANO: a lista
de tarefas com suas dependências. Ela não sabe qual modelo vai executar — só pede
capacidades. Criar um app novo é escrever uma função de plano e registrá-la.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from fabrica import ficha
from fabrica.db import Job, Rights, Shot, Source
from fabrica.providers.base import Cap


@dataclass
class TaskSpec:
    key: str
    capability: str
    inputs: dict[str, Any] = field(default_factory=dict)
    params: dict[str, Any] = field(default_factory=dict)
    depends_on: list[str] = field(default_factory=list)
    shot_id: str | None = None
    gate: bool = False  # exige aprovação humana antes de seguir
    # Tipo do portão: "" = comum (quadro/imagem: entra no "aprovar todos"); "texto" = leitura
    # obrigatória (roteiro): só é aprovado um a um, nunca em lote.
    gate_tipo: str = ""
    # Conferência: chave da etapa que esta confere (precisa estar em depends_on) e quantas
    # tentativas automáticas a conferida ganha antes de parar para o fundador.
    confere: str | None = None
    max_tentativas: int = 3


@dataclass(frozen=True)
class Campo:
    """Um campo do formulário da receita no painel. O painel desenha a tela a partir disto.

    tipo: "texto" | "texto_longo" | "numero" | "sim_nao" | "opcao" (usa `opcoes`) |
    "provedor" (lista os modelos do catálogo para `capacidade`; o valor escolhido vai em
    provider_overrides[capacidade], não em params) | "personagem" | "referencias" | "idioma".
    `grupo` junta campos numa mesma seção da tela (ex.: "Voz", "Acabamento").
    """

    nome: str
    rotulo: str
    tipo: str = "texto"
    ajuda: str = ""
    padrao: Any = None
    opcoes: tuple[str, ...] = ()
    obrigatorio: bool = False
    capacidade: str | None = None
    grupo: str = ""
    # Rótulo de cada opção, na mesma ordem de `opcoes` (vazio: o painel mostra o valor).
    rotulos: tuple[str, ...] = ()


@dataclass(frozen=True)
class Recipe:
    id: str
    title: str
    description: str
    plan: Callable[[Job, Source | None, list[Shot]], list[TaskSpec]]
    params_help: dict[str, str] = field(default_factory=dict)
    precisa_de_fonte: bool = True  # False: trabalho sem vídeo de origem (ex.: rostos)
    # Formulário do painel. Vazio: a receita não aparece na tela "Novo trabalho".
    campos: tuple[Campo, ...] = ()
    # Provedores que a receita sugere quando quem cria o trabalho não escolheu (capacidade ->
    # id do catálogo). O que vier no pedido sempre vale mais. Ex.: imagem-base da `modelar`.
    provedores_padrao: Callable[[dict[str, Any]], dict[str, str]] | None = None


_RECIPES: dict[str, Recipe] = {}


def register(recipe: Recipe) -> None:
    _RECIPES[recipe.id] = recipe


def get_recipe(recipe_id: str) -> Recipe:
    try:
        return _RECIPES[recipe_id]
    except KeyError:
        raise KeyError(
            f"receita '{recipe_id}' não existe (disponíveis: {', '.join(sorted(_RECIPES))})"
        ) from None


def all_recipes() -> list[Recipe]:
    return [_RECIPES[k] for k in sorted(_RECIPES)]


def ref(task_key: str, output: str = "video") -> dict[str, str]:
    return {"task": task_key, "output": output}


def select_shots(shots: list[Shot], params: dict[str, Any]) -> list[Shot]:
    """Filtra as tomadas do trabalho: por índices explícitos e/ou por janela de tempo."""
    chosen = shots
    if params.get("tomadas"):
        wanted = {int(i) for i in params["tomadas"]}
        chosen = [s for s in chosen if s.index in wanted]
    if params.get("ate_segundo") is not None:
        limit = float(params["ate_segundo"])
        chosen = [s for s in chosen if s.end <= limit + 1e-6]
    if not chosen:
        raise ValueError("nenhuma tomada selecionada com esses parâmetros")
    return chosen


# ------------------------------------------------------------------ modelar

# Modos da criação por referência (SPEC-015): "trocar" troca o personagem e só o que as
# referências/frase pedirem; "movimento" mantém movimento, pose e enquadramento e refaz o
# resto pelas referências. Os nomes antigos continuam valendo (substituir ≈ trocar,
# recriar ≈ movimento) para trabalhos já criados.
MODOS_REFERENCIA = ("trocar", "movimento")
MODOS_ANTIGOS = ("substituir", "recriar")
# Diferença de cada versão a partir da 2ª (H10 da SPEC-015): a OpenAI não aceita semente,
# então cada versão pede uma variação pequena e segura. (texto do painel, texto do modelo)
VARIACOES_DE_VERSAO = (
    ("roupa e cabelo caem de outro jeito (outras dobras e mechas)",
     "different natural folds and creases in the clothing and a slightly different fall of "
     "the loose hair strands"),
    ("luz um pouco mais quente",
     "a slightly warmer color temperature of the light (same direction and brightness)"),
    ("luz um pouco mais fria e outras dobras na roupa",
     "a slightly cooler color temperature of the light and different folds in the clothing"),
)  # fmt: skip


def variacao_da_versao(numero: int) -> str | None:
    """Texto (do painel) da variação da versão `numero` (1 = sem variação)."""
    if numero <= 1:
        return None
    return VARIACOES_DE_VERSAO[(numero - 2) % len(VARIACOES_DE_VERSAO)][0]
# Papéis das referências da biblioteca do projeto (fabrica/referencias.py, TIPOS).
PAPEIS_REFERENCIA = ("roupa", "cenario", "objeto", "produto", "outro")


def _referencias_por_papel(params: dict[str, Any]) -> dict[str, list[dict[str, str]]]:
    """Entradas extras do quadro-chave: {papel: [{"artifact": id}, ...]}.

    A API resolve os ids da biblioteca (`referencias`) e grava `referencias_por_papel`
    ({papel: [id do artefato]}); a receita só lê o que já está resolvido.
    """
    grupos = params.get("referencias_por_papel") or {}
    if params.get("referencias") and not grupos:
        raise ValueError(
            "as referências escolhidas não foram resolvidas; crie o trabalho pelo painel ou "
            "pela API (elas conferem se cada imagem é deste projeto)"
        )
    invalidos = sorted(set(grupos) - set(PAPEIS_REFERENCIA))
    if invalidos:
        raise ValueError(f"papéis de referência inválidos: {invalidos}")
    return {
        papel: [{"artifact": str(a)} for a in grupos[papel]]
        for papel in PAPEIS_REFERENCIA
        if grupos.get(papel)
    }


# Juiz automático do quadro-chave (SPEC-008). "rosto": semelhança de rosto local, grátis;
# "ia": juiz por visão, pago; "rosto+ia": primeiro o grátis, o pago só se o grátis passou.
JUIZES = ("nenhum", "rosto", "ia", "rosto+ia")
LIMIAR_IA_PADRAO = 7.0


def _numero(params: dict[str, Any], nome: str, minimo: float, maximo: float) -> float | None:
    valor = params.get(nome)
    if valor in (None, ""):
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        raise ValueError(f"'{nome}' precisa ser um número (veio {valor!r})") from None
    if not minimo <= numero <= maximo:
        raise ValueError(f"'{nome}' precisa estar entre {minimo:g} e {maximo:g} (veio {numero:g})")
    return numero


def _juiz_da_modelar(
    params: dict[str, Any], *, with_keyframe: bool, mestre: str | None
) -> dict[str, Any] | None:
    """Confere e resolve os parâmetros do juiz. None = sem juiz (comportamento de antes)."""
    tipo = str(params.get("juiz") or "nenhum").strip().lower()
    if tipo not in JUIZES:
        raise ValueError(
            f"juiz '{tipo}' não existe: use nenhum, rosto (grátis, compara o rosto com o "
            "rosto-mestre), ia (pago, um modelo olha o quadro) ou rosto+ia"
        )
    if tipo == "nenhum":
        if params.get("aprovar_sozinho"):
            raise ValueError(
                "'aprovar sozinho' só funciona com juiz: sem juiz, ninguém confere o quadro"
            )
        return None
    if not with_keyframe:
        raise ValueError(
            "o juiz confere o quadro-chave, e este trabalho não tem quadro-chave: escolha um "
            "personagem, uma referência ou escreva o que muda"
        )
    if "rosto" in tipo and not mestre:
        raise ValueError(
            "o juiz 'rosto' compara o quadro com o rosto-mestre do personagem, e este trabalho "
            "não tem personagem com rosto-mestre. Escolha um personagem, ou use o juiz 'ia' ou "
            "'nenhum'."
        )
    return {
        "tipo": tipo,
        "limiar_rosto": _numero(params, "limiar_rosto", 0.0, 1.0),
        "limiar_ia": LIMIAR_IA_PADRAO if (lim := _numero(params, "limiar_ia", 0.0, 10.0)) is None
        else lim,
        "max_tentativas": _inteiro(params, "max_tentativas", 3, 1, 5),
        # Portão humano depois do juiz: ligado por padrão; "aprovar sozinho" desliga.
        "portao": bool(params.get("aprovar_quadro", True)) and not params.get("aprovar_sozinho"),
    }


def _conferencias_do_quadro(
    juiz: dict[str, Any],
    *,
    prefix: str,
    key_key: str,
    frame_key: str,
    shot_id: str,
    mestre: str | None,
    personagem: list[dict[str, str]],
    referencias: list[dict[str, str]],
    keyframe_params: dict[str, Any],
) -> list[TaskSpec]:
    """Etapas de conferência do quadro-chave. O portão humano fica na ÚLTIMA delas."""
    specs: list[TaskSpec] = []
    comum = {"devolver_motivo": True}
    if "rosto" in juiz["tipo"]:
        rosto_params: dict[str, Any] = comum | {"juiz": "rosto"}
        if juiz["limiar_rosto"] is not None:
            rosto_params["limiar"] = juiz["limiar_rosto"]
        specs.append(
            TaskSpec(
                key=f"{prefix}/conferir-rosto",
                capability=Cap.FACE_SIMILARITY,
                inputs={"imagem": ref(key_key, "imagem"), "mestre": {"artifact": str(mestre)}},
                params=rosto_params,
                depends_on=[key_key],
                shot_id=shot_id,
                confere=key_key,
                max_tentativas=juiz["max_tentativas"],
            )
        )
    if "ia" in juiz["tipo"].split("+"):
        inputs: dict[str, Any] = {"original": ref(frame_key, "imagem")}
        if personagem:
            inputs["personagem"] = list(personagem)
        if referencias:
            inputs["referencias"] = list(referencias)
        inputs["imagens"] = [ref(key_key, "imagem")]
        ia_params = comum | {"juiz": "ia", "tarefa": "quadro_chave",
                             "limiar": juiz["limiar_ia"]}  # fmt: skip
        ia_params |= _pick(keyframe_params, "instrucao", "modo", "roupa", "cenario")
        specs.append(
            TaskSpec(
                key=f"{prefix}/conferir-ia",
                capability=Cap.JUDGE,
                inputs=inputs,
                params=ia_params,
                # Depois do grátis: o pago só roda se o rosto passou.
                depends_on=[key_key, frame_key, *(s.key for s in specs)],
                shot_id=shot_id,
                confere=key_key,
                max_tentativas=juiz["max_tentativas"],
            )
        )
    if juiz["portao"]:
        specs[-1].gate = True
        specs[-1].params["portao_humano"] = True
    return specs


def _preparo_do_quadro(params: dict[str, Any]) -> dict[str, Any]:
    """O que todas as tomadas da `modelar` usam para o quadro-chave (a imagem-base).

    Com ficha (personagem), cada tomada recebe as imagens que combinam com o enquadramento
    medido na importação. Sem ficha, a imagem única de sempre.
    """
    ficha_roles: dict[str, str] = dict(params.get("ficha") or {})
    if ficha_roles and ficha.MESTRE not in ficha_roles:
        raise ValueError("a ficha do personagem não tem o rosto-mestre")
    character = params.get("referencia_artifact")
    if ficha_roles:
        character = ficha_roles[ficha.MESTRE]
    keyframe_params = {
        k: params[k] for k in ("roupa", "cenario", "prompt_completo", "semente") if k in params
    }
    # Imagem-base no laço de qualidade (fabrica/qualidade_imagem.py): máximo por padrão (paga-se
    # uma vez por tomada e é o que mais pesa); rascunho só no vídeo rascunho da placa. Provedor
    # que não é o laço ignora estes parâmetros.
    keyframe_params["qualidade_imagem"] = str(params.get("qualidade_imagem") or "").strip() or (
        "rascunho" if motor_video(params) == "placa" and params.get("qualidade") == "rascunho"
        else "maximo"
    )
    if params.get("teto_imagem_usd") not in (None, ""):
        keyframe_params["teto_imagem_usd"] = params["teto_imagem_usd"]
    # Dentes da bíblia (vazio: o provedor usa o padrão de dentes bonitos e naturais).
    if ficha_roles and str(params.get("dentes") or "").strip():
        keyframe_params["dentes"] = str(params["dentes"]).strip()
    max_refs = _inteiro(params, "referencias_personagem", ficha.REFS_QUADRO_PADRAO, 1,
                        ficha.REFS_QUADRO_MAX)  # fmt: skip
    # Criar por referência (SPEC-015): imagens da biblioteca por papel, frase "o que muda" e
    # modo. Sem nada disso, o plano é exatamente o de antes.
    modo = params.get("modo")
    if modo is not None and modo not in MODOS_REFERENCIA + MODOS_ANTIGOS:
        raise ValueError(
            f"modo '{modo}' não existe: use 'trocar' (troca só o que você pedir) ou "
            "'movimento' (mantém só o movimento e refaz a cena)"
        )
    ref_inputs = _referencias_por_papel(params)
    instrucao = str(params.get("instrucao") or "").strip()
    if instrucao:
        keyframe_params["instrucao"] = instrucao
    if modo in MODOS_REFERENCIA:
        keyframe_params["modo"] = modo
    if variacao := str(params.get("variacao") or "").strip():
        # Versões 2 a 4 do mesmo lote (H10): diferença pequena que não toca identidade, pose,
        # enquadramento nem expressão. O painel mostra o texto em português.
        keyframe_params["variacao"] = dict(VARIACOES_DE_VERSAO).get(variacao, variacao)
    # Sem personagem, referências ou frase sozinhas também pedem quadro-chave: a pessoa do
    # vídeo fica, e muda só a roupa, o cenário ou o objeto.
    with_keyframe = bool(character or ref_inputs or instrucao)
    juiz = _juiz_da_modelar(params, with_keyframe=with_keyframe, mestre=character)
    return {
        "ficha_roles": ficha_roles, "character": character, "keyframe_params": keyframe_params,
        "max_refs": max_refs, "ref_inputs": ref_inputs, "instrucao": instrucao,
        "with_keyframe": with_keyframe, "juiz": juiz,
    }  # fmt: skip


def _quadro_chave_da_tomada(
    shot: Shot,
    prefix: str,
    video_key: str,
    q: dict[str, Any],
    params: dict[str, Any],
) -> tuple[list[TaskSpec], str, list[str], str | None]:
    """Etapas do quadro-chave de uma tomada: quadro0 → [rosto-original] → quadro-chave →
    [conferências]. Devolve (etapas, chave do quadro-chave, de quem o vídeo depende, personagem
    da tomada). `video_key`: etapa que entrega o vídeo da tomada (recorte ou recorte espelhado).
    """
    specs: list[TaskSpec] = []
    character, ficha_roles, juiz = q["character"], q["ficha_roles"], q["juiz"]
    ref_inputs = q["ref_inputs"]
    shot_character = character
    shot_keyframe_params = dict(q["keyframe_params"])
    extra_refs: dict[str, Any] = {}
    if ficha_roles:
        framing = (shot.meta or {}).get("enquadramento")
        roles, why = ficha.referencias_do_quadro(ficha_roles, framing, q["max_refs"])
        shot_character = ficha_roles[roles[0]]
        shot_keyframe_params["referencias"] = roles
        if framing and framing.get("tipo"):
            shot_keyframe_params["enquadramento"] = {
                "tipo": framing["tipo"], "lado": framing.get("lado", "frente")
            }  # fmt: skip
        if why:
            shot_keyframe_params["motivo_referencia"] = why
        # Provedor que aceita várias imagens lê "personagens"; os demais, a primeira.
        if len(roles) > 1:
            extra_refs["personagens"] = [{"artifact": ficha_roles[r]} for r in roles]
    frame_key, key_key = f"{prefix}/quadro0", f"{prefix}/quadro-chave"
    specs.append(
        TaskSpec(
            key=frame_key,
            capability=Cap.FRAME,
            inputs={"video": ref(video_key)},
            params={"t": 0.0},
            depends_on=[video_key],
            shot_id=shot.id,
        )
    )
    key_deps = [frame_key]
    if shot_character and params.get("referencia_expressao", True):
        # Recorte do rosto original (local, grátis): o quadro-chave copia dele a
        # boca, os olhos e a inclinação da cabeça, e só a identidade vem do
        # personagem. Sem rosto, a etapa conclui sem saída e o quadro segue sem ele.
        crop_key = f"{prefix}/rosto-original"
        specs.append(
            TaskSpec(
                key=crop_key,
                capability=Cap.FACE_CROP,
                inputs={"imagem": ref(frame_key, "imagem")},
                depends_on=[frame_key],
                shot_id=shot.id,
            )
        )
        extra_refs["expressao"] = ref(crop_key, "imagem") | {"opcional": "sim"}
        key_deps.append(crop_key)
    specs.append(
        TaskSpec(
            key=key_key,
            capability=Cap.KEYFRAME,
            inputs={
                "quadro": ref(frame_key, "imagem"),
                **({"personagem": {"artifact": shot_character}} if shot_character else {}),
                **extra_refs,
                **ref_inputs,
            },
            params=shot_keyframe_params,
            depends_on=key_deps,
            shot_id=shot.id,
            # Portão ligado por padrão: ninguém gasta GPU de vídeo sem ver o quadro.
            # Com juiz, o portão passa para a (última) conferência: o juiz olha
            # primeiro e o fundador aprova já vendo a nota.
            gate=bool(params.get("aprovar_quadro", True)) and juiz is None,
        )
    )
    deps = [key_key]
    if juiz is not None:
        personagem_imgs = list(
            extra_refs.get("personagens")
            or ([{"artifact": shot_character}] if shot_character else [])
        )
        # O juiz compara os dentes do quadro com os da ficha, mesmo se o corte de
        # imagens do quadro-chave os deixou de fora.
        for papel in ficha.PAPEIS_DENTES:
            item = {"artifact": ficha_roles[papel]} if papel in ficha_roles else None
            if item and item not in personagem_imgs:
                personagem_imgs.append(item)
        conferencias = _conferencias_do_quadro(
            juiz, prefix=prefix, key_key=key_key, frame_key=frame_key,
            shot_id=shot.id, mestre=character, personagem=personagem_imgs,
            referencias=[i for itens in ref_inputs.values() for i in itens],
            keyframe_params=shot_keyframe_params,
        )  # fmt: skip
        specs += conferencias
        deps += [c.key for c in conferencias]
    return specs, key_key, deps, shot_character


def _plan_modelar(job: Job, source: Source, shots: list[Shot]) -> list[TaskSpec]:
    """Troca o personagem tomada a tomada e remonta o vídeo.

    Sem personagem de referência:  recortar → transformar → ajustar → montar → comparar
    Com personagem de referência:  recortar → quadro0 → quadro-chave → transformar → ajustar...

    O quadro-chave é o primeiro quadro da tomada já com o nosso personagem, roupa e cenário.
    Custa centavos e dá para aprovar ANTES de gastar GPU de vídeo. Cada tomada é
    independente: refazer uma não toca nas outras.
    """
    params = job.params
    if motor_video(params) == "placa":
        return _plan_modelar_placa(job, source, shots)
    selected = select_shots(shots, params)
    source_ref = {"artifact": source.artifact_id}
    # A etapa de vídeo também recebe roupa e cenário escritos: quem edita por instrução
    # (hf-joyai-video-edit) monta a frase com eles; os demais provedores ignoram.
    transform_params = {
        k: params[k] for k in ("modo", "resolucao", "semente", "roupa", "cenario") if k in params
    }
    q = _preparo_do_quadro(params)
    if q["instrucao"]:
        transform_params["instrucao"] = q["instrucao"]
    with_keyframe = q["with_keyframe"]
    specs: list[TaskSpec] = []
    parts: list[dict[str, str]] = []
    originals: list[dict[str, str]] = []
    for shot in selected:
        prefix = f"t{shot.index:03d}"
        cut_key, swap_key = f"{prefix}/recortar", f"{prefix}/transformar"
        fit_key = f"{prefix}/ajustar"
        specs.append(
            TaskSpec(
                key=cut_key,
                capability=Cap.CUT,
                inputs={"video": source_ref},
                params={"start": shot.start, "end": shot.end},
                shot_id=shot.id,
            )
        )
        swap_inputs: dict[str, Any] = {"video": ref(cut_key)}
        swap_deps = [cut_key]
        if with_keyframe:
            kf_specs, key_key, kf_deps, shot_character = _quadro_chave_da_tomada(
                shot, prefix, cut_key, q, params
            )
            specs += kf_specs
            swap_inputs["quadro"] = ref(key_key, "imagem")
            if shot_character:
                swap_inputs["personagem"] = {"artifact": shot_character}
            swap_deps += kf_deps
        specs.append(
            TaskSpec(
                key=swap_key,
                capability=Cap.REPLACE_CHARACTER,
                inputs=swap_inputs,
                params=transform_params,
                depends_on=swap_deps,
                shot_id=shot.id,
            )
        )
        # O clipe gerado volta a ter a duração, a taxa de quadros e o som do original.
        specs.append(
            TaskSpec(
                key=fit_key,
                capability=Cap.CONFORM,
                inputs={"video": ref(swap_key), "original": ref(cut_key)},
                depends_on=[swap_key, cut_key],
                shot_id=shot.id,
            )
        )
        originals.append(ref(cut_key))
        parts.append(ref(fit_key))

    frame = {
        "width": source.probe["width"],
        "height": source.probe["height"],
        "fps": source.probe["fps"] or 30,
    }
    specs.append(
        TaskSpec(
            key="final/original",
            capability=Cap.CONCAT,
            inputs={"partes": originals},
            params=frame,
            depends_on=[r["task"] for r in originals],
        )
    )
    specs.append(
        TaskSpec(
            key="final/montar",
            capability=Cap.CONCAT,
            inputs={"partes": parts},
            params=frame,
            depends_on=[r["task"] for r in parts],
        )
    )
    finishing, novo = _finishing_specs(params, "final/montar")
    specs += finishing
    specs.append(
        TaskSpec(
            key="final/comparar",
            capability=Cap.COMPARE,
            inputs={"esquerda": ref("final/original"), "direita": ref(novo)},
            params={"left_label": "ORIGINAL", "right_label": "FABRICA"},
            depends_on=["final/original", novo],
        )
    )
    return specs


# ------------------------------------------------------------------ modelar na placa alugada

MOTORES_VIDEO = ("servico", "placa")


def motor_video(params: dict[str, Any]) -> str:
    """Onde a `modelar` gera o vídeo. O pedido manda; sem pedido, nível de qualidade (do
    trabalho, do lote ou do padrão do projeto) quer dizer placa, porque os níveis só existem
    nela; sem nada, o modo antigo por serviço (régua), para trabalhos e testes antigos."""
    pedido = str(params.get("motor_video") or "").strip().lower()
    if pedido:
        if pedido not in MOTORES_VIDEO:
            raise ValueError(f"motor_video '{pedido}' não existe: use placa ou servico")
        return pedido
    return "placa" if params.get("qualidade") else "servico"
# Parâmetros da receita que vão direto para a etapa de placa (o provedor lê).
_PARAMS_DA_PLACA = ("descricao_personagem", "roupa", "cenario", "texto_wan", "texto_pose",
                    "teto_placa_usd", "prazo_max_min", "espera_placa_min", "texto_fundo",
                    "recorte_extra", "resolucao_placa")  # fmt: skip


IMAGEM_BASE_MAXIMA = "maximo-quadro"  # laço Nano Banana Pro + juiz (fabrica/qualidade_imagem.py)


def _provedores_da_modelar(params: dict[str, Any]) -> dict[str, str]:
    """Na placa, a imagem-base sai pelo laço de qualidade: o campeão de image.keyframe se houver;
    senão, `maximo-quadro` pelo nome (se estiver no catálogo)."""
    from fabrica import catalog

    try:
        if motor_video(params) != "placa":
            return {}
    except ValueError:
        return {}
    try:
        catalog.choose(Cap.KEYFRAME)
        return {}  # há campeão: ele vale
    except catalog.CatalogError:
        pass
    ids = {e.id for e in catalog.load() if e.capability == Cap.KEYFRAME}
    return {Cap.KEYFRAME: IMAGEM_BASE_MAXIMA} if IMAGEM_BASE_MAXIMA in ids else {}


def recusar_terceiros_com_trava_fechada(job: Job, source: Source | None) -> None:
    """Trava de terceiros por projeto (SPEC-017, K23/K24): fechada = recusa já na criação.
    Aberta, o motor confere cada etapa de fora (nível e "só o trecho", K25b). Vale para a
    `modelar` na placa e para os blocos animados da receita `blocos`."""
    if source is None or source.rights != Rights.REFERENCE:
        return
    from fabrica import procedencia

    projeto = job.project
    trava = procedencia.nivel_terceiros(projeto)
    if trava == procedencia.FECHADO:
        raise ValueError(procedencia.motivo_trava_terceiros(
            trava, "", projeto_slug=projeto.slug, fonte_id=source.id))  # fmt: skip


def _plan_modelar_placa(job: Job, source: Source, shots: list[Shot]) -> list[TaskSpec]:
    """Modelar no modo "animar a imagem-base na placa" (receita aprovada pelo dono, R15).

    Por tomada: recortar → [espelhar] → quadro0 → [rosto-original] → imagem-base (quadro-chave,
    com portão: o dono aprova a imagem barata antes de gastar placa) → [conferências].
    Depois, UMA etapa `placa/animar` para o trabalho inteiro (uma sessão de placa: ligar custa
    minutos de espera) que anima cada imagem-base com a atuação e troca a voz; e então
    montar → acabamento → comparar. O vídeo final não leva imagem nem som gravado do original.

    `qualidade`: rascunho (16 qps, sem voz), padrao (24 qps + voz + acabamento) ou maximo
    (padrão + melhor de 2 gerações pelo medidor + ampliação). Ver fabrica/placa/custo.py.
    """
    from fabrica.placa import custo

    params = job.params
    nivel = custo.nivel(params.get("qualidade"))
    custo.lado_curto_da_placa(params.get("resolucao_placa"))  # 480 ou 720; outro valor: recusa já
    camadas = bool(params.get("camadas"))
    if camadas and nivel.id != "maximo":
        raise ValueError(
            "camadas (fundo com vida) são do nível máximo: escolha qualidade máximo ou desligue "
            "as camadas"
        )
    recusar_terceiros_com_trava_fechada(job, source)
    selected = select_shots(shots, params)
    # O laço de qualidade da imagem-base já julga (gerar → medir → juiz → corrigir): sem a
    # conferência por juiz de novo. O portão humano da imagem-base continua.
    q = _preparo_do_quadro({k: v for k, v in params.items() if k != "aprovar_sozinho"}
                           | {"juiz": "nenhum"})
    if not q["with_keyframe"]:
        raise ValueError(
            "o modo placa anima uma imagem-base: escolha um personagem, uma referência (roupa, "
            "cenário) ou escreva o que muda"
        )
    from fabrica import receitas_fala

    # Fala nova (receitas_fala.py): gravação de uma pessoa (1ª opção) ou voz criada do texto.
    fala_pedida = receitas_fala.fala_nova_pedida(params)
    if fala_pedida and camadas:
        raise ValueError("fala nova e camadas (fundo com vida) ainda não andam juntas: escolha "
                         "uma das duas")
    voz_alvo = str(params.get("voz_alvo_artifact") or "").strip()
    if (nivel.voz or fala_pedida) and not voz_alvo:
        # A amostra da voz guardada na ficha do personagem (biblioteca), se houver.
        from sqlalchemy.orm import object_session

        from fabrica.placa import voz as placa_voz

        session = object_session(job)
        voz_alvo = placa_voz.amostra_do_personagem(session, params.get("personagem_id")) or ""
    if nivel.voz and not voz_alvo and not fala_pedida:
        raise ValueError(
            f"o nível {nivel.nome} troca a voz pela do personagem e não há amostra de voz: envie "
            "uma (10 a 30 s) para o personagem (painel: POST /api/personagens/<id>/voz; linha de "
            "comando: fabrica placa voz <personagem> <arquivo>) ou mande voz_alvo neste vídeo. "
            "Sem voz, use o nível rascunho (sai sem som)."
        )
    cenario_limpo = None
    if camadas:
        cenarios = q["ref_inputs"].get("cenario") or []
        if not cenarios:
            raise ValueError(
                "as camadas precisam de uma imagem do cenário SEM pessoa: escolha uma referência "
                "de cenário da biblioteca do projeto (a placa de fundo nasce dela, uma vez por "
                "cenário)"
            )
        cenario_limpo = cenarios[0]
    espelhar = bool(params.get("espelhar"))
    source_ref = {"artifact": source.artifact_id}
    specs: list[TaskSpec] = []
    guias: list[dict[str, str]] = []
    imagens: list[dict[str, str]] = []
    deps: list[str] = []
    tomadas: list[dict[str, Any]] = []
    originals: list[dict[str, str]] = []
    for shot in selected:
        prefix = f"t{shot.index:03d}"
        cut_key = f"{prefix}/recortar"
        specs.append(
            TaskSpec(key=cut_key, capability=Cap.CUT, inputs={"video": source_ref},
                     params={"start": shot.start, "end": shot.end}, shot_id=shot.id)
        )  # fmt: skip
        video_key = cut_key
        if espelhar:
            # Na atuação, ANTES de gerar: o texto e o rosto gerados saem do lado certo.
            video_key = f"{prefix}/espelhar"
            specs.append(
                TaskSpec(key=video_key, capability=Cap.MIRROR, inputs={"video": ref(cut_key)},
                         depends_on=[cut_key], shot_id=shot.id)
            )  # fmt: skip
        kf_specs, key_key, kf_deps, _ = _quadro_chave_da_tomada(shot, prefix, video_key, q, params)
        specs += kf_specs
        guias.append(ref(video_key))
        imagens.append(ref(key_key, "imagem"))
        deps += [video_key, *kf_deps]
        tomadas.append({"chave": prefix, "duracao": round(shot.end - shot.start, 3)})
        originals.append(ref(cut_key))
    if params.get("revisar_mencoes"):
        # Menções do original (nome, @, preço, cupom): transcreve a fonte nesta máquina, marca os
        # trechos e PARA para o dono revisar antes de gastar placa (plano, seção 5.6).
        specs.append(
            TaskSpec(key="fonte/transcrever", capability=Cap.TRANSCRIBE,
                     inputs={"video": source_ref},
                     params=_pick(params, "modelo_whisper", "idioma"))
        )  # fmt: skip
        specs.append(
            TaskSpec(key="fonte/mencoes", capability=Cap.MENTIONS,
                     inputs={"transcricao": ref("fonte/transcrever", "transcricao")},
                     depends_on=["fonte/transcrever"], gate=True, gate_tipo="texto")
        )  # fmt: skip
        deps.append("fonte/mencoes")
    probe = source.probe or {}
    placa_params: dict[str, Any] = {
        "qualidade": nivel.id,
        "tomadas": tomadas,
        "semente": int(params.get("semente") or 42),
        "fps_saida": probe.get("fps") or 30,
        "largura_saida": probe.get("width") or 1080,
        "altura_saida": probe.get("height") or 1920,
        "espelhar": espelhar,
        # Procedência: o trabalho guarda de que fonte veio cada coisa (para parar de usar uma).
        "fonte": {"id": source.id, "direitos": source.rights, "titulo": source.title},
        **_pick(params, *_PARAMS_DA_PLACA),
    }
    placa_inputs: dict[str, Any] = {"guias": guias, "imagens": imagens}
    if nivel.voz and not fala_pedida:  # com fala nova, a voz do original não é convertida
        placa_inputs["voz_alvo"] = {"artifact": voz_alvo}
    fala_transcricao = None
    if fala_pedida:
        fala_specs, audio_novo, fala_transcricao = receitas_fala.specs_da_fala_nova(job, voz_alvo)
        specs += fala_specs
        deps += [s.key for s in fala_specs]
        placa_inputs["audio_novo"] = audio_novo
        placa_params["fala_nova"] = fala_pedida
        placa_params["texto_fala"] = receitas_fala.texto_da_cena(params)
    if cenario_limpo is not None:
        placa_inputs["cenario_limpo"] = cenario_limpo
        placa_params["camadas"] = True
    specs.append(
        TaskSpec(key="placa/animar", capability=Cap.ANIMATE_BASE, inputs=placa_inputs,
                 params=placa_params, depends_on=list(dict.fromkeys(deps)))
    )  # fmt: skip
    frame = {"width": probe["width"], "height": probe["height"], "fps": probe["fps"] or 30}
    specs.append(
        TaskSpec(key="final/original", capability=Cap.CONCAT, inputs={"partes": originals},
                 params=frame, depends_on=[r["task"] for r in originals])
    )  # fmt: skip
    partes = [ref("placa/animar", f"video_{t['chave']}") for t in tomadas]
    if fala_pedida:  # o vídeo inteiro já dublado com a fala nova (mesma sessão de placa)
        partes = [ref("placa/animar", "video_fala")]
    specs.append(
        TaskSpec(key="final/montar", capability=Cap.CONCAT, inputs={"partes": partes},
                 params=frame, depends_on=["placa/animar"])
    )  # fmt: skip
    # Acabamento: ligado por padrão no padrão e no máximo (o que vier no pedido vale mais).
    acabamento = {"som": nivel.acabamento} | params
    finishing, novo = _finishing_specs(acabamento, "final/montar", transcricao=fala_transcricao)
    specs += finishing
    specs.append(
        TaskSpec(key="final/comparar", capability=Cap.COMPARE,
                 inputs={"esquerda": ref("final/original"), "direita": ref(novo)},
                 params={"left_label": "ORIGINAL", "right_label": "FABRICA"},
                 depends_on=["final/original", novo])
    )  # fmt: skip
    return specs


# ------------------------------------------------------------------ cadeia de acabamento

# Vídeo entregue: o último elo de acabamento que ficou pronto; sem acabamento, o montado.
DELIVERY_ORDER = ("final/som", "final/legendar", "final/cameras", "final/montar", "final/voz")
DELIVERY_ORDER += ("final/montar-cenas",)  # criar (SPEC-007): o vídeo montado das imagens


def delivered_key(outputs: dict[str, str]) -> str | None:
    """Chave da tarefa cujo vídeo é o entregue ("saída final")."""
    return next((k for k in DELIVERY_ORDER if k in outputs), None)


def delivered_keys(outputs: dict[str, str]) -> list[str]:
    """Todos os vídeos entregues: o principal e as variações do mesmo trabalho, que levam o
    nome dele com "-v2", "-v3"... (ex.: final/loja, final/loja-v2, final/loja-v3)."""
    principal = delivered_key(outputs)
    if principal is None:
        return []
    extras = sorted(k for k in outputs if k.startswith(f"{principal}-v"))
    return [principal, *extras]


def _pick(params: dict[str, Any], *names: str) -> dict[str, Any]:
    return {k: params[k] for k in names if k in params}


def _estilo_voz(params: dict[str, Any]) -> dict[str, Any]:
    """Estilo da VOZ para a etapa de fala (o provedor lê `estilo`).

    Nome oficial: `estilo_voz`. `estilo` continua aceito nas receitas em que sempre foi o da
    voz (narrar, criar); nas de legenda (traduzir, dublar) `estilo` é o da legenda.
    """
    for nome in ("estilo_voz", "estilo"):
        if params.get(nome) not in (None, ""):
            return {"estilo": params[nome]}
    return {}


def _finishing_specs(
    params: dict[str, Any],
    start: str | dict[str, str],
    *,
    default_on: bool = False,
    transcricao: dict[str, str] | None = None,
) -> tuple[list[TaskSpec], str | None]:
    """Cadeia de acabamento: transcrever → câmeras → legendar → som (só os elos ligados).

    Câmeras vêm antes da legenda (a legenda não é aproximada junto) e o som por último.
    `start` é a tarefa que entrega o vídeo de partida, ou a referência direta à fonte.
    `transcricao`: transcrição pronta (ex.: a que veio da voz gerada); dispensa transcrever.
    Devolve as tarefas e a chave do último elo (None se nada foi ligado e não há tarefa).
    """
    legendas = bool(params.get("legendas", default_on))
    cameras = bool(params.get("cameras", default_on))
    som = bool(params.get("som", default_on))
    _check_ai_audio_params(params, som=som, cameras=cameras)
    specs: list[TaskSpec] = []
    current = start if isinstance(start, str) else None
    video = ref(start) if isinstance(start, str) else start
    deps = [current] if current else []
    current_ref = video
    transcript = None
    transcript_dep: str | None = "final/transcrever"
    if transcricao is not None:
        transcript, transcript_dep = transcricao, transcricao.get("task")
    elif legendas or cameras:
        specs.append(
            TaskSpec(
                key="final/transcrever",
                capability=Cap.TRANSCRIBE,
                inputs={"video": video},
                params=_pick(params, "modelo_whisper", "idioma"),
                depends_on=list(deps),
            )
        )
        transcript = ref("final/transcrever", "transcricao")
    steps: list[tuple[bool, str, str, tuple[str, ...]]] = [
        (cameras, "final/cameras", Cap.MULTICAM, ("zoom", "movimento", "foco", "semente")),
        (legendas, "final/legendar", Cap.CAPTIONS,
         ("estilo_legenda", "cor_destaque", "legenda_posicao", "legenda_existente")),
        (som, "final/som", Cap.AUDIO_MASTER, ("efeitos", "trilha", "volume_trilha")),
    ]
    for on, key, capability, names in steps:
        if not on:
            continue
        inputs: dict[str, Any] = {"video": current_ref}
        step_deps = [current] if current else []
        if capability in (Cap.MULTICAM, Cap.CAPTIONS):
            inputs["transcricao"] = transcript
            if transcript_dep:
                step_deps.append(transcript_dep)
        if capability == Cap.AUDIO_MASTER and cameras:
            inputs["planos"] = ref("final/cameras", "planos")
            step_deps.append("final/cameras")
        if capability == Cap.AUDIO_MASTER:
            extra_specs, extra_inputs = _ai_audio_specs(params, video, deps, cameras=cameras)
            specs += extra_specs
            inputs |= extra_inputs
            step_deps += [s.key for s in extra_specs]
        specs.append(
            TaskSpec(
                key=key,
                capability=capability,
                inputs=inputs,
                params=_pick(params, *names),
                depends_on=list(dict.fromkeys(step_deps)),
            )
        )
        current, current_ref = key, ref(key)
    return specs, current


# Sons de corte gerados por IA (efeitos_ia): descrição em inglês (o modelo rende melhor) e
# duração mínima aceita pelo serviço; o acabamento corta o excesso.
_AI_SFX = {
    "whoosh": ("short fast cinematic whoosh transition, clean, no music", 1.0),
    "pop": ("short soft pop click, clean user interface sound, no music", 0.5),
}


def _check_ai_audio_params(params: dict[str, Any], *, som: bool, cameras: bool) -> None:
    """Combinações sem sentido dos parâmetros de áudio por IA viram erro claro, antes de gastar."""
    descricao = str(params.get("trilha_descricao") or "").strip()
    if descricao and params.get("trilha"):
        raise ValueError(
            "escolha só um: 'trilha' (música sua) ou 'trilha_descricao' (música gerada por IA)"
        )
    if descricao and not som:
        raise ValueError("'trilha_descricao' precisa do acabamento de som ligado (som)")
    if params.get("efeitos_ia"):
        if not (som and cameras):
            raise ValueError(
                "'efeitos_ia' precisa de som e câmeras ligados: os efeitos tocam nos cortes"
            )
        if str(params.get("efeitos", "sutil")) == "nenhum":
            raise ValueError("'efeitos_ia' não combina com efeitos='nenhum'")


def _ai_audio_specs(
    params: dict[str, Any], video: dict[str, str], deps: list[str], *, cameras: bool
) -> tuple[list[TaskSpec], dict[str, Any]]:
    """Etapas pagas opcionais que alimentam o som: trilha gerada e sons de corte por IA."""
    specs: list[TaskSpec] = []
    inputs: dict[str, Any] = {}
    descricao = str(params.get("trilha_descricao") or "").strip()
    if descricao:
        # A trilha mede a duração no vídeo de partida (a cadeia não muda a duração).
        specs.append(
            TaskSpec(
                key="final/trilha",
                capability=Cap.MUSIC,
                inputs={"video": video},
                params={"descricao": descricao},
                depends_on=list(deps),
            )
        )
        inputs["trilha"] = ref("final/trilha", "audio")
    if params.get("efeitos_ia") and cameras:
        for nome, (texto, segundos) in _AI_SFX.items():
            key = f"final/efeito-{nome}"
            specs.append(
                TaskSpec(
                    key=key,
                    capability=Cap.SFX,
                    params={"descricao": texto, "duracao_s": segundos},
                )
            )
            inputs[f"efeito_{nome}"] = ref(key, "audio")
    return specs, inputs


_FINISHING_HELP = {
    "legendas": "transcreve o vídeo e queima legendas nele",
    "estilo_legenda": "bloco (tudo branco) ou destaque (palavra falada em cor)",
    "cor_destaque": "cor da palavra falada no estilo destaque (padrão: amarelo)",
    "legenda_posicao": "auto (padrão: desvia de legenda que o vídeo já tem), baixo, meio ou topo",
    "legenda_existente": "manter (padrão) ou cobrir (tarja na legenda antiga, a nova no lugar)",
    "modelo_whisper": "tiny, base ou small (padrão) — maior é melhor e mais lento",
    "idioma": "código do idioma da fala (ex.: pt); vazio = detecta sozinho",
    "cameras": "jogo de câmeras: alterna plano aberto e fechado no rosto nos fins de frase",
    "zoom": "aproximação do plano fechado, de 1.0 a 1.6 (padrão: 1.25)",
    "movimento": "corte (corte seco, padrão) ou suave (aproxima devagar no plano fechado)",
    "foco": "onde fica o rosto se o detector não achar, x,y de 0 a 1 (padrão: 0.5,0.38)",
    "som": "acabamento de som: volume de rede social (−14 LUFS) e efeitos nos cortes",
    "efeitos": "efeitos sonoros nos cortes: nenhum, sutil (padrão) ou marcado",
    "trilha": "caminho de uma música sua para tocar baixinho ao fundo (opcional)",
    "volume_trilha": "volume da trilha, de 0 a 1 (padrão: 0.12)",
    "trilha_descricao": "música gerada por IA ao fundo, ex.: 'lo-fi calmo, sem vocal' (PAGO, "
    "~US$ 0,08; escolha o provedor de audio.music)",
    "efeitos_ia": "sons de corte gerados por IA uma vez por trabalho (PAGO; padrão: não)",
}


# ------------------------------------------------------------------ formulários do painel
# Campos de cada receita: o painel desenha a tela "Novo trabalho" a partir daqui.

_ACABAMENTO = "Acabamento"
_C_LEGENDA_ESTILO = Campo(
    "estilo_legenda", "Estilo da legenda", "opcao", padrao="destaque",
    opcoes=("destaque", "bloco"), rotulos=("Palavra falada em amarelo", "Tudo em branco"),
    grupo=_ACABAMENTO,
)  # fmt: skip
_C_LEGENDA_POSICAO = Campo(
    "legenda_posicao", "Posição da legenda", "opcao", padrao="auto",
    opcoes=("auto", "baixo", "meio", "topo"),
    rotulos=("Automática (desvia de legenda que já existe)", "Embaixo", "No meio", "No alto"),
    ajuda="Automática: se o vídeo já tiver legenda queimada, a nova vai para uma faixa livre.",
    grupo=_ACABAMENTO,
)  # fmt: skip
_C_LEGENDA_EXISTENTE = Campo(
    "legenda_existente", "Legenda que já está no vídeo", "opcao", padrao="manter",
    opcoes=("manter", "cobrir"),
    rotulos=("Manter (a nova vai ao lado)", "Cobrir com tarja e pôr a nova no lugar"),
    ajuda="Cobrir só funciona com a posição automática e quando a legenda antiga é baixa.",
    grupo=_ACABAMENTO,
)  # fmt: skip
_C_WHISPER = Campo(
    "modelo_whisper", "Precisão da transcrição", "opcao", padrao="small",
    opcoes=("tiny", "base", "small"),
    rotulos=("Rápida (erra mais)", "Média", "Boa (mais lenta, padrão)"),
    ajuda="A fala é transcrita nesta máquina, de graça.", grupo="Transcrição",
)  # fmt: skip
_C_IDIOMA_FALA = Campo(
    "idioma", "Idioma da fala", "idioma",
    ajuda="Vazio: a fábrica descobre sozinha.", grupo="Transcrição",
)  # fmt: skip


def _campos_acabamento(ligado: bool) -> tuple[Campo, ...]:
    padrao = "sim" if ligado else "não"
    return (
        Campo("legendas", "Legendas", "sim_nao", padrao=ligado, grupo=_ACABAMENTO,
              ajuda=f"Transcreve a fala e queima legendas curtas no vídeo (padrão: {padrao})."),
        _C_LEGENDA_ESTILO,
        _C_LEGENDA_POSICAO,
        _C_LEGENDA_EXISTENTE,
        Campo("cameras", "Jogo de câmeras", "sim_nao", padrao=ligado, grupo=_ACABAMENTO,
              ajuda="Alterna plano aberto e fechado no rosto nos fins de frase. Grátis."),
        Campo("som", "Acabamento de som", "sim_nao", padrao=ligado, grupo=_ACABAMENTO,
              ajuda="Volume no padrão das redes e efeito discreto em cada corte. Grátis, "
              "exceto trilha gerada e efeitos por IA."),
    )  # fmt: skip


_PLACA = "Placa alugada"
_CAMPOS_MODELAR = (
    Campo("personagem_id", "Personagem", "personagem", grupo="O que entra no vídeo novo",
          ajuda="Quem vai aparecer no lugar da pessoa do vídeo. Sem personagem, a pessoa do "
          "vídeo fica e muda só o que as referências e a frase pedirem."),
    Campo("referencias", "Referências", "referencias", grupo="O que entra no vídeo novo",
          ajuda="Roupa, cenário, objeto ou produto da biblioteca do projeto."),
    Campo("instrucao", "O que muda", "texto_longo", grupo="O que entra no vídeo novo",
          ajuda="Uma frase simples. Ex.: trocar o moletom pela roupa da referência."),
    Campo("modo", "Jeito de refazer", "opcao", padrao="trocar", grupo="O que entra no vídeo novo",
          opcoes=MODOS_REFERENCIA, rotulos=("Trocar um elemento", "Manter só o movimento")),
    Campo("versoes", "Quantas versões", "numero", padrao=1, grupo="O que entra no vídeo novo",
          ajuda="De 1 a 4. Cada versão é um trabalho à parte e é cobrada à parte. Da 2ª em "
                "diante, cada uma pede uma diferença pequena (dobras da roupa, cabelo, luz "
                "mais quente ou mais fria); rosto, pose e enquadramento ficam iguais. Atenção: "
                "a diferença ainda não foi medida e pode sair sutil."),
    Campo("provedor_quadro", "Modelo do quadro-chave", "provedor", capacidade=Cap.KEYFRAME,
          grupo="Modelos", ajuda="Faz a primeira imagem de cada tomada, para você aprovar "
          "antes de gastar com o vídeo."),
    Campo("provedor_video", "Modelo do vídeo", "provedor", capacidade=Cap.REPLACE_CHARACTER,
          grupo="Modelos", ajuda="Gera o vídeo novo de cada tomada, mantendo a atuação."),
    Campo("juiz", "Quem confere o quadro-chave antes de você", "opcao", padrao="nenhum",
          grupo="Juiz automático", opcoes=JUIZES,
          rotulos=("Ninguém: eu olho cada quadro", "Rosto (grátis)", "IA: nota de 0 a 10 (pago)",
                   "Rosto e depois IA (pago só se o rosto passar)"),
          ajuda="Rosto: compara o rosto do quadro com o rosto-mestre do personagem, nesta "
          "máquina, de graça. IA: um modelo olha o quadro original, o personagem e o quadro "
          "novo e dá nota de 0 a 10; custa centavos por olhada. Quadro reprovado é refeito "
          "sozinho, com o motivo da reprovação, até o limite de tentativas."),
    Campo("provedor_juiz", "Modelo do juiz por IA", "provedor", capacidade=Cap.JUDGE,
          grupo="Juiz automático", ajuda="Só para o juiz IA. Pago: cada quadro olhado custa "
          "alguns centavos."),
    Campo("limiar_ia", "Nota mínima do juiz IA (0 a 10)", "numero", padrao=LIMIAR_IA_PADRAO,
          grupo="Juiz automático", ajuda="Abaixo disto o quadro é refeito. Padrão: 7."),
    Campo("max_tentativas", "Tentativas por quadro", "numero", padrao=3,
          grupo="Juiz automático", ajuda="De 1 a 5. Cada tentativa paga de novo o quadro (e o "
          "juiz IA). Esgotou: o quadro para e espera você."),
    Campo("aprovar_sozinho", "Seguir sem me esperar quando o juiz aprovar", "sim_nao",
          padrao=False, grupo="Juiz automático",
          ajuda="Para fazer muitos vídeos de uma vez. Quadro reprovado sempre para e espera você. "
          "Atenção: a nota mínima ainda não foi calibrada com você; use só para teste até lá. "
          "Com modelo de vídeo pago, a fábrica recusa até o juiz ser aprovado."),
    Campo("aprovar_quadro", "Quero aprovar cada quadro-chave antes do vídeo", "sim_nao",
          padrao=True, grupo="Detalhes"),
    Campo("resolucao", "Resolução", "opcao", padrao="baixa", grupo="Detalhes",
          opcoes=("baixa", "media", "alta"),
          rotulos=("Baixa (mais rápida e barata)", "Média", "Alta (custa mais)")),
    Campo("roupa", "Roupa escrita", "texto", grupo="Detalhes",
          ajuda="Só se não houver referência de roupa. Em inglês rende melhor."),
    Campo("cenario", "Cenário escrito", "texto", grupo="Detalhes",
          ajuda="Só se não houver referência de cenário. Vazio: mantém o original."),
    Campo("semente", "Semente", "numero", grupo="Detalhes",
          ajuda="O mesmo número repete o mesmo resultado. Vazio: sorteado."),
    # Padrão do formulário = placa (decisão do coordenador, 11/12): o dono pede pelo painel e
    # cai na receita aprovada. Fora do formulário (API/linha de comando sem nada), vale
    # `motor_video()`: nível de qualidade liga a placa; sem nada, o modo antigo (régua).
    Campo("motor_video", "Onde o vídeo é gerado", "opcao", padrao="placa", grupo=_PLACA,
          opcoes=("placa", "servico"),
          rotulos=("Placa alugada: anima a imagem-base aprovada (receita aprovada)",
                   "Serviço cobrado por segundo (só régua de comparação)"),
          ajuda="Placa: uma máquina alugada por tempo gera todas as tomadas do vídeo, com prazo "
          "e teto; ela é apagada no fim. Você aprova a imagem-base de cada tomada antes."),
    Campo("espelhar", "Espelhar o vídeo", "sim_nao", padrao=False, grupo=_PLACA,
          ajuda="O que é esquerdo vira direito. Grátis, aplicado antes de gerar."),
    Campo("descricao_personagem", "Quem é o personagem (em inglês)", "texto", grupo=_PLACA,
          ajuda="Ex.: a man with short dark hair, clean-shaven. Ajuda o modelo de vídeo."),
    Campo("revisar_mencoes", "Revisar nomes, @ e preços do original antes", "sim_nao",
          padrao=False, grupo=_PLACA,
          ajuda="Transcreve o vídeo original nesta máquina e marca o que cita nome, @, produto, "
          "preço ou cupom. O trabalho para até você ler. Grátis."),
    Campo("camadas", "Fundo com vida (camadas)", "sim_nao", padrao=False, grupo=_PLACA,
          ajuda="Só no máximo. Precisa de uma referência de cenário sem pessoa. A placa de fundo "
          "é feita uma vez por cenário e fica guardada."),
    Campo("teto_placa_usd", "Teto da placa (US$)", "numero", grupo=_PLACA,
          ajuda="A placa é apagada antes de passar dele. Vazio: 1,5 × o previsto + US$ 0,10."),
    *_campos_acabamento(False),
)  # fmt: skip

_CAMPOS_ACABAR = (
    *_campos_acabamento(True),
    Campo("zoom", "Aproximação do plano fechado", "numero", padrao=1.25, grupo=_ACABAMENTO,
          ajuda="De 1.0 a 1.6."),
    Campo("movimento", "Corte de câmera", "opcao", padrao="corte", grupo=_ACABAMENTO,
          opcoes=("corte", "suave"), rotulos=("Corte seco", "Aproxima devagar")),
    Campo("efeitos", "Efeitos nos cortes", "opcao", padrao="sutil", grupo=_ACABAMENTO,
          opcoes=("nenhum", "sutil", "marcado"), rotulos=("Nenhum", "Sutil", "Marcado")),
    Campo("trilha_descricao", "Música gerada por IA", "texto", grupo="Música (pago)",
          ajuda="Ex.: lo-fi calmo, sem vocal. Vazio: sem música. Custa cerca de US$ 0,08."),
    Campo("provedor_musica", "Modelo da música", "provedor", capacidade=Cap.MUSIC,
          grupo="Música (pago)"),
    Campo("efeitos_ia", "Sons de corte gerados por IA", "sim_nao", padrao=False,
          grupo="Música (pago)", ajuda="Precisa de câmeras e som ligados. Pago, centavos."),
    Campo("provedor_efeitos", "Modelo dos sons", "provedor", capacidade=Cap.SFX,
          grupo="Música (pago)"),
    _C_WHISPER,
    _C_IDIOMA_FALA,
)  # fmt: skip

_CAMPOS_LEGENDAR = (
    _C_LEGENDA_ESTILO,
    _C_LEGENDA_POSICAO,
    _C_LEGENDA_EXISTENTE,
    Campo("cor_destaque", "Cor da palavra falada", "texto", grupo=_ACABAMENTO,
          ajuda="Só no estilo amarelo. Ex.: yellow, cyan. Vazio: amarelo."),
    _C_WHISPER,
    _C_IDIOMA_FALA,
)  # fmt: skip

_CAMPOS_NARRAR = (
    Campo("texto", "O que a voz vai dizer", "texto_longo", grupo="Voz",
          ajuda="Vazio: a voz nova repete a fala do próprio vídeo."),
    Campo("provedor_voz", "Modelo de voz", "provedor", capacidade=Cap.SPEECH, grupo="Voz",
          obrigatorio=True),
    Campo("voz", "Voz", "texto", grupo="Voz",
          ajuda="ElevenLabs: id da voz. Gemini: Kore, Puck... Vazio: a voz padrão."),
    Campo("idioma_voz", "Idioma da narração", "idioma", grupo="Voz",
          ajuda="Em que idioma a voz nova fala. Vazio: o mesmo da fala do vídeo."),
    Campo("estilo_voz", "Jeito de falar", "texto", grupo="Voz",
          ajuda="Gemini: texto livre (ex.: animado). ElevenLabs: número de 0 a 1."),
    Campo("idioma", "Idioma da fala do vídeo", "idioma", grupo="Transcrição",
          ajuda="Só quando a voz repete a fala do vídeo. Vazio: a fábrica descobre sozinha."),
    *_campos_acabamento(True),
)  # fmt: skip

_CAMPOS_TRADUZIR = (
    Campo("idioma_destino", "Traduzir para", "idioma", obrigatorio=True, grupo="Tradução"),
    Campo("provedor_traducao", "Tradutor", "provedor", capacidade=Cap.TRANSLATE,
          obrigatorio=True, grupo="Tradução"),
    Campo("tom", "Tom da tradução", "texto", grupo="Tradução",
          ajuda="Opcional. Ex.: descontraído, rede social."),
    _C_LEGENDA_ESTILO,
    _C_LEGENDA_POSICAO,
    _C_LEGENDA_EXISTENTE,
    Campo("som", "Acabamento de som", "sim_nao", padrao=False, grupo=_ACABAMENTO),
    _C_WHISPER,
    Campo("idioma", "Idioma da fala original", "idioma", grupo="Transcrição",
          ajuda="Vazio: a fábrica descobre sozinha."),
)  # fmt: skip


register(
    Recipe(
        id="modelar",
        title="Refazer um vídeo com o meu personagem",
        description=(
            "Pega um vídeo existente e refaz tomada a tomada: troca a pessoa pelo seu "
            "personagem, a roupa, o cenário ou um objeto, mantendo a atuação. Você aprova a "
            "primeira imagem de cada tomada antes de gastar com o vídeo."
        ),
        plan=_plan_modelar,
        provedores_padrao=_provedores_da_modelar,
        campos=_CAMPOS_MODELAR,
        params_help={
            "tomadas": "lista de índices de tomadas a processar (padrão: todas)",
            "ate_segundo": "processa só as tomadas que terminam até este segundo",
            "referencia_artifact": "imagem de referência do personagem (id do artefato)",
            "ficha": "imagens do personagem por papel {papel: id do artefato}; a receita "
            "escolhe por tomada, pelo enquadramento medido (preenchido pela API)",
            "ficha_versao": "versão da ficha usada (preenchida pela fábrica)",
            "dentes": "descrição dos dentes da bíblia (preenchida pela fábrica; vazia = padrão)",
            "referencias_personagem": "quantas imagens da ficha vão no quadro-chave, de 1 a "
            f"{ficha.REFS_QUADRO_MAX} (padrão: {ficha.REFS_QUADRO_PADRAO})",
            "roupa": "roupa do personagem no quadro-chave (em inglês rende melhor)",
            "cenario": "cenário novo; vazio = mantém o cenário original",
            "modo": "trocar (padrão: troca só o que for pedido) ou movimento (mantém movimento, "
            "pose e enquadramento e refaz cenário/roupa pelas referências); os nomes antigos "
            "substituir e recriar continuam valendo",
            "referencias": "ids da biblioteca de referências do projeto (roupa, cenário, "
            "objeto...); a API confere o projeto e preenche referencias_por_papel",
            "referencias_por_papel": "{papel: [id do artefato]} (preenchido pela API)",
            "instrucao": "frase do que muda, ex.: 'trocar o moletom pela roupa da referência'",
            "versoes": "quantas versões criar, de 1 a 4 (a API cria um trabalho por versão, "
            "com o mesmo lote; da 2ª em diante cada uma recebe uma 'variacao')",
            "variacao": "diferença pequena desta versão (preenchida pela API nas versões 2 a 4)",
            "referencia_expressao": "recorta o rosto do quadro original para o quadro-chave "
            "copiar a expressão (padrão: sim; só com personagem)",
            "resolucao": "baixa (padrão), media ou alta — quanto maior, mais caro",
            "aprovar_quadro": "para em cada quadro-chave até alguém aprovar (padrão: sim)",
            "juiz": "quem confere o quadro-chave: nenhum (padrão), rosto (grátis, local, "
            "precisa de rosto-mestre), ia (pago, judge.vision) ou rosto+ia",
            "limiar_rosto": "nota mínima de semelhança do juiz rosto, de 0 a 1 (padrão: a do "
            "catálogo)",
            "limiar_ia": "nota mínima do juiz ia, de 0 a 10 (padrão: 7)",
            "max_tentativas": "tentativas automáticas por quadro com juiz, de 1 a 5 (padrão: 3)",
            "aprovar_sozinho": "com juiz: quadro aprovado pelo juiz segue sem parar no portão "
            "(padrão: não); reprovado sempre para. A nota mínima ainda não foi calibrada com o "
            "fundador: use só para teste até lá. Recusado com modelo de vídeo pago (SPEC-008 "
            "ainda não aprovada), com juiz de teste e vídeo de verdade, ou com nota mínima "
            "abaixo do padrão",
            **_FINISHING_HELP,
            "legendas": "transcreve o vídeo novo e queima legendas nele (padrão: não)",
            "cameras": "jogo de câmeras no vídeo novo (padrão: não)",
            "som": "acabamento de som no vídeo novo (padrão: não; na placa, sim no padrão e no "
            "máximo)",
            "motor_video": "servico (padrão: modelo cobrado por segundo, só régua) ou placa "
            "(anima a imagem-base aprovada numa placa alugada: a receita aprovada)",
            "qualidade": "na placa: rascunho (16 qps, sem voz), padrao (24 qps + voz do "
            "personagem + acabamento) ou maximo (padrão + melhor de 2 gerações + ampliação)",
            "espelhar": "na placa: espelha a atuação antes de gerar (grátis)",
            "voz_alvo_artifact": "na placa: amostra da voz do personagem (id do artefato; 10 a "
            "30 s); obrigatória no padrão e no máximo",
            "descricao_personagem": "na placa: quem é o personagem, em inglês (vai no texto do "
            "modelo de vídeo)",
            "texto_wan": "na placa: texto completo do modelo de vídeo (substitui o montado)",
            "texto_pose": "na placa: descrição do vídeo-guia, em inglês",
            "teto_placa_usd": "na placa: teto da sessão em dólares (padrão: 1,5 × o previsto + "
            "0,10); a placa é apagada antes de passar dele",
            "prazo_max_min": "na placa: minutos máximos ligada (padrão: 60)",
            "espera_placa_min": "na placa: quanto esperar por placa disponível (padrão: 15)",
            "resolucao_placa": "na placa: 480 (padrão, 480×832, a provada) ou 720 (720×1280, "
            "para letras pequenas como o rótulo do produto; ~2,3× o tempo de placa, estimado)",
            "qualidade_imagem": "imagem-base: rascunho, padrao ou maximo do laço de qualidade "
            "(padrão: maximo; na placa em rascunho, rascunho)",
            "teto_imagem_usd": "imagem-base: teto de gasto por imagem final do laço",
            "camadas": "na placa, nível máximo: fundo com vida em camadas (precisa de uma "
            "referência de cenário SEM pessoa; a placa de fundo é feita uma vez por cenário)",
            "texto_fundo": "na placa, camadas: o movimento do fundo, em inglês",
            "revisar_mencoes": "na placa: transcreve o original, marca nome, @, preço e cupom e "
            "para para você revisar antes de gerar (grátis)",
            "recorte_extra": "na placa, camadas: segundo objeto recortado junto (ex.: table)",
        },
    )
)


# ------------------------------------------------------------------ legendar


def _plan_legendar(job: Job, source: Source, shots: list[Shot]) -> list[TaskSpec]:
    """Legenda um vídeo pronto, sem IA de vídeo: atalho da `acabar` só com legendas."""
    params = job.params | {"legendas": True, "cameras": False, "som": False}
    return _finishing_specs(params, {"artifact": source.artifact_id})[0]


register(
    Recipe(
        id="legendar",
        title="Legendar vídeo",
        description=(
            "Transcreve a fala do vídeo nesta máquina e queima legendas curtas, no estilo "
            "Reels/TikTok. Não usa IA de vídeo e não custa nada."
        ),
        plan=_plan_legendar,
        campos=_CAMPOS_LEGENDAR,
        params_help={
            k: _FINISHING_HELP[k]
            for k in ("estilo_legenda", "cor_destaque", "legenda_posicao", "legenda_existente",
                      "modelo_whisper", "idioma")
        },
    )
)


# ------------------------------------------------------------------ acabar


def _plan_acabar(job: Job, source: Source, shots: list[Shot]) -> list[TaskSpec]:
    """Acabamento de um vídeo pronto: câmeras, legendas e som (padrão: os três ligados)."""
    specs, _ = _finishing_specs(job.params, {"artifact": source.artifact_id}, default_on=True)
    if not specs:
        raise ValueError("nada para fazer: ligue pelo menos câmeras, legendas ou som")
    return specs


register(
    Recipe(
        id="acabar",
        title="Acabar vídeo",
        description=(
            "Dá o acabamento de vídeo curto num vídeo pronto, nesta máquina: jogo de câmeras "
            "(aberto/fechado no rosto), legendas e som no volume das redes. Grátis, exceto "
            "trilha gerada e efeitos por IA (opcionais, pagos)."
        ),
        plan=_plan_acabar,
        campos=_CAMPOS_ACABAR,
        params_help={
            **_FINISHING_HELP,
            "legendas": "transcreve o vídeo e queima legendas nele (padrão: sim)",
            "cameras": "jogo de câmeras (padrão: sim)",
            "som": "acabamento de som (padrão: sim)",
        },
    )
)


# ------------------------------------------------------------------ narrar


def _plan_narrar(job: Job, source: Source, shots: list[Shot]) -> list[TaskSpec]:
    """Voz nova sobre um vídeo existente.

    [transcrever] → falar → aplicar (final/voz) → acabamento (legenda usa os tempos da voz).
    Sem `texto`, a fala do próprio vídeo é transcrita e dita de novo com a voz escolhida.
    """
    params = job.params
    source_ref = {"artifact": source.artifact_id}
    specs: list[TaskSpec] = []
    speak_inputs: dict[str, Any] = {}
    speak_deps: list[str] = []
    # Dois idiomas que não se misturam: `idioma` = da FALA do vídeo (dica para o Whisper);
    # `idioma_voz` = da narração. Trabalho antigo só com `idioma` (que era o da voz): a voz
    # usa ele e o Whisper detecta sozinho — dica errada estraga a transcrição.
    idioma_voz = params.get("idioma_voz") or params.get("idioma")
    whisper_params = _pick(params, "modelo_whisper")
    if params.get("idioma_voz") and params.get("idioma"):
        whisper_params["idioma"] = params["idioma"]
    if not str(params.get("texto") or "").strip():
        specs.append(
            TaskSpec(
                key="voz/transcrever",
                capability=Cap.TRANSCRIBE,
                inputs={"video": source_ref},
                params=whisper_params,
            )
        )
        speak_inputs["transcricao"] = ref("voz/transcrever", "transcricao")
        speak_deps.append("voz/transcrever")
    speak_params = _pick(params, "texto", "voz", "estabilidade") | _estilo_voz(params)
    if idioma_voz:
        speak_params["idioma"] = idioma_voz
    specs.append(
        TaskSpec(
            key="voz/falar",
            capability=Cap.SPEECH,
            inputs=speak_inputs,
            params=speak_params,
            depends_on=speak_deps,
        )
    )
    specs.append(
        TaskSpec(
            key="final/voz",
            capability=Cap.VOICE_APPLY,
            inputs={"video": source_ref, "audio": ref("voz/falar", "audio")},
            depends_on=["voz/falar"],
        )
    )
    finishing, _ = _finishing_specs(
        params, "final/voz", default_on=True, transcricao=ref("voz/falar", "transcricao")
    )
    return specs + finishing


register(
    Recipe(
        id="narrar",
        title="Narrar vídeo",
        description=(
            "Põe uma voz gerada por IA num vídeo existente (texto seu, ou a mesma fala do vídeo "
            "com outra voz) e dá o acabamento: legendas com os tempos da própria voz, câmeras "
            "e som. PAGO: escolha o provedor de voz (elevenlabs-voz ou gemini-voz)."
        ),
        plan=_plan_narrar,
        campos=_CAMPOS_NARRAR,
        params_help={
            "texto": "o que a voz vai dizer; vazio = repete a fala do vídeo com a voz nova",
            "voz": "id da voz no provedor (ElevenLabs: id da voz; Gemini: Kore, Puck...)",
            "idioma_voz": "idioma da narração (ex.: en); vazio = o de 'idioma'",
            "idioma": "idioma da fala do VÍDEO (ex.: pt), dica para a transcrição quando "
            "'idioma_voz' também vem; sozinho (forma antiga) vale como idioma da voz e a "
            "transcrição detecta sozinha",
            "estilo_voz": "Gemini: jeito de falar em texto livre; ElevenLabs: número de 0 a 1",
            "estilo": "nome antigo de estilo_voz (continua aceito)",
            "estabilidade": "ElevenLabs: estabilidade da voz, de 0 a 1 (padrão do serviço)",
            **_FINISHING_HELP,
            "legendas": "queima legendas com os tempos da voz (padrão: sim)",
            "cameras": "jogo de câmeras (padrão: sim)",
            "som": "acabamento de som (padrão: sim)",
        },
    )
)


# ------------------------------------------------------------------ traduzir


def _plan_traduzir(job: Job, source: Source, shots: list[Shot]) -> list[TaskSpec]:
    """Legenda em outro idioma, queimada no vídeo.

    transcrever (nesta máquina) → traduzir (text.translate) → legendar com a transcrição
    TRADUZIDA → [som]. Não há campeão de tradução: o provedor vem por escolha explícita.
    """
    params = job.params
    destino = str(params.get("idioma_destino") or "").strip()
    if not destino:
        raise ValueError("diga para qual idioma traduzir: idioma_destino (ex.: en, es)")
    finishing_params = params | {"legendas": True, "cameras": False}
    finishing_params["som"] = bool(params.get("som", False))
    if params.get("estilo") and "estilo_legenda" not in params:
        finishing_params["estilo_legenda"] = params["estilo"]
    source_ref = {"artifact": source.artifact_id}
    specs = [
        TaskSpec(
            key="final/transcrever",
            capability=Cap.TRANSCRIBE,
            inputs={"video": source_ref},
            params=_pick(params, "modelo_whisper", "idioma"),
        ),
        TaskSpec(
            key="idioma/traduzir",
            capability=Cap.TRANSLATE,
            inputs={"transcricao": ref("final/transcrever", "transcricao")},
            params=_pick(params, "idioma_destino", "tom", "glossario"),
            depends_on=["final/transcrever"],
        ),
    ]
    finishing, _ = _finishing_specs(
        finishing_params, source_ref, transcricao=ref("idioma/traduzir", "transcricao")
    )
    return specs + finishing


register(
    Recipe(
        id="traduzir",
        title="Traduzir legenda",
        description=(
            "Transcreve a fala nesta máquina, traduz para outro idioma com IA e queima a "
            "legenda traduzida no vídeo. PAGO (centavos): escolha o tradutor "
            "(openai-traducao ou claude-traducao)."
        ),
        plan=_plan_traduzir,
        campos=_CAMPOS_TRADUZIR,
        params_help={
            "idioma_destino": "idioma da legenda (obrigatório), ex.: en, es",
            "tom": "tom da tradução, ex.: 'descontraído, rede social' (opcional)",
            "glossario": "termos fixos, ex.: {'Fábrica': 'Factory'} (opcional)",
            "estilo_legenda": "estilo da legenda: bloco ou destaque (padrão: destaque)",
            "estilo": "nome antigo de estilo_legenda nesta receita (continua aceito)",
            "cor_destaque": _FINISHING_HELP["cor_destaque"],
            "modelo_whisper": _FINISHING_HELP["modelo_whisper"],
            "idioma": "idioma da fala original (ex.: pt); vazio = detecta sozinho",
            "som": "acabamento de som depois da legenda (padrão: não)",
        },
    )
)


# ------------------------------------------------------------------ dublar (SPEC-005)


def _plan_dublar(job: Job, source: Source, shots: list[Shot]) -> list[TaskSpec]:
    """O mesmo vídeo falando outro idioma (dublagem SEM sincronia de boca).

    transcrever (nesta máquina) → traduzir (text.translate) → falar no idioma novo
    (audio.speech, uma chamada para o texto todo) → encaixar a fala frase a frase no tempo
    do original (compose.dub) → aplicar no vídeo (final/voz) → acabamento, com a legenda
    nos tempos FINAIS da fala encaixada. Tradutor e voz vêm por escolha explícita.
    """
    params = job.params
    destino = str(params.get("idioma_destino") or "").strip()
    if not destino:
        raise ValueError("diga para qual idioma dublar: idioma_destino (ex.: en, es)")
    source_ref = {"artifact": source.artifact_id}
    falar_params = {"idioma": destino} | _pick(params, "voz", "estabilidade")
    if params.get("estilo_voz") not in (None, ""):
        falar_params["estilo"] = params["estilo_voz"]
    specs = [
        TaskSpec(
            key="final/transcrever",
            capability=Cap.TRANSCRIBE,
            inputs={"video": source_ref},
            params=_pick(params, "modelo_whisper", "idioma"),
        ),
        TaskSpec(
            key="idioma/traduzir",
            capability=Cap.TRANSLATE,
            inputs={"transcricao": ref("final/transcrever", "transcricao")},
            params=_pick(params, "idioma_destino", "tom", "glossario"),
            depends_on=["final/transcrever"],
        ),
        TaskSpec(
            key="voz/falar",
            capability=Cap.SPEECH,
            inputs={"transcricao": ref("idioma/traduzir", "transcricao")},
            params=falar_params,
            depends_on=["idioma/traduzir"],
        ),
        TaskSpec(
            key="voz/encaixar",
            capability=Cap.DUB,
            inputs={
                "video": source_ref,
                "audio": ref("voz/falar", "audio"),
                "transcricao": ref("voz/falar", "transcricao"),
                "traducao": ref("idioma/traduzir", "transcricao"),
            },
            params=_pick(params, "manter_som_original", "volume_original"),
            depends_on=["voz/falar", "idioma/traduzir"],
        ),
        TaskSpec(
            key="final/voz",
            capability=Cap.VOICE_APPLY,
            inputs={"video": source_ref, "audio": ref("voz/encaixar", "audio")},
            depends_on=["voz/encaixar"],
        ),
    ]
    finishing_params = dict(params)
    finishing_params["cameras"] = bool(params.get("cameras", False))
    if params.get("estilo") and "estilo_legenda" not in params:
        finishing_params["estilo_legenda"] = params["estilo"]
    finishing, _ = _finishing_specs(
        finishing_params, "final/voz", default_on=True,
        transcricao=ref("voz/encaixar", "transcricao"),
    )  # fmt: skip
    return specs + finishing


_CAMPOS_DUBLAR = (
    Campo("idioma_destino", "Dublar para", "idioma", obrigatorio=True, grupo="Idioma"),
    Campo("provedor_traducao", "Quem traduz", "provedor", capacidade=Cap.TRANSLATE,
          obrigatorio=True, grupo="Idioma", ajuda="Pago, centavos."),
    Campo("provedor_voz", "Quem fala", "provedor", capacidade=Cap.SPEECH, obrigatorio=True,
          grupo="Voz", ajuda="Pago. ElevenLabs: cerca de US$ 0,08 a cada 1.000 letras."),
    Campo("voz", "Voz", "texto", grupo="Voz",
          ajuda="ElevenLabs: id da voz. Gemini: Kore, Puck... Vazio: a voz padrão."),
    Campo("manter_som_original", "Manter o som original bem baixinho", "sim_nao",
          padrao=False, grupo="Voz",
          ajuda="Mistura o áudio original baixo por baixo da dublagem. Atenção: a voz "
          "original vaza junto (ainda não separamos voz e música)."),
    Campo("legendas", "Legendas no idioma novo", "sim_nao", padrao=True, grupo=_ACABAMENTO,
          ajuda="Com os tempos da fala dublada."),
    _C_LEGENDA_ESTILO,
    _C_LEGENDA_POSICAO,
    _C_LEGENDA_EXISTENTE,
    Campo("som", "Acabamento de som", "sim_nao", padrao=True, grupo=_ACABAMENTO,
          ajuda="Volume no padrão das redes. Grátis."),
)  # fmt: skip


register(
    Recipe(
        id="dublar",
        title="Dublar vídeo (sem sincronia de boca)",
        description=(
            "O mesmo vídeo falando outro idioma: transcreve nesta máquina, traduz com IA, gera "
            "a fala nova com voz de IA e encaixa frase a frase no tempo do original, com "
            "legenda no idioma novo. A boca no vídeo NÃO acompanha a fala nova. PAGO "
            "(centavos): escolha quem traduz e quem fala."
        ),
        plan=_plan_dublar,
        campos=_CAMPOS_DUBLAR,
        params_help={
            "idioma_destino": "idioma da dublagem (obrigatório), ex.: en, es",
            "voz": "id da voz no provedor (vazio = voz padrão do provedor)",
            "estabilidade": "ElevenLabs: estabilidade da voz, de 0 a 1 (padrão do serviço)",
            "estilo_voz": "Gemini: jeito de falar em texto livre; ElevenLabs: número de 0 a 1",
            "manter_som_original": "mistura o som original bem baixo por baixo da dublagem; a "
            "voz original vaza junto (padrão: não)",
            "volume_original": "volume do som original quando mantido, de 0 a 1 (padrão: 0.15)",
            "tom": "tom da tradução, ex.: 'descontraído, rede social' (opcional)",
            "glossario": "termos fixos, ex.: {'Fábrica': 'Factory'} (opcional)",
            "estilo_legenda": "estilo da legenda: bloco ou destaque (padrão: destaque)",
            "estilo": "nome antigo de estilo_legenda nesta receita (continua aceito)",
            "modelo_whisper": _FINISHING_HELP["modelo_whisper"],
            "idioma": "idioma da fala original (ex.: pt); vazio = detecta sozinho",
            "legendas": "legenda no idioma novo com os tempos da fala dublada (padrão: sim)",
            "cameras": "jogo de câmeras (padrão: não)",
            "som": "acabamento de som (padrão: sim)",
            "efeitos": _FINISHING_HELP["efeitos"],
        },
    )
)


# ------------------------------------------------------------------ ficha de personagem (SPEC-004)


def _plan_rostos(job: Job, source: Source | None, shots: list[Shot]) -> list[TaskSpec]:
    """N candidatos a rosto-mestre, só de texto (nenhuma imagem de entrada). Termina aí:
    escolher um é uma ação à parte (`escolher_mestre`)."""
    params = job.params
    aparencia = str(params.get("aparencia") or params.get("prompt") or "").strip()
    if not aparencia:
        raise ValueError("descreva a aparência da personagem (bíblia) antes de gerar rostos")
    quantidade = int(params.get("quantidade", 8))
    if not 1 <= quantidade <= 16:
        raise ValueError("quantidade de rostos: de 1 a 16")
    base = int(params.get("semente", 1000))
    prompt = params.get("prompt_completo") or ficha.pedido_rosto(aparencia)
    return [
        TaskSpec(
            key=f"rosto{i + 1:02d}",
            capability=Cap.IMAGE_GENERATE,
            # Sementes bem separadas: a refação (base + tentativa − 1) não cai na do vizinho.
            params={"prompt": prompt, "semente": base + i * 1000, "papel": ficha.MESTRE}
            | _pick(params, "resolucao"),
        )
        for i in range(quantidade)
    ]


def _plan_ficha(job: Job, source: Source | None, shots: list[Shot]) -> list[TaskSpec]:
    """Variações da mesma pessoa a partir do mestre; cada imagem com rosto é conferida
    contra o mestre e refeita sozinha se a nota ficar abaixo do limiar."""
    params = job.params
    roles: dict[str, str] = dict(params.get("ficha") or {})
    mestre = roles.get(ficha.MESTRE)
    if not mestre:
        raise ValueError(
            "a ficha só roda para personagem com rosto-mestre: gere rostos e escolha um primeiro"
        )
    tamanho = str(params.get("tamanho", "minima"))
    completa = tamanho == "completa"
    if params.get("papeis"):
        papeis = list(params["papeis"])
    else:
        papeis = ficha.papeis_do_nivel(tamanho, params.get("grupos"))
    if not papeis:
        raise ValueError(
            f"tamanho de ficha '{tamanho}' não existe (use minima, padrao ou completa)"
        )
    invalidos = [p for p in papeis if not ficha.papel_valido(p) or p == ficha.MESTRE]
    if invalidos:
        raise ValueError(f"papéis inválidos para a ficha: {invalidos}")
    aparencia = str(params.get("aparencia") or "")
    biblia = dict(params.get("biblia_pedido") or {}) | {"aparencia": aparencia}
    base = int(params.get("semente", 2000))
    tries = _inteiro(params, "max_tentativas", 3, 1, 5)
    juiz_olho = str(params.get("juiz_olho") or "nenhum")
    if juiz_olho not in ("nenhum", "ia"):
        raise ValueError("juiz das imagens sem medidor: use 'nenhum' (você confere) ou 'ia'")
    # Nível da imagem (qualidade_imagem.py): a ficha paga uma vez, então sai no máximo por
    # padrão. Quem usa é o gerador "laço de qualidade" (catálogo maximo-*); os outros ignoram.
    from fabrica import qualidade_imagem

    nivel_imagem = qualidade_imagem.nivel_dos_params(params).id
    # Corpo-mestre: a 1ª pose de corpo aprovada (neste trabalho ou numa versão já aprovada).
    corpo_aqui = completa and ficha.CORPO_MESTRE in papeis
    corpo_aprovado = params.get("corpo_mestre")
    # Ficha feita fora e importada: cada imagem chega pronta (provedor "arquivo"). O pedido é
    # o do pacote (poses de corpo com a frase da Image 2, porque quem gerou anexou o corpo
    # inteiro), e nenhuma pose espera a conferência do corpo-mestre: a imagem já existe.
    externa = bool(params.get("externa"))
    if externa and not completa:
        raise ValueError("a ficha feita fora existe só no nível completa")
    specs: list[TaskSpec] = []
    for i, papel in enumerate(papeis):
        chave = ficha.chave(papel)
        gen_key = f"{chave}/gerar"
        conferencia = ficha.conferencia_de(papel)
        pose = ficha.POSES.get(papel) if completa else None
        # Âncora: SEMPRE o rosto-mestre congelado, nunca um resultado anterior qualquer. Única
        # exceção declarada: poses de corpo depois da 1ª também recebem o corpo-mestre.
        inputs: dict[str, Any] = {"referencia": {"artifact": mestre}}
        deps: list[str] = []
        gen_params: dict[str, Any] = {"papel": papel, "semente": base + i * 1000,
                                      "conferencia": conferencia}  # fmt: skip
        if externa:
            gen_params["feita_fora"] = True
        else:
            gen_params["qualidade_imagem"] = nivel_imagem
        ancora = False
        if pose is not None and pose.ancora_corpo:
            if externa:
                ancora = True
            elif corpo_aqui:
                inputs["corpo"] = ref(f"{ficha.chave(ficha.CORPO_MESTRE)}/gerar", "imagem")
                deps = [f"{ficha.chave(ficha.CORPO_MESTRE)}/gerar",
                        f"{ficha.chave(ficha.CORPO_MESTRE)}/conferir"]  # fmt: skip
                ancora = True
            elif corpo_aprovado:
                inputs["corpo"] = {"artifact": str(corpo_aprovado)}
                ancora = True
            else:
                gen_params["motivo_ancora"] = (
                    "sem corpo inteiro de frente aprovado: usei só o rosto-mestre"
                )
        if pose is not None:
            gen_params["grupo"] = pose.grupo
            gen_params["prompt"] = ficha.pedido_completo(papel, biblia, ancora_corpo=ancora)
        else:
            gen_params["prompt"] = ficha.pedido(papel, aparencia)
        sem_medidor = conferencia == ficha.CONF_OLHO
        specs.append(
            TaskSpec(
                key=gen_key,
                capability=Cap.IMAGE_EDIT_IDENTITY,
                inputs=inputs,
                params=gen_params,
                depends_on=deps,
                # Sem medidor local não há nota: o fundador revisa a imagem (ou o juiz por IA,
                # se ligado, olha antes e o portão passa para ele).
                gate=sem_medidor and juiz_olho == "nenhum",
            )
        )
        if sem_medidor:
            if juiz_olho == "ia":
                specs.append(_juiz_da_ficha(papel, chave, gen_key, mestre, params, tries))
            continue
        conf_params: dict[str, Any] = {"papel": papel, "conferencia": conferencia}
        if conferencia == ficha.CONF_ANGULO:
            # Limiar próprio de ângulo (💭 não calibrado); o `limiar` geral vale se for o
            # único informado.
            limiar = params.get("limiar_angulo")
            if limiar in (None, ""):
                limiar = params.get("limiar")
            if limiar in (None, ""):
                limiar = ficha.LIMIAR_ANGULO_PADRAO
            conf_params |= {"limiar": float(limiar), "limiar_calibrado": False}
        else:
            conf_params |= _pick(params, "limiar")
        specs.append(
            TaskSpec(
                key=f"{chave}/conferir",
                capability=Cap.FACE_SIMILARITY,
                inputs={"imagem": ref(gen_key, "imagem"), "mestre": {"artifact": mestre}},
                params=conf_params,
                depends_on=[gen_key],
                confere=gen_key,
                max_tentativas=tries,
            )
        )
    if nivel_imagem == "maximo" and not externa:
        specs += _conjunto_da_ficha(specs, mestre, params)
    return specs


def _conjunto_da_ficha(
    specs: list[TaskSpec], mestre: str, params: dict[str, Any]
) -> list[TaskSpec]:
    """Ficha nível máximo: no fim, o conjunto inteiro contra ele mesmo (grátis, local). A pose
    que destoa faz a etapa falhar dizendo qual refazer; nada sai "aprovado" com outro rosto."""
    geradas = [
        s for s in specs
        if s.capability == Cap.IMAGE_EDIT_IDENTITY
        and s.params.get("conferencia") in (ficha.CONF_ROSTO, ficha.CONF_ANGULO)
    ]  # fmt: skip
    if not geradas:
        return []
    conjunto_params: dict[str, Any] = {
        "papeis": [s.params["papel"] for s in geradas],
        "conferencias": {s.params["papel"]: s.params["conferencia"] for s in geradas},
    }
    conjunto_params |= _pick(params, "limiar", "limiar_angulo")
    return [
        TaskSpec(
            key="conjunto/conferir",
            capability=Cap.SET_IDENTITY,
            inputs={"mestre": {"artifact": mestre},
                    "imagens": [ref(s.key, "imagem") for s in geradas]},  # fmt: skip
            params=conjunto_params,
            depends_on=[s.key for s in specs],
        )
    ]


# Critérios do juiz por IA para as imagens SEM medidor local (gancho; desligado por padrão).
CRITERIOS_FICHA_OLHO = {
    "dentes": (
        "dentes naturais e bonitos: alinhados, sem espaço entre os da frente, bordas retas, cor "
        "natural (nem branco chapado)",
        "boca e lábios coerentes com o PERSONAGEM (formato, cor da pele ao redor)",
        "defeitos de imagem (dentes a mais, dentes fundidos, borrões)",
    ),
    "maos": (
        "mãos com cinco dedos cada, forma e proporção naturais, sem dedos fundidos",
        "tom de pele igual ao do PERSONAGEM",
        "defeitos de imagem (borrões, membros a mais, texto)",
    ),
    "cenario": (
        "nenhuma pessoa nem parte de corpo na imagem",
        "cenário igual ao descrito, realista, sem texto nem marca d'água",
        "defeitos de imagem (objetos deformados, perspectiva errada)",
    ),
    "costas": (
        "mesma pessoa do PERSONAGEM vista de trás (cabelo, tom de pele, corpo)",
        "nenhum rosto visível; pose de costas natural",
        "defeitos de imagem (membros a mais, roupa deformada)",
    ),
}


def _juiz_da_ficha(
    papel: str, chave: str, gen_key: str, mestre: str, params: dict[str, Any], tries: int
) -> TaskSpec:
    pose = ficha.POSES.get(papel)
    grupo = pose.grupo if pose else ("maos" if papel == "maos" else "")
    tipo = grupo if grupo in CRITERIOS_FICHA_OLHO else "costas"
    limiar = _numero(params, "limiar_ia", 0.0, 10.0)
    return TaskSpec(
        key=f"{chave}/conferir-ia",
        capability=Cap.JUDGE,
        inputs={"personagem": [{"artifact": mestre}], "imagens": [ref(gen_key, "imagem")]},
        params={"juiz": "ia", "tarefa": "ficha", "papel": papel, "devolver_motivo": True,
                "criterios": list(CRITERIOS_FICHA_OLHO[tipo]), "portao_humano": True,
                "limiar": LIMIAR_IA_PADRAO if limiar is None else limiar},  # fmt: skip
        depends_on=[gen_key],
        confere=gen_key,
        max_tentativas=tries,
        gate=True,  # o juiz olha primeiro; o fundador aprova já vendo a nota
    )


register(
    Recipe(
        id="rostos",
        title="Rostos da personagem",
        description=(
            "Gera candidatos a rosto de uma personagem nova só a partir da descrição escrita. "
            "Você escolhe um, que vira o rosto-mestre e nunca mais muda."
        ),
        plan=_plan_rostos,
        params_help={
            "aparencia": "descrição da personagem (vem da bíblia)",
            "quantidade": "quantos candidatos (padrão: 8)",
            "semente": "semente inicial (cada candidato soma 1000)",
        },
        precisa_de_fonte=False,
    )
)

register(
    Recipe(
        id="ficha",
        title="Ficha da personagem",
        description=(
            "A mesma pessoa de lado, de 3/4, de meio corpo e de corpo inteiro, a partir do "
            "rosto-mestre. Cada imagem com rosto recebe nota de semelhança e é refeita sozinha "
            "(até 3 vezes) se não parecer a mesma pessoa."
        ),
        plan=_plan_ficha,
        params_help={
            "ficha": "imagens já existentes {papel: id do artefato}; precisa do mestre",
            "tamanho": "minima (6 imagens, padrão), padrao (20) ou completa (32, em grupos)",
            "grupos": "só na completa: giro, expressoes, dentes, corpo, maos, roupa, cenario",
            "biblia_pedido": "campos da bíblia que entram no pedido (dentes, roupa assinatura, "
            "cenário padrão, traços a ignorar); preenchido pela fábrica",
            "corpo_mestre": "corpo inteiro de frente já aprovado (âncora das outras poses de "
            "corpo); preenchido pela fábrica",
            "limiar": "nota mínima de semelhança (padrão: o do conferente)",
            "limiar_angulo": "nota mínima de semelhança em perfil, de cima e de baixo (padrão "
            f"{ficha.LIMIAR_ANGULO_PADRAO}, não calibrado)",
            "juiz_olho": "imagens sem medidor local (nuca, costas, mãos, dentes, cenário): "
            "nenhum (padrão: você confere no olho) ou ia (judge.vision, pago)",
            "max_tentativas": "tentativas automáticas por imagem, de 1 a 5 (padrão: 3)",
            "qualidade_imagem": "rascunho, padrao ou maximo (padrão: maximo). Com o gerador "
            "'laço de qualidade' (maximo-identidade) cada pose sai do laço com juiz; no máximo, "
            "o conjunto inteiro é conferido no fim (a pose que destoa é apontada)",
            "teto_imagem_usd": "teto de gasto por pose no laço de qualidade (padrão do nível)",
        },
        precisa_de_fonte=False,
    )
)


# ------------------------------------------------------------------ criar do zero (SPEC-007)

CENAS_MIN, CENAS_MAX, CENAS_PADRAO = 2, 60, 4
DURACAO_ALVO_PADRAO = 20
DURACAO_MAX = 300  # vídeo longo (SPEC-016): até 5 min
DURACAO_CURTA_MAX = 120  # até aqui, o número de cenas padrão continua o de antes (4)
TOMADA_MAX_PADRAO = 10


def _inteiro(params: dict[str, Any], nome: str, padrao: int, minimo: int, maximo: int) -> int:
    valor = params.get(nome)
    try:
        numero = padrao if valor in (None, "") else int(valor)
    except (TypeError, ValueError):
        raise ValueError(f"'{nome}' precisa ser um número inteiro (veio {valor!r})") from None
    if not minimo <= numero <= maximo:
        raise ValueError(f"'{nome}' precisa estar entre {minimo} e {maximo} (veio {numero})")
    return numero


def _imagens_do_personagem(params: dict[str, Any]) -> list[dict[str, str]]:
    """Imagem(ns) de identidade do personagem: o rosto-mestre da ficha, ou a imagem avulsa."""
    roles: dict[str, str] = dict(params.get("ficha") or {})
    if roles:
        if ficha.MESTRE not in roles:
            raise ValueError("a ficha do personagem não tem o rosto-mestre")
        return [{"artifact": roles[ficha.MESTRE]}]
    if params.get("referencia_artifact"):
        return [{"artifact": str(params["referencia_artifact"])}]
    if params.get("personagem_id"):
        raise ValueError(
            "o personagem escolhido não foi resolvido em imagens; crie o trabalho pelo painel, "
            "pela API ou pela linha de comando (fabrica criar --personagem)"
        )
    return []


def _cenas_padrao(params: dict[str, Any], duracao: int) -> int:
    """Cenas quando ninguém informa: 4 no vídeo curto (como antes); no vídeo longo (> 2 min),
    duração ÷ tamanho máximo da tomada do projeto (`tomada_max_s`, padrão 10 s)."""
    if duracao <= DURACAO_CURTA_MAX:
        return CENAS_PADRAO
    tomada = float(params.get("tomada_max_s") or TOMADA_MAX_PADRAO)
    return max(CENAS_MIN, min(CENAS_MAX, -(-duracao // max(int(tomada), 1))))


def _plan_criar(job: Job, source: Source | None, shots: list[Shot]) -> list[TaskSpec]:
    """Vídeo novo de imagens geradas por IA com movimento de câmera e narração.

    [transcrever a fonte] → roteiro (portão) → uma imagem por cena (portão) → voz →
    montar as cenas pelos tempos da voz → acabamento (legenda com os tempos da voz, som).
    O número de cenas é fixo (parâmetro): o motor precisa saber quantas imagens criar
    antes de o roteiro existir; o roteirista recebe esse número como exigência.
    """
    params = job.params
    oferta = str(params.get("oferta") or params.get("tema") or "").strip()
    if not oferta:
        raise ValueError("diga o tema ou a oferta do vídeo (parâmetro 'tema')")
    duracao = _inteiro(params, "duracao_alvo_s", DURACAO_ALVO_PADRAO, 5, DURACAO_MAX)
    cenas = _inteiro(params, "cenas", _cenas_padrao(params, duracao), CENAS_MIN, CENAS_MAX)
    personagem = _imagens_do_personagem(params)
    specs: list[TaskSpec] = []
    script_inputs: dict[str, Any] = {}
    script_deps: list[str] = []
    if source is not None:
        # Modelar o roteiro de um vídeo que deu certo: a fala é transcrita nesta máquina e
        # só o texto vai para o roteirista. Fonte "referência" é barrada pelo motor.
        specs.append(
            TaskSpec(
                key="roteiro/transcrever",
                capability=Cap.TRANSCRIBE,
                inputs={"video": {"artifact": source.artifact_id}},
                params=_pick(params, "modelo_whisper"),
            )
        )
        script_inputs["transcricao"] = ref("roteiro/transcrever", "transcricao")
        script_deps.append("roteiro/transcrever")
    script_params = {
        "oferta": oferta,
        "duracao_alvo_s": duracao,
        "cenas": cenas,
        "idioma": str(params.get("idioma") or "pt-BR"),
        **_pick(params, "publico", "chamada_final", "estilo_visual"),
    }
    if personagem:
        script_params["personagem_fixo"] = True
    roteiro = ref("roteiro/escrever", "roteiro")
    specs.append(
        TaskSpec(
            key="roteiro/escrever",
            capability=Cap.SCRIPT,
            inputs=script_inputs,
            params=script_params,
            depends_on=script_deps,
            gate=bool(params.get("aprovar_roteiro", True)),
            gate_tipo="texto",  # o fundador lê o roteiro: nunca entra no "aprovar todos"
        )
    )
    base = int(params.get("semente", 3000))
    image_params = _pick(params, "estilo_visual", "qualidade", "tamanho")
    imagens: list[dict[str, str]] = []
    for n in range(1, cenas + 1):
        key = f"cena{n}/imagem"
        inputs: dict[str, Any] = {"roteiro": roteiro}
        if personagem:
            inputs["personagem"] = list(personagem)
        specs.append(
            TaskSpec(
                key=key,
                capability=Cap.IMAGE_GENERATE,
                inputs=inputs,
                params={"cena": n, "semente": base + n * 1000} | image_params,
                depends_on=["roteiro/escrever"],
                gate=bool(params.get("aprovar_imagens", True)),
            )
        )
        imagens.append(ref(key, "imagem"))
    # Voz é paga: com aprovação das imagens ligada, ela só roda DEPOIS de o fundador aprovar
    # as imagens (se ele desistir nas imagens, a voz não foi gasta à toa).
    voz_deps = ["roteiro/escrever"]
    if params.get("aprovar_imagens", True):
        voz_deps += [r["task"] for r in imagens]
    specs.append(
        TaskSpec(
            key="voz/falar",
            capability=Cap.SPEECH,
            # O JSON do roteiro traz "texto" (todas as falas): a voz lê dali, numa chamada só.
            inputs={"transcricao": roteiro},
            params={"idioma": script_params["idioma"]}
            | _pick(params, "voz", "estabilidade")
            | _estilo_voz(params),
            depends_on=voz_deps,
        )
    )
    specs.append(
        TaskSpec(
            key="final/montar-cenas",
            capability=Cap.COMPOSE_STILLS,
            inputs={
                "imagens": imagens,
                "audio": ref("voz/falar", "audio"),
                "transcricao": ref("voz/falar", "transcricao"),
                "roteiro": roteiro,
            },
            params=_pick(
                params, "largura", "altura", "fps", "transicao", "duracao_transicao",
                "amplitude_movimento", "semente", "textos_de_tela",
            ),  # fmt: skip
            depends_on=[r["task"] for r in imagens] + ["voz/falar", "roteiro/escrever"],
        )
    )
    # O movimento já vem da montagem: o jogo de câmeras do acabamento fica desligado.
    finishing, _ = _finishing_specs(
        params | {"cameras": False},
        "final/montar-cenas",
        default_on=True,
        transcricao=ref("voz/falar", "transcricao"),
    )
    return specs + finishing


_CAMPOS_CRIAR = (
    Campo("tema", "Tema ou oferta do vídeo", "texto_longo", obrigatorio=True, grupo="Ideia",
          ajuda="O que o vídeo diz ou vende. Ex.: 3 dicas para gravar melhor com o celular."),
    Campo("publico", "Para quem é", "texto", grupo="Ideia",
          ajuda="Ex.: quem está começando a gravar vídeos. Vazio: público geral."),
    Campo("chamada_final", "Chamada final", "texto", grupo="Ideia",
          ajuda="O que a pessoa deve fazer no fim. Ex.: siga para mais dicas."),
    Campo("duracao_alvo_s", "Duração aproximada (segundos)", "numero",
          padrao=DURACAO_ALVO_PADRAO, grupo="Ideia", ajuda="De 5 a 300 (até 5 minutos)."),
    Campo("cenas", "Número de cenas", "numero", padrao=CENAS_PADRAO, grupo="Ideia",
          ajuda="De 2 a 60. Cada cena é uma imagem (cerca de US$ 0,06 cada). Vídeo com mais "
          "de 2 minutos sem número: duração ÷ tamanho da tomada do projeto."),
    Campo("idioma", "Idioma", "idioma", padrao="pt-BR", grupo="Ideia"),
    Campo("personagem_id", "Personagem", "personagem", grupo="Personagem e visual",
          ajuda="A mesma pessoa em todas as cenas. Vazio: as imagens saem só do texto."),
    Campo("estilo_visual", "Estilo das imagens", "texto", grupo="Personagem e visual",
          ajuda="Vazio: foto realista de celular, vertical. Em inglês rende melhor."),
    Campo("provedor_roteiro", "Quem escreve o roteiro", "provedor", capacidade=Cap.SCRIPT,
          obrigatorio=True, grupo="Personagem e visual"),
    Campo("provedor_imagem", "Quem desenha as cenas", "provedor",
          capacidade=Cap.IMAGE_GENERATE, obrigatorio=True, grupo="Personagem e visual"),
    Campo("provedor_voz", "Quem fala", "provedor", capacidade=Cap.SPEECH, obrigatorio=True,
          grupo="Voz"),
    Campo("voz", "Voz", "texto", grupo="Voz",
          ajuda="ElevenLabs: id da voz. Gemini: Kore, Puck... Vazio: a voz padrão."),
    Campo("aprovar_imagens", "Quero aprovar as imagens antes da montagem", "sim_nao",
          padrao=True, grupo="Aprovações"),
    Campo("legendas", "Legendas", "sim_nao", padrao=True, grupo=_ACABAMENTO,
          ajuda="Com os tempos da própria voz (não transcreve de novo)."),
    Campo("textos_de_tela", "Textos de tela", "sim_nao", padrao=True, grupo=_ACABAMENTO,
          ajuda="Título curto de cada cena no alto do vídeo."),
    Campo("som", "Acabamento de som", "sim_nao", padrao=True, grupo=_ACABAMENTO,
          ajuda="Volume no padrão das redes. Grátis."),
)  # fmt: skip


register(
    Recipe(
        id="criar",
        title="Criar vídeo do zero",
        description=(
            "Escreve o roteiro (do zero ou modelando a estrutura de um vídeo seu que deu "
            "certo), gera uma imagem por cena com o mesmo personagem, narra com voz de IA e "
            "monta com movimento de câmera, legendas e som. É um vídeo de imagens geradas por "
            "IA com movimento de câmera (não é vídeo com movimento gerado por IA). PAGO: "
            "escolha quem escreve, quem desenha e quem fala."
        ),
        plan=_plan_criar,
        campos=_CAMPOS_CRIAR,
        params_help={
            "tema": "o que o vídeo diz ou vende (obrigatório; 'oferta' também vale)",
            "publico": "para quem é o vídeo",
            "chamada_final": "o que a pessoa deve fazer no fim",
            "duracao_alvo_s": f"duração aproximada em segundos (padrão: {DURACAO_ALVO_PADRAO})",
            "cenas": f"número de cenas, de {CENAS_MIN} a {CENAS_MAX} (padrão: {CENAS_PADRAO}; "
            "acima de 2 min: duração ÷ tomada_max_s)",
            "idioma": "idioma do roteiro e da voz (padrão: pt-BR)",
            "referencia_artifact": "imagem do personagem (id do artefato)",
            "ficha": "imagens do personagem por papel; usa o rosto-mestre (preenchido pela API)",
            "estilo_visual": "estilo das imagens (padrão: foto realista de celular, 9:16)",
            "qualidade": "qualidade da imagem no provedor (OpenAI: low, medium, high...)",
            "voz": "id da voz no provedor de voz",
            "estilo_voz": "Gemini: jeito de falar em texto livre; ElevenLabs: número de 0 a 1",
            "estilo": "nome antigo de estilo_voz nesta receita (continua aceito)",
            "aprovar_roteiro": "o roteiro escrito por IA sempre para para você ler (trava; "
            "a API e a linha de comando recusam desligar)",
            "tomada_max_s": "vídeo longo: tamanho da tomada para calcular as cenas (preenchido "
            "pela fábrica a partir do padrão do projeto)",
            "aprovar_imagens": "para depois das imagens até alguém aprovar (padrão: sim); "
            "ligado, a voz (paga) só roda depois dessa aprovação",
            "largura": "largura do vídeo (padrão: 1080)",
            "altura": "altura do vídeo (padrão: 1920)",
            "fps": "quadros por segundo (padrão: 30)",
            "transicao": "fusao (padrão) ou corte entre as cenas",
            "duracao_transicao": "duração da fusão, em segundos (padrão: 0.25)",
            "amplitude_movimento": "quanto a câmera aproxima/desliza, de 0 a 0.3 (padrão: 0.10)",
            "semente": "muda a ordem dos movimentos e a semente das imagens",
            "textos_de_tela": "queima o texto de tela de cada cena no alto (padrão: sim)",
            "modelo_whisper": "com fonte: precisão da transcrição (tiny, base, small)",
            **{k: _FINISHING_HELP[k] for k in ("estilo_legenda", "cor_destaque", "efeitos",
                                                "trilha", "volume_trilha", "trilha_descricao")},
            "legendas": "legendas com os tempos da voz (padrão: sim)",
            "som": "acabamento de som (padrão: sim)",
        },
        precisa_de_fonte=False,
    )
)


# Formatos de loja (produto_narrado, achadinhos, copy_loja): registram-se ao importar.
# Erro nesse módulo não derruba as outras receitas: fica no log e em ERROS_DE_CARGA.
ERROS_DE_CARGA: dict[str, str] = {}
try:
    from fabrica import receitas_loja  # noqa: E402, F401
except Exception as _exc:  # noqa: BLE001 - módulo de receita com erro não derruba o resto
    import logging as _logging

    ERROS_DE_CARGA["fabrica.receitas_loja"] = repr(_exc)
    _logging.getLogger("fabrica.recipes").exception(
        "as receitas de loja não carregaram (produto_narrado, achadinhos, copy_loja): %r", _exc
    )

# Fala nova e apresentador de IA (apresentador_ia): registra-se ao importar, como as de loja.
try:
    from fabrica import receitas_fala  # noqa: E402, F401
except Exception as _exc:  # noqa: BLE001 - módulo de receita com erro não derruba o resto
    import logging as _logging

    ERROS_DE_CARGA["fabrica.receitas_fala"] = repr(_exc)
    _logging.getLogger("fabrica.recipes").exception(
        "a receita do apresentador de IA não carregou (apresentador_ia): %r", _exc
    )

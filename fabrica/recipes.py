"""Receitas: cada receita é um "app" da fábrica.

Uma receita recebe o trabalho (fonte + tomadas + parâmetros) e devolve o PLANO: a lista
de tarefas com suas dependências. Ela não sabe qual modelo vai executar — só pede
capacidades. Criar um app novo é escrever uma função de plano e registrá-la.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from fabrica.db import Job, Shot, Source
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


@dataclass(frozen=True)
class Recipe:
    id: str
    title: str
    description: str
    plan: Callable[[Job, Source, list[Shot]], list[TaskSpec]]
    params_help: dict[str, str] = field(default_factory=dict)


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


def _plan_modelar(job: Job, source: Source, shots: list[Shot]) -> list[TaskSpec]:
    """Troca o personagem tomada a tomada e remonta o vídeo.

    Sem personagem de referência:  recortar → transformar → ajustar → montar → comparar
    Com personagem de referência:  recortar → quadro0 → quadro-chave → transformar → ajustar...

    O quadro-chave é o primeiro quadro da tomada já com o nosso personagem, roupa e cenário.
    Custa centavos e dá para aprovar ANTES de gastar GPU de vídeo. Cada tomada é
    independente: refazer uma não toca nas outras.
    """
    params = job.params
    selected = select_shots(shots, params)
    source_ref = {"artifact": source.artifact_id}
    character = params.get("referencia_artifact")
    transform_params = {k: params[k] for k in ("modo", "resolucao", "semente") if k in params}
    keyframe_params = {
        k: params[k] for k in ("roupa", "cenario", "prompt_completo", "semente") if k in params
    }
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
        if character:
            frame_key, key_key = f"{prefix}/quadro0", f"{prefix}/quadro-chave"
            specs.append(
                TaskSpec(
                    key=frame_key,
                    capability=Cap.FRAME,
                    inputs={"video": ref(cut_key)},
                    params={"t": 0.0},
                    depends_on=[cut_key],
                    shot_id=shot.id,
                )
            )
            specs.append(
                TaskSpec(
                    key=key_key,
                    capability=Cap.KEYFRAME,
                    inputs={
                        "quadro": ref(frame_key, "imagem"),
                        "personagem": {"artifact": character},
                    },
                    params=keyframe_params,
                    depends_on=[frame_key],
                    shot_id=shot.id,
                    # Portão ligado por padrão: ninguém gasta GPU de vídeo sem ver o quadro.
                    gate=bool(params.get("aprovar_quadro", True)),
                )
            )
            swap_inputs["quadro"] = ref(key_key, "imagem")
            swap_inputs["personagem"] = {"artifact": character}
            swap_deps.append(key_key)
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
    novo = "final/montar"
    if params.get("legendas"):
        specs += _caption_specs(params, ref("final/montar"), ["final/montar"])
        novo = "final/legendar"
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


def _caption_specs(
    params: dict[str, Any], video: dict[str, str], deps: list[str]
) -> list[TaskSpec]:
    """Transcrever o vídeo e queimar a legenda nele: final/transcrever → final/legendar."""
    transcribe_params = {k: params[k] for k in ("modelo_whisper", "idioma") if k in params}
    caption_params = {k: params[k] for k in ("estilo_legenda", "cor_destaque") if k in params}
    return [
        TaskSpec(
            key="final/transcrever",
            capability=Cap.TRANSCRIBE,
            inputs={"video": video},
            params=transcribe_params,
            depends_on=list(deps),
        ),
        TaskSpec(
            key="final/legendar",
            capability=Cap.CAPTIONS,
            inputs={"video": video, "transcricao": ref("final/transcrever", "transcricao")},
            params=caption_params,
            depends_on=[*deps, "final/transcrever"],
        ),
    ]


register(
    Recipe(
        id="modelar",
        title="Modelar vídeo",
        description=(
            "Pega um vídeo existente, troca o personagem tomada a tomada mantendo a atuação "
            "e remonta. Entrega o vídeo novo e a comparação lado a lado com o original."
        ),
        plan=_plan_modelar,
        params_help={
            "tomadas": "lista de índices de tomadas a processar (padrão: todas)",
            "ate_segundo": "processa só as tomadas que terminam até este segundo",
            "referencia_artifact": "imagem de referência do personagem (id do artefato)",
            "roupa": "roupa do personagem no quadro-chave (em inglês rende melhor)",
            "cenario": "cenário novo; vazio = mantém o cenário original",
            "modo": "substituir (mantém o cenário) ou recriar (cenário novo)",
            "resolucao": "baixa (padrão), media ou alta — quanto maior, mais caro",
            "aprovar_quadro": "para em cada quadro-chave até alguém aprovar (padrão: sim)",
            "legendas": "transcreve o vídeo novo e queima legendas nele (padrão: não)",
            "estilo_legenda": "bloco (tudo branco) ou destaque (palavra falada em cor)",
            "cor_destaque": "cor da palavra falada no estilo destaque (padrão: amarelo)",
            "modelo_whisper": "tiny, base ou small (padrão) — maior é melhor e mais lento",
        },
    )
)


# ------------------------------------------------------------------ legendar


def _plan_legendar(job: Job, source: Source, shots: list[Shot]) -> list[TaskSpec]:
    """Legenda um vídeo pronto, sem IA de vídeo: transcrever → legendar."""
    return _caption_specs(job.params, {"artifact": source.artifact_id}, [])


register(
    Recipe(
        id="legendar",
        title="Legendar vídeo",
        description=(
            "Transcreve a fala do vídeo nesta máquina e queima legendas curtas, no estilo "
            "Reels/TikTok. Não usa IA de vídeo e não custa nada."
        ),
        plan=_plan_legendar,
        params_help={
            "estilo_legenda": "bloco (tudo branco) ou destaque (palavra falada em cor)",
            "cor_destaque": "cor da palavra falada no estilo destaque (padrão: amarelo)",
            "modelo_whisper": "tiny, base ou small (padrão) — maior é melhor e mais lento",
            "idioma": "código do idioma da fala (ex.: pt); vazio = detecta sozinho",
        },
    )
)

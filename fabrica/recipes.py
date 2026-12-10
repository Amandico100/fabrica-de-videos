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
    # Com ficha (personagem), cada tomada recebe as imagens que combinam com o enquadramento
    # medido na importação. Sem ficha, a imagem única de sempre.
    ficha_roles: dict[str, str] = dict(params.get("ficha") or {})
    if ficha_roles and ficha.MESTRE not in ficha_roles:
        raise ValueError("a ficha do personagem não tem o rosto-mestre")
    character = params.get("referencia_artifact")
    if ficha_roles:
        character = ficha_roles[ficha.MESTRE]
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
            shot_character = character
            shot_keyframe_params = dict(keyframe_params)
            extra_refs: dict[str, Any] = {}
            if ficha_roles:
                framing = (shot.meta or {}).get("enquadramento")
                roles, why = ficha.escolher_referencias(ficha_roles, framing)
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
                        "personagem": {"artifact": shot_character},
                        **extra_refs,
                    },
                    params=shot_keyframe_params,
                    depends_on=[frame_key],
                    shot_id=shot.id,
                    # Portão ligado por padrão: ninguém gasta GPU de vídeo sem ver o quadro.
                    gate=bool(params.get("aprovar_quadro", True)),
                )
            )
            swap_inputs["quadro"] = ref(key_key, "imagem")
            swap_inputs["personagem"] = {"artifact": shot_character}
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


# ------------------------------------------------------------------ cadeia de acabamento

# Vídeo entregue: o último elo de acabamento que ficou pronto; sem acabamento, o montado.
DELIVERY_ORDER = ("final/som", "final/legendar", "final/cameras", "final/montar", "final/voz")


def delivered_key(outputs: dict[str, str]) -> str | None:
    """Chave da tarefa cujo vídeo é o entregue ("saída final")."""
    return next((k for k in DELIVERY_ORDER if k in outputs), None)


def _pick(params: dict[str, Any], *names: str) -> dict[str, Any]:
    return {k: params[k] for k in names if k in params}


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
        (legendas, "final/legendar", Cap.CAPTIONS, ("estilo_legenda", "cor_destaque")),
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
            "ficha": "imagens do personagem por papel {papel: id do artefato}; a receita "
            "escolhe por tomada, pelo enquadramento medido (preenchido pela API)",
            "roupa": "roupa do personagem no quadro-chave (em inglês rende melhor)",
            "cenario": "cenário novo; vazio = mantém o cenário original",
            "modo": "substituir (mantém o cenário) ou recriar (cenário novo)",
            "resolucao": "baixa (padrão), media ou alta — quanto maior, mais caro",
            "aprovar_quadro": "para em cada quadro-chave até alguém aprovar (padrão: sim)",
            **_FINISHING_HELP,
            "legendas": "transcreve o vídeo novo e queima legendas nele (padrão: não)",
            "cameras": "jogo de câmeras no vídeo novo (padrão: não)",
            "som": "acabamento de som no vídeo novo (padrão: não)",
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
        params_help={
            k: _FINISHING_HELP[k]
            for k in ("estilo_legenda", "cor_destaque", "modelo_whisper", "idioma")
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
            "Dá o acabamento de vídeo curto num vídeo pronto, tudo nesta máquina e de graça: "
            "jogo de câmeras (aberto/fechado no rosto), legendas e som no volume das redes."
        ),
        plan=_plan_acabar,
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
    if not str(params.get("texto") or "").strip():
        specs.append(
            TaskSpec(
                key="voz/transcrever",
                capability=Cap.TRANSCRIBE,
                inputs={"video": source_ref},
                params=_pick(params, "modelo_whisper", "idioma"),
            )
        )
        speak_inputs["transcricao"] = ref("voz/transcrever", "transcricao")
        speak_deps.append("voz/transcrever")
    specs.append(
        TaskSpec(
            key="voz/falar",
            capability=Cap.SPEECH,
            inputs=speak_inputs,
            params=_pick(params, "texto", "voz", "idioma", "estilo", "estabilidade"),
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
        params_help={
            "texto": "o que a voz vai dizer; vazio = repete a fala do vídeo com a voz nova",
            "voz": "id da voz no provedor (ElevenLabs: id da voz; Gemini: Kore, Puck...)",
            "idioma": "código do idioma da fala (ex.: pt)",
            "estilo": "Gemini: jeito de falar em texto livre; ElevenLabs: número de 0 a 1",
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
        params_help={
            "idioma_destino": "idioma da legenda (obrigatório), ex.: en, es",
            "tom": "tom da tradução, ex.: 'descontraído, rede social' (opcional)",
            "glossario": "termos fixos, ex.: {'Fábrica': 'Factory'} (opcional)",
            "estilo": "estilo da legenda: bloco ou destaque (padrão: destaque)",
            "cor_destaque": _FINISHING_HELP["cor_destaque"],
            "modelo_whisper": _FINISHING_HELP["modelo_whisper"],
            "idioma": "idioma da fala original (ex.: pt); vazio = detecta sozinho",
            "som": "acabamento de som depois da legenda (padrão: não)",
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
    papeis = list(params.get("papeis") or ficha.TAMANHOS.get(tamanho, []))
    if not papeis:
        raise ValueError(f"tamanho de ficha '{tamanho}' não existe (use minima ou padrao)")
    invalidos = [p for p in papeis if not ficha.papel_valido(p) or p == ficha.MESTRE]
    if invalidos:
        raise ValueError(f"papéis inválidos para a ficha: {invalidos}")
    aparencia = str(params.get("aparencia") or "")
    base = int(params.get("semente", 2000))
    tries = int(params.get("max_tentativas", 3))
    specs: list[TaskSpec] = []
    for i, papel in enumerate(papeis):
        gen_key = f"{ficha.chave(papel)}/gerar"
        specs.append(
            TaskSpec(
                key=gen_key,
                capability=Cap.IMAGE_EDIT_IDENTITY,
                inputs={"referencia": {"artifact": mestre}},
                params={"papel": papel, "prompt": ficha.pedido(papel, aparencia),
                        "semente": base + i * 1000},  # fmt: skip
                # Sem rosto visível não há nota: o fundador revisa a imagem.
                gate=papel in ficha.SEM_ROSTO,
            )
        )
        if papel in ficha.SEM_ROSTO:
            continue
        specs.append(
            TaskSpec(
                key=f"{ficha.chave(papel)}/conferir",
                capability=Cap.FACE_SIMILARITY,
                inputs={"imagem": ref(gen_key, "imagem"), "mestre": {"artifact": mestre}},
                params={"papel": papel} | _pick(params, "limiar"),
                depends_on=[gen_key],
                confere=gen_key,
                max_tentativas=tries,
            )
        )
    return specs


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
            "tamanho": "minima (6 imagens, padrão) ou padrao (20)",
            "limiar": "nota mínima de semelhança (padrão: o do conferente)",
            "max_tentativas": "tentativas automáticas por imagem (padrão: 3)",
        },
        precisa_de_fonte=False,
    )
)

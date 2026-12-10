"""Provedores de bancada que usam demonstrações públicas no Hugging Face (ZeroGPU).

Servem para a PRIMEIRA prova real sem gastar: são modelos de verdade rodando em GPU
emprestada, com cota diária pequena e fila. Não são caminho de produção — quando um
modelo passar na bancada, ele ganha um provedor próprio (GPU alugada) com o mesmo contrato.

Cota: anônimo quase nada; conta gratuita ~5 min de GPU/dia; PRO (US$ 9/mês) 25 min/dia.
O token vem de HF_TOKEN no .env e só vai para os Spaces de FABRICA_HF_SPACES_COM_TOKEN (o
código de um Space é de quem o publicou e pode ler o token). Os demais são chamados sem
token (anônimo). O Space usado e se foi com token ficam gravados em `cost_basis`.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers.base import (
    Cap,
    ProviderError,
    RunContext,
    RunResult,
    note_offset,
    seed_for,
)


def _token_para(space: str) -> str | None:
    """O HF_TOKEN só para Space da lista FABRICA_HF_SPACES_COM_TOKEN; os demais, nada."""
    settings = get_settings()
    return settings.secret("hf_token") if settings.space_recebe_token(space) else None


def _conta(space: str) -> dict[str, str]:
    """Para `cost_basis`: qual Space atendeu e se a chamada levou o token."""
    return {"space": space,
            "token_hf": "com token" if _token_para(space) else "sem token (anônimo)"}  # fmt: skip


def _client(space: str) -> Any:
    try:
        from gradio_client import Client
    except ImportError as exc:  # pragma: no cover - depende de instalação opcional
        raise ProviderError("gradio_client não instalado. Rode: uv sync --extra bancada") from exc
    token = _token_para(space)
    try:
        return Client(space, token=token, verbose=False) if token else Client(space, verbose=False)
    except Exception as exc:  # noqa: BLE001
        raise ProviderError(f"não consegui conectar ao Space {space}: {exc}") from exc


def _file(path: Path) -> Any:
    from gradio_client import handle_file

    return handle_file(str(path))


# Prazo de uma chamada: sem ele, um Space travado pararia a fila inteira para sempre.
PRAZO_S = 1200


def _predict(client: Any, **kwargs: Any) -> Any:
    return client.submit(**kwargs).result(timeout=PRAZO_S)


def _explain(space: str, exc: Exception) -> ProviderError:
    text = get_settings().scrub(str(exc))
    if isinstance(exc, TimeoutError):
        return ProviderError(f"{space} não respondeu em {PRAZO_S // 60} minutos; tente de novo")
    if "ZeroGPU" in text or "GPU duration" in text or "quota" in text.lower():
        settings = get_settings()
        if settings.secret("hf_token") and not settings.space_recebe_token(space):
            return ProviderError(
                f"a cota anônima do Hugging Face não deu em {space}. Este Space é de terceiros; "
                "para usar a sua cota nele, crie um token do tipo Read só para isso e "
                f"acrescente o Space em FABRICA_HF_SPACES_COM_TOKEN. ({text[:200]})"
            )
        logged = _conta(space)["token_hf"]
        return ProviderError(
            f"cota gratuita de GPU do Hugging Face esgotada ou insuficiente ({logged}) em "
            f"{space}: {text[:200]}"
        )
    return ProviderError(f"{space} recusou o pedido: {text[:300]}")


def _path_of(item: Any, key: str) -> Path:
    if isinstance(item, dict):
        inner = item.get(key) or item.get("path")
        if isinstance(inner, dict):
            inner = inner.get("path")
        item = inner
    if not item:
        raise ProviderError("o Space não devolveu arquivo")
    return Path(item)


def _even(value: float, multiple: int = 16) -> int:
    return max(multiple, int(round(value / multiple)) * multiple)


def _fit(width: int, height: int, longest: int) -> tuple[int, int]:
    scale = longest / max(width, height)
    return _even(width * scale), _even(height * scale)


KEYFRAME_PROMPT = (
    "Replace the person in image 1 with the person from image 2. Keep exactly the same pose, "
    "hand positions, framing, camera angle and lighting of image 1. {scene} "
    "The person keeps their own face, hair and {outfit} from image 2. "
    "Photorealistic smartphone video frame, natural skin texture."
)


class HfFluxKleinKeyframe:
    """Quadro-chave: coloca o personagem (imagem 2) na pose e cena do quadro original (imagem 1).

    Modelo: FLUX.2 klein 4B destilado (Apache-2.0), 4 passos.
    """

    id = "hf-flux2-klein-4b"
    externo = True  # manda o quadro original para fora desta máquina
    space = "black-forest-labs/FLUX.2-klein-4B"

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.KEYFRAME:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        base = ctx.one("quadro")
        character = ctx.one("personagem")
        scene = ctx.params.get("cenario")
        prompt = ctx.params.get("prompt_completo") or KEYFRAME_PROMPT.format(
            scene=(
                f"Replace the background with: {scene}."
                if scene
                else "Keep the background of image 1."
            ),
            outfit=ctx.params.get("roupa") or "clothes",
        )
        if ctx.note:
            prompt += f" Correction requested: {ctx.note}"
        info = ffmpeg.probe(base)
        width, height = _fit(info.width, info.height, 1024)
        seed = seed_for(ctx, 11)
        started = time.monotonic()
        client = _client(self.space)
        try:
            result = _predict(
                client,
                prompt=prompt,
                input_images=[
                    {"image": _file(base), "caption": None},
                    {"image": _file(character), "caption": None},
                ],
                mode_choice="Distilled (4 steps)",
                seed=seed,
                randomize_seed=False,
                width=width,
                height=height,
                num_inference_steps=4,
                guidance_scale=1.0,
                prompt_upsampling=False,
                api_name="/infer",
            )
        except Exception as exc:  # noqa: BLE001
            raise _explain(self.space, exc) from None
        raw = _path_of(result[0], "path")
        out = ctx.workdir / "quadro_chave.png"
        ffmpeg.to_png(raw, out)
        return RunResult(
            outputs={"imagem": out},
            evidence=Evidence.GENERATIVE,
            model="FLUX.2-klein-4B (destilado, 4 passos)",
            model_version=self.space,
            cost_usd=0.0,
            cost_basis={
                "plano": "Hugging Face ZeroGPU (cota gratuita)",
                **_conta(self.space),
                "espera_s": round(time.monotonic() - started, 1),
                "semente": seed,
                "tamanho": f"{width}x{height}",
                "prompt": prompt,
            },
        )


_note_offset = note_offset  # nome antigo, mantido para quem já importava daqui


class HfWan22Animate:
    """Troca de ROSTO guiada pela atuação: Wan2.2-Animate-14B (Apache-2.0), modo replace.

    Entradas: o recorte original (atuação) e o quadro-chave com o nosso personagem.
    Limites do Space: 2–20 s; "Low Res" = 360x640, "Medium Res" = 480x832.

    O Space `alexnasa/...` é de um terceiro (não é da organização do modelo): por padrão é
    chamado SEM o HF_TOKEN (ver FABRICA_HF_SPACES_COM_TOKEN).

    Medido em 2026-12-10 (job_0ed37645a3d7): NESTE Space a troca é só do rosto. Sem os
    cliques de recorte (SAM2), que a interface guarda num estado privado e a API não aceita,
    a máscara é um retângulo em volta do rosto; cabelo, roupa e cenário ficam os do original
    mesmo que o quadro-chave mostre outros.
    """

    id = "hf-wan22-animate"
    externo = True  # manda o recorte original para fora desta máquina
    space = "alexnasa/Wan2.2-Animate-ZEROGPU"

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.REPLACE_CHARACTER:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        if "quadro" not in ctx.inputs:
            raise ProviderError(
                f"{self.id} precisa do quadro-chave (informe um personagem de referência)"
            )
        video = ctx.one("video")
        keyframe = ctx.one("quadro")
        seconds = ffmpeg.probe(video).duration
        if seconds > 20.5:
            raise ProviderError(
                f"{self.id} aceita tomadas de até 20 s; esta tem {seconds:.1f} s. "
                "Reimporte o vídeo (as tomadas longas são divididas na importação)."
            )
        duration = max(2, min(20, int(-(-seconds // 1))))
        resolution = "Medium Res" if ctx.params.get("resolucao") == "media" else "Low Res"
        retarget = ctx.params.get("modo") in ("recriar", "movimento")  # manter só o movimento
        mode = "Pose Retarget" if retarget else "Character Swap"
        started = time.monotonic()
        client = _client(self.space)
        try:
            result = _predict(
                client,
                input_video=_file(video),
                max_duration_s=duration,
                edited_frame=_file(keyframe),
                rc_str=mode,
                resolution_choice=resolution,
                api_name="/animate_scene",
            )
        except Exception as exc:  # noqa: BLE001
            raise _explain(self.space, exc) from None
        elapsed = time.monotonic() - started
        out = ctx.workdir / "transformado.mp4"
        shutil.copy(_path_of(result[0], "video"), out)
        outputs = {"video": out}
        for name, item in zip(("pose", "fundo", "mascara", "rosto"), result[1:], strict=False):
            try:
                extra = ctx.workdir / f"{name}.mp4"
                shutil.copy(_path_of(item, "video"), extra)
                outputs[name] = extra
            except (ProviderError, OSError):
                continue
        return RunResult(
            outputs=outputs,
            evidence=Evidence.GENERATIVE,
            model="Wan2.2-Animate-14B",
            model_version=f"{self.space} · {mode} · {resolution}",
            cost_usd=0.0,
            cost_basis={
                "plano": "Hugging Face ZeroGPU (cota gratuita)",
                **_conta(self.space),
                "espera_total_s": round(elapsed, 1),
                "segundos_de_video": round(seconds, 2),
                "modo": mode,
                "resolucao": resolution,
                "alcance": "só o rosto (máscara retangular deste Space)",
            },
        )


JOYAI_PROMPT = (
    "Replace the subject with the person from the reference image, keeping that person's "
    "face, hair and body{outfit}. {scene} Keep exactly the original motion, pose, camera "
    "movement, framing, lighting and lip movement of the source video."
)


def joyai_instruction(params: dict[str, Any], note: str = "") -> str:
    """Instrução em inglês para o JoyAI a partir dos campos da receita.

    A foto de referência é o quadro-chave aprovado: personagem, roupa e cenário já estão
    nela. `roupa` e `cenario` escritos reforçam; `instrucao` (frase livre) entra no fim.
    """
    roupa = str(params.get("roupa") or "").strip()
    cenario = str(params.get("cenario") or "").strip()
    outfit = f", wearing {roupa}" if roupa else ", wearing the clothes from the reference image"
    if cenario:
        scene = f"Replace the background scene with {cenario}."
    else:
        scene = "Replace the background scene with the scene from the reference image."
    prompt = JOYAI_PROMPT.format(outfit=outfit, scene=scene)
    if params.get("instrucao"):
        prompt += f" Also: {str(params['instrucao']).strip()}"
    if note:
        prompt += f" Correction requested: {note}"
    return prompt


class HfJoyAIVideoEdit:
    """Troca de personagem INTEIRO, roupa e cenário por instrução + foto de referência.

    Modelo: JoyAI-Video-Edit (JD.com, Apache-2.0), edição em fluxo, 8 quadros por pedaço.
    Entradas: o recorte original e o quadro-chave aprovado (a foto de referência mostra o
    personagem, a roupa e o cenário que devem aparecer no vídeo).

    Limites do Space `hugging-apps/jdopensource-joyai-video-edit` (lidos no app.py em
    2026-12-10): edita de 0,5 a 4 s a partir do início do clipe, a 24 qps, em 720x1248
    (retrato) ou 1248x720; ZeroGPU "large", reserva ~15 s + 1,1 s por pedaço×passo (4 s com
    2 passos ≈ 41 s de placa). O código deste Space carrega os pesos 0804 (versão inicial);
    os pesos 1.1 só estão no Space oficial `wxDai/joyai-video-edit`, que é por câmera ao
    vivo (WebSocket) e não tem API.

    Em 2026-12-10 o Space acima quebrou: o filtro de segurança posto em 2026-12-09 embrulha a
    função que entrega por pedaços e o Gradio deixa de tratá-la como tal (erro genérico em
    ~8 s, antes da placa). O Space é configurável (FABRICA_HF_JOYAI_SPACE), mas cópia de
    terceiro só recebe o HF_TOKEN se estiver em FABRICA_HF_SPACES_COM_TOKEN (time vermelho 3,
    V5); sem isso, vai sem token (anônimo).

    Tomada acima de 4 s é RECUSADA (time vermelho 3, V4): editar só o começo e congelar o
    resto entregaria um vídeo "pronto" com o rosto parado falando.
    """

    id = "hf-joyai-video-edit"
    externo = True  # manda o recorte original e o quadro-chave para fora desta máquina
    api_name = "/edit_video_1"
    MAX_S = 4.0  # o Space não edita mais que isso por chamada
    TOLERANCIA_S = 0.05  # arredondamento da duração medida (4,03 s ainda é "4 s")
    MIN_S = 0.5

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.REPLACE_CHARACTER:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        if "quadro" not in ctx.inputs:
            raise ProviderError(
                f"{self.id} precisa do quadro-chave aprovado como foto de referência "
                "(informe um personagem, uma referência ou uma frase do que muda)"
            )
        video = ctx.one("video")
        keyframe = ctx.one("quadro")
        seconds = ffmpeg.probe(video).duration
        if seconds > self.MAX_S + self.TOLERANCIA_S:
            raise ProviderError(
                f"{self.id} edita no máximo {self.MAX_S:g} s por tomada; esta tem "
                f"{seconds:.1f} s, e o resto ficaria congelado. Reimporte o vídeo com tomadas "
                f"de até {self.MAX_S:g} s (FABRICA_MAX_SHOT_SECONDS={self.MAX_S:g} no .env) ou "
                "use outro provedor de vídeo (ex.: hf-wan22-animate, até 20 s)."
            )
        if seconds < self.MIN_S:
            raise ProviderError(
                f"{self.id} precisa de pelo menos {self.MIN_S:g} s de vídeo; esta tomada tem "
                f"{seconds:.2f} s"
            )
        edited = round(min(self.MAX_S, seconds), 2)
        instruction = joyai_instruction(ctx.params, ctx.note)
        seed = seed_for(ctx, 42)
        steps = int(ctx.params.get("passos", 2))
        space = get_settings().hf_joyai_space
        started = time.monotonic()
        client = _client(space)
        try:
            result = _predict(
                client,
                video_path=_file(video),
                instruction=instruction,
                seconds=edited,
                seed=seed,
                randomize_seed=False,
                num_inference_steps=steps,
                reference_image=_file(keyframe),
                api_name=self.api_name,
            )
        except Exception as exc:  # noqa: BLE001
            raise _explain_joyai(space, exc) from None
        elapsed = time.monotonic() - started
        out = ctx.workdir / "transformado.mp4"
        shutil.copy(_path_of(result[1], "video"), out)
        status = str(result[2]) if len(result) > 2 and result[2] else ""
        basis: dict[str, Any] = {
            "plano": "Hugging Face ZeroGPU (cota gratuita)",
            **_conta(space),
            "espera_total_s": round(elapsed, 1),
            "segundos_de_video": round(seconds, 2),
            "segundos_editados": edited,
            "semente": seed,
            "passos": steps,
            "modo": str(ctx.params.get("modo") or "trocar"),
            "instrucao": instruction,
            "pesos": "0804 (padrão do código deste Space)",
            "status_do_space": status[:300],
        }
        return RunResult(
            outputs={"video": out},
            evidence=Evidence.GENERATIVE,
            model="JoyAI-Video-Edit (RV2V, referência por imagem)",
            model_version=f"{space} · pesos 0804 · {edited:g} s · {steps} passos",
            cost_usd=0.0,
            cost_basis=basis,
        )


def _explain_joyai(space: str, exc: Exception) -> ProviderError:
    text = get_settings().scrub(str(exc))
    low = text.lower()
    if "safety filter" in low:
        return ProviderError(
            f"o filtro de segurança do Space {space} recusou a instrução; reescreva a roupa ou "
            "o cenário sem nada que pareça despir ou sexualizar a pessoa"
        )
    if "could not fetch config" in low or "runtime_error" in low or "is sleeping" in low:
        return ProviderError(
            f"o Space {space} está fora do ar ou dormindo; tente de novo mais tarde ou "
            "escolha outro provedor de vídeo"
        )
    if "upstream gradio app has raised an exception" in low:
        return ProviderError(
            f"o Space {space} quebrou por dentro e não disse o motivo (defeito do Space, não "
            "do pedido). Tente mais tarde ou escolha outro provedor de vídeo."
        )
    return _explain(space, exc)


class HfZImage:
    """Gera a imagem-base de um personagem original a partir de texto.

    Modelo: Z-Image-Turbo (Apache-2.0).
    """

    id = "hf-z-image-turbo"
    space = "Tongyi-MAI/Z-Image-Turbo"

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.IMAGE_GENERATE:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        prompt = ctx.params["prompt"]
        seed = seed_for(ctx, 7)
        client = _client(self.space)
        try:
            result = _predict(
                client,
                prompt=prompt,
                resolution=ctx.params.get("resolucao", "720x1280 ( 9:16 )"),
                seed=seed,
                steps=8,
                shift=3.0,
                random_seed=False,
                gallery_images=[],
                api_name="/generate",
            )
        except Exception as exc:  # noqa: BLE001
            raise _explain(self.space, exc) from None
        raw = _path_of(result[0][0], "image")
        out = ctx.workdir / "personagem.png"
        ffmpeg.to_png(raw, out)
        return RunResult(
            outputs={"imagem": out},
            evidence=Evidence.GENERATIVE,
            model="Z-Image-Turbo",
            model_version=self.space,
            cost_usd=0.0,
            cost_basis={
                "plano": "Hugging Face ZeroGPU (cota gratuita)",
                **_conta(self.space),
                "semente": seed,
                "prompt": prompt,
            },
        )

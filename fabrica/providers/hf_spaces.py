"""Provedores de bancada que usam demonstrações públicas no Hugging Face (ZeroGPU).

Servem para a PRIMEIRA prova real sem gastar: são modelos de verdade rodando em GPU
emprestada, com cota diária pequena e fila. Não são caminho de produção — quando um
modelo passar na bancada, ele ganha um provedor próprio (GPU alugada) com o mesmo contrato.

Cota: anônimo quase nada; conta gratuita ~5 min de GPU/dia; PRO (US$ 9/mês) 25 min/dia.
O token vem de HF_TOKEN no .env.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult


def _client(space: str) -> Any:
    try:
        from gradio_client import Client
    except ImportError as exc:  # pragma: no cover - depende de instalação opcional
        raise ProviderError("gradio_client não instalado. Rode: uv sync --extra bancada") from exc
    token = get_settings().secret("hf_token")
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
        logged = "com token" if get_settings().secret("hf_token") else "sem token (anônimo)"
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
        seed = int(ctx.params.get("semente", 11)) + _note_offset(ctx.note)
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
                "espera_s": round(time.monotonic() - started, 1),
                "semente": seed,
                "tamanho": f"{width}x{height}",
                "prompt": prompt,
            },
        )


def _note_offset(note: str) -> int:
    """Pedido de correção muda a semente: a refação não repete o mesmo resultado."""
    return sum(note.encode()) % 9973 if note else 0


class HfWan22Animate:
    """Troca de personagem guiada pela atuação: Wan2.2-Animate-14B (Apache-2.0), modo replace.

    Entradas: o recorte original (atuação) e o quadro-chave com o nosso personagem.
    Limites do Space: 2–20 s; "Low Res" = 360x640, "Medium Res" = 480x832.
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
        mode = "Pose Retarget" if ctx.params.get("modo") == "recriar" else "Character Swap"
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
                "espera_total_s": round(elapsed, 1),
                "segundos_de_video": round(seconds, 2),
                "modo": mode,
                "resolucao": resolution,
            },
        )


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
        seed = int(ctx.params.get("semente", 7)) + _note_offset(ctx.note)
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
                "semente": seed,
                "prompt": prompt,
            },
        )

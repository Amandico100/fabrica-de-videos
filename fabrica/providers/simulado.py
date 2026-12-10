"""Provedor SIMULADO: não usa IA. Serve só para provar o encanamento (fila, custo, refação).

O resultado sai com a faixa "SIMULADO" queimada na imagem para nunca ser confundido com
uma transformação generativa de verdade.
"""

from __future__ import annotations

import hashlib

from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers.base import (
    Cap,
    ProviderError,
    RunContext,
    RunResult,
    limiar_pedido,
    seed_for,
)


def _hue(note: str) -> int:
    """A tonalidade muda conforme o pedido de correção, para a refação ficar visível."""
    return int(hashlib.sha256(note.encode()).hexdigest()[:4], 16) % 300 + 30


class Simulado:
    id = "simulado"

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability == Cap.REPLACE_CHARACTER:
            return self._video(ctx)
        if ctx.capability == Cap.KEYFRAME:
            return self._keyframe(ctx)
        if ctx.capability == Cap.IMAGE_GENERATE:
            return self._generate(ctx)
        if ctx.capability == Cap.IMAGE_EDIT_IDENTITY:
            return self._edit_identity(ctx)
        if ctx.capability == Cap.FACE_SIMILARITY:
            return self._similarity(ctx)
        if ctx.capability == Cap.JUDGE:
            return self._judge(ctx)
        raise ProviderError(f"simulado não atende a capacidade {ctx.capability}")

    # ---- ficha de personagem: imagens de mentira e nota de mentira, sempre "simulado" ----

    def _generate(self, ctx: RunContext) -> RunResult:
        """Retângulo colorido pela semente: não é rosto nenhum, e diz isso na imagem."""
        seed = seed_for(ctx, 7)
        color = hashlib.sha256(f"rosto-{seed}".encode()).hexdigest()[:6]
        out = ctx.workdir / "rosto_simulado.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg._ffmpeg(
            "-f", "lavfi", "-i", f"color=c=0x{color}:s=360x480:d=1",
            "-vf", f"{ffmpeg.drawtext(f'semente {seed}', y='h/2')},{self._banner()}",
            "-frames:v", "1", str(out),
        )  # fmt: skip
        return RunResult(
            outputs={"imagem": out},
            evidence=Evidence.SIMULATED,
            model="simulado",
            cost_basis={"ficticio": True, "semente": seed, "prompt": ctx.params.get("prompt", "")},
        )

    def _edit_identity(self, ctx: RunContext) -> RunResult:
        seed = seed_for(ctx, 11)
        papel = str(ctx.params.get("papel", ""))
        out = ctx.workdir / "variacao_simulada.png"
        ffmpeg.filter_image(
            ctx.one("referencia"),
            out,
            f"hue=h={seed % 360},{ffmpeg.drawtext(f'{papel} s{seed}', y='h/2')},{self._banner()}",
        )
        return RunResult(
            outputs={"imagem": out},
            evidence=Evidence.SIMULATED,
            model="simulado",
            cost_basis={"ficticio": True, "semente": seed, "prompt": ctx.params.get("prompt", "")},
        )

    def _similarity(self, ctx: RunContext) -> RunResult:
        """Nota de mentira, mas determinística: sai do conteúdo das duas imagens (que por sua
        vez sai da semente). Mesma imagem, mesma nota; semente nova, nota nova."""
        digest = hashlib.sha256(
            ctx.one("imagem").read_bytes() + ctx.one("mestre").read_bytes()
        ).hexdigest()
        nota = round(int(digest[:8], 16) / 0xFFFFFFFF, 3)
        limiar = limiar_pedido(ctx, 0.363)
        aprovado = nota >= limiar
        motivo = "parecida o bastante" if aprovado else "reprovada pelo conferente: nota baixa"
        return RunResult(
            outputs={},
            evidence=Evidence.SIMULATED,
            model="simulado",
            cost_basis={"ficticio": True},
            veredito={
                "aprovado": aprovado,
                "nota": nota,
                "limiar": limiar,
                "motivo": f"{motivo} (simulado, sem medir rosto)",
            },
        )

    def _judge(self, ctx: RunContext) -> RunResult:
        """Juiz de mentira (SPEC-008): nota 0–10 tirada do conteúdo do quadro novo. Mesmo
        quadro, mesma nota; quadro refeito, nota nova. Nunca olha imagem nenhuma de verdade."""
        conteudo = b"".join(p.read_bytes() for p in ctx.many("imagens"))
        nota = round(int(hashlib.sha256(conteudo).hexdigest()[:8], 16) / 0xFFFFFFFF * 10, 1)
        limiar = float(ctx.params.get("limiar", 7))
        aprovado = nota >= limiar
        return RunResult(
            outputs={},
            evidence=Evidence.SIMULATED,
            model="simulado",
            cost_basis={"ficticio": True},
            veredito={
                "aprovado": aprovado,
                "nota": nota,
                "limiar": limiar,
                "motivo": ("quadro aceito" if aprovado else "boca fechada; no original está aberta")
                + " (simulado, ninguém olhou a imagem)",
                "defeitos": [] if aprovado else ["defeito de mentira para testar o laço"],
                "juiz": "simulado",
            },
        )

    def _banner(self) -> str:
        return ffmpeg.drawtext(
            "SIMULADO - sem IA", x="(w-text_w)/2", y="h-text_h-24", size=26, box="red@0.75"
        )

    def _video(self, ctx: RunContext) -> RunResult:
        out = ctx.workdir / "simulado.mp4"
        ffmpeg.filter_video(ctx.one("video"), out, f"hue=h={_hue(ctx.note)},{self._banner()}")
        seconds = ffmpeg.probe(out).duration
        price = float(ctx.entry.get("custo", {}).get("usd_por_segundo", 0.0))
        return RunResult(
            outputs={"video": out},
            evidence=Evidence.SIMULATED,
            model="simulado",
            cost_usd=round(seconds * price, 6),
            cost_basis={
                "segundos": round(seconds, 3),
                "usd_por_segundo": price,
                "ficticio": True,
                "usou_quadro_chave": "quadro" in ctx.inputs,
            },
        )

    def _keyframe(self, ctx: RunContext) -> RunResult:
        out = ctx.workdir / "quadro_simulado.png"
        ffmpeg.filter_image(ctx.one("quadro"), out, f"hue=h={_hue(ctx.note)},{self._banner()}")
        return RunResult(
            outputs={"imagem": out},
            evidence=Evidence.SIMULATED,
            model="simulado",
            cost_basis={"ficticio": True},
        )

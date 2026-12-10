"""Medidores locais com OpenCV (SPEC-004). Rodam nesta máquina, em CPU, de graça.

- `image.framing`: enquadramento das tomadas (classificadores Haar do próprio pacote).
  Roda na importação da fonte, fora do motor; quem o escolhe é o catálogo.
- `video.burned_text`: o vídeo já tem legenda queimada, e em que faixa (detector PP-OCRv3).
  Roda dentro da etapa de legenda e na estimativa (medida guardada na fonte).
- `image.face_similarity`: nota de semelhança de rosto contra o mestre (YuNet + SFace).
  Roda dentro do motor, como conferente da receita `ficha`, e devolve o veredito.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fabrica.db import Evidence
from fabrica.media import enquadramento, rosto
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult


class OpencvLocal:
    id = "opencv-local"

    def medir_enquadramento(
        self, video: Path, tomadas: list[tuple[float, float]], *, medido_por: str
    ) -> list[dict[str, Any]]:
        return enquadramento.medir(video, tomadas, medido_por=medido_por)

    def medir_legenda_existente(
        self, video: Path, transcricao: dict[str, Any] | None, *, medido_por: str
    ) -> dict[str, Any]:
        """`video.burned_text`: o vídeo já tem legenda queimada? Nunca falha: diz "não sei"."""
        from fabrica.media import texto_queimado

        return texto_queimado.medir(video, transcricao) | {"medido_por": medido_por}

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.FACE_SIMILARITY:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        try:
            comparador = rosto.comparador()
            medida = comparador.comparar(ctx.one("mestre"), ctx.one("imagem"))
        except rosto.RostoError as exc:
            raise ProviderError(str(exc)) from None
        if not medida["referencia_ok"]:
            raise ProviderError(
                f"o rosto-mestre não serve de régua ({medida['motivo']}); escolha outro mestre"
            )
        limiar = float(ctx.params.get("limiar") or ctx.entry.get("limiar") or rosto.LIMIAR_PADRAO)
        if medida["medido"]:
            aprovado = medida["nota"] >= limiar
            motivo = (
                "parecida o bastante com o mestre"
                if aprovado
                else f"reprovada pelo conferente: nota {medida['nota']:.3f} abaixo de {limiar:.3f}"
            )
        else:
            # Não medido nunca vira nota baixa: vai para os olhos do fundador.
            aprovado = False
            motivo = f"não medido ({medida['motivo']}); confira a imagem você mesmo"
        return RunResult(
            outputs={},
            evidence=Evidence.GENERATIVE,  # modelo de IA de verdade (local), como o Whisper
            model="YuNet + SFace (OpenCV Zoo)",
            model_version=comparador.versao,
            cost_usd=0.0,
            cost_basis={"plano": "CPU local", "segundos": medida["segundos"]},
            veredito={
                "aprovado": aprovado,
                "nota": medida["nota"],
                "limiar": limiar,
                "motivo": motivo,
                "medido": medida["medido"],
                "largura_rosto": medida["largura_rosto"],
            },
        )

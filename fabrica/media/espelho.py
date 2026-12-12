"""Espelhar o vídeo (o que é esquerdo vira direito), na CPU local, de graça.

Pedido do dono (11/12): "inverter o vídeo". Aplicado na ATUAÇÃO de entrada, antes de gerar: o
quadro da imagem-base e o guia de movimento saem espelhados, e o texto, o rótulo e o rosto que a
IA gera depois saem do jeito certo (nada de letra ao contrário). Muda a aparência; não muda a
situação de direitos do material (plano, seção 5.6).
"""

from __future__ import annotations

from pathlib import Path

from fabrica.media import ffmpeg


def espelhar(src: Path, dst: Path) -> Path:
    """Inverte na horizontal, mantendo o som (que é só guia da voz convertida, nunca o final)."""
    return ffmpeg.filter_video(src, dst, "hflip")

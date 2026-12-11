#!/bin/bash
# Prova 21: prepara os RECORTES na mesma máquina da geração (ComfyUI v0.48.1 já instalado pelo setup19.sh).
# Roda depois do SETUP_OK, enquanto o Wan-Animate gera: só pesos públicos (SAM 3.1 e BiRefNet_HR-matting) e
# einops/imageio. Grava OK_<parte>/FAIL_<parte> em /root/prova (a fila21.py espera por eles) e SETUP_FIM no fim.
set -u
W=/root/prova
C=/root/ComfyUI
M="$C/models"
cd "$W"
mkdir -p out log in "$M/checkpoints" "$M/background_removal" /root/hf
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
ok() { touch "$W/OK_$1"; marca "ok_$1"; }
falha() { echo "$2" > "$W/FAIL_$1"; marca "fail_$1"; }
export PIP_BREAK_SYSTEM_PACKAGES=1 HF_HUB_ENABLE_HF_TRANSFER=0
marca cam_inicio
touch "$W/NO_FVSR_PRONTO"  # sem FlashVSR: o servidor das camadas não espera
(
  python -m pip install -q -c "$W/cons.txt" einops imageio > log/pip_cam.log 2>&1
  python -c "import torch, av, einops; print('comfy', torch.__version__, 'av', av.__version__)" >> log/pip_cam.log 2>&1 \
    && ok comfy || falha comfy "$(tail -n 5 log/pip_cam.log)"
) &
(
  curl -sfL --retry 3 -o "$M/background_removal/birefnet_hr_matting.safetensors" https://huggingface.co/ZhengPeng7/BiRefNet_HR-matting/resolve/main/model.safetensors \
    && ok biref || falha biref "download"
) &
(
  hf download Comfy-Org/sam3.1 checkpoints/sam3.1_multiplex_fp16.safetensors --repo-type model --local-dir /root/hf/sam.d > log/dl_sam.log 2>&1 \
    && mv /root/hf/sam.d/checkpoints/sam3.1_multiplex_fp16.safetensors "$M/checkpoints/" && ok sam || falha sam "download"
) &
wait
marca cam_fim
echo pronto > "$W/SETUP_FIM"

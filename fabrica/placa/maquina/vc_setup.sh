#!/bin/bash
# Roda NA PLACA: instala SÓ o Seed-VC v1 (troca de voz), sem ComfyUI. Mesmo ambiente da prova 22 (P3b,
# bancada/placa/voz22/setup.sh parte "vc") e da parte VOZ=1 do setup.sh da modelar: uv, Python 3.10,
# torch 2.9.0 + torchaudio 2.9.0 (cu128), requirements do repositório sem a interface gráfica.
# O modelo de 44 kHz é baixado do HF na 1ª chamada (pesos públicos, sem HF_TOKEN).
# Grava VOZ_OK ou VOZ_FALHOU (o voz.sh espera por eles).
set -u
W=/root/prova
mkdir -p "$W/out" "$W/log" "$W/in"
cd "$W"
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
export PIP_BREAK_SYSTEM_PACKAGES=1 HF_HUB_ENABLE_HF_TRANSFER=0 UV_HTTP_TIMEOUT=180

marca voz_inicio
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv > "$W/gpu.txt" 2>&1
python3 -m pip install -q uv > log/uv.log 2>&1
git clone -q --depth 1 https://github.com/Plachtaa/seed-vc.git "$W/seedvc" > log/voz.log 2>&1 \
  && echo "seedvc $(git -C "$W/seedvc" log -1 --format='%H %cd')" >> "$W/commit.txt"
uv venv -q -p 3.10 "$W/v_vc" >> log/voz.log 2>&1
grep -vE '^(torch|torchvision|torchaudio|gradio|FreeSimpleGUI|sounddevice|funasr|modelscope|jiwer|resemblyzer|accelerate)' \
  "$W/seedvc/requirements.txt" > "$W/req_vc.txt"
timeout 900 uv pip install --python "$W/v_vc/bin/python" "torch==2.9.0" "torchvision==0.24.0" "torchaudio==2.9.0" \
  -r "$W/req_vc.txt" soundfile >> log/voz.log 2>&1
"$W/v_vc/bin/python" -c "import torch, torchaudio, librosa, munch, transformers, soundfile; print('vc', torch.__version__, torch.cuda.is_available())" >> log/voz.log 2>&1 \
  && touch "$W/VOZ_OK" || (tail -n 20 log/voz.log > "$W/VOZ_FALHOU")
marca voz_fim

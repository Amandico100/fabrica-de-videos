#!/bin/bash
# Instala o LatentSync 1.6 (ByteDance) numa máquina RunPod (imagem runpod/pytorch cu128).
# Roda dentro da máquina, em segundo plano. Cada etapa grava "etapa epoch" em /root/prova/tempos.log.
# Sem segredos: os pesos são públicos (não usa HF_TOKEN).
# Ambiente: Python 3.10.13 num venv do uv (igual ao setup_env.sh oficial), requirements.txt do repo
# sem o gradio (só serve para a interface web).
set -u
W=/root/prova
mkdir -p "$W/out"
cd "$W"
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
export PIP_BREAK_SYSTEM_PACKAGES=1
export HF_HUB_ENABLE_HF_TRANSFER=0
export DEBIAN_FRONTEND=noninteractive

marca setup_inicio
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv > "$W/gpu.txt" 2>&1
free -g > "$W/ram.txt"; df -h / >> "$W/ram.txt"; echo "nproc=$(nproc)" >> "$W/ram.txt"
nohup nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 1 > "$W/vram.log" 2>&1 &

# ffmpeg (o LatentSync chama o executável) e libGL (opencv/mediapipe), em paralelo
(
  marca apt_inicio
  apt-get update -qq > "$W/apt.log" 2>&1 && apt-get install -y -qq ffmpeg libgl1 libglib2.0-0 >> "$W/apt.log" 2>&1
  echo "apt_rc=$?" >> "$W/apt.log"
  marca apt_fim
) &
PAPT=$!

marca clone_inicio
git clone -q --depth 1 https://github.com/bytedance/LatentSync.git repo
git -C repo log -1 --format='%H %cd' > "$W/commit.txt"
marca clone_fim

# pesos (públicos) em paralelo com a instalação
(
  marca download_inicio
  python -m pip install -q "huggingface_hub[hf_xet]" > "$W/dl.log" 2>&1
  cd repo && hf download ByteDance/LatentSync-1.6 latentsync_unet.pt whisper/tiny.pt \
      --repo-type model --local-dir checkpoints >> "$W/dl.log" 2>&1
  R1=$?
  # VAE que o scripts/inference.py pede ao Hub: já deixa no cache padrão (~/.cache/huggingface)
  hf download stabilityai/sd-vae-ft-mse config.json diffusion_pytorch_model.safetensors >> "$W/dl.log" 2>&1
  echo "dl_rc=$R1 vae_rc=$?" >> "$W/dl.log"
  du -sb checkpoints >> "$W/dl.log"
  marca download_fim
) &
PDL=$!

marca pip_inicio
python -m pip install -q uv > "$W/pip.log" 2>&1
uv venv -q -p 3.10.13 /root/venv >> "$W/pip.log" 2>&1
# mediapipe 0.10.11 saiu do PyPI para Linux (só sobram wheels de 0.10.15 em diante); o LatentSync
# usa o insightface para o rosto na inferência. Resolução conferida antes com `uv pip compile`.
grep -vE '^gradio==' repo/requirements.txt | sed 's/^mediapipe==0\.10\.11$/mediapipe==0.10.15/' > "$W/req.txt"
VP=/root/venv/bin/python
# insightface 0.7.3 só tem código-fonte: compila com numpy/cython já instalados
uv pip install -q --python $VP numpy==1.26.4 cython setuptools wheel >> "$W/pip.log" 2>&1
uv pip install --python $VP -r "$W/req.txt" --index-strategy unsafe-best-match \
   --no-build-isolation-package insightface >> "$W/pip.log" 2>&1
RC=$?
if [ $RC -ne 0 ]; then  # segunda tentativa com isolamento padrão
  echo "--- tentativa 2 ---" >> "$W/pip.log"
  uv pip install --python $VP -r "$W/req.txt" --index-strategy unsafe-best-match >> "$W/pip.log" 2>&1
  RC=$?
fi
echo "pip_rc=$RC" >> "$W/pip.log"
marca pip_fim

wait $PAPT; wait $PDL
$VP - > "$W/imports.txt" 2>&1 <<'PY'
import torch, diffusers, transformers, insightface, onnxruntime, decord, mediapipe, DeepCache
print("torch", torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_name(0))
print("diffusers", diffusers.__version__, "insightface", insightface.__version__, "ort", onnxruntime.__version__,
      onnxruntime.get_available_providers())
PY
echo "imports_rc=$?" >> "$W/imports.txt"
ffmpeg -version 2>&1 | head -n 1 >> "$W/imports.txt"
marca setup_fim
echo pronto > "$W/SETUP_OK"

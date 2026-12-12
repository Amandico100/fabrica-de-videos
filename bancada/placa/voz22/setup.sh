#!/bin/bash
# Prova 22 (P3, vozes): instala tudo em paralelo numa máquina RunPod (imagem runpod/pytorch cu128).
# Cada parte grava OK_<parte> ou FAIL_<parte> em /root/prova; a fila (fila.py) roda cada trabalho assim que
# as partes de que ele precisa ficam prontas. Sem segredos: só pesos públicos (nenhum HF_TOKEN).
# Ambientes separados (uv), torch 2.9.1 do PyPI (cu128) baixado uma vez para o cache do uv:
#   v_vox  VoxCPM2 (voxcpm)          v_qwen  Qwen3-TTS (qwen-tts)       v_moss  MOSS-TTS 8B (repositório)
#   v_vc   Seed-VC v1 + resemblyzer  zonos   ZONOS3-Mini (uv sync do repositório; limite 14 min)
set -u
W=/root/prova
cd "$W"
mkdir -p out log
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
ok() { touch "$W/OK_$1"; marca "ok_$1"; }
falha() { echo "$2" > "$W/FAIL_$1"; marca "fail_$1"; }
export PIP_BREAK_SYSTEM_PACKAGES=1 HF_HUB_ENABLE_HF_TRANSFER=0 DEBIAN_FRONTEND=noninteractive UV_HTTP_TIMEOUT=180
export HF_HOME=/root/hfcache
TORCH="torch==2.9.1 torchaudio==2.9.1"
TORCH_VC="torch==2.9.0 torchvision==0.24.0 torchaudio==2.9.0"

marca setup_inicio
nohup bash -c 'while true; do echo "$(date +%s),$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits | head -n 1)"; sleep 2; done' > "$W/vram.log" 2>&1 &
python3 -m pip install -q uv "huggingface_hub[hf_xet]>=0.34" > log/uv.log 2>&1
echo "uv_rc=$?" >> log/uv.log
marca uv_fim

(
  apt-get update -qq > log/apt.log 2>&1 && apt-get install -y -qq ffmpeg libsndfile1 >> log/apt.log 2>&1
  R=$?; [ $R -eq 0 ] && ok apt || falha apt "apt rc=$R"
) &

# ---------------- clones (commit gravado)
git clone -q --depth 1 https://github.com/Plachtaa/seed-vc.git "$W/seedvc" && echo "seedvc $(git -C "$W/seedvc" log -1 --format='%H %cd')" >> "$W/commit.txt"
git clone -q --depth 1 https://github.com/OpenMOSS/MOSS-TTS.git "$W/moss" && echo "moss $(git -C "$W/moss" log -1 --format='%H %cd')" >> "$W/commit.txt"
git clone -q --depth 1 --recurse-submodules --shallow-submodules https://github.com/Zyphra/ZONOS3-Mini.git "$W/zonos" \
  && echo "zonos $(git -C "$W/zonos" log -1 --format='%H %cd')" >> "$W/commit.txt"
marca clones_fim

# ---------------- downloads (pesos públicos, para o cache do HF)
dl() {  # rótulo repo [args...]
  local rot=$1; shift
  ( marca "dl_${rot}_inicio"; hf download "$@" > "log/dl_$rot.log" 2>&1 && ok "dl_$rot" || falha "dl_$rot" "$(tail -n 3 log/dl_$rot.log)" ) &
}
dl vox openbmb/VoxCPM2
dl qwend Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign
dl qwenb Qwen/Qwen3-TTS-12Hz-1.7B-Base
dl moss OpenMOSS-Team/MOSS-TTS
dl mosstok OpenMOSS-Team/MOSS-Audio-Tokenizer
dl zonos Zyphra/ZONOS3-Mini --include 'lm/zonos3_mini/*' 'autoencoder/generator.pt' 'autoencoder/heads/full_mr/*' 'autoencoder/teacher/*' 'speaker_encoders/*' 'gguf/voices/Portuguese/*'

# ---------------- ambientes (cada um com limite de tempo)
UVP() { timeout "$1" uv pip install --python "$2" "${@:3}"; }
(
  marca vox_inicio
  uv venv -q -p 3.12 "$W/v_vox" > log/vox.log 2>&1
  UVP 900 "$W/v_vox/bin/python" $TORCH voxcpm soundfile >> log/vox.log 2>&1
  "$W/v_vox/bin/python" -c "import torch, voxcpm, soundfile; import importlib.metadata as m; print('vox', torch.__version__, m.version('voxcpm'), torch.cuda.is_available())" >> log/vox.log 2>&1 \
    && ok vox || falha vox "$(tail -n 5 log/vox.log)"
) &
(
  marca qwen_inicio
  uv venv -q -p 3.12 "$W/v_qwen" > log/qwen.log 2>&1
  UVP 900 "$W/v_qwen/bin/python" $TORCH qwen-tts soundfile >> log/qwen.log 2>&1
  "$W/v_qwen/bin/python" -c "import torch, qwen_tts, soundfile; import importlib.metadata as m; print('qwen', torch.__version__, m.version('qwen-tts'), torch.cuda.is_available())" >> log/qwen.log 2>&1 \
    && ok qwen || falha qwen "$(tail -n 5 log/qwen.log)"
) &
(
  marca moss_inicio
  uv venv -q -p 3.12 "$W/v_moss" > log/moss.log 2>&1
  UVP 900 "$W/v_moss/bin/python" --extra-index-url https://download.pytorch.org/whl/cu128 --index-strategy unsafe-best-match -e "$W/moss" soundfile >> log/moss.log 2>&1
  "$W/v_moss/bin/python" -c "import torch, transformers, soundfile; print('moss', torch.__version__, transformers.__version__, torch.cuda.is_available())" >> log/moss.log 2>&1 \
    && ok moss || falha moss "$(tail -n 5 log/moss.log)"
) &
(
  marca vc_inicio
  uv venv -q -p 3.10 "$W/v_vc" > log/vc.log 2>&1
  grep -vE '^(torch|torchvision|torchaudio|gradio|FreeSimpleGUI|sounddevice|funasr|modelscope|jiwer|resemblyzer|accelerate)' seedvc/requirements.txt > "$W/req_vc.txt"
  UVP 900 "$W/v_vc/bin/python" $TORCH_VC -r "$W/req_vc.txt" soundfile webrtcvad-wheels >> log/vc.log 2>&1 && \
  UVP 300 "$W/v_vc/bin/python" --no-deps resemblyzer >> log/vc.log 2>&1
  "$W/v_vc/bin/python" -c "import torch, torchaudio, librosa, munch, transformers, soundfile, resemblyzer; print('vc', torch.__version__, transformers.__version__, torch.cuda.is_available())" >> log/vc.log 2>&1 \
    && ok vc || falha vc "$(tail -n 5 log/vc.log)"
) &
(
  marca zonos_inicio
  if [ -d "$W/zonos" ]; then
    cd "$W/zonos" && timeout 840 uv sync --locked --package zonos3 > "$W/log/zonos.log" 2>&1
    R=$?
    timeout 120 uv run --locked --package zonos3 python -c "import torch, zonos3; print('zonos', torch.__version__, torch.cuda.is_available())" >> "$W/log/zonos.log" 2>&1 || R=9
    [ $R -eq 0 ] && ok zonos || falha zonos "rc=$R $(tail -n 5 "$W/log/zonos.log")"
  else
    falha zonos "sem clone"
  fi
) &

wait
marca setup_fim
echo pronto > "$W/SETUP_FIM"

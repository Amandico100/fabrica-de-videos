#!/bin/bash
# Roda NA PLACA: instala a voz aberta VoxCPM2 (openbmb/VoxCPM2, Apache-2.0) num ambiente próprio.
# Igual à prova 22 (bancada/placa/voz22/setup.sh, parte "vox"): uv, Python 3.12, torch 2.9.1 do PyPI (cu128),
# pacote voxcpm + soundfile; pesos públicos para o cache do HF (sem HF_TOKEN). Download em paralelo.
# Grava TTS_OK quando ambiente e pesos ficam prontos; senão TTS_FALHOU com o fim do registro.
set -u
W=/root/prova
mkdir -p "$W/out" "$W/log" "$W/in"
cd "$W"
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
export PIP_BREAK_SYSTEM_PACKAGES=1 HF_HUB_ENABLE_HF_TRANSFER=0 DEBIAN_FRONTEND=noninteractive UV_HTTP_TIMEOUT=180
export HF_HOME=/root/hfcache

marca tts_setup_inicio
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv > "$W/gpu.txt" 2>&1
python3 -m pip install -q uv "huggingface_hub[hf_xet]>=0.34" > log/tts_uv.log 2>&1

( hf download openbmb/VoxCPM2 > log/tts_dl.log 2>&1 && touch "$W/TTS_DL_OK" || touch "$W/TTS_DL_FALHOU" ) &
DL=$!

uv venv -q -p 3.12 "$W/v_vox" > log/tts_env.log 2>&1
timeout 900 uv pip install --python "$W/v_vox/bin/python" "torch==2.9.1" "torchaudio==2.9.1" voxcpm soundfile numpy >> log/tts_env.log 2>&1
"$W/v_vox/bin/python" -c "import torch, voxcpm, soundfile; import importlib.metadata as m; print('vox', torch.__version__, m.version('voxcpm'), torch.cuda.is_available())" >> log/tts_env.log 2>&1
ENV_RC=$?
echo "voxcpm $("$W/v_vox/bin/python" -c "import importlib.metadata as m; print(m.version('voxcpm'))" 2>/dev/null)" >> "$W/commit.txt"
wait $DL
marca tts_setup_fim
if [ $ENV_RC -eq 0 ] && [ -f "$W/TTS_DL_OK" ]; then
  touch "$W/TTS_OK"
else
  { echo "env_rc=$ENV_RC"; tail -n 15 log/tts_env.log; tail -n 5 log/tts_dl.log; } > "$W/TTS_FALHOU"
fi

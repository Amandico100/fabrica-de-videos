#!/bin/bash
# Prova 23 (P4, fala nova): ComfyUI v0.48.1 + ComfyUI-WanVideoWrapper (commit fixo) + nós da fábrica, e os pesos
# públicos do InfiniteTalk sobre o Wan 2.1 I2V 14B 480p (fp8). Sem HF_TOKEN. Marca OK_<parte>/FAIL_<parte>.
set -u
W=/root/prova
C=/root/ComfyUI
cd "$W"
mkdir -p out log
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
ok() { touch "$W/OK_$1"; marca "ok_$1"; }
falha() { echo "$2" > "$W/FAIL_$1"; marca "fail_$1"; }
export PIP_BREAK_SYSTEM_PACKAGES=1 HF_HUB_ENABLE_HF_TRANSFER=0 DEBIAN_FRONTEND=noninteractive HF_HOME=/root/hfcache
WVW_COMMIT=a7439db30bed0c5b5fa437d77ae8a7bb220dfd00

marca setup_inicio
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv > "$W/gpu.txt" 2>&1
nohup bash -c 'while true; do echo "$(date +%s),$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits | head -n 1)"; sleep 2; done' > "$W/vram.log" 2>&1 &
python -m pip install -q "huggingface_hub[hf_xet]>=0.34" > log/hf.log 2>&1

(
  apt-get update -qq > log/apt.log 2>&1 && apt-get install -y -qq ffmpeg >> log/apt.log 2>&1
  R=$?; [ $R -eq 0 ] && ok apt || falha apt "apt rc=$R"
) &

git clone -q --depth 1 --branch v0.48.1 https://github.com/comfyanonymous/ComfyUI.git "$C" > log/clone.log 2>&1
git clone -q https://github.com/kijai/ComfyUI-WanVideoWrapper.git "$C/custom_nodes/ComfyUI-WanVideoWrapper" >> log/clone.log 2>&1 \
  && git -C "$C/custom_nodes/ComfyUI-WanVideoWrapper" checkout -q "$WVW_COMMIT" >> log/clone.log 2>&1
mkdir -p "$C/custom_nodes/fabrica_nodes"
cp "$W/fabrica_nodes23.py" "$C/custom_nodes/fabrica_nodes/__init__.py"
echo "comfyui $(git -C "$C" log -1 --format='%H %cd')" >> "$W/commit.txt"
echo "wanvideowrapper $(git -C "$C/custom_nodes/ComfyUI-WanVideoWrapper" log -1 --format='%H %cd')" >> "$W/commit.txt"
marca clones_fim

M="$C/models"
mkdir -p "$M/diffusion_models/WanVideo/InfiniteTalk" "$M/text_encoders" "$M/clip_vision" "$M/vae" "$M/loras/WanVideo" /root/hf
baixa() {  # rótulo repo arquivo destino
  local rot=$1
  marca "dl_inicio_$rot"
  hf download "$2" "$3" --repo-type model --local-dir "/root/hf/$rot" > "log/dl_$rot.log" 2>&1
  local rc=$?
  mv "/root/hf/$rot/$3" "$4/" 2>> "log/dl_$rot.log" || rc=7
  echo "dl_rc=$rc $rot $(du -b "$4/$(basename "$3")" 2>/dev/null | cut -f1)" >> "$W/dl.log"
  [ $rc -eq 0 ] && ok "dl_$rot" || falha "dl_$rot" "rc=$rc"
}
baixa wan Kijai/WanVideo_comfy Wan2_1-I2V-14B-480P_fp8_e4m3fn.safetensors "$M/diffusion_models/WanVideo" &
baixa it Kijai/WanVideo_comfy InfiniteTalk/Wan2_1-InfiniTetalk-Single_fp16.safetensors "$M/diffusion_models/WanVideo/InfiniteTalk" &
baixa t5 Kijai/WanVideo_comfy umt5-xxl-enc-bf16.safetensors "$M/text_encoders" &
baixa vae Kijai/WanVideo_comfy Wan2_1_VAE_bf16.safetensors "$M/vae" &
baixa lora Kijai/WanVideo_comfy Lightx2v/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors "$M/loras/WanVideo" &
baixa clip Comfy-Org/Wan_2.1_ComfyUI_repackaged split_files/clip_vision/clip_vision_h.safetensors "$M/clip_vision" &
( hf download TencentGameMate/chinese-wav2vec2-base --exclude "*.pt" --local-dir "$M/transformers/TencentGameMate/chinese-wav2vec2-base" > log/dl_w2v.log 2>&1 \
  && ok dl_w2v || falha dl_w2v "w2v" ) &
# Whisper large-v3 (CPU) para as transcrições da prova 22 e da fala nova: ambiente próprio, não mexe no do ComfyUI
(
  python -m pip install -q uv > log/whisper.log 2>&1 && uv venv -q -p 3.12 "$W/v_w" >> log/whisper.log 2>&1 \
    && timeout 600 uv pip install --python "$W/v_w/bin/python" faster-whisper >> log/whisper.log 2>&1 \
    && HF_HOME=/root/hfcache hf download Systran/faster-whisper-large-v3 >> log/whisper.log 2>&1 \
    && ok whisper || falha whisper "$(tail -n 3 log/whisper.log)"
) &

marca pip_inicio
python - > "$W/cons.txt" <<'PY'
import importlib.metadata as m
for p in ("torch", "torchvision", "torchaudio", "triton"):
    try:
        print(f"{p}=={m.version(p)}")
    except m.PackageNotFoundError:
        pass
PY
grep -vE '^(torch|torchvision|torchaudio)\s*$' "$C/requirements.txt" > "$W/req.txt"
grep -vE '^(torch|torchvision|torchaudio)' "$C/custom_nodes/ComfyUI-WanVideoWrapper/requirements.txt" > "$W/req_wvw.txt"
python -m pip install -c "$W/cons.txt" -r "$W/req.txt" -r "$W/req_wvw.txt" pyloudnorm soundfile av > log/pip.log 2>&1
RC=$?
if [ $RC -ne 0 ]; then
  echo "pip falhou ($RC); de novo sem comfy-kitchen/comfy-aimdo" >> log/pip.log
  grep -vE '^(comfy-kitchen|comfy-aimdo)' "$W/req.txt" > "$W/req2.txt"
  python -m pip install -c "$W/cons.txt" -r "$W/req2.txt" -r "$W/req_wvw.txt" pyloudnorm soundfile av >> log/pip.log 2>&1
  RC=$?
fi
echo "pip_rc=$RC" >> log/pip.log
[ $RC -eq 0 ] && ok pip || falha pip "pip rc=$RC"
marca pip_fim

wait
marca setup_fim
ls -laR "$M" > log/modelos.txt 2>&1
echo pronto > "$W/SETUP_FIM"

#!/bin/bash
# Roda NA PLACA (motor da fábrica): instala o InfiniteTalk (fala nova e apresentador do zero).
# Copiado de bancada/placa/fala23/setup.sh (prova 23, que passou) + o remendo do transformers 5.
#
# ComfyUI v0.48.1 + ComfyUI-WanVideoWrapper (commit fixo) + pesos públicos do InfiniteTalk sobre o
# Wan 2.1 I2V 14B 480p (fp8) + LoRA lightx2v + wav2vec2 chinês. Sem HF_TOKEN.
# Avisos (arquivos em /root/prova): FALA_OK quando o ComfyUI pode subir com o InfiniteTalk;
# FALA_FALHOU (com o motivo) se algo não instalou.
#
# SOZINHO=1  sessão só de fala: instala também o ComfyUI e os nós da fábrica (sem o setup.sh).
# SOZINHO=0  dentro da `modelar`: espera o setup.sh terminar (SETUP_OK) e só acrescenta.
set -u
W=/root/prova
C=/root/ComfyUI
mkdir -p "$W/out" "$W/log"
cd "$W"
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
falhou() { echo "$1" > "$W/FALA_FALHOU"; marca fala_falhou; exit 1; }
export PIP_BREAK_SYSTEM_PACKAGES=1 HF_HUB_ENABLE_HF_TRANSFER=0 DEBIAN_FRONTEND=noninteractive HF_HOME=/root/hfcache
SOZINHO="${SOZINHO:-0}"
WVW_COMMIT=a7439db30bed0c5b5fa437d77ae8a7bb220dfd00  # o da prova 23
TRANSFORMERS=5.27.1  # a versão com que a prova 23 rodou (com o remendo abaixo)

marca fala_inicio
if [ "$SOZINHO" = "1" ]; then
  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv > "$W/gpu.txt" 2>&1
  (nohup nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 1 > "$W/vram.log" 2>&1 &)
  (apt-get update -qq > log/apt.log 2>&1 && apt-get install -y -qq ffmpeg >> log/apt.log 2>&1) &
  git clone -q --depth 1 --branch v0.48.1 https://github.com/comfyanonymous/ComfyUI.git "$C" > log/clone.log 2>&1 \
    || falhou "o ComfyUI não baixou (log/clone.log)"
  mkdir -p "$C/custom_nodes/fabrica_nodes"
  cp "$W/fabrica_nodes.py" "$C/custom_nodes/fabrica_nodes/__init__.py"
  git -C "$C" log -1 --format='comfyui %H %cd' >> "$W/commit.txt"
  python -m pip install -q "huggingface_hub[hf_xet]>=0.34" > log/hf.log 2>&1
else
  # dentro da modelar: o setup.sh instala o ComfyUI e o pip dele; aqui só depois dele
  for i in $(seq 1 180); do [ -f "$W/SETUP_OK" ] && break; sleep 5; done
  [ -f "$W/SETUP_OK" ] || falhou "o setup.sh não terminou em 15 min"
fi

git clone -q https://github.com/kijai/ComfyUI-WanVideoWrapper.git "$C/custom_nodes/ComfyUI-WanVideoWrapper" > log/clone_wvw.log 2>&1 \
  && git -C "$C/custom_nodes/ComfyUI-WanVideoWrapper" checkout -q "$WVW_COMMIT" >> log/clone_wvw.log 2>&1 \
  || falhou "o ComfyUI-WanVideoWrapper não baixou (log/clone_wvw.log)"
echo "wanvideowrapper $(git -C "$C/custom_nodes/ComfyUI-WanVideoWrapper" log -1 --format='%H %cd')" >> "$W/commit.txt"
mkdir -p "$C/custom_nodes/fabrica_nodes_fala"
cp "$W/fabrica_nodes_fala.py" "$C/custom_nodes/fabrica_nodes_fala/__init__.py"
marca fala_clones_fim

M="$C/models"
mkdir -p "$M/diffusion_models/WanVideo/InfiniteTalk" "$M/text_encoders" "$M/clip_vision" "$M/vae" "$M/loras/WanVideo" /root/hf
baixa() {  # rótulo repo arquivo destino
  local rot=$1
  marca "dl_inicio_fala_$rot"
  hf download "$2" "$3" --repo-type model --local-dir "/root/hf/fala_$rot" > "log/dl_fala_$rot.log" 2>&1
  local rc=$?
  mv "/root/hf/fala_$rot/$3" "$4/" 2>> "log/dl_fala_$rot.log" || rc=7
  echo "dl_rc=$rc fala_$rot $(du -b "$4/$(basename "$3")" 2>/dev/null | cut -f1)" >> "$W/dl.log"
  [ $rc -eq 0 ] && touch "$W/OK_fala_$rot" || echo "rc=$rc" > "$W/FAIL_fala_$rot"
}
PIDS=""
baixa wan Kijai/WanVideo_comfy Wan2_1-I2V-14B-480P_fp8_e4m3fn.safetensors "$M/diffusion_models/WanVideo" & PIDS="$PIDS $!"
baixa it Kijai/WanVideo_comfy InfiniteTalk/Wan2_1-InfiniTetalk-Single_fp16.safetensors "$M/diffusion_models/WanVideo/InfiniteTalk" & PIDS="$PIDS $!"
baixa t5 Kijai/WanVideo_comfy umt5-xxl-enc-bf16.safetensors "$M/text_encoders" & PIDS="$PIDS $!"
baixa vae Kijai/WanVideo_comfy Wan2_1_VAE_bf16.safetensors "$M/vae" & PIDS="$PIDS $!"
baixa lora Kijai/WanVideo_comfy Lightx2v/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors "$M/loras/WanVideo" & PIDS="$PIDS $!"
if [ ! -f "$M/clip_vision/clip_vision_h.safetensors" ]; then
  if [ "$(stat -c %s "$W/clip_vision_h.safetensors" 2>/dev/null)" = "1264219396" ]; then
    mv "$W/clip_vision_h.safetensors" "$M/clip_vision/" && touch "$W/OK_fala_clip"  # do teste de saúde
  else
    baixa clip Comfy-Org/Wan_2.1_ComfyUI_repackaged split_files/clip_vision/clip_vision_h.safetensors "$M/clip_vision" & PIDS="$PIDS $!"
  fi
else
  touch "$W/OK_fala_clip"
fi
( hf download TencentGameMate/chinese-wav2vec2-base --exclude "*.pt" --local-dir "$M/transformers/TencentGameMate/chinese-wav2vec2-base" > log/dl_fala_w2v.log 2>&1 \
  && touch "$W/OK_fala_w2v" || echo "w2v" > "$W/FAIL_fala_w2v" ) & PIDS="$PIDS $!"

marca fala_pip_inicio
python - > "$W/cons_fala.txt" <<'PY'
import importlib.metadata as m
for p in ("torch", "torchvision", "torchaudio", "triton"):
    try:
        print(f"{p}=={m.version(p)}")
    except m.PackageNotFoundError:
        pass
PY
grep -vE '^(torch|torchvision|torchaudio)' "$C/custom_nodes/ComfyUI-WanVideoWrapper/requirements.txt" > "$W/req_wvw.txt"
if [ "$SOZINHO" = "1" ]; then
  grep -vE '^(torch|torchvision|torchaudio)\s*$' "$C/requirements.txt" > "$W/req.txt"
  python -m pip install -c "$W/cons_fala.txt" -r "$W/req.txt" -r "$W/req_wvw.txt" pyloudnorm soundfile av > log/pip_fala.log 2>&1
  RC=$?
  if [ $RC -ne 0 ]; then
    echo "pip falhou ($RC); de novo sem comfy-kitchen/comfy-aimdo" >> log/pip_fala.log
    grep -vE '^(comfy-kitchen|comfy-aimdo)' "$W/req.txt" > "$W/req2.txt"
    python -m pip install -c "$W/cons_fala.txt" -r "$W/req2.txt" -r "$W/req_wvw.txt" pyloudnorm soundfile av >> log/pip_fala.log 2>&1
    RC=$?
  fi
else
  python -m pip install -c "$W/cons_fala.txt" -r "$W/req_wvw.txt" pyloudnorm soundfile av > log/pip_fala.log 2>&1
  RC=$?
fi
echo "pip_rc=$RC" >> log/pip_fala.log
[ $RC -eq 0 ] || falhou "o pip do InfiniteTalk falhou (log/pip_fala.log)"
# A versão do transformers da prova 23 (a 1ª tentativa da prova com 4.57.3 também falhou).
python -m pip install -q -c "$W/cons_fala.txt" "transformers==$TRANSFORMERS" > log/tf_fala.log 2>&1
echo "tf_rc=$? $(python -c 'import transformers;print(transformers.__version__)' 2>&1)" >> log/tf_fala.log
# Remendo de compatibilidade (transformers 5 não devolve hidden_states do wav2vec2): o mesmo da prova 23.
python "$W/patch_w2v.py" >> log/tf_fala.log 2>&1 || falhou "o remendo do wav2vec2 não aplicou (log/tf_fala.log)"
marca fala_pip_fim

for p in $PIDS; do wait "$p"; done
for r in wan it t5 vae lora clip w2v; do
  [ -f "$W/OK_fala_$r" ] || falhou "o peso $r do InfiniteTalk não baixou (log/dl_fala_$r.log)"
done
ls -laR "$M" > log/modelos_fala.txt 2>&1
marca fala_fim
echo pronto > "$W/FALA_OK"

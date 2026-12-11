#!/bin/bash
# Prova 19 (camadas) + extra de voz: instala tudo em paralelo numa máquina RunPod (imagem runpod/pytorch cu128).
# Cada parte grava OK_<parte> ou FAIL_<parte> em /root/prova; a fila (fila.py) roda cada tarefa assim que as partes
# de que ela precisa ficam prontas. Só pesos públicos, sem segredos.
#   comfy   ComfyUI v0.48.1 + requisitos (SAM 3.1, BiRefNet e Wan 2.2 são nós nativos)
#   sam     sam3.1_multiplex_fp16 (Comfy-Org/sam3.1)            biref  BiRefNet_HR-matting (veio no teste de saúde)
#   wan     Wan 2.2 I2V 14B alto+baixo fp8 + LoRAs lightx2v 4 passos + umt5 + VAE 2.1
#   fvsr    nó smthemex/ComfyUI_FlashVSR (commit fixo) + pesos FlashVSR v1.1 + posi_prompt.pth
#   rvm     Robust Video Matting (código do GitHub + resnet50)   vc  Seed-VC v1 (ambiente próprio, Python 3.10)
set -u
W=/root/prova
C=/root/ComfyUI
cd "$W"
mkdir -p out log in
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
ok() { touch "$W/OK_$1"; marca "ok_$1"; }
falha() { echo "$2" > "$W/FAIL_$1"; marca "fail_$1"; }
export PIP_BREAK_SYSTEM_PACKAGES=1 HF_HUB_ENABLE_HF_TRANSFER=0 DEBIAN_FRONTEND=noninteractive UV_HTTP_TIMEOUT=180

marca setup_inicio
nohup bash -c 'while true; do echo "$(date +%s),$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits | head -n 1)"; sleep 1; done' > "$W/vram.log" 2>&1 &
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv > "$W/gpu.txt" 2>&1
free -g > "$W/ram.txt"; df -h / >> "$W/ram.txt"; echo "nproc=$(nproc)" >> "$W/ram.txt"
python3 -m pip install -q uv setuptools "huggingface_hub[hf_xet]>=0.34" > log/uv.log 2>&1
echo "uv_rc=$?" >> log/uv.log
marca uv_fim

git clone -q --depth 1 --branch v0.48.1 https://github.com/comfyanonymous/ComfyUI.git "$C" > log/clone.log 2>&1
git -C "$C" log -1 --format='comfyui %H %cd' >> "$W/commit.txt"
mkdir -p "$C/custom_nodes/fabrica_nodes"
cp "$W/fabrica_nodes.py" "$C/custom_nodes/fabrica_nodes/__init__.py"
M="$C/models"
mkdir -p "$M/diffusion_models" "$M/text_encoders" "$M/vae" "$M/loras" "$M/checkpoints" "$M/background_removal" "$M/FlashVSR" /root/hf
marca clone_fim

baixa() {  # repo arquivo destino -> rc
  local rot; rot=$(basename "$2")
  marca "dl_inicio_$rot"
  hf download "$1" "$2" --repo-type model --local-dir "/root/hf/$rot.d" > "log/dl_$rot.log" 2>&1
  local rc=$?
  mv "/root/hf/$rot.d/$2" "$3/" 2>> "log/dl_$rot.log" || rc=9
  echo "dl_rc=$rc $rot $(stat -c %s "$3/$rot" 2>/dev/null)" >> log/dl.log
  marca "dl_fim_$rot"
  return $rc
}

# ---------------- ComfyUI (requisitos com o torch da imagem travado)
(
  marca pip_inicio
  python3 - > "$W/cons.txt" <<'PY'
import importlib.metadata as m
for p in ("torch", "torchvision", "torchaudio", "triton"):
    try:
        print(f"{p}=={m.version(p)}")
    except m.PackageNotFoundError:
        pass
PY
  grep -vE '^(torch|torchvision|torchaudio)\s*$' "$C/requirements.txt" > "$W/req.txt"
  python3 -m pip install -c "$W/cons.txt" -r "$W/req.txt" einops imageio > log/pip.log 2>&1
  RC=$?
  if [ $RC -ne 0 ]; then
    grep -vE '^(comfy-kitchen|comfy-aimdo)' "$W/req.txt" > "$W/req2.txt"
    python3 -m pip install -c "$W/cons.txt" -r "$W/req2.txt" einops imageio >> log/pip.log 2>&1
    RC=$?
  fi
  echo "pip_rc=$RC" >> log/pip.log
  python3 -c "import torch, av, einops; print('comfy', torch.__version__, torch.version.cuda, torch.cuda.is_available(), 'av', av.__version__)" >> log/pip.log 2>&1 \
    && ok comfy || falha comfy "$(tail -n 5 log/pip.log)"
) &

# ---------------- pesos pequenos primeiro (recortes), depois os grandes
(
  if [ "$(stat -c %s "$W/birefnet_hr_matting.safetensors" 2>/dev/null)" = "444473596" ]; then
    mv "$W/birefnet_hr_matting.safetensors" "$M/background_removal/" && ok biref
  else
    curl -sfL --retry 3 -o "$M/background_removal/birefnet_hr_matting.safetensors" https://huggingface.co/ZhengPeng7/BiRefNet_HR-matting/resolve/main/model.safetensors \
      && ok biref || falha biref "download"
  fi
) &
( baixa Comfy-Org/sam3.1 checkpoints/sam3.1_multiplex_fp16.safetensors "$M/checkpoints" && ok sam || falha sam "download" ) &
(
  marca rvm_inicio
  git clone -q --depth 1 https://github.com/PeterL1n/RobustVideoMatting.git "$W/rvm" && echo "rvm $(git -C "$W/rvm" log -1 --format='%H %cd')" >> "$W/commit.txt" \
    && curl -sfL --retry 3 -o "$W/rvm_resnet50.pth" https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_resnet50.pth \
    && ok rvm || falha rvm "clone/download"
) &
(
  marca fvsr_inicio
  R=0
  git clone -q https://github.com/smthemex/ComfyUI_FlashVSR.git "$C/custom_nodes/ComfyUI_FlashVSR" && git -C "$C/custom_nodes/ComfyUI_FlashVSR" checkout -q 5e3a207 \
    && echo "flashvsr_node $(git -C "$C/custom_nodes/ComfyUI_FlashVSR" log -1 --format='%H %cd')" >> "$W/commit.txt" || R=1
  touch "$W/NO_FVSR_PRONTO"  # o ComfyUI só sobe depois disto (o nó precisa estar na pasta antes)
  for f in diffusion_pytorch_model_streaming_dmd.safetensors LQ_proj_in.ckpt TCDecoder.ckpt; do
    hf download JunhaoZhuang/FlashVSR-v1.1 "$f" --local-dir "$M/FlashVSR" >> log/dl_fvsr.log 2>&1 || R=2
  done
  curl -sfL --retry 3 -o "$M/FlashVSR/posi_prompt.pth" https://github.com/OpenImagingLab/FlashVSR/raw/main/examples/WanVSR/prompt_tensor/posi_prompt.pth || R=3
  ls -la "$M/FlashVSR" >> log/dl_fvsr.log
  echo "fvsr_rc=$R" >> log/dl_fvsr.log
  [ $R -eq 0 ] && ok fvsr || falha fvsr "rc=$R"
) &
(
  marca vc_inicio
  R=0
  git clone -q --depth 1 https://github.com/Plachtaa/seed-vc.git "$W/seedvc" && echo "seedvc $(git -C "$W/seedvc" log -1 --format='%H %cd')" >> "$W/commit.txt" || R=1
  uv venv -q -p 3.10 "$W/v_vc" > log/vc.log 2>&1
  grep -vE '^(torch|torchvision|torchaudio|gradio|FreeSimpleGUI|sounddevice|funasr|modelscope|jiwer|resemblyzer|accelerate)' "$W/seedvc/requirements.txt" > "$W/req_vc.txt"
  timeout 600 uv pip install --python "$W/v_vc/bin/python" torch==2.9.0 torchvision==0.24.0 torchaudio==2.9.0 -r "$W/req_vc.txt" soundfile webrtcvad-wheels setuptools >> log/vc.log 2>&1 && \
  timeout 300 uv pip install --python "$W/v_vc/bin/python" --no-deps resemblyzer >> log/vc.log 2>&1 || R=2
  "$W/v_vc/bin/python" -c "import torch, torchaudio, librosa, dac, munch, transformers, soundfile, resemblyzer; print('vc', torch.__version__, transformers.__version__, torch.cuda.is_available())" >> log/vc.log 2>&1 || R=3
  [ $R -eq 0 ] && ok vc || falha vc "rc=$R $(tail -n 5 log/vc.log)"
) &
(
  marca wan_inicio
  R=0
  baixa Comfy-Org/Wan_2.1_ComfyUI_repackaged split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors "$M/text_encoders" || R=1 &
  baixa Comfy-Org/Wan-2.2 split_files/vae/wan_2.1_vae.safetensors "$M/vae" || R=1 &
  baixa Comfy-Org/Wan-2.2 split_files/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors "$M/loras" &
  baixa Comfy-Org/Wan-2.2 split_files/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors "$M/loras" &
  baixa Comfy-Org/Wan-2.2 split_files/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors "$M/diffusion_models" &
  baixa Comfy-Org/Wan-2.2 split_files/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors "$M/diffusion_models" &
  wait
  for f in text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors vae/wan_2.1_vae.safetensors loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors \
           loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors \
           diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors; do
    [ -s "$M/$f" ] || R=2
  done
  [ $R -eq 0 ] && ok wan || falha wan "rc=$R"
) &

wait
ls -la "$M"/*/ >> log/dl.log 2>&1
marca setup_fim
echo pronto > "$W/SETUP_FIM"

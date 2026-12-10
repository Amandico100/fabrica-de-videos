#!/bin/bash
# Prova 18-A: instala ComfyUI v0.48.1 + Wan-Animate-2 destilado (int8). Depois do SETUP_OK, em segundo plano:
# SCAIL-2 int8 + LoRA DPO + LoRA lightx2v rank64 + SAM 3.1 (aviso SCAIL_OK) e o Wan-Animate-2 BASE int8 (aviso BASE_OK).
# Pesos públicos; sem HF_TOKEN.
# O clip_vision_h já veio no teste de saúde (saude.sh) e é reaproveitado se o tamanho bater.
set -u
W=/root/prova
C=/root/ComfyUI
mkdir -p "$W/out"
cd "$W"
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
export PIP_BREAK_SYSTEM_PACKAGES=1

marca setup_inicio
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv > "$W/gpu.txt" 2>&1
free -g > "$W/ram.txt"; df -h / >> "$W/ram.txt"; echo "nproc=$(nproc)" >> "$W/ram.txt"
(nohup nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 1 > "$W/vram.log" 2>&1 &)

marca clone_inicio
git clone -q --depth 1 --branch v0.48.1 https://github.com/comfyanonymous/ComfyUI.git "$C" > "$W/clone.log" 2>&1
mkdir -p "$C/custom_nodes/fabrica_nodes"
cp "$W/fabrica_nodes.py" "$C/custom_nodes/fabrica_nodes/__init__.py"
git -C "$C" log -1 --format='comfyui %H %cd' > "$W/commit.txt"
marca clone_fim

python -m pip install -q "huggingface_hub[hf_xet]" > "$W/dl.log" 2>&1
M="$C/models"
mkdir -p "$M/diffusion_models" "$M/text_encoders" "$M/clip_vision" "$M/vae" "$M/loras" "$M/checkpoints" /root/hf
if [ "$(stat -c %s "$W/clip_vision_h.safetensors" 2>/dev/null)" = "1264219396" ]; then
  mv "$W/clip_vision_h.safetensors" "$M/clip_vision/" && echo "dl_rc=0 clip_vision_h.safetensors (do teste de saúde)" >> "$W/dl.log"
else
  NEED_CLIP=1
fi
baixa() {  # repo arquivo destino
  local rot; rot=$(basename "$2")
  marca "dl_inicio_$rot"
  hf download "$1" "$2" --repo-type model --local-dir "/root/hf/$rot.d" > "$W/dl_$rot.log" 2>&1
  local rc=$?
  mv "/root/hf/$rot.d/$2" "$3/" 2>> "$W/dl_$rot.log"
  echo "dl_rc=$rc $rot $(stat -c %s "$3/$rot" 2>/dev/null)" >> "$W/dl.log"
  marca "dl_fim_$rot"
}
marca download_inicio
baixa Comfy-Org/Wan-Animate-2 diffusion_models/wan_animate_2_distill_int8_convrot.safetensors "$M/diffusion_models" &
baixa Comfy-Org/Wan_2.1_ComfyUI_repackaged split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors "$M/text_encoders" &
baixa Comfy-Org/Wan_2.2_ComfyUI_Repackaged split_files/vae/wan_2.1_vae.safetensors "$M/vae" &
if [ "${NEED_CLIP:-0}" = "1" ]; then
  baixa Comfy-Org/Wan_2.1_ComfyUI_repackaged split_files/clip_vision/clip_vision_h.safetensors "$M/clip_vision" &
fi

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
python -m pip install -c "$W/cons.txt" -r "$W/req.txt" > "$W/pip.log" 2>&1
RC=$?
if [ $RC -ne 0 ]; then
  echo "pip falhou ($RC); tentando sem comfy-kitchen/comfy-aimdo" >> "$W/pip.log"
  grep -vE '^(comfy-kitchen|comfy-aimdo)' "$W/req.txt" > "$W/req2.txt"
  python -m pip install -c "$W/cons.txt" -r "$W/req2.txt" >> "$W/pip.log" 2>&1
  RC=$?
fi
echo "pip_rc=$RC" >> "$W/pip.log"
marca pip_fim

wait
marca download_fim
touch "$W/V2_PESO_OK"
ls -la "$M"/*/ >> "$W/dl.log" 2>&1
python - > "$W/imports.txt" 2>&1 <<'PY'
import torch, av
print("torch", torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_name(0), "av", av.__version__)
PY
echo "imports_rc=$?" >> "$W/imports.txt"
marca setup_fim
echo pronto > "$W/SETUP_OK"

# ---- segundo plano: SCAIL-2 (+ SAM 3.1) e depois o Wan-Animate-2 BASE
(
  marca scail_inicio
  baixa Comfy-Org/SCAIL-2 diffusion_models/wan2.1_14B_SCAIL_2_int8_convrot.safetensors "$M/diffusion_models" &
  baixa Comfy-Org/SCAIL-2 loras/wan2.1_SCAIL_2_DPO_lora_bf16.safetensors "$M/loras" &
  baixa Comfy-Org/Wan-Animate-2 loras/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors "$M/loras" &
  baixa Comfy-Org/sam3.1 checkpoints/sam3.1_multiplex_fp16.safetensors "$M/checkpoints" &
  wait
  if [ -s "$M/diffusion_models/wan2.1_14B_SCAIL_2_int8_convrot.safetensors" ] && [ -s "$M/loras/wan2.1_SCAIL_2_DPO_lora_bf16.safetensors" ] \
     && [ -s "$M/loras/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors" ] && [ -s "$M/checkpoints/sam3.1_multiplex_fp16.safetensors" ]; then
    touch "$W/SCAIL_OK"
  else
    touch "$W/SCAIL_OK.falhou"
  fi
  marca scail_fim
  baixa Comfy-Org/Wan-Animate-2 diffusion_models/wan_animate_2_int8_convrot.safetensors "$M/diffusion_models"
  if [ -s "$M/diffusion_models/wan_animate_2_int8_convrot.safetensors" ]; then touch "$W/BASE_OK"; else touch "$W/BASE_OK.falhou"; fi
  marca base_fim
) > "$W/fundo_dl.log" 2>&1

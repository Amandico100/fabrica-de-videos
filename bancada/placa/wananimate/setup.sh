#!/bin/bash
# Instala ComfyUI v0.48.1 + pré-processo do Wan Animate (kijai) + pesos do Wan2.2-Animate-14B (fp8 v2)
# numa máquina RunPod (imagem runpod/pytorch cu128, Python 3.12, torch 2.9.1 já instalado).
# Roda dentro da máquina, em segundo plano. Cada etapa grava "etapa epoch" em /root/prova/tempos.log.
# Sem segredos: todos os pesos são públicos (não usa HF_TOKEN).
set -u
W=/root/prova
C=/root/ComfyUI
mkdir -p "$W/out"
cd "$W"
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
export PIP_BREAK_SYSTEM_PACKAGES=1
export DEBIAN_FRONTEND=noninteractive

marca setup_inicio
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv > "$W/gpu.txt" 2>&1
free -g > "$W/ram.txt"; df -h / >> "$W/ram.txt"; echo "nproc=$(nproc)" >> "$W/ram.txt"
# em subshell: não pode virar filho deste script, senão o `wait` lá embaixo nunca termina
(nohup nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 1 > "$W/vram.log" 2>&1 &)

marca clone_inicio
git clone -q --depth 1 --branch v0.48.1 https://github.com/comfyanonymous/ComfyUI.git "$C" > "$W/clone.log" 2>&1
git clone -q --depth 1 https://github.com/kijai/ComfyUI-WanAnimatePreprocess.git "$C/custom_nodes/ComfyUI-WanAnimatePreprocess" >> "$W/clone.log" 2>&1
mkdir -p "$C/custom_nodes/fabrica_nodes"
cp "$W/fabrica_nodes.py" "$C/custom_nodes/fabrica_nodes/__init__.py"
{ git -C "$C" log -1 --format='comfyui %H %cd'; git -C "$C/custom_nodes/ComfyUI-WanAnimatePreprocess" log -1 --format='preprocess %H %cd'; } > "$W/commit.txt"
marca clone_fim

# pesos (públicos) em paralelo com o pip; um processo por arquivo; depois move para a pasta do ComfyUI
python -m pip install -q "huggingface_hub[hf_xet]" > "$W/dl.log" 2>&1
M="$C/models"
mkdir -p "$M/diffusion_models" "$M/text_encoders" "$M/clip_vision" "$M/vae" "$M/loras" "$M/detection" /root/hf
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
baixa Kijai/WanVideo_comfy_fp8_scaled Wan22Animate/Wan2_2-Animate-14B_fp8_scaled_e4m3fn_KJ_v2.safetensors "$M/diffusion_models" &
baixa Comfy-Org/Wan_2.1_ComfyUI_repackaged split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors "$M/text_encoders" &
baixa Comfy-Org/Wan_2.1_ComfyUI_repackaged split_files/clip_vision/clip_vision_h.safetensors "$M/clip_vision" &
baixa Comfy-Org/Wan_2.2_ComfyUI_Repackaged split_files/vae/wan_2.1_vae.safetensors "$M/vae" &
baixa Kijai/WanVideo_comfy Lightx2v/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors "$M/loras" &
baixa Wan-AI/Wan2.2-Animate-14B process_checkpoint/det/yolov10m.onnx "$M/detection" &
baixa Kijai/vitpose_comfy onnx/vitpose_h_wholebody_model.onnx "$M/detection" &
baixa Kijai/vitpose_comfy onnx/vitpose_h_wholebody_data.bin "$M/detection" &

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
python -m pip install -c "$W/cons.txt" -r "$W/req.txt" matplotlib onnx "onnxruntime-gpu==1.26.0" \
   opencv-python-headless > "$W/pip.log" 2>&1
RC=$?
if [ $RC -ne 0 ]; then
  # segunda tentativa sem os pacotes opcionais que mais mudam de versão
  echo "pip falhou ($RC); tentando sem comfy-kitchen/comfy-aimdo" >> "$W/pip.log"
  grep -vE '^(comfy-kitchen|comfy-aimdo)' "$W/req.txt" > "$W/req2.txt"
  python -m pip install -c "$W/cons.txt" -r "$W/req2.txt" matplotlib onnx "onnxruntime-gpu==1.26.0" \
     opencv-python-headless >> "$W/pip.log" 2>&1
  RC=$?
fi
echo "pip_rc=$RC" >> "$W/pip.log"
marca pip_fim

wait
marca download_fim
# Wan-Animate-2 destilado (int8, ~16,7 GB): baixa em segundo plano enquanto o v1 roda; o cliente_v2 espera o V2_PESO_OK
V2=diffusion_models/wan_animate_2_distill_int8_convrot.safetensors
(nohup bash -c "echo dl_v2_inicio \$(date +%s) >> $T; hf download Comfy-Org/Wan-Animate-2 $V2 --repo-type model --local-dir /root/hf/v2 > $W/dl_v2.log 2>&1; rc=\$?; echo dl_v2_rc=\$rc >> $W/dl_v2.log; if [ \$rc -eq 0 ]; then mv /root/hf/v2/$V2 $M/diffusion_models/ && touch $W/V2_PESO_OK; fi; echo dl_v2_fim \$(date +%s) >> $T" > /dev/null 2>&1 &)
du -sb "$M"/* >> "$W/dl.log" 2>&1
ls -la "$M"/*/ >> "$W/dl.log" 2>&1
python - > "$W/imports.txt" 2>&1 <<'PY'
import torch, onnxruntime, av, cv2, matplotlib
onnxruntime.preload_dlls()
print("torch", torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_name(0))
print("ort", onnxruntime.__version__, onnxruntime.get_available_providers(), "av", av.__version__, "cv2", cv2.__version__)
PY
echo "imports_rc=$?" >> "$W/imports.txt"
marca setup_fim
echo pronto > "$W/SETUP_OK"

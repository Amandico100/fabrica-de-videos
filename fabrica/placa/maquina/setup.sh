#!/bin/bash
# Roda NA PLACA (motor da fábrica, receita "modelar" na placa). Adaptado de
# bancada/placa/wananimate/setup19.sh (prova 19, 5090 + SageAttention) e bancada/placa/bocavoz/setup.sh.
#
# Instala ComfyUI v0.48.1 + Wan-Animate-2 destilado (int8, Comfy-Org). Pesos públicos; sem HF_TOKEN.
# Avisos (arquivos em /root/prova): SETUP_OK quando o ComfyUI pode subir; V2_PESO_OK quando os pesos chegaram.
# Em segundo plano, se pedido pelas variáveis:
#   SAGE=1  compila o SageAttention 2.2 para a placa (SAGE_OK / SAGE_OK.falhou; ~7 min medidos na prova 19)
#   VOZ=1   instala o Seed-VC v1 num ambiente separado (VOZ_OK / VOZ_FALHOU)
#   CAMADAS=1  baixa SAM 3.1 + BiRefNet_HR-matting (CAM_OK / CAM_FALHOU), depois do SETUP_OK
#   FUNDO=1    baixa o Wan 2.2 I2V 14B + LoRA lightx2v para a placa de fundo (FUNDO_OK / FUNDO_FALHOU)
#   WAN=0      só falta a voz (tentativa anterior já gerou o vídeo): não instala ComfyUI nem baixa o Wan
set -u
W=/root/prova
C=/root/ComfyUI
mkdir -p "$W/out" "$W/log"
cd "$W"
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
export PIP_BREAK_SYSTEM_PACKAGES=1
SAGE="${SAGE:-0}"
VOZ="${VOZ:-0}"
CAMADAS="${CAMADAS:-0}"
FUNDO="${FUNDO:-0}"
WAN="${WAN:-1}"

marca setup_inicio
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv > "$W/gpu.txt" 2>&1
(nohup nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 1 > "$W/vram.log" 2>&1 &)

# ---- voz (Seed-VC v1) em paralelo, ambiente próprio (Python 3.10 do uv, como o repositório valida)
if [ "$VOZ" = "1" ]; then
  (
    marca voz_inicio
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
  ) > /dev/null 2>&1 &
fi

if [ "$WAN" = "0" ]; then  # só a voz: espera o ambiente dela e termina (sem ~25 GB de pesos à toa)
  wait
  marca setup_fim
  exit 0
fi

marca clone_inicio
git clone -q --depth 1 --branch v0.48.1 https://github.com/comfyanonymous/ComfyUI.git "$C" > "$W/log/clone.log" 2>&1
mkdir -p "$C/custom_nodes/fabrica_nodes"
cp "$W/fabrica_nodes.py" "$C/custom_nodes/fabrica_nodes/__init__.py"
git -C "$C" log -1 --format='comfyui %H %cd' >> "$W/commit.txt"
marca clone_fim

python -m pip install -q "huggingface_hub[hf_xet]" > "$W/dl.log" 2>&1
M="$C/models"
mkdir -p "$M/diffusion_models" "$M/text_encoders" "$M/clip_vision" "$M/vae" /root/hf
if [ "$(stat -c %s "$W/clip_vision_h.safetensors" 2>/dev/null)" = "1264219396" ]; then
  mv "$W/clip_vision_h.safetensors" "$M/clip_vision/" && echo "dl_rc=0 clip_vision_h.safetensors (do teste de saúde)" >> "$W/dl.log"
else
  NEED_CLIP=1
fi
baixa() {  # repo arquivo destino
  local rot; rot=$(basename "$2")
  marca "dl_inicio_$rot"
  hf download "$1" "$2" --repo-type model --local-dir "/root/hf/$rot.d" > "$W/log/dl_$rot.log" 2>&1
  local rc=$?
  mv "/root/hf/$rot.d/$2" "$3/" 2>> "$W/log/dl_$rot.log"
  echo "dl_rc=$rc $rot $(stat -c %s "$3/$rot" 2>/dev/null)" >> "$W/dl.log"
  marca "dl_fim_$rot"
}
marca download_inicio
PIDS=""
baixa Comfy-Org/Wan-Animate-2 diffusion_models/wan_animate_2_distill_int8_convrot.safetensors "$M/diffusion_models" & PIDS="$PIDS $!"
baixa Comfy-Org/Wan_2.1_ComfyUI_repackaged split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors "$M/text_encoders" & PIDS="$PIDS $!"
baixa Comfy-Org/Wan_2.2_ComfyUI_Repackaged split_files/vae/wan_2.1_vae.safetensors "$M/vae" & PIDS="$PIDS $!"
if [ "${NEED_CLIP:-0}" = "1" ]; then
  baixa Comfy-Org/Wan_2.1_ComfyUI_repackaged split_files/clip_vision/clip_vision_h.safetensors "$M/clip_vision" & PIDS="$PIDS $!"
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

# espera só os downloads (a voz segue em segundo plano)
for p in $PIDS; do wait "$p"; done
marca download_fim
touch "$W/V2_PESO_OK"
python - > "$W/imports.txt" 2>&1 <<'PY'
import torch, av
print("torch", torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_name(0), "av", av.__version__)
PY
echo "imports_rc=$?" >> "$W/imports.txt"
marca setup_fim
echo pronto > "$W/SETUP_OK"

# ---- segundo plano: camadas (recorte e placa de fundo), como bancada/placa/camadas/setup21cam.sh e setup.sh
if [ "$CAMADAS" = "1" ]; then
  (
    marca cam_inicio
    mkdir -p "$M/checkpoints" "$M/background_removal" "$M/loras"
    python -m pip install -q -c "$W/cons.txt" einops imageio > log/pip_cam.log 2>&1
    R=0
    curl -sfL --retry 3 -o "$M/background_removal/birefnet_hr_matting.safetensors" \
      https://huggingface.co/ZhengPeng7/BiRefNet_HR-matting/resolve/main/model.safetensors || R=1
    hf download Comfy-Org/sam3.1 checkpoints/sam3.1_multiplex_fp16.safetensors --repo-type model \
      --local-dir /root/hf/sam.d > log/dl_sam.log 2>&1 \
      && mv /root/hf/sam.d/checkpoints/sam3.1_multiplex_fp16.safetensors "$M/checkpoints/" || R=2
    [ $R -eq 0 ] && touch "$W/CAM_OK" || echo "rc=$R" > "$W/CAM_FALHOU"
    if [ "$FUNDO" = "1" ]; then
      R=0
      for par in "split_files/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors loras" \
                 "split_files/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors loras" \
                 "split_files/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors diffusion_models" \
                 "split_files/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors diffusion_models"; do
        set -- $par
        hf download Comfy-Org/Wan-2.2 "$1" --repo-type model --local-dir /root/hf/fundo.d >> log/dl_fundo.log 2>&1 \
          && mv "/root/hf/fundo.d/$1" "$M/$2/" || R=1
      done
      [ $R -eq 0 ] && touch "$W/FUNDO_OK" || echo "rc=$R" > "$W/FUNDO_FALHOU"
    fi
    marca cam_fim
  ) > /dev/null 2>&1 &
fi

# ---- segundo plano: SageAttention 2.2 compilado para esta placa; se falhar, 1.0.6 (triton)
if [ "$SAGE" = "1" ]; then
  (
    marca sage_inicio
    CC=$(python -c "import torch;print('%d.%d'%torch.cuda.get_device_capability(0))")
    git clone -q https://github.com/thu-ml/SageAttention.git /root/SageAttention && cd /root/SageAttention \
      && git checkout -q d1a57a546c3d395b1ffcbeecc66d81db76f3b4b5 \
      && TORCH_CUDA_ARCH_LIST=$CC EXT_PARALLEL=4 NVCC_APPEND_FLAGS="--threads 8" MAX_JOBS=$(nproc) \
         python -m pip install --no-build-isolation . > "$W/sage.log" 2>&1
    RC=$?
    echo "sage2_rc=$RC cc=$CC" >> "$W/sage.log"
    if [ $RC -ne 0 ]; then
      python -m pip install sageattention==1.0.6 >> "$W/sage.log" 2>&1; echo "sage1_rc=$?" >> "$W/sage.log"
    fi
    cd /root && python -c "import importlib.metadata as m, sageattention; print('sage_versao', m.version('sageattention'))" >> "$W/sage.log" 2>&1 \
      && touch "$W/SAGE_OK" || touch "$W/SAGE_OK.falhou"
    marca sage_fim
  ) > /dev/null 2>&1
fi

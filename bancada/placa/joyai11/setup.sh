#!/bin/bash
# Instala o JoyAI-Video-Edit 1.1 numa máquina RunPod (imagem runpod/pytorch cu128 + torch 2.9.1)
# e sobe o servidor no modo RTX 5090 (DEPLOYMENT.md §4). Roda dentro da máquina, em segundo plano.
# Cada etapa grava um carimbo de tempo em /root/prova/tempos.log ("etapa inicio|fim epoch").
# Sem segredos: os pesos são públicos (não usa HF_TOKEN).
set -u
W=/root/prova
mkdir -p "$W"
cd "$W"
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
export CUDA_HOME=/usr/local/cuda
export PATH=/usr/local/cuda/bin:$PATH
export HF_HUB_ENABLE_HF_TRANSFER=0
export HF_XET_HIGH_PERFORMANCE=1
export PIP_BREAK_SYSTEM_PACKAGES=1
NPROC=$(nproc)

marca setup_inicio
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv > "$W/gpu.txt" 2>&1
python -c "import torch,sys;print(sys.version);print(torch.__version__,torch.version.cuda,torch.cuda.get_device_capability(0))" > "$W/torch.txt" 2>&1
nvcc --version > "$W/nvcc.txt" 2>&1
free -g > "$W/ram.txt"; df -h / >> "$W/ram.txt"; echo "nproc=$NPROC" >> "$W/ram.txt"

# vigia de VRAM (pico medido daqui)
nohup nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 1 > "$W/vram.log" 2>&1 &

marca clone_inicio
git clone -q --depth 1 https://github.com/jd-opensource/JoyAI-Video-Edit.git repo
git -C repo log -1 --format='%H %cd' > "$W/commit.txt"
marca clone_fim

marca pip_inicio
# torch 2.9.1+cu128 já vem na imagem; instala o resto fixado pelo projeto (sem a pilha do Qwen PE)
grep -vE '^(torch|torchvision)==|^--extra-index-url|^#|^$' repo/deploy/requirements.txt \
  | grep -vE '^(kernels|defuser|device-smi|logbar|tokenicer|pypcre|threadpoolctl|datasets|pyarrow|dill|multiprocess|torchao)==' \
  > "$W/req.txt"
python -m pip install -q -r "$W/req.txt" "huggingface_hub[hf_xet]" > "$W/pip.log" 2>&1
echo "pip_rc=$?" >> "$W/pip.log"
marca pip_fim

# downloads em paralelo com a compilação
CK=repo/deploy/deps/checkpoints
mkdir -p "$CK"
(
  marca download_inicio
  # o hf CLI novo trata "--include a b" como nomes de arquivo: listar os arquivos explicitamente
  hf download jdopensource/JoyAI-Video-Edit "dit/joyai_video_edit_dit_1101_face++.pth" \
     vae/config.json vae/diffusion_pytorch_model.safetensors \
     --repo-type model --local-dir "$CK/JoyAI-Video-Edit" > "$W/dl_joyai.log" 2>&1 &
  P1=$!
  hf download XiaomiMiMo/MiMo-VL-7B-RL-2508 --repo-type model --local-dir "$CK/MiMo-VL-7B-RL-2508" > "$W/dl_mimo.log" 2>&1 &
  P2=$!
  wait $P1; R1=$?; wait $P2; R2=$?
  echo "dl_rc joyai=$R1 mimo=$R2" >> "$W/dl_joyai.log"
  du -sb "$CK" > "$W/dl_tamanho.txt"
  marca download_fim
) &
PDL=$!

# joyomni_ops (FP8 GEMM, obrigatório) e SageAttention (5090) em paralelo
(
  marca ops_inicio
  git clone -q --filter=blob:none https://github.com/NVIDIA/cutlass.git repo/deploy/tmp/cutlass && \
  git -C repo/deploy/tmp/cutlass checkout -q dcf215af && \
  cd repo && \
  JOYOMNI_OPS_CUDA_ARCHS=$(python -c "import torch; cc = torch.cuda.get_device_capability(0); print(f'{cc[0]}{cc[1]}a' if cc[0] >= 9 else f'{cc[0]}{cc[1]}')") \
  JOYOMNI_OPS_CUTLASS_DIR=$(pwd)/deploy/tmp/cutlass MAX_JOBS=$NPROC \
    python -m pip install --no-build-isolation ./deploy/joyomni_ops > "$W/ops.log" 2>&1
  echo "ops_rc=$?" >> "$W/ops.log"
  marca ops_fim
) &
POPS=$!
CC=$(python -c "import torch;print('%d.%d'%torch.cuda.get_device_capability(0))")
( [ "$CC" = "12.0" ] || { echo "sage pulado (cc=$CC, só para RTX 5090)" > "$W/sage.log"; exit 0; }
  marca sage_inicio
  git clone -q https://github.com/thu-ml/SageAttention.git repo/deploy/tmp/SageAttention && \
  cd repo/deploy/tmp/SageAttention && git checkout -q d1a57a546c3d395b1ffcbeecc66d81db76f3b4b5 && \
  git apply ../../sageattention-cudagraph-stream.patch && \
  TORCH_CUDA_ARCH_LIST=12.0 EXT_PARALLEL=4 NVCC_APPEND_FLAGS="--threads 8" MAX_JOBS=$NPROC \
    python -m pip install --no-build-isolation . > "$W/sage.log" 2>&1
  echo "sage_rc=$?" >> "$W/sage.log"
  marca sage_fim
) &
PSAGE=$!

wait $POPS; wait $PSAGE
marca builds_fim
python - > "$W/imports.txt" 2>&1 <<'PY'
import torch, cv2, av, transformers, diffusers
print("torch", torch.__version__, torch.version.cuda, torch.cuda.is_available())
try:
    import sageattention; print("sageattention OK")
except Exception as e:
    print("sageattention FALTA", e)
try:
    import joyomni_ops; print("joyomni_ops OK has_fp8=", joyomni_ops.has_fp8())
except Exception as e:
    print("joyomni_ops FALTA", e)
PY
wait $PDL
marca setup_fim
echo pronto > "$W/SETUP_OK"

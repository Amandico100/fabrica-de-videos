#!/bin/bash
# Uma rodada do LatentSync 1.6 (config 512). Uso: rodar.sh <nome> <video> <guidance> <passos>
# Grava out/<nome>.mp4, out/<nome>.log e, no fim, out/<nome>.done ("rc=.. segundos=..").
set -u
N=$1; V=$2; G=$3; S=$4
W=/root/prova
source /root/venv/bin/activate
# a imagem do RunPod liga o hf_transfer, que não está no venv: o diffusers recusa baixar o VAE
export HF_HUB_ENABLE_HF_TRANSFER=0
# bibliotecas CUDA/cuDNN que vêm com o torch, para o onnxruntime-gpu (detector de rosto) achar
LIBS=$(python -c "import glob,os,nvidia;print(':'.join(sorted({os.path.dirname(p) for d in nvidia.__path__ for p in glob.glob(d+'/*/lib/*.so*')})))" 2>/dev/null)
export LD_LIBRARY_PATH="${LIBS}:${LD_LIBRARY_PATH:-}"
cd "$W/repo"
T0=$(date +%s)
python -m scripts.inference \
  --unet_config_path configs/unet/stage2_512.yaml \
  --inference_ckpt_path checkpoints/latentsync_unet.pt \
  --inference_steps "$S" --guidance_scale "$G" --enable_deepcache \
  --video_path "$V" --audio_path "$W/in/clip5.wav" \
  --video_out_path "$W/out/$N.mp4" > "$W/out/$N.log" 2>&1
RC=$?
echo "rc=$RC segundos=$(( $(date +%s) - T0 ))" > "$W/out/$N.done"

#!/bin/bash
# Sobe (ou reinicia) o servidor do JoyAI na máquina. Uso: servidor.sh [largura altura fps]
# Padrão = configuração oficial da RTX 5090: 840x480 a 24 qps, LOW_VRAM, sem PE.
W=/root/prova
cd "$W/repo" || exit 1
pkill -f serve_joyomni_streaming.py 2>/dev/null; sleep 3
LARG=${1:-840}; ALT=${2:-480}; FPS=${3:-24}
# SageAttention e FP8_FAST_ACCUM só na RTX 5090 (cc 12.0), como manda o DEPLOYMENT.md
CC=$(python -c "import torch;print('%d.%d'%torch.cuda.get_device_capability(0))")
SAGE=0; FAST=0
if [ "$CC" = "12.0" ]; then FAST=1; python -c "import sageattention" 2>/dev/null && SAGE=1; fi
echo "servidor_inicio $(date +%s) ${LARG}x${ALT}@${FPS} sage=$SAGE fast=$FAST cc=$CC" >> "$W/tempos.log"
mkdir -p "$W/rec"
JOYOMNI_CACHE_ROOT=$PWD/deploy/deps/cache_rtx5090 \
JOYOMNI_FA4_ATTN=0 JOYOMNI_SAGE_ATTN=$SAGE JOYOMNI_FP8_FAST_ACCUM=$FAST JOYOMNI_LOW_VRAM=1 \
JOYOMNI_PE_BACKEND=none JOYOMNI_RECORD_DIR=$W/rec \
JOYOMNI_WIDTH=$LARG JOYOMNI_HEIGHT=$ALT JOYOMNI_FPS=$FPS JOYOMNI_HOST=127.0.0.1 \
nohup bash deploy/run_server.sh --no-use-pe --session-init-timeout-s 900 --push-frame-timeout-s 600 \
  > "$W/server_${LARG}x${ALT}.log" 2>&1 &
echo $! > "$W/server.pid"

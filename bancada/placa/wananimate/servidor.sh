#!/bin/bash
# Sobe o ComfyUI sem tela, só na própria máquina (127.0.0.1:8188). Log em /root/prova/comfy.log.
# Uso: servidor.sh [sage]   ("sage" liga --use-sage-attention; antes, derruba o ComfyUI que estiver no ar)
W=/root/prova
cd /root/ComfyUI
LIBS=$(python -c "import glob,os,nvidia;print(':'.join(sorted({os.path.dirname(p) for d in nvidia.__path__ for p in glob.glob(d+'/*/lib/*.so*')})))" 2>/dev/null)
export LD_LIBRARY_PATH="${LIBS}:${LD_LIBRARY_PATH:-}"
export PYTHONUNBUFFERED=1
if [ -f "$W/comfy.pid" ]; then kill "$(cat "$W/comfy.pid")" 2>/dev/null; sleep 5; fi
EXTRA=""
[ "${1:-}" = "sage" ] && EXTRA="--use-sage-attention"
echo "comfy_inicio${1:+_$1} $(date +%s)" >> "$W/tempos.log"
nohup python main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch --preview-method none $EXTRA \
   >> "$W/comfy.log" 2>&1 &
echo $! > "$W/comfy.pid"

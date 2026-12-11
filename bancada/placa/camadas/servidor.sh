#!/bin/bash
# Sobe o ComfyUI sem tela, só na própria máquina (127.0.0.1:8188), e espera ficar de pé com os nós necessários.
W=/root/prova
for _ in $(seq 1 60); do [ -f "$W/NO_FVSR_PRONTO" ] && break; sleep 2; done
cd /root/ComfyUI || exit 1
LIBS=$(python3 -c "import glob,os,nvidia;print(':'.join(sorted({os.path.dirname(p) for d in nvidia.__path__ for p in glob.glob(d+'/*/lib/*.so*')})))" 2>/dev/null)
export LD_LIBRARY_PATH="${LIBS}:${LD_LIBRARY_PATH:-}"
export PYTHONUNBUFFERED=1
echo "comfy_inicio $(date +%s)" >> "$W/tempos.log"
nohup python3 main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch --preview-method none > "$W/comfy.log" 2>&1 &
echo $! > "$W/comfy.pid"
for _ in $(seq 1 120); do
  sleep 3
  R=$(curl -s -m 5 127.0.0.1:8188/object_info | python3 -c "
import sys, json
d = json.load(sys.stdin)
need = ['WanImageToVideo', 'KSamplerAdvanced', 'SAM3_VideoTrack', 'RemoveBackground', 'LoadBackgroundRemovalModel', 'FabricaSalvarTrilha', 'FabricaSalvarMascara']
print('NOS_OK' if all(k in d for k in need) else 'FALTA ' + ' '.join(k for k in need if k not in d), 'FVSR_OK' if 'FlashVSR_SM_Sampler' in d else 'FVSR_FALTA')
" 2>/dev/null)
  if [ -n "$R" ]; then
    echo "$R" > "$W/comfy_nos.txt"
    echo "comfy_pronto $(date +%s)" >> "$W/tempos.log"
    case "$R" in NOS_OK*) exit 0 ;; *) exit 2 ;; esac
  fi
  kill -0 "$(cat "$W/comfy.pid")" 2>/dev/null || { echo "comfy morreu" > "$W/comfy_nos.txt"; exit 3; }
done
exit 4

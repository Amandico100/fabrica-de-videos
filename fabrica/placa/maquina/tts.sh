#!/bin/bash
# Roda NA PLACA: espera o ambiente da voz (TTS_OK, até 15 min) e fala a fila inteira de uma vez
# (um carregamento do modelo para todos os textos do lote).
# Uso: tts.sh <fila.json>   (ver tts_run.py). Progresso em out/progresso.txt; fim em out/TTS_FIM.
W=/root/prova
FILA="$1"
cd "$W"
mkdir -p out log
for _ in $(seq 1 180); do [ -f "$W/TTS_OK" ] || [ -f "$W/TTS_FALHOU" ] && break; sleep 5; done
if [ ! -f "$W/TTS_OK" ]; then
  echo "ambiente_da_voz_falhou" > out/TTS_FIM
  exit 1
fi
export HF_HOME=/root/hfcache HF_HUB_ENABLE_HF_TRANSFER=0 PYTHONUNBUFFERED=1
echo "tts_inicio $(date +%s)" >> "$W/tempos.log"
"$W/v_vox/bin/python" "$W/tts_run.py" "$FILA" > log/tts_run.log 2>&1
RC=$?
echo "tts_fim $(date +%s)" >> "$W/tempos.log"
[ -f out/TTS_FIM ] || echo "tts_run_rc=$RC" > out/TTS_FIM

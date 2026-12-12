#!/bin/bash
# Prova 22 (medida): só o Whisper large-v3 (faster-whisper, CPU int8) para as transcrições da P3 e da fala nova da P4.
# Sem PyAV no caminho: o áudio é lido com soundfile e passado como vetor (na P4 o PyAV novo quebrou o decode_audio).
set -u
W=/root/prova
cd "$W"; mkdir -p out log
marca() { echo "$1 $(date +%s)" >> "$W/tempos.log"; }
ok() { touch "$W/OK_$1"; marca "ok_$1"; }
falha() { echo "$2" > "$W/FAIL_$1"; marca "fail_$1"; }
export PIP_BREAK_SYSTEM_PACKAGES=1 HF_HUB_ENABLE_HF_TRANSFER=0 HF_HOME=/root/hfcache
marca setup_inicio
python3 -m pip install -q uv "huggingface_hub[hf_xet]>=0.34" > log/uv.log 2>&1
( hf download Systran/faster-whisper-large-v3 > log/dl.log 2>&1 && ok dl || falha dl "dl" ) &
( uv venv -q -p 3.12 "$W/v_w" > log/w.log 2>&1 && timeout 600 uv pip install --python "$W/v_w/bin/python" faster-whisper soundfile scipy >> log/w.log 2>&1 \
  && "$W/v_w/bin/python" -c "import faster_whisper, soundfile, scipy; print(faster_whisper.__version__, soundfile.__libsndfile_version__)" >> log/w.log 2>&1 && ok w || falha w "$(tail -n 3 log/w.log)" ) &
( apt-get update -qq > log/apt.log 2>&1 && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq ffmpeg >> log/apt.log 2>&1 ) &
wait
marca setup_fim
echo pronto > "$W/SETUP_FIM"

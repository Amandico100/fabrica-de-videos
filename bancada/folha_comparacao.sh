#!/usr/bin/env bash
# Bancada: monta o "antes e depois" de um teste de vídeo.
# Uso: bash bancada/folha_comparacao.sh <original.mp4> <gerado.mp4> <prefixo_de_saida> "<RÓTULO DO GERADO>"
# Gera: <prefixo>_lado.mp4 (lado a lado, com o som do ORIGINAL) e <prefixo>_folha.jpg (8 instantes).
# O rótulo diz a verdade sobre a origem (regra de evidência honesta): ex. "IA - SEEDANCE 2.5".
set -euo pipefail
ORIG="$1"; GER="$2"; PREF="$3"; ROT="${4:-GERADO POR IA}"
FONTE="C\\:/Windows/Fonts/arialbd.ttf"
F="[0:v]fps=30,scale=540:960:force_original_aspect_ratio=decrease,pad=540:960:(ow-iw)/2:(oh-ih)/2,setsar=1,drawtext=fontfile='${FONTE}':text='ORIGINAL':x=10:y=10:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=6[a];\
[1:v]fps=30,scale=540:960:force_original_aspect_ratio=decrease,pad=540:960:(ow-iw)/2:(oh-ih)/2,setsar=1,drawtext=fontfile='${FONTE}':text='${ROT}':x=10:y=10:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=6[b];\
[a][b]hstack=shortest=1[v]"
ffmpeg -v error -y -i "$ORIG" -i "$GER" -filter_complex "$F" -map "[v]" -map 0:a? -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac -shortest "${PREF}_lado.mp4"
ffmpeg -v error -y -i "${PREF}_lado.mp4" -vf "fps=8/5,scale=1080:-1,tile=4x2" -frames:v 1 -q:v 3 "${PREF}_folha.jpg"
echo "pronto: ${PREF}_lado.mp4 e ${PREF}_folha.jpg"

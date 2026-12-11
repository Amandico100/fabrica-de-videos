#!/bin/bash
# Roda LOCAL (sem custo): lado a lado + identidade + boca + faixa do fundo e movimento nas laterais.
# uso: bash bancada/placa/wananimate/medir_saida.sh <pasta> <nome> <guia_original_com_voz> <ref> [ref2]
# Grava <pasta>/medidas_<nome>.txt (a última linha é "fim").
cd "$(dirname "$0")/../../.." || exit 1
export PATH="/c/Users/amand/tools/ffmpeg/bin:$PATH" PYTHONIOENCODING=utf-8
P=$1; n=$2; G=$3; R=$4; R2=${5:-}
bash bancada/folha_comparacao.sh "$G" "$P/$n.mp4" "$P/$n" "IA - MODELO ABERTO" > /dev/null 2>&1
B="$P/bruto/${n}_bruto.mp4"; [ -f "$B" ] || B="$P/$n.mp4"
ffmpeg -y -loglevel error -i "$B" -vf "select='not(mod(n\,16))',scale=480:-2,crop=480:420:0:0,tile=6x1" -frames:v 1 "$P/fundo_$n.jpg"
{
echo "=== $n"
"${PY:-python}" -m uv run --extra bancada python bancada/medir_identidade.py --ref "$R" --alvo "$P/$n.mp4" --ampliar 2 2>&1 | grep -E "contra|rosto em"
[ -n "$R2" ] && "${PY:-python}" -m uv run --extra bancada python bancada/medir_identidade.py --ref "$R2" --alvo "$P/$n.mp4" --ampliar 2 2>&1 | grep -E "contra"
"${PY:-python}" -m uv run --extra bancada --with mediapipe python bancada/medir_boca.py --original "$G" --gerado "$P/$n.mp4" --saida "$P/boca_$n" 2>&1 | grep -E "Rosto|Ritmo|Abertura|VEREDITO|  - "
"${PY:-python}" -m uv run --no-project --with av==17.0.0 --with numpy python -I bancada/placa/wananimate/fundo.py "$B" 2>&1 | tail -n 1
echo fim
} > "$P/medidas_$n.txt" 2>&1

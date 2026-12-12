#!/bin/bash
# Roda NA PLACA: troca a voz de cada tomada pela voz-alvo do personagem (Seed-VC v1, voz→voz, mesma duração).
# Mesmos argumentos da prova 18-B/19 (bancada/placa/bocavoz/fila.py): 30 passos de difusão, length-adjust 1.0,
# cfg 0.7, fp16. Espera o ambiente (VOZ_OK) até 15 min.
# Uso: voz.sh <alvo.wav> <nome1> [<nome2> ...]   (lê in/<nome>_fala.wav, grava out/<nome>_voz.wav)
# Ao fim grava out/VOZ_FIM com uma linha "nome rc" por tomada.
W=/root/prova
ALVO="$1"; shift
cd "$W"
: > out/VOZ_FIM.parcial
for _ in $(seq 1 180); do [ -f "$W/VOZ_OK" ] || [ -f "$W/VOZ_FALHOU" ] && break; sleep 5; done
if [ ! -f "$W/VOZ_OK" ]; then
  echo "ambiente_da_voz_falhou" >> out/VOZ_FIM.parcial
  mv out/VOZ_FIM.parcial out/VOZ_FIM
  exit 1
fi
echo "voz_inicio $(date +%s)" >> "$W/tempos.log"
for NOME in "$@"; do
  rm -rf "out/${NOME}_vozdir"
  (cd "$W/seedvc" && "$W/v_vc/bin/python" "$W/vc_run.py" --source "$W/in/${NOME}_fala.wav" --target "$W/$ALVO" \
      --output "$W/out/${NOME}_vozdir" --diffusion-steps 30 --length-adjust 1.0 --inference-cfg-rate 0.7 --fp16 True) \
      > "log/voz_${NOME}.log" 2>&1
  RC=$?
  if [ $RC -eq 0 ]; then cp "out/${NOME}_vozdir/"*.wav "out/${NOME}_voz.wav" || RC=9; fi
  echo "$NOME $RC" >> out/VOZ_FIM.parcial
done
echo "voz_fim $(date +%s)" >> "$W/tempos.log"
mv out/VOZ_FIM.parcial out/VOZ_FIM

#!/bin/bash
# Roda NA PLACA: troca a voz de cada tomada pela voz-alvo do personagem (Seed-VC v1, voz→voz, mesma duração).
# Receita que PASSOU na prova 22 (P3b, bancada/placa/voz22/fila.py, dados/insumos/prova22/medidas_p3b.json):
# modelo de 44 kHz (--f0-condition True), ajuste automático de tom (--auto-f0-adjust True, --semi-tone-shift 0),
# 50 passos de difusão, cfg 0.5, length-adjust 1.0, fp16. Sem rouquidão (CPPS 8,15 contra 7,28 de antes) e duração
# idêntica. O de 22 kHz NÃO passa nem com 50 passos. Espera o ambiente (VOZ_OK) até 15 min.
# Uso: voz.sh <alvo.wav> <nome1> [<nome2> ...]   (lê in/<nome>_fala.wav, grava out/<nome>_voz.wav)
# Ao fim grava out/VOZ_FIM com uma linha "nome rc" por tomada.
W=/root/prova
# A imagem do RunPod liga o "download rápido" do Hugging Face (HF_HUB_ENABLE_HF_TRANSFER=1), mas o ambiente
# da voz não tem esse pacote: sem desligar aqui, o Seed-VC morre ao baixar o modelo (1ª sessão real, 12/12/2026).
export HF_HOME=/root/hfcache HF_HUB_ENABLE_HF_TRANSFER=0 PYTHONUNBUFFERED=1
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
      --output "$W/out/${NOME}_vozdir" --diffusion-steps 50 --length-adjust 1.0 --inference-cfg-rate 0.5 --fp16 True \
      --f0-condition True --auto-f0-adjust True --semi-tone-shift 0) \
      > "log/voz_${NOME}.log" 2>&1
  RC=$?
  if [ $RC -eq 0 ]; then cp "out/${NOME}_vozdir/"*.wav "out/${NOME}_voz.wav" || RC=9; fi
  echo "$NOME $RC" >> out/VOZ_FIM.parcial
done
echo "voz_fim $(date +%s)" >> "$W/tempos.log"
mv out/VOZ_FIM.parcial out/VOZ_FIM

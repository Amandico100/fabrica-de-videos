#!/bin/bash
# Prova 18-B: instala tudo em paralelo numa máquina RunPod (imagem runpod/pytorch cu128).
# Cada parte grava OK_<parte> ou FAIL_<parte> em /root/prova; a fila (fila.py) começa a rodar
# cada teste assim que as partes de que ele precisa ficam prontas. Sem segredos: só pesos públicos.
# Ambientes separados (Python 3.10 do uv, como os repositórios validam), torch 2.9.0 do PyPI (cu128)
# baixado uma vez para o cache do uv e reaproveitado:
#   v_vc   Seed-VC v1 + resemblyzer      v_sep  audio-separator (RoFormer)
#   v_tao  TaoMate-FVSR (+GPEN sem compilar: roda em CPU)   v_pose MediaPipe (substitui o DWPose)
#   v_tb   TBDub                          v_cb   Chatterbox VC (torch 2.6; desiste em 8 min)
set -u
W=/root/prova
cd "$W"
mkdir -p out log tao_models tb_ckpt dwpose_fake hub/hubert-large-ll60k sepmodels
T="$W/tempos.log"
marca() { echo "$1 $(date +%s)" >> "$T"; }
ok() { touch "$W/OK_$1"; marca "ok_$1"; }
falha() { echo "$2" > "$W/FAIL_$1"; marca "fail_$1"; }
export PIP_BREAK_SYSTEM_PACKAGES=1 HF_HUB_ENABLE_HF_TRANSFER=0 DEBIAN_FRONTEND=noninteractive UV_HTTP_TIMEOUT=180
TORCH="torch==2.9.0 torchvision==0.24.0 torchaudio==2.9.0"

marca setup_inicio
nohup bash -c 'while true; do echo "$(date +%s),$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits | head -n 1)"; sleep 1; done' > "$W/vram.log" 2>&1 &
python3 -m pip install -q uv "huggingface_hub[hf_xet]>=0.34" > log/uv.log 2>&1
echo "uv_rc=$?" >> log/uv.log
marca uv_fim

# ---------------- apt (ffmpeg é usado por todos)
(
  apt-get update -qq > log/apt.log 2>&1 && apt-get install -y -qq ffmpeg libgl1 libglib2.0-0 libsndfile1 >> log/apt.log 2>&1
  R=$?; echo "apt_rc=$R" >> log/apt.log
  [ $R -eq 0 ] && ok apt || falha apt "apt rc=$R"
) &

# ---------------- clones (commit gravado)
for par in "seedvc https://github.com/Plachtaa/seed-vc.git" "tao https://github.com/TaoLiveAIGC/TaoMate-FVSR.git" \
           "tb https://github.com/TaoLiveAIGC/TBDub.git"; do
  set -- $par
  git clone -q --depth 1 "$2" "$W/$1" && echo "$1 $(git -C "$W/$1" log -1 --format='%H %cd')" >> "$W/commit.txt"
done
git clone -q --depth 1 https://github.com/yangxy/GPEN.git "$W/tao/third_party/GPEN" && \
  echo "gpen $(git -C "$W/tao/third_party/GPEN" log -1 --format='%H %cd')" >> "$W/commit.txt"
# GPEN: o TaoMate roda o GPEN na CPU (device='cpu'), mas o import compila as operações CUDA se houver placa.
# Desliga a compilação (o caminho em CPU usa as versões em torch puro, já previstas no código do GPEN).
sed -i "s/^if platform.system() == 'Linux' and torch.cuda.is_available():/if False:/" \
  "$W/tao/third_party/GPEN/face_model/op/fused_act.py" "$W/tao/third_party/GPEN/face_model/op/upfirdn2d.py"
grep -c "^if False:" "$W/tao/third_party/GPEN/face_model/op/fused_act.py" "$W/tao/third_party/GPEN/face_model/op/upfirdn2d.py" >> "$W/commit.txt"
# DWPose -> MediaPipe (mesma linha de comando e mesma trilha [N,1,134,3]); o validador pede os 4 arquivos.
cp "$W/pose_mp.py" "$W/tao/livevsr/pose.py"
for f in yolox_l_8xb8-300e_coco.py yolox_l_8x8_300e_coco_20211126_140236-d3bd2b23.pth \
         rtmw-x_8xb320-270e_cocktail14-384x288.py rtmw-x_simcc-cocktail14_pt-ucoco_270e-384x288-f840f204_20231122.pth; do
  echo "substituido por pose_mp.py" > "$W/dwpose_fake/$f"
done
marca clones_fim

# ---------------- downloads (pesos públicos)
(
  marca dl_tao_inicio
  R=0
  hf download TaoLiveAIGC/TaoMate-FVSR TaoMate-FVSR.safetensors config.json --local-dir tao_models > log/dl_tao.log 2>&1 || R=1
  hf download Wan-AI/Wan2.2-TI2V-5B Wan2.2_VAE.pth --local-dir tao_models >> log/dl_tao.log 2>&1 || R=2
  G=https://huggingface.co/camenduru/GPEN/resolve/d5180a955cae99824cfcc21fcdf5236952f5a04f
  for f in GPEN-BFR-512.pth RetinaFace-R50.pth ParseNet-latest.pth; do
    curl -sfL --retry 3 "$G/$f" -o "tao_models/$f" || R=3
  done
  if [ "$(stat -c %s hub/hubert-large-ll60k/pytorch_model.bin 2>/dev/null || echo 0)" -lt 1200000000 ]; then
    hf download facebook/hubert-large-ll60k pytorch_model.bin --local-dir hub/hubert-large-ll60k >> log/dl_tao.log 2>&1 || R=4
  fi
  hf download facebook/hubert-large-ll60k config.json preprocessor_config.json --local-dir hub/hubert-large-ll60k >> log/dl_tao.log 2>&1 || R=5
  ln -sfn "$W/hub/hubert-large-ll60k" tao_models/hubert
  echo "dl_tao_rc=$R" >> log/dl_tao.log
  [ $R -eq 0 ] && ok dl_tao || falha dl_tao "rc=$R"
  # 2x: GPEN-BFR-1024 vem do ModelScope (pode ser lento fora da China); só o modo 2x depende dele
  curl -sfL --retry 2 --max-time 900 https://www.modelscope.cn/models/damo/cv_gpen_image-portrait-enhancement-hires/resolve/master/pytorch_model.pt \
    -o tao_models/GPEN-BFR-1024.pth && ok dl_gpen1024 || falha dl_gpen1024 "modelscope"
  ls -la tao_models >> log/dl_tao.log
) &
(
  marca dl_tb_inicio
  R=0
  hf download TaoLiveAIGC/TBDub config.json null_prompt_emb.pt tbdub_student.safetensors --local-dir tb_ckpt > log/dl_tb.log 2>&1 || R=1
  hf download KlingTeam/X-Dub Wan2.2_VAE.safetensors --local-dir tb_ckpt >> log/dl_tb.log 2>&1 || R=2
  curl -sfL --retry 3 https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task \
    -o tb_ckpt/face_landmarker.task || R=3
  echo '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff  tb_ckpt/face_landmarker.task' | sha256sum -c - >> log/dl_tb.log 2>&1 || R=4
  cp tb_ckpt/face_landmarker.task dwpose_fake/face_landmarker.task
  # o HuBERT é o mesmo do TaoMate: espera o download dele (até 15 min)
  for _ in $(seq 1 180); do [ -f hub/hubert-large-ll60k/preprocessor_config.json ] && break; sleep 5; done
  ln -sfn "$W/hub/hubert-large-ll60k" tb_ckpt/hubert-large-ll60k
  echo "dl_tb_rc=$R" >> log/dl_tb.log
  [ $R -eq 0 ] && ok dl_tb || falha dl_tb "rc=$R"
  ls -la tb_ckpt >> log/dl_tb.log
) &

# ---------------- ambientes (cada um com 15 min de limite; Chatterbox 8 min)
UVP() { timeout "$1" uv pip install --python "$2" "${@:3}"; }
(
  marca vc_inicio
  uv venv -q -p 3.10 "$W/v_vc" > log/vc.log 2>&1
  grep -vE '^(torch|torchvision|torchaudio|gradio|FreeSimpleGUI|sounddevice|funasr|modelscope|jiwer|resemblyzer|accelerate)' seedvc/requirements.txt > "$W/req_vc.txt"
  UVP 900 "$W/v_vc/bin/python" $TORCH -r "$W/req_vc.txt" soundfile webrtcvad-wheels >> log/vc.log 2>&1 && \
  UVP 300 "$W/v_vc/bin/python" --no-deps resemblyzer >> log/vc.log 2>&1
  "$W/v_vc/bin/python" -c "import torch, torchaudio, librosa, dac, munch, transformers, soundfile, resemblyzer; print('vc', torch.__version__, transformers.__version__, torch.cuda.is_available())" >> log/vc.log 2>&1 \
    && ok vc || falha vc "$(tail -n 5 log/vc.log)"
) &
(
  marca sep_inicio
  uv venv -q -p 3.10 "$W/v_sep" > log/sep.log 2>&1
  UVP 900 "$W/v_sep/bin/python" $TORCH "audio-separator[cpu]" >> log/sep.log 2>&1
  "$W/v_sep/bin/audio-separator" --version >> log/sep.log 2>&1 && ok sep || falha sep "$(tail -n 5 log/sep.log)"
) &
(
  marca pose_inicio
  uv venv -q -p 3.10 "$W/v_pose" > log/pose.log 2>&1
  UVP 900 "$W/v_pose/bin/python" "mediapipe==0.10.15" >> log/pose.log 2>&1
  "$W/v_pose/bin/python" -c "import mediapipe, cv2, numpy; print('pose', mediapipe.__version__, cv2.__version__, numpy.__version__)" >> log/pose.log 2>&1 \
    && ok pose || falha pose "$(tail -n 5 log/pose.log)"
) &
(
  marca tao_inicio
  uv venv -q -p 3.10 "$W/v_tao" > log/tao.log 2>&1
  UVP 900 "$W/v_tao/bin/python" $TORCH -e "$W/tao[reference]" >> log/tao.log 2>&1
  (cd "$W/tao" && "$W/v_tao/bin/python" -c "import torch, transformers, skimage, cv2, livevsr.cli, livevsr.pipeline; print('tao', torch.__version__, transformers.__version__, torch.cuda.is_bf16_supported())") >> log/tao.log 2>&1 \
    && ok tao || falha tao "$(tail -n 5 log/tao.log)"
) &
(
  marca tb_inicio
  uv venv -q -p 3.10 "$W/v_tb" > log/tb.log 2>&1
  UVP 900 "$W/v_tb/bin/python" $TORCH -r "$W/tb/requirements.txt" >> log/tb.log 2>&1
  (cd "$W/tb" && "$W/v_tb/bin/python" -c "import torch, diffusers, transformers, mediapipe, cv2; import inference; print('tb', torch.__version__, transformers.__version__, mediapipe.__version__)") >> log/tb.log 2>&1 \
    && ok tb || falha tb "$(tail -n 5 log/tb.log)"
) &
(
  marca cb_inicio
  uv venv -q -p 3.10 "$W/v_cb" > log/cb.log 2>&1
  UVP 480 "$W/v_cb/bin/python" chatterbox-tts >> log/cb.log 2>&1
  "$W/v_cb/bin/python" -c "import torch; from chatterbox.vc import ChatterboxVC; print('cb', torch.__version__, torch.cuda.is_available())" >> log/cb.log 2>&1 \
    && ok cb || falha cb "$(tail -n 5 log/cb.log)"
) &

wait
marca setup_fim
echo pronto > "$W/SETUP_FIM"

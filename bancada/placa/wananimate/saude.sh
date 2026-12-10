#!/bin/bash
# Teste de saúde da placa (primeiro minuto): nvidia-smi, torch.cuda com uma multiplicação na placa e
# velocidade de download de um arquivo público de ~1,26 GB do Hugging Face (clip_vision_h, que a prova usa depois).
# Grava /root/prova/saude.txt; a última linha é SAUDE_FIM.
W=/root/prova
mkdir -p "$W"
S="$W/saude.txt"
: > "$S"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader >> "$S" 2>&1 && echo "nvidia_smi_ok" >> "$S"
python3 - >> "$S" 2>&1 <<'PY'
import time, torch
ok = torch.cuda.is_available()
print("torch", torch.__version__, "cuda", ok)
if ok:
    a = torch.randn(8192, 8192, device="cuda", dtype=torch.float16)
    torch.cuda.synchronize(); t = time.time()
    for _ in range(10):
        b = a @ a
    torch.cuda.synchronize(); dt = time.time() - t
    print(f"matmul_ok tflops={10 * 2 * 8192**3 / dt / 1e12:.1f} soma={float(b.float().abs().mean()):.3f}")
PY
free -g | awk '/Mem:/{print "ram_total_gb="$2" ram_livre_gb="$7}' >> "$S"
df -BG / | awk 'NR==2{print "disco_livre="$4}' >> "$S"
echo "nproc=$(nproc)" >> "$S"
URL=https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/clip_vision/clip_vision_h.safetensors
R=$(curl -sL -o "$W/clip_vision_h.safetensors" -w '%{http_code} %{size_download} %{speed_download} %{time_total}' --max-time 150 "$URL")
echo "download $R" >> "$S"
set -- $R
python3 -c "import sys; print(f'velocidade_mb_s={float(sys.argv[1])/1e6:.1f} tamanho={sys.argv[2]}')" "$3" "$2" >> "$S"
echo SAUDE_FIM >> "$S"

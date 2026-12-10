# ruff: noqa: E501
"""Fila da prova 18-B, roda DENTRO da máquina (python3 do sistema, só biblioteca padrão).

Escolhe sempre o primeiro teste da lista (ordem de prioridade) cujas dependências estão prontas;
um teste por vez na placa. Dependências:
  "OK_x"      parte da instalação pronta (arquivo /root/prova/OK_x; FAIL_x = desistiu)
  "job:n"     teste n terminou com sucesso
  "~job:n"    teste n terminou (com sucesso ou não), ou foi pulado
Grava out/<nome>.log, out/<nome>.ok|.fail, out/fila.json (estado) e out/FILA_FIM.
Uso: nohup python3 fila.py > out/fila.out 2>&1 &
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from pathlib import Path

W = Path("/root/prova")
OUT = W / "out"
P = "/root/prova"
TAO = (f"cd {P}/tao && {P}/v_tao/bin/python infer.py --model-dir {P}/tao_models --offline --gpen-repo {P}/tao/third_party/GPEN "
       f"--pose-python {P}/v_pose/bin/python --pose-model-dir {P}/dwpose_fake --pose-device cpu --overwrite")
TB = (f"cd {P}/tb && {P}/v_tb/bin/python inference.py --checkpoint-dir {P}/tb_ckpt --inference-mode student "
      "--num-student-steps 2 --sigma-shift 1.0 --motion-from-latents --seed 42 --output-dir {P}/out/tb")
VC = f"cd {P}/seedvc && {P}/v_vc/bin/python {P}/vc_run.py"
SRC5 = f"SRC={P}/out/renan5_voz.wav; [ -f $SRC ] || SRC={P}/in/renan5.wav"
SRC30 = f"SRC={P}/out/renan30_voz.wav; [ -f $SRC ] || SRC={P}/in/renan30.wav"
ALVO = f"{P}/in/alvo_dono20.wav"
VOZ5 = f"{P}/out/renan5_voz_dono_seedvc_bruto.wav"
SEP = (f"for n in renan5 renan30; do {P}/v_sep/bin/audio-separator {P}/in/$n.wav --model_filename model_bs_roformer_ep_317_sdr_12.9755.ckpt "
       f"--model_file_dir {P}/sepmodels --output_dir {P}/out/sep --output_format WAV || exit 1; done; "
       "python3 -c \"import glob,shutil\nfor n in ('renan5','renan30'):\n"
       "  shutil.copy(glob.glob(f'/root/prova/out/sep/{n}_*Vocals*.wav')[0], f'/root/prova/out/{n}_voz.wav')\n"
       "  shutil.copy(glob.glob(f'/root/prova/out/sep/{n}_*Instrumental*.wav')[0], f'/root/prova/out/{n}_fundo.wav')\"")


def seedvc(nome: str, src: str, extra: str = "") -> str:
    return (f"{src}; rm -rf {P}/out/{nome}_dir; {VC} --source $SRC --target {ALVO} --output {P}/out/{nome}_dir "
            f"--diffusion-steps 30 --length-adjust 1.0 --inference-cfg-rate 0.7 --fp16 True {extra} && cp {P}/out/{nome}_dir/*.wav {P}/out/{nome}.wav")


def chatterbox(nome: str, src: str) -> str:
    return f"{src}; {P}/v_cb/bin/python {P}/cb_run.py $SRC {ALVO} {P}/out/{nome}.wav"


# (nome, dependências, comando, limite em s, saídas para baixar)
JOBS = [
    ("sep", ["OK_sep", "OK_apt"], SEP, 600, ["out/renan5_voz.wav", "out/renan5_fundo.wav", "out/renan30_voz.wav", "out/renan30_fundo.wav"]),
    ("seedvc5", ["OK_vc", "OK_apt", "~job:sep"], seedvc("renan5_voz_dono_seedvc_bruto", SRC5), 900, ["out/renan5_voz_dono_seedvc_bruto.wav"]),
    ("seedvc30", ["OK_vc", "OK_apt", "~job:sep"], seedvc("renan30_voz_dono_seedvc_bruto", SRC30), 900, ["out/renan30_voz_dono_seedvc_bruto.wav"]),
    ("voz5_pad", ["job:seedvc5"], f"ffmpeg -nostdin -y -v error -i {VOZ5} -af apad -t 5 -ac 1 -ar 44100 {P}/out/renan5_voz_dono_5s.wav", 60, []),
    ("tao_medico480_x2", ["OK_tao", "OK_pose", "OK_dl_tao", "OK_dl_gpen1024", "OK_apt"],
     f"{TAO} --scale 2 --input {P}/in/medico480_25.mp4 --audio {P}/in/renan5.wav --output {P}/out/tao_medico480_x2.mp4", 1200, ["out/tao_medico480_x2.mp4"]),
    ("tao_medico1080_x1", ["OK_tao", "OK_pose", "OK_dl_tao", "OK_apt"],
     f"{TAO} --scale 1 --input {P}/in/medico1080_25.mp4 --audio {P}/in/renan5.wav --output {P}/out/tao_medico1080_x1.mp4", 1200, ["out/tao_medico1080_x1.mp4"]),
    ("tb_medico480", ["OK_tb", "OK_dl_tb", "OK_apt"],
     f"{TB} --video {P}/in/medico480_25.mp4 --audio {P}/in/renan5.wav --sample-name tb_medico480", 900, ["out/tb/tb_medico480_tbdub.mp4"]),
    ("tb_medico1080", ["OK_tb", "OK_dl_tb", "OK_apt"],
     f"{TB} --video {P}/in/medico1080_25.mp4 --audio {P}/in/renan5.wav --sample-name tb_medico1080", 900, ["out/tb/tb_medico1080_tbdub.mp4"]),
    ("cb5", ["OK_cb", "OK_apt", "~job:sep"], chatterbox("renan5_voz_dono_chatterbox_bruto", SRC5), 600, ["out/renan5_voz_dono_chatterbox_bruto.wav"]),
    ("cb30", ["OK_cb", "OK_apt", "~job:sep"], chatterbox("renan30_voz_dono_chatterbox_bruto", SRC30), 600, ["out/renan30_voz_dono_chatterbox_bruto.wav"]),
    ("tao_medico480_x1", ["OK_tao", "OK_pose", "OK_dl_tao", "OK_apt", "FAIL_dl_gpen1024"],
     f"{TAO} --scale 1 --input {P}/in/medico480_25.mp4 --audio {P}/in/renan5.wav --output {P}/out/tao_medico480_x1.mp4", 1200, ["out/tao_medico480_x1.mp4"]),
    ("tao_medico1080_voz", ["OK_tao", "OK_pose", "OK_dl_tao", "job:voz5_pad"],
     f"{TAO} --scale 1 --input {P}/in/medico1080_25.mp4 --audio {P}/out/renan5_voz_dono_5s.wav --output {P}/out/tao_medico1080_voz.mp4", 1200, ["out/tao_medico1080_voz.mp4"]),
    ("tb_medico1080_voz", ["OK_tb", "OK_dl_tb", "job:voz5_pad"],
     f"{TB} --video {P}/in/medico1080_25.mp4 --audio {P}/out/renan5_voz_dono_5s.wav --sample-name tb_medico1080_voz", 900, ["out/tb/tb_medico1080_voz_tbdub.mp4"]),
    ("tao_bar480_x2", ["OK_tao", "OK_pose", "OK_dl_tao", "OK_dl_gpen1024", "OK_apt"],
     f"{TAO} --scale 2 --input {P}/in/bar480_25.mp4 --audio {P}/in/renan5.wav --output {P}/out/tao_bar480_x2.mp4", 1200, ["out/tao_bar480_x2.mp4"]),
    ("tao_bar480_x1", ["OK_tao", "OK_pose", "OK_dl_tao", "OK_apt", "FAIL_dl_gpen1024"],
     f"{TAO} --scale 1 --input {P}/in/bar480_25.mp4 --audio {P}/in/renan5.wav --output {P}/out/tao_bar480_x1.mp4", 1200, ["out/tao_bar480_x1.mp4"]),
    ("tb_bar480", ["OK_tb", "OK_dl_tb", "OK_apt"],
     f"{TB} --video {P}/in/bar480_25.mp4 --audio {P}/in/renan5.wav --sample-name tb_bar480", 900, ["out/tb/tb_bar480_tbdub.mp4"]),
    ("tao_medico480_x2_voz", ["OK_tao", "OK_pose", "OK_dl_tao", "OK_dl_gpen1024", "job:voz5_pad"],
     f"{TAO} --scale 2 --input {P}/in/medico480_25.mp4 --audio {P}/out/renan5_voz_dono_5s.wav --output {P}/out/tao_medico480_x2_voz.mp4", 1200, ["out/tao_medico480_x2_voz.mp4"]),
    ("tb_medico480_voz", ["OK_tb", "OK_dl_tb", "job:voz5_pad"],
     f"{TB} --video {P}/in/medico480_25.mp4 --audio {P}/out/renan5_voz_dono_5s.wav --sample-name tb_medico480_voz", 900, ["out/tb/tb_medico480_voz_tbdub.mp4"]),
    ("seedvc5_44k", ["OK_vc", "~job:sep"], seedvc("renan5_voz_dono_seedvc44k_bruto", SRC5, "--f0-condition True --auto-f0-adjust True"), 600, ["out/renan5_voz_dono_seedvc44k_bruto.wav"]),
    ("semelhanca", ["OK_vc", "~job:seedvc5", "~job:seedvc30", "~job:cb5", "~job:cb30", "~job:seedvc5_44k"],
     f"{P}/v_vc/bin/python {P}/semelhanca.py --alvo {P}/in/alvo_dono_teste.wav --ref {ALVO} --saida {P}/out/voz_medidas.json", 300, ["out/voz_medidas.json"]),
]
TB = TB.replace("{P}", P)
JOBS = [(n, d, c.replace("{P}", P), t, s) for n, d, c, t, s in JOBS]


def estado_dep(dep: str, feitos: dict) -> str:
    """'ok', 'esperando' ou 'falhou'."""
    if dep.startswith("~job:"):
        n = dep[5:]
        return "ok" if n in feitos else "esperando"
    if dep.startswith("job:"):
        n = dep[4:]
        if n not in feitos:
            return "esperando"
        return "ok" if feitos[n]["status"] == "ok" else "falhou"
    if dep.startswith("FAIL_"):  # dependência invertida: só roda se aquela parte FALHOU
        if (W / dep).exists():
            return "ok"
        return "falhou" if (W / ("OK_" + dep[5:])).exists() else "esperando"
    if (W / dep).exists():
        return "ok"
    if (W / ("FAIL_" + dep[3:])).exists() or ((W / "SETUP_FIM").exists() and dep.startswith("OK_")):
        return "falhou"
    return "esperando"


def salvar(feitos: dict, atual: str | None) -> None:
    (OUT / "fila.json").write_text(json.dumps({"agora": int(time.time()), "rodando": atual, "feitos": feitos}, indent=1))


def main() -> None:
    OUT.mkdir(exist_ok=True)
    feitos: dict = {}
    pendentes = list(JOBS)
    salvar(feitos, None)
    while pendentes:
        if (W / "PARAR").exists():
            break
        escolhido = None
        for job in list(pendentes):
            nome, deps, cmd, limite, saidas = job
            est = [estado_dep(d, feitos) for d in deps]
            if "falhou" in est:
                feitos[nome] = {"status": "pulado", "motivo": [d for d, e in zip(deps, est, strict=True) if e == "falhou"]}
                pendentes.remove(job)
                salvar(feitos, None)
                continue
            if all(e == "ok" for e in est):
                escolhido = job
                break
        if escolhido is None:
            if pendentes:
                time.sleep(5)
            continue
        pendentes.remove(escolhido)
        nome, deps, cmd, limite, saidas = escolhido
        salvar(feitos, nome)
        t0 = time.time()
        with open(OUT / f"{nome}.log", "w") as log:
            log.write(f"$ {cmd}\n")
            log.flush()
            proc = subprocess.Popen(["bash", "-c", cmd], stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
                                    env={**os.environ, "HF_HUB_ENABLE_HF_TRANSFER": "0", "PYTHONUNBUFFERED": "1"})
            try:
                rc = proc.wait(timeout=limite)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                rc = "tempo_esgotado"
        t1 = time.time()
        ok = rc == 0 and all((W / s).exists() for s in saidas)
        feitos[nome] = {"status": "ok" if ok else "falhou", "rc": rc, "inicio": int(t0), "fim": int(t1),
                        "segundos": round(t1 - t0, 1), "saidas": saidas}
        (OUT / f"{nome}.{'ok' if ok else 'fail'}").write_text(str(rc))
        salvar(feitos, None)
    salvar(feitos, None)
    (OUT / "FILA_FIM").write_text("fim")


if __name__ == "__main__":
    main()

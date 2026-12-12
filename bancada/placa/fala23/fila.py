# ruff: noqa: E501
"""Fila da prova 23 (P4, fala nova), roda DENTRO da máquina (python3 do sistema, só biblioteca padrão).

Escolhe sempre o primeiro trabalho da lista (ordem de prioridade) cujas dependências estão prontas; um por vez.
Dependências: "OK_x" parte da instalação pronta (FAIL_x = desistiu); "job:n" n terminou com sucesso; "~job:n" n terminou.
Grava out/<nome>.log, out/fila.json (estado) e out/FILA_FIM. Para com o arquivo /root/prova/PARAR.
Pula o trabalho se faltarem menos de 4 min para o prazo (arquivo prazo_epoch gravado pelo orquestrador).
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
CLI = f"cd {P} && python3 {P}/cliente23.py"
NOS = ("for i in $(seq 1 60); do curl -s -m 5 127.0.0.1:8188/object_info | python3 -c \"import sys,json;d=json.load(sys.stdin);"
       "need=['MultiTalkModelLoader','WanVideoSampler','WanVideoImageToVideoMultiTalk','MultiTalkWav2VecEmbeds','FabricaCarregarAudio','FabricaSalvarVideo'];"
       "miss=[k for k in need if k not in d];print('faltam',miss);sys.exit(1 if miss else 0)\" && exit 0; sleep 5; done; tail -n 60 /root/prova/comfy.log; exit 1")
PESOS = ["OK_dl_wan", "OK_dl_it", "OK_dl_t5", "OK_dl_vae", "OK_dl_lora", "OK_dl_clip", "OK_dl_w2v"]

# (nome, dependências, comando, limite em s, saídas para baixar)
WHISPER = (f"mkdir -p {P}/aud && tar xzf {P}/in/audios_p3.tgz -C {P}/aud && cp {P}/in/fala_nova.wav {P}/aud/ && "
           f"(HF_HOME=/root/hfcache nohup {P}/v_w/bin/python {P}/whisper22.py {P}/aud {P}/out/whisper.json > {P}/out/whisper_run.log 2>&1; "
           f"touch {P}/out/WHISPER_FIM) > /dev/null 2>&1 &")
JOBS = [
    ("whisper", ["OK_whisper"], WHISPER, 60, []),
    ("servidor", ["OK_pip", "OK_apt"], f"bash {P}/servidor.sh; {NOS}", 360, []),
    ("v2v_i2", ["job:servidor", *PESOS], f"{CLI} --modo v2v --nome p4_v2v_i2 --inicio 2", 1200, ["out/p4_v2v_i2.mp4", "out/p4_v2v_i2.json"]),
    ("i2v", ["job:servidor", *PESOS], f"{CLI} --modo i2v --nome p4_i2v", 1200, ["out/p4_i2v.mp4", "out/p4_i2v.json"]),
    ("v2v_i1", ["job:servidor", *PESOS], f"{CLI} --modo v2v --nome p4_v2v_i1 --inicio 1", 1200, ["out/p4_v2v_i1.mp4", "out/p4_v2v_i1.json"]),
    ("v2v_controle", ["job:servidor", *PESOS], f"{CLI} --modo v2v --nome p4_v2v_controle --inicio 2 --audio in/audio_original.wav", 1200,
     ["out/p4_v2v_controle.mp4", "out/p4_v2v_controle.json"]),
    ("whisper_fim", ["~job:whisper", "~job:v2v_controle"], f"for i in $(seq 1 100); do [ -f {P}/out/WHISPER_FIM ] && break; sleep 3; done; ls {P}/out/whisper.json",
     330, ["out/whisper.json", "out/whisper_run.log"]),
]


def restante_min() -> float:
    try:
        return (float((W / "prazo_epoch").read_text().strip()) - time.time()) / 60
    except (OSError, ValueError):
        return 999.0


def estado_dep(dep: str, feitos: dict) -> str:
    if dep.startswith("~job:"):
        return "ok" if dep[5:] in feitos else "esperando"
    if dep.startswith("job:"):
        n = dep[4:]
        if n not in feitos:
            return "esperando"
        return "ok" if feitos[n]["status"] == "ok" else "falhou"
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
    env = {**os.environ, "HF_HOME": "/root/hfcache", "HF_HUB_ENABLE_HF_TRANSFER": "0", "PYTHONUNBUFFERED": "1"}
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
                if restante_min() < 4:
                    feitos[nome] = {"status": "pulado", "motivo": [f"sem tempo ({restante_min():.1f} min)"]}
                    pendentes.remove(job)
                    salvar(feitos, None)
                    continue
                escolhido = job
                break
        if escolhido is None:
            if pendentes:
                time.sleep(3)
            continue
        pendentes.remove(escolhido)
        nome, deps, cmd, limite, saidas = escolhido
        salvar(feitos, nome)
        t0 = time.time()
        limite = int(min(limite, max(60, (restante_min() - 2) * 60)))
        with open(OUT / f"{nome}.log", "w") as log:
            log.write(f"$ {cmd}\n")
            log.flush()
            proc = subprocess.Popen(["bash", "-c", cmd], stdout=log, stderr=subprocess.STDOUT, start_new_session=True, env=env)
            try:
                rc = proc.wait(timeout=limite)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                rc = "tempo_esgotado"
        t1 = time.time()
        presentes = [s for s in saidas if (W / s).exists()]
        ok = rc == 0 and (len(presentes) > 0 or not saidas)
        feitos[nome] = {"status": "ok" if ok else "falhou", "rc": rc, "inicio": int(t0), "fim": int(t1),
                        "segundos": round(t1 - t0, 1), "saidas": presentes}
        salvar(feitos, None)
    salvar(feitos, None)
    (OUT / "FILA_FIM").write_text("fim")


if __name__ == "__main__":
    main()

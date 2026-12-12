# ruff: noqa: E501
"""Fila da prova 22 (P3, vozes), roda DENTRO da máquina (python3 do sistema, só biblioteca padrão).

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
VC = f"cd {P}/seedvc && {P}/v_vc/bin/python {P}/vc_run.py"
F0 = "--f0-condition True --auto-f0-adjust True --semi-tone-shift 0"


def seedvc(nome: str, alvo: str, extra: str) -> str:
    return (f"rm -rf {P}/out/{nome}_dir; {VC} --source {P}/in/renan30.wav --target {P}/in/alvo_{alvo}.wav --output {P}/out/{nome}_dir "
            f"--diffusion-steps 50 --length-adjust 1.0 --inference-cfg-rate 0.5 --fp16 True {extra} && cp {P}/out/{nome}_dir/*.wav {P}/out/{nome}.wav")


def tts(env: str, motor: str) -> str:
    return f"cd {P} && {P}/{env}/bin/python {P}/tts22.py {motor}"


ESCOLHA_REF = (f"cd {P} && python3 - <<'PY'\n"
               "import json, shutil, pathlib\n"
               "W = pathlib.Path('/root/prova')\n"
               "tx = json.loads((W/'in/textos.json').read_text(encoding='utf-8'))\n"
               "v = W/'out/vox_ref_1.wav'\n"
               "if v.exists() and v.stat().st_size > 100000:\n"
               "    shutil.copy(v, W/'in/ref_voz.wav'); shutil.copy(v, W/'in/alvo_vox.wav'); print('ref = VoxCPM2 por descrição (tomada 1)')\n"
               "else:\n"
               "    shutil.copy(W/'in/alvo_george.wav', W/'in/ref_voz.wav'); tx['ref'] = tx['ref_george']\n"
               "    (W/'in/textos.json').write_text(json.dumps(tx, ensure_ascii=False), encoding='utf-8'); print('ref = George (reserva)')\n"
               "PY")
THIAGO = f"cp $(ls /root/hfcache/hub/models--Zyphra--ZONOS3-Mini/snapshots/*/gguf/voices/Portuguese/Thiago*.embedding.npy | head -n 1) {P}/in/zonos_thiago.npy 2>/dev/null; "
ZONOS = f"{THIAGO}cd {P}/zonos && uv run --locked --package zonos3 python {P}/zonos22.py"
CLONES = ["~job:vox_clone", "~job:qwen_clone", "~job:moss_clone", "~job:zonos"]
VCS = ["~job:vc44_george", "~job:vc44_vox", "~job:vc44_dono", "~job:vc22_george"]

# (nome, dependências, comando, limite em s, saídas para baixar)
JOBS = [
    ("vox_ref", ["OK_vox", "OK_dl_vox"], tts("v_vox", "vox_ref"), 600, ["out/vox_ref_1.wav", "out/vox_ref_2.wav", "out/vox_ref_tempos.json"]),
    ("ref_escolha", ["~job:vox_ref"], ESCOLHA_REF, 60, ["in/ref_voz.wav", "in/textos.json"]),
    ("vc44_george", ["OK_vc"], seedvc("vc44_george", "george", F0), 600, ["out/vc44_george.wav"]),
    ("vox_clone", ["OK_vox", "OK_dl_vox", "job:ref_escolha"], tts("v_vox", "vox_clone"), 900,
     [f"out/vox_clone_{t}_{k}.wav" for t in ("t1", "t2") for k in (1, 2)] + [f"out/vox_clone_p4_{k}.wav" for k in (1, 2, 3)] + ["out/vox_clone_tempos.json"]),
    ("qwen_design", ["OK_qwen", "OK_dl_qwend"], tts("v_qwen", "qwen_design"), 900,
     [f"out/qwen_design_{t}_{k}.wav" for t in ("t1", "t2") for k in (1, 2)] + [f"out/qwen_design_p4_{k}.wav" for k in (1, 2, 3)] + ["out/qwen_design_tempos.json"]),
    ("vc44_vox", ["OK_vc", "job:ref_escolha"], seedvc("vc44_vox", "vox", F0), 400, ["out/vc44_vox.wav"]),
    ("vc44_dono", ["OK_vc"], seedvc("vc44_dono", "dono", F0), 400, ["out/vc44_dono.wav"]),
    ("vc22_george", ["OK_vc"], seedvc("vc22_george", "george", ""), 400, ["out/vc22_george.wav"]),
    ("qwen_clone", ["OK_qwen", "OK_dl_qwenb", "job:ref_escolha"], tts("v_qwen", "qwen_clone"), 900,
     [f"out/qwen_clone_{t}_{k}.wav" for t in ("t1", "t2") for k in (1, 2)] + ["out/qwen_clone_tempos.json"]),
    ("moss_clone", ["OK_moss", "OK_dl_moss", "OK_dl_mosstok", "job:ref_escolha"], tts("v_moss", "moss_clone"), 900,
     [f"out/moss_clone_{t}_{k}.wav" for t in ("t1", "t2") for k in (1, 2)] + ["out/moss_clone_tempos.json"]),
    ("zonos", ["OK_zonos", "OK_dl_zonos", "job:ref_escolha"], ZONOS, 900,
     [f"out/zonos_{v}_{t}_{k}.wav" for v in ("clone", "thiago") for t in ("t1", "t2") for k in (1, 2)] + ["out/zonos_tempos.json"]),
    ("vox_design", ["OK_vox", "OK_dl_vox", "~job:vox_clone"], tts("v_vox", "vox_design"), 600,
     [f"out/vox_design_{t}_{k}.wav" for t in ("t1", "t2") for k in (1, 2)] + ["out/vox_design_tempos.json"]),
    ("sem", ["OK_vc", *VCS, *CLONES], f"cd {P} && {P}/v_vc/bin/python {P}/semelhanca22.py", 300, ["out/semelhanca.json"]),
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

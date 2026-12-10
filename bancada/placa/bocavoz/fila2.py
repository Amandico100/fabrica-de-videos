# ruff: noqa: E501
"""Repescagem: espera a fila principal acabar e roda de novo testes que falharam por defeito nosso
(ex.: `FILES` faltando no pose.py substituto). Os testes ganham nome novo (sufixo `_b`) para o
acompanhamento local baixá-los; o estado continua em out/fila.json e o fim em out/FILA_FIM.
Uso: nohup python3 fila2.py tao_medico480_x2 tao_medico1080_x1 > out/fila2.out 2>&1 &
(antes, criar out/FILA_FIM como PASTA para a fila principal não sinalizar o fim)
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time

sys.path.insert(0, "/root/prova")
import fila  # noqa: E402

nomes = sys.argv[1:]
while subprocess.run(["pgrep", "-f", "python3 fila.py"], capture_output=True).returncode == 0:
    time.sleep(5)
estado = json.loads((fila.OUT / "fila.json").read_text())
feitos = estado["feitos"]
for nome, _deps, cmd, limite, saidas in fila.JOBS:
    if nome not in nomes:
        continue
    novo = nome + "_b"
    fila.salvar(feitos, novo)
    t0 = time.time()
    with open(fila.OUT / f"{novo}.log", "w") as log:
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
    ok = rc == 0 and all((fila.W / s).exists() for s in saidas)
    feitos[novo] = {"status": "ok" if ok else "falhou", "rc": rc, "inicio": int(t0), "fim": int(t1),
                    "segundos": round(t1 - t0, 1), "saidas": saidas}
    fila.salvar(feitos, None)
    if (fila.W / "PARAR").exists():
        break
p = fila.OUT / "FILA_FIM"
if p.is_dir():
    p.rmdir()
p.write_text("fim")

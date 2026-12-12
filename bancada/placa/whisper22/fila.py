"""Fila mínima da medida de transcrição (prova 22): um trabalho só. Roda DENTRO da máquina (python3 do sistema)."""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

W = Path("/root/prova")
OUT = W / "out"


def salvar(feitos: dict, atual) -> None:
    (OUT / "fila.json").write_text(json.dumps({"agora": int(time.time()), "rodando": atual, "feitos": feitos}, indent=1))


def main() -> None:
    OUT.mkdir(exist_ok=True)
    feitos: dict = {}
    salvar(feitos, None)
    while not ((W / "OK_w").exists() and (W / "OK_dl").exists()):
        if list(W.glob("FAIL_*")) or (W / "PARAR").exists():
            feitos["whisper"] = {"status": "pulado", "motivo": [p.name for p in W.glob("FAIL_*")]}
            salvar(feitos, None)
            (OUT / "FILA_FIM").write_text("fim")
            return
        time.sleep(3)
    salvar(feitos, "whisper")
    t0 = time.time()
    cmd = f"mkdir -p {W}/aud; tar --no-same-owner -xzf {W}/in/audios_p3.tgz -C {W}/aud; cp {W}/in/fala_nova.wav {W}/aud/; ls {W}/aud | wc -l; {W}/v_w/bin/python {W}/whisper22.py {W}/aud {W}/out/whisper.json"
    with open(OUT / "whisper.log", "w") as log:
        rc = subprocess.run(["bash", "-c", cmd], stdout=log, stderr=subprocess.STDOUT,
                            env={**os.environ, "HF_HOME": "/root/hfcache"}, timeout=1200).returncode
    ok = rc == 0 and (OUT / "whisper.json").exists()
    feitos["whisper"] = {"status": "ok" if ok else "falhou", "rc": rc, "segundos": round(time.time() - t0, 1),
                         "saidas": (["out/whisper.json"] if (OUT / "whisper.json").exists() else []) + ["out/whisper.log"]}
    salvar(feitos, None)
    (OUT / "FILA_FIM").write_text("fim")


if __name__ == "__main__":
    main()

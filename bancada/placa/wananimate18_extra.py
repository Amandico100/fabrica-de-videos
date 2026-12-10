# ruff: noqa: E501  (script de bancada: comandos de shell longos ficam numa linha só, de propósito)
"""Prova 18-A, encaixe pedido no meio da sessão: médico a 30 qps em DOIS trechos independentes de 77 quadros
(sem janelas de contexto), os dois a partir da mesma imagem-base, emendados depois. Mede se sai por ~2× o tempo
dos 16 qps (as janelas custaram 4,4×).

Não cria nem apaga máquina (quem apaga é o orquestrador `wananimate18_prova.py`). Espera a rodada de 24 qps
terminar, põe os dois trechos na fila do ComfyUI (ficam antes do SCAIL-2), baixa, emenda, recoloca a voz e mede.
Uso: PYTHONIOENCODING=utf-8 python bancada/placa/wananimate18_extra.py <pod_id>
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contextlib

import wananimate18_prova as w18  # noqa: E402
import wananimate_prova as wp  # noqa: E402
from joyai11_prova import baixar, log  # noqa: E402
from wananimate_prova import ex_seguro, subir_partes  # noqa: E402

P = w18.P
W = "/root/prova"
FF = wp.FFMPEG / "ffmpeg.exe"
TRECHOS = ["medico_30qps_2seg_s1", "medico_30qps_2seg_s2"]


def main():
    pid = sys.argv[1]
    s: dict = {"pod_id": pid, "inicio": time.strftime("%H:%M:%S"), "trechos": {}}
    arq = P / "sessao_30qps_2seg.json"

    def salvar():
        arq.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")

    for n in ("guia_medico_30_s1.mp4", "guia_medico_30_s2.mp4"):
        subir_partes(pid, P / n, f"{W}/in/{n}")
    log("trechos do guia a 30 qps enviados")
    t0 = time.time()
    while time.time() - t0 < 40 * 60:
        if "status=" in ex_seguro(pid, f"cat {W}/out/medico_24qps.done 2>/dev/null"):
            break
        time.sleep(15)
    ps = 1.0
    with contextlib.suppress(OSError, ValueError):
        ps = float(json.loads((P / "sessao.json").read_text(encoding="utf-8")).get("pose_strength_escolhido") or 1.0)
    s["pose_strength"] = ps
    base = (f"--ref in/ref_medico.jpg --texto in/texto_v2_medico.txt --texto-pose in/texto_pose_medico.txt --passos 4 --cache cpu "
            f"--seed 42 --pose-strength {ps} --quadros 77 --fps 30")
    cmd = " ; ".join(f"(nohup python cliente_v2.py --nome {n} {base} --guia in/guia_medico_30_s{i + 1}.mp4 > out/{n}.cliente.log 2>&1 &) ; sleep 3"
                     for i, n in enumerate(TRECHOS))
    ex_seguro(pid, f"cd {W} && {cmd}")
    s["fila_em"] = time.strftime("%H:%M:%S")
    log(f"dois trechos na fila (pose_strength {ps})")
    salvar()
    for n in TRECHOS:
        t1 = time.time()
        while time.time() - t1 < 30 * 60 and "status=" not in ex_seguro(pid, f"cat {W}/out/{n}.done 2>/dev/null"):
            time.sleep(15)
        r: dict = {}
        if baixar(pid, f"{W}/out/{n}.json", P / "bruto" / f"{n}.json"):
            r = json.loads((P / "bruto" / f"{n}.json").read_text(encoding="utf-8"))
            r.pop("log_trecho", None)
        r["ok"] = r.get("status") == "success" and baixar(pid, f"{W}/out/{n}.mp4", P / "bruto" / f"{n}_bruto.mp4")
        s["trechos"][n] = r
        log(f"{n}: " + json.dumps({k: r.get(k) for k in ("status", "execucao_s", "amostragem_s", "vram_pico_mib")}, ensure_ascii=False))
        salvar()
    if all(s["trechos"][n].get("ok") for n in TRECHOS):
        lst = P / "bruto" / "lista_30qps_2seg.txt"
        lst.write_text("".join(f"file '{(P / 'bruto' / f'{n}_bruto.mp4').as_posix()}'\n" for n in TRECHOS), encoding="utf-8")
        emenda = P / "bruto" / "medico_30qps_2seg_bruto.mp4"
        subprocess.run([str(FF), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "libx264", "-crf", "12",
                        "-pix_fmt", "yuv420p", "-r", "30", str(emenda)], check=True)
        s["ffprobe_final"] = wp.finalizar_local(emenda, "medico", P / "medico_30qps_2seg.mp4")
        s["execucao_total_s"] = round(sum(s["trechos"][n].get("execucao_s") or 0 for n in TRECHOS), 2)
        s["placa_s_por_s_video"] = round(s["execucao_total_s"] / (154 / 30), 1)
        salvar()
        w18.medir("medico_30qps_2seg", "medico", w18.P16 / "base_medico.png").wait(timeout=1200)
        # quadros em volta da emenda (76 e 77) para olhar a costura
        subprocess.run([str(FF), "-y", "-loglevel", "error", "-i", str(emenda), "-vf", "select='between(n\\,74\\,79)',scale=320:-2,tile=6x1",
                        "-frames:v", "1", str(P / "emenda_30qps_2seg.jpg")])
    s["fim"] = time.strftime("%H:%M:%S")
    salvar()


if __name__ == "__main__":
    main()

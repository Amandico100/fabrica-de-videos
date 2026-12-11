# ruff: noqa: E501
"""Fila da prova 19 (camadas + extra de voz), roda DENTRO da máquina (python3 do sistema, só biblioteca padrão).

Escolhe sempre o primeiro trabalho da lista (ordem de prioridade) cujas dependências estão prontas; um por vez.
Dependências: "OK_x" parte da instalação pronta (FAIL_x = desistiu); "job:n" n terminou com sucesso; "~job:n" n terminou.
Grava out/<nome>.log, out/fila.json (estado) e out/FILA_FIM. Para com o arquivo /root/prova/PARAR.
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
CLI = f"cd {P} && python3 cliente.py"
VC = f"cd {P}/seedvc && {P}/v_vc/bin/python {P}/vc_run.py"
REF = f"{P}/in/voz_ia_ref.wav"


def seedvc(n: str) -> str:
    nome = f"{n}_voz_dono_ia_bruto"
    return (f"rm -rf {P}/out/{nome}_dir; {VC} --source {P}/in/{n}.wav --target {REF} --output {P}/out/{nome}_dir "
            f"--diffusion-steps 30 --length-adjust 1.0 --inference-cfg-rate 0.7 --fp16 True && cp {P}/out/{nome}_dir/*.wav {P}/out/{nome}.wav")


# (nome, dependências, comando, limite em s, saídas)
JOBS = [
    ("prep", ["OK_comfy"], f"cd {P} && python3 preparar.py in/personagem_bruto.mp4", 300, ["in/personagem_1080.mp4", "in/personagem_576.mp4"]),
    ("servidor", ["OK_comfy"], f"bash {P}/servidor.sh", 420, []),
    ("sam_man", ["job:servidor", "job:prep", "OK_sam"], f"{CLI} sam --nome sam_man --alvo man --video in/personagem_1080.mp4", 600, ["out/sam_man.npz"]),
    ("sam_mesa", ["job:servidor", "job:prep", "OK_sam"], f"{CLI} sam --nome sam_mesa --alvo table --limiar 0.4 --video in/personagem_1080.mp4", 600, ["out/sam_mesa.npz"]),
    ("biref", ["job:servidor", "job:prep", "OK_biref"], f"{CLI} biref --nome biref_hr --res 2048 --video in/personagem_1080.mp4", 900, ["out/biref_hr.npz"]),
    ("rvm", ["job:prep", "OK_rvm"], f"cd {P} && python3 rvm_run.py --video in/personagem_1080.mp4 --nome rvm", 400, ["out/rvm.npz"]),
    ("vc5", ["OK_vc"], seedvc("renan5"), 420, ["out/renan5_voz_dono_ia_bruto.wav"]),
    ("vc30", ["OK_vc", "~job:vc5"], seedvc("renan30"), 300, ["out/renan30_voz_dono_ia_bruto.wav"]),
    ("vc_sem", ["OK_vc", "~job:vc5", "~job:vc30"], f"{P}/v_vc/bin/python {P}/semelhanca.py --alvo {REF} --ref {REF} --saida {P}/out/voz_ia_medidas.json", 240, ["out/voz_ia_medidas.json"]),
    ("wan_s42", ["job:servidor", "OK_wan"], f"{CLI} wan --nome fundo_s42 --seed 42 --w 720 --h 1280 --liberar", 1500, ["out/fundo_s42.mp4"]),
    ("fvsr_personagem", ["job:servidor", "job:prep", "OK_fvsr"], f"{CLI} fvsr --nome personagem_fvsr --video in/personagem_576.mp4 --w 576 --h 1024 --escala 2 --liberar", 720, ["out/personagem_fvsr.mp4"]),
    ("wan_s7", ["job:servidor", "OK_wan", "~job:wan_s42"], f"{CLI} wan --nome fundo_s7 --seed 7 --w 720 --h 1280 --res-arquivo wan2_res --liberar", 1500, ["out/fundo_s7.mp4"]),
    ("fvsr_fundo", ["job:wan_s42", "job:fvsr_personagem"],
     f"cd {P} && python3 preparar.py reduzir out/fundo_s42.mp4 in/fundo_s42_576.mp4 576 1024 && {CLI} fvsr --nome fundo_s42_fvsr --video in/fundo_s42_576.mp4 --w 576 --h 1024 --escala 2 --liberar", 600, ["out/fundo_s42_fvsr.mp4"]),
]


def restante_min() -> float:
    """Minutos até o prazo que o orquestrador gravou (prazo_epoch), já descontada a folga para baixar e apagar."""
    try:
        return (float((W / "prazo_epoch").read_text().strip()) - time.time()) / 60 - 9
    except (OSError, ValueError):
        return 999.0


def decidir(nome: str, feitos: dict) -> bool:
    """Tarefas opcionais do fim: escolhe a resolução da 2ª semente ou pula, conforme o tempo que resta."""
    r = restante_min()
    if nome == "wan_s7":
        t720 = (feitos.get("wan_s42", {}).get("segundos") or 700) / 60
        if r >= t720 + 1:
            return True
        if r >= t720 * 0.45 + 1:
            (W / "wan2_res").write_text("480 832")
            return True
        return False
    if nome == "fvsr_fundo":
        t = (feitos.get("fvsr_personagem", {}).get("segundos") or 300) / 60
        return r >= t + 1
    return r >= 2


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
    while pendentes:
        if (W / "PARAR").exists():
            break
        escolhido = None
        for job in list(pendentes):
            nome, deps, cmd, limite, saidas = job
            if (W / f"PULAR_{nome}").exists():
                feitos[nome] = {"status": "pulado", "motivo": ["pedido do orquestrador"]}
                pendentes.remove(job)
                continue
            est = [estado_dep(d, feitos) for d in deps]
            if "falhou" in est:
                feitos[nome] = {"status": "pulado", "motivo": [d for d, e in zip(deps, est, strict=True) if e == "falhou"]}
                pendentes.remove(job)
                salvar(feitos, None)
                continue
            if all(e == "ok" for e in est):
                if not decidir(nome, feitos):
                    feitos[nome] = {"status": "pulado", "motivo": [f"sem tempo ({restante_min():.1f} min úteis)"]}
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
        with open(OUT / f"{nome}.log", "w") as log:
            log.write(f"$ {cmd}\n")
            log.flush()
            proc = subprocess.Popen(["bash", "-c", cmd], stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
                                    env={**os.environ, "HF_HUB_ENABLE_HF_TRANSFER": "0", "PYTHONUNBUFFERED": "1"})
            try:
                rc = proc.wait(timeout=limite)
            except subprocess.TimeoutExpired:
                if nome != "servidor":
                    os.killpg(proc.pid, signal.SIGKILL)
                    if nome.startswith(("wan", "fvsr", "sam", "biref")):  # tira a tarefa presa da fila do ComfyUI
                        subprocess.run("curl -s -X POST 127.0.0.1:8188/interrupt; curl -s -X POST -H 'Content-Type: application/json' -d '{\"clear\":true}' 127.0.0.1:8188/queue",
                                       shell=True, timeout=20)
                rc = "tempo_esgotado"
        t1 = time.time()
        ok = rc == 0 and all((W / s).exists() for s in saidas)
        feitos[nome] = {"status": "ok" if ok else "falhou", "rc": rc, "inicio": int(t0), "fim": int(t1),
                        "segundos": round(t1 - t0, 1), "saidas": saidas}
        salvar(feitos, None)
    salvar(feitos, None)
    (OUT / "FILA_FIM").write_text("fim")


if __name__ == "__main__":
    main()

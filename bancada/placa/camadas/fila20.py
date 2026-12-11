# ruff: noqa: E501
"""Fila da prova 20 (só recortes, 121 quadros a 24 qps), roda DENTRO da máquina. Reaproveita a fila da prova 19
(fila.py) trocando só a lista de tarefas. Uso: nohup python3 fila20.py > out/fila.out 2>&1 &
"""

import fila

P = fila.P
CLI = fila.CLI
V = "--video in/personagem_1080.mp4"
fila.JOBS = [
    ("prep", ["OK_comfy"], f"cd {P} && python3 preparar.py in/personagem_bruto.mp4", 300, ["in/personagem_1080.mp4"]),
    ("servidor", ["OK_comfy"], f"bash {P}/servidor.sh", 420, []),
    ("sam_man", ["job:servidor", "job:prep", "OK_sam"], f"{CLI} sam --nome sam_man --alvo man {V}", 600, ["out/sam_man.npz"]),
    ("sam_mesa", ["job:servidor", "job:prep", "OK_sam"], f"{CLI} sam --nome sam_mesa --alvo table --limiar 0.4 {V}", 600, ["out/sam_mesa.npz"]),
    ("rvm", ["job:prep", "OK_rvm"], f"cd {P} && python3 rvm_run.py --nome rvm {V}", 400, ["out/rvm.npz"]),
    ("biref1024", ["job:servidor", "job:prep", "OK_biref"], f"{CLI} biref --nome biref_1024 --res 1024 {V}", 600, ["out/biref_1024.npz"]),
    ("biref2048", ["job:servidor", "job:prep", "OK_biref"], f"{CLI} biref --nome biref_2048 --res 2048 {V}", 900, ["out/biref_2048.npz"]),
]

if __name__ == "__main__":
    fila.main()

# ruff: noqa: E501
"""Fila da prova 21 (recorte da geração A, 121 quadros a 24 qps), roda DENTRO da máquina, depois das gerações.
Reaproveita a fila da prova 19 (fila.py) trocando só a lista de tarefas. Na mesma máquina já está o ComfyUI do
Wan-Animate: a tarefa "servidor" derruba esse ComfyUI, troca os nós da fábrica pelos das camadas e sobe de novo.
Os arquivos das camadas sobem com outro nome (cliente_cam.py, fabrica_nodes_cam.py, servidor_cam.sh) para não
colidir com os do Wan-Animate. Uso: nohup python3 fila21.py <nome_da_geracao> > out/fila.out 2>&1 &
"""

import sys

import fila

P = fila.P
CLI = f"cd {P} && python3 cliente_cam.py"
V = "--video in/personagem_1080.mp4"
GER = sys.argv[1] if len(sys.argv) > 1 else "a_so_boca_24qps"
TROCA = (f"kill $(cat {P}/comfy.pid) 2>/dev/null; sleep 6; "
         f"cp {P}/fabrica_nodes_cam.py /root/ComfyUI/custom_nodes/fabrica_nodes/__init__.py && bash {P}/servidor_cam.sh")
fila.JOBS = [
    ("prep", ["OK_comfy"], f"cd {P} && cp out/{GER}.mp4 in/personagem_bruto.mp4 && python3 preparar.py in/personagem_bruto.mp4", 300, ["in/personagem_1080.mp4"]),
    ("servidor", ["OK_comfy", "OK_sam", "OK_biref"], TROCA, 420, []),
    ("sam_man", ["job:servidor", "job:prep", "OK_sam"], f"{CLI} sam --nome sam_man --alvo man {V}", 600, ["out/sam_man.npz"]),
    ("sam_mesa", ["job:servidor", "job:prep", "OK_sam"], f"{CLI} sam --nome sam_mesa --alvo table --limiar 0.4 {V}", 600, ["out/sam_mesa.npz"]),
    ("biref1024", ["job:servidor", "job:prep", "OK_biref"], f"{CLI} biref --nome biref_1024 --res 1024 {V}", 600, ["out/biref_1024.npz"]),
]

if __name__ == "__main__":
    fila.main()

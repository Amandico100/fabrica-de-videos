# ruff: noqa: E501  (script de bancada: comandos de shell longos ficam numa linha só, de propósito)
"""Rodadas do par do MÉDICO encaixadas na sessão `wananimate_prova.py` JÁ LIGADA (pedido do coordenador no meio
da prova: o par novo passou a ser o mais importante).

Não cria nem apaga máquina: quem apaga é o try/finally do orquestrador principal. Este script:
  1. envia, para a placa, as entradas do médico (imagem em JPEG, vídeo-guia a 16 qps sem áudio, textos) e as
     versões novas dos clientes (aceitam --texto), com outros nomes (cliente_p.py, cliente_v2p.py);
  2. espera o resultado da 1ª rodada do Wan-Animate-2 do orquestrador e escolhe a lista:
     v2 funcionou -> médico v2 480, v1 480 (comparação), v2 720, v1 720; senão -> v1 480 e v1 720;
  3. põe as rodadas na fila do ComfyUI (ficam à frente das rodadas que sobraram do orquestrador);
  4. baixa cada resultado assim que fica pronto e recoloca a voz original (dados/insumos/prova16/).
Uso: PYTHONIOENCODING=utf-8 python bancada/placa/wananimate_medico.py <pod_id>
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wananimate_prova as wp  # noqa: E402
from joyai11_prova import baixar, log  # noqa: E402
from wananimate_prova import ex_seguro, subir_partes  # noqa: E402

RAIZ = wp.RAIZ
AQUI = wp.AQUI
P16 = RAIZ / "dados" / "insumos" / "prova16"
W = "/root/prova"
ENTRADAS = ["ref_medico.jpg", "guia_medico_16.mp4", "texto_v2_medico.txt", "texto_pose_medico.txt", "texto_v1_medico.txt"]
G = "--ref in/ref_medico.jpg --guia in/guia_medico_16.mp4"
V2_ARGS = f"{G} --texto in/texto_v2_medico.txt --texto-pose in/texto_pose_medico.txt --passos 10 --cache cpu"
V1_ARGS = f"{G} --texto in/texto_v1_medico.txt --passos 4 --cfg 1 --lora 1.0 --sampler lcm"
ROD_V2 = [("medico_wan2_480", "cliente_v2p.py", f"{V2_ARGS} --w 480 --h 832"),
          ("medico_wan22_480", "cliente_p.py", f"{V1_ARGS} --w 480 --h 832"),
          ("medico_wan2_720", "cliente_v2p.py", f"{V2_ARGS} --w 720 --h 1280"),
          ("medico_wan22_720", "cliente_p.py", f"{V1_ARGS} --w 720 --h 1280")]
ROD_V1 = [("medico_wan22_480", "cliente_p.py", f"{V1_ARGS} --w 480 --h 832"),
          ("medico_wan22_720", "cliente_p.py", f"{V1_ARGS} --w 720 --h 1280")]


def main():
    pid = sys.argv[1]
    wp.ORIGINAL["medico"] = P16 / "renan5_720.mp4"
    s: dict = {"pod_id": pid, "inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "rodadas": {}}
    arq = P16 / "medico_sessao.json"

    def salvar():
        arq.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")

    subir_partes(pid, AQUI / "cliente.py", f"{W}/cliente_p.py")
    subir_partes(pid, AQUI / "cliente_v2.py", f"{W}/cliente_v2p.py")
    for n in ENTRADAS:
        subir_partes(pid, P16 / n, f"{W}/in/{n}")
    ex_seguro(pid, f"cd {W} && sed -i 's/\\r$//' cliente_p.py cliente_v2p.py")
    s["envio_ok"] = time.strftime("%H:%M:%S")
    log("entradas do médico enviadas")
    salvar()

    t0 = time.time()
    st = ""
    while time.time() - t0 < 25 * 60:
        st = ex_seguro(pid, f"cat {W}/out/wan2_medio_480_10p_cache.done 2>/dev/null")
        if "status=" in st:
            break
        time.sleep(20)
    v2_ok = "status=success" in st
    s["v2_funcionou"] = v2_ok
    lista = ROD_V2 if v2_ok else ROD_V1
    log(f"Wan-Animate-2 {'funcionou' if v2_ok else 'NÃO funcionou'} ({st.strip()}); rodadas: {[r[0] for r in lista]}")
    # cada cliente é disparado com 3 s de intervalo, para a ordem da fila do ComfyUI ser a da lista
    cmd = " ; ".join(f"(nohup python {sc} --nome {n} {a} > out/{n}.cliente.log 2>&1 &) ; sleep 3" for n, sc, a in lista)
    ex_seguro(pid, f"cd {W} && {cmd}")
    s["fila_em"] = time.strftime("%H:%M:%S")
    salvar()

    pendentes = [r[0] for r in lista]
    t1 = time.time()
    while pendentes and time.time() - t1 < 60 * 60:
        time.sleep(20)
        for n in list(pendentes):
            d = ex_seguro(pid, f"cat {W}/out/{n}.done 2>/dev/null; test -s {W}/out/{n}.mp4 && echo status=video")
            if "status=" not in d:
                continue
            pendentes.remove(n)
            if ".done" not in d and "status=video" in d and "status=s" not in d.replace("status=video", ""):
                time.sleep(30)  # vídeo apareceu sem o .done: dá tempo de o arquivo terminar de ser gravado
            r: dict = {"modelo": "Wan-Animate-2 distill int8" if "wan2" in n else "Wan2.2-Animate-14B fp8 + lightx2v"}
            try:
                if baixar(pid, f"{W}/out/{n}.json", P16 / "bruto" / f"{n}.json"):
                    r.update(json.loads((P16 / "bruto" / f"{n}.json").read_text(encoding="utf-8")))
                r["ok"] = r.get("status") == "success"
                if not r["ok"] and "fez o vídeo" in ex_seguro(pid, f"test -s {W}/out/{n}.mp4 && echo fez o vídeo"):
                    r["ok"] = True  # o cliente desistiu de esperar, mas o ComfyUI terminou o vídeo
                    r["obs"] = "vídeo pronto sem o json do cliente (tempo de espera esgotado)"
                if r["ok"] and baixar(pid, f"{W}/out/{n}.mp4", P16 / "bruto" / f"{n}_bruto.mp4"):
                    r["ffprobe_final"] = wp.finalizar_local(P16 / "bruto" / f"{n}_bruto.mp4", "medico", P16 / f"{n}.mp4")
                if n == "medico_wan22_480" and r["ok"]:
                    for pref in ("pose", "rosto"):
                        baixar(pid, f"{W}/out/{pref}_guia_medico_16.mp4", P16 / "bruto" / f"{pref}_guia_medico_16.mp4")
            except Exception as e:  # noqa: BLE001
                r["ok"] = False
                r["erro_baixar"] = repr(e)[:500]
            if r.get("ok"):
                r.pop("log_trecho", None)
            s["rodadas"][n] = r
            log(f"{n}: " + json.dumps({k: r.get(k) for k in ("status", "execucao_s", "amostragem_s", "velocidade", "vram_pico_mib", "erro")}, ensure_ascii=False)[:1500])
            salvar()
    s["pendentes_no_fim"] = pendentes
    s["fim"] = time.strftime("%Y-%m-%d %H:%M:%S")
    salvar()


if __name__ == "__main__":
    main()

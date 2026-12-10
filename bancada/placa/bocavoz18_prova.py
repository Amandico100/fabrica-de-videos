# ruff: noqa: E501  (script de bancada: comandos de shell longos ficam numa linha só, de propósito)
"""Prova 18-B com dinheiro: corretor de boca guiado pelo áudio (TaoMate-FVSR, TBDub) + troca de voz
(Seed-VC v1, Chatterbox VC; separação RoFormer) numa placa alugada no RunPod.

Teto US$ 1,30 e 90 min de placa somando tentativas. Placa: RTX A6000 48 GB SECURE (US$ 0,69/h); se
faltar, outra de 48 GB até US$ 0,80/h (SECURE antes de COMMUNITY). Teste de saúde no 1º minuto
(nvidia-smi, multiplicação, download >= 30 MB/s); se falhar, apaga e tenta a próxima.
Travas: stopAt, vigia `runpodctl remove pod`, restarts NEVER + terminateOnExit, sem volume, e
try/finally que apaga SÓ o pod desta prova (pelo id; nome `fabrica-boca-voz-prova`) e confere.
Outras máquinas `fabrica-` (outra sessão no mesmo saldo) NUNCA são tocadas: só relatadas.

Dentro da máquina: setup.sh instala tudo em paralelo e fila.py roda os testes por prioridade assim que
cada parte fica pronta. Aqui: envia, acompanha, baixa cada saída quando termina e apaga a máquina.
O tratamento local (mistura de voz, lado a lado, recortes da boca, medidas) é o bocavoz/finalizar.py.
Uso (da raiz): PYTHONIOENCODING=utf-8 python bancada/placa/bocavoz18_prova.py [--espera-min 5]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runpod_sessao as rp  # noqa: E402
from joyai11_prova import baixar, esperar_exec, ex, log  # noqa: E402
from wananimate_prova import ex_seguro, subir_partes  # noqa: E402

RAIZ = rp.RAIZ
AQUI = Path(__file__).resolve().parent / "bocavoz"
B = RAIZ / "dados" / "insumos" / "prova18" / "b"
ENTRADA = B / "in"
BRUTO = B / "bruto"
IMAGEM = "runpod/pytorch:3.0.0-cu1281-torch291-ubuntu2404"
NOME = "fabrica-boca-voz-prova"
TETO_USD = 1.30
MAQ_MAX_MIN = 90
DISCO_GB = 90
W = "/root/prova"
SCRIPTS = ["saude.sh", "setup.sh", "fila.py", "pose_mp.py", "vc_run.py", "cb_run.py", "semelhanca.py"]
ENTRADAS = ["medico480_25.mp4", "medico1080_25.mp4", "bar480_25.mp4", "renan5.wav", "renan30.wav",
            "alvo_dono20.wav", "alvo_dono_teste.wav"]
PREFERENCIA = [("NVIDIA RTX A6000", "SECURE"), ("NVIDIA A40", "SECURE"), ("NVIDIA L40", "SECURE"),
               ("NVIDIA RTX 6000 Ada Generation", "SECURE"), ("NVIDIA L40S", "SECURE"),
               ("NVIDIA RTX A6000", "COMMUNITY"), ("NVIDIA A40", "COMMUNITY")]
PRECO_MAX_H = 0.80


def precos() -> dict:
    disp = {}
    for nuvem in ("SECURE", "COMMUNITY"):
        for g in rp.placas(None, nuvem):
            preco = (g.get("price") or {}).get("community" if nuvem == "COMMUNITY" else "secure")
            cudas = [c["version"] for c in g.get("cudaVersions", []) if c.get("available")]
            if preco and g.get("availability") != "NONE" and any(tuple(map(int, v.split("."))) >= (12, 8) for v in cudas):
                disp[(g["id"], nuvem)] = preco
    return disp


def criar(gpu_id: str, nuvem: str, preco: float, prazo: int) -> dict:
    vigia_s = prazo * 60
    cmd = (f"(nohup sh -c 'sleep {vigia_s + 300}; runpodctl remove pod $RUNPOD_POD_ID' > /root/vigia.log 2>&1 &); "
           "if [ -x /start.sh ]; then (nohup /start.sh > /root/start.log 2>&1 &); fi; "
           f"echo vigia-armado-{vigia_s}s; sleep {vigia_s}; echo prazo-acabou")
    log(f"criando {gpu_id} {nuvem} a US$ {preco}/h, prazo {prazo} min (pior caso US$ {preco * (prazo + 5) / 60:.2f})")
    return rp.criar(nome=NOME, imagem=IMAGEM, gpu_id=gpu_id, nuvem=nuvem, cuda_min="12.8", disco_gb=DISCO_GB,
                    prazo_min=prazo, comando_principal=cmd, portas=["22/tcp"], ram_min_gb=40)


def apagar_e_conferir(pid: str) -> list:
    for _ in range(5):
        try:
            rp.apagar(pid)
            break
        except Exception as e:  # noqa: BLE001
            log("  falha ao apagar, de novo:", e)
            time.sleep(10)
    restam: list = []
    for _ in range(12):
        restam = [m["id"] for m in rp.maquinas() if m.get("id") == pid or str(m.get("name", "")) == NOME]
        if not restam:
            return []
        for m in restam:
            rp.apagar(m)
        time.sleep(10)
    return restam


def saude(pid: str, tent: dict) -> bool:
    subir_partes(pid, AQUI / "saude.sh", f"{W}/saude.sh")
    ex(pid, f"sed -i 's/\\r$//' {W}/saude.sh && (nohup bash {W}/saude.sh > {W}/saude.out 2>&1 &)")
    t_s = time.time()
    txt = ""
    while time.time() - t_s < 200:
        time.sleep(10)
        txt = ex_seguro(pid, f"cat {W}/saude.txt")
        if "SAUDE_FIM" in txt:
            break
    tent["saude"] = txt
    tent["saude_s"] = round(time.time() - t_s)
    vel = 0.0
    for linha in txt.splitlines():
        if linha.startswith("velocidade_mb_s="):
            vel = float(linha.split("=")[1].split()[0])
    tent["download_mb_s"] = vel
    ok = "nvidia_smi_ok" in txt and "matmul_ok" in txt and vel >= 30
    log(f"teste de saúde ({tent['saude_s']} s): {'OK' if ok else 'FALHOU'}\n{txt}")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--espera-min", type=int, default=5)
    a = ap.parse_args()
    BRUTO.mkdir(parents=True, exist_ok=True)
    sessao = B / "sessao.json"
    s: dict = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "imagem": IMAGEM, "teto_usd": TETO_USD,
               "maq_max_min": MAQ_MAX_MIN, "tentativas": [], "fila": {}, "baixados": []}

    def salvar():
        sessao.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")

    s["saldo_antes"] = rp.saldo()
    log(f"saldo antes: US$ {s['saldo_antes']:.4f}")
    s["maquinas_antes"] = [{"id": m.get("id"), "nome": m.get("name"), "estado": m.get("status")} for m in rp.maquinas()]
    log("máquinas já existentes (não são minhas, não toco):", s["maquinas_antes"])
    gasto = 0.0
    ligado_min = 0.0
    pid = None
    t_criada = None
    preco = None
    prazo = 0
    try:
        # ------------------------------------------------ placa saudável
        t_espera = time.time()
        excluir: set = set()
        while True:
            disp = precos()
            log("preços vistos:", {f"{k[0]}|{k[1]}": v for k, v in disp.items() if k in PREFERENCIA})
            escolha = None
            for op in PREFERENCIA:
                if op in disp and op not in excluir and disp[op] <= PRECO_MAX_H:
                    p = disp[op]
                    prazo_ok = min(MAQ_MAX_MIN - ligado_min - 5, (TETO_USD * 0.95 - gasto) / p * 60 - 5)
                    if prazo_ok >= 40:
                        escolha = op
                        break
            if not escolha:
                if time.time() - t_espera > a.espera_min * 60:
                    raise rp.ErroRunPod("nenhuma placa saudável disponível dentro do teto")
                log("sem placa adequada agora; nova consulta em 60 s")
                time.sleep(60)
                continue
            preco = disp[escolha]
            prazo = int(min(MAQ_MAX_MIN - ligado_min - 5, (TETO_USD * 0.95 - gasto) / preco * 60 - 5))
            try:
                pod = criar(escolha[0], escolha[1], preco, prazo)
            except rp.ErroRunPod as e:
                log("  criação recusada:", str(e)[:300])
                excluir.add(escolha)
                continue
            pid = pod["id"]
            t_criada = time.time()
            tent = {"pod_id": pid, "placa": escolha[0], "nuvem": escolha[1], "preco_h": preco, "prazo_min": prazo,
                    "criada_em": time.strftime("%H:%M:%S"), "stop_at": pod.get("stopAt")}
            s["tentativas"].append(tent)
            salvar()
            saudavel = False
            try:
                p = rp.esperar_rodando(pid, limite_s=600)
                tent["data_center"] = p.get("dataCenterId")
                esperar_exec(pid, limite_s=600)
                tent["exec_ok_s"] = round(time.time() - t_criada)
                saudavel = saude(pid, tent)
            except Exception as e:  # noqa: BLE001
                tent["erro"] = repr(e)[:500]
                log("  máquina não ficou pronta:", repr(e)[:300])
            if saudavel:
                break
            restam = apagar_e_conferir(pid)
            m = (time.time() - t_criada) / 60
            tent.update(ligada_min=round(m, 2), custo_usd=round(m / 60 * preco, 4), apagada=not restam)
            ligado_min += m
            gasto += m / 60 * preco
            excluir.add(escolha)
            pid = None
            salvar()

        s.update(pod_id=pid, placa=escolha[0], nuvem=escolha[1], preco_h=preco, prazo_min=prazo)
        # ------------------------------------------------ enviar e instalar
        for n in SCRIPTS:
            if n != "saude.sh":
                subir_partes(pid, AQUI / n, f"{W}/{n}")
        ex(pid, f"cd {W} && sed -i 's/\\r$//' {' '.join(SCRIPTS)} && nohup bash setup.sh > setup.out 2>&1 &")
        s["setup_comecou_s"] = round(time.time() - t_criada)
        for n in ENTRADAS:
            subir_partes(pid, ENTRADA / n, f"{W}/in/{n}")
        s["envio_ok_s"] = round(time.time() - t_criada)
        ex(pid, f"cd {W} && mkdir -p out && nohup python3 fila.py > out/fila.out 2>&1 &")
        log(f"envio pronto em {s['envio_ok_s']} s; instalação e fila rodando na máquina")
        salvar()

        # ------------------------------------------------ acompanhar
        baixados: set = set()
        ultimo_estado = ""
        while True:
            time.sleep(30)
            ligada = (time.time() - t_criada) / 60
            custo_agora = gasto + ligada / 60 * preco
            st = ex_seguro(pid, f"cat {W}/out/fila.json 2>/dev/null; echo; echo ===; cd {W}; ls OK_* FAIL_* SETUP_FIM 2>/dev/null | tr '\\n' ' '; echo; tail -n 3 tempos.log")
            partes = st.split("===")
            try:
                fila = json.loads(partes[0].strip() or "{}")
            except ValueError:
                fila = {}
            if fila:
                s["fila"] = fila
            resumo = f"ligada {ligada:.1f} min, US$ {custo_agora:.3f} | rodando: {fila.get('rodando')} | " + (partes[1].strip().replace("\n", " | ") if len(partes) > 1 else "")
            if resumo != ultimo_estado:
                log(resumo[:600])
                ultimo_estado = resumo
            for nome, info in (fila.get("feitos") or {}).items():
                if nome in baixados or info.get("status") not in ("ok", "falhou"):
                    continue
                baixados.add(nome)
                baixar(pid, f"{W}/out/{nome}.log", BRUTO / "logs" / f"{nome}.log")
                if info["status"] == "ok":
                    for sd in info.get("saidas", []):
                        destino = BRUTO / Path(sd).name
                        if baixar(pid, f"{W}/{sd}", destino):
                            s["baixados"].append(destino.name)
                    log(f"  {nome}: OK em {info.get('segundos')} s -> baixado")
                else:
                    log(f"  {nome}: FALHOU (rc={info.get('rc')}):\n" + ex_seguro(pid, f"tail -n 25 {W}/out/{nome}.log")[-2500:])
                salvar()
            if "FILA_FIM" in ex_seguro(pid, f"ls {W}/out/FILA_FIM 2>/dev/null"):
                log("fila terminou")
                break
            if ligada > prazo - 6 or custo_agora > TETO_USD * 0.95 - 0.06:
                log(f"limite de tempo/dinheiro: parando a fila (ligada {ligada:.1f} min, US$ {custo_agora:.3f})")
                ex_seguro(pid, f"touch {W}/PARAR")
                s["parada_por_limite"] = True
                break

        # ------------------------------------------------ logs
        ex_seguro(pid, f"cd {W} && tar czf /tmp/logs.tgz tempos.log commit.txt saude.txt setup.out req_vc.txt log out/*.log out/fila.json out/fila.out OK_* FAIL_* 2>/dev/null; tail -c 400000 vram.log > /tmp/vram.log")
        baixar(pid, "/tmp/logs.tgz", BRUTO / "logs" / "logs.tgz")
        baixar(pid, "/tmp/vram.log", BRUTO / "logs" / "vram.log")
    except Exception as e:
        s["erro"] = repr(e)[:3000]
        log("ERRO:", repr(e)[:3000])
    finally:
        if pid:
            log(f"APAGANDO a máquina {pid}")
            restam = apagar_e_conferir(pid)
            m = (time.time() - t_criada) / 60
            s["tentativas"][-1].update(ligada_min=round(m, 2), custo_usd=round(m / 60 * preco, 4), apagada=not restam)
            ligado_min += m
            gasto += m / 60 * preco
        s["ligado_total_min"] = round(ligado_min, 2)
        s["custo_calculado_usd"] = round(gasto, 4)
        z = rp.conferir_zero()
        s["conferencia_final"] = z
        s["minhas_restantes"] = [m for m in z["maquinas"] if m.get("nome") == NOME or m.get("id") == pid]
        s["outras_maquinas_vistas"] = [m for m in z["maquinas"] if m.get("nome") != NOME and m.get("id") != pid]
        log("conferência final:", json.dumps(z, ensure_ascii=False))
        salvar()
        time.sleep(90)
        s["saldo_depois"] = rp.saldo()
        s["variacao_saldo_usd"] = round(s["saldo_antes"] - s["saldo_depois"], 4)
        s["fim"] = time.strftime("%Y-%m-%d %H:%M:%S")
        log(f"saldo depois: US$ {s['saldo_depois']:.4f} (variação US$ {s['variacao_saldo_usd']}, calculado US$ {s['custo_calculado_usd']}; "
            "a variação inclui outra sessão se houver)")
        salvar()


if __name__ == "__main__":
    main()

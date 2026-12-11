# ruff: noqa: E501  (script de bancada: comandos de shell longos ficam numa linha só, de propósito)
"""Prova 20 com dinheiro (sessão mínima): só os RECORTES do personagem a 24 qps (121 quadros, Lanczos 1080×1920):
SAM 3.1 "man" e "table", BiRefNet_HR-matting em 2048 e em 1024, Robust Video Matting. Mede o tempo de cada um.
Sem Wan 2.2, FlashVSR e Seed-VC (fundo e voz já existem). Teto US$ 0,35 e 20 min de placa; a placa mais barata com
>= 24 GB entre A40 / RTX A6000 / RTX 4090, nuvem SECURE ou COMMUNITY. Travas: stopAt, vigia `runpodctl remove pod`,
restarts NEVER + terminateOnExit, sem volume; apaga SÓ o pod desta prova (pelo id; nome `fabrica-camadas-prova20`)
assim que a última saída baixar, e confere. Outras máquinas `fabrica-` nunca são tocadas.
Uso (da raiz): PYTHONIOENCODING=utf-8 python bancada/placa/camadas20_prova.py [--espera-min 5]
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runpod_sessao as rp  # noqa: E402
from camadas19_prova import saude  # noqa: E402
from joyai11_prova import baixar, esperar_exec, ex, log  # noqa: E402
from wananimate_prova import ex_seguro, subir_partes  # noqa: E402

RAIZ = rp.RAIZ
AQUI = Path(__file__).resolve().parent / "camadas"
P20 = RAIZ / "dados" / "insumos" / "prova20"
ENT = P20 / "in"
BRUTO = P20 / "bruto"
IMAGEM = "runpod/pytorch:3.0.0-cu1281-torch291-ubuntu2404"
NOME = "fabrica-camadas-prova20"
TETO_USD = 0.35
MAQ_MAX_MIN = 20
DISCO_GB = 40
W = "/root/prova"
SCRIPTS = ["saude.sh", "setup20.sh", "fila.py", "fila20.py", "cliente.py", "fabrica_nodes.py", "preparar.py", "rvm_run.py", "servidor.sh"]
PLACAS = ("NVIDIA A40", "NVIDIA RTX A6000", "NVIDIA GeForce RTX 4090")
SAIDAS = {
    "sam_man": ["out/sam_man.npz", "out/sam_man.txt", "out/sam_man.json"],
    "sam_mesa": ["out/sam_mesa.npz", "out/sam_mesa.txt", "out/sam_mesa.json"],
    "biref2048": ["out/biref_2048.npz", "out/biref_2048.json"],
    "biref1024": ["out/biref_1024.npz", "out/biref_1024.json"],
    "rvm": ["out/rvm.npz", "out/rvm.json"],
}


def precos() -> dict:
    disp = {}
    for nuvem in ("SECURE", "COMMUNITY"):
        for g in rp.placas(None, nuvem):
            if g.get("id") not in PLACAS:
                continue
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
                    prazo_min=prazo, comando_principal=cmd, portas=["22/tcp"], ram_min_gb=24)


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--espera-min", type=int, default=5)
    ap.add_argument("--max-min", type=float, default=MAQ_MAX_MIN, help="minutos de placa que ainda restam (stopAt incluso)")
    ap.add_argument("--teto", type=float, default=TETO_USD)
    ap.add_argument("--so-secure", action="store_true", help="só nuvem SECURE (a comunitária pode não subir o contêiner)")
    a = ap.parse_args()
    ENT.mkdir(parents=True, exist_ok=True)
    BRUTO.mkdir(parents=True, exist_ok=True)
    shutil.copy(RAIZ / "dados" / "insumos" / "prova19" / "velocidade" / "bruto" / "v_bar_24qps_bruto.mp4", ENT / "personagem_bruto.mp4")
    sessao = P20 / "sessao.json"
    s: dict = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "imagem": IMAGEM, "teto_usd": TETO_USD, "maq_max_min": MAQ_MAX_MIN,
               "tentativas": [], "fila": {}, "baixados": []}

    def salvar():
        sessao.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")

    s["saldo_antes"] = rp.saldo()
    s["maquinas_antes"] = [{"id": m.get("id"), "nome": m.get("name"), "estado": m.get("status")} for m in rp.maquinas()]
    log(f"saldo antes: US$ {s['saldo_antes']:.4f}; máquinas na conta: {s['maquinas_antes']}")
    gasto = ligado_min = 0.0
    pid = t_criada = preco = None
    prazo = 0
    try:
        t_espera = time.time()
        excluir: set = set()
        while True:
            disp = {k: v for k, v in precos().items() if k not in excluir and (k[1] == "SECURE" or not a.so_secure)}
            log("preços vistos:", {f"{k[0]}|{k[1]}": v for k, v in disp.items()})
            ok = {k: v for k, v in disp.items() if min(a.max_min - ligado_min - 5, (a.teto * 0.95 - gasto) / v * 60 - 5) >= 6}
            if not ok:
                if time.time() - t_espera > a.espera_min * 60:
                    raise rp.ErroRunPod("nenhuma placa adequada dentro do teto")
                time.sleep(45)
                continue
            escolha = min(ok, key=lambda k: (ok[k], k[1] != "SECURE"))
            preco = ok[escolha]
            # stopAt = prazo + 5: a máquina nunca passa de a.max_min; o laço abaixo apaga 1 min antes
            prazo = int(min(a.max_min - ligado_min - 5, (a.teto * 0.95 - gasto) / preco * 60 - 5))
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
                rp.esperar_rodando(pid, limite_s=420)
                esperar_exec(pid, limite_s=420)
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
        for n in SCRIPTS:
            if n != "saude.sh":
                subir_partes(pid, AQUI / n, f"{W}/{n}")
        ex(pid, f"cd {W} && sed -i 's/\\r$//' {' '.join(SCRIPTS)} && nohup bash setup20.sh > setup.out 2>&1 &")
        subir_partes(pid, ENT / "personagem_bruto.mp4", f"{W}/in/personagem_bruto.mp4")
        ex(pid, f"cd {W} && mkdir -p out && nohup python3 fila20.py > out/fila.out 2>&1 &")
        s["envio_ok_s"] = round(time.time() - t_criada)
        log(f"envio pronto em {s['envio_ok_s']} s")
        salvar()
        baixados: set = set()
        ultimo = ""
        while True:
            time.sleep(15)
            ligada = (time.time() - t_criada) / 60
            st = ex_seguro(pid, f"cat {W}/out/fila.json 2>/dev/null; echo; echo ===; cd {W}; ls OK_* FAIL_* 2>/dev/null | tr '\\n' ' '; cat comfy_nos.txt 2>/dev/null")
            partes = st.split("===")
            try:
                fila = json.loads(partes[0].strip() or "{}")
            except ValueError:
                fila = {}
            if fila:
                s["fila"] = fila
            resumo = f"ligada {ligada:.1f} min | rodando: {fila.get('rodando')} | " + (partes[1].strip().replace("\n", " | ") if len(partes) > 1 else "")
            if resumo.split("|", 1)[1] != ultimo:
                log(resumo[:500])
                ultimo = resumo.split("|", 1)[1]
            for nome, info in (fila.get("feitos") or {}).items():
                if nome in baixados or info.get("status") not in ("ok", "falhou", "pulado"):
                    continue
                baixados.add(nome)
                if info["status"] == "ok":
                    for sd in SAIDAS.get(nome, []):
                        try:
                            if baixar(pid, f"{W}/{sd}", BRUTO / Path(sd).name):
                                s["baixados"].append(Path(sd).name)
                        except Exception as e:  # noqa: BLE001
                            log(f"  não baixei {sd}: {e!r}"[:300])
                    log(f"  {nome}: OK em {info.get('segundos')} s -> baixado")
                else:
                    log(f"  {nome}: {info['status'].upper()} (rc={info.get('rc')}):\n" + ex_seguro(pid, f"tail -n 25 {W}/out/{nome}.log")[-2500:])
                salvar()
            if all(n in baixados for n in SAIDAS) or "FILA_FIM" in ex_seguro(pid, f"ls {W}/out/FILA_FIM 2>/dev/null"):
                log("última saída baixada")
                break
            if ligada > prazo + 3.5 or gasto + ligada / 60 * preco > a.teto * 0.95:
                log(f"limite de tempo/dinheiro (ligada {ligada:.1f} min)")
                s["parada_por_limite"] = True
                break
        ex_seguro(pid, f"cd {W} && tar czf /tmp/logs.tgz tempos.log commit.txt saude.txt gpu.txt setup.out comfy_nos.txt log out/*.log out/*.json out/fila.out OK_* FAIL_* 2>/dev/null")
        try:
            baixar(pid, "/tmp/logs.tgz", BRUTO / "logs.tgz")
        except Exception as e:  # noqa: BLE001
            log("  não baixei os logs:", repr(e)[:200])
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
        s["minhas_restantes"] = [m for m in z["maquinas"] if m.get("nome") == NOME or (pid and m.get("id") == pid)]
        log("conferência final:", json.dumps(z, ensure_ascii=False))
        salvar()
        time.sleep(60)
        s["saldo_depois"] = rp.saldo()
        s["variacao_saldo_usd"] = round(s["saldo_antes"] - s["saldo_depois"], 4)
        s["fim"] = time.strftime("%Y-%m-%d %H:%M:%S")
        log(f"saldo depois: US$ {s['saldo_depois']:.4f} (variação US$ {s['variacao_saldo_usd']}, calculado US$ {s['custo_calculado_usd']})")
        salvar()


if __name__ == "__main__":
    main()

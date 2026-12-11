# ruff: noqa: E501  (script de bancada: comandos de shell longos ficam numa linha só, de propósito)
"""Prova 19 com dinheiro: CENÁRIO VIVO EM CAMADAS (R17, V2) + extra de voz de IA (Seed-VC v1) na mesma placa.

Na placa: placa de fundo viva com Wan 2.2 I2V 14B + LoRA lightx2v 4 passos (duas sementes, 720×1280 se der tempo),
recortes da camada da frente (SAM 3.1 "man"/"table", BiRefNet_HR-matting, Robust Video Matting), ampliação do
personagem e da placa com FlashVSR v1.1, e a troca de voz do Dr. Renan pela voz de IA "George".
Teto US$ 1,00 e 75 min de placa. A6000 SECURE (US$ 0,69/h) ou A40 SECURE (US$ 0,59/h). Travas: stopAt, vigia
`runpodctl remove pod`, restarts NEVER + terminateOnExit, sem volume, try/finally que apaga SÓ o pod desta prova
(pelo id; nome `fabrica-camadas-prova19`). Outras máquinas `fabrica-` NUNCA são tocadas: só relatadas.
Uso (da raiz): PYTHONIOENCODING=utf-8 python bancada/placa/camadas19_prova.py [--espera-min 5] [--so-preparar]
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runpod_sessao as rp  # noqa: E402
from joyai11_prova import baixar, esperar_exec, ex, log  # noqa: E402
from wananimate_prova import ex_seguro, subir_partes  # noqa: E402

RAIZ = rp.RAIZ
AQUI = Path(__file__).resolve().parent / "camadas"
BV = Path(__file__).resolve().parent / "bocavoz"
P19 = RAIZ / "dados" / "insumos" / "prova19"
C = P19 / "camadas"
ENT = C / "in"
BRUTO = C / "bruto"
FF = Path(r"C:\Users\amand\tools\ffmpeg\bin")
IMAGEM = "runpod/pytorch:3.0.0-cu1281-torch291-ubuntu2404"
NOME = "fabrica-camadas-prova19"
TETO_USD = 1.00
MAQ_MAX_MIN = 75
DISCO_GB = 110
W = "/root/prova"
SCRIPTS = [(AQUI, "saude.sh"), (AQUI, "setup.sh"), (AQUI, "fila.py"), (AQUI, "cliente.py"), (AQUI, "fabrica_nodes.py"),
           (AQUI, "preparar.py"), (AQUI, "rvm_run.py"), (AQUI, "servidor.sh"), (BV, "vc_run.py"), (BV, "semelhanca.py")]
ENTRADAS = ["personagem_bruto.mp4", "fundo_720.png", "texto_fundo.txt", "voz_ia_ref.wav", "renan5.wav", "renan30.wav"]
PREFERENCIA = [("NVIDIA RTX A6000", "SECURE"), ("NVIDIA A40", "SECURE")]
PRECO_MAX_H = 0.70
# o que baixar quando cada tarefa termina bem (caminhos relativos a /root/prova)
SAIDAS = {
    "sam_man": ["out/sam_man.npz", "out/sam_man.txt", "out/sam_man.json"],
    "sam_mesa": ["out/sam_mesa.npz", "out/sam_mesa.txt", "out/sam_mesa.json"],
    "biref": ["out/biref_hr.npz", "out/biref_hr.json"],
    "rvm": ["out/rvm.npz", "out/rvm.json"],
    "vc5": ["out/renan5_voz_dono_ia_bruto.wav"],
    "vc30": ["out/renan30_voz_dono_ia_bruto.wav"],
    "vc_sem": ["out/voz_ia_medidas.json"],
    "wan_s42": ["out/fundo_s42.mp4", "out/fundo_s42.json"],
    "wan_s7": ["out/fundo_s7.mp4", "out/fundo_s7.json"],
    "fvsr_personagem": ["out/personagem_fvsr.mp4", "out/personagem_fvsr.json"],
    "fvsr_fundo": ["out/fundo_s42_fvsr.mp4", "out/fundo_s42_fvsr.json"],
}
TEXTO_FUNDO = ("Static camera, locked-off tripod shot, the camera does not move at all. Photorealistic smartphone video of a lively "
               "open-air beach bar at golden hour. The bartender behind the wooden counter works and moves naturally, preparing drinks "
               "and wiping the counter. The people sitting at the tables talk, gesture, laugh and drink from their glasses. Palm tree "
               "leaves sway in the sea breeze, the string lights swing gently, and waves roll in and break on the shore in the "
               "background. Warm natural sunlight, realistic people, natural motion, sharp details.")


def ff(*args: str) -> None:
    subprocess.run([str(FF / "ffmpeg.exe"), "-y", "-loglevel", "error", *args], check=True)


def preparar() -> None:
    """Entradas locais (grátis): vídeo bruto do personagem, placa 720×1280 a partir do fundo limpo, texto, vozes."""
    ENT.mkdir(parents=True, exist_ok=True)
    shutil.copy(RAIZ / "dados" / "insumos" / "prova17" / "bruto" / "medico_bar_v2_480_4p_bruto.mp4", ENT / "personagem_bruto.mp4")
    # 1536×2752 -> corta para 9:16 exato (1536×2731, 10 px em cima) -> 720×1280 Lanczos
    ff("-i", str(P19 / "fundo_bar_limpo.png"), "-vf", "crop=1536:2731:0:10,scale=720:1280:flags=lanczos", str(ENT / "fundo_720.png"))
    (ENT / "texto_fundo.txt").write_text(TEXTO_FUNDO, encoding="utf-8")
    ff("-i", str(P19 / "voz" / "voz_ia_george_referencia.mp3"), "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le", str(ENT / "voz_ia_ref.wav"))
    b18 = RAIZ / "dados" / "insumos" / "prova18" / "b" / "bruto"
    shutil.copy(b18 / "renan5_voz.wav", ENT / "renan5.wav")
    shutil.copy(b18 / "renan30_voz.wav", ENT / "renan30.wav")
    for n in ENTRADAS:
        log(f"  entrada {n}: {(ENT / n).stat().st_size} bytes")


def precos() -> dict:
    disp = {}
    for nuvem in ("SECURE",):
        for g in rp.placas(None, nuvem):
            preco = (g.get("price") or {}).get("secure")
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
    while time.time() - t_s < 180:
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
    ap.add_argument("--so-preparar", action="store_true")
    a = ap.parse_args()
    preparar()
    if a.so_preparar:
        return
    BRUTO.mkdir(parents=True, exist_ok=True)
    sessao = C / "sessao.json"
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
        t_espera = time.time()
        excluir: set = set()
        while True:
            disp = precos()
            log("preços vistos:", {f"{k[0]}|{k[1]}": v for k, v in disp.items() if k in PREFERENCIA})
            escolha = None
            for op in PREFERENCIA:
                if op in disp and op not in excluir and disp[op] <= PRECO_MAX_H:
                    p = disp[op]
                    if min(MAQ_MAX_MIN - ligado_min - 5, (TETO_USD * 0.95 - gasto) / p * 60 - 5) >= 45:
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
        for pasta, n in SCRIPTS:
            if n != "saude.sh":
                subir_partes(pid, pasta / n, f"{W}/{n}")
        nomes = " ".join(n for _, n in SCRIPTS)
        prazo_epoch = int(t_criada + (prazo - 2) * 60)
        ex(pid, f"cd {W} && sed -i 's/\\r$//' {nomes} && echo {prazo_epoch} > prazo_epoch && nohup bash setup.sh > setup.out 2>&1 &")
        s["setup_comecou_s"] = round(time.time() - t_criada)
        for n in ENTRADAS:
            subir_partes(pid, ENT / n, f"{W}/in/{n}")
        s["envio_ok_s"] = round(time.time() - t_criada)
        ex(pid, f"cd {W} && mkdir -p out && nohup python3 fila.py > out/fila.out 2>&1 &")
        log(f"envio pronto em {s['envio_ok_s']} s; instalação e fila rodando na máquina")
        salvar()

        # ------------------------------------------------ acompanhar
        baixados: set = set()
        ultimo = ""
        while True:
            time.sleep(25)
            ligada = (time.time() - t_criada) / 60
            custo_agora = gasto + ligada / 60 * preco
            st = ex_seguro(pid, f"cat {W}/out/fila.json 2>/dev/null; echo; echo ===; cd {W}; ls OK_* FAIL_* SETUP_FIM 2>/dev/null | tr '\\n' ' '; echo; tail -n 2 tempos.log; cat comfy_nos.txt 2>/dev/null; tail -c 200 comfy.log 2>/dev/null | tr '\\r' '\\n' | tail -n 1")
            partes = st.split("===")
            try:
                fila = json.loads(partes[0].strip() or "{}")
            except ValueError:
                fila = {}
            if fila:
                s["fila"] = fila
            resumo = f"ligada {ligada:.1f} min, US$ {custo_agora:.3f} | rodando: {fila.get('rodando')} | " + (partes[1].strip().replace("\n", " | ") if len(partes) > 1 else "")
            if resumo != ultimo:
                log(resumo[:700])
                ultimo = resumo
            for nome, info in (fila.get("feitos") or {}).items():
                if nome in baixados or info.get("status") not in ("ok", "falhou"):
                    continue
                baixados.add(nome)
                baixar(pid, f"{W}/out/{nome}.log", BRUTO / "logs" / f"{nome}.log")
                if info["status"] == "ok":
                    for sd in SAIDAS.get(nome, []):
                        destino = BRUTO / Path(sd).name
                        try:
                            if baixar(pid, f"{W}/{sd}", destino):
                                s["baixados"].append(destino.name)
                        except Exception as e:  # noqa: BLE001
                            log(f"  não baixei {sd}: {e!r}"[:300])
                    log(f"  {nome}: OK em {info.get('segundos')} s -> baixado")
                else:
                    log(f"  {nome}: FALHOU (rc={info.get('rc')}):\n" + ex_seguro(pid, f"tail -n 30 {W}/out/{nome}.log")[-3000:])
                    for sd in SAIDAS.get(nome, []):
                        if sd.endswith(".json"):
                            baixar(pid, f"{W}/{sd}", BRUTO / Path(sd).name)
                salvar()
            if "FILA_FIM" in ex_seguro(pid, f"ls {W}/out/FILA_FIM 2>/dev/null"):
                log("fila terminou")
                break
            if ligada > prazo - 5 or custo_agora > TETO_USD * 0.95 - 0.04:
                log(f"limite de tempo/dinheiro: parando a fila (ligada {ligada:.1f} min, US$ {custo_agora:.3f})")
                ex_seguro(pid, f"touch {W}/PARAR")
                s["parada_por_limite"] = True
                break

        # ------------------------------------------------ logs
        ex_seguro(pid, f"cd {W} && tar czf /tmp/logs.tgz tempos.log commit.txt saude.txt gpu.txt ram.txt setup.out comfy_nos.txt log out/*.log out/*.json out/*.txt out/fila.out OK_* FAIL_* 2>/dev/null; tail -c 300000 comfy.log > /tmp/comfy.log; tail -c 300000 vram.log > /tmp/vram.log")
        for f in ("logs.tgz", "comfy.log", "vram.log"):
            try:
                baixar(pid, f"/tmp/{f}", BRUTO / "logs" / f)
            except Exception as e:  # noqa: BLE001
                log("  não baixei", f, repr(e)[:200])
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
        s["outras_maquinas_vistas"] = [m for m in z["maquinas"] if m.get("nome") != NOME and not (pid and m.get("id") == pid)]
        log("conferência final:", json.dumps(z, ensure_ascii=False))
        salvar()
        time.sleep(60)
        s["saldo_depois"] = rp.saldo()
        s["variacao_saldo_usd"] = round(s["saldo_antes"] - s["saldo_depois"], 4)
        s["fim"] = time.strftime("%Y-%m-%d %H:%M:%S")
        log(f"saldo depois: US$ {s['saldo_depois']:.4f} (variação US$ {s['variacao_saldo_usd']}, calculado US$ {s['custo_calculado_usd']}; "
            "a variação inclui outra sessão se houver)")
        salvar()


if __name__ == "__main__":
    main()

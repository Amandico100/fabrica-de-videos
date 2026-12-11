# ruff: noqa: E501  (script de bancada: comandos de shell longos ficam numa linha só, de propósito)
"""Prova 21 com dinheiro (rodada 5B): imagem-base do bar com a boca do 1º quadro do original.

Uma sessão só, nesta ordem: geração A (base_medico_bar_so_boca) -> baixar -> geração B (base_medico_bar_boca, segundo
caso; cortada primeiro se o tempo apertar) -> baixar -> recorte de A (SAM 3.1 "man" + "table" + BiRefNet 1024 sobre o
personagem ampliado por Lanczos para 1080×1920) -> baixar -> apagar.
Geração = exatamente a rodada v_bar_24qps da prova 19 (Wan-Animate-2 destilado int8, 480×832, 4 passos, 121 quadros a
24 qps, seed 42, pose 1.0, janelas, sobreposição 8, --variante 2), trocando só --ref. Sem SageAttention (o bloco de
compilação do setup19.sh é cortado na máquina).
Placa: a de menor custo estimado com >= 32 GB entre A40 / RTX A6000 / RTX 5090 (SECURE ou COMMUNITY) que caiba no teto.
Teto US$ 0,50. Travas: stopAt, vigia `runpodctl remove pod`, restarts NEVER + terminateOnExit (o contêiner some
EXATAMENTE no prazo), sem volume. Na COMMUNITY, se o exec não responder em 3 min, apaga e exclui a opção.
Apaga SÓ o pod desta prova (pelo id; nome fabrica-prova21) e confere zero máquinas/volumes.
Uso (da raiz): PYTHONIOENCODING=utf-8 python bancada/placa/prova21.py
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runpod_sessao as rp  # noqa: E402
import wananimate19_prova as w19  # noqa: E402
from joyai11_prova import baixar, esperar_exec, ex, log  # noqa: E402
from wananimate17_prova import precos  # noqa: E402
from wananimate_prova import IMAGEM, ex_seguro, subir_partes  # noqa: E402

RAIZ = rp.RAIZ
P = RAIZ / "dados" / "insumos" / "prova21"
P19 = RAIZ / "dados" / "insumos" / "prova19" / "velocidade"
BRUTO = P / "bruto"
AQUI_W = Path(__file__).resolve().parent / "wananimate"
AQUI_C = Path(__file__).resolve().parent / "camadas"
NOME = "fabrica-prova21"
TETO_USD = 0.50
PRAZO_MAX = 40
DISCO_GB = 80
W = "/root/prova"
w19.P = P  # esperar_rodada grava bruto/, o mp4 final a 30 qps com a voz original e sessao.json nesta pasta
# minutos estimados por geração (medidos: 5090 ~2,8 sem Sage; A40/A6000 ~6,5)
PLACAS = {"NVIDIA A40": 6.5, "NVIDIA RTX A6000": 6.5, "NVIDIA GeForce RTX 5090": 2.8}
FIXO_MIN = 9.0  # subir, saúde, instalação, ComfyUI
RECORTE_MIN = 5.0
BAIXAR_MIN = 3.0
ARGS_BAR = w19.MED.replace("ref_medico", "ref_bar").replace("texto_v2_medico", "texto_bar") + " --variante 2"
GERACOES = [("a_so_boca_24qps", "ref_a.jpg", P / "base_medico_bar_so_boca.png"),
            ("b_bar_boca_24qps", "ref_b.jpg", P / "base_medico_bar_boca.png")]
ENTRADAS = [(P / "in" / "ref_a.jpg", "ref_a.jpg"), (P / "in" / "ref_b.jpg", "ref_b.jpg"),
            (P19 / "guia_medico_24.mp4", "guia_medico_24.mp4"), (P19 / "texto_bar.txt", "texto_bar.txt"),
            (P19 / "texto_pose_medico.txt", "texto_pose_medico.txt")]
SCRIPTS_W = ["setup19.sh", "servidor.sh", "cliente.py", "cliente_v2.py", "fabrica_nodes.py"]
SCRIPTS_C = [("setup21cam.sh", "setup21cam.sh"), ("fila.py", "fila.py"), ("fila21.py", "fila21.py"), ("preparar.py", "preparar.py"),
             ("cliente.py", "cliente_cam.py"), ("fabrica_nodes.py", "fabrica_nodes_cam.py"), ("servidor.sh", "servidor_cam.sh")]
SAIDAS = {"sam_man": ["out/sam_man.npz", "out/sam_man.txt", "out/sam_man.json"],
          "sam_mesa": ["out/sam_mesa.npz", "out/sam_mesa.txt", "out/sam_mesa.json"],
          "biref1024": ["out/biref_1024.npz", "out/biref_1024.json"]}


def estimar(gpu: str) -> float:
    return FIXO_MIN + 2 * PLACAS[gpu] + RECORTE_MIN + BAIXAR_MIN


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


def saude(pid: str, tent: dict) -> bool:
    subir_partes(pid, AQUI_W / "saude.sh", f"{W}/saude.sh")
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
    vel, disco = 0.0, 0
    for linha in txt.splitlines():
        if linha.startswith("velocidade_mb_s="):
            vel = float(linha.split("=")[1].split()[0])
        if linha.startswith("disco_livre="):
            disco = int(re.sub(r"\D", "", linha.split("=")[1]) or 0)
    tent["download_mb_s"] = vel
    ok = "nvidia_smi_ok" in txt and "matmul_ok" in txt and vel >= 50 and disco >= 60
    log(f"teste de saúde ({tent['saude_s']} s): {'OK' if ok else 'FALHOU'}\n{txt}")
    return ok


def preparar_refs() -> None:
    """A imagem-base de referência da prova 19 subiu como JPEG (ref_bar.jpg, 1536×2752); aqui igual, qualidade 95."""
    import cv2  # por bytes: o OpenCV no Windows não abre caminho com acento
    import numpy as np
    (P / "in").mkdir(parents=True, exist_ok=True)
    for _, nome, png in GERACOES:
        img = cv2.imdecode(np.fromfile(str(png), dtype=np.uint8), cv2.IMREAD_COLOR)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if not ok:
            raise RuntimeError(f"não converti {png.name}")
        (P / "in" / nome).write_bytes(buf.tobytes())


def main():
    BRUTO.mkdir(parents=True, exist_ok=True)
    preparar_refs()
    s: dict = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "imagem": IMAGEM, "teto_usd": TETO_USD, "args_geracao": ARGS_BAR,
               "obs": "mesmos argumentos da v_bar_24qps (prova 19), só --ref trocado; sem SageAttention (a v_bar_24qps foi gerada com o ComfyUI ligado com Sage)",
               "tentativas": [], "rodadas": {}, "fila": {}, "baixados": []}

    def salvar():
        (P / "sessao.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")

    s["saldo_antes"] = rp.saldo()
    s["maquinas_antes"] = [{"id": m.get("id"), "nome": m.get("name"), "estado": m.get("status")} for m in rp.maquinas()]
    log(f"saldo antes: US$ {s['saldo_antes']:.4f}; máquinas na conta: {s['maquinas_antes']}")
    salvar()
    gasto = ligado_min = 0.0
    pid = t_criada = preco = None
    prazo = 0
    try:
        t_espera = time.time()
        excluir: set = set()
        while True:
            disp = {k: v for k, v in precos().items() if k[0] in PLACAS and k not in excluir}
            log("preços vistos:", {f"{k[0]}|{k[1]}": v for k, v in disp.items()})
            opcoes = {}
            for k, v in disp.items():
                prazo_k = int(min(PRAZO_MAX, (TETO_USD * 0.95 - gasto) / v * 60 - 5))
                if prazo_k >= estimar(k[0]) + 6:
                    opcoes[k] = (v * estimar(k[0]) / 60, prazo_k)
            if not opcoes:
                if time.time() - t_espera > 8 * 60:
                    raise rp.ErroRunPod("nenhuma placa adequada dentro do teto")
                time.sleep(45)
                continue
            escolha = min(opcoes, key=lambda k: (opcoes[k][0], k[1] != "SECURE"))
            preco = disp[escolha]
            prazo = opcoes[escolha][1]
            log(f"escolha: {escolha} custo estimado US$ {opcoes[escolha][0]:.3f} ({estimar(escolha[0]):.0f} min)")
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
                limite = 180 if escolha[1] == "COMMUNITY" else 420
                p = rp.esperar_rodando(pid, limite_s=limite)
                tent["data_center"] = p.get("dataCenterId")
                esperar_exec(pid, limite_s=limite)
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
            if escolha[1] == "COMMUNITY":
                excluir.update(k for k in disp if k[1] == "COMMUNITY")
            pid = None
            salvar()

        s.update(pod_id=pid, placa=escolha[0], nuvem=escolha[1], preco_h=preco, prazo_min=prazo)
        for n in SCRIPTS_W:
            subir_partes(pid, AQUI_W / n, f"{W}/{n}")
        ex(pid, f"cd {W} && sed -i 's/\\r$//' {' '.join(SCRIPTS_W)} && sed -i '/^# ---- segundo plano/,$d' setup19.sh && nohup bash setup19.sh > setup.out 2>&1 &")
        for local, nome in ENTRADAS:
            subir_partes(pid, local, f"{W}/in/{nome}")
        for local, nome in SCRIPTS_C:
            subir_partes(pid, AQUI_C / local, f"{W}/{nome}")
        ex(pid, f"cd {W} && sed -i 's/\\r$//' {' '.join(n for _, n in SCRIPTS_C)}")
        t_setup = time.time()
        while True:
            time.sleep(30)
            st = ex_seguro(pid, f"tail -n 2 {W}/tempos.log; ls {W}/SETUP_OK 2>/dev/null; grep rc= {W}/dl.log {W}/pip.log")
            m = (time.time() - t_setup) / 60
            log(f"instalação {m:.1f} min:\n" + st[-500:])
            if "SETUP_OK" in st:
                break
            if m > 15:
                raise rp.ErroRunPod("instalação passou de 15 min")
        s["setup_min"] = round((time.time() - t_setup) / 60, 1)
        info = ex_seguro(pid, f"cd {W}; cat gpu.txt imports.txt; grep -h rc= pip.log dl.log")
        s["ambiente"] = info
        if "imports_rc=0" not in info or "pip_rc=0" not in info or info.count("dl_rc=0") < 4:
            raise rp.ErroRunPod("instalação incompleta:\n" + info)
        # pesos do recorte baixam em segundo plano enquanto o Wan-Animate gera
        ex(pid, f"cd {W} && nohup bash setup21cam.sh > setup_cam.out 2>&1 &")
        ex(pid, f"bash {W}/servidor.sh")
        t_srv = time.time()
        while True:
            time.sleep(10)
            h = ex_seguro(pid, "curl -s -m 5 127.0.0.1:8188/object_info | python3 -c \"import sys,json;d=json.load(sys.stdin);"
                          "print('NOS', all(k in d for k in ['WanAnimate2ToVideo','WanAnimate2Cache','ContextWindowsManual','FabricaSalvarVideo']))\" 2>/dev/null; "
                          "kill -0 $(cat /root/prova/comfy.pid) 2>/dev/null && echo VIVO || echo MORTO")
            if "NOS True" in h:
                break
            if "NOS False" in h or "MORTO" in h or time.time() - t_srv > 240:
                raise rp.ErroRunPod("ComfyUI sem os nós necessários:\n" + h + ex_seguro(pid, f"tail -n 30 {W}/comfy.log"))
        s["tempo_fixo_min"] = round((time.time() - t_criada) / 60, 2)
        log(f"ComfyUI pronto; tempo fixo {s['tempo_fixo_min']} min")
        salvar()

        feitas = []
        for i, (nome, ref, _png) in enumerate(GERACOES):
            ligada = (time.time() - t_criada) / 60
            gen_min = (s["rodadas"].get(GERACOES[0][0], {}).get("execucao_s") or PLACAS[escolha[0]] * 60) / 60 + 0.7
            precisa = gen_min + (RECORTE_MIN + 3 if i > 0 else 0) + 3
            if ligada + precisa > prazo:
                log(f"sem tempo para {nome} ({ligada:.1f} + {precisa:.1f} > {prazo} min)")
                s["rodadas"][nome] = {"pulada": f"sem tempo ({ligada:.1f} + {precisa:.1f} > {prazo} min)"}
                salvar()
                continue
            args = ARGS_BAR.replace("in/ref_bar.jpg", f"in/{ref}")
            log(f"rodada {nome}: cliente_v2.py {args}")
            ex(pid, f"cd {W} && nohup python cliente_v2.py --nome {nome} {args} > out/{nome}.cliente.log 2>&1 &")
            r = w19.esperar_rodada(pid, nome, t_criada, prazo, "medico", s, limite_min=14)
            r["args_linha"] = args
            if r.get("ok"):
                feitas.append(nome)
            salvar()

        # recorte da geração A
        if GERACOES[0][0] in feitas:
            # fila.py desconta 9 min e exige 2 livres: com +5 aqui, cada tarefa só começa se faltarem >= 6 min para o prazo
            ex(pid, f"echo {int(t_criada + prazo * 60 + 300)} > {W}/prazo_epoch")
            ex(pid, f"cd {W} && mkdir -p out && nohup python3 fila21.py {GERACOES[0][0]} > out/fila.out 2>&1 &")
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
                    log("última saída do recorte baixada")
                    break
                if ligada > prazo - 2 or gasto + ligada / 60 * preco > TETO_USD * 0.95:
                    log(f"limite de tempo/dinheiro (ligada {ligada:.1f} min)")
                    s["parada_por_limite"] = True
                    break
        else:
            log("geração A falhou: sem recorte")
        if (time.time() - t_criada) / 60 < prazo - 2:
            ex_seguro(pid, f"cd {W} && tar czf /tmp/logs.tgz tempos.log gpu.txt setup.out setup_cam.out comfy.log comfy_nos.txt log out/*.log out/*.json out/fila.out OK_* FAIL_* 2>/dev/null")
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

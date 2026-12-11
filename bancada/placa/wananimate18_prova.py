# ruff: noqa: E501  (script de bancada: comandos de shell longos ficam numa linha só, de propósito)
"""Prova 18-A com dinheiro: botões de boca do Wan-Animate-2 destilado (pose_strength, 24 qps, 576×1024),
a Lia com o melhor botão, SCAIL-2 no modo animar e (opcional) o Wan-Animate-2 BASE sem destilação.

Placa: A6000 COMUNITÁRIA primeiro (espera até --espera-min), teste de saúde (placa, multiplicação, download >= 50 MB/s);
se não houver ou falhar, A6000 SECURE. Teto US$ 1,20 e 85 min. stopAt + vigia + restarts NEVER/terminateOnExit,
sem volume; no fim apaga SÓ o pod desta prova (pelo id) e relata as máquinas de outros sem tocar nelas.
Medidas locais (sem custo) rodam em paralelo com a placa: bancada/placa/wananimate/medir_saida.sh.
Uso: PYTHONIOENCODING=utf-8 python bancada/placa/wananimate18_prova.py [--espera-min 5]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runpod_sessao as rp  # noqa: E402
import wananimate_prova as wp  # noqa: E402
from joyai11_prova import baixar, esperar_exec, ex, log  # noqa: E402
from wananimate17_prova import apagar_e_conferir, criar, precos  # noqa: E402
from wananimate_prova import ex_seguro, subir_partes  # noqa: E402

RAIZ = rp.RAIZ
AQUI = wp.AQUI
P = RAIZ / "dados" / "insumos" / "prova18" / "a"
P16 = RAIZ / "dados" / "insumos" / "prova16"
P17 = RAIZ / "dados" / "insumos" / "prova17"
TETO_USD = 1.20
MAQ_MAX_MIN = 85
VEL_MIN = 50.0
W = "/root/prova"
GUIA_MED = P16 / "renan5_720.mp4"
GUIA_LIA = P17 / "maiara5_720.mp4"
wp.ORIGINAL.update({"medico": GUIA_MED, "lia": GUIA_LIA})
ENTRADAS = ["ref_medico.jpg", "guia_medico_16.mp4", "guia_medico_24.mp4", "texto_v2_medico.txt", "texto_pose_medico.txt",
            "ref_bar.jpg", "texto_bar.txt", "ref_lia.jpg", "guia_lia_16.mp4", "texto_lia.txt", "texto_pose_lia.txt"]
SCRIPTS = ["setup18.sh", "servidor.sh", "cliente.py", "cliente_v2.py", "cliente_scail.py", "fabrica_nodes.py", "saude.sh"]
MED = "--ref in/ref_medico.jpg --guia in/guia_medico_16.mp4 --texto in/texto_v2_medico.txt --texto-pose in/texto_pose_medico.txt --passos 4 --cache cpu --seed 42"
MEDIR = RAIZ / "bancada" / "placa" / "wananimate" / "medir_saida.sh"
BASE_10 = P17 / "medidas_medico_v2_480_4p.txt"  # pose_strength 1,0 da prova 17 (mesma semente, mesmo fluxo)


def medir(nome: str, par: str, ref: Path, ref2: Path | None = None) -> subprocess.Popen:
    guia = GUIA_MED if par == "medico" else GUIA_LIA
    # caminhos relativos à raiz: o bash chamado pelo Python não abre caminhos com acento ("VÍDEOS")
    rel = [str(Path(x).relative_to(RAIZ).as_posix()) for x in (MEDIR, P, guia, ref)] + ([Path(ref2).relative_to(RAIZ).as_posix()] if ref2 else [])
    # o "bash" sozinho, chamado pelo Python no Windows, abre o bash do WSL (System32); usar o do Git pelo caminho
    cmd = [shutil.which("bash") or "bash", rel[0], rel[1], nome, *rel[2:]]
    env = {**os.environ, "PY": sys.executable}  # o bash chamado pelo Python não acha o python no PATH
    return subprocess.Popen(cmd, cwd=str(RAIZ), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def nota_boca(arq: Path) -> float | None:
    """queixo + lábios (correlação na melhor defasagem) do medidor de boca."""
    try:
        t = arq.read_text(encoding="utf-8", errors="replace")
        q = float(re.search(r"Ritmo.*?correlação ([0-9.-]+)\)", t).group(1))
        lab = float(re.search(r"Abertura.*?correlação ([0-9.-]+)\)", t).group(1))
        return round(q + lab, 3)
    except (OSError, AttributeError, ValueError):
        return None


def esperar_rodada(pid, nome, t_criada, prazo, par, s, limite_min=25) -> dict:
    t_r = time.time()
    while True:
        time.sleep(15)
        if "status=" in ex_seguro(pid, f"cat {W}/out/{nome}.done 2>/dev/null"):
            break
        ligada = (time.time() - t_criada) / 60
        cauda = ex_seguro(pid, f"tail -c 300 {W}/comfy.log | tr '\\r' '\\n' | grep -v '^$' | tail -n 1")
        log(f"  {nome} {(time.time()-t_r)/60:.1f} min (ligada {ligada:.1f}): {cauda.strip()[-160:]}")
        if time.time() - t_r > limite_min * 60 or ligada > prazo - 4:
            log(f"  {nome}: tempo esgotado; cancelando na fila do ComfyUI")
            ex_seguro(pid, "curl -s -X POST 127.0.0.1:8188/interrupt; curl -s -X POST -H 'Content-Type: application/json' -d '{\"clear\":true}' 127.0.0.1:8188/queue")
            break
    r: dict = {"ligada_ao_fim_min": round((time.time() - t_criada) / 60, 2)}
    bruto = P / "bruto"
    try:
        if baixar(pid, f"{W}/out/{nome}.json", bruto / f"{nome}.json"):
            r.update(json.loads((bruto / f"{nome}.json").read_text(encoding="utf-8")))
        r["ok"] = r.get("status") == "success"
        if r["ok"]:
            if baixar(pid, f"{W}/out/{nome}.mp4", bruto / f"{nome}_bruto.mp4"):
                r["ffprobe_final"] = wp.finalizar_local(bruto / f"{nome}_bruto.mp4", par, P / f"{nome}.mp4")
            else:
                r["ok"] = False
            baixar(pid, f"{W}/out/{nome}_mascara.mp4", bruto / f"{nome}_mascara.mp4")
    except Exception as e:  # noqa: BLE001
        r["ok"] = False
        r["erro_baixar"] = repr(e)[:500]
    if r.get("ok"):
        r.pop("log_trecho", None)
    else:
        log(f"{nome} falhou: " + json.dumps({k: r.get(k) for k in ("status", "erro", "erro_trace")}, ensure_ascii=False)[-2500:])
    s["rodadas"][nome] = r
    log(f"{nome}: " + json.dumps({k: r.get(k) for k in ("status", "execucao_s", "amostragem_s", "velocidade", "vram_pico_mib")}, ensure_ascii=False))
    (P / "sessao.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--espera-min", type=int, default=5)
    a = ap.parse_args()
    (P / "bruto").mkdir(parents=True, exist_ok=True)
    s: dict = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "imagem": wp.IMAGEM, "teto_usd": TETO_USD, "tentativas": [], "rodadas": {}}

    def salvar():
        (P / "sessao.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")

    s["saldo_antes"] = rp.saldo()
    s["maquinas_antes"] = [{"id": m.get("id"), "nome": m.get("name"), "estado": m.get("status")} for m in rp.maquinas()]
    log(f"saldo antes: US$ {s['saldo_antes']:.4f}; máquinas na conta: {s['maquinas_antes']}")
    gasto = 0.0
    ligado_min = 0.0
    pid = None
    t_criada = None
    preco = None
    medicoes: dict[str, subprocess.Popen] = {}
    try:
        t_espera = time.time()
        excluir: set = set()
        com = ("NVIDIA RTX A6000", "COMMUNITY")
        seg = ("NVIDIA RTX A6000", "SECURE")
        while True:
            disp = precos()
            log("preços vistos:", {f"{k[0]}|{k[1]}": v for k, v in disp.items() if any(x in k[0] for x in ("5090", "4090", "A6000"))})
            escolha = None
            if com in disp and com not in excluir:
                escolha = com
            elif (time.time() - t_espera > a.espera_min * 60 or com in excluir) and seg in disp and seg not in excluir:
                escolha = seg
            if not escolha:
                if time.time() - t_espera > (a.espera_min + 12) * 60:
                    raise rp.ErroRunPod("nenhuma A6000 disponível")
                log("sem a placa desejada agora; nova consulta em 45 s")
                time.sleep(45)
                continue
            preco = disp[escolha]
            prazo = int(min(MAQ_MAX_MIN - ligado_min, (TETO_USD * 0.95 - gasto) / preco * 60 - 5))
            if prazo < 30:
                raise rp.ErroRunPod(f"o teto não paga uma sessão útil ({prazo} min)")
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
                vel = 0.0
                disco = 0
                for linha in txt.splitlines():
                    if linha.startswith("velocidade_mb_s="):
                        vel = float(linha.split("=")[1].split()[0])
                    if linha.startswith("disco_livre="):
                        disco = int(re.sub(r"\D", "", linha.split("=")[1]) or 0)
                tent["download_mb_s"] = vel
                tent["disco_livre_gb"] = disco
                saudavel = "nvidia_smi_ok" in txt and "matmul_ok" in txt and vel >= VEL_MIN and disco >= 70
                log(f"teste de saúde: {'OK' if saudavel else 'FALHOU'}\n{txt}")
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
        for n in ENTRADAS:
            subir_partes(pid, P / n, f"{W}/in/{n}")
        ex(pid, f"cd {W} && sed -i 's/\\r$//' {' '.join(SCRIPTS)}")
        ex(pid, f"cd {W} && nohup bash setup18.sh > setup.out 2>&1 &")
        t_setup = time.time()
        while True:
            time.sleep(30)
            st = ex_seguro(pid, f"tail -n 3 {W}/tempos.log; ls {W}/SETUP_OK 2>/dev/null; tail -n 1 {W}/pip.log; grep rc= {W}/dl.log")
            m = (time.time() - t_setup) / 60
            log(f"instalação {m:.1f} min:\n" + st[-700:])
            if "SETUP_OK" in st:
                break
            if m > 20:
                raise rp.ErroRunPod("instalação passou de 20 min")
        s["setup_min"] = round((time.time() - t_setup) / 60, 1)
        info = ex_seguro(pid, f"cd {W}; cat gpu.txt ram.txt imports.txt; grep -h rc= pip.log dl.log")
        s["ambiente"] = info
        if "imports_rc=0" not in info or "pip_rc=0" not in info or info.count("dl_rc=0") < 4:
            raise rp.ErroRunPod("instalação incompleta:\n" + info)
        ex(pid, f"bash {W}/servidor.sh")
        t_srv = time.time()
        while True:
            time.sleep(10)
            h = ex_seguro(pid, "curl -s -m 5 127.0.0.1:8188/object_info | python3 -c \"import sys,json;d=json.load(sys.stdin);"
                          "print('NOS', all(k in d for k in ['WanAnimate2ToVideo','WanAnimate2Cache','ContextWindowsManual','WanSCAILToVideo','SCAIL2ColoredMask','SAM3_VideoTrack','FabricaSalvarVideo']))\" 2>/dev/null; "
                          "kill -0 $(cat /root/prova/comfy.pid) 2>/dev/null && echo VIVO || echo MORTO")
            if "NOS True" in h:
                break
            if "NOS False" in h or "MORTO" in h or time.time() - t_srv > 240:
                raise rp.ErroRunPod("ComfyUI sem os nós necessários:\n" + h + ex_seguro(pid, f"tail -n 30 {W}/comfy.log"))
        s["tempo_fixo_min"] = round((time.time() - t_criada) / 60, 2)
        log(f"ComfyUI pronto; tempo fixo {s['tempo_fixo_min']} min")
        salvar()

        def rodar(nome, script, args, par, folga, ref, ref2=None, limite_min=25):
            ligada = (time.time() - t_criada) / 60
            if ligada > prazo - 6 - folga:
                log(f"sem tempo para {nome} ({ligada:.0f} de {prazo} min)")
                s["rodadas"][nome] = {"pulada": f"sem tempo ({ligada:.0f} de {prazo} min)"}
                return {}
            log(f"rodada {nome}: {script} {args}")
            ex(pid, f"cd {W} && nohup python {script} --nome {nome} {args} > out/{nome}.cliente.log 2>&1 &")
            r = esperar_rodada(pid, nome, t_criada, prazo, par, s, limite_min)
            if r.get("ok"):
                medicoes[nome] = medir(nome, par, ref, ref2)
            return r

        ref_med = P16 / "base_medico.png"
        rodar("medico_pose13", "cliente_v2.py", f"{MED} --pose-strength 1.3", "medico", 5, ref_med)
        rodar("medico_pose16", "cliente_v2.py", f"{MED} --pose-strength 1.6 --variante 1", "medico", 5, ref_med)
        # escolhe o melhor pose_strength pelo medidor de boca (queixo + lábios)
        notas = {1.0: nota_boca(BASE_10)}
        for ps, nome in ((1.3, "medico_pose13"), (1.6, "medico_pose16")):
            if nome in medicoes:
                try:
                    medicoes[nome].wait(timeout=600)
                except subprocess.TimeoutExpired:
                    log(f"  medição de {nome} demorou mais de 10 min; fica de fora da escolha")
                notas[ps] = nota_boca(P / f"medidas_{nome}.txt")
        validas = {k: v for k, v in notas.items() if v is not None}
        melhor = max(validas, key=validas.get) if validas else 1.0
        s["pose_strength_notas"] = {str(k): v for k, v in notas.items()}
        s["pose_strength_escolhido"] = melhor
        log(f"notas de boca por pose_strength (queixo+lábios): {notas} -> melhor {melhor}")
        salvar()
        tag = {1.0: "10", 1.3: "13", 1.6: "16"}[melhor]
        rodar("medico_24qps", "cliente_v2.py", f"{MED.replace('guia_medico_16', 'guia_medico_24')} --pose-strength {melhor} --quadros 121 --janelas --fps 24 --variante 2", "medico", 10, ref_med)
        rodar("medico_576", "cliente_v2.py", f"{MED} --pose-strength {melhor} --w 576 --h 1024 --variante 3", "medico", 7, ref_med)
        rodar(f"lia_pose{tag}", "cliente_v2.py", f"--ref in/ref_lia.jpg --guia in/guia_lia_16.mp4 --texto in/texto_lia.txt --texto-pose in/texto_pose_lia.txt --passos 4 --cache cpu --seed 42 --pose-strength {melhor}", "lia", 5,
              P17 / "base_lia.png", P17 / "lia_rosto_mestre.png")
        r6 = rodar("medico_bar_scail2", "cliente_scail.py", "--ref in/ref_bar.jpg --guia in/guia_medico_16.mp4 --texto in/texto_bar.txt --alvo-sam man", "medico", 8, P17 / "base_medico_bar.png", limite_min=30)
        if r6.get("ok"):
            rodar("medico_scail2", "cliente_scail.py", "--ref in/ref_medico.jpg --guia in/guia_medico_16.mp4 --texto in/texto_v2_medico.txt --alvo-sam man", "medico", 6, ref_med)
        gasto_ate = gasto + (time.time() - t_criada) / 3600 * preco
        if gasto_ate + 18 / 60 * preco <= TETO_USD * 0.95:
            rodar("medico_bar_base12", "cliente_v2.py", "--ref in/ref_bar.jpg --guia in/guia_medico_16.mp4 --texto in/texto_bar.txt --texto-pose in/texto_pose_medico.txt --passos 12 --cfg 1 --sampler euler --cache cpu --seed 42 --unet wan_animate_2_int8_convrot.safetensors --esperar-flag BASE_OK",
                  "medico", 18, P17 / "base_medico_bar.png", limite_min=18)
        s["fundo_dl"] = ex_seguro(pid, f"grep -E 'scail|base|dl_' {W}/tempos.log | tail -n 20; ls {W} | grep -E 'OK'")
        for f in ("tempos.log", "setup.out", "pip.log", "dl.log", "fundo_dl.log", "imports.txt", "vram.log", "comfy.log", "gpu.txt", "ram.txt", "saude.txt"):
            try:
                ex(pid, f"tail -c 300000 {W}/{f} > /tmp/{f}.tail 2>/dev/null")
                baixar(pid, f"/tmp/{f}.tail", P / "bruto" / "logs" / f)
            except Exception as e:  # noqa: BLE001
                log("  não baixei", f, e)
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
        s["minhas_maquinas_restantes"] = [m for m in z["maquinas"] if pid and m.get("id") == pid]
        s["maquinas_de_outros_vistas"] = [m for m in z["maquinas"] if not (pid and m.get("id") == pid)]
        log("conferir_zero():", json.dumps(z, ensure_ascii=False))
        salvar()
        for nome, pr in medicoes.items():
            try:
                pr.wait(timeout=900)
            except subprocess.TimeoutExpired:
                log("  medição local demorou:", nome)
        time.sleep(30)
        s["saldo_depois"] = rp.saldo()
        s["gasto_saldo_usd"] = round(s["saldo_antes"] - s["saldo_depois"], 4)
        s["fim"] = time.strftime("%Y-%m-%d %H:%M:%S")
        log(f"saldo depois: US$ {s['saldo_depois']:.4f} (variação US$ {s['gasto_saldo_usd']}, calculado US$ {s['custo_calculado_usd']}; "
            "a variação inclui a outra placa da conta, se houver)")
        salvar()


if __name__ == "__main__":
    main()

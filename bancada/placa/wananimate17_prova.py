# ruff: noqa: E501  (script de bancada: comandos de shell longos ficam numa linha só, de propósito)
"""Prova 17 com dinheiro: Wan-Animate-2 destilado (int8, ComfyUI nativo) numa placa de produção.

Rodadas: médico 4 passos, cenários com vida (bar, Times Square), a Lia, 30 qps com janelas, 6 passos,
cache na placa, ampliação aberta (SeedVR2 3B int8) e 720p. Ordem e textos no RODADAS abaixo.

Placa: primeiro RTX 5090 COMMUNITY (espera até --espera-min); teste de saúde no 1º minuto (nvidia-smi,
multiplicação na placa, download de 1,26 GB do Hugging Face >= 30 MB/s). Se falhar: apaga e vai para
5090 SECURE (se o teto pagar >= 45 min) e depois A6000 SECURE.
Travas de sempre: stopAt, vigia `runpodctl remove pod`, restarts NEVER + terminateOnExit, try/finally que apaga
SÓ o pod desta prova pelo id e confere zero máquinas e volumes. Teto US$ 2,00 e 85 min de máquina no total.
Controle ao vivo: dados/insumos/prova17/controle.json, lido antes de cada rodada
  {"pular": ["nome", ...], "ligar": ["medico_bar_v2_480_6p_forte", ...]}.
Uso: PYTHONIOENCODING=utf-8 python bancada/placa/wananimate17_prova.py [--espera-min 5]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runpod_sessao as rp  # noqa: E402
import wananimate_prova as wp  # noqa: E402
from joyai11_prova import baixar, esperar_exec, ex, log  # noqa: E402
from wananimate_prova import ex_seguro, subir_partes  # noqa: E402

RAIZ = rp.RAIZ
AQUI = wp.AQUI
P16 = RAIZ / "dados" / "insumos" / "prova16"
P17 = RAIZ / "dados" / "insumos" / "prova17"
IMAGEM = wp.IMAGEM
NOME = "fabrica-wananimate-prova"
TETO_USD = 2.00
MAQ_MAX_MIN = 85
DISCO_GB = 70
W = "/root/prova"
FFMPEG = wp.FFMPEG
wp.ORIGINAL.update({"medico": P16 / "renan5_720.mp4", "lia": P17 / "maiara5_720.mp4"})
ENTRADAS = ["ref_medico.jpg", "ref_bar.jpg", "ref_ny.jpg", "ref_lia.jpg", "guia_medico_16.mp4", "guia_medico_30.mp4",
            "guia_lia_16.mp4", "texto_v2_medico.txt", "texto_pose_medico.txt", "texto_bar.txt", "texto_bar_forte.txt",
            "texto_ny.txt", "texto_lia.txt", "texto_pose_lia.txt"]
SCRIPTS = ["setup17.sh", "servidor.sh", "cliente.py", "cliente_v2.py", "cliente_sr.py", "fabrica_nodes.py", "saude.sh"]
MED = "--guia in/guia_medico_16.mp4 --texto-pose in/texto_pose_medico.txt"
# (nome, script, args, folga em min, par para a voz, ligada por padrão?)
RODADAS = [
    ("medico_v2_480_4p", "cliente_v2.py", f"--ref in/ref_medico.jpg {MED} --texto in/texto_v2_medico.txt --passos 4 --cache CACHE", 5, "medico", True),
    ("medico_bar_v2_480_4p", "cliente_v2.py", f"--ref in/ref_bar.jpg {MED} --texto in/texto_bar.txt --passos 4 --cache CACHE", 5, "medico", True),
    ("medico_ny_v2_480_4p", "cliente_v2.py", f"--ref in/ref_ny.jpg {MED} --texto in/texto_ny.txt --passos 4 --cache CACHE", 5, "medico", True),
    ("lia_v2_480_4p", "cliente_v2.py", "--ref in/ref_lia.jpg --guia in/guia_lia_16.mp4 --texto in/texto_lia.txt --texto-pose in/texto_pose_lia.txt --passos 4 --cache CACHE", 5, "lia", True),
    ("medico_bar_v2_480_6p_forte", "cliente_v2.py", f"--ref in/ref_bar.jpg {MED} --texto in/texto_bar_forte.txt --passos 6 --cache CACHE", 6, "medico", False),
    ("medico_v2_480_4p_30qps", "cliente_v2.py", "--ref in/ref_medico.jpg --guia in/guia_medico_30.mp4 --texto-pose in/texto_pose_medico.txt --texto in/texto_v2_medico.txt --passos 4 --cache CACHE --quadros 153 --janelas --fps 30", 10, "medico", True),
    ("medico_v2_480_6p", "cliente_v2.py", f"--ref in/ref_medico.jpg {MED} --texto in/texto_v2_medico.txt --passos 6 --cache CACHE --variante 1", 6, "medico", True),
    ("medico_v2_480_4p_cachegpu", "cliente_v2.py", f"--ref in/ref_medico.jpg {MED} --texto in/texto_v2_medico.txt --passos 4 --cache gpu --variante 2", 5, "medico", True),
    ("medico_v2_480_4p_sr1080", "cliente_sr.py", "--entrada out/medico_v2_480_4p.mp4 --w 1080 --h 1920 --fps 16", 8, "medico", True),
    ("medico_v2_720_4p", "cliente_v2.py", f"--ref in/ref_medico.jpg {MED} --texto in/texto_v2_medico.txt --passos 4 --cache CACHE --w 720 --h 1280", 10, "medico", True),
]


def controle() -> dict:
    try:
        return json.loads((P17 / "controle.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def precos() -> dict:
    disp = {}
    for nuvem in ("COMMUNITY", "SECURE"):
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
                    prazo_min=prazo, comando_principal=cmd, portas=["22/tcp"], ram_min_gb=24)


def apagar_e_conferir(pid: str) -> list:
    for _ in range(5):
        try:
            rp.apagar(pid)
            break
        except Exception as e:  # noqa: BLE001
            log("  falha ao apagar, de novo:", e)
            time.sleep(10)
    for _ in range(12):
        restam = [m["id"] for m in rp.maquinas() if m.get("id") == pid or str(m.get("name", "")) == NOME]
        if not restam:
            return []
        for m in restam:
            rp.apagar(m)
        time.sleep(10)
    return restam


def concatenar_trechos(trechos: list[Path], final: Path) -> None:
    """Junta trechos ampliados que se sobrepõem em 1 quadro (tira o 1º quadro dos seguintes)."""
    lista = []
    for i, t in enumerate(trechos):
        if i == 0:
            lista.append(t)
            continue
        cortado = t.with_name(t.stem + "_cort.mp4")
        subprocess.run([str(FFMPEG / "ffmpeg.exe"), "-y", "-loglevel", "error", "-i", str(t), "-vf", "select=gte(n\\,1),setpts=N/16/TB",
                        "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", str(cortado)], check=True)
        lista.append(cortado)
    txt = final.with_suffix(".txt")
    txt.write_text("".join(f"file '{p.as_posix()}'\n" for p in lista), encoding="utf-8")
    subprocess.run([str(FFMPEG / "ffmpeg.exe"), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(txt),
                    "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-r", "16", str(final)], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--espera-min", type=int, default=5)
    a = ap.parse_args()
    bruto = P17 / "bruto"
    bruto.mkdir(parents=True, exist_ok=True)
    sessao = P17 / "sessao.json"
    s: dict = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "imagem": IMAGEM, "teto_usd": TETO_USD, "tentativas": [], "rodadas": {},
               "modelo": "Wan-Animate-2 distill int8 convrot (Comfy-Org), ComfyUI v0.48.1 nativo; ampliação SeedVR2 3B int8"}

    def salvar():
        sessao.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")

    s["saldo_antes"] = rp.saldo()
    log(f"saldo antes: US$ {s['saldo_antes']:.4f}")
    gasto = 0.0
    ligado_min = 0.0
    pid = None
    t_criada = None
    preco = None
    try:
        # ------------------------------------------------ escolher placa saudável
        t_espera = time.time()
        excluir: set = set()
        while True:
            disp = precos()
            log("preços vistos:", {f"{k[0]}|{k[1]}": v for k, v in disp.items() if any(x in k[0] for x in ("5090", "4090", "A6000"))})
            escolha = None
            com = ("NVIDIA GeForce RTX 5090", "COMMUNITY")
            if com in disp and com not in excluir:
                escolha = com
            elif time.time() - t_espera > a.espera_min * 60:
                for op in (("NVIDIA GeForce RTX 5090", "SECURE"), ("NVIDIA RTX A6000", "SECURE")):
                    if op in disp and op not in excluir:
                        p = disp[op]
                        prazo_ok = min(MAQ_MAX_MIN - ligado_min, (TETO_USD * 0.95 - gasto) / p * 60 - 5)
                        if prazo_ok >= 45:
                            escolha = op
                            break
            if not escolha:
                if time.time() - t_espera > (a.espera_min + 10) * 60:
                    raise rp.ErroRunPod("nenhuma placa saudável disponível dentro do teto")
                log("sem a placa desejada agora; nova consulta em 60 s")
                time.sleep(60)
                continue
            preco = disp[escolha]
            prazo = int(min(MAQ_MAX_MIN - ligado_min, (TETO_USD * 0.95 - gasto) / preco * 60 - 5))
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
                tent["saude_s"] = round(time.time() - t_s)
                vel = 0.0
                for linha in txt.splitlines():
                    if linha.startswith("velocidade_mb_s="):
                        vel = float(linha.split("=")[1].split()[0])
                tent["download_mb_s"] = vel
                saudavel = "nvidia_smi_ok" in txt and "matmul_ok" in txt and vel >= 30
                log(f"teste de saúde ({tent['saude_s']} s): {'OK' if saudavel else 'FALHOU'}\n{txt}")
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
        cache_padrao = "cpu"
        try:
            ram = int(tent["saude"].split("ram_total_gb=")[1].split()[0])
            if ram < 48:
                cache_padrao = "gpu"
        except (IndexError, ValueError, KeyError):
            pass
        s["cache_padrao"] = cache_padrao
        log(f"cache do v2: {cache_padrao}")

        # ------------------------------------------------ instalar
        for n in SCRIPTS:
            if n != "saude.sh":
                subir_partes(pid, AQUI / n, f"{W}/{n}")
        for n in ENTRADAS:
            subir_partes(pid, P17 / n, f"{W}/in/{n}")
        ex(pid, f"cd {W} && sed -i 's/\\r$//' {' '.join(SCRIPTS)}")
        s["envio_ok_s"] = round(time.time() - t_criada)
        ex(pid, f"cd {W} && nohup bash setup17.sh > setup.out 2>&1 &")
        t_setup = time.time()
        while True:
            time.sleep(30)
            st = ex_seguro(pid, f"tail -n 4 {W}/tempos.log; ls {W}/SETUP_OK 2>/dev/null; tail -n 1 {W}/pip.log; grep rc= {W}/dl.log")
            m = (time.time() - t_setup) / 60
            log(f"instalação {m:.1f} min:\n" + st[-900:])
            if "SETUP_OK" in st:
                break
            if m > 20:
                raise rp.ErroRunPod("instalação passou de 20 min")
        s["setup_min"] = round((time.time() - t_setup) / 60, 1)
        info = ex_seguro(pid, f"cd {W}; cat gpu.txt ram.txt imports.txt; grep -h rc= pip.log dl.log")
        s["ambiente"] = info
        log("ambiente:\n" + info)
        if "imports_rc=0" not in info or "pip_rc=0" not in info or info.count("dl_rc=0") < 6:
            raise rp.ErroRunPod("instalação incompleta")
        ex(pid, f"bash {W}/servidor.sh")
        t_srv = time.time()
        while True:
            time.sleep(10)
            h = ex_seguro(pid, "curl -s -m 5 127.0.0.1:8188/object_info | python3 -c \"import sys,json;d=json.load(sys.stdin);"
                          "print('NOS', all(k in d for k in ['WanAnimate2ToVideo','WanAnimate2Cache','ContextWindowsManual','SeedVR2Conditioning','FabricaSalvarVideo']))\" 2>/dev/null; "
                          "kill -0 $(cat /root/prova/comfy.pid) 2>/dev/null && echo VIVO || echo MORTO")
            if "NOS True" in h:
                break
            if "NOS False" in h or "MORTO" in h or time.time() - t_srv > 240:
                raise rp.ErroRunPod("ComfyUI sem os nós necessários:\n" + h + ex_seguro(pid, f"tail -n 30 {W}/comfy.log"))
        s["comfy_pronto_s"] = round(time.time() - t_srv)
        s["tempo_fixo_min"] = round((time.time() - t_criada) / 60, 2)
        log(f"ComfyUI pronto; tempo fixo {s['tempo_fixo_min']} min")
        salvar()

        # ------------------------------------------------ rodadas
        for nome, script, args, folga, par, padrao in RODADAS:
            ctl = controle()
            if nome in ctl.get("pular", []) or (not padrao and nome not in ctl.get("ligar", [])):
                log(f"pulando {nome} (controle)")
                continue
            ligada = (time.time() - t_criada) / 60
            if ligada > prazo - 6 - folga:
                log(f"sem tempo para {nome} ({ligada:.0f} de {prazo} min)")
                continue
            if script == "cliente_sr.py" and not s["rodadas"].get("medico_v2_480_4p", {}).get("ok"):
                continue
            args = args.replace("CACHE", cache_padrao)
            log(f"rodada {nome}: {script} {args}")
            ex(pid, f"cd {W} && nohup python {script} --nome {nome} {args} > out/{nome}.cliente.log 2>&1 &")
            r = esperar_rodada(pid, nome, t_criada, prazo, par, bruto, s)
            if script == "cliente_sr.py" and not r.get("ok") and (time.time() - t_criada) / 60 < prazo - 12:
                log("ampliação inteira falhou; tentando por trechos de 21 quadros")
                trechos = []
                for i, pular in enumerate((0, 20, 40, 60)):
                    nt = f"{nome}_t{i}"
                    ex(pid, f"cd {W} && nohup python cliente_sr.py --nome {nt} {args} --pular {pular} --quadros 21 > out/{nt}.cliente.log 2>&1 &")
                    rt = esperar_rodada(pid, nt, t_criada, prazo, None, bruto, s)
                    if not rt.get("ok"):
                        break
                    trechos.append(bruto / f"{nt}_bruto.mp4")
                if len(trechos) == 4:
                    concatenar_trechos(trechos, bruto / f"{nome}_bruto.mp4")
                    r["ok"] = True
                    r["por_trechos"] = True
                    r["execucao_s"] = round(sum(s["rodadas"][f"{nome}_t{i}"].get("execucao_s") or 0 for i in range(4)), 2)
                    r["ffprobe_final"] = wp.finalizar_local(bruto / f"{nome}_bruto.mp4", par, P17 / f"{nome}.mp4")
                    s["rodadas"][nome] = r
                    salvar()

        for f in ("tempos.log", "setup.out", "pip.log", "dl.log", "imports.txt", "vram.log", "comfy.log", "gpu.txt", "ram.txt", "saude.txt"):
            try:
                ex(pid, f"tail -c 300000 {W}/{f} > /tmp/{f}.tail 2>/dev/null")
                baixar(pid, f"/tmp/{f}.tail", bruto / "logs" / f)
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
        log("conferir_zero():", json.dumps(z, ensure_ascii=False))
        salvar()
        time.sleep(90)
        s["saldo_depois"] = rp.saldo()
        s["gasto_saldo_usd"] = round(s["saldo_antes"] - s["saldo_depois"], 4)
        s["fim"] = time.strftime("%Y-%m-%d %H:%M:%S")
        log(f"saldo depois: US$ {s['saldo_depois']:.4f} (variação US$ {s['gasto_saldo_usd']}, calculado US$ {s['custo_calculado_usd']})")
        salvar()


def esperar_rodada(pid, nome, t_criada, prazo, par, bruto, s) -> dict:
    t_r = time.time()
    while True:
        time.sleep(15)
        if "status=" in ex_seguro(pid, f"cat {W}/out/{nome}.done 2>/dev/null"):
            break
        ligada = (time.time() - t_criada) / 60
        cauda = ex_seguro(pid, f"tail -c 300 {W}/comfy.log | tr '\\r' '\\n' | grep -v '^$' | tail -n 1")
        log(f"  {nome} {(time.time()-t_r)/60:.1f} min (ligada {ligada:.1f}): {cauda.strip()[-160:]}")
        if time.time() - t_r > 25 * 60 or ligada > prazo - 4:
            log(f"  {nome}: tempo esgotado")
            break
    r: dict = {"ligada_ao_fim_min": round((time.time() - t_criada) / 60, 2)}
    try:
        if baixar(pid, f"{W}/out/{nome}.json", bruto / f"{nome}.json"):
            r.update(json.loads((bruto / f"{nome}.json").read_text(encoding="utf-8")))
        r["ok"] = r.get("status") == "success"
        if r["ok"]:
            if baixar(pid, f"{W}/out/{nome}.mp4", bruto / f"{nome}_bruto.mp4"):
                if par:
                    r["ffprobe_final"] = wp.finalizar_local(bruto / f"{nome}_bruto.mp4", par, P17 / f"{nome}.mp4")
            else:
                r["ok"] = False
    except Exception as e:  # noqa: BLE001
        r["ok"] = False
        r["erro_baixar"] = repr(e)[:500]
    if r.get("ok"):
        r.pop("log_trecho", None)
    else:
        log(f"{nome} falhou: " + json.dumps({k: r.get(k) for k in ("status", "erro", "erro_trace")}, ensure_ascii=False)[-2500:])
    s["rodadas"][nome] = r
    log(f"{nome}: " + json.dumps({k: r.get(k) for k in ("status", "execucao_s", "amostragem_s", "velocidade", "vram_pico_mib")}, ensure_ascii=False))
    (P17 / "sessao.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
    return r


if __name__ == "__main__":
    main()

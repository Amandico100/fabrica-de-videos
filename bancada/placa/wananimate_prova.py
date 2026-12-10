# ruff: noqa: E501  (script de bancada: comandos de shell longos ficam numa linha só, de propósito)
"""Prova com dinheiro, numa placa alugada no RunPod, via ComfyUI sem tela, modo "animar a imagem":
  - v1: Wan2.2-Animate-14B (fp8 v2 do kijai) + LoRA de destilação lightx2v (cfg 1, 4 passos);
  - v2: Wan-Animate-2 destilado (int8 convrot, Comfy-Org), fluxo oficial `video_wan_animate2_distilled`
    (10 passos, lcm, shift 5, cfg 1), com e sem o nó WanAnimate2Cache (pedido do coordenador no meio da prova).

Mesmo desenho do `joyai11_prova.py` / `latentsync_prova.py`, com três desligamentos:
  (a) stopAt na criação;
  (b) dentro da máquina: processo principal com prazo + restarts NEVER/terminateOnExit, e um vigia
      `runpodctl remove pod` 5 min depois do prazo;
  (c) aqui: try/finally que apaga (DELETE) SÓ a máquina desta prova e confere pela API.
Nunca chama limpar(): pode haver outra sessão `fabrica-` no mesmo saldo.

Teto: US$ 2,00 (prazo = menor entre 90 min e o que o teto paga ao preço da placa). Sem volume.
Fluxo: nós nativos do ComfyUI (WanAnimateToVideo) + pré-processo do kijai (ViTPose-H + YOLOv10m, rosto real
recortado) + nós próprios de carregar/salvar (`wananimate/fabrica_nodes.py`). Montagem em `wananimate/cliente.py`.
A chave fica no .env e nunca é impressa; nenhuma chave vai para a máquina (pesos públicos).

Uso (da raiz do projeto):
  PYTHONIOENCODING=utf-8 python bancada/placa/wananimate_prova.py [--espera-min 10] [--sem-extras]
"""

from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runpod_sessao as rp  # noqa: E402
from joyai11_prova import baixar, esperar_exec, ex, ex_out, log  # noqa: E402

RAIZ = rp.RAIZ
AQUI = Path(__file__).resolve().parent / "wananimate"
P14 = RAIZ / "dados" / "insumos" / "prova14"
SAIDA = RAIZ / "dados" / "insumos" / "prova15"
IMAGEM = "runpod/pytorch:3.0.0-cu1281-torch291-ubuntu2404"
NOME = "fabrica-wananimate-prova"
TETO_USD = 2.00
PRAZO_MAX_MIN = 80  # 90 min no total da missão; a 1ª tentativa gastou 7,2
PRECO_MAX_H = 1.40
SETUP_MAX_MIN = 25
DISCO_GB = 90
W = "/root/prova"
# ordem de preferência: (placa, nuvem)
PREFERENCIA = [
    ("NVIDIA GeForce RTX 5090", "COMMUNITY"), ("NVIDIA GeForce RTX 4090", "COMMUNITY"),
    ("NVIDIA GeForce RTX 5090", "SECURE"), ("NVIDIA GeForce RTX 4090", "SECURE"),
    ("NVIDIA RTX A6000", "COMMUNITY"), ("NVIDIA RTX A6000", "SECURE"),
]
# ref_medio.jpg = quadro_c_medio.png em JPEG qualidade máxima (envio 9x menor); guia = clip5_medio_720 a 16 qps, 81 quadros
ARQS = {"ref_medio": SAIDA / "ref_medio.jpg", "guia_medio": SAIDA / "guia_medio_16.mp4"}
ORIGINAL = {"medio": P14 / "clip5_medio_720.mp4"}
FFMPEG = Path(r"C:\Users\amand\tools\ffmpeg\bin")
V1 = "--ref in/ref_medio.jpg --guia in/guia_medio_16.mp4"
# (nome, script, args, minutos de folga que a rodada precisa antes do prazo), em ordem de prioridade
RODADAS = [
    ("pre_medio", "cliente.py", f"{V1} --so-pre", 5),
    ("wan_medio_480_4p", "cliente.py", f"{V1} --w 480 --h 832 --passos 4 --cfg 1 --lora 1.0 --sampler lcm", 6),
    ("wan_medio_480_4p_quente", "cliente.py", f"{V1} --w 480 --h 832 --passos 4 --cfg 1 --lora 1.0 --sampler lcm --variante 1", 5),
    ("wan2_medio_480_10p_cache", "cliente_v2.py", "--passos 10 --cache cpu", 8),
    ("wan2_medio_480_10p_cache_quente", "cliente_v2.py", "--passos 10 --cache cpu --variante 1", 6),
    ("wan2_medio_480_10p_semcache", "cliente_v2.py", "--passos 10 --cache nao --variante 2", 8),
    ("wan2_medio_480_4p_cache", "cliente_v2.py", "--passos 4 --cache cpu --variante 3", 5),
    ("wan2_medio_720_10p_cache", "cliente_v2.py", "--w 720 --h 1280 --passos 10 --cache cpu", 14),
    ("wan_medio_720_4p", "cliente.py", f"{V1} --w 720 --h 1280 --passos 4 --cfg 1 --lora 1.0 --sampler lcm", 10),
]


def ex_seguro(pid: str, cmd: str) -> str:
    """Para os laços de espera: um 504/erro passageiro do `exec` não pode derrubar a sessão."""
    try:
        return ex_out(pid, cmd)
    except Exception as e:  # noqa: BLE001
        log("  exec falhou (sigo esperando):", str(e)[:160])
        return ""


def subir_partes(pid: str, local: Path, remoto: str) -> None:
    """Envio idempotente: cada parte (~240 KB de base64) vai para um arquivo numerado; reenvio sobrescreve.

    A 1ª tentativa caiu com HTTP 504 no envio por `exec` com corpo de 800 KB enquanto a máquina instalava.
    """
    b = base64.b64encode(local.read_bytes()).decode()
    pedacos = [b[i:i + 4000] for i in range(0, len(b), 4000)]
    grupos = [pedacos[i:i + 60] for i in range(0, len(pedacos), 60)]
    ex(pid, f"rm -rf {remoto}.partes && mkdir -p {remoto}.partes $(dirname {remoto})")
    for n, grupo in enumerate(grupos):
        for tent in range(8):
            try:
                r = rp._req("POST", f"/pods/{pid}/exec", {
                    "command": ["python3", "-c", "import sys;open(sys.argv[1],'w').write(''.join(sys.argv[2:]))",
                                f"{remoto}.partes/{n:05d}", *grupo], "timeoutSeconds": 25}, tentativas=1, timeout=60)
                if r.get("exitCode") in (0, None):
                    break
                raise rp.ErroRunPod(str(r.get("stderr"))[:300])
            except rp.ErroRunPod as e:
                log(f"  parte {n} de {local.name}: {str(e)[:160]} (nova tentativa {tent + 1})")
                time.sleep(min(10 + 10 * tent, 60))
        else:
            raise rp.ErroRunPod(f"não consegui enviar {local.name}")
    r = ex(pid, f"cat {remoto}.partes/* | base64 -d > {remoto} && rm -rf {remoto}.partes && stat -c %s {remoto}")
    tam = int((r.get("stdout") or "0").strip() or 0)
    if tam != local.stat().st_size:
        raise rp.ErroRunPod(f"tamanho errado ao subir {local.name}: {tam} != {local.stat().st_size}")


def escolher_e_criar(espera_min: int) -> tuple[dict, float, str, str, int]:
    fim = time.time() + espera_min * 60
    while True:
        disp = {}
        for nuvem in ("COMMUNITY", "SECURE"):
            for g in rp.placas(None, nuvem):
                preco = (g.get("price") or {}).get("community" if nuvem == "COMMUNITY" else "secure")
                cudas = [c["version"] for c in g.get("cudaVersions", []) if c.get("available")]
                cuda_ok = any(tuple(map(int, v.split("."))) >= (12, 8) for v in cudas)
                if preco and g.get("availability") != "NONE" and cuda_ok:
                    disp[(g["id"], nuvem)] = preco
        log("preços vistos:", {f"{k[0]}|{k[1]}": v for k, v in disp.items()
                              if any(x in k[0] for x in ("5090", "4090", "A6000"))})
        for gpu_id, nuvem in PREFERENCIA:
            preco = disp.get((gpu_id, nuvem))
            if not preco or preco > PRECO_MAX_H:
                continue
            prazo = int(min(PRAZO_MAX_MIN, (TETO_USD * 0.95) / preco * 60 - 5))
            vigia_s = prazo * 60
            cmd = (f"(nohup sh -c 'sleep {vigia_s + 300}; runpodctl remove pod $RUNPOD_POD_ID' > /root/vigia.log 2>&1 &); "
                   "if [ -x /start.sh ]; then (nohup /start.sh > /root/start.log 2>&1 &); fi; "
                   f"echo vigia-armado-{vigia_s}s; sleep {vigia_s}; echo prazo-acabou")
            log(f"tentando criar {gpu_id} {nuvem} a US$ {preco}/h, prazo {prazo} min "
                f"(pior caso US$ {preco * (prazo + 5) / 60:.2f})")
            try:
                pod = rp.criar(nome=NOME, imagem=IMAGEM, gpu_id=gpu_id, nuvem=nuvem, cuda_min="12.8",
                               disco_gb=DISCO_GB, prazo_min=prazo, comando_principal=cmd,
                               portas=["22/tcp"], ram_min_gb=24)
                return pod, preco, gpu_id, nuvem, prazo
            except rp.ErroRunPod as e:
                log("  criação recusada:", str(e)[:400])
        if time.time() > fim:
            raise rp.ErroRunPod(f"nenhuma placa da lista até US$ {PRECO_MAX_H}/h em {espera_min} min")
        log("sem placa adequada agora; nova consulta em 60 s")
        time.sleep(60)


def minhas_sobras() -> list[str]:
    """Só as máquinas desta prova. Nunca toca em outras `fabrica-`."""
    return [m["id"] for m in rp.maquinas() if str(m.get("name", "")) == NOME]


def finalizar_local(bruto: Path, par: str, final: Path) -> str:
    """16 qps -> 30 qps (repetição de quadros, sem inventar quadro) + voz original do vídeo-guia."""
    cmd = [str(FFMPEG / "ffmpeg.exe"), "-y", "-loglevel", "error", "-i", str(bruto), "-i", str(ORIGINAL[par]),
           "-map", "0:v:0", "-map", "1:a:0", "-vf", "fps=30", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", str(final)]
    subprocess.run(cmd, check=True)
    pr = subprocess.run([str(FFMPEG / "ffprobe.exe"), "-v", "error", "-show_entries",
                         "stream=codec_type,width,height,r_frame_rate,nb_frames:format=duration",
                         "-of", "compact", str(final)], capture_output=True, text=True)
    return pr.stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--espera-min", type=int, default=10)
    a = ap.parse_args()
    bruto_dir = SAIDA / "bruto"
    bruto_dir.mkdir(parents=True, exist_ok=True)
    sessao_json = SAIDA / "wananimate_sessao.json"
    s: dict = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "imagem": IMAGEM, "teto_usd": TETO_USD, "rodadas": {},
               "fluxo": {"comfyui": "v0.48.1", "nos": "nativos WanAnimateToVideo + kijai/ComfyUI-WanAnimatePreprocess",
                         "modelo": "Kijai/WanVideo_comfy_fp8_scaled Wan2_2-Animate-14B_fp8_scaled_e4m3fn_KJ_v2",
                         "lora": "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16",
                         "texto": "umt5_xxl_fp8_e4m3fn_scaled", "clip_vision": "clip_vision_h",
                         "vae": "wan_2.1_vae", "pose": "vitpose_h_wholebody + yolov10m (onnx)",
                         "modo": "animate (sem background_video e sem character_mask)",
                         "quadros": 81, "qps_modelo": 16, "seed": 42}}

    def salvar():
        sessao_json.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")

    s["saldo_antes"] = rp.saldo()
    log(f"saldo antes: US$ {s['saldo_antes']:.4f} (outra sessão pode usar o mesmo saldo: custo = minutos × preço)")
    for m in minhas_sobras():
        rp.apagar(m)
        log("apaguei sobra minha:", m)
    pid = None
    t_criada = None
    prazo = PRAZO_MAX_MIN
    try:
        pod, preco, gpu_id, nuvem, prazo = escolher_e_criar(a.espera_min)
        pid = pod["id"]
        t_criada = time.time()
        s.update(pod_id=pid, placa=gpu_id, nuvem=nuvem, preco_h=preco, prazo_min=prazo,
                 criada_em=time.strftime("%Y-%m-%d %H:%M:%S"), stop_at=pod.get("stopAt"), restarts=pod.get("restarts"))
        salvar()
        log(f"máquina criada {pid}, stopAt={pod.get('stopAt')}, restarts={pod.get('restarts')}")
        p = rp.esperar_rodando(pid, limite_s=900)
        s["data_center"] = p.get("dataCenterId")
        esperar_exec(pid)
        s["exec_ok_s"] = round(time.time() - t_criada)
        log(f"exec respondendo em {s['exec_ok_s']} s")

        scripts = ("setup.sh", "servidor.sh", "cliente.py", "cliente_v2.py", "fabrica_nodes.py")
        for nome in scripts:
            subir_partes(pid, AQUI / nome, f"{W}/{nome}")
        for k in ("ref_medio", "guia_medio"):  # antes da instalação: a máquina ainda está folgada
            subir_partes(pid, ARQS[k], f"{W}/in/{ARQS[k].name}")
        ex(pid, f"cd {W} && sed -i 's/\\r$//' {' '.join(scripts)}")
        s["envio_ok_s"] = round(time.time() - t_criada)
        log(f"arquivos enviados em {s['envio_ok_s']} s desde a criação; instalando")
        ex(pid, f"cd {W} && nohup bash setup.sh > setup.out 2>&1 &")
        t_setup = time.time()
        while True:
            st = ex_seguro(pid, f"cat {W}/tempos.log | tail -n 6; ls {W}/SETUP_OK 2>/dev/null; tail -n 2 {W}/pip.log; "
                        f"cat {W}/dl.log | grep rc=; du -sh /root/hf /root/ComfyUI/models 2>/dev/null")
            m = (time.time() - t_setup) / 60
            log(f"instalação {m:.1f} min:\n" + st[-1200:])
            if "SETUP_OK" in st:
                break
            if m > SETUP_MAX_MIN:
                raise rp.ErroRunPod(f"instalação passou de {SETUP_MAX_MIN} min")
            time.sleep(45)
        s["setup_min"] = round((time.time() - t_setup) / 60, 1)
        info = ex_out(pid, f"cd {W}; cat gpu.txt ram.txt commit.txt imports.txt; grep -h rc= pip.log dl.log")
        log("ambiente:\n" + info)
        s["ambiente"] = info
        if "imports_rc=0" not in info or "pip_rc=0" not in info or info.count("dl_rc=0") < 8:
            log("pip.log (fim):\n" + ex_out(pid, f"tail -n 30 {W}/pip.log")[-3000:])
            raise rp.ErroRunPod("instalação incompleta")

        ex(pid, f"bash {W}/servidor.sh")
        t_srv = time.time()
        while True:
            time.sleep(15)
            h = ex_seguro(pid, "curl -s -m 5 127.0.0.1:8188/object_info | python3 -c \"import sys,json;d=json.load(sys.stdin);"
                       "print('NOS', all(k in d for k in ['WanAnimateToVideo','PoseAndFaceDetection','DrawViTPose',"
                       "'FabricaSalvarVideo','TrimVideoLatent','WanAnimate2ToVideo','WanAnimate2Cache']))\" 2>/dev/null; "
                       f"grep -E 'IMPORT FAILED|Traceback' {W}/comfy.log | head -n 3; "
                       "kill -0 $(cat /root/prova/comfy.pid) 2>/dev/null && echo VIVO || echo MORTO")
            if "NOS True" in h:
                break
            if "NOS False" in h or "MORTO" in h or time.time() - t_srv > 300:
                log("ComfyUI não ficou pronto:\n" + h + "\n" + ex_out(pid, f"tail -n 40 {W}/comfy.log")[-3000:])
                raise rp.ErroRunPod("ComfyUI sem os nós necessários")
        s["comfy_pronto_s"] = round(time.time() - t_srv)
        log(f"ComfyUI pronto em {s['comfy_pronto_s']} s; nós conferidos")
        s["tempo_fixo_ate_comfy_min"] = round((time.time() - t_criada) / 60, 2)
        salvar()

        par = "medio"
        for nome, script, args, folga in RODADAS:
            ligada = (time.time() - t_criada) / 60
            if script == "cliente.py" and nome != "pre_medio" and not s["rodadas"].get("pre_medio", {}).get("ok"):
                log(f"pré-processo do v1 falhou; pulo {nome}")
                continue
            if ligada > prazo - 6 - folga:
                log(f"sem tempo para {nome} ({ligada:.0f} de {prazo} min)")
                continue
            log(f"rodada {nome}: {script} {args}")
            ex(pid, f"cd {W} && nohup python {script} --nome {nome} {args} > out/{nome}.cliente.log 2>&1 &")
            t_r = time.time()
            while True:
                time.sleep(20)
                if "status=" in ex_seguro(pid, f"cat {W}/out/{nome}.done 2>/dev/null"):
                    break
                ligada = (time.time() - t_criada) / 60
                cauda = ex_seguro(pid, f"tail -c 400 {W}/comfy.log | tr '\\r' '\\n' | grep -v '^$' | tail -n 1; "
                               "nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader")
                log(f"  {nome} {(time.time()-t_r)/60:.1f} min (ligada {ligada:.1f}): {cauda.strip()[-220:]}")
                if time.time() - t_r > 22 * 60 or ligada > prazo - 4:
                    log(f"  {nome}: tempo esgotado")
                    break
            r: dict = {"par": par, "script": script, "args": args,
                       "modelo": "Wan-Animate-2 distill int8" if script == "cliente_v2.py" else "Wan2.2-Animate-14B fp8 + lightx2v", "ligada_ao_fim_min": round((time.time() - t_criada) / 60, 2)}
            try:  # falha ao baixar uma rodada não derruba as seguintes
                if baixar(pid, f"{W}/out/{nome}.json", bruto_dir / f"{nome}.json"):
                    r.update(json.loads((bruto_dir / f"{nome}.json").read_text(encoding="utf-8")))
                r["ok"] = r.get("status") == "success"
                if r["ok"] and not nome.startswith("pre_"):
                    bruto = bruto_dir / f"{nome}_bruto.mp4"
                    if baixar(pid, f"{W}/out/{nome}.mp4", bruto):
                        r["ffprobe_final"] = finalizar_local(bruto, par, SAIDA / f"{nome}.mp4")
                    else:
                        r["ok"] = False
                if r["ok"] and nome.startswith("pre_"):
                    g = ARQS["guia_medio"].stem
                    for pref in ("pose", "rosto"):
                        baixar(pid, f"{W}/out/{pref}_{g}.mp4", bruto_dir / f"{pref}_{g}.mp4")
            except Exception as e:  # noqa: BLE001
                r["ok"] = False
                r["erro_baixar"] = repr(e)[:500]
            if not r["ok"]:
                log(f"{nome} falhou:\n" + json.dumps({k: r.get(k) for k in ("status", "erro", "erro_trace")},
                                                    ensure_ascii=False)[-3000:])
            if r["ok"]:
                r.pop("log_trecho", None)
            s["rodadas"][nome] = r
            log(f"{nome}: " + json.dumps({k: r.get(k) for k in ("status", "execucao_s", "amostragem_s", "velocidade",
                                                                 "vram_pico_mib", "nos_do_cache")}, ensure_ascii=False))
            salvar()

        for f in ("tempos.log", "setup.out", "pip.log", "dl.log", "dl_v2.log", "imports.txt", "vram.log", "comfy.log",
                  "commit.txt", "gpu.txt", "ram.txt"):
            try:
                ex(pid, f"tail -c 300000 {W}/{f} > /tmp/{f}.tail 2>/dev/null")
                baixar(pid, f"/tmp/{f}.tail", bruto_dir / "logs" / f)
            except Exception as e:  # log não pode derrubar o fim
                log("  não baixei", f, e)
    except Exception as e:
        s["erro"] = repr(e)
        log("ERRO:", repr(e))
    finally:
        if pid:
            log(f"APAGANDO a máquina {pid}")
            for _ in range(5):
                try:
                    rp.apagar(pid)
                    break
                except Exception as e:
                    log("  falha ao apagar, de novo:", e)
                    time.sleep(10)
            s["apagada_em"] = time.strftime("%Y-%m-%d %H:%M:%S")
            s["ligada_min"] = round((time.time() - t_criada) / 60, 2) if t_criada else None
        for _ in range(12):
            try:
                restam = minhas_sobras()
                if not restam:
                    break
                log("  ainda há máquina minha:", restam)
                for m in restam:
                    rp.apagar(m)
            except Exception as e:
                log("  erro na limpeza:", e)
            time.sleep(10)
        z = rp.conferir_zero()
        s["conferencia_final"] = z
        s["minhas_maquinas_restantes"] = [m for m in z["maquinas"] if str(m.get("nome") or "") == NOME]
        s["outras_maquinas_vistas"] = [m for m in z["maquinas"] if str(m.get("nome") or "") != NOME]
        log("conferir_zero():", json.dumps(z, ensure_ascii=False))
        salvar()
        time.sleep(90)  # saldo assentar
        s["saldo_depois"] = rp.saldo()
        s["gasto_saldo_usd"] = round(s["saldo_antes"] - s["saldo_depois"], 4)
        if s.get("ligada_min") and s.get("preco_h"):
            s["gasto_calculado_usd"] = round(s["ligada_min"] / 60 * s["preco_h"], 4)
        s["fim"] = time.strftime("%Y-%m-%d %H:%M:%S")
        log(f"saldo depois: US$ {s['saldo_depois']:.4f} (variação US$ {s['gasto_saldo_usd']}, "
            f"calculado US$ {s.get('gasto_calculado_usd')})")
        salvar()


if __name__ == "__main__":
    main()

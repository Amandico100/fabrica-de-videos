# ruff: noqa: E501
"""Prova com dinheiro: LatentSync 1.6 (sincronia labial guiada pelo áudio) numa placa alugada no RunPod.

Mesmo desenho do `joyai11_prova.py`, com três desligamentos:
  (a) stopAt na criação;
  (b) dentro da máquina: processo principal com prazo + restarts NEVER/terminateOnExit, e um vigia
      `runpodctl remove pod` 5 min depois do prazo;
  (c) aqui: try/finally que apaga (DELETE) só as máquinas desta prova (prefixo `fabrica-latentsync`)
      e confere zero. Não usa limpar() geral: outra sessão pode estar no mesmo saldo; por isso o
      custo vale por minutos ligada × preço/h (`gasto_calculado_usd`), não pela diferença de saldo.

Regras desta prova: placa com >= 24 GB a no máximo US$ 0,80/h (a mais barata disponível), sem volume,
prazo de 75 min, desiste se a prioridade 1 não sair em 60 min de máquina ligada.
Arquivos trafegam pelo endpoint `exec` (sem SSH). A chave fica no .env e nunca é impressa; nenhuma
chave vai para a máquina (pesos públicos).

Uso (da raiz do projeto):
  PYTHONIOENCODING=utf-8 python bancada/placa/latentsync_prova.py [--espera-min 10] [--sem-g2] [--sem-aberto]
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
from joyai11_prova import baixar, esperar_exec, ex, ex_out, log, subir  # noqa: E402

RAIZ = rp.RAIZ
AQUI = Path(__file__).resolve().parent / "latentsync"
PASTA = RAIZ / "dados" / "insumos" / "prova14"
AUDIO = PASTA / "clip5.wav"
VIDEOS = {"medio": PASTA / "v4_kling_medio.mp4", "aberto": PASTA / "v2_kling_mc.mp4"}
IMAGEM = "runpod/pytorch:3.0.0-cu1281-torch291-ubuntu2404"
NOME = "fabrica-latentsync-prova"
VRAM_MIN_GB = 24
PRECO_MAX_H = 0.80
PRAZO_MIN = 75          # prazo embutido na máquina
DESISTE_P1_MIN = 60     # sem a prioridade 1 até aqui (desde a criação): apaga e relata
SETUP_MAX_MIN = 35
DISCO_GB = 50
W = "/root/prova"
NUVENS = ["COMMUNITY", "SECURE"]  # --so-secure deixa só a segura
# (nome, vídeo, guidance, passos) — padrões do inference.sh oficial: stage2_512, 20 passos, 1,5, DeepCache
RODADAS = [
    ("v5_kling_medio_latentsync", "medio", 1.5, 20),
    ("v5_kling_aberto_latentsync", "aberto", 1.5, 20),
    ("v5_kling_medio_latentsync_g2", "medio", 2.0, 20),
]
FFMPEG = Path(r"C:\Users\amand\tools\ffmpeg\bin")


def escolher_e_criar(espera_min: int) -> tuple[dict, float, str, str]:
    fim = time.time() + espera_min * 60
    while True:
        cand = []
        for nuvem in NUVENS:
            for g in rp.placas(None, nuvem):
                if "MIG" in g["id"]:  # fatia de placa: evitar
                    continue
                preco = (g.get("price") or {}).get("community" if nuvem == "COMMUNITY" else "secure")
                mem = g.get("memory") or g.get("memoryInGb") or 0
                cudas = [c["version"] for c in g.get("cudaVersions", []) if c.get("available")]
                cuda_ok = any(tuple(map(int, v.split("."))) >= (12, 8) for v in cudas)
                if preco and preco <= PRECO_MAX_H and mem >= VRAM_MIN_GB and g.get("availability") != "NONE" and cuda_ok:
                    cand.append((preco, nuvem, g["id"], mem))
        cand.sort()
        log("candidatas (preço, nuvem, placa, GB):", cand)
        for preco, nuvem, gpu_id, _mem in cand:
            vigia_s = PRAZO_MIN * 60
            cmd = (f"(nohup sh -c 'sleep {vigia_s + 300}; runpodctl remove pod $RUNPOD_POD_ID' > /root/vigia.log 2>&1 &); "
                   "if [ -x /start.sh ]; then (nohup /start.sh > /root/start.log 2>&1 &); fi; "
                   f"echo vigia-armado-{vigia_s}s; sleep {vigia_s}; echo prazo-acabou")
            log(f"tentando criar {gpu_id} {nuvem} a US$ {preco}/h, prazo {PRAZO_MIN} min "
                f"(pior caso US$ {preco * (PRAZO_MIN + 5) / 60:.2f})")
            try:
                pod = rp.criar(nome=NOME, imagem=IMAGEM, gpu_id=gpu_id, nuvem=nuvem, cuda_min="12.8",
                               disco_gb=DISCO_GB, prazo_min=PRAZO_MIN, comando_principal=cmd,
                               portas=["22/tcp"], ram_min_gb=VRAM_MIN_GB)
                return pod, preco, gpu_id, nuvem
            except rp.ErroRunPod as e:
                log("  criação recusada:", str(e)[:400])
        if time.time() > fim:
            raise rp.ErroRunPod(f"nenhuma placa >= {VRAM_MIN_GB} GB até US$ {PRECO_MAX_H}/h em {espera_min} min")
        log("sem placa adequada agora; nova consulta em 60 s")
        time.sleep(60)


def minhas_sobras() -> list[str]:
    """Só as máquinas desta prova. Nunca toca em outras `fabrica-` (pode haver outra sessão no mesmo saldo)."""
    return [m["id"] for m in rp.maquinas() if str(m.get("name", "")).startswith(NOME)]


def remux_audio_original(bruto: Path, final: Path) -> str:
    """Troca o áudio de 16 kHz que o LatentSync grava pelo clip5.wav original (vídeo copiado, sem reencode)."""
    cmd = [str(FFMPEG / "ffmpeg.exe"), "-y", "-loglevel", "error", "-i", str(bruto), "-i", str(AUDIO),
           "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(final)]
    subprocess.run(cmd, check=True)
    pr = subprocess.run([str(FFMPEG / "ffprobe.exe"), "-v", "error", "-show_entries",
                         "stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,sample_rate:format=duration",
                         "-of", "compact", str(final)], capture_output=True, text=True)
    return pr.stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--espera-min", type=int, default=10)
    ap.add_argument("--sem-aberto", action="store_true")
    ap.add_argument("--sem-g2", action="store_true")
    ap.add_argument("--so-secure", action="store_true", help="só nuvem segura (hosts comunitários falharam)")
    a = ap.parse_args()
    if a.so_secure:
        NUVENS[:] = ["SECURE"]
    bruto_dir = PASTA / "latentsync"
    bruto_dir.mkdir(parents=True, exist_ok=True)
    sessao_json = PASTA / "latentsync_sessao.json"
    s: dict = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "imagem": IMAGEM, "rodadas": {},
               "parametros_comuns": {"unet_config": "configs/unet/stage2_512.yaml", "resolucao": 512,
                                     "checkpoint": "ByteDance/LatentSync-1.6 latentsync_unet.pt",
                                     "deepcache": True, "seed": 1247, "fps_interno": 25}}

    def salvar():
        sessao_json.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")

    s["saldo_antes"] = rp.saldo()
    log(f"saldo antes: US$ {s['saldo_antes']:.4f} (outras sessões podem usar o mesmo saldo: custo vale por minutos × preço)")
    sobras = minhas_sobras()
    for m in sobras:
        rp.apagar(m)
    if sobras:
        log("apaguei sobras minhas:", sobras)
    pid = None
    t_criada = None
    try:
        pod, preco, gpu_id, nuvem = escolher_e_criar(a.espera_min)
        pid = pod["id"]
        t_criada = time.time()
        s.update(pod_id=pid, placa=gpu_id, nuvem=nuvem, preco_h=preco, prazo_min=PRAZO_MIN,
                 criada_em=time.strftime("%Y-%m-%d %H:%M:%S"), stop_at=pod.get("stopAt"), restarts=pod.get("restarts"))
        salvar()
        log(f"máquina criada {pid}, stopAt={pod.get('stopAt')}, restarts={pod.get('restarts')}")
        p = rp.esperar_rodando(pid, limite_s=900)
        s["data_center"] = p.get("dataCenterId")
        esperar_exec(pid)
        s["exec_ok_s"] = round(time.time() - t_criada)
        log(f"exec respondendo em {s['exec_ok_s']} s")
        # placa com defeito (tentativa 3: "CUDA unknown error" numa 4090 comunitária): falhar já, não depois de 20 min
        g = ex_out(pid, "python3 -c \"import torch;torch.cuda.init();print('GPU_OK',torch.cuda.get_device_name(0))\" 2>&1 | tail -n 2", 25)
        log("teste da GPU:", g.strip()[-300:])
        if "GPU_OK" not in g:
            raise rp.ErroRunPod("a GPU desta máquina não inicializa (defeito do host)")

        for nome in ("setup.sh", "rodar.sh"):
            subir(pid, AQUI / nome, f"{W}/{nome}")
        subir(pid, AUDIO, f"{W}/in/clip5.wav")
        usar = {"medio"} | (set() if a.sem_aberto else {"aberto"})
        for k in usar:
            subir(pid, VIDEOS[k], f"{W}/in/{VIDEOS[k].name}")
        ex(pid, f"cd {W} && sed -i 's/\\r$//' setup.sh rodar.sh")
        s["envio_ok_s"] = round(time.time() - t_criada)
        log("arquivos enviados; instalando")
        ex(pid, f"cd {W} && nohup bash setup.sh > setup.out 2>&1 &")
        t_setup = time.time()
        while True:
            time.sleep(45)
            st = ex_out(pid, f"cat {W}/tempos.log; ls {W}/SETUP_OK 2>/dev/null; tail -n 2 {W}/pip.log; "
                        f"tail -c 300 {W}/dl.log; tail -n 1 {W}/apt.log")
            m = (time.time() - t_setup) / 60
            log(f"instalação {m:.1f} min:\n" + st[-1200:])
            if "SETUP_OK" in st:
                break
            if m > SETUP_MAX_MIN:
                raise rp.ErroRunPod(f"instalação passou de {SETUP_MAX_MIN} min")
        s["setup_min"] = round((time.time() - t_setup) / 60, 1)
        info = ex_out(pid, f"cd {W}; cat gpu.txt ram.txt commit.txt imports.txt; grep -h rc= pip.log dl.log apt.log")
        log("ambiente:\n" + info)
        s["ambiente"] = info
        if "imports_rc=0" not in info:
            log("pip.log (fim):\n" + ex_out(pid, f"tail -n 40 {W}/pip.log")[-3000:])
            raise rp.ErroRunPod("instalação incompleta (imports falharam)")

        for nome, vk, g, passos in RODADAS:
            dec = (time.time() - t_criada) / 60
            p1_ok = RODADAS[0][0] in s["rodadas"] and s["rodadas"][RODADAS[0][0]].get("ok")
            if nome != RODADAS[0][0]:
                if not p1_ok:
                    break
                if (vk == "aberto" and a.sem_aberto) or (nome.endswith("_g2") and a.sem_g2):
                    continue
                if dec > PRAZO_MIN - 15:
                    log(f"sem tempo para {nome} ({dec:.0f} min ligada)")
                    continue
            log(f"rodada {nome}: vídeo {vk}, guidance {g}, passos {passos}")
            ex(pid, f"nohup bash {W}/rodar.sh {nome} {W}/in/{VIDEOS[vk].name} {g} {passos} > /dev/null 2>&1 &")
            t_r = time.time()
            done = ""
            while True:
                time.sleep(20)
                done = ex_out(pid, f"cat {W}/out/{nome}.done 2>/dev/null")
                if "rc=" in done:
                    break
                ligada = (time.time() - t_criada) / 60
                cauda = ex_out(pid, f"tail -c 250 {W}/out/{nome}.log 2>/dev/null | tr '\\r' '\\n' | tail -n 2")
                log(f"  {nome} {(time.time()-t_r)/60:.1f} min (ligada {ligada:.1f}): {cauda.strip()[-200:]}")
                if nome == RODADAS[0][0] and ligada > DESISTE_P1_MIN:
                    raise rp.ErroRunPod(f"prioridade 1 sem resultado em {DESISTE_P1_MIN} min de máquina ligada")
                if time.time() - t_r > 15 * 60 or ligada > PRAZO_MIN - 4:
                    log(f"  {nome}: tempo esgotado")
                    break
            r: dict = {"video": VIDEOS[vk].name, "guidance_scale": g, "inference_steps": passos,
                       "done": done.strip(), "ligada_ao_fim_min": round((time.time() - t_criada) / 60, 2)}
            bruto = bruto_dir / f"{nome}_bruto.mp4"
            baixar(pid, f"{W}/out/{nome}.log", bruto_dir / f"{nome}.log")
            if "rc=0" in done and baixar(pid, f"{W}/out/{nome}.mp4", bruto):
                try:
                    seg = int(done.split("segundos=")[1].split()[0])
                except (IndexError, ValueError):
                    seg = None
                r["segundos_placa"] = seg
                r["placa_s_por_s_video"] = round(seg / 5.0, 1) if seg else None
                r["ffprobe_final"] = remux_audio_original(bruto, PASTA / f"{nome}.mp4")
                r["ok"] = True
                if nome == RODADAS[0][0]:
                    s["tempo_fixo_ate_1o_resultado_min"] = round((time.time() - t_criada) / 60, 2)
            else:
                r["ok"] = False
                log(f"{nome} falhou:\n" + ex_out(pid, f"tail -n 30 {W}/out/{nome}.log")[-2500:])
            s["rodadas"][nome] = r
            log(f"{nome}: " + json.dumps(r, ensure_ascii=False))
            salvar()

        for f in ("tempos.log", "setup.out", "pip.log", "dl.log", "apt.log", "imports.txt", "vram.log"):
            try:
                ex(pid, f"tail -c 300000 {W}/{f} > /tmp/{f}.tail 2>/dev/null")
                baixar(pid, f"/tmp/{f}.tail", bruto_dir / "logs" / f)
            except Exception as e:  # log não pode derrubar o fim
                log("  não baixei", f, e)
        try:
            v = (bruto_dir / "logs" / "vram.log").read_text(encoding="utf-8", errors="replace")
            s["vram_pico_mib"] = max(int(x.split(",")[1].split()[0]) for x in v.splitlines() if x.count(",") >= 2)
        except Exception:
            pass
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
        s["minhas_maquinas_restantes"] = [m for m in z["maquinas"] if str(m.get("nome") or "").startswith(NOME)]
        s["outras_maquinas_vistas"] = [m for m in z["maquinas"] if not str(m.get("nome") or "").startswith(NOME)]
        log("conferir_zero():", json.dumps(z, ensure_ascii=False))
        salvar()
        time.sleep(90)  # saldo assentar
        s["saldo_depois"] = rp.saldo()
        s["gasto_medido_usd"] = round(s["saldo_antes"] - s["saldo_depois"], 4)
        if s.get("ligada_min") and s.get("preco_h"):
            s["gasto_calculado_usd"] = round(s["ligada_min"] / 60 * s["preco_h"], 4)
        s["fim"] = time.strftime("%Y-%m-%d %H:%M:%S")
        log(f"saldo depois: US$ {s['saldo_depois']:.4f} (gasto US$ {s['gasto_medido_usd']})")
        salvar()


if __name__ == "__main__":
    main()

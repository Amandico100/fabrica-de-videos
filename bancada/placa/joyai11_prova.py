"""Prova com dinheiro: JoyAI-Video-Edit 1.1 numa RTX 5090 alugada no RunPod.

Faz tudo de ponta a ponta com teto e três desligamentos:
  (a) stopAt na criação;
  (b) dentro da máquina: o processo principal tem prazo (sleep N) e a máquina é criada com
      restarts NEVER + terminateOnExit, então ela é APAGADA quando o prazo acaba; mais um
      vigia `runpodctl remove pod` alguns minutos depois, se a imagem tiver runpodctl;
  (c) aqui: try/finally que chama DELETE /v2/pods/{id} e confere zero máquinas.

Arquivos trafegam pelo endpoint `exec` da API (sem SSH). A chave fica no .env (RUNPOD_API_KEY)
e nunca é impressa. Uso:
  python bancada/placa/joyai11_prova.py [--espera-min 15] [--teto 3.0]
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runpod_sessao as rp  # noqa: E402

RAIZ = rp.RAIZ
AQUI = Path(__file__).resolve().parent / "joyai11"
SAIDA = RAIZ / "dados" / "insumos" / "prova11"
VIDEO = RAIZ / "dados" / "insumos" / "prova1" / "atuacao_5s.mp4"
REF = RAIZ / "dados" / "artefatos" / "ee" / "ee470310fd2d9e1f04c85a29a870a645b66a9fc989ddb8a68a6150f8a06b3d67.png"
IMAGEM = "runpod/pytorch:3.0.0-cu1281-torch291-ubuntu2404"
# ordem de preferência; todas com >= 32 GB e FP8 em hardware (Ada/Blackwell), exigido pelo DiT em FP8
GPUS = ["NVIDIA GeForce RTX 5090", "NVIDIA RTX 6000 Ada Generation", "NVIDIA L40S", "NVIDIA L40"]
GPU = GPUS[0]
PRECO_MAX_H = 2.00   # ajuste do coordenador (2026-12-10)
GASTO_MAX_MAQUINA = 2.80  # preço/h x prazo <= isto (folga sob o teto de US$ 3)
W = "/root/prova"

LIA = ("shoulder-length wavy dark-brown hair with loose strands, warm light-olive skin with faint freckles, "
       "brown eyes, thick dark eyebrows and small gold hoop earrings")
PROMPTS = {
    "pessoa": (f"Replace the woman with the woman from the reference image, featuring {LIA}. "
               "Keep the original light-blue cropped hoodie with white drawstrings. Preserve the source "
               "motion, speech, mouth movements, facial expressions, hand gestures, framing and the "
               "colorful cereal-box wall background."),
    "pessoa_roupa_cenario": (f"Replace the woman with the woman from the reference image, featuring {LIA}, "
                             "now wearing a white chef jacket. Replace the background with a bright professional "
                             "kitchen with stainless steel counters. Preserve the source motion, speech, mouth "
                             "movements, facial expressions, hand gestures and framing."),
}
# (nome, prompt, seed, passos, repetir, servidor)
RODADAS = [
    ("r1_pessoa_5s", "pessoa", 42, 2, 1, "840 480 24"),
    ("r2_pessoa_roupa_cenario_5s", "pessoa_roupa_cenario", 42, 2, 1, "840 480 24"),
    ("r3_pessoa_10s", "pessoa", 42, 2, 2, "840 480 24"),
    ("r4_pessoa_5s_4passos_s7", "pessoa", 7, 4, 1, "840 480 24"),
    ("r5_pessoa_5s_720p", "pessoa", 42, 2, 1, "1248 720 16"),
]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def ex(pid: str, cmd: str, t: int = 25) -> dict:
    r = rp.executar(pid, cmd, timeout=t)
    return r


def ex_out(pid: str, cmd: str, t: int = 25) -> str:
    r = ex(pid, cmd, t)
    return (r.get("stdout") or "") + (("\n[stderr] " + r["stderr"]) if r.get("stderr") else "")


def subir(pid: str, local: Path, remoto: str) -> None:
    b = base64.b64encode(local.read_bytes()).decode()
    pedacos = [b[i:i + 4000] for i in range(0, len(b), 4000)]
    ex(pid, f"mkdir -p $(dirname {remoto}) && rm -f {remoto}.b64")
    for i in range(0, len(pedacos), 200):
        grupo = pedacos[i:i + 200]
        r = rp._req("POST", f"/pods/{pid}/exec", {
            "command": ["python3", "-c",
                        "import sys;open(sys.argv[1],'a').write(''.join(sys.argv[2:]))",
                        remoto + ".b64", *grupo],
            "timeoutSeconds": 25}, tentativas=6, timeout=60)
        if r.get("exitCode") not in (0, None):
            raise rp.ErroRunPod(f"falha subindo {local.name}: {r.get('stderr')}")
    r = ex(pid, f"base64 -d {remoto}.b64 > {remoto} && rm {remoto}.b64 && stat -c %s {remoto}")
    tam = int((r.get("stdout") or "0").strip() or 0)
    if tam != local.stat().st_size:
        raise rp.ErroRunPod(f"tamanho errado ao subir {local.name}: {tam} != {local.stat().st_size}")


def baixar(pid: str, remoto: str, local: Path) -> bool:
    r = ex(pid, f"stat -c %s {remoto} 2>/dev/null || echo -1")
    tam = int((r.get("stdout") or "-1").strip().splitlines()[-1])
    if tam < 0:
        return False
    local.parent.mkdir(parents=True, exist_ok=True)
    pedaco = 700_000
    dados = bytearray()
    for i in range(math.ceil(tam / pedaco) or 1):
        r = ex(pid, f"dd if={remoto} bs={pedaco} skip={i} count=1 2>/dev/null | base64 -w0")
        dados += base64.b64decode(r.get("stdout") or "")
    if len(dados) != tam:
        log(f"  aviso: {remoto} veio com {len(dados)} de {tam} bytes")
    local.write_bytes(bytes(dados))
    return True


def escolher_e_criar(espera_min: int, teto: float, prazo_teto_min: int) -> tuple[dict, float, int]:
    fim = time.time() + espera_min * 60
    tentativa = 0
    while True:
        tentativa += 1
        candidatas = []
        for nuvem in ("COMMUNITY", "SECURE"):
            for g in rp.placas(None, nuvem):
                if g["id"] not in GPUS:
                    continue
                preco = g["price"]["community" if nuvem == "COMMUNITY" else "secure"]
                cudas = [c["version"] for c in g.get("cudaVersions", []) if c.get("available")]
                cuda_ok = any(tuple(map(int, v.split("."))) >= (12, 8) for v in cudas)
                if g.get("availability") != "NONE" and preco <= PRECO_MAX_H and cuda_ok:
                    candidatas.append((GPUS.index(g["id"]), preco, nuvem, g["id"]))
        candidatas.sort()
        for _, preco, nuvem, gpu_id in candidatas:
            prazo = min(prazo_teto_min, int(min(GASTO_MAX_MAQUINA, teto * 0.93) / preco * 60))
            vigia_s = prazo * 60
            cmd = (f"(nohup sh -c 'sleep {vigia_s + 300}; runpodctl remove pod $RUNPOD_POD_ID' > /root/vigia.log 2>&1 &); "
                   "if [ -x /start.sh ]; then (nohup /start.sh > /root/start.log 2>&1 &); fi; "
                   f"echo vigia-armado-{vigia_s}s; sleep {vigia_s}; echo prazo-acabou")
            log(f"tentando criar {gpu_id} {nuvem} a US$ {preco}/h, prazo {prazo} min "
                f"(pior caso US$ {preco * (prazo + 5) / 60:.2f})")
            try:
                pod = rp.criar(nome="fabrica-joyai11-prova", imagem=IMAGEM, gpu_id=gpu_id, nuvem=nuvem, cuda_min="12.8",
                               disco_gb=130, prazo_min=prazo, comando_principal=cmd,
                               env={"PUBLIC_KEY": chave_publica()}, portas=["22/tcp"], ram_min_gb=60)
                pod["_gpu_id"] = gpu_id
                return pod, preco, prazo
            except rp.ErroRunPod as e:
                log("  criação recusada:", str(e)[:400])
        if time.time() > fim:
            raise rp.ErroRunPod(f"nenhuma placa de {GPUS} até US$ {PRECO_MAX_H}/h disponível em {espera_min} min")
        if tentativa == 1 or tentativa % 5 == 0:
            log("sem placa adequada disponível agora; nova consulta em 60 s")
        time.sleep(60)


def chave_publica() -> str:
    pasta = Path(r"C:\Users\amand\AppData\Local\Temp\claude\s\012498168256\scratchpad\runpod")
    pub = pasta / "id_fabrica_tmp.pub"
    return pub.read_text().strip() if pub.exists() else ""


def esperar_exec(pid: str, limite_s: int = 900) -> None:
    t0 = time.time()
    while time.time() - t0 < limite_s:
        try:
            r = ex(pid, "echo ok", 10)
            if (r.get("stdout") or "").strip() == "ok":
                return
        except rp.ErroRunPod as e:
            log("  exec ainda não responde:", str(e)[:200])
        time.sleep(10)
    raise rp.ErroRunPod("exec não respondeu")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--espera-min", type=int, default=15)
    ap.add_argument("--teto", type=float, default=3.0)
    ap.add_argument("--prazo-max-min", type=int, default=180)
    ap.add_argument("--setup-max-min", type=int, default=50)
    a = ap.parse_args()
    SAIDA.mkdir(parents=True, exist_ok=True)
    resumo: dict = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "rodadas": {}}
    resumo["saldo_antes"] = rp.saldo()
    log(f"saldo antes: US$ {resumo['saldo_antes']:.4f}")
    sobras = rp.limpar()
    if sobras:
        log("apaguei sobras:", sobras)

    pid = None
    t_criada = None
    try:
        pod, preco, prazo = escolher_e_criar(a.espera_min, a.teto, a.prazo_max_min)
        pid = pod["id"]
        t_criada = time.time()
        resumo.update(pod_id=pid, placa=pod.get("_gpu_id"), preco_h=preco, prazo_min=prazo, nuvem=pod.get("cloud"),
                      stop_at=pod.get("stopAt"), restarts=pod.get("restarts"))
        log(f"máquina criada {pid} ({pod.get('cloud')}), stopAt={pod.get('stopAt')}, restarts={pod.get('restarts')}")
        p = rp.esperar_rodando(pid, limite_s=1200)
        resumo["subiu_s"] = round(time.time() - t_criada)
        resumo["data_center"] = p.get("dataCenterId")
        resumo["gpu_info"] = p.get("gpu")
        resumo["ssh_direct"] = (p.get("ssh") or {}).get("direct")
        log(f"máquina RUNNING em {resumo['subiu_s']} s; dc={p.get('dataCenterId')}")
        esperar_exec(pid)
        resumo["exec_ok_s"] = round(time.time() - t_criada)
        log("exec respondendo; vigia:", ex_out(pid, "ps aux | grep -c 'sleep' ; which runpodctl; echo pod=$RUNPOD_POD_ID"))

        for nome in ("setup.sh", "servidor.sh", "cliente_ws.py"):
            subir(pid, AQUI / nome, f"{W}/{nome}")
        subir(pid, VIDEO, f"{W}/in/atuacao_5s.mp4")
        subir(pid, REF, f"{W}/in/lia_rosto.png")
        for k, v in PROMPTS.items():
            tmp = SAIDA / f"prompt_{k}.txt"
            tmp.write_text(v, encoding="utf-8")
            subir(pid, tmp, f"{W}/in/prompt_{k}.txt")
        # arquivos gravados no Windows podem vir com CRLF: o bash recusa
        ex(pid, f"cd {W} && sed -i 's/\\r$//' setup.sh servidor.sh cliente_ws.py in/prompt_*.txt")
        log("arquivos enviados; iniciando instalação")
        ex(pid, f"cd {W} && nohup bash setup.sh > setup.out 2>&1 &")
        t_setup = time.time()
        while True:
            time.sleep(60)
            st = ex_out(pid, f"cat {W}/tempos.log; ls {W}/SETUP_OK 2>/dev/null; "
                        f"du -sh {W}/repo/deploy/deps/checkpoints 2>/dev/null; tail -c 300 {W}/ops.log 2>/dev/null; "
                        f"tail -c 200 {W}/sage.log 2>/dev/null; tail -n 2 {W}/pip.log 2>/dev/null")
            min_ = (time.time() - t_setup) / 60
            log(f"instalação {min_:.0f} min:\n" + st[-1500:])
            if "SETUP_OK" in st:
                break
            if min_ > a.setup_max_min:
                raise rp.ErroRunPod(f"instalação passou de {a.setup_max_min} min")
        resumo["setup_min"] = round((time.time() - t_setup) / 60, 1)
        info = ex_out(pid, f"cd {W}; cat gpu.txt torch.txt imports.txt ram.txt commit.txt dl_tamanho.txt; "
                      "grep -h rc= pip.log ops.log sage.log dl_joyai.log")
        log("ambiente:\n" + info)
        resumo["ambiente"] = info
        if "has_fp8= True" not in info:
            raise rp.ErroRunPod("joyomni_ops não compilou (FP8 é obrigatório na 5090)")

        servidor_atual = None
        for nome, pk, seed, passos, rep, serv in RODADAS:
            if time.time() - t_criada > (prazo - 12) * 60:
                log(f"sem tempo para {nome}; parando as rodadas")
                break
            if serv != servidor_atual:
                log(f"subindo servidor {serv}")
                ex(pid, f"bash {W}/servidor.sh {serv}")
                t_srv = time.time()
                larg, alt = serv.split()[:2]
                slog = f"{W}/server_{larg}x{alt}.log"
                pronto = False
                while time.time() - t_srv < 30 * 60:
                    time.sleep(30)
                    h = ex_out(pid, f"curl -s -m 5 127.0.0.1:8080/health | head -c 300; echo; "
                               f"grep -E 'Traceback|Error|error|OOM|out of memory' {slog} | tail -n 3; "
                               f"pgrep -f serve_joyomni_streaming >/dev/null && echo VIVO || echo MORTO")
                    if '"runtime_loaded":true' in h.replace(" ", ""):
                        pronto = True
                        break
                    if "MORTO" in h:
                        log("servidor morreu:\n" + ex_out(pid, f"tail -n 40 {slog}")[-3000:])
                        break
                    log(f"  servidor carregando ({(time.time()-t_srv)/60:.1f} min) {h[-300:]}")
                resumo.setdefault("servidor", {})[serv] = {"pronto": pronto,
                                                           "carregar_s": round(time.time() - t_srv)}
                baixar(pid, slog, SAIDA / "logs" / Path(slog).name)
                if not pronto:
                    if serv == RODADAS[0][5]:
                        raise rp.ErroRunPod("servidor principal não subiu")
                    continue
                servidor_atual = serv
                log(f"servidor pronto em {round(time.time()-t_srv)} s")
            out = f"{W}/out/{nome}"
            ref = f"--ref {W}/in/lia_rosto.png"
            ex(pid, f"cd {W} && mkdir -p {out} && nohup python cliente_ws.py --video {W}/in/atuacao_5s.mp4 "
                    f"--prompt-file {W}/in/prompt_{pk}.txt --out {out} {ref} --seed {seed} --steps {passos} "
                    f"--repetir {rep} > {out}/cliente.log 2>&1 &")
            t_r = time.time()
            ok = False
            while time.time() - t_r < 20 * 60:
                time.sleep(15)
                s = ex_out(pid, f"ls {out}/metricas.json 2>/dev/null; ls {out}/quadros 2>/dev/null | wc -l")
                if "metricas.json" in s:
                    ok = True
                    break
            met = {}
            if baixar(pid, f"{out}/metricas.json", SAIDA / nome / "metricas.json"):
                met = json.loads((SAIDA / nome / "metricas.json").read_text(encoding="utf-8"))
            baixar(pid, f"{out}/saida.mp4", SAIDA / nome / "saida.mp4")
            baixar(pid, f"{out}/cliente.log", SAIDA / nome / "cliente.log")
            met["comando"] = (f"python cliente_ws.py --video atuacao_5s.mp4 --prompt-file prompt_{pk}.txt "
                              f"--ref lia_rosto.png --seed {seed} --steps {passos} --repetir {rep}  "
                              f"(servidor: servidor.sh {serv})")
            met["concluiu"] = ok
            resumo["rodadas"][nome] = met
            log(f"{nome}: " + json.dumps({k: met.get(k) for k in (
                "falha", "quadros_saida", "resolucao_saida", "abrir_sessao_s", "geracao_s",
                "placa_s_por_s_video_geracao", "placa_s_por_s_video_com_sessao")}, ensure_ascii=False))
            (SAIDA / "resumo.json").write_text(json.dumps(resumo, indent=1, ensure_ascii=False), encoding="utf-8")

        for f in ("tempos.log", "vram.log", "setup.out", "pip.log", "ops.log", "sage.log", "dl_joyai.log",
                  "dl_mimo.log", "imports.txt", "gpu.txt", "torch.txt", "ram.txt", "commit.txt"):
            try:
                ex(pid, f"tail -c 400000 {W}/{f} > /tmp/{f}.tail 2>/dev/null")
                baixar(pid, f"/tmp/{f}.tail", SAIDA / "logs" / f)
            except Exception as e:  # log não pode derrubar o fim
                log("  não baixei", f, e)
    except Exception as e:
        resumo["erro"] = repr(e)
        log("ERRO:", repr(e))
    finally:
        if pid:
            log(f"APAGANDO a máquina {pid}")
            for i in range(5):
                try:
                    rp.apagar(pid)
                    break
                except Exception as e:
                    log("  falha ao apagar, tentando de novo:", e)
                    time.sleep(10)
            resumo["ligada_min"] = round((time.time() - t_criada) / 60, 2) if t_criada else None
        for i in range(12):
            z = rp.conferir_zero()
            if not z["maquinas"]:
                break
            log("  ainda há máquinas:", z["maquinas"])
            rp.limpar()
            time.sleep(10)
        resumo["conferencia_final"] = rp.conferir_zero()
        log("conferência final:", json.dumps(resumo["conferencia_final"], ensure_ascii=False))
        time.sleep(90)  # deixa o saldo assentar
        resumo["saldo_depois"] = rp.saldo()
        resumo["gasto_medido_usd"] = round(resumo["saldo_antes"] - resumo["saldo_depois"], 4)
        log(f"saldo depois: US$ {resumo['saldo_depois']:.4f}  (gasto US$ {resumo['gasto_medido_usd']})")
        (SAIDA / "resumo.json").write_text(json.dumps(resumo, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()

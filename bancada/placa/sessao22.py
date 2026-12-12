# ruff: noqa: E501
"""Sessão de placa com fila (provas 22 e 23): liga UMA máquina com hora de desligar, confere a saúde, envia scripts e
entradas, roda setup.sh + fila.py na máquina, baixa cada saída assim que o trabalho termina, apaga e confere zero.

Regras embutidas (pedido do coordenador em 11/12):
- uma máquina por vez; prazo de no máximo 45 min de relógio por sessão (trava stopAt + vigia `runpodctl remove pod`
  + processo principal com prazo, restarts NEVER + terminateOnExit; sem volume);
- se a máquina não ligar ou ficar em "starting" por mais de 10 min: apaga e tenta UMA segunda vez (outra placa ou
  nuvem); se falhar de novo, para;
- teto de dólares da prova e piso de saldo (US$ 1,36): se o saldo medido chegar ao piso, para tudo;
- apaga SÓ a máquina desta sessão (pelo id e pelo nome) e confere zero máquinas e zero volumes no fim.
A chave do RunPod vem do .env (runpod_sessao.py) e nunca é impressa.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import runpod_sessao as rp
from joyai11_prova import baixar, esperar_exec, ex, log
from wananimate_prova import ex_seguro, subir_partes

IMAGEM = "runpod/pytorch:3.0.0-cu1281-torch291-ubuntu2404"
W = "/root/prova"
PISO_SALDO = 1.36


@dataclass
class Config:
    nome: str                      # nome da máquina (prefixo fabrica-)
    pasta: Path                    # pasta local da prova (sessao.json, bruto/)
    scripts: list[tuple[Path, str]]  # (local, nome remoto em /root/prova)
    entradas: list[tuple[Path, str]]  # (local, caminho remoto relativo a /root/prova)
    teto_usd: float
    placas: list[str]              # ids de placa aceitos
    preco_max_h: float
    disco_gb: int = 120
    ram_min_gb: int = 32
    prazo_max_min: int = 45
    folga_fim_min: float = 5.0     # para a fila quando faltar isso para o prazo (baixar e apagar)
    saude_min_mb_s: float = 40.0
    extra_inicio: str = ""         # comando extra depois de subir os scripts (opcional)
    obs: dict = field(default_factory=dict)


def precos(cfg: Config) -> dict:
    disp = {}
    for nuvem in ("SECURE", "COMMUNITY"):
        for g in rp.placas(None, nuvem):
            if g.get("id") not in cfg.placas:
                continue
            preco = (g.get("price") or {}).get("community" if nuvem == "COMMUNITY" else "secure")
            cudas = [c["version"] for c in g.get("cudaVersions", []) if c.get("available")]
            if preco and preco <= cfg.preco_max_h and g.get("availability") != "NONE" and any(tuple(map(int, v.split("."))) >= (12, 8) for v in cudas):
                disp[(g["id"], nuvem)] = preco
    return disp


def criar(cfg: Config, gpu_id: str, nuvem: str, preco: float, prazo: int) -> dict:
    vigia_s = prazo * 60
    cmd = (f"(nohup sh -c 'sleep {vigia_s + 120}; runpodctl remove pod $RUNPOD_POD_ID' > /root/vigia.log 2>&1 &); "
           "if [ -x /start.sh ]; then (nohup /start.sh > /root/start.log 2>&1 &); fi; "
           f"echo vigia-armado-{vigia_s}s; sleep {vigia_s}; echo prazo-acabou")
    log(f"criando {gpu_id} {nuvem} a US$ {preco}/h, prazo {prazo} min (pior caso US$ {preco * (prazo + 5) / 60:.2f})")
    return rp.criar(nome=cfg.nome, imagem=IMAGEM, gpu_id=gpu_id, nuvem=nuvem, cuda_min="12.8", disco_gb=cfg.disco_gb,
                    prazo_min=prazo, comando_principal=cmd, portas=["22/tcp"], ram_min_gb=cfg.ram_min_gb)


def apagar_e_conferir(cfg: Config, pid: str) -> list:
    for _ in range(5):
        try:
            rp.apagar(pid)
            break
        except Exception as e:  # noqa: BLE001
            log("  falha ao apagar, de novo:", e)
            time.sleep(10)
    restam: list = []
    for _ in range(12):
        restam = [m["id"] for m in rp.maquinas() if m.get("id") == pid or str(m.get("name", "")) == cfg.nome]
        if not restam:
            return []
        for m in restam:
            rp.apagar(m)
        time.sleep(10)
    return restam


def saude(cfg: Config, pid: str, tent: dict, saude_sh: Path) -> bool:
    subir_partes(pid, saude_sh, f"{W}/saude.sh")
    ex(pid, f"sed -i 's/\\r$//' {W}/saude.sh && (nohup bash {W}/saude.sh > {W}/saude.out 2>&1 &)")
    t_s = time.time()
    txt = ""
    while time.time() - t_s < 150:
        time.sleep(8)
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
    ok = "nvidia_smi_ok" in txt and "matmul_ok" in txt and vel >= cfg.saude_min_mb_s
    log(f"teste de saúde ({tent['saude_s']} s): {'OK' if ok else 'FALHOU'}\n{txt}")
    return ok


def rodar(cfg: Config, saude_sh: Path) -> dict:
    """Roda a sessão inteira. Devolve o dicionário gravado em <pasta>/sessao.json."""
    bruto = cfg.pasta / "bruto"
    bruto.mkdir(parents=True, exist_ok=True)
    s: dict = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "imagem": IMAGEM, "teto_usd": cfg.teto_usd,
               "prazo_max_min": cfg.prazo_max_min, "tentativas": [], "fila": {}, "baixados": [], **cfg.obs}

    def salvar():
        (cfg.pasta / "sessao.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")

    s["saldo_antes"] = rp.saldo()
    s["maquinas_antes"] = [{"id": m.get("id"), "nome": m.get("name"), "estado": m.get("status")} for m in rp.maquinas()]
    log(f"saldo antes: US$ {s['saldo_antes']:.4f}; máquinas na conta: {s['maquinas_antes']}")
    salvar()
    if s["maquinas_antes"]:
        s["erro"] = "já existe máquina na conta: regra de uma máquina por vez; não ligo outra"
        salvar()
        return s
    if s["saldo_antes"] - cfg.teto_usd < PISO_SALDO - 0.3:
        log(f"aviso: teto {cfg.teto_usd} levaria o saldo perto do piso; o piso US$ {PISO_SALDO} é vigiado")
    gasto = ligado_min = 0.0
    pid = t_criada = preco = None
    prazo = 0
    escolha = None
    try:
        excluir: set = set()
        tentativas = 0
        t_espera = time.time()
        while True:
            disp = {k: v for k, v in precos(cfg).items() if k not in excluir}
            log("preços vistos:", {f"{k[0]}|{k[1]}": v for k, v in disp.items()})
            if not disp:
                if time.time() - t_espera > 8 * 60:
                    raise rp.ErroRunPod("nenhuma placa aceita disponível dentro do preço máximo")
                time.sleep(45)
                continue
            # mais barata; nuvem comunitária só ganha se for >= US$ 0,10/h mais barata (risco de ficar em "starting")
            escolha = min(disp, key=lambda k: disp[k] + (0.10 if k[1] == "COMMUNITY" else 0))
            preco = disp[escolha]
            prazo = int(min(cfg.prazo_max_min, (cfg.teto_usd * 0.95 - gasto) / preco * 60 - 5))
            if prazo < 25:
                raise rp.ErroRunPod(f"teto não comporta uma sessão útil (prazo {prazo} min)")
            tentativas += 1
            try:
                pod = criar(cfg, escolha[0], escolha[1], preco, prazo)
            except rp.ErroRunPod as e:
                log("  criação recusada (sem custo):", str(e)[:300])
                excluir.add(escolha)
                tentativas -= 1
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
                esperar_exec(pid, limite_s=max(60, 600 - (time.time() - t_criada)))
                tent["exec_ok_s"] = round(time.time() - t_criada)
                saudavel = saude(cfg, pid, tent, saude_sh)
            except Exception as e:  # noqa: BLE001
                tent["erro"] = repr(e)[:500]
                log("  máquina não ficou pronta:", repr(e)[:300])
            if saudavel:
                break
            restam = apagar_e_conferir(cfg, pid)
            m = (time.time() - t_criada) / 60
            tent.update(ligada_min=round(m, 2), custo_usd=round(m / 60 * preco, 4), apagada=not restam)
            ligado_min += m
            gasto += m / 60 * preco
            excluir.add(escolha)
            if escolha[1] == "COMMUNITY":
                excluir.update(k for k in disp if k[1] == "COMMUNITY")
            pid = None
            salvar()
            if tentativas >= 2:
                raise rp.ErroRunPod("duas tentativas de ligar falharam: paro esta prova (regra: sem terceira tentativa)")

        s.update(pod_id=pid, placa=escolha[0], nuvem=escolha[1], preco_h=preco, prazo_min=prazo)
        ex(pid, f"echo {int(t_criada + prazo * 60)} > {W}/prazo_epoch")
        for local, nome in cfg.scripts:
            subir_partes(pid, local, f"{W}/{nome}")
        nomes = " ".join(n for _, n in cfg.scripts)
        ex(pid, f"cd {W} && sed -i 's/\\r$//' {nomes} && mkdir -p out in && nohup bash setup.sh > setup.out 2>&1 &")
        s["setup_comecou_s"] = round(time.time() - t_criada)
        for local, remoto in cfg.entradas:
            subir_partes(pid, local, f"{W}/{remoto}")
        if cfg.extra_inicio:
            ex(pid, cfg.extra_inicio)
        ex(pid, f"cd {W} && nohup python3 fila.py > out/fila.out 2>&1 &")
        s["envio_ok_s"] = round(time.time() - t_criada)
        log(f"envio pronto em {s['envio_ok_s']} s; instalação e fila rodando na máquina")
        salvar()

        baixados: set = set()
        ultimo = ""
        t_saldo = time.time()
        while True:
            time.sleep(20)
            ligada = (time.time() - t_criada) / 60
            custo_agora = gasto + ligada / 60 * preco
            st = ex_seguro(pid, f"cat {W}/out/fila.json 2>/dev/null; echo; echo ===; cd {W}; ls OK_* FAIL_* SETUP_FIM 2>/dev/null | tr '\\n' ' '")
            partes = st.split("===")
            try:
                fila = json.loads(partes[0].strip() or "{}")
            except ValueError:
                fila = {}
            if fila:
                s["fila"] = fila
            resumo = f"rodando: {fila.get('rodando')} | " + (partes[1].strip().replace("\n", " | ") if len(partes) > 1 else "")
            if resumo != ultimo:
                log(f"ligada {ligada:.1f} min, US$ {custo_agora:.3f} | {resumo[:700]}")
                ultimo = resumo
            for nome, info in (fila.get("feitos") or {}).items():
                if nome in baixados or info.get("status") not in ("ok", "falhou", "pulado"):
                    continue
                baixados.add(nome)
                if info["status"] != "pulado":
                    try:
                        baixar(pid, f"{W}/out/{nome}.log", bruto / "logs" / f"{nome}.log")
                    except Exception as e:  # noqa: BLE001
                        log("  log não baixado:", repr(e)[:200])
                for sd in info.get("saidas", []):
                    try:
                        if baixar(pid, f"{W}/{sd}", bruto / Path(sd).name):
                            s["baixados"].append(Path(sd).name)
                    except Exception as e:  # noqa: BLE001
                        log(f"  não baixei {sd}: {e!r}"[:300])
                log(f"  {nome}: {info['status'].upper()} em {info.get('segundos')} s ({len(info.get('saidas', []))} saídas baixadas)"
                    + ("" if info["status"] == "ok" else f" {info.get('motivo', '')} " + ex_seguro(pid, f"tail -n 12 {W}/out/{nome}.log")[-1500:]))
                salvar()
            if "FILA_FIM" in ex_seguro(pid, f"ls {W}/out/FILA_FIM 2>/dev/null"):
                log("fila terminou")
                break
            if time.time() - t_saldo > 300:
                t_saldo = time.time()
                sd = rp.saldo()
                s.setdefault("saldos_no_meio", []).append([time.strftime("%H:%M:%S"), sd])
                if sd <= PISO_SALDO + 0.02:
                    log(f"SALDO NO PISO (US$ {sd:.3f}): paro tudo")
                    s["parada_por_piso"] = True
                    break
            if ligada > prazo - cfg.folga_fim_min or custo_agora > cfg.teto_usd * 0.95 - 0.04:
                log(f"limite de tempo/dinheiro: parando a fila (ligada {ligada:.1f} min, US$ {custo_agora:.3f})")
                ex_seguro(pid, f"touch {W}/PARAR")
                s["parada_por_limite"] = True
                break
        if (time.time() - t_criada) / 60 < prazo - 2:
            ex_seguro(pid, f"cd {W} && tar czf /tmp/logs.tgz tempos.log commit.txt saude.txt setup.out log out/*.log out/fila.json out/fila.out OK_* FAIL_* 2>/dev/null; tail -c 200000 vram.log > /tmp/vram.log")
            for remoto, local in (("/tmp/logs.tgz", "logs.tgz"), ("/tmp/vram.log", "vram.log")):
                try:
                    baixar(pid, remoto, bruto / "logs" / local)
                except Exception as e:  # noqa: BLE001
                    log("  não baixei", remoto, repr(e)[:200])
    except Exception as e:
        s["erro"] = repr(e)[:3000]
        log("ERRO:", repr(e)[:3000])
    finally:
        if pid:
            log(f"APAGANDO a máquina {pid}")
            restam = apagar_e_conferir(cfg, pid)
            m = (time.time() - t_criada) / 60
            s["tentativas"][-1].update(ligada_min=round(m, 2), custo_usd=round(m / 60 * preco, 4), apagada=not restam)
            ligado_min += m
            gasto += m / 60 * preco
        s["ligado_total_min"] = round(ligado_min, 2)
        s["custo_calculado_usd"] = round(gasto, 4)
        z = rp.conferir_zero()
        s["conferencia_final"] = z
        log("conferência final:", json.dumps(z, ensure_ascii=False))
        salvar()
        time.sleep(60)
        s["saldo_depois"] = rp.saldo()
        s["variacao_saldo_usd"] = round(s["saldo_antes"] - s["saldo_depois"], 4)
        s["fim"] = time.strftime("%Y-%m-%d %H:%M:%S")
        log(f"saldo depois: US$ {s['saldo_depois']:.4f} (variação US$ {s['variacao_saldo_usd']}, calculado US$ {s['custo_calculado_usd']})")
        salvar()
    return s

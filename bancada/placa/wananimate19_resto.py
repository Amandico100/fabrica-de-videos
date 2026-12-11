# ruff: noqa: E501  (script de bancada: comandos de shell longos ficam numa linha só, de propósito)
"""Prova 19: assume a sessão JÁ LIGADA depois que o orquestrador `wananimate19_prova.py` foi parado.

Motivo: o SageAttention 2.2 compilou (sage2_rc=0), mas o teste de importação rodou de dentro da pasta do código-fonte
e acusou falha à toa. O orquestrador reiniciou com Sage mesmo assim (checagem frouxa) e foi parado no meio. Este script:
  1. espera a rodada em curso (v_24qps_sage) e confere a importação fora da pasta do código;
  2. roda v_24qps_sage_quente e v_24qps_sobre16 (ComfyUI já com Sage); se o prazo deixar, v_bar_24qps;
  4. baixa os registros, APAGA o pod pelo id, confere, e fecha o sessao.json (custo, saldo).
Uso: PYTHONIOENCODING=utf-8 python bancada/placa/wananimate19_resto.py <pod_id>
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runpod_sessao as rp  # noqa: E402
import wananimate19_prova as w19  # noqa: E402
from joyai11_prova import baixar, ex, log  # noqa: E402
from wananimate17_prova import apagar_e_conferir  # noqa: E402
from wananimate_prova import ex_seguro  # noqa: E402

P = w19.P
W = "/root/prova"


def main():
    pid = sys.argv[1]
    s = json.loads((P / "sessao.json").read_text(encoding="utf-8"))
    tent = s["tentativas"][-1]
    t_criada = time.mktime(time.strptime(time.strftime("%Y-%m-%d ") + tent["criada_em"], "%Y-%m-%d %H:%M:%S"))
    prazo = tent["prazo_min"]
    preco = tent["preco_h"]
    s["obs_resto"] = "orquestrador parado depois do falso negativo do SageAttention; sessão concluída por wananimate19_resto.py"
    ref_med = w19.P16 / "base_medico.png"
    medicoes = {}
    try:
        # o orquestrador já tinha reiniciado o ComfyUI com Sage (a checagem dele aceitou SAGE_OK.falhou) e pôs v_24qps_sage na fila
        s["sage_importa_fora_da_pasta"] = ex_seguro(pid, "cd /root && python -c \"import importlib.metadata as m, sageattention; from sageattention import sageattn; print('sage_ok', m.version('sageattention'))\" 2>&1 | tail -n 2")
        s["sage_log"] = ex_seguro(pid, f"grep -i -E 'sage|attention' {W}/comfy.log | tail -n 6")
        log("Sage: " + s["sage_importa_fora_da_pasta"] + "\n" + s["sage_log"])
        r = w19.esperar_rodada(pid, "v_24qps_sage", t_criada, prazo, "medico", s)
        if r.get("ok"):
            medicoes["v_24qps_sage"] = w19.medir("v_24qps_sage", "medico", ref_med)
        for nome, extra in (("v_24qps_sage_quente", "--variante 3"), ("v_24qps_sobre16", "--variante 2 --sobreposicao 4")):
            if (time.time() - t_criada) / 60 > prazo - 9:
                log(f"sem tempo para {nome}")
                continue
            ex(pid, f"cd {W} && nohup python cliente_v2.py --nome {nome} {w19.MED} {extra} > out/{nome}.cliente.log 2>&1 &")
            r = w19.esperar_rodada(pid, nome, t_criada, prazo, "medico", s)
            if r.get("ok"):
                medicoes[nome] = w19.medir(nome, "medico", ref_med)
        if (time.time() - t_criada) / 60 < prazo - 9:
            nome = "v_bar_24qps"
            args = w19.MED.replace("ref_medico", "ref_bar").replace("texto_v2_medico", "texto_bar")
            ex(pid, f"cd {W} && nohup python cliente_v2.py --nome {nome} {args} --variante 2 > out/{nome}.cliente.log 2>&1 &")
            r = w19.esperar_rodada(pid, nome, t_criada, prazo, "medico", s)
            if r.get("ok"):
                medicoes[nome] = w19.medir(nome, "medico", w19.P17 / "base_medico_bar.png")
        s["transbordo_vram"] = ex_seguro(pid, f"grep -E 'loaded (partially|completely)' {W}/comfy.log | tail -n 30")
        for f in ("tempos.log", "setup.out", "pip.log", "dl.log", "sage.log", "imports.txt", "vram.log", "comfy.log", "gpu.txt", "ram.txt", "saude.txt"):
            try:
                ex(pid, f"tail -c 300000 {W}/{f} > /tmp/{f}.tail 2>/dev/null")
                baixar(pid, f"/tmp/{f}.tail", P / "bruto" / "logs" / f)
            except Exception as e:  # noqa: BLE001
                log("  não baixei", f, e)
    except Exception as e:
        s["erro_resto"] = repr(e)[:2000]
        log("ERRO:", repr(e)[:2000])
    finally:
        log(f"APAGANDO a máquina {pid}")
        restam = apagar_e_conferir(pid)
        m = (time.time() - t_criada) / 60
        tent.update(ligada_min=round(m, 2), custo_usd=round(m / 60 * preco, 4), apagada=not restam)
        s["ligado_total_min"] = round(m + 1.3, 2)
        s["custo_calculado_usd"] = round(m / 60 * preco + 0.015, 4)
        s["obs_custo"] = "inclui ~1,3 min (US$ 0,015) da A6000 apagada sem uso na 1ª tentativa"
        z = rp.conferir_zero()
        s["conferencia_final"] = z
        s["minhas_maquinas_restantes"] = [x for x in z["maquinas"] if x.get("id") == pid]
        s["maquinas_de_outros_vistas"] = [x for x in z["maquinas"] if x.get("id") != pid]
        log("conferir_zero():", json.dumps(z, ensure_ascii=False))
        (P / "sessao.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
        for nome, pr in medicoes.items():
            try:
                pr.wait(timeout=900)
            except Exception:  # noqa: BLE001
                log("  medição local demorou:", nome)
        time.sleep(30)
        s["saldo_depois"] = rp.saldo()
        s["gasto_saldo_usd"] = round(s["saldo_antes"] - s["saldo_depois"], 4)
        s["fim"] = time.strftime("%Y-%m-%d %H:%M:%S")
        log(f"saldo depois: US$ {s['saldo_depois']:.4f} (variação US$ {s['gasto_saldo_usd']}, calculado US$ {s['custo_calculado_usd']})")
        (P / "sessao.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()

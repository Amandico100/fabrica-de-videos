# ruff: noqa: E501  (script de bancada)
"""Prova de resolução na placa (PAGO): refaz poucas tomadas de um trabalho já rodado, em outra
resolução, para comparar letras pequenas (rótulo de produto) entre 480 e 720.

Reaproveita o preparo que o trabalho deixou em `.../placa/prep` (guia de pose e imagem-base de
cada tomada, textos). Não troca voz e não mede boca: só gera imagem. Liga uma placa no RunPod,
com teto e prazo, e apaga a máquina no fim (a `Sessao` do motor cuida disso).

Uso (Git Bash):
    python -m uv run --extra bancada python bancada/placa/prova_resolucao.py \
        --prep dados/trabalho/<job>/placa_animar/<att>/placa/prep --tomadas t005,t007 \
        --saida dados/provas/resolucao_720 --lado 720 --teto 0.60
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import shutil
import sys
import time
from pathlib import Path

from fabrica.config import get_settings
from fabrica.media import boca, ffmpeg
from fabrica.placa import custo
from fabrica.placa.fluxo import Fluxo, Pedido, Tomada
from fabrica.placa.sessao import ApiRunPodHttp, Limites, Sessao


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # a estimativa usa símbolos que o console do Windows não tem
    ap = argparse.ArgumentParser(description="Refaz tomadas de um trabalho em outra resolução (PAGO).")
    ap.add_argument("--prep", required=True, type=Path, help="pasta prep de uma etapa placa/animar")
    ap.add_argument("--tomadas", required=True, help="chaves separadas por vírgula, ex.: t005,t007")
    ap.add_argument("--saida", required=True, type=Path)
    ap.add_argument("--lado", type=int, default=720, choices=(480, 720))
    ap.add_argument("--teto", required=True, type=float, help="teto da sessão em dólares")
    ap.add_argument("--prazo", type=float, default=35.0, help="prazo máximo da sessão em minutos")
    a = ap.parse_args()

    chaves = [c.strip() for c in a.tomadas.split(",") if c.strip()]
    tomadas = []
    for k in chaves:
        guia, ref = a.prep / f"guia_{k}.mp4", a.prep / f"ref_{k}.jpg"
        if not guia.is_file() or not ref.is_file():
            sys.exit(f"Não achei o preparo da tomada {k} em {a.prep} (guia_{k}.mp4 e ref_{k}.jpg).")
        tomadas.append(Tomada(chave=k, guia=guia, imagem=ref, duracao=ffmpeg.probe(guia).duration))
    nivel = dataclasses.replace(custo.nivel("padrao"), voz=False)
    pedido = Pedido(
        tomadas=tomadas, nivel=nivel,
        texto=(a.prep / "texto.txt").read_text(encoding="utf-8"),
        texto_pose=(a.prep / "texto_pose.txt").read_text(encoding="utf-8"),
        lado_curto=a.lado, rotulo_cache="prova",
    )  # fmt: skip
    est = custo.estimar([t.duracao for t in tomadas], "padrao", usd_por_hora=1.39,
                        usd_brl=get_settings().usd_brl, teto_usd=a.teto, voz=False,
                        lado_curto=a.lado)  # fmt: skip
    print("PREVISTO:", est.texto(), flush=True)
    a.saida.mkdir(parents=True, exist_ok=True)
    api = ApiRunPodHttp(get_settings().secret("runpod_api_key"))

    def abrir(_previsto_min: float) -> Sessao:
        limites = Limites(teto_usd=a.teto, prazo_max_min=a.prazo, nome=f"fabrica-prova-res{a.lado}")
        return Sessao(api, limites, relogio=time.monotonic, dormir=time.sleep,
                      avisar=lambda t: print(t, flush=True))  # fmt: skip

    fluxo = Fluxo(pedido, pasta=a.saida / "placa", cache=a.saida / "cache", abrir_sessao=abrir,
                  medidor_boca=boca.nao_mede("prova de resolução: só a imagem interessa"),
                  avisar=lambda t: print(t, flush=True))  # fmt: skip
    erro = None
    try:
        r = fluxo.rodar()
        for k, v in r.clipes.items():
            shutil.copy2(v, a.saida / f"{k}_{a.lado}.mp4")
        relatorio = r.relatorio
    except Exception as exc:  # noqa: BLE001 - a prova registra o que deu errado e o gasto
        erro, relatorio = str(exc), fluxo.relatorio
    s = fluxo.sessao
    conta = {"gasto_usd": s.custo_usd(), "base": s.base_custo(), "sobra": s.aviso_de_sobra()} if s else {}
    (a.saida / "relatorio.json").write_text(
        json.dumps({"erro": erro, "conta": conta, "relatorio": relatorio}, ensure_ascii=False,
                   indent=1, default=str), encoding="utf-8")  # fmt: skip
    print("ERRO:" if erro else "PRONTO.", erro or "", "| conta:", json.dumps(conta, ensure_ascii=False, default=str)[:600], flush=True)
    if erro:
        sys.exit(1)


if __name__ == "__main__":
    main()

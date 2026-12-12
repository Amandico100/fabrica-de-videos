"""Resolução da geração na placa (`resolucao_placa`): 480 (padrão, a provada) ou 720.

Nada fala com a rede nem gasta: o RunPod é o de mentira (`fabrica.placa.falso`).
"""

from __future__ import annotations

import json

import pytest

from fabrica.config import get_settings
from fabrica.db import Job, session_scope
from fabrica.media import ffmpeg
from fabrica.placa import custo, fluxo
from fabrica.placa.sessao import ErroPlaca
from fabrica.providers.base import NotCharged, RunContext
from fabrica.providers.runpod_placa import texto_do_personagem
from tests.test_blocos_placa import (  # noqa: F401 - sem_baixar_fontes é autouse
    _arquivo,
    _foto,
    _oferta,
    _params,
    _plano_misto,
    _tarefas,
    sem_baixar_fontes,
)
from tests.test_blocos_placa import _criar as _criar_blocos
from tests.test_blocos_placa import _fonte as _fonte_blocos
from tests.test_modelar_placa import _criar, _ctx, _fonte, _provedor

# ---------------------------------------------------------------- custo


def test_valores_aceitos_e_recusa_em_portugues():
    assert custo.lado_curto_da_placa(None) == 480
    assert custo.lado_curto_da_placa("") == 480
    assert custo.lado_curto_da_placa("720") == 720
    assert custo.lado_curto_da_placa(720) == 720
    assert custo.lado_curto_da_placa("720p") == 720
    assert custo.tamanho_da_placa(720) == (720, 1280)
    assert custo.tamanho_da_placa(720, retrato=False) == (1280, 720)
    assert custo.tamanho_da_placa(480) == (custo.LARGURA, custo.ALTURA)
    for ruim in ("1080", "alta", 600):
        with pytest.raises(ValueError, match="use 480 .* ou 720"):
            custo.lado_curto_da_placa(ruim)


def test_estimativa_720_maior_rotulada_e_diz_a_resolucao():
    duracoes = [2.5] * 6  # 15 s em 6 tomadas
    e480 = custo.estimar(duracoes, "padrao")
    e720 = custo.estimar(duracoes, "padrao", lado_curto=720)
    assert e720.usd > e480.usd and e720.teto_usd > e480.teto_usd
    g480 = next(i for i in e480.itens if i["o_que"].startswith("gerar"))
    g720 = next(i for i in e720.itens if i["o_que"].startswith("gerar"))
    # por tomada: o fator medido na prova de 12/12/2026; no total o SageAttention entra e desconta
    s480 = custo.segundos_de_geracao(2.5, 24)
    s720 = custo.segundos_de_geracao(2.5, 24, lado_curto=720)
    assert s720 / s480 == pytest.approx(custo.FATOR_720.valor) and custo.FATOR_720.valor > 2.3
    assert g720["minutos"] > 1.5 * g480["minutos"]
    assert g480["marca"] == custo.CALCULADO and "480×832" in g480["o_que"]
    assert g720["marca"] == custo.MEDIDO and "720×1280" in g720["o_que"]
    assert "prova de 12/12/2026" in g720["fonte"]
    assert any(i["o_que"].startswith("aviso: 720×1280") for i in e720.itens)
    assert not any(i["o_que"].startswith("aviso") for i in e480.itens)
    assert "720×1280" in e720.texto()
    assert "480×832" in e480.texto() and custo.CALCULADO in e480.texto()
    assert e720.como_dict()["resolucao_placa"] == "720×1280"
    # o teto pedido continua mandando
    assert custo.estimar(duracoes, "padrao", lado_curto=720, teto_usd=0.5).teto_usd == 0.5


def test_tomada_longa_em_720_custa_mais_e_avisa():
    """Medido em 12/12/2026: a 720×1280 a tomada de 3,8 s levou 2,6 vezes mais por segundo."""
    curtas = custo.estimar([2.0, 2.0], "padrao", lado_curto=720)
    longa = custo.estimar([4.0], "padrao", lado_curto=720)
    g = lambda e: next(i for i in e.itens if i["o_que"].startswith("gerar"))["minutos"]  # noqa: E731
    assert g(longa) > 1.8 * g(curtas)  # mesmos 4 s de vídeo, bem mais placa
    aviso = next(i["o_que"] for i in longa.itens if i["o_que"].startswith("aviso"))
    assert "48 GB" in aviso and "corte a tomada" in aviso
    aviso_curtas = next(i["o_que"] for i in curtas.itens if i["o_que"].startswith("aviso"))
    assert "corte a tomada" not in aviso_curtas
    # em 480 a tomada longa não muda nada
    longa480, curtas480 = custo.estimar([4.0], "padrao"), custo.estimar([2.0, 2.0], "padrao")
    assert g(longa480) == pytest.approx(g(curtas480), rel=0.05)


# ---------------------------------------------------------------- o provedor (RunPod de mentira)


def _chave_antiga(ctx: RunContext, qps: int, quadros: int) -> str:
    """A chave do cache exatamente como era antes da `resolucao_placa` existir."""
    t = ctx.many("guias")[0]
    i = ctx.many("imagens")[0]
    return fluxo._sha("real", fluxo.VERSAO_FLUXO, t.read_bytes(), i.read_bytes(),
                      texto_do_personagem(ctx.params), fluxo.TEXTO_POSE_PADRAO, str(qps),
                      str(custo.PASSOS), "480x832", str(quadros))  # fmt: skip


def test_padrao_continua_480_e_com_a_mesma_chave_de_cache(tmp_path, clipe_sintetico):
    prov, api = _provedor(tmp_path)
    ctx = _ctx(tmp_path, clipe_sintetico, qualidade="rascunho")
    r = prov.run(ctx)
    gen = api.estados["geracoes"][0]
    assert (gen["--w"], gen["--h"]) == ("480", "832")
    cache = get_settings().data_dir / "placa" / "cache" / "real"
    assert (cache / f"{_chave_antiga(ctx, 16, 33)}_s42.mp4").is_file()
    rel = r.outputs["relatorio"].read_text(encoding="utf-8")
    assert "480×832" in rel


def test_720_chega_a_maquina_e_nao_reaproveita_o_480(tmp_path, clipe_sintetico):
    prov, api = _provedor(tmp_path)
    prov.run(_ctx(tmp_path, clipe_sintetico, qualidade="rascunho"))
    assert len(api.pedidos) == 1
    ctx = _ctx(tmp_path, clipe_sintetico, qualidade="rascunho", resolucao_placa="720")
    ctx.workdir = tmp_path / "trabalho" / "att_teste720"
    r = prov.run(ctx)
    assert len(api.pedidos) == 2  # outra chave: o clipe 480 guardado não serve
    # 720 só em placa de 48 GB (pico de 36 GB medido em 12/12/2026): a 5090 de 32 GB fica de fora
    assert api.pedidos[1]["placa"] in custo.PLACAS_FALA
    assert "5090" not in json.dumps(api.pedidos[1], default=str)
    gen = api.estados["geracoes"][-1]
    assert (gen["--w"], gen["--h"]) == ("720", "1280")
    cache = get_settings().data_dir / "placa" / "cache" / "real"
    tamanhos = {(i.width, i.height) for i in map(ffmpeg.probe, cache.glob("*_s42.mp4"))}
    assert tamanhos == {(480, 832), (720, 1280)}  # a ampliação para 1080×1920 parte daqui
    rel =r.outputs["relatorio"].read_text(encoding="utf-8")
    assert "720×1280" in rel
    assert r.cost_basis["estimativa_antes"]["resolucao_placa"] == "720×1280"
    # de novo em 720: agora reaproveita (nenhuma placa nova)
    ctx3 = _ctx(tmp_path, clipe_sintetico, qualidade="rascunho", resolucao_placa=720)
    ctx3.workdir = tmp_path / "trabalho" / "att_teste720b"
    prov.run(ctx3)
    assert len(api.pedidos) == 2


def test_720_em_paisagem_inverte(tmp_path):
    deitado = tmp_path / "deitado.mp4"
    ffmpeg._ffmpeg("-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24", "-t", "2.5",
                   "-pix_fmt", "yuv420p", str(deitado))  # fmt: skip
    prov, api = _provedor(tmp_path)
    prov.run(_ctx(tmp_path, deitado, qualidade="rascunho", resolucao_placa="720"))
    gen = api.estados["geracoes"][0]
    assert (gen["--w"], gen["--h"]) == ("1280", "720")


def test_estimativa_do_provedor_em_720(tmp_path, clipe_sintetico):
    prov, _ = _provedor(tmp_path)
    usd480, base480 = prov.estimate_cost(_ctx(tmp_path, clipe_sintetico))
    usd720, base720 = prov.estimate_cost(_ctx(tmp_path, clipe_sintetico, resolucao_placa="720"))
    assert usd720 > usd480
    assert "720×1280" in base720["texto"] and "480×832" in base480["texto"]
    assert base720["niveis"]["padrao"]["resolucao_placa"] == "720×1280"


def test_valor_invalido_recusa_sem_cobrar(tmp_path, clipe_sintetico):
    prov, api = _provedor(tmp_path)
    with pytest.raises(NotCharged, match="use 480 .* ou 720"):
        prov.run(_ctx(tmp_path, clipe_sintetico, resolucao_placa="1080"))
    assert api.pedidos == []


def test_falta_de_memoria_em_720_sugere_voltar_para_480(tmp_path, clipe_sintetico):
    prov, api = _provedor(tmp_path, falhar={"sem_memoria"})
    with pytest.raises(ErroPlaca) as erro:
        prov.run(_ctx(tmp_path, clipe_sintetico, qualidade="rascunho", resolucao_placa="720"))
    msg = str(erro.value)
    assert "falta de memória" in msg and "720×1280" in msg and "resolucao_placa 480" in msg
    assert api.pods == {}  # a placa foi apagada


def test_falta_de_memoria_em_480_nao_sugere_480(tmp_path, clipe_sintetico):
    prov, _ = _provedor(tmp_path, falhar={"sem_memoria"})
    with pytest.raises(ErroPlaca) as erro:
        prov.run(_ctx(tmp_path, clipe_sintetico, qualidade="rascunho"))
    assert "falta de memória" in str(erro.value)
    assert "resolucao_placa 480" not in str(erro.value)


# ---------------------------------------------------------------- receitas


def test_modelar_passa_a_resolucao_e_recusa_invalida(tmp_path, clipe_sintetico):
    pid, sid = _fonte(clipe_sintetico)
    job_id = _criar(sid, pid, tmp_path, clipe_sintetico, resolucao_placa="720")
    with session_scope() as session:
        placa = next(t for t in session.get(Job, job_id).tasks if t.key == "placa/animar")
        assert placa.params["resolucao_placa"] == "720"
    job_padrao = _criar(sid, pid, tmp_path, clipe_sintetico)
    with session_scope() as session:
        placa = next(t for t in session.get(Job, job_padrao).tasks if t.key == "placa/animar")
        assert "resolucao_placa" not in placa.params  # padrão: nada muda
    with pytest.raises(ValueError, match="use 480 .* ou 720"):
        _criar(sid, pid, tmp_path, clipe_sintetico, resolucao_placa="4k")


def test_blocos_aceita_no_plano_e_no_trabalho(tmp_path, clipe_sintetico):
    projeto, fonte = _fonte_blocos(clipe_sintetico)
    oferta = _oferta(projeto, _foto(tmp_path / "pote.png", "smptebars"))
    selo = _arquivo(projeto, _foto(tmp_path / "selo.png", "color=c=white", "60x60"))

    def placa_de(job_id: str) -> dict:
        with session_scope() as session:
            return dict(_tarefas(session, job_id)["placa/animar"].params)

    plano = _plano_misto(oferta, selo)
    padrao = _criar_blocos(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico, plano))
    assert "resolucao_placa" not in placa_de(padrao)

    plano720 = _plano_misto(oferta, selo)
    plano720["global"]["resolucao_placa"] = "720"
    no_plano = _criar_blocos(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico, plano720,
                                                     resolucao_placa="480"))  # fmt: skip
    assert placa_de(no_plano)["resolucao_placa"] == "720"  # o plano vale mais

    no_trabalho = _criar_blocos(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico, plano,
                                                        resolucao_placa=720))  # fmt: skip
    assert placa_de(no_trabalho)["resolucao_placa"] == "720"

    ruim = _plano_misto(oferta, selo)
    ruim["global"]["resolucao_placa"] = "1080"
    with pytest.raises(ValueError, match="use 480 .* ou 720"):
        _criar_blocos(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico, ruim))
    with pytest.raises(ValueError, match="use 480 .* ou 720"):
        _criar_blocos(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico, plano,
                                              resolucao_placa="alta"))  # fmt: skip

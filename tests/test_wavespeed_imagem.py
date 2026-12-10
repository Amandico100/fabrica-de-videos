"""Quadro-chave e ficha pelo WaveSpeed: pedido certo, custo registrado, nada sai sem teto.

Nenhum teste toca a rede: o servidor falso é o mesmo dos testes do WaveSpeed de vídeo.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from test_servicos_por_chamada import WaveSpeedFalso, _ligar

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers import get_provider, metered_ids, wavespeed
from fabrica.providers._imagem_por_referencia import DENTES_PADRAO
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext

QUADRO = ("wavespeed-quadro-klein", "wavespeed-quadro-pruna")
FICHA = ("wavespeed-identidade-seedream", "wavespeed-identidade-nanobanana")


@pytest.fixture
def imagens(clipe_sintetico: Path, tmp_path: Path) -> dict[str, Path]:
    pasta = tmp_path / "imagens"
    pasta.mkdir()
    nomes = ("quadro", "mestre", "angulo", "dentes", "expressao", "roupa", "cenario")
    return {
        nome: ffmpeg.frame_at(clipe_sintetico, pasta / f"{nome}.png", t=0.5 + i * 0.5)
        for i, nome in enumerate(nomes)
    }


@pytest.fixture
def ws(monkeypatch: pytest.MonkeyPatch, imagens: dict[str, Path]) -> WaveSpeedFalso:
    falso = WaveSpeedFalso()
    falso.saida = "https://cdn.exemplo.invalid/saida.png"
    _ligar(monkeypatch)
    monkeypatch.setattr(wavespeed, "_cliente", falso.cliente)
    monkeypatch.setattr(wavespeed.httpx, "request", falso.enviar_bytes)
    monkeypatch.setattr(wavespeed, "INTERVALO_S", 0.0)
    falso.esperas = []
    monkeypatch.setattr(wavespeed, "_dormir", falso.esperas.append)

    def baixar(_url: str, out: Path) -> Path:
        shutil.copyfile(imagens["quadro"], out)
        return out

    monkeypatch.setattr(wavespeed, "_baixar", baixar)
    return falso


def _ctx_quadro(imagens: dict[str, Path], tmp_path: Path, **extra) -> RunContext:
    workdir = tmp_path / "trabalho"
    workdir.mkdir(exist_ok=True)
    inputs: dict = {
        "quadro": imagens["quadro"],
        "personagem": imagens["mestre"],
        "expressao": imagens["expressao"],
    }
    inputs |= extra.pop("inputs", {})
    return RunContext(capability=Cap.KEYFRAME, params=extra, inputs=inputs, workdir=workdir)


def _ctx_ficha(imagens: dict[str, Path], tmp_path: Path) -> RunContext:
    workdir = tmp_path / "ficha"
    workdir.mkdir(exist_ok=True)
    return RunContext(
        capability=Cap.IMAGE_EDIT_IDENTITY,
        params={"prompt": "the same person, seen from the left side, neutral background"},
        inputs={"referencia": imagens["mestre"]},
        workdir=workdir,
    )


def _arquivos(corpo: dict) -> list[str]:
    return [url.rsplit("/", 1)[-1] for url in corpo["images"]]


def test_provedores_registrados_pagos_externos_e_no_catalogo():
    from fabrica import catalog

    ids = {e.id: e for e in catalog.load()}
    for pid in QUADRO + FICHA:
        provedor = get_provider(pid)
        assert provedor.metered and provedor.externo and pid in metered_ids()
        entrada = ids[pid]
        assert entrada.state == "candidato" and entrada.provider == pid
        assert entrada.raw["custo"]["tipo"] == "pago"
    assert {ids[p].capability for p in QUADRO} == {Cap.KEYFRAME}
    assert {ids[p].capability for p in FICHA} == {Cap.IMAGE_EDIT_IDENTITY}


def test_quadro_chave_monta_imagens_na_ordem_com_a_regra_dos_dentes(ws, imagens, tmp_path):
    ctx = _ctx_quadro(imagens, tmp_path, inputs={"roupa": imagens["roupa"]})
    resultado = get_provider("wavespeed-quadro-pruna").run(ctx)
    assert "POST /api/v3/pruna-ai/p-image/edit" in ws.pedidos
    # quadro original primeiro, depois o personagem, a expressão e as referências
    assert _arquivos(ws.corpo) == ["quadro.png", "mestre.png", "expressao.png", "roupa.png"]
    prompt = ws.corpo["prompt"]
    assert "Teeth:" in prompt and DENTES_PADRAO in prompt
    assert "Image 1 — ORIGINAL VIDEO FRAME" in prompt and "Image 4 — OUTFIT" in prompt
    assert ws.corpo["aspect_ratio"] == "9:16"  # o mais perto do quadro (vertical)
    assert isinstance(ws.corpo["seed"], int)
    # resultado: imagem gerada, custo e base do custo registrados
    assert resultado.evidence == Evidence.GENERATIVE
    assert resultado.outputs["imagem"].is_file()
    assert resultado.cost_usd == pytest.approx(0.01)
    assert resultado.cost_basis["modelo_no_servico"] == "pruna-ai/p-image/edit"
    assert "tabela" in resultado.cost_basis["fonte_do_preco"]
    assert resultado.cost_basis["pedido_wavespeed"] == "pred_1"
    assert resultado.model and "pruna-ai/p-image/edit" in resultado.model_version


def test_quadro_chave_klein_respeita_3_imagens_e_corta_ficha_extra(ws, imagens, tmp_path):
    provedor = get_provider("wavespeed-quadro-klein")
    # ficha com 3 imagens: fica só a principal (o klein aceita 3 imagens no total)
    ficha = [imagens["mestre"], imagens["angulo"], imagens["dentes"]]
    ws.preco = 0.016
    resultado = provedor.run(_ctx_quadro(imagens, tmp_path, inputs={"personagens": ficha}))
    assert _arquivos(ws.corpo) == ["quadro.png", "mestre.png", "expressao.png"]
    assert resultado.cost_basis["personagens_cortadas"] == ["angulo.png", "dentes.png"]
    assert resultado.cost_usd == pytest.approx(0.016)
    assert "model/price" in resultado.cost_basis["fonte_do_preco"]
    assert ws.consultas_de_preco[-1]["model_id"] == "wavespeed-ai/flux-2-klein-9b/edit"
    largura, altura = (int(x) for x in ws.corpo["size"].split("*"))
    assert altura > largura and max(largura, altura) <= 2048
    # roupa + cenário passariam de 3 imagens: recusa ANTES de enviar qualquer coisa
    ws.criacoes, ws.envios = 0, []
    extra = {"roupa": imagens["roupa"], "cenario": imagens["cenario"]}
    with pytest.raises(NotCharged, match="até 3 imagens"):
        provedor.run(_ctx_quadro(imagens, tmp_path, inputs=extra))
    assert ws.criacoes == 0 and ws.envios == []


def test_ficha_manda_o_rosto_mestre_como_personagem(ws, imagens, tmp_path):
    ctx = _ctx_ficha(imagens, tmp_path)
    provedor = get_provider("wavespeed-identidade-seedream")
    custo, base = provedor.estimate_cost(ctx)
    assert custo == pytest.approx(0.028)  # 1 imagem em 1k, pela tabela
    resultado = provedor.run(ctx)
    assert "POST /api/v3/bytedance/seedream-v5.5/edit" in ws.pedidos
    assert _arquivos(ws.corpo) == ["mestre.png"]
    assert "exactly the one shown in Image 1" in ws.corpo["prompt"]
    assert ws.corpo["resolution"] == "1k" and ws.corpo["aspect_ratio"] == "9:16"
    assert resultado.cost_usd == pytest.approx(0.028)
    # Nano Banana 3: mais caro, até 14 imagens
    nb = get_provider("wavespeed-identidade-nanobanana")
    assert nb.estimate_cost(ctx)[0] == pytest.approx(0.055)
    nb.run(ctx)
    assert "POST /api/v3/google/nano-banana-3/edit" in ws.pedidos


def test_estimativa_nunca_abaixo_da_tabela_e_sem_rede(monkeypatch, imagens, tmp_path):
    _ligar(monkeypatch)

    def sem_rede(*_a, **_k):
        raise AssertionError("a estimativa não pode usar a rede")

    monkeypatch.setattr(wavespeed.httpx, "Client", sem_rede)
    ctx = _ctx_quadro(imagens, tmp_path)
    assert get_provider("wavespeed-quadro-klein").estimate_cost(ctx)[0] == pytest.approx(0.016)
    assert get_provider("wavespeed-quadro-pruna").estimate_cost(ctx)[0] == pytest.approx(0.01)


def test_recusa_antes_de_cobrar_e_na_duvida_a_reserva_fica(ws, imagens, tmp_path):
    provedor = get_provider("wavespeed-quadro-pruna")
    ws.saldo = 0.001
    with pytest.raises(NotCharged, match="não cobre este pedido"):
        provedor.run(_ctx_quadro(imagens, tmp_path))
    assert ws.envios == [] and ws.criacoes == 0
    ws.saldo, ws.status_do_pedido = 1.0, 400
    with pytest.raises(NotCharged, match="recusou o pedido"):
        provedor.run(_ctx_quadro(imagens, tmp_path))
    ws.status_do_pedido = 500
    with pytest.raises(ProviderError) as erro:
        provedor.run(_ctx_quadro(imagens, tmp_path))
    assert not isinstance(erro.value, NotCharged)
    # aceito e depois falhou: pode ter cobrado; o id do pedido fica no registro
    ws.status_do_pedido, ws.estados = 200, ["created", "failed"]
    with pytest.raises(ProviderError) as erro:
        provedor.run(_ctx_quadro(imagens, tmp_path))
    assert not isinstance(erro.value, NotCharged)
    assert erro.value.base_custo_parcial["pedido_wavespeed"] == "pred_1"
    assert erro.value.custo_parcial_usd == pytest.approx(0.01)


def test_429_na_consulta_nao_derruba_e_post_sai_uma_vez(ws, imagens, tmp_path):
    ws.falhas_na_consulta = [(429, {"Retry-After": "3"}), (500, {}), "rede"]
    resultado = get_provider("wavespeed-quadro-klein").run(_ctx_quadro(imagens, tmp_path))
    assert resultado.outputs["imagem"].is_file()
    assert ws.criacoes == 1 and 3 in ws.esperas


def test_prazo_estourado_informa_o_pedido(ws, imagens, tmp_path, monkeypatch):
    from fabrica.providers import wavespeed_imagem

    monkeypatch.setattr(wavespeed_imagem, "PRAZO_S", 0)
    ws.estados = ["processing"]
    with pytest.raises(ProviderError) as erro:
        get_provider("wavespeed-quadro-klein").run(_ctx_quadro(imagens, tmp_path))
    assert "pred_1" in str(erro.value) and "retomar" in str(erro.value)
    assert erro.value.base_custo_parcial["pedido_wavespeed"] == "pred_1"


def test_gasto_desligado_impede_qualquer_chamada(monkeypatch, imagens, tmp_path):
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "0")
    monkeypatch.setenv("WAVESPEED_API_KEY", "chave-ws-secreta")
    get_settings.cache_clear()
    chamadas: list[str] = []

    def contar(*_a, **_k):
        chamadas.append("rede")
        raise AssertionError("não podia abrir conexão")

    monkeypatch.setattr(wavespeed.httpx, "Client", contar)
    monkeypatch.setattr(wavespeed.httpx, "request", contar)
    for pid in QUADRO:
        with pytest.raises(NotCharged, match="gasto pago está desligado"):
            get_provider(pid).run(_ctx_quadro(imagens, tmp_path))
    with pytest.raises(NotCharged, match="gasto pago está desligado"):
        get_provider(FICHA[0]).run(_ctx_ficha(imagens, tmp_path))
    assert chamadas == []


def test_chave_nunca_aparece_no_erro(ws, imagens, tmp_path):
    ws.status_do_pedido = 400
    ws.mensagem_de_recusa = "a chave chave-ws-secreta não pode usar este modelo"
    with pytest.raises(NotCharged) as erro:
        get_provider("wavespeed-quadro-klein").run(_ctx_quadro(imagens, tmp_path))
    assert "chave-ws-secreta" not in str(erro.value) and "***" in str(erro.value)


def test_capacidade_errada_e_entrada_faltando(ws, imagens, tmp_path):
    ctx = _ctx_quadro(imagens, tmp_path)
    with pytest.raises(ProviderError, match="não atende"):
        get_provider(FICHA[0]).run(ctx)
    sem_quadro = RunContext(
        capability=Cap.KEYFRAME,
        params={},
        inputs={"personagem": imagens["mestre"]},
        workdir=ctx.workdir,
    )
    with pytest.raises(NotCharged, match="quadro original"):
        get_provider(QUADRO[0]).run(sem_quadro)
    assert ws.criacoes == 0

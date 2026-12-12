# ruff: noqa: E501  (asserts longos numa linha só)
"""Fala nova e apresentador na placa (InfiniteTalk, fabrica/placa/fala.py): sessão, trechos, cache,
custo, medidor de boca e a fala nova dentro da `modelar` (mesma sessão).

Nenhum teste fala com a rede nem gasta: o RunPod é o de mentira (`fabrica.placa.falso`).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from fabrica.media import boca, ffmpeg
from fabrica.placa import custo
from fabrica.placa.fala import cortes_do_audio
from fabrica.placa.falso import ApiFalsa, RelogioFalso
from fabrica.placa.sessao import ErroPlaca
from fabrica.providers.base import Cap, RunContext
from fabrica.providers.runpod_placa import RunPodPlacaWan
from fabrica.providers.runpod_placa_fala import RunPodPlacaFalaI2V, RunPodPlacaFalaV2V

RAIZ = Path(__file__).resolve().parents[1]


def _wav(destino: Path, segundos: float = 3.0, freq: int = 330) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg._ffmpeg("-f", "lavfi", "-t", f"{segundos}", "-i",
                   f"sine=frequency={freq}:sample_rate=44100", str(destino))  # fmt: skip
    return destino


def _fala_com_pausa(destino: Path, total: float, pausa_em: float) -> Path:
    """Tom com 0,6 s de silêncio começando em `pausa_em` (o corte deve cair ali)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg._ffmpeg("-f", "lavfi", "-t", f"{total}", "-i", "sine=frequency=300:sample_rate=16000",
                   "-af", f"volume=enable='between(t,{pausa_em},{pausa_em + 0.6})':volume=0",
                   "-ac", "1", "-c:a", "pcm_s16le", str(destino))  # fmt: skip
    return destino


def _imagem(tmp_path: Path, clipe: Path) -> Path:
    return ffmpeg.frame_at(clipe, tmp_path / "in" / "apresentador.png", t=0.5)


def _provedor(classe, tmp_path: Path, medidor_boca=None, **api_kw):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio, **api_kw)
    nao_mede = lambda video, imagem: {"medido": False, "motivo": "teste"}  # noqa: E731
    prov = classe(api=api, relogio=relogio, dormir=relogio.dormir, medidor=nao_mede,
                  medidor_boca=medidor_boca or boca.nao_mede("teste"))  # fmt: skip
    return prov, api


def _ctx(tmp_path: Path, cap: str, inputs: dict, nome: str = "att_fala01", **params) -> RunContext:
    return RunContext(capability=cap, params={"largura_saida": 360, "altura_saida": 640, **params},
                      inputs=inputs, workdir=tmp_path / "trabalho" / nome,
                      entry={"custo": {"usd_por_hora_referencia": 0.59}})  # fmt: skip


# ---------------------------------------------------------------- custo e trechos


def test_custo_da_prova_23_por_minuto_e_marcas():
    i2v = custo.estimar_fala(60.0, "i2v", "padrao")
    v2v = custo.estimar_fala(60.0, "v2v", "padrao")
    # medido: ≈ US$ 0,58/min (apresentador) e ≈ US$ 0,30/min (fala nova) numa A40 a US$ 0,59/h
    gen_i2v = next(i for i in i2v.itens if "apresentador" in i["o_que"])
    assert gen_i2v["minutos"] / 60 * 0.59 == pytest.approx(0.58, abs=0.01)
    gen_v2v = next(i for i in v2v.itens if "fala nova" in i["o_que"])
    assert gen_v2v["minutos"] / 60 * 0.59 == pytest.approx(0.30, abs=0.01)
    assert i2v.placa == custo.PLACA_FALA and i2v.teto_usd > i2v.usd
    assert any("só 5 s foram provados" in i["o_que"] for i in i2v.itens)  # aviso honesto
    assert custo.estimar_fala(5.0, "i2v", "maximo").usd > custo.estimar_fala(5.0, "i2v", "padrao").usd
    rascunho = next(i for i in custo.estimar_fala(5.0, "i2v", "rascunho").itens if "apresentador" in i["o_que"])
    assert rascunho["marca"] == custo.ESTIMADO  # 4 passos: não medido
    assert "R$" in i2v.texto()


def test_trechos_cortam_no_silencio(tmp_path: Path):
    wav = _fala_com_pausa(tmp_path / "longa.wav", 30.0, 13.5)
    cortes = cortes_do_audio(wav, 30.0, 20.0)
    assert len(cortes) == 2 and cortes[0][0] == 0 and cortes[-1][1] == 30.0
    assert 13.4 <= cortes[0][1] <= 14.2  # dentro da pausa, não no meio da palavra
    assert cortes_do_audio(wav, 30.0, 40.0) == [(0.0, 30.0)]


def test_remendo_do_wav2vec_aplica_uma_vez_e_falha_alto():
    import importlib.util

    spec = importlib.util.spec_from_file_location("patch_w2v", RAIZ / "fabrica/placa/maquina/patch_w2v.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    original = f"x\n{mod.CHAMADA}\ny\n{mod.PILHA}\nz\n"
    remendado = mod.remendar(original)
    assert mod.MARCA in remendado and "register_forward_hook" in remendado
    assert "torch.stack(_hsx[1:], dim=1)" in remendado and mod.CHAMADA in remendado
    assert mod.remendar(remendado) == remendado  # idempotente
    with pytest.raises(AssertionError, match="chamada"):
        mod.remendar("nada a ver")


def test_preparo_da_placa_tem_o_remendo_a_versao_e_o_commit_da_prova():
    setup = (RAIZ / "fabrica/placa/maquina/setup_fala.sh").read_text(encoding="utf-8")
    assert "a7439db30bed0c5b5fa437d77ae8a7bb220dfd00" in setup
    assert "TRANSFORMERS=5.27.1" in setup and "patch_w2v.py" in setup and "FALA_OK" in setup
    cliente = (RAIZ / "fabrica/placa/maquina/cliente_fala.py").read_text(encoding="utf-8")
    assert '"start_step": a.inicio' in cliente and '"shift": 11.0' in cliente
    assert (custo.V2V_PASSOS, custo.V2V_INICIO, custo.V2V_FORCA_AUDIO) == (4, 2, 1.5)


# ---------------------------------------------------------------- apresentador (imagem -> vídeo)


def test_apresentador_uma_sessao_a40_baixa_monta_e_mede(tmp_path, clipe_sintetico):
    prov, api = _provedor(RunPodPlacaFalaI2V, tmp_path)
    audio = _wav(tmp_path / "in" / "gravacao.wav", 4.0)
    ctx = _ctx(tmp_path, Cap.TALKING_HEAD, {"imagem": _imagem(tmp_path, clipe_sintetico), "audio": audio},
               teto_placa_usd=0.6)
    usd, base = prov.estimate_cost(ctx)
    assert usd == 0.6 and set(base["niveis"]) == {"rascunho", "padrao", "maximo"}
    r = prov.run(ctx)
    assert len(api.pedidos) == 1 and api.pods == {}  # uma máquina, apagada
    assert api.pedidos[0]["disco_gb"] >= 100 and api.pedidos[0]["placa"] == "NVIDIA A40"
    assert "SOZINHO=1" in api.estados["setup_fala"][0]
    fala = api.estados["falas"][0]
    assert (fala["--modo"], fala["--passos"], fala["--inicio"], fala["--audio-scale"]) == ("i2v", "6", "0", "1.0")
    assert fala["--quadros"] == str(custo.quadros_para(4.3, 25))
    info = ffmpeg.probe(r.outputs["video"])
    assert (info.width, info.height) == (360, 640) and info.has_audio
    assert info.duration == pytest.approx(4.3, abs=0.15)  # fala + cauda curta
    rel = json.loads(r.outputs["relatorio"].read_text(encoding="utf-8"))
    assert rel["boca"]["medido"] is False and any("não foi medida" in a for a in rel["avisos"])
    assert r.cost_usd > 0 and r.cost_basis["custo_medido"] and r.cost_basis["tentativas_de_placa"][0]["apagada"]


def test_apresentador_segunda_vez_nao_liga_placa(tmp_path, clipe_sintetico):
    prov, api = _provedor(RunPodPlacaFalaI2V, tmp_path)
    inputs = {"imagem": _imagem(tmp_path, clipe_sintetico), "audio": _wav(tmp_path / "in" / "g.wav", 2.0)}
    prov.run(_ctx(tmp_path, Cap.TALKING_HEAD, inputs))
    r2 = prov.run(_ctx(tmp_path, Cap.TALKING_HEAD, inputs, nome="att_fala02"))
    assert len(api.pedidos) == 1 and r2.cost_usd == pytest.approx(0.0001)


def test_fala_longa_vira_trechos_emendados_e_avisa(tmp_path, clipe_sintetico):
    prov, api = _provedor(RunPodPlacaFalaI2V, tmp_path, segundos_por_geracao=30)
    audio = _fala_com_pausa(tmp_path / "in" / "longa.wav", 26.0, 12.0)
    r = prov.run(_ctx(tmp_path, Cap.TALKING_HEAD, {"imagem": _imagem(tmp_path, clipe_sintetico),
                                                   "audio": audio}, teto_placa_usd=2.0))  # fmt: skip
    assert len(api.estados["falas"]) == 2  # dois trechos, uma sessão
    assert ffmpeg.probe(r.outputs["video"]).duration == pytest.approx(26.3, abs=0.3)
    rel = json.loads(r.outputs["relatorio"].read_text(encoding="utf-8"))
    assert len(rel["trechos"]) == 2 and any("ainda não foi provada" in a for a in rel["avisos"])


def test_maximo_gera_duas_e_escolhe_a_melhor_boca(tmp_path, clipe_sintetico):
    def medidor(videos, **_kw):
        notas = {n: 5.0 + i * 2.5 for i, n in enumerate(sorted(videos))}
        return {n: boca.interpretar({"lse_c_media": v, "lse_c_desvio": 0.1, "n": 5}) for n, v in notas.items()}

    prov, api = _provedor(RunPodPlacaFalaI2V, tmp_path, medidor_boca=medidor)
    r = prov.run(_ctx(tmp_path, Cap.TALKING_HEAD, {"imagem": _imagem(tmp_path, clipe_sintetico),
                                                   "audio": _wav(tmp_path / "in" / "g.wav", 2.0)},
                      qualidade="maximo", teto_placa_usd=1.0))  # fmt: skip
    assert {f["--seed"] for f in api.estados["falas"]} == {"2", "3"}
    assert {"variante_1", "variante_2"} <= set(r.outputs)
    rel = json.loads(r.outputs["relatorio"].read_text(encoding="utf-8"))
    assert rel["escolha"].startswith("i2v_g2") and rel["boca"]["lse_c_media"] == 7.5
    assert r.cost_basis["boca"]["medido"]


# ---------------------------------------------------------------- fala nova avulsa (vídeo -> vídeo)


def test_fala_nova_avulsa_parametros_da_prova_e_aviso_das_maos(tmp_path, clipe_sintetico):
    prov, api = _provedor(RunPodPlacaFalaV2V, tmp_path)
    video = ffmpeg.cut(clipe_sintetico, tmp_path / "in" / "video.mp4", start=0.0, end=3.0)
    r = prov.run(_ctx(tmp_path, Cap.REDUB, {"video": video, "audio": _wav(tmp_path / "in" / "g.wav", 2.0)}))
    fala = api.estados["falas"][0]
    assert (fala["--modo"], fala["--passos"], fala["--inicio"], fala["--audio-scale"]) == ("v2v", "4", "2", "1.5")
    rel = json.loads(r.outputs["relatorio"].read_text(encoding="utf-8"))
    assert any("mãos e a cabeça" in a for a in rel["avisos"])
    assert "som do vídeo de entrada" in json.dumps(rel["procedencia"], ensure_ascii=False)


def test_fala_maior_que_o_video_estende_vai_e_volta(tmp_path, clipe_sintetico):
    prov, _ = _provedor(RunPodPlacaFalaV2V, tmp_path)
    video = ffmpeg.cut(clipe_sintetico, tmp_path / "in" / "video.mp4", start=0.0, end=2.0)
    r = prov.run(_ctx(tmp_path, Cap.REDUB, {"video": video, "audio": _wav(tmp_path / "in" / "g.wav", 3.5)}))
    assert ffmpeg.probe(r.outputs["video"]).duration == pytest.approx(3.8, abs=0.15)
    assert "estendido" in r.outputs["relatorio"].read_text(encoding="utf-8")


def test_falha_na_fala_guarda_custo_e_apaga(tmp_path, clipe_sintetico):
    prov, api = _provedor(RunPodPlacaFalaI2V, tmp_path, falhar={"fala"})
    with pytest.raises(ErroPlaca) as erro:
        prov.run(_ctx(tmp_path, Cap.TALKING_HEAD, {"imagem": _imagem(tmp_path, clipe_sintetico),
                                                   "audio": _wav(tmp_path / "in" / "g.wav", 2.0)}))
    assert api.pods == {} and len(api.apagados) == 1
    assert erro.value.custo_parcial_usd and "não paga essas partes outra vez" in str(erro.value)


def test_instalacao_que_falha_para_e_apaga(tmp_path, clipe_sintetico):
    prov, api = _provedor(RunPodPlacaFalaI2V, tmp_path, falhar={"fala_setup"})
    with pytest.raises(ErroPlaca, match="instalação do InfiniteTalk falhou"):
        prov.run(_ctx(tmp_path, Cap.TALKING_HEAD, {"imagem": _imagem(tmp_path, clipe_sintetico),
                                                   "audio": _wav(tmp_path / "in" / "g.wav", 2.0)}))
    assert api.pods == {} and "falas" not in api.estados


# ---------------------------------------------------------------- fala nova DENTRO da modelar


def _ctx_modelar(tmp_path: Path, clipe: Path, qualidade: str = "padrao", **inputs_extra) -> RunContext:
    guia = ffmpeg.cut(clipe, tmp_path / "in" / "guia.mp4", start=0.0, end=2.0)
    imagem = ffmpeg.frame_at(clipe, tmp_path / "in" / "base.png", t=0.5)
    return RunContext(
        capability=Cap.ANIMATE_BASE,
        params={"qualidade": qualidade, "tomadas": [{"chave": "t000", "duracao": 2.0}], "fps_saida": 30,
                "largura_saida": 360, "altura_saida": 640, "fala_nova": "gravacao", "teto_placa_usd": 1.5},
        inputs={"guias": [guia], "imagens": [imagem], **inputs_extra},
        workdir=tmp_path / "trabalho" / "att_mod01", entry={"custo": {"usd_por_hora_referencia": 1.39}},
    )  # fmt: skip


def test_modelar_com_fala_nova_na_mesma_sessao(tmp_path, clipe_sintetico):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio)
    nao_mede = lambda video, imagem: {"medido": False, "motivo": "teste"}  # noqa: E731
    prov = RunPodPlacaWan(api=api, relogio=relogio, dormir=relogio.dormir, medidor=nao_mede,
                          medidor_boca=boca.nao_mede("teste"))  # fmt: skip
    ctx = _ctx_modelar(tmp_path, clipe_sintetico, audio_novo=_wav(tmp_path / "in" / "nova.wav", 2.5))
    est = prov.estimativa(ctx)
    assert est.placa == custo.PLACA_FALA and any("fala nova" in i["o_que"] for i in est.itens)
    assert not any("Seed-VC" in i["o_que"] for i in est.itens)  # a voz do original não é trocada
    r = prov.run(ctx)
    assert len(api.pedidos) == 1 and api.pods == {}  # UMA máquina para animar e dublar
    assert api.pedidos[0]["placa"] == "NVIDIA A40" and api.pedidos[0]["disco_gb"] >= 140
    assert "SOZINHO=0" in api.estados["setup_fala"][0] and "VOZ=0" in api.estados["setup"]
    assert len(api.estados["geracoes"]) == 1 and api.estados["falas"][0]["--modo"] == "v2v"
    assert "video_fala" in r.outputs and "video_t000" in r.outputs
    final = ffmpeg.probe(r.outputs["video_fala"])
    assert final.duration == pytest.approx(2.8, abs=0.15) and final.has_audio
    rel = json.loads(r.outputs["relatorio"].read_text(encoding="utf-8"))
    assert rel["fala_nova"]["modo"] == "v2v" and rel["fala_nova_sobre"] == ["t000_1"]
    assert any(a.startswith("fala nova:") for a in rel["avisos"])
    # de novo: tudo no cache, nenhuma placa
    ctx2 = _ctx_modelar(tmp_path, clipe_sintetico, audio_novo=tmp_path / "in" / "nova.wav")
    ctx2.workdir = tmp_path / "trabalho" / "att_mod02"
    prov.run(ctx2)
    assert len(api.pedidos) == 1


def test_modelar_fala_que_falha_guarda_a_animacao(tmp_path, clipe_sintetico):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio, falhar={"fala"})
    nao_mede = lambda video, imagem: {"medido": False, "motivo": "teste"}  # noqa: E731
    prov = RunPodPlacaWan(api=api, relogio=relogio, dormir=relogio.dormir, medidor=nao_mede,
                          medidor_boca=boca.nao_mede("teste"))  # fmt: skip
    audio = _wav(tmp_path / "in" / "nova.wav", 2.0)
    with pytest.raises(ErroPlaca, match="falta a fala nova"):
        prov.run(_ctx_modelar(tmp_path, clipe_sintetico, "rascunho", audio_novo=audio))
    api.falhar.discard("fala")
    ctx = _ctx_modelar(tmp_path, clipe_sintetico, "rascunho", audio_novo=audio)
    ctx.workdir = tmp_path / "trabalho" / "att_mod02"
    r = prov.run(ctx)
    assert len(api.estados["geracoes"]) == 1  # a animação não foi paga de novo
    assert "SOZINHO=1" in api.estados["setup_fala"][-1]  # só a fala: sem o Wan-Animate
    assert "video_fala" in r.outputs


def test_conferencia_sem_zero_vira_erro_com_aviso_e_pior_caso(tmp_path, clipe_sintetico):
    prov, api = _provedor(RunPodPlacaFalaI2V, tmp_path, falhar={"volumes"})
    with pytest.raises(ErroPlaca, match="volume") as erro:
        prov.run(_ctx(tmp_path, Cap.TALKING_HEAD, {"imagem": _imagem(tmp_path, clipe_sintetico),
                                                   "audio": _wav(tmp_path / "in" / "g.wav", 2.0)}))
    assert api.pods == {} and erro.value.custo_parcial_usd and erro.value.custo_parcial_usd > 0
    assert "não deu zero" in erro.value.base_custo_parcial["aviso"]

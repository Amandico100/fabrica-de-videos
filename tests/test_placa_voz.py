# ruff: noqa: E501
"""Voz na placa (rodada 4): troca de voz de 44 kHz, conferência grátis do alvo, narração pela voz
aberta (VoxCPM2) em lote e voz do personagem criada pela fábrica. Tudo contra o RunPod de
mentira: sem rede e sem gasto."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import select

from fabrica import catalog, engine, services
from fabrica.db import Character, Evidence, Job, Status, session_scope
from fabrica.media import audio as audio_mod
from fabrica.media import boca, ffmpeg, limpeza_voz
from fabrica.placa import PASTA_MAQUINA, fluxo, narracao
from fabrica.placa import voz as placa_voz
from fabrica.placa.falso import ApiFalsa, RelogioFalso
from fabrica.placa.sessao import ErroPlaca, Sessao
from fabrica.providers.base import Cap, NotCharged, RunContext
from fabrica.providers.runpod_placa import RunPodPlacaWan
from fabrica.providers.runpod_placa_voz import RunPodPlacaVoxCPM2, SimuladoPlacaVoz

# ---------------------------------------------------------------- áudios de teste


def _ruido(destino: Path, segundos: float = 12.0, *, corte_hz: int | None = None) -> Path:
    """Ruído rosa (banda larga, como fala limpa); com `corte_hz`, abafado como telefone."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    filtro = ["-af", f"lowpass=f={corte_hz},lowpass=f={corte_hz},lowpass=f={corte_hz}"] if corte_hz else []
    ffmpeg._ffmpeg("-f", "lavfi", "-t", f"{segundos}", "-i", "anoisesrc=color=pink:sample_rate=44100:amplitude=0.3",
                   *filtro, "-ac", "1", str(destino))  # fmt: skip
    return destino


def _tom(destino: Path, segundos: float = 12.0, freq: int = 330) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg._ffmpeg("-f", "lavfi", "-t", f"{segundos}", "-i", f"sine=frequency={freq}:sample_rate=44100", str(destino))
    return destino


# ---------------------------------------------------------------- 1. troca de voz que passou


def test_troca_de_voz_usa_a_receita_que_passou_na_prova_22():
    sh = (PASTA_MAQUINA / "voz.sh").read_text(encoding="utf-8")
    for arg in ("--diffusion-steps 50", "--inference-cfg-rate 0.5", "--f0-condition True",
                "--auto-f0-adjust True", "--semi-tone-shift 0", "--length-adjust 1.0", "--fp16 True"):  # fmt: skip
        assert arg in sh, arg
    assert "--diffusion-steps 30" not in sh and "0.7" not in sh
    assert "44 kHz" in fluxo.VERSAO_VOZ and "50 passos" in fluxo.VERSAO_VOZ  # a voz rouca antiga não é reaproveitada


# ---------------------------------------------------------------- 2. conferência grátis do alvo


def test_alvo_abafado_e_curto_vira_aviso_sem_bloquear(tmp_path):
    limpo = limpeza_voz.conferir_alvo(_ruido(tmp_path / "limpo.wav"))
    assert limpo["aviso"] is None and not limpo["abafada"] and not limpo["curta"]
    assert limpo["medidas"]["banda_995_hz"] > 7000 and limpo["medidas"]["cpps_db"] is not None
    abafado = limpeza_voz.conferir_alvo(_ruido(tmp_path / "tel.wav", corte_hz=1800))
    assert abafado["abafada"] and "abafada, como áudio de telefone" in abafado["aviso"]
    assert "voz criada pela fábrica" in abafado["aviso"]
    curto = limpeza_voz.conferir_alvo(_ruido(tmp_path / "curto.wav", 4.0))
    assert curto["curta"] and not curto["abafada"] and "10 a 30 s" in curto["aviso"]
    quebrado = limpeza_voz.conferir_alvo(tmp_path / "nao_existe.wav")
    assert quebrado["aviso"] is None and not quebrado["medidas"]["medido"]


def test_escolhe_a_tomada_mais_limpa_preferindo_banda_larga():
    medidas = {"a": {"medido": True, "cpps_db": 9.0, "banda_995_hz": 4900},
               "b": {"medido": True, "cpps_db": 8.0, "banda_995_hz": 7300},
               "c": {"medido": True, "cpps_db": 8.5, "banda_995_hz": 7100}}  # fmt: skip
    assert limpeza_voz.escolher_mais_limpa(medidas) == "c"  # 'a' tem mais CPPS mas é estreita
    assert limpeza_voz.escolher_mais_limpa({"a": medidas["a"]}) == "a"
    assert limpeza_voz.escolher_mais_limpa({"x": {"medido": False}, "y": {"medido": False}}) == "x"


def _personagem(nome: str = "Lia") -> tuple[str, str]:
    with session_scope() as session:
        project = services.create_project(session, f"Voz {nome}")
        ch = Character(project_id=project.id, name=nome, bible={})
        session.add(ch)
        session.flush()
        return project.id, ch.id


def test_amostra_abafada_guarda_com_aviso_na_ficha_e_na_estimativa(tmp_path, clipe_sintetico):
    from fastapi.testclient import TestClient

    from fabrica.api import app

    _pid, chr_id = _personagem()
    cliente = TestClient(app)
    with _ruido(tmp_path / "tel.wav", corte_hz=1800).open("rb") as f:
        r = cliente.post(f"/api/personagens/{chr_id}/voz", files={"audio": ("tel.wav", f, "audio/wav")})
    assert r.status_code == 200, r.text  # não bloqueia
    assert "abafada" in r.json()["aviso"] and r.json()["qualidade"]["abafada"]
    ver = cliente.get(f"/api/personagens/{chr_id}/voz").json()
    assert ver["tem_amostra"] and "abafada" in ver["aviso"] and ver["origem"] == "enviada"
    with session_scope() as session:
        assert "abafada" in placa_voz.aviso_da_amostra(session, chr_id)
        src = services.import_source(session, session.get(Character, chr_id).project, clipe_sintetico, rights="proprio")
        sid = src.id
    est = cliente.post("/api/placa/estimar", json={"fonte_id": sid, "personagem_id": chr_id}).json()
    assert "abafada" in est["aviso_voz"]
    # uma amostra limpa troca a anterior, que fica como finalista para voltar
    with _ruido(tmp_path / "limpo.wav").open("rb") as f:
        r2 = cliente.post(f"/api/personagens/{chr_id}/voz", files={"audio": ("limpo.wav", f, "audio/wav")}).json()
    assert r2["aviso"] is None
    ver = cliente.get(f"/api/personagens/{chr_id}/voz").json()
    assert ver["aviso"] is None and [f["nome"] for f in ver["finalistas"]] == ["anterior"]


def _ctx_modelar(tmp_path: Path, clipe: Path, alvo: Path) -> RunContext:
    guia = ffmpeg.cut(clipe, tmp_path / "in" / "guia.mp4", start=0.0, end=2.0)
    imagem = ffmpeg.frame_at(clipe, tmp_path / "in" / "base.png", t=0.5)
    return RunContext(
        capability=Cap.ANIMATE_BASE,
        params={"qualidade": "padrao", "tomadas": [{"chave": "t000", "duracao": 2.0}],
                "fps_saida": 30, "largura_saida": 360, "altura_saida": 640},
        inputs={"guias": [guia], "imagens": [imagem], "voz_alvo": alvo},
        workdir=tmp_path / "trabalho" / "att_vozabaf", entry={"custo": {"usd_por_hora_referencia": 1.39}},
    )  # fmt: skip


def test_modelar_com_alvo_abafado_avisa_no_trabalho(tmp_path, clipe_sintetico):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio)
    prov = RunPodPlacaWan(api=api, relogio=relogio, dormir=relogio.dormir,
                          medidor=lambda v, i: {"medido": False, "motivo": "teste"},
                          medidor_boca=boca.nao_mede("teste"))  # fmt: skip
    r = prov.run(_ctx_modelar(tmp_path, clipe_sintetico, _ruido(tmp_path / "tel.wav", corte_hz=1800)))
    assert any("abafada" in a for a in r.cost_basis["avisos"])  # entrega, com o aviso
    rel = json.loads(r.outputs["relatorio"].read_text(encoding="utf-8"))
    assert rel["voz_alvo"]["abafada"] and "voz convertida" in rel["tomadas"]["t000"]["montagem"]["som"]


# ---------------------------------------------------------------- 3 e 5. narração em lote


def _abrir(api: ApiFalsa, relogio: RelogioFalso, teto: float = 1.0):
    def abrir(_previsto: float) -> Sessao:
        return Sessao(api, narracao.limites(teto, "fabrica-voz-teste"), relogio=relogio, dormir=relogio.dormir)

    return abrir


def test_lote_de_falas_numa_sessao_so_e_cache_na_segunda_vez(tmp_path):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio)
    ref = _ruido(tmp_path / "ref.wav")
    fixa = narracao.Voz(referencia=ref, referencia_texto="Oi, tudo bem?")
    texto_longo = " ".join(["Esta é uma frase de teste para a narração em lote."] * 8)
    falas = [narracao.Fala("v1", "Olá! Este é o primeiro vídeo.", fixa),
             narracao.Fala("v2", texto_longo, fixa),
             narracao.Fala("v3", "Voz pela descrição.", narracao.Voz(descricao="homem de 40 anos, voz grave"))]  # fmt: skip
    r = narracao.narrar_varios(falas, pasta=tmp_path / "p", cache=tmp_path / "cache", abrir_sessao=_abrir(api, relogio))
    assert len(api.pedidos) == 1 and api.pods == {}  # uma máquina para o lote inteiro, apagada
    assert api.pedidos[0]["placa"] == "NVIDIA A40"  # a mais barata da lista da voz
    fila = api.estados["tts_filas"][0]["itens"]
    assert [i["modo"] for i in fila] == ["clone", "clone", "desenho"]
    assert fila[0]["ref"] == fila[1]["ref"] and fila[0]["ref_texto"] == "Oi, tudo bem?"  # referência enviada uma vez
    assert fila[0]["cfg"] == 2.0 and fila[0]["passos"] == 10  # parâmetros da prova 22
    assert len(fila[1]["pedacos"]) >= 2 and all(len(p) <= narracao.PEDACO_MAX for p in fila[1]["pedacos"])
    assert fila[2]["descricao"] == "homem de 40 anos, voz grave"
    for nome in ("v1", "v2", "v3"):
        assert audio_mod.duracao(r.audios[nome]) > 0.5
    assert r.pedacos["v2"][1]["inicio"] > r.pedacos["v2"][0]["fim"]  # frases medidas, com respiro
    # de novo: tudo do cache, nenhuma placa
    api2 = ApiFalsa(tmp_path / "runpod2", relogio=relogio)
    r2 = narracao.narrar_varios(falas, pasta=tmp_path / "p2", cache=tmp_path / "cache", abrir_sessao=_abrir(api2, relogio))
    assert api2.pedidos == [] and r2.relatorio["reaproveitado_do_cache"] == 3 and r2.sessao is None


def test_fala_que_falha_nao_paga_de_novo_as_outras(tmp_path):
    relogio = RelogioFalso()
    voz = narracao.Voz(descricao="mulher de 30 anos")
    falas = [narracao.Fala(f"v{i}", f"Texto número {i}.", voz) for i in range(1, 4)]
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio, falhar={"tts:2"})
    with pytest.raises(ErroPlaca, match="falas v2.*tentar de novo não paga"):
        narracao.narrar_varios(falas, pasta=tmp_path / "p", cache=tmp_path / "c", abrir_sessao=_abrir(api, relogio))
    assert api.pods == {}  # apagada mesmo com falha
    api2 = ApiFalsa(tmp_path / "runpod2", relogio=relogio)
    narracao.narrar_varios(falas, pasta=tmp_path / "p2", cache=tmp_path / "c", abrir_sessao=_abrir(api2, relogio))
    assert len(api2.estados["tts_filas"][0]["itens"]) == 1  # só a que faltou


def test_ambiente_da_voz_que_nao_instala_vira_erro_claro_e_apaga(tmp_path):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio, falhar={"tts_ambiente"})
    falas = [narracao.Fala("v1", "Oi.", narracao.Voz(descricao="voz calma"))]
    with pytest.raises(ErroPlaca, match="não instalou na placa"):
        narracao.narrar_varios(falas, pasta=tmp_path / "p", cache=tmp_path / "c", abrir_sessao=_abrir(api, relogio))
    assert api.pods == {} and api.apagados


def test_fila_que_para_no_meio_nao_espera_para_sempre(tmp_path):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio, falhar={"tts_para"})
    falas = [narracao.Fala(f"v{i}", f"Texto {i}.", narracao.Voz(descricao="voz")) for i in range(1, 3)]
    with pytest.raises(ErroPlaca, match="v2"):
        narracao.narrar_varios(falas, pasta=tmp_path / "p", cache=tmp_path / "c", abrir_sessao=_abrir(api, relogio, teto=0.3))
    assert api.pods == {}


def test_estimativa_mostra_o_fixo_e_que_lote_compensa():
    sozinha = narracao.estimar(30)
    lote = narracao.estimar(30 * 20, falas=20)
    assert lote["brl_por_minuto_de_fala"] < sozinha["brl_por_minuto_de_fala"] / 5
    assert "Compensa juntar várias narrações" in sozinha["texto"]
    assert {i["marca"] for i in sozinha["itens"]} <= {"📊 medido", "🧮 calculado", "💭 estimado"}
    assert sozinha["teto_usd"] >= sozinha["previsto_usd"]
    assert 0.06 < sozinha["fixo_por_sessao_usd"] < 0.10  # ~8 min de A40 a US$ 0,59/h
    assert sozinha["usd_por_minuto_de_fala_a_mais"] == pytest.approx(0.00694, abs=1e-4)  # prova 22


# ---------------------------------------------------------------- 3. provedor audio.speech


def _ctx_fala(tmp_path: Path, **params) -> RunContext:
    inputs = {}
    if params.pop("com_referencia", False):
        inputs["voz_referencia"] = _ruido(tmp_path / "in" / "ref.wav")
    return RunContext(capability=Cap.SPEECH, params={"texto": "Olá! Tudo bem? Hoje eu vou te mostrar uma coisa.", **params},
                      inputs=inputs, workdir=tmp_path / "trabalho" / "att_fala01",
                      entry={"custo": {"usd_por_hora_referencia": 0.59}})  # fmt: skip


def test_provedor_simulado_fala_com_tempos_estimados_e_rotulo(tmp_path):
    r = SimuladoPlacaVoz().run(_ctx_fala(tmp_path, com_referencia=True, voz_referencia_texto="Oi."))
    assert r.evidence == Evidence.SIMULATED and r.cost_usd == 0 and r.cost_basis["ficticio"]
    t = json.loads(r.outputs["transcricao"].read_text(encoding="utf-8"))
    assert t["tempos"] == "estimados" and t["idioma"] == "pt" and "medidos na geração" in t["fonte_dos_tempos"]
    palavras = [p for s in t["segmentos"] for p in s["palavras"]]
    assert [p["palavra"] for p in palavras][:2] == ["Olá!", "Tudo"]
    assert audio_mod.duracao(r.outputs["audio"]) > 0.5


def test_provedor_sem_voz_recusa_sem_cobrar(tmp_path):
    with pytest.raises(NotCharged, match="diga qual voz"):
        SimuladoPlacaVoz().run(_ctx_fala(tmp_path))
    with pytest.raises(NotCharged, match="não há texto"):
        SimuladoPlacaVoz().run(_ctx_fala(tmp_path, texto="", descricao_voz="voz calma"))


def test_provedor_pago_reserva_o_teto_e_grava_o_custo_da_sessao(tmp_path):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio)
    prov = RunPodPlacaVoxCPM2(api=api, relogio=relogio, dormir=relogio.dormir)
    ctx = _ctx_fala(tmp_path, descricao_voz="homem de 40 anos")
    reserva, base = prov.estimate_cost(ctx)
    assert reserva == base["previsto"]["teto_usd"] and "Compensa" in base["texto"]
    r = prov.run(ctx)
    assert r.evidence == Evidence.GENERATIVE and r.cost_usd > 0 and r.cost_basis["custo_medido"]
    assert r.cost_basis["estimativa_antes"]["previsto_usd"] > 0 and r.cost_basis["tempos"] == "estimados"
    assert r.cost_usd <= reserva and api.pods == {}
    assert prov.metered and prov.externo
    assert prov.entradas_do_custo(RunContext(Cap.SPEECH, {}, {}, tmp_path)) == ("transcricao",)


def test_catalogo_voz_aberta_e_candidata_nao_campea():
    entradas = {e.id: e for e in catalog.load()}
    assert entradas["runpod-placa-voxcpm2"].state == "candidato"
    assert entradas["runpod-placa-voxcpm2"].capability == Cap.SPEECH
    assert "lote" in entradas["runpod-placa-voxcpm2"].raw["observacao"]
    assert entradas["runpod-placa-voxcpm2-desenho"].capability == Cap.VOICE_DESIGN
    assert entradas["simulado-placa-voz"].state == "bancada"


# ---------------------------------------------------------------- 4. voz do personagem criada pela fábrica


def test_desenhar_voz_mede_cada_tomada_e_fixa_a_mais_limpa(tmp_path):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio)
    notas = {"tomada_1": 7.0, "tomada_2": 9.5, "tomada_3": 8.0}
    medir = lambda p: {"medido": True, "cpps_db": notas[p.stem], "banda_995_hz": 8000, "duracao_s": 17.0}  # noqa: E731
    r = narracao.desenhar_voz("voz feminina clara", pasta=tmp_path / "p", cache=tmp_path / "c",
                              abrir_sessao=_abrir(api, relogio), medir=medir)  # fmt: skip
    assert r.melhor == "tomada_2" and set(r.tomadas) == set(notas)
    fila = api.estados["tts_filas"][0]["itens"]
    assert [i["semente"] for i in fila] == [101, 102, 103]  # como vox_ref da prova 22 (100 + k)
    assert all(i["modo"] == "desenho" and i["pedacos"] == [narracao.TEXTO_REFERENCIA] for i in fila)
    with pytest.raises(ValueError, match="de 1 a 5"):
        narracao.falas_do_desenho("voz", tomadas=9)


def test_criar_voz_pelo_motor_guarda_a_melhor_e_as_finalistas(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from fabrica import api as api_mod

    _pid, chr_id = _personagem("Rafa")
    cliente = TestClient(api_mod.app)
    so = cliente.post(f"/api/personagens/{chr_id}/voz/criar",
                      json={"descricao": "homem de 40 anos, voz grave", "so_estimar": True}).json()
    assert so["criado"] is False and so["estimativa"]["falas"] == 3 and so["estimativa"]["previsto_usd"] > 0
    with session_scope() as session:
        assert session.get(Character, chr_id).bible.get("voz") is None  # estimar não cria nada
    ruim = cliente.post(f"/api/personagens/{chr_id}/voz/criar", json={"descricao": " "})
    assert ruim.status_code == 400 and "descreva a voz" in ruim.json()["detail"]
    monkeypatch.setattr(api_mod.runner, "submit", lambda job_id: engine.run_job(job_id))
    r = cliente.post(f"/api/personagens/{chr_id}/voz/criar",
                     json={"descricao": "homem de 40 anos, voz grave", "provedor": "simulado-placa-voz"})
    assert r.status_code == 200, r.text
    ver = cliente.get(f"/api/personagens/{chr_id}/voz").json()
    assert ver["tem_amostra"] and ver["criacao"]["estado"] == "pronta"
    assert ver["evidencia"] == Evidence.SIMULATED and "SIMULADO" in ver["criacao"]["aviso"]
    assert len(ver["finalistas"]) == 3 and sum(f["atual"] for f in ver["finalistas"]) == 1
    assert ver["tem_transcricao_da_referencia"]
    with session_scope() as session:
        ref = placa_voz.referencia_para_narrar(session, chr_id)
        assert ref["artifact"] == ver["amostra"] and ref["referencia_texto"] == narracao.TEXTO_REFERENCIA
        assert placa_voz.amostra_do_personagem(session, chr_id) == ver["amostra"]  # a modelar usa esta
    outra = next(f["amostra"] for f in ver["finalistas"] if not f["atual"])
    trocada = cliente.post(f"/api/personagens/{chr_id}/voz/escolher", json={"amostra": outra}).json()
    assert trocada["amostra"] == outra
    nao = cliente.post(f"/api/personagens/{chr_id}/voz/escolher", json={"amostra": "art_qualquer"})
    assert nao.status_code == 400 and "finalistas" in nao.json()["detail"]


def test_criar_voz_falha_fica_escrita_na_ficha(tmp_path, monkeypatch):
    from fabrica.providers import get_provider

    _pid, chr_id = _personagem("Bia")
    monkeypatch.setattr(get_provider("simulado-placa-voz"), "falhar", {"tts_ambiente"})
    with session_scope() as session:
        job = placa_voz.criar_trabalho(session, session.get(Character, chr_id), descricao="voz calma",
                                       tomadas=2, provedor="simulado-placa-voz")  # fmt: skip
        job_id = job.id
    engine.run_job(job_id)
    with session_scope() as session:
        r = placa_voz.estado(session, session.get(Character, chr_id))
        assert not r["tem_amostra"] and r["criacao"]["estado"] == "falhou"
        assert "não instalou" in r["criacao"]["erro"]
        assert session.get(Job, job_id).status == Status.FAILED


def test_linha_de_comando_voz_criar_so_estimar(tmp_path):
    from typer.testing import CliRunner

    from fabrica.cli import app

    _pid, chr_id = _personagem("Caio")
    saida = CliRunner().invoke(app, ["placa", "voz-criar", chr_id, "--descricao", "voz grave", "--so-estimar"])
    assert saida.exit_code == 0, saida.output
    assert "Voz aberta na placa" in saida.output and "📊" in saida.output
    with session_scope() as session:
        assert session.get(Character, chr_id).bible.get("voz") is None


def test_narrar_personagem_em_lote_numa_tarefa_com_a_voz_da_ficha(tmp_path):
    """Voz criada (simulada) → vários textos falados numa sessão só, pela linha de comando."""
    from typer.testing import CliRunner

    from fabrica.cli import app

    _pid, chr_id = _personagem("Duda")
    sem_voz = CliRunner().invoke(app, ["placa", "narrar", chr_id, "--texto", "Oi.", "--provedor", "simulado-placa-voz"])
    assert sem_voz.exit_code != 0 and "ainda não tem voz" in sem_voz.output
    with session_scope() as session:
        job = placa_voz.criar_trabalho(session, session.get(Character, chr_id), descricao="voz calma",
                                       tomadas=2, provedor="simulado-placa-voz")  # fmt: skip
        job_id = job.id
    engine.run_job(job_id)
    with session_scope() as session:
        amostra = placa_voz.estado(session, session.get(Character, chr_id))["amostra"]
    est = CliRunner().invoke(app, ["placa", "narrar", chr_id, "--texto", "Primeiro.", "--texto", "Segundo.", "--so-estimar"])
    assert est.exit_code == 0, est.output
    assert "com a voz fixa do personagem" in est.output
    saida = CliRunner().invoke(app, ["placa", "narrar", chr_id, "--texto", "Primeiro vídeo.", "--texto",
                                     "Segundo vídeo, um pouco maior.", "--provedor", "simulado-placa-voz"])  # fmt: skip
    assert saida.exit_code == 0, saida.output
    with session_scope() as session:
        job = session.scalars(select(Job).where(Job.recipe == placa_voz.RECEITA_NARRAR)).one()
        tarefa = job.tasks[0]
        assert tarefa.inputs["voz_referencia"] == {"artifact": amostra}
        assert tarefa.params["voz_referencia_texto"] == narracao.TEXTO_REFERENCIA  # clonagem completa
        saidas = tarefa.last_good_attempt.outputs
        assert set(saidas) == {"audio_1", "transcricao_1", "audio_2", "transcricao_2"}
        assert tarefa.last_good_attempt.evidence == Evidence.SIMULATED


# ---------------------------------------------------------------- fala para fala (o caminho aprovado)

from fabrica.placa import fala_para_fala as fpf  # noqa: E402
from fabrica.providers.runpod_placa_voz import RunPodPlacaSeedVCFala, SimuladoPlacaSeedVCFala  # noqa: E402


def _gravacao(destino: Path, segundos: float = 6.0, *, fundo: float = 0.0, corte_hz: int | None = None) -> Path:
    """Fala de mentira: ruído rosa ligado e desligado (sílabas e pausas), com ruído de fundo opcional."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    filtros = ["volume='if(lt(mod(t,0.5),0.3),1,0.001)':eval=frame"]
    if corte_hz:
        filtros += [f"lowpass=f={corte_hz}"] * 3
    entradas = ["-f", "lavfi", "-t", f"{segundos}", "-i", "anoisesrc=color=pink:sample_rate=44100:amplitude=0.4"]
    if fundo:
        entradas += ["-f", "lavfi", "-t", f"{segundos}", "-i", f"anoisesrc=color=white:sample_rate=44100:amplitude={fundo}"]
        cadeia = f"[0:a]{','.join(filtros)}[v];[v][1:a]amix=inputs=2:normalize=0[a]"
    else:
        cadeia = f"[0:a]{','.join(filtros)}[a]"
    ffmpeg._ffmpeg(*entradas, "-filter_complex", cadeia, "-map", "[a]", "-ac", "1", str(destino))
    return destino


def test_conferencia_da_gravacao_abafada_ruidosa_curta(tmp_path):
    boa = limpeza_voz.conferir_gravacao(_gravacao(tmp_path / "boa.wav"))
    assert boa["aviso"] is None, boa
    ruido = limpeza_voz.conferir_gravacao(_gravacao(tmp_path / "ruido.wav", fundo=0.05))
    assert ruido["ruidosa"] and "ruído de fundo" in ruido["aviso"] and "lugar silencioso" in ruido["aviso"]
    abaf = limpeza_voz.conferir_gravacao(_gravacao(tmp_path / "abaf.wav", corte_hz=1500))
    assert abaf["abafada"] and "palmo" in abaf["aviso"]
    curta = limpeza_voz.conferir_gravacao(_gravacao(tmp_path / "curta.wav", 1.0))
    assert curta["curta"]


def test_lote_de_gravacoes_numa_sessao_mesma_duracao_e_cache(tmp_path):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio)
    alvo_a, alvo_b = _ruido(tmp_path / "a.wav"), _ruido(tmp_path / "b.wav", 11.0)
    itens = [fpf.Conversao("g1", _gravacao(tmp_path / "g1.wav", 4.0), alvo_a),
             fpf.Conversao("g2", _gravacao(tmp_path / "g2.wav", 3.0), alvo_a),
             fpf.Conversao("g3", _gravacao(tmp_path / "g3.wav", 5.0), alvo_b)]  # fmt: skip

    def abrir(_p):
        return Sessao(api, narracao.limites(1.0, "fabrica-vc-teste"), relogio=relogio, dormir=relogio.dormir)

    r = fpf.converter_varios(itens, pasta=tmp_path / "p", cache=tmp_path / "c", abrir_sessao=abrir)
    assert len(api.pedidos) == 1 and api.pods == {} and len(api.estados["vc_setup"]) == 1
    assert not any("ComfyUI" in c or "setup.sh >" in c and "vc_setup" not in c for c in api.estados["comandos"])
    vozes = [c for c in api.estados["comandos"] if "voz.sh in/alvo_" in c]
    assert len(vozes) == 2  # uma rodada por voz-alvo, na mesma máquina
    for c in itens:
        assert r.relatorio["conversoes"][c.nome]["diferenca_ms"] <= 20  # duração idêntica (critério da prova 22)
    api2 = ApiFalsa(tmp_path / "runpod2", relogio=relogio)
    r2 = fpf.converter_varios(itens, pasta=tmp_path / "p2", cache=tmp_path / "c",
                              abrir_sessao=lambda _p: Sessao(api2, narracao.limites(1.0, "fabrica-vc-t2"), relogio=relogio, dormir=relogio.dormir))  # fmt: skip
    assert api2.pedidos == [] and r2.relatorio["reaproveitado_do_cache"] == 3


def _ctx_conv(tmp_path: Path, gravacao: Path, nome: str = "att_conv01", com_transcricao: bool = True) -> RunContext:
    inputs: dict = {"gravacao": gravacao, "voz_alvo": _ruido(tmp_path / "in" / "alvo.wav")}
    if com_transcricao:
        t = tmp_path / "in" / "transcricao.json"
        t.write_text(json.dumps({"idioma": "pt", "duracao": 4.0, "texto": "Oi gente.", "segmentos": [
            {"inicio": 0.1, "fim": 0.9, "texto": "Oi gente.", "palavras": [
                {"inicio": 0.1, "fim": 0.4, "palavra": "Oi"}, {"inicio": 0.5, "fim": 0.9, "palavra": "gente."}]}]}), "utf-8")
        inputs["transcricao"] = t
    return RunContext(capability=Cap.VOICE_CONVERT, params={}, inputs=inputs, workdir=tmp_path / "trabalho" / nome,
                      entry={"custo": {"usd_por_hora_referencia": 0.59}})  # fmt: skip


def test_provedor_converte_e_repassa_os_tempos_medidos_da_gravacao(tmp_path):
    r = SimuladoPlacaSeedVCFala().run(_ctx_conv(tmp_path, _gravacao(tmp_path / "g.wav", 4.0)))
    assert r.evidence == Evidence.SIMULATED
    t = json.loads(r.outputs["transcricao"].read_text(encoding="utf-8"))
    assert t["tempos"] == "medidos" and "mantém a duração" in t["fonte_dos_tempos"]
    assert t["segmentos"][0]["palavras"][1]["palavra"] == "gente."
    assert abs(audio_mod.duracao(r.outputs["audio"]) - 4.0) < 0.05
    assert "avisos" not in r.cost_basis


def test_provedor_pago_avisa_gravacao_ruidosa_antes_e_depois(tmp_path):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio)
    prov = RunPodPlacaSeedVCFala(api=api, relogio=relogio, dormir=relogio.dormir)
    ctx = _ctx_conv(tmp_path, _gravacao(tmp_path / "g.wav", 4.0, fundo=0.05))
    reserva, base = prov.estimate_cost(ctx)
    assert reserva == base["previsto"]["teto_usd"] and any("ruído de fundo" in a for a in base["avisos"])
    r = prov.run(ctx)
    assert r.cost_usd > 0 and r.cost_basis["custo_medido"] and any("ruído" in a for a in r.cost_basis["avisos"])
    assert api.pods == {} and prov.metered and prov.externo
    with pytest.raises(NotCharged, match="falta a gravação"):
        prov.run(RunContext(Cap.VOICE_CONVERT, {}, {"voz_alvo": tmp_path / "in" / "alvo.wav"}, tmp_path / "w"))


def test_estimativa_da_troca_de_voz():
    e = fpf.estimar(10)
    assert 0.05 < e["previsto_usd"] < 0.10 and e["teto_usd"] > e["previsto_usd"]
    assert e["usd_por_minuto_de_fala_a_mais"] == pytest.approx(2.61 * 0.59 / 60, abs=1e-3)
    assert fpf.estimar(600, 20)["brl_por_minuto_de_fala"] < e["brl_por_minuto_de_fala"] / 5


def test_catalogo_troca_de_voz_aprovada_e_voz_de_texto_reprovada():
    entradas = {e.id: e for e in catalog.load()}
    assert catalog.choose(Cap.VOICE_CONVERT).id == "runpod-placa-seedvc-fala"
    assert entradas["texto-e-troca-de-voz"].state == "candidato"
    assert "REPROVADA PELO OUVIDO DO DONO" in entradas["runpod-placa-voxcpm2"].raw["observacao"]
    assert entradas["runpod-placa-voxcpm2"].state == "candidato"


def test_receita_da_gravacao_pelo_motor_e_pela_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from fabrica import api as api_mod
    from fabrica.providers import whisper_local

    _pid, chr_id = _personagem("Gil")
    cliente = TestClient(api_mod.app)
    grav = _gravacao(tmp_path / "fala.wav", 4.0, fundo=0.05)
    with grav.open("rb") as f:
        sem = cliente.post(f"/api/personagens/{chr_id}/voz/converter", files={"audio": ("fala.wav", f, "audio/wav")},
                           data={"so_estimar": "true"})  # fmt: skip
    assert sem.status_code == 400 and "voz-alvo" in sem.json()["detail"]
    with _ruido(tmp_path / "alvo.wav").open("rb") as f:
        assert cliente.post(f"/api/personagens/{chr_id}/voz", files={"audio": ("a.wav", f, "audio/wav")}).status_code == 200
    with grav.open("rb") as f:
        est = cliente.post(f"/api/personagens/{chr_id}/voz/converter", files={"audio": ("fala.wav", f, "audio/wav")},
                           data={"so_estimar": "true"}).json()  # fmt: skip
    assert est["criado"] is False and any("ruído" in a for a in est["avisos"]) and "TIMBRE-ALVO" in est["como_funciona"]
    assert est["estimativa"]["previsto_usd"] > 0
    falso = {"idioma": "pt", "segmentos": [{"inicio": 0.0, "fim": 1.0, "texto": "Oi.", "palavras": [{"inicio": 0.0, "fim": 1.0, "palavra": "Oi."}]}]}
    monkeypatch.setattr(whisper_local, "_transcrever", lambda *a, **k: falso)  # sem baixar modelo no teste
    monkeypatch.setattr(api_mod.runner, "submit", lambda job_id: engine.run_job(job_id))
    with grav.open("rb") as f:
        r = cliente.post(f"/api/personagens/{chr_id}/voz/converter", files={"audio": ("fala.wav", f, "audio/wav")},
                         data={"provedor": "simulado-placa-seedvc-fala"}).json()  # fmt: skip
    with session_scope() as session:
        job = session.get(Job, r["trabalho"])
        tarefas = {t.key: t for t in job.tasks}
        assert job.status == Status.DONE, job.error
        assert tarefas["voz/converter"].depends_on == ["voz/transcrever"]
        saidas = tarefas["voz/converter"].last_good_attempt.outputs
        assert set(saidas) == {"audio", "transcricao"}
        # encadeado (candidato): voz de texto -> troca de voz
        enc = placa_voz.criar_encadeado(session, session.get(Character, chr_id), texto="Olá.", voz_texto_por="gemini-voz")
        t = {x.key: x for x in enc.tasks}
        assert t["voz/falar"].capability == Cap.SPEECH and t["voz/falar"].provider_override == "gemini-voz"
        assert t["voz/converter"].provider_override == "texto-e-troca-de-voz"
        assert t["voz/converter"].inputs["gravacao"] == {"task": "voz/falar", "output": "audio"}

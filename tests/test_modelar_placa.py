"""Modelar na placa alugada (fabrica/placa): sessão, custo, níveis, espelho e o fio no motor.

Nenhum teste fala com a rede nem gasta: o RunPod é o de mentira (`fabrica.placa.falso`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from fabrica import artifacts, engine, procedencia, services
from fabrica.config import get_settings
from fabrica.db import Evidence, Job, Rights, Status, session_scope
from fabrica.media import boca, ffmpeg
from fabrica.placa import custo
from fabrica.placa.falso import ApiFalsa, RelogioFalso
from fabrica.placa.sessao import ErroPlaca, Limites, Opcao, Sessao
from fabrica.providers import _REGISTRY, get_provider
from fabrica.providers.base import Cap, NotCharged, RunContext
from fabrica.providers.runpod_placa import RunPodPlacaWan, texto_do_personagem

# ---------------------------------------------------------------- custo e níveis


def test_quadros_4k_mais_1_cobrem_a_duracao():
    assert custo.quadros_para(5.0, 24) == 121  # o mesmo das provas 19 a 21
    assert custo.quadros_para(5.06, 16) == 81
    assert custo.quadros_para(2.0, 24) == 49
    for d in (0.4, 1.0, 3.3, 7.9, 10.0):
        q = custo.quadros_para(d, 24)
        assert (q - 1) % 4 == 0 and q >= d * 24


def test_niveis_e_estimativa_em_reais_por_minuto_com_marcas():
    r = custo.estimar([5.0], "rascunho")
    p = custo.estimar([5.0], "padrao")
    m = custo.estimar([5.0], "maximo")
    assert r.usd < p.usd < m.usd
    assert custo.NIVEIS["padrao"].qps == 24 and custo.NIVEIS["rascunho"].qps == 16
    assert all(n.tentativas >= 1 for n in custo.NIVEIS.values())
    d = p.como_dict()
    assert d["marca"] == custo.CALCULADO
    assert {i["marca"] for i in d["itens"]} <= {custo.MEDIDO, custo.CALCULADO, custo.ESTIMADO}
    assert any(i["marca"] == custo.MEDIDO for i in d["itens"])  # o tempo fixo é medido
    assert d["brl_por_minuto"] > 0 and "R$" in p.texto() and "por minuto" in p.texto()
    # 60 s no padrão: perto do medido (R$ 3,6 a 4,4 por minuto na 5090 SECURE + o fixo)
    longo = custo.estimar([10.0] * 6, "padrao")
    assert 3.0 < longo.brl_por_minuto < 6.5
    # o teto da sessão nunca fica abaixo do previsto
    assert p.teto_usd > p.usd
    assert custo.estimar([5.0], "padrao", teto_usd=1.0).teto_usd == 1.0
    with pytest.raises(ValueError, match="não existe"):
        custo.nivel("ultra")


def test_maximo_nao_usa_mais_passos():
    """Medido: 6 e 10 passos = 4 passos. O máximo gera de novo, não gera mais devagar."""
    assert custo.PASSOS == 4
    assert custo.NIVEIS["maximo"].tentativas >= 2


# ---------------------------------------------------------------- sessão de placa


def _limites(**kw) -> Limites:
    return Limites(teto_usd=kw.pop("teto_usd", 1.0), espera_placa_min=kw.pop("espera", 5), **kw)


def test_sessao_liga_com_prazo_apaga_e_confere_zero(tmp_path: Path):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path, relogio=relogio)
    with Sessao(api, _limites(), relogio=relogio, dormir=relogio.dormir) as s:
        m = s.abrir()
        assert m.rodar("echo ok") == "ok"
        relogio.dormir(600)  # 10 minutos ligada
        assert s.restante_min() > 0
    pedido = api.pedidos[0]
    assert pedido["nome"].startswith("fabrica-")
    assert "runpodctl remove pod" in pedido["comando"] and "sleep" in pedido["comando"]
    assert pedido["prazo_min"] <= 60
    assert api.pods == {} and api.apagados == [pedido["id"]]
    assert s.conferencia["zero"] and s.conferencia["minhas_apagadas"]
    base = s.base_custo()
    assert base["custo_medido"] and base["tentativas_de_placa"][0]["apagada"]
    # custo = minutos ligada × preço da hora escolhida
    t = s.tentativas[0]
    assert s.custo_usd() == pytest.approx(t.minutos(relogio()) / 60 * t.usd_por_hora)
    assert s.custo_usd() > 10 / 60 * 0.59  # pelo menos os 10 min a US$ 0,59/h


def test_sessao_escolhe_pelo_custo_e_prazo_cabe_no_teto(tmp_path: Path):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path, relogio=relogio,
                   opcoes=[Opcao("NVIDIA GeForce RTX 5090", "SECURE", 1.39)])  # fmt: skip
    lim = _limites(teto_usd=0.5)
    with Sessao(api, lim, relogio=relogio, dormir=relogio.dormir) as s:
        s.abrir()
    prazo = api.pedidos[0]["prazo_min"]
    # o prazo pago pelo teto: 0,5 × 0,95 / 1,39 × 60 − 5 ≈ 15 min (pior caso abaixo do teto)
    assert prazo == int(0.5 * 0.95 / 1.39 * 60 - 5)
    assert 1.39 * (prazo + 5) / 60 <= 0.5


@pytest.mark.parametrize(
    ("api_kw", "trecho"),
    [
        ({"chave": False}, "RUNPOD_API_KEY"),
        ({"saldo": 0.2}, "saldo do RunPod"),
        ({"sobras": [{"id": "x1", "name": "fabrica-outra", "status": "RUNNING"}]}, "já existe"),
    ],
)
def test_sessao_recusa_antes_de_cobrar(tmp_path: Path, api_kw, trecho):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path, relogio=relogio, **api_kw)
    s = Sessao(api, _limites(), relogio=relogio, dormir=relogio.dormir)
    with pytest.raises(NotCharged, match=trecho):
        s.abrir()
    assert api.pedidos == [] and s.custo_usd() == 0
    assert "x1" in api.pods or not api_kw.get("sobras")  # nunca apaga a placa de outro


def test_sessao_sem_teto_ou_prazo_nao_abre(tmp_path: Path):
    with pytest.raises(NotCharged, match="teto"):
        Sessao(ApiFalsa(tmp_path), Limites(teto_usd=0))
    with pytest.raises(NotCharged, match="prazo"):
        Sessao(ApiFalsa(tmp_path), Limites(teto_usd=1, prazo_max_min=0))


def test_placa_doente_e_apagada_e_a_mensagem_diz_o_que_fazer(tmp_path: Path):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path, relogio=relogio, falhar={"saude"})
    s = Sessao(api, _limites(espera=3), relogio=relogio, dormir=relogio.dormir)
    with pytest.raises(ErroPlaca) as erro:
        s.abrir()
    s.fechar()
    assert len(api.pedidos) == 2  # tentou a 5090 e a A40; as duas apagadas
    assert api.pods == {} and sorted(api.apagados) == sorted(p["id"] for p in api.pedidos)
    msg = str(erro.value)
    assert "não ligou" in msg and "Nada foi cobrado além de US$" in msg and "Tente de novo" in msg
    assert erro.value.custo_parcial_usd == pytest.approx(s.custo_usd())


def test_erro_no_meio_da_sessao_apaga_a_maquina(tmp_path: Path):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path, relogio=relogio)
    with pytest.raises(RuntimeError), Sessao(api, _limites(), relogio=relogio,
                                             dormir=relogio.dormir) as s:  # fmt: skip
        s.abrir()
        raise RuntimeError("caiu no meio")
    assert api.pods == {} and len(api.apagados) == 1


def test_maquina_que_nao_some_vira_aviso(tmp_path: Path):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path, relogio=relogio)
    s = Sessao(api, _limites(), relogio=relogio, dormir=relogio.dormir)
    s.abrir()
    api.falhar.add("apagar")
    s.fechar()
    assert not s.conferencia["zero"]
    assert "fabrica placa limpar" in (s.aviso_de_sobra() or "")


# ---------------------------------------------------------------- o provedor, direto


def _wav(destino: Path, segundos: float = 3.0, freq: int = 330) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg._ffmpeg("-f", "lavfi", "-t", f"{segundos}", "-i",
                   f"sine=frequency={freq}:sample_rate=44100", str(destino))  # fmt: skip
    return destino


def _ctx(tmp_path: Path, clipe: Path, qualidade: str = "padrao", **params) -> RunContext:
    guia = ffmpeg.cut(clipe, tmp_path / "in" / "guia.mp4", start=0.0, end=2.0)
    imagem = ffmpeg.frame_at(clipe, tmp_path / "in" / "base.png", t=0.5)
    inputs = {"guias": [guia], "imagens": [imagem]}
    if qualidade != "rascunho":
        inputs["voz_alvo"] = _wav(tmp_path / "in" / "alvo.wav")
    return RunContext(
        capability=Cap.ANIMATE_BASE,
        params={"qualidade": qualidade, "tomadas": [{"chave": "t000", "duracao": 2.0}],
                "fps_saida": 30, "largura_saida": 360, "altura_saida": 640, **params},
        inputs=inputs,
        workdir=tmp_path / "trabalho" / "att_teste01",
        entry={"custo": {"usd_por_hora_referencia": 1.39}},
    )  # fmt: skip


def _provedor(tmp_path: Path, medidor_boca=None, **api_kw) -> tuple[RunPodPlacaWan, ApiFalsa]:
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio, **api_kw)
    nao_mede = lambda video, imagem: {"medido": False, "motivo": "teste"}  # noqa: E731
    prov = RunPodPlacaWan(api=api, relogio=relogio, dormir=relogio.dormir, medidor=nao_mede,
                          medidor_boca=medidor_boca or boca.nao_mede("teste"))  # fmt: skip
    return prov, api


def test_estimativa_reserva_o_teto_e_mostra_o_previsto(tmp_path: Path, clipe_sintetico: Path):
    prov, _ = _provedor(tmp_path)
    ctx = _ctx(tmp_path, clipe_sintetico)
    usd, base = prov.estimate_cost(ctx)
    assert usd == base["previsto"]["teto_usd"] > base["previsto"]["previsto_usd"]
    assert set(base["niveis"]) == {"rascunho", "padrao", "maximo"}
    assert "R$" in base["texto"]
    # a estimativa não precisa dos arquivos (o painel estima antes de existir imagem-base)
    ctx.inputs = {"guias": [Path("ainda-nao-existe")], "imagens": [Path("ainda-nao-existe")]}
    assert prov.estimate_cost(ctx)[0] == usd


def test_provedor_uma_sessao_baixa_e_monta_sem_som_do_original(tmp_path, clipe_sintetico):
    prov, api = _provedor(tmp_path)
    ctx = _ctx(tmp_path, clipe_sintetico, teto_placa_usd=1.0)
    r = prov.run(ctx)
    assert len(api.pedidos) == 1 and api.pods == {}  # uma máquina, apagada
    assert set(r.outputs) == {"video_t000", "relatorio"}
    clipe = ffmpeg.probe(r.outputs["video_t000"])
    assert clipe.duration == pytest.approx(2.0, abs=0.1) and clipe.fps == pytest.approx(30)
    assert clipe.has_audio
    rel = r.outputs["relatorio"].read_text(encoding="utf-8")
    assert "voz convertida" in rel and "nenhum som gravado do original" in rel
    assert r.cost_basis["custo_medido"] and r.cost_usd > 0
    pedacos = [t["custo_usd"] for t in r.cost_basis["tentativas_de_placa"]]
    assert r.cost_usd == pytest.approx(sum(pedacos), abs=1e-3)
    assert r.evidence == Evidence.GENERATIVE
    # a geração usou o que a receita aprovou: 24 qps, 4 passos, 49 quadros para 2 s
    gen = api.estados["geracoes"][0]
    assert (gen["--fps"], gen["--passos"], gen["--quadros"]) == ("24", "4", "49")
    # baixou o vídeo e a voz assim que ficaram prontos
    assert any(b.endswith("t000_1.mp4") for b in api.estados["baixados"])
    assert any(b.endswith("t000_voz.wav") for b in api.estados["baixados"])


def test_segunda_vez_reaproveita_e_nao_liga_placa(tmp_path, clipe_sintetico):
    prov, api = _provedor(tmp_path)
    prov.run(_ctx(tmp_path, clipe_sintetico))
    ctx2 = _ctx(tmp_path, clipe_sintetico)
    ctx2.workdir = tmp_path / "trabalho" / "att_teste02"
    r2 = prov.run(ctx2)
    assert len(api.pedidos) == 1  # nenhuma placa nova
    assert r2.cost_usd == pytest.approx(0.0001) and "nenhuma placa" in r2.cost_basis["motivo"]


def test_falha_na_geracao_guarda_custo_e_apaga(tmp_path, clipe_sintetico):
    prov, api = _provedor(tmp_path, falhar={"geracao"})
    with pytest.raises(ErroPlaca) as erro:
        prov.run(_ctx(tmp_path, clipe_sintetico))
    assert api.pods == {} and len(api.apagados) == 1
    assert erro.value.custo_parcial_usd and erro.value.custo_parcial_usd > 0
    assert "faltam as tomadas t000" in str(erro.value)
    assert "não paga essas partes outra vez" in str(erro.value)


def test_criacao_sem_resposta_e_conta_fora_do_ar_nao_vira_nada_cobrado(tmp_path, clipe_sintetico):
    """Revisão P1: a criação estourou o prazo (a máquina pode ter ligado) e a conta não deu
    para conferir. Antes: nenhuma tentativa registrada → "nada foi cobrado" e a reserva
    zerada. Agora: erro com o pior caso como custo parcial e o aviso para limpar."""
    prov, api = _provedor(tmp_path, falhar={"criar_estoura", "listar_depois_de_criar"})
    with pytest.raises(ErroPlaca) as erro:
        prov.run(_ctx(tmp_path, clipe_sintetico, teto_placa_usd=1.0))
    assert not isinstance(erro.value, NotCharged)
    assert len(api.pedidos) == 1  # não ligou uma segunda
    pedido = api.pedidos[0]
    preco = next(o.usd_por_hora for o in api.opcoes() if o.placa == pedido["placa"])
    assert erro.value.custo_parcial_usd >= preco * (pedido["prazo_min"] + 5) / 60 - 1e-9
    assert "fabrica placa limpar" in str(erro.value)


def test_criacao_que_estoura_mas_liga_e_cobrada_e_apagada(tmp_path, clipe_sintetico):
    """Revisão P1: a 1ª criação dá erro mas a máquina ligou; a fábrica apaga e cobra as duas."""
    prov, api = _provedor(tmp_path, falhar={"criar_estoura"})
    r = prov.run(_ctx(tmp_path, clipe_sintetico, teto_placa_usd=1.0))
    assert len(api.pedidos) == 2 and api.pods == {}
    ids = [t["pod_id"] for t in r.cost_basis["tentativas_de_placa"]]
    assert ids == [api.pedidos[0]["id"], api.pedidos[1]["id"]]
    assert all(t["apagada"] for t in r.cost_basis["tentativas_de_placa"])


def test_rascunho_16qps_sem_voz_e_sem_som(tmp_path, clipe_sintetico):
    prov, api = _provedor(tmp_path)
    r = prov.run(_ctx(tmp_path, clipe_sintetico, qualidade="rascunho"))
    gen = api.estados["geracoes"][0]
    assert (gen["--fps"], gen["--quadros"]) == ("16", "33")
    assert "VOZ=0" in api.estados["setup"]
    assert "silêncio" in r.outputs["relatorio"].read_text(encoding="utf-8")


def test_maximo_gera_duas_e_guarda_as_variantes(tmp_path, clipe_sintetico):
    prov, api = _provedor(tmp_path)
    r = prov.run(_ctx(tmp_path, clipe_sintetico, qualidade="maximo"))
    assert len(api.estados["geracoes"]) == 2
    assert {g["--seed"] for g in api.estados["geracoes"]} == {"42", "43"}
    assert {"video_t000", "variante_t000_1", "variante_t000_2"} <= set(r.outputs)
    assert "ampliacao" in r.outputs["relatorio"].read_text(encoding="utf-8")


def test_padrao_sem_amostra_de_voz_recusa_sem_cobrar(tmp_path, clipe_sintetico):
    prov, api = _provedor(tmp_path)
    ctx = _ctx(tmp_path, clipe_sintetico)
    del ctx.inputs["voz_alvo"]
    with pytest.raises(NotCharged, match="amostra"):
        prov.run(ctx)
    assert api.pedidos == []


def test_texto_do_personagem():
    t = texto_do_personagem({"descricao_personagem": "a man", "roupa": "a blue shirt",
                             "cenario": "a beach bar"})  # fmt: skip
    assert "Character description: a man, wearing a blue shirt" in t and "a beach bar" in t
    assert texto_do_personagem({"texto_wan": "X"}) == "X"


# ---------------------------------------------------------------- o fio no motor


def _fonte(clipe: Path, rights: str = Rights.OWN) -> tuple[str, str]:
    with session_scope() as session:
        project = services.create_project(session, "Placa")
        source = services.import_source(session, project, clipe, rights=rights)
        return project.id, source.id


def _artefato(path: Path, project_id: str) -> str:
    with session_scope() as session:
        a = artifacts.put_file(session, path)
        procedencia.registrar_envio(session, a, project_id, de="teste")
        return a.id


def _criar(source_id: str, project_id: str, tmp_path: Path, clipe: Path, *,
           video: str = "simulado-placa", **params) -> str:  # fmt: skip
    imagem = ffmpeg.frame_at(clipe, tmp_path / "personagem.png", t=3.0)
    base = {"motor_video": "placa", "referencia_artifact": _artefato(imagem, project_id),
            "referencia_expressao": False}  # fmt: skip
    if params.get("qualidade", "padrao") != "rascunho":
        base["voz_alvo_artifact"] = _artefato(_wav(tmp_path / "alvo.wav"), project_id)
    with session_scope() as session:
        job = engine.create_job(
            session, project_id=project_id, source_id=source_id, recipe_id="modelar",
            params=base | params,
            provider_overrides={Cap.KEYFRAME: "simulado", Cap.ANIMATE_BASE: video},
        )  # fmt: skip
        return job.id


def test_plano_da_placa_uma_etapa_para_o_trabalho_e_portao_na_imagem_base(
    tmp_path, clipe_sintetico
):
    pid, sid = _fonte(clipe_sintetico)
    job_id = _criar(sid, pid, tmp_path, clipe_sintetico, espelhar=True)
    with session_scope() as session:
        tasks = {t.key: t for t in session.get(Job, job_id).tasks}
    placa = [t for t in tasks.values() if t.capability == Cap.ANIMATE_BASE]
    assert [t.key for t in placa] == ["placa/animar"]
    assert not any(t.capability == Cap.REPLACE_CHARACTER for t in tasks.values())
    assert not any(t.capability == Cap.CONFORM for t in tasks.values())  # nada leva o som original
    for i in range(3):
        p = f"t{i:03d}"
        assert tasks[f"{p}/quadro-chave"].gate  # o dono aprova a imagem-base antes da placa
        assert tasks[f"{p}/quadro0"].depends_on == [f"{p}/espelhar"]
        assert f"{p}/quadro-chave" in placa[0].depends_on
    assert placa[0].params["qualidade"] == "padrao"
    assert placa[0].params["fonte"]["id"] == sid and placa[0].params["espelhar"]
    assert [g["task"] for g in placa[0].inputs["guias"]] == [f"t{i:03d}/espelhar" for i in range(3)]
    assert tasks["final/montar"].inputs["partes"][0] == {"task": "placa/animar",
                                                         "output": "video_t000"}  # fmt: skip
    assert "final/som" in tasks  # acabamento ligado no padrão


@pytest.mark.parametrize(
    ("params", "trecho"),
    [
        ({"qualidade": "padrao", "sem_voz": True}, "amostra de voz"),
        ({"camadas": True}, "camadas"),
        ({"qualidade": "ultra"}, "não existe"),
    ],
)
def test_plano_recusa_com_mensagem(tmp_path, clipe_sintetico, params, trecho):
    pid, sid = _fonte(clipe_sintetico)
    if params.pop("sem_voz", False):
        imagem = ffmpeg.frame_at(clipe_sintetico, tmp_path / "p.png", t=3.0)
        params |= {"motor_video": "placa", "referencia_artifact": _artefato(imagem, pid)}
        with session_scope() as session, pytest.raises(ValueError, match=trecho):
            engine.create_job(session, project_id=pid, source_id=sid, recipe_id="modelar",
                              params=params)  # fmt: skip
        return
    with pytest.raises(ValueError, match=trecho):
        _criar(sid, pid, tmp_path, clipe_sintetico, **params)


def test_video_de_terceiros_continua_travado(tmp_path, clipe_sintetico):
    """Trava de terceiros fechada (padrão sem FABRICA_TERCEIROS_NIVEL_PADRAO): recusa na
    criação. Os níveis abertos estão em tests/test_terceiros_trava.py."""
    pid, sid = _fonte(clipe_sintetico, Rights.REFERENCE)
    with pytest.raises(ValueError, match="trava deste projeto está fechada"):
        _criar(sid, pid, tmp_path, clipe_sintetico)


def test_fio_simulado_aprova_imagem_base_e_entrega_sem_som_original(tmp_path, clipe_sintetico):
    pid, sid = _fonte(clipe_sintetico)
    job_id = _criar(sid, pid, tmp_path, clipe_sintetico, tomadas=[0, 1])
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        tasks = {t.key: t for t in session.get(Job, job_id).tasks}
        assert tasks["placa/animar"].attempts == []  # nada de placa antes de aprovar
        engine.approve_task(session, job_id)
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        job = session.get(Job, job_id)
        tasks = {t.key: t for t in job.tasks}
        placa = tasks["placa/animar"].last_good_attempt
        assert placa.evidence == Evidence.SIMULATED and placa.cost_usd == 0
        assert placa.cost_basis["ficticio"]
        assert {"video_t000", "video_t001", "relatorio"} <= set(placa.outputs)
        summary = engine.summarize(session, job_id)
        assert engine.worst_evidence(summary) == Evidence.SIMULATED
        final = artifacts.local_path(session.get(artifacts.Artifact,
                                                 summary.outputs[summary.delivered]))  # fmt: skip
        assert ffmpeg.probe(final).duration == pytest.approx(4.0, abs=0.2)
    api = get_provider("simulado-placa").ultima_api
    assert api is not None and len(api.pedidos) == 1 and api.pods == {}


def test_fio_pago_reserva_o_teto_e_grava_o_custo_real(tmp_path, clipe_sintetico, monkeypatch):
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "3")
    get_settings.cache_clear()
    prov, api = _provedor(tmp_path)
    monkeypatch.setitem(_REGISTRY, "runpod-placa-wan-animate2", prov)
    pid, sid = _fonte(clipe_sintetico)
    job_id = _criar(sid, pid, tmp_path, clipe_sintetico, video="runpod-placa-wan-animate2",
                    tomadas=[0], aprovar_quadro=False, qualidade="rascunho",
                    teto_placa_usd=0.8)  # fmt: skip
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        placa = next(t for t in session.get(Job, job_id).tasks if t.key == "placa/animar")
        att = placa.last_good_attempt
        assert 0 < att.cost_usd < 0.8  # o real, não a reserva
        assert att.cost_basis["reservado_usd"] == pytest.approx(0.8)
        assert att.cost_basis["tentativas_de_placa"][0]["apagada"]
    assert api.pods == {}


def test_fio_pago_para_no_teto_antes_de_ligar(tmp_path, clipe_sintetico, monkeypatch):
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "0.5")
    get_settings.cache_clear()
    prov, api = _provedor(tmp_path)
    monkeypatch.setitem(_REGISTRY, "runpod-placa-wan-animate2", prov)
    pid, sid = _fonte(clipe_sintetico)
    job_id = _criar(sid, pid, tmp_path, clipe_sintetico, video="runpod-placa-wan-animate2",
                    tomadas=[0], aprovar_quadro=False, qualidade="rascunho",
                    teto_placa_usd=0.8)  # fmt: skip
    assert engine.run_job(job_id) == Status.PARADO
    assert api.pedidos == []  # nenhuma placa ligada


# ---------------------------------------------------------------- espelho


def test_espelhar_inverte_a_imagem_de_graca(tmp_path, clipe_sintetico):
    from fabrica.media import espelho

    out = espelho.espelhar(clipe_sintetico, tmp_path / "esp.mp4")
    a = ffmpeg.frame_at(clipe_sintetico, tmp_path / "a.png", t=0.5)
    b = ffmpeg.frame_at(out, tmp_path / "b.png", t=0.5)
    c = ffmpeg.filter_image(b, tmp_path / "c.png", "hflip")
    assert a.read_bytes() != b.read_bytes()
    import cv2
    import numpy as np

    ia = cv2.imdecode(np.fromfile(str(a), np.uint8), cv2.IMREAD_COLOR).astype(int)
    ic = cv2.imdecode(np.fromfile(str(c), np.uint8), cv2.IMREAD_COLOR).astype(int)
    assert np.abs(ia - ic).mean() < 6  # espelhar duas vezes volta ao original


def test_voz_que_falha_diz_o_porque_e_o_gasto_e_o_medido(tmp_path, clipe_sintetico):
    """Primeira sessão real (12/12/2026): a voz falhou e a fábrica não guardou o motivo, e o
    trabalho ficou com o teto reservado (US$ 0,80) no lugar do gasto medido (US$ 0,10)."""
    prov, api = _provedor(tmp_path, falhar={"voz"})
    with pytest.raises(ErroPlaca) as erro:
        prov.run(_ctx(tmp_path, clipe_sintetico, teto_placa_usd=0.8))
    texto = str(erro.value)
    assert "falta a voz" in texto and "o que a placa registrou" in texto
    assert "Seed-VC" in texto and "erro de mentira no ambiente da voz" in texto
    assert api.pods == {}
    # máquina apagada e conta conferida: o medido é tudo o que foi cobrado
    assert erro.value.custo_exato is True
    assert 0 < erro.value.custo_parcial_usd < 0.8


def test_so_a_voz_faltando_nao_instala_o_video_de_novo(tmp_path, clipe_sintetico):
    """A tentativa seguinte a uma falha de voz só paga a voz: a animação vem do que ficou
    guardado e a placa não baixa de novo o modelo de vídeo (WAN=0 no setup)."""
    prov, api = _provedor(tmp_path, falhar={"voz"})
    with pytest.raises(ErroPlaca):
        prov.run(_ctx(tmp_path, clipe_sintetico, teto_placa_usd=0.8))
    assert "WAN=1" in api.estados["setup"] and len(api.estados["geracoes"]) == 1
    api.falhar.discard("voz")
    ctx2 = _ctx(tmp_path, clipe_sintetico, teto_placa_usd=0.8)
    ctx2.workdir = tmp_path / "trabalho" / "att_teste02"
    prov.run(ctx2)
    assert "WAN=0" in api.estados["setup"] and "VOZ=1" in api.estados["setup"]
    assert len(api.estados["geracoes"]) == 1  # nenhuma geração nova
    assert api.pods == {}

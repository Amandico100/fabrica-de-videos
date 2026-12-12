"""Modelar na placa, fase 2: placa como padrão, camadas, medidor de boca, voz pela biblioteca,
menções do original e trecho longo. Tudo no RunPod de mentira: sem rede e sem gasto."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from fabrica import artifacts, engine, procedencia, recipes, services
from fabrica.db import Character, Job, Rights, Status, session_scope
from fabrica.media import boca, ffmpeg, mencoes
from fabrica.placa import custo
from fabrica.placa import voz as placa_voz
from fabrica.placa.falso import ApiFalsa, RelogioFalso
from fabrica.providers.base import Cap, RunContext
from fabrica.providers.runpod_placa import RunPodPlacaWan


def _wav(destino: Path, segundos: float = 3.0) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg._ffmpeg("-f", "lavfi", "-t", f"{segundos}", "-i", "sine=frequency=330:sample_rate=44100",
                   str(destino))  # fmt: skip
    return destino


def _provedor(tmp_path: Path, medidor_boca=None, **api_kw):
    relogio = RelogioFalso()
    api = ApiFalsa(tmp_path / "runpod", relogio=relogio, **api_kw)
    nao_mede = lambda video, imagem: {"medido": False, "motivo": "teste"}  # noqa: E731
    prov = RunPodPlacaWan(api=api, relogio=relogio, dormir=relogio.dormir, medidor=nao_mede,
                          medidor_boca=medidor_boca or boca.nao_mede("teste"))  # fmt: skip
    return prov, api


def _ctx(tmp_path: Path, clipe: Path, qualidade: str = "padrao", nome: str = "att_f2a", **params):
    guia = ffmpeg.cut(clipe, tmp_path / "in" / "guia.mp4", start=0.0, end=2.0)
    imagem = ffmpeg.frame_at(clipe, tmp_path / "in" / "base.png", t=0.5)
    inputs = {"guias": [guia], "imagens": [imagem]}
    if qualidade != "rascunho":
        inputs["voz_alvo"] = _wav(tmp_path / "in" / "alvo.wav")
    if params.get("camadas"):
        inputs["cenario_limpo"] = ffmpeg.frame_at(clipe, tmp_path / "in" / "cenario.png", t=4.5)
    return RunContext(
        capability=Cap.ANIMATE_BASE,
        params={"qualidade": qualidade, "tomadas": [{"chave": "t000", "duracao": 2.0}],
                "fps_saida": 30, "largura_saida": 360, "altura_saida": 640, **params},
        inputs=inputs, workdir=tmp_path / "trabalho" / nome,
        entry={"custo": {"usd_por_hora_referencia": 1.39}},
    )  # fmt: skip


# ---------------------------------------------------------------- 1. placa como padrão


def test_motor_video_placa_com_nivel_ou_pedido():
    assert recipes.motor_video({}) == "servico"  # trabalhos e testes antigos: régua
    assert recipes.motor_video({"qualidade": "padrao"}) == "placa"  # nível = placa
    assert recipes.motor_video({"motor_video": "servico", "qualidade": "maximo"}) == "servico"
    assert recipes.motor_video({"motor_video": "placa"}) == "placa"
    with pytest.raises(ValueError, match="placa ou servico"):
        recipes.motor_video({"motor_video": "nuvem"})
    campos = {c.nome: c for c in recipes.get_recipe("modelar").campos}
    assert campos["motor_video"].padrao == "placa"  # o formulário do painel já manda placa


# ---------------------------------------------------------------- 3. medidor de boca


def test_boca_abaixo_do_piso_vira_aviso_com_o_numero():
    r = boca.interpretar({"lse_c_media": 5.46, "lse_c_desvio": 0.05, "n": 5})
    assert r["medido"] and r["abaixo_do_piso"] and "5.46 ± 0.05" in r["aviso"]
    assert not boca.interpretar({"lse_c_media": 6.3, "lse_c_desvio": 0.1})["abaixo_do_piso"]
    assert not boca.interpretar(None)["medido"]


def test_sem_syncnet_nao_mede_e_nao_trava(monkeypatch, tmp_path):
    monkeypatch.setattr(boca, "FERRAMENTA", tmp_path / "nao_existe")
    r = boca.medir({"t000_1": tmp_path / "x.mp4"})
    assert r["t000_1"] == {"medido": False, "motivo": r["t000_1"]["motivo"]}
    assert "SyncNet" in r["t000_1"]["motivo"]


def test_medidor_de_boca_acha_o_uv_de_dentro_da_fabrica(monkeypatch, tmp_path):
    """Dentro de um `uv run`, o `python` do caminho é o do ambiente e não tem o módulo uv: o
    medidor tem de usar o endereço que o próprio uv deixa na variável UV."""
    uv = tmp_path / "uv.exe"
    uv.write_bytes(b"")
    monkeypatch.setenv("UV", str(uv))
    assert boca._uv() == [str(uv)]
    assert boca._comando()[:3] == [str(uv), "run", "--extra"]


def test_tomada_curta_nem_entra_no_medidor_de_boca(monkeypatch, tmp_path, clipe_sintetico):
    """UGC tem tomadas de 1 a 3 s: o SyncNet não mede menos de 3,5 s. Antes ele rodava meia hora,
    não media nenhuma e segurava a entrega (primeira sessão real de UGC, 12/12/2026)."""
    monkeypatch.setattr(boca, "disponivel", lambda: (True, ""))
    medidos: list[set[str]] = []

    def falso(videos, **_kw):
        medidos.append(set(videos))
        return {n: {"medido": True, "lse_c_media": 6.2} for n in videos}

    monkeypatch.setattr(boca, "_medir_todos", falso)
    monkeypatch.setattr(boca, "DURACAO_MINIMA_S", ffmpeg.probe(clipe_sintetico).duration + 1)
    r = boca.medir({"t000_1": clipe_sintetico})
    assert not medidos  # só tomada curta: o medidor nem é chamado
    assert not r["t000_1"]["medido"] and "curta demais" in r["t000_1"]["motivo"]
    monkeypatch.setattr(boca, "DURACAO_MINIMA_S", 0.1)
    r = boca.medir({"t000_1": clipe_sintetico})
    assert medidos == [{"t000_1"}] and r["t000_1"]["medido"]


def _boca_falsa(notas: dict[str, float]):
    chamadas: list[set[str]] = []

    def medir(videos, **_kw):
        chamadas.append(set(videos))
        return {n: boca.interpretar({"lse_c_media": notas.get(n, 6.0), "lse_c_desvio": 0.1, "n": 5})
                for n in videos}  # fmt: skip

    medir.chamadas = chamadas  # type: ignore[attr-defined]
    return medir


def test_maximo_escolhe_a_melhor_boca_e_padrao_avisa(tmp_path, clipe_sintetico):
    medidor = _boca_falsa({"t000_1": 5.2, "t000_2": 6.3})
    prov, _ = _provedor(tmp_path, medidor_boca=medidor)
    r = prov.run(_ctx(tmp_path, clipe_sintetico, qualidade="maximo"))
    rel = r.outputs["relatorio"].read_text(encoding="utf-8")
    assert "t000_2: maior nota somada de boca e identidade" in rel
    # uma chamada só: todas as gerações + o original da tomada (mesmo enquadramento)
    assert medidor.chamadas == [{"t000_1", "t000_2", "original_t000"}]
    # padrão com boca baixa: entrega, mas com aviso e o número
    prov2, _ = _provedor(tmp_path / "b", medidor_boca=_boca_falsa({"t000_1": 5.1}))
    r2 = prov2.run(_ctx(tmp_path / "b", clipe_sintetico, nome="att_f2b"))
    assert any("boca abaixo do nosso piso: 5.10" in a for a in r2.cost_basis["avisos"])


def test_boca_se_le_ao_lado_do_original_quando_o_rosto_e_pequeno(tmp_path, clipe_sintetico):
    """Primeira sessão real: corpo inteiro. Gerado 2,55; o ORIGINAL gravado de verdade 2,87. O
    piso absoluto não vale: sem alarme falso, com a nota explicando; alarme só se for pior que o
    original."""
    ler = boca.interpretar
    perto = boca.comparar(ler({"lse_c_media": 2.55, "lse_c_desvio": 0.14, "n": 4}),
                          ler({"lse_c_media": 2.87, "lse_c_desvio": 0.25, "n": 2}))  # fmt: skip
    assert "aviso" not in perto and "original 2.87, gerado 2.55" in perto["nota"]
    assert perto["medidor_confiavel_neste_enquadramento"] is False
    pior = boca.comparar(ler({"lse_c_media": 2.0}), ler({"lse_c_media": 2.87}))
    assert "boca pior que a do vídeo original: 2.00 contra 2.87" in pior["aviso"]
    # original bom: continua valendo o piso de sempre
    normal = boca.comparar(ler({"lse_c_media": 5.1}), ler({"lse_c_media": 6.4}))
    assert "abaixo do nosso piso" in normal["aviso"] and normal["original_lse_c_media"] == 6.4
    # sem medida do original: fica como estava
    so = ler({"lse_c_media": 5.1})
    assert boca.comparar(so, None) == so
    # no fio inteiro: o aviso que chega ao dono segue a comparação
    falsa = _boca_falsa({"t000_1": 2.55, "original_t000": 2.87})
    prov, _ = _provedor(tmp_path, medidor_boca=falsa)
    r = prov.run(_ctx(tmp_path, clipe_sintetico))
    assert not any("boca" in a for a in r.cost_basis["avisos"])
    assert "vale o seu olho" in r.outputs["relatorio"].read_text(encoding="utf-8")


def test_rascunho_nao_mede_boca(tmp_path, clipe_sintetico):
    medidor = _boca_falsa({})
    prov, _ = _provedor(tmp_path, medidor_boca=medidor)
    prov.run(_ctx(tmp_path, clipe_sintetico, qualidade="rascunho"))
    assert medidor.chamadas == []


# ---------------------------------------------------------------- 2. camadas


def test_camadas_fundo_uma_vez_por_cenario_e_recorte_na_mesma_sessao(tmp_path, clipe_sintetico):
    prov, api = _provedor(tmp_path)
    ctx = _ctx(tmp_path, clipe_sintetico, qualidade="maximo", camadas=True)
    r = prov.run(ctx)
    assert len(api.pedidos) == 1 and api.pods == {}  # tudo numa máquina, apagada
    tipos = [c["tipo"] for c in api.estados["camadas"]]
    assert tipos == ["fundo", "recorte"]
    assert "fundo_vivo" in r.outputs and "video_t000" in r.outputs
    rel = r.outputs["relatorio"].read_text(encoding="utf-8")
    assert '"camadas"' in rel and "registro" in rel
    clipe = ffmpeg.probe(r.outputs["video_t000"])
    assert clipe.duration == pytest.approx(2.0, abs=0.1) and clipe.has_audio
    # o mesmo cenário noutro trabalho: a placa de fundo vem da biblioteca, não é feita de novo
    prov2, api2 = _provedor(tmp_path / "b")
    prov2.run(dataclasses.replace(ctx, workdir=tmp_path / "trabalho" / "att_f2c"))
    assert api2.pedidos == []  # geração e recorte também já estavam guardados: nem liga placa


def test_estimativa_das_camadas_mostra_cada_parte():
    sem = custo.estimar([5.0], "maximo")
    com = custo.estimar([5.0], "maximo", camadas=True)
    pronto = custo.estimar([5.0], "maximo", camadas=True, fundo_pronto=True)
    assert sem.usd < pronto.usd < com.usd  # o fundo pesa só na 1ª vez do cenário
    textos = " ".join(i["o_que"] for i in com.itens)
    assert "placa de fundo" in textos and "recortar" in textos and "compor" in textos
    assert {i["marca"] for i in com.itens} <= {custo.MEDIDO, custo.CALCULADO, custo.ESTIMADO}


# ---------------------------------------------------------------- 4 e 5. voz e menções no plano


def _fonte(clipe: Path) -> tuple[str, str]:
    with session_scope() as session:
        project = services.create_project(session, "Placa 2")
        source = services.import_source(session, project, clipe, rights=Rights.OWN)
        return project.id, source.id


def _artefato(path: Path, project_id: str) -> str:
    with session_scope() as session:
        a = artifacts.put_file(session, path)
        procedencia.registrar_envio(session, a, project_id, de="teste")
        return a.id


def test_voz_vem_da_ficha_do_personagem_e_rota_da_api(tmp_path, clipe_sintetico):
    from fastapi.testclient import TestClient

    from fabrica.api import app

    pid, sid = _fonte(clipe_sintetico)
    with session_scope() as session:
        ch = Character(project_id=pid, name="Lia", bible={})
        session.add(ch)
        session.flush()
        chr_id = ch.id
    cliente = TestClient(app)
    assert cliente.get(f"/api/personagens/{chr_id}/voz").json()["tem_amostra"] is False
    wav = _wav(tmp_path / "voz.wav", 12.0)
    with wav.open("rb") as f:
        r = cliente.post(f"/api/personagens/{chr_id}/voz",
                         files={"audio": ("voz.wav", f, "audio/wav")})
    assert r.status_code == 200, r.text
    amostra = r.json()["amostra"]
    curta = _wav(tmp_path / "curta.wav", 1.0)
    with curta.open("rb") as f:
        ruim = cliente.post(f"/api/personagens/{chr_id}/voz",
                            files={"audio": ("c.wav", f, "audio/wav")})
    assert ruim.status_code == 400 and "10 a 30 s" in ruim.json()["detail"]
    imagem = ffmpeg.frame_at(clipe_sintetico, tmp_path / "p.png", t=3.0)
    with session_scope() as session:
        assert placa_voz.amostra_do_personagem(session, chr_id) == amostra
        job = engine.create_job(
            session, project_id=pid, source_id=sid, recipe_id="modelar",
            params={"qualidade": "padrao", "referencia_artifact": _artefato(imagem, pid),
                    "personagem_id": chr_id, "revisar_mencoes": True},
            provider_overrides={Cap.KEYFRAME: "simulado"},
        )  # fmt: skip
        tasks = {t.key: t for t in job.tasks}
        placa = tasks["placa/animar"]
        assert placa.inputs["voz_alvo"] == {"artifact": amostra}  # sem voz_alvo no pedido
        # menções: transcrição da fonte + revisão de leitura obrigatória antes da placa
        assert tasks["fonte/mencoes"].gate and tasks["fonte/mencoes"].gate_tipo == "texto"
        assert "fonte/mencoes" in placa.depends_on
    est = cliente.post("/api/placa/estimar", json={"fonte_id": sid}).json()
    assert set(est["niveis"]) == {"rascunho", "padrao", "maximo"} and est["tomadas"] == 3


def test_mencoes_marca_arroba_preco_cupom_e_nome():
    achados = mencoes.achar({"segmentos": [
        {"inicio": 0.0, "fim": 2.0, "texto": "Eu sou o Doutor Renan e uso o creme Nivea todo dia."},
        {"inicio": 2.0, "fim": 4.0, "texto": "Me segue no @drrenan, cupom RENAN10 por R$ 49,90."},
        {"inicio": 4.0, "fim": 6.0, "texto": "Isso muda tudo para você."},
    ]})  # fmt: skip
    tipos = {a["tipo"] for a in achados}
    trechos = " ".join(a["trecho"] for a in achados)
    assert {"arroba", "preco", "cupom", "nome", "titulo"} <= tipos
    assert "@drrenan" in trechos and "Nivea" in trechos and "R$ 49,90" in trechos
    assert not any(a["inicio"] == 4.0 for a in achados)  # frase sem menção não é marcada


# ---------------------------------------------------------------- 6. trecho longo


def test_trecho_de_30s_varias_tomadas_uma_sessao_e_custo_por_minuto_caindo(tmp_path):
    longo = ffmpeg.synth_test_clip(tmp_path / "longo.mp4", seconds=30.0, cuts=5)
    pid, sid = _fonte(longo)
    imagem = ffmpeg.frame_at(longo, tmp_path / "p.png", t=1.0)
    with session_scope() as session:
        job = engine.create_job(
            session, project_id=pid, source_id=sid, recipe_id="modelar",
            params={"qualidade": "rascunho", "referencia_artifact": _artefato(imagem, pid),
                    "referencia_expressao": False, "aprovar_quadro": False},
            provider_overrides={Cap.KEYFRAME: "simulado", Cap.ANIMATE_BASE: "simulado-placa"},
        )  # fmt: skip
        job_id = job.id
        placa = next(t for t in job.tasks if t.key == "placa/animar")
        duracoes = [t["duracao"] for t in placa.params["tomadas"]]
        assert len(duracoes) >= 3 and max(duracoes) <= 10.0 + 1e-6
        assert sum(duracoes) == pytest.approx(30.0, abs=0.2)
    assert engine.run_job(job_id) == Status.DONE
    from fabrica.providers import get_provider

    api = get_provider("simulado-placa").ultima_api
    assert len(api.pedidos) == 1  # UMA sessão para todas as tomadas
    assert len(api.estados["geracoes"]) == len(duracoes)
    with session_scope() as session:
        att = next(t for t in session.get(Job, job_id).tasks
                   if t.key == "placa/animar").last_good_attempt  # fmt: skip
        assert {f"video_t{i:03d}" for i in range(len(duracoes))} <= set(att.outputs)
    # ligar a placa pesa menos quanto mais longo: o R$ por minuto cai com a duração
    por_min = [custo.estimar([5.0] * n, "padrao").brl_por_minuto for n in (1, 3, 6, 12)]
    assert por_min == sorted(por_min, reverse=True) and por_min[0] > por_min[-1] * 1.8


# ---------------------------------------------------------------- imagem-base pelo laço máximo


def test_imagem_base_no_laco_maximo_sem_juiz_duplo_e_estimada(tmp_path, clipe_sintetico):
    from fabrica import catalog

    pid, sid = _fonte(clipe_sintetico)
    imagem = ffmpeg.frame_at(clipe_sintetico, tmp_path / "p.png", t=3.0)
    ref = _artefato(imagem, pid)
    try:
        catalog.choose(Cap.KEYFRAME)
        esperado = None  # já há campeão: ele vale
    except catalog.CatalogError:
        esperado = "maximo-quadro"
    with session_scope() as session:
        job = engine.create_job(
            session, project_id=pid, source_id=sid, recipe_id="modelar",
            params={"qualidade": "padrao", "referencia_artifact": ref, "tomadas": [0],
                    "voz_alvo_artifact": ref, "juiz": "ia", "teto_imagem_usd": 0.9},
        )  # fmt: skip
        tasks = {t.key: t for t in job.tasks}
        quadro = tasks["t000/quadro-chave"]
        assert quadro.provider_override == esperado
        assert quadro.params["qualidade_imagem"] == "maximo"
        assert quadro.params["teto_imagem_usd"] == 0.9
        assert quadro.gate  # o dono continua aprovando a imagem-base
        assert not any(t.confere for t in tasks.values())  # o laço já julga: sem juiz de novo
        rascunho = engine.create_job(
            session, project_id=pid, source_id=sid, recipe_id="modelar",
            params={"qualidade": "rascunho", "referencia_artifact": ref, "tomadas": [0]},
            provider_overrides={Cap.KEYFRAME: "simulado"},
        )  # fmt: skip
        q2 = next(t for t in rascunho.tasks if t.key == "t000/quadro-chave")
        assert q2.params["qualidade_imagem"] == "rascunho" and q2.provider_override == "simulado"
    maxima = custo.imagem_base(3, "padrao")
    barata = custo.imagem_base(3, "rascunho")
    assert maxima["nivel_imagem"] == "maximo" and barata["nivel_imagem"] == "rascunho"
    assert barata["pior_caso_brl"] < maxima["minimo_brl"] <= maxima["pior_caso_brl"]
    assert maxima["medido_na_prova_brl_por_imagem"] == 1.63

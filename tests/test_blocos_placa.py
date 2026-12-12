"""Blocos animados na placa (fatia F4): `fala_para_camera` e `produto_na_mao`.

As mesmas etapas da `modelar` na placa (recortar → quadro0 → imagem-base com portão), todos os
blocos animados numa etapa só `placa/animar`, convivendo com os blocos grátis. Nada fala com a
rede nem gasta: imagem-base e placa são as de mentira.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import fabrica.receitas_blocos  # noqa: F401 - registra a receita
from fabrica import artifacts, engine, ofertas, procedencia, recipes, services
from fabrica.blocos import plano as pl
from fabrica.blocos import tipo_placa
from fabrica.db import Artifact, Evidence, Job, Project, Rights, Status, session_scope
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap

PEQUENO = {"largura": 216, "altura": 384, "fps": 15}
SIMULADOS = {Cap.KEYFRAME: "simulado", Cap.ANIMATE_BASE: "simulado-placa"}


@pytest.fixture(autouse=True)
def sem_baixar_fontes(monkeypatch: pytest.MonkeyPatch):
    from fabrica.media import estilos_loja

    monkeypatch.setattr(estilos_loja, "garantir_fontes",
                        lambda estilo: (not estilo.arquivos, "teste: sem baixar fontes"))


def _foto(destino: Path, fonte: str = "testsrc2", tamanho: str = "360x640") -> Path:
    junta = ":" if "=" in fonte else "="
    ffmpeg._ffmpeg("-f", "lavfi", "-i", f"{fonte}{junta}size={tamanho}:rate=1", "-frames:v", "1",
                   str(destino))  # fmt: skip
    return destino


def _wav(destino: Path) -> Path:
    ffmpeg._ffmpeg("-f", "lavfi", "-t", "3", "-i", "sine=frequency=330:sample_rate=44100",
                   str(destino))  # fmt: skip
    return destino


def _arquivo(projeto: str, caminho: Path) -> str:
    with session_scope() as session:
        art = artifacts.put_file(session, caminho)
        procedencia.registrar_envio(session, art, projeto, de="teste")
        return art.id


def _fonte(clipe: Path, rights: str = Rights.OWN) -> tuple[str, str]:
    with session_scope() as session:
        projeto = services.create_project(session, f"Blocos placa {rights}")
        fonte = services.import_source(session, projeto, clipe, rights=rights)
        return projeto.id, fonte.id


def _oferta(projeto: str, foto: Path) -> str:
    with session_scope() as session:
        oferta = ofertas.criar(session, services.get_project(session, projeto),
                               {"nome": "Pote de creme", "tipo": "produto_fisico"})  # fmt: skip
        ofertas.adicionar_material(session, oferta.id, foto, origem="proprio")
        return oferta.id


def _params(projeto: str, tmp_path: Path, clipe: Path, plano: dict, *, voz: bool = True,
            **extra) -> dict:  # fmt: skip
    personagem = ffmpeg.frame_at(clipe, tmp_path / "personagem.png", t=3.0)
    params = {"plano": plano, "referencia_artifact": _arquivo(projeto, personagem),
              "referencia_expressao": False, **extra}  # fmt: skip
    if voz:
        params["voz_alvo_artifact"] = _arquivo(projeto, _wav(tmp_path / "alvo.wav"))
    return params


def _criar(projeto: str, fonte: str | None, params: dict, overrides: dict | None = None) -> str:
    with session_scope() as session:
        return engine.create_job(session, project_id=projeto, source_id=fonte, recipe_id="blocos",
                                 params=params,
                                 provider_overrides=SIMULADOS if overrides is None else overrides,
                                 ).id  # fmt: skip


def _tarefas(session, job_id: str) -> dict:
    return {t.key: t for t in session.get(Job, job_id).tasks}


def _plano_misto(oferta: str, selo: str, qualidade: str = "padrao") -> dict:
    return {
        "formato": "ugc",
        "global": {"chamada": "Link na bio", "qualidade": qualidade, **PEQUENO},
        "blocos": [
            {"id": "abre", "tipo": "cartela_de_texto", "duracao_s": 1,
             "texto": {"tela": "Olha isso"}},
            {"id": "fala", "tipo": "fala_para_camera", "duracao_s": 1.8,
             "fonte": {"tomadas": [0]}, "texto": {"tela": "Eu testei"},
             "instrucao": "sorrindo, luz de janela",
             "sobreposicoes": [{"imagem": selo, "de_s": 0.2, "ate_s": 1.5,
                                "posicao": "canto_direito"}]},
            {"id": "apoio", "tipo": "b_roll", "duracao_s": 1, "fonte": {"tomadas": [1]}},
            {"id": "mao", "tipo": "produto_na_mao", "duracao_s": 1.8,
             "fonte": {"tomadas": [2]}, "elementos": {"produto": oferta},
             "estilo": {"transicao": "fusao"}},
        ],
    }  # fmt: skip


# ---------------------------------------------------------------- o plano


def test_plano_misto_junta_os_animados_numa_etapa_de_placa(tmp_path, clipe_sintetico):
    projeto, fonte = _fonte(clipe_sintetico)
    oferta = _oferta(projeto, _foto(tmp_path / "pote.png", "smptebars"))
    selo = _arquivo(projeto, _foto(tmp_path / "selo.png", "color=c=white", "60x60"))
    job_id = _criar(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico,
                                            _plano_misto(oferta, selo), teto_placa_usd=0.9))
    with session_scope() as session:
        t = _tarefas(session, job_id)
        placa = [x for x in t.values() if x.capability == Cap.ANIMATE_BASE]
        assert [x.key for x in placa] == ["placa/animar"]  # UMA sessão para o trabalho
        placa = placa[0]
        assert [g["task"] for g in placa.inputs["guias"]] == ["bloco/fala/t000/recortar",
                                                               "bloco/mao/t002/recortar"]
        assert [i["task"] for i in placa.inputs["imagens"]] == ["bloco/fala/t000/quadro-chave",
                                                                 "bloco/mao/t002/quadro-chave"]
        assert placa.params["tomadas"][0]["chave"] == "fala_t000"
        assert placa.params["qualidade"] == "padrao" and placa.params["teto_placa_usd"] == 0.9
        assert (placa.params["largura_saida"], placa.params["altura_saida"]) == (216, 384)
        assert placa.params["fonte"]["id"] == fonte and placa.params["blocos"] == ["fala", "mao"]
        assert "voz_alvo" in placa.inputs  # a fala do trecho vira a voz do personagem
        for bloco in ("fala", "mao"):
            quadro = t[f"bloco/{bloco}/t00{0 if bloco == 'fala' else 2}/quadro-chave"]
            assert quadro.gate  # o dono aprova a imagem-base antes de gastar placa
            assert quadro.capability == Cap.KEYFRAME and quadro.key in placa.depends_on
        # produto na mão: as fotos do produto vão para a imagem-base; a fala não tem produto
        mao = t["bloco/mao/t002/quadro-chave"]
        foto = ofertas.snapshot(session, oferta, projeto)["material"][0]["artifact"]
        assert mao.inputs["produto"] == [{"artifact": foto}]
        fala = t["bloco/fala/t000/quadro-chave"]
        assert "produto" not in fala.inputs
        assert fala.params["instrucao"] == "sorrindo, luz de janela"
        # os grátis continuam iguais e a ordem final é a do plano
        assert t["bloco/abre"].capability == Cap.COMPOSE_BLOCKS
        final = t["final/montar-blocos"]
        assert final.inputs["blocos"] == [
            {"task": "bloco/abre", "output": "video"},
            {"task": "placa/animar", "output": "video_fala_t000"},
            {"task": "bloco/apoio", "output": "video"},
            {"task": "placa/animar", "output": "video_mao_t002"},
        ]
        assert final.inputs["imagens"] == [{"artifact": selo}]
        assert final.params["procedencia"]["gerado_por_ia"] is True
        assert final.params["procedencia"]["blocos_gerados_por_ia"] == ["fala", "mao"]
        assert not any(x.capability == Cap.CONFORM for x in t.values())  # nada do som original
        # a placa vem depois de todas as imagens-base e antes da montagem
        ordem = list(t)
        assert ordem.index("placa/animar") < ordem.index("final/montar-blocos")


def test_bloco_com_varias_tomadas_e_trecho(tmp_path, clipe_sintetico):
    projeto, fonte = _fonte(clipe_sintetico)
    plano = {"global": {"qualidade": "rascunho", **PEQUENO}, "blocos": [
        {"id": "duas", "tipo": "fala_para_camera", "duracao_s": 3.5, "fonte": {"tomadas": [0, 1]}},
        {"id": "pedaco", "tipo": "fala_para_camera", "duracao_s": 1,
         "fonte": {"trecho": [4.2, 5.4]}},
    ]}  # fmt: skip
    job_id = _criar(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico, plano, voz=False))
    with session_scope() as session:
        t = _tarefas(session, job_id)
        cola = t["bloco/duas"]
        assert cola.capability == Cap.CONCAT and cola.depends_on == ["placa/animar"]
        assert [p["output"] for p in cola.inputs["partes"]] == ["video_duas_t000",
                                                                "video_duas_t001"]
        assert t["bloco/pedaco/trecho/recortar"].params == {"start": 4.2, "end": 5.4}
        placa = t["placa/animar"]
        assert placa.params["qualidade"] == "rascunho" and "voz_alvo" not in placa.inputs
        assert [x["chave"] for x in placa.params["tomadas"]] == ["duas_t000", "duas_t001",
                                                                 "pedaco_trecho"]
        assert t["final/montar-blocos"].inputs["blocos"] == [
            {"task": "bloco/duas", "output": "video"},
            {"task": "placa/animar", "output": "video_pedaco_trecho"}]  # fmt: skip


def test_provedor_padrao_da_imagem_base_so_com_bloco_animado():
    animado = {"blocos": [{"tipo": "fala_para_camera", "duracao_s": 1}]}
    gratis = {"blocos": [{"tipo": "cartela_de_texto", "duracao_s": 1}]}
    receita = recipes.get_recipe("blocos")
    assert receita.provedores_padrao is not None
    assert receita.provedores_padrao({"plano": animado}) == recipes._provedores_da_modelar(
        {"motor_video": "placa"})  # o laço de qualidade, como a modelar na placa
    assert receita.provedores_padrao({"plano": gratis}) == {}
    assert receita.provedores_padrao({"plano": "{quebrado"}) == {}


# ---------------------------------------------------------------- recusas claras


@pytest.mark.parametrize(
    ("bloco", "trecho"),
    [
        ({"tipo": "produto_na_mao", "duracao_s": 2, "fonte": {"tomadas": [0]}},
         "o produto na mão precisa do produto"),
        ({"tipo": "fala_para_camera", "duracao_s": 2}, "aponte as tomadas"),
        ({"tipo": "fala_para_camera", "duracao_s": 2, "fonte": {"material": "art_x"}},
         "não usa 'material'"),
        ({"tipo": "fala_para_camera", "duracao_s": 2, "fonte": {"roteiro": "Oi", "tomadas": [0]}},
         "não roteiro"),
        ({"tipo": "fala_para_camera", "duracao_s": 2, "fonte": {"tomadas": [0]},
          "elementos": {"voz": "x"}}, "elementos.voz"),
    ],
)  # fmt: skip
def test_erros_do_plano_em_portugues(bloco, trecho):
    with pytest.raises(pl.PlanoInvalido, match=trecho):
        pl.normalizar({"blocos": [bloco]})


def test_recusas_na_criacao(tmp_path, clipe_sintetico):
    projeto, fonte = _fonte(clipe_sintetico)
    base = {"global": PEQUENO}

    def plano(**bloco):
        return base | {"blocos": [{"id": "f", "tipo": "fala_para_camera", "duracao_s": 1.5,
                                   "fonte": {"tomadas": [0]}} | bloco]}  # fmt: skip

    # sem voz no padrão: diz como mandar a amostra ou usar o rascunho
    with pytest.raises(ValueError, match="não há amostra de voz"):
        _criar(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico, plano(), voz=False))
    # o bloco dura mais que o trecho de origem
    with pytest.raises(ValueError, match="use duracao_s até"):
        _criar(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico,
                                       plano(duracao_s=9), voz=False))  # fmt: skip
    # sem personagem, referência nem instrução: não há de quem fazer a imagem-base
    with pytest.raises(ValueError, match="não há de quem"):
        _criar(projeto, fonte, {"plano": base | {"global": {"qualidade": "rascunho"}} | {
            "blocos": plano()["blocos"]}})
    # sem vídeo de origem
    with pytest.raises(ValueError, match="precisa do vídeo de origem"):
        _criar(projeto, None, _params(projeto, tmp_path, clipe_sintetico, plano(), voz=False))
    # oferta só com vídeo: a imagem-base precisa de foto do produto
    with session_scope() as session:
        oferta = ofertas.criar(session, services.get_project(session, projeto),
                               {"nome": "Só vídeo", "tipo": "produto_fisico"})  # fmt: skip
        ofertas.adicionar_material(session, oferta.id, ffmpeg.synth_test_clip(
            tmp_path / "v.mp4", seconds=1.0, cuts=0), origem="proprio")
        oferta_id = oferta.id
    with pytest.raises(ValueError, match="não tem foto do produto"):
        _criar(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico, plano(
            tipo="produto_na_mao", elementos={"produto": oferta_id})))
    # rascunho sem voz passa (sai mudo, como a modelar)
    rascunho = _params(projeto, tmp_path, clipe_sintetico,
                       base | {"global": {"qualidade": "rascunho"}, "blocos": plano()["blocos"]},
                       voz=False)  # fmt: skip
    assert _criar(projeto, fonte, rascunho)


def test_cenario_da_biblioteca_e_descricao_escrita(tmp_path, clipe_sintetico):
    from fabrica import referencias

    projeto, fonte = _fonte(clipe_sintetico)
    with session_scope() as session:
        p = session.get(Project, projeto)
        item = referencias.adicionar(session, p, "cenario", _foto(tmp_path / "sala.png"), "sala")
        cenario, art = item.id, item.artifact_id
        roupa_errada = referencias.adicionar(session, p, "roupa", _foto(tmp_path / "r.png"),
                                             "camisa").id  # fmt: skip
    bloco = {"id": "f", "tipo": "fala_para_camera", "duracao_s": 1.5, "fonte": {"tomadas": [0]},
             "elementos": {"cenario": cenario, "roupa": "camiseta azul lisa"}}  # fmt: skip
    plano = {"global": {"qualidade": "rascunho", **PEQUENO}, "blocos": [bloco]}
    job_id = _criar(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico, plano, voz=False))
    with session_scope() as session:
        quadro = _tarefas(session, job_id)["bloco/f/t000/quadro-chave"]
        assert quadro.inputs["cenario"] == [{"artifact": art}]
        assert quadro.params["roupa"] == "camiseta azul lisa"
    bloco["elementos"] = {"cenario": roupa_errada}
    with pytest.raises(ValueError, match="é de roupa, e aqui vai uma de cenario"):
        _criar(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico, plano, voz=False))


# ---------------------------------------------------------------- trava de terceiros


def test_trava_de_terceiros_vale_para_o_bloco_animado(tmp_path, clipe_sintetico):
    projeto, fonte = _fonte(clipe_sintetico, Rights.REFERENCE)
    plano = {"global": {"qualidade": "rascunho", **PEQUENO}, "blocos": [
        {"id": "f", "tipo": "fala_para_camera", "duracao_s": 1.5, "fonte": {"tomadas": [0]}}]}
    params = _params(projeto, tmp_path, clipe_sintetico, plano, voz=False)
    with pytest.raises(ValueError, match="trava deste projeto está fechada"):
        _criar(projeto, fonte, params)
    # bloco grátis com a mesma fonte não manda nada para fora: segue permitido (só marcado)
    gratis = {"global": PEQUENO, "blocos": [
        {"id": "a", "tipo": "b_roll", "duracao_s": 1, "fonte": {"tomadas": [0]}}]}
    assert _criar(projeto, fonte, {"plano": gratis})
    # trava aberta só para placa alugada: a placa de verdade passa; a imagem-base local também
    with session_scope() as session:
        procedencia.mudar_nivel_terceiros(session, session.get(Project, projeto), "placa_alugada",
                                          "autorizo no teste, só o trecho", por="teste")
    job_id = _criar(projeto, fonte, params, {Cap.KEYFRAME: "simulado",
                                             Cap.ANIMATE_BASE: "runpod-placa-wan-animate2"})
    with session_scope() as session:
        t = _tarefas(session, job_id)
        assert t["placa/animar"].provider_override == "runpod-placa-wan-animate2"
        proc = t["final/montar-blocos"].params["procedencia"]
        assert proc["blocos_de_terceiros"] == ["f"] and proc["terceiros"] is True
        # só o recorte da tomada sai, nunca a fonte inteira (K25b)
        fonte_art = session.get(Job, job_id).source.artifact_id
        assert {"artifact": fonte_art} not in t["placa/animar"].inputs["guias"]


# ---------------------------------------------------------------- custo antes de gerar


def test_estimativa_inclui_imagens_base_e_placa_por_nivel(tmp_path, clipe_sintetico):
    from fabrica.api import app

    api = TestClient(app)
    projeto, fonte = _fonte(clipe_sintetico)
    voz = _arquivo(projeto, _wav(tmp_path / "alvo.wav"))
    with session_scope() as session:
        slug = session.get(Project, projeto).slug
    totais = {}
    for nivel in ("rascunho", "padrao"):
        plano = {"global": {"qualidade": nivel, **PEQUENO}, "blocos": [
            {"id": "abre", "tipo": "cartela_de_texto", "duracao_s": 1, "texto": {"tela": "Oi"}},
            {"id": "f", "tipo": "fala_para_camera", "duracao_s": 1.5, "fonte": {"tomadas": [0]},
             "instrucao": "camiseta azul"},
            {"id": "g", "tipo": "fala_para_camera", "duracao_s": 1.5, "fonte": {"tomadas": [1]},
             "instrucao": "camiseta azul"},
        ]}  # fmt: skip
        resp = api.post("/api/trabalhos/estimar", json={
            "fonte_id": fonte, "projeto": slug, "receita": "blocos",
            "params": {"plano": plano, "voz_alvo_artifact": voz},
            "provedores": {Cap.ANIMATE_BASE: "runpod-placa-wan-animate2"},
        })  # fmt: skip
        assert resp.status_code == 200, resp.text
        est = resp.json()
        etapas = {e["capacidade"]: e for e in est["etapas"]}
        assert etapas[Cap.KEYFRAME]["quantidade"] == 2  # uma imagem-base por trecho animado
        assert etapas[Cap.KEYFRAME]["pago"] and etapas[Cap.KEYFRAME]["usd_total"] > 0
        assert etapas[Cap.ANIMATE_BASE]["quantidade"] == 1  # uma sessão de placa
        assert etapas[Cap.ANIMATE_BASE]["pago"] and etapas[Cap.ANIMATE_BASE]["usd_total"] > 0
        totais[nivel] = est["total_usd"]
    assert totais["rascunho"] < totais["padrao"]


# ---------------------------------------------------------------- o fio no motor (simulado)


def test_fio_simulado_animados_e_gratis_no_mesmo_video(tmp_path, clipe_sintetico):
    projeto, fonte = _fonte(clipe_sintetico)
    oferta = _oferta(projeto, _foto(tmp_path / "pote.png", "smptebars"))
    selo = _arquivo(projeto, _foto(tmp_path / "selo.png", "color=c=white", "60x60"))
    job_id = _criar(projeto, fonte, _params(projeto, tmp_path, clipe_sintetico,
                                            _plano_misto(oferta, selo)))
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        t = _tarefas(session, job_id)
        assert t["placa/animar"].attempts == []  # nada de placa antes de aprovar
        engine.approve_task(session, job_id)
    estado = engine.run_job(job_id)
    with session_scope() as session:
        t = _tarefas(session, job_id)
        erros = {k: x.last_attempt.error for k, x in t.items()
                 if x.last_attempt is not None and x.last_attempt.error}
        assert estado == Status.DONE, erros
        placa = t["placa/animar"].last_good_attempt
        assert placa.evidence == Evidence.SIMULATED and placa.cost_usd == 0
        assert {"video_fala_t000", "video_mao_t002"} <= set(placa.outputs)
        final = t["final/montar-blocos"].last_good_attempt
        assert final.cost_basis["selo_ia"] == "sim"
        assert [b["id"] for b in final.cost_basis["blocos"]] == ["abre", "fala", "apoio", "mao"]
        assert final.cost_basis["sobreposicoes"][0]["bloco"] == 2  # por cima do bloco animado
        assert final.cost_basis["textos_de_tela"] == 1  # "Eu testei" sobre o bloco animado
        video = artifacts.local_path(session.get(Artifact, final.outputs["video"]))
        info = ffmpeg.probe(video)
        assert info.duration == pytest.approx(5.6, abs=0.2)
        assert (info.width, info.height) == (216, 384) and info.has_audio
        resumo = engine.summarize(session, job_id)
        assert resumo.delivered == "final/montar-blocos"
        assert engine.worst_evidence(resumo) == Evidence.SIMULATED  # nunca parece real


def test_tipo_placa_registrado_como_pago():
    from fabrica import blocos

    for tipo in tipo_placa.ANIMADOS:
        t = blocos.obter(tipo)
        assert t.construido and not t.gratis
    publicos = {t["id"]: t for t in blocos.lista_publica()}
    assert publicos["produto_na_mao"]["gratis"] is False

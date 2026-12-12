"""Receita `blocos` (fatia F3): tipos grátis + motor de verdade com material sintético.

Ponta a ponta: projeto → oferta com foto → trabalho com um plano de 4 blocos (cartela → close
do produto com imagem por cima → tela de aplicativo → antes e depois) → executa → um vídeo com
a duração somada. Também: procedência de terceiros, recusas claras e o acabamento com música.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import fabrica.receitas_blocos  # noqa: F401 - registra a receita (no servidor: formatos.py)
from fabrica import artifacts, catalog, engine, ofertas, procedencia, recipes, services
from fabrica.db import Artifact, Evidence, Job, Rights, Status, session_scope
from fabrica.media import ffmpeg
from fabrica.providers import get_provider
from fabrica.providers.base import Cap

PEQUENO = {"largura": 216, "altura": 384, "fps": 15}



@pytest.fixture(autouse=True)
def sem_baixar_fontes(monkeypatch: pytest.MonkeyPatch):
    """Teste nunca usa a rede: estilo com fonte livre cai para a fonte do sistema."""
    from fabrica.media import estilos_loja

    monkeypatch.setattr(estilos_loja, "garantir_fontes",
                        lambda estilo: (not estilo.arquivos, "teste: sem baixar fontes"))

def _foto(destino: Path, fonte: str = "testsrc2", tamanho: str = "360x640") -> Path:
    junta = ":" if "=" in fonte else "="
    ffmpeg._ffmpeg("-f", "lavfi", "-i", f"{fonte}{junta}size={tamanho}:rate=1", "-frames:v", "1",
                   str(destino))  # fmt: skip
    return destino


def _projeto(nome: str) -> str:
    with session_scope() as session:
        return services.create_project(session, nome).id


def _arquivo_do_projeto(projeto: str, caminho: Path, *, terceiros: bool = False) -> str:
    """Como a biblioteca faz: o arquivo entra no depósito com a origem do projeto."""
    with session_scope() as session:
        art = artifacts.put_file(session, caminho)
        procedencia.registrar(session, art, projeto=projeto, de="biblioteca",
                              referencia=terceiros, evidencia=Evidence.EXTERNAL)  # fmt: skip
        return art.id


def _oferta(projeto: str, arquivos: list[Path], origem: str = "proprio") -> str:
    with session_scope() as session:
        p = services.get_project(session, projeto)
        oferta = ofertas.criar(session, p, {"nome": "Garrafa térmica", "tipo": "produto_fisico"})
        for arquivo in arquivos:
            ofertas.adicionar_material(session, oferta.id, arquivo, origem=origem)
        return oferta.id


def _criar(projeto: str, plano: dict, source_id: str | None = None) -> str:
    with session_scope() as session:
        return engine.create_job(session, project_id=projeto, source_id=source_id,
                                 recipe_id="blocos", params={"plano": plano}).id  # fmt: skip


def _rodar(job_id: str) -> None:
    """Executa e, se algo falhar, mostra o erro de cada etapa."""
    estado = engine.run_job(job_id)
    if estado != Status.DONE:
        with session_scope() as session:
            erros = {t.key: t.last_attempt.error for t in session.get(Job, job_id).tasks
                     if t.last_attempt is not None and t.last_attempt.error}
        pytest.fail(f"o trabalho terminou '{estado}': {erros}")


def _tarefas(session, job_id: str) -> dict:
    return {t.key: t for t in session.get(Job, job_id).tasks}


def _caminho(session, artifact_id: str) -> Path:
    return artifacts.local_path(session.get(Artifact, artifact_id))


def test_catalogo_tem_campeao_local_e_gratis_para_blocos():
    entrada = catalog.choose(Cap.COMPOSE_BLOCKS)
    assert entrada.id == "ffmpeg-blocos" and entrada.provider == "ffmpeg"
    assert entrada.raw["custo"]["tipo"] == "cpu-local"
    assert not getattr(get_provider(entrada.provider), "metered", False)
    assert not getattr(get_provider(entrada.provider), "externo", False)
    assert "blocos" in {r.id for r in recipes.all_recipes()}
    assert "final/montar-blocos" in recipes.DELIVERY_ORDER


def test_ponta_a_ponta_quatro_blocos_com_sobreposicao(tmp_path):
    projeto = _projeto("Blocos ponta a ponta")
    oferta = _oferta(projeto, [_foto(tmp_path / "garrafa.png", "smptebars")])
    selo = _arquivo_do_projeto(projeto, _foto(tmp_path / "selo.png", "color=c=white", "60x60"))
    app = ffmpeg.synth_test_clip(tmp_path / "app.mp4", seconds=3.0, cuts=1)
    app_id = _arquivo_do_projeto(projeto, app)
    antes = _arquivo_do_projeto(projeto, _foto(tmp_path / "antes.png", "color=c=0x553322"))
    depois = _arquivo_do_projeto(projeto, ffmpeg.synth_test_clip(tmp_path / "depois.mp4",
                                                                 seconds=2.0, cuts=0))
    plano = {
        "formato": "ugc",
        "global": {"estilo": "classico", "chamada": "Link na bio", **PEQUENO},
        "blocos": [
            {"id": "abre", "tipo": "cartela_de_texto", "duracao_s": 2,
             "texto": {"tela": "Você está guardando café errado"},
             "estilo": {"fundo": "#14141F,#E94560", "entrada": "pop"}},
            {"id": "produto", "tipo": "close_do_produto", "duracao_s": 3,
             "elementos": {"produto": oferta}, "texto": {"tela": "Mantém quente 12 h"},
             "estilo": {"transicao": "fusao", "camera": "aproximar", "legenda": "impacto"},
             "sobreposicoes": [{"imagem": selo, "de_s": 0.5, "ate_s": 2.5,
                                "posicao": "canto_direito"}]},
            {"id": "app", "tipo": "tela_de_aplicativo", "duracao_s": 2.5,
             "fonte": {"material": app_id}, "estilo": {"quadro": "celular"}},
            {"id": "resultado", "tipo": "antes_e_depois", "duracao_s": 3,
             "fonte": {"material": [antes, depois]},
             "estilo": {"comparacao": "cortina", "transicao": "fusao"}},
        ],
    }  # fmt: skip
    job_id = _criar(projeto, plano)
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        assert list(tarefas) == ["bloco/abre", "bloco/produto", "bloco/app", "bloco/resultado",
                                 "final/montar-blocos"]  # fmt: skip
        final = tarefas["final/montar-blocos"]
        assert final.capability == Cap.COMPOSE_BLOCKS
        assert final.inputs["imagens"] == [{"artifact": selo}]
        assert final.params["procedencia"]["terceiros"] is False
        assert tarefas["bloco/produto"].params["materiais_info"][0]["de_onde"].startswith(
            "oferta")
    _rodar(job_id)
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        for chave, duracao in (("bloco/abre", 2), ("bloco/produto", 3), ("bloco/app", 2.5),
                               ("bloco/resultado", 3)):  # fmt: skip
            tentativa = tarefas[chave].last_good_attempt
            assert tentativa.evidence == Evidence.DETERMINISTIC and tentativa.cost_usd == 0
            assert tentativa.provider == "ffmpeg"
            assert tentativa.cost_basis["tipo"] == "cpu-local"
            info = ffmpeg.probe(_caminho(session, tentativa.outputs["video"]))
            assert info.duration == pytest.approx(duracao, abs=0.1), chave
            assert (info.width, info.height) == (216, 384)
        assert tarefas["bloco/app"].last_good_attempt.cost_basis["quadro"] == "celular"
        assert tarefas["bloco/resultado"].last_good_attempt.cost_basis["comparacao"] == "cortina"
        final = tarefas["final/montar-blocos"].last_good_attempt
        assert final.evidence == Evidence.DETERMINISTIC and final.cost_usd == 0
        basis = final.cost_basis
        assert basis["duracao_final_s"] == 10.5
        assert basis["selo_ia"].startswith("não precisa")
        assert [b["id"] for b in basis["blocos"]] == ["abre", "produto", "app", "resultado"]
        assert basis["sobreposicoes"][0]["bloco"] == 2
        video = _caminho(session, final.outputs["video"])
        info = ffmpeg.probe(video)
        assert info.duration == pytest.approx(10.5, abs=0.15)
        assert (info.width, info.height) == (216, 384) and info.has_audio
        relatorio = json.loads(_caminho(session, final.outputs["blocos"]).read_text("utf-8"))
        assert relatorio["formato"] == "ugc"
        assert engine.summarize(session, job_id).delivered == "final/montar-blocos"


def test_material_de_terceiros_fica_marcado_no_trabalho_e_no_video(tmp_path):
    projeto = _projeto("Blocos terceiros")
    oferta = _oferta(projeto, [_foto(tmp_path / "foto.png")], origem="terceiros")
    plano = {"global": PEQUENO, "blocos": [
        {"id": "apoio", "tipo": "b_roll", "duracao_s": 1, "elementos": {"produto": oferta}},
        {"id": "texto", "tipo": "cartela_de_texto", "duracao_s": 1, "texto": {"tela": "Oi"}},
    ]}  # fmt: skip
    job_id = _criar(projeto, plano)
    with session_scope() as session:
        params = _tarefas(session, job_id)["final/montar-blocos"].params["procedencia"]
        assert params["terceiros"] is True and params["blocos_de_terceiros"] == ["apoio"]
        assert "terceiros" in params["aviso"]
        assert _tarefas(session, job_id)["bloco/apoio"].params["terceiros"] is True
    _rodar(job_id)
    with session_scope() as session:
        final = _tarefas(session, job_id)["final/montar-blocos"].last_good_attempt
        assert final.cost_basis["procedencia"]["terceiros"] is True
        origens = procedencia.origens(session, final.outputs["video"])
        assert procedencia.descende_de_referencia(origens)  # o vídeo final carrega terceiros


def test_tomadas_e_trecho_do_video_de_origem(tmp_path):
    projeto = _projeto("Blocos tomadas")
    clipe = ffmpeg.synth_test_clip(tmp_path / "origem.mp4", seconds=6.0, cuts=2)
    with session_scope() as session:
        fonte = services.import_source(session, services.get_project(session, projeto), clipe,
                                       rights=Rights.REFERENCE)  # fmt: skip
        fonte_id, n = fonte.id, len(fonte.shots)
    assert n >= 2
    plano = {"global": PEQUENO, "blocos": [
        {"id": "t", "tipo": "b_roll", "duracao_s": 2, "fonte": {"tomadas": [0, 1]}},
        {"id": "r", "tipo": "close_do_produto", "duracao_s": 1, "fonte": {"trecho": [4, 5]}},
    ]}  # fmt: skip
    job_id = _criar(projeto, plano, fonte_id)
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        info = tarefas["bloco/t"].params["materiais_info"]
        assert [m["de_onde"] for m in info] == ["tomada 0", "tomada 1"]
        assert all(m["terceiros"] for m in info)  # fonte "referência" = terceiros
        assert tarefas["bloco/r"].params["materiais_info"][0]["inicio"] == 4.0
        assert tarefas["final/montar-blocos"].params["procedencia"]["blocos_de_terceiros"] == [
            "t", "r"]  # fmt: skip
    with pytest.raises(ValueError, match=r"tomada\(s\) \[9\] não existe"):
        _criar(projeto, {"blocos": [{"tipo": "b_roll", "duracao_s": 1,
                                     "fonte": {"tomadas": [9]}}]}, fonte_id)  # fmt: skip
    with pytest.raises(ValueError, match="não tem vídeo de origem"):
        _criar(projeto, {"blocos": [{"tipo": "b_roll", "duracao_s": 1,
                                     "fonte": {"trecho": [0, 1]}}]})  # fmt: skip


def test_recusas_claras_na_criacao(tmp_path):
    projeto = _projeto("Blocos recusas")
    outro = _projeto("Outro projeto")
    de_outro = _arquivo_do_projeto(outro, _foto(tmp_path / "outro.png", "color=c=red"))
    video = _arquivo_do_projeto(projeto, ffmpeg.synth_test_clip(tmp_path / "v.mp4", seconds=1.0,
                                                                cuts=0))  # fmt: skip
    cartela = {"tipo": "cartela_de_texto", "duracao_s": 2, "texto": {"tela": "Oi"}}
    casos = [
        ({"blocos": [cartela, {"tipo": "cena_gerada", "duracao_s": 2}]},
         "ainda não foi construído"),
        ({"blocos": [{"tipo": "b_roll", "duracao_s": 1, "fonte": {"material": "art_nada"}}]},
         "não existe no depósito"),
        ({"blocos": [{"tipo": "b_roll", "duracao_s": 1, "fonte": {"material": de_outro}}]},
         "é de outro projeto"),
        ({"blocos": [{**cartela, "sobreposicoes": [{"imagem": video, "de_s": 0, "ate_s": 1}]}]},
         "é um vídeo; use uma imagem"),
        ({"blocos": [{"tipo": "b_roll", "duracao_s": 1, "elementos": {"produto": "of_nada"}}]},
         "oferta 'of_nada'"),
        ({"global": {"trilha": str(tmp_path / "nao_existe.mp3")}, "blocos": [cartela]},
         "não achei a música"),
        ({"blocos": []}, "pelo menos um bloco"),
    ]  # fmt: skip
    for plano, trecho in casos:
        with pytest.raises(ValueError, match=trecho):
            _criar(projeto, plano)
    with pytest.raises(ValueError, match="mande o plano"), session_scope() as session:
        engine.create_job(session, project_id=projeto, source_id=None, recipe_id="blocos",
                          params={})  # fmt: skip


def test_musica_liga_o_acabamento_de_som_que_ja_existe(tmp_path):
    projeto = _projeto("Blocos com música")
    musica = tmp_path / "musica.wav"
    ffmpeg._ffmpeg("-f", "lavfi", "-t", "2", "-i", "sine=frequency=300:sample_rate=48000",
                   str(musica))  # fmt: skip
    plano = {"global": {"trilha": str(musica)},
             "blocos": [{"tipo": "cartela_de_texto", "duracao_s": 2, "texto": {"tela": "Oi"}}]}
    job_id = _criar(projeto, plano)
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        assert list(tarefas) == ["bloco/b1", "final/montar-blocos", "final/som"]
        som = tarefas["final/som"]
        assert som.capability == Cap.AUDIO_MASTER
        assert som.params["trilha"] == str(musica)
        assert som.inputs["video"] == {"task": "final/montar-blocos", "output": "video"}


def test_exemplo_da_receita_e_um_plano_valido_na_forma():
    from fabrica.blocos import plano as pl
    from fabrica.receitas_blocos import exemplo

    plano = pl.normalizar(exemplo())
    assert pl.duracao_total(plano) == 11.0
    assert [b["tipo"] for b in plano["blocos"]] == [
        "cartela_de_texto", "close_do_produto", "tela_de_aplicativo", "antes_e_depois"]

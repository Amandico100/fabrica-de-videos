"""Fidelidade da expressão no quadro-chave: recorte do rosto original como referência.

Tudo sem rede: o detector é trocado por um falso quando o teste precisa de um rosto achado
(os modelos reais não ficam na pasta de dados dos testes), e a OpenAI é a falsa de
`test_openai_imagem`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from test_openai_imagem import _ctx, _enviado, _multipart, _png, oa  # noqa: F401

from fabrica import api as api_mod
from fabrica import engine, procedencia, recipes, services
from fabrica.config import REPO_ROOT
from fabrica.db import Evidence, Job, Rights, Status, session_scope
from fabrica.media import ffmpeg, rosto
from fabrica.providers import get_provider
from fabrica.providers.base import Cap, NotCharged, RunContext

QUADRO_FALSO = {Cap.KEYFRAME: "openai-quadro", Cap.REPLACE_CHARACTER: "simulado"}


class DetectorFalso:
    """Acha um "rosto" quadrado no meio da imagem (1/4 do menor lado)."""

    versao = "detector falso de teste"

    def rosto(self, imagem):
        h, w = imagem.shape[:2]
        lado = min(w, h) / 4
        linha = np.zeros(15, np.float32)
        linha[:4] = [(w - lado) / 2, (h - lado) / 2, lado, lado]
        linha[14] = 0.99
        return linha


class SemRosto:
    versao = "detector falso sem rosto"

    def rosto(self, imagem):
        return None


_FONTE = type("F", (), {"artifact_id": "art_fonte",
                        "probe": {"width": 360, "height": 640, "fps": 30}})()


class _JobFalso:
    def __init__(self, params: dict) -> None:
        self.params = params


def _job(session, clipe: Path, tmp_path: Path, *, rights=Rights.LICENSED, **params) -> str:
    project = services.create_project(session, "Expressão")
    source = services.import_source(session, project, clipe, rights=rights)
    mestre = _enviado(session, _png(tmp_path / "lia.png", 512, 512), project.id)
    job = engine.create_job(
        session,
        project_id=project.id,
        source_id=source.id,
        recipe_id="modelar",
        params={"tomadas": [0], "referencia_artifact": mestre} | params,
        provider_overrides=QUADRO_FALSO,
    )
    return job.id


class _Visto:
    """Retrato da etapa e da última tentativa (fora da sessão do banco)."""

    def __init__(self, tarefa) -> None:
        self.status = tarefa.status
        self.error = getattr(tarefa, "error", None)
        tentativa = tarefa.last_attempt
        self.attempt = None
        if tentativa is not None:
            self.attempt = type("A", (), {
                "outputs": dict(tentativa.outputs or {}), "evidence": tentativa.evidence,
                "cost_usd": tentativa.cost_usd, "cost_basis": dict(tentativa.cost_basis or {}),
                "error": tentativa.error,
            })()  # fmt: skip


def _tarefa(job_id: str, chave: str) -> _Visto:
    with session_scope() as session:
        return _Visto(next(t for t in session.get(Job, job_id).tasks if t.key == chave))


# ---------------------------------------------------------------- plano


def test_plano_da_modelar_recorta_o_rosto_antes_do_quadro_chave():
    job = _JobFalso({"referencia_artifact": "art_lia"})
    shot = type("S", (), {"index": 0, "id": "shot_0", "start": 0.0, "end": 2.0, "meta": {}})()
    source = _FONTE
    specs = {s.key: s for s in recipes._plan_modelar(job, source, [shot])}
    recorte, chave = specs["t000/rosto-original"], specs["t000/quadro-chave"]
    assert recorte.capability == Cap.FACE_CROP
    assert recorte.inputs == {"imagem": {"task": "t000/quadro0", "output": "imagem"}}
    assert chave.inputs["expressao"] == {
        "task": "t000/rosto-original", "output": "imagem", "opcional": "sim"
    }  # fmt: skip
    assert "t000/rosto-original" in chave.depends_on
    # desligado, ou sem personagem: nenhum recorte (a pessoa do vídeo fica)
    job.params = {"referencia_artifact": "art_lia", "referencia_expressao": False}
    assert "t000/rosto-original" not in {s.key for s in recipes._plan_modelar(job, source, [shot])}
    job.params = {"instrucao": "trocar a camisa"}
    sem = {s.key: s for s in recipes._plan_modelar(job, source, [shot])}
    assert "t000/rosto-original" not in sem and "expressao" not in sem["t000/quadro-chave"].inputs


def test_catalogo_tem_a_capacidade_com_provedor_local():
    from fabrica import catalog

    entrada = catalog.choose(Cap.FACE_CROP)
    assert entrada.provider == "opencv-local" and entrada.id == "opencv-yunet-recorte-rosto"
    assert (entrada.raw.get("custo") or {}).get("tipo") == "cpu-local"
    assert not getattr(get_provider(entrada.provider), "externo", False)


# ---------------------------------------------------------------- pedido da OpenAI


def test_pedido_leva_o_recorte_rotulado_depois_do_personagem(oa, tmp_path):  # noqa: F811
    quadro = _png(tmp_path / "quadro.png", 360, 640)
    lia = _png(tmp_path / "lia.png", 512, 512)
    recorte = _png(tmp_path / "rosto_original.png", 512, 512)
    roupa = _png(tmp_path / "roupa.png", 512, 512)
    ctx = _ctx(tmp_path, Cap.KEYFRAME,
               {"quadro": quadro, "personagem": [lia], "expressao": recorte, "roupa": roupa})
    resultado = get_provider("openai-quadro").run(ctx)
    campos, imagens = _multipart(oa.ultimo)
    assert [i[0] for i in imagens] == ["quadro.png", "lia.png", "rosto_original.png", "roupa.png"]
    prompt = campos["prompt"]
    assert "Image 3 — EXPRESSION REFERENCE" in prompt
    assert "Image 3 is the EXPRESSION REFERENCE" in prompt and "which teeth are visible" in prompt
    assert "never the identity" in prompt and "come from Image 2" in prompt
    assert "Take ONLY the identity from Image 2: ignore the facial expression" in prompt
    assert "Image 1 and its close-up in Image 3" in prompt
    assert "outfit shown in Image 4" in prompt and "Do not zoom in" in prompt
    assert "correction below" not in prompt  # sem pedido de correção, sem a frase
    # dentes: a abertura vem do original, os dentes são do personagem (nunca os do original)
    assert "the teeth themselves belong to Image 2" in prompt
    assert "never copied from the person in Image 1 or from Image 3" in prompt
    assert "no gap between the front teeth" in prompt
    papeis = [r["papel"] for r in resultado.cost_basis["imagens"]]
    assert papeis == ["quadro", "personagem", "expressao", "roupa"]


def test_sem_recorte_o_pedido_sai_como_antes(oa, tmp_path):  # noqa: F811
    quadro, lia = _png(tmp_path / "quadro.png"), _png(tmp_path / "lia.png", 512, 512)
    get_provider("openai-quadro").run(
        _ctx(tmp_path, Cap.KEYFRAME, {"quadro": quadro, "personagem": [lia]})
    )
    campos, imagens = _multipart(oa.ultimo)
    assert len(imagens) == 2 and "EXPRESSION REFERENCE" not in campos["prompt"]
    assert "comes from Image 1:" in campos["prompt"]
    assert "never copied from the person in Image 1:" in campos["prompt"]


def test_dentes_do_personagem_podem_vir_descritos(oa, tmp_path):  # noqa: F811
    quadro, lia = _png(tmp_path / "quadro.png"), _png(tmp_path / "lia.png", 512, 512)
    get_provider("openai-quadro").run(_ctx(
        tmp_path, Cap.KEYFRAME, {"quadro": quadro, "personagem": [lia]},
        dentes="small natural teeth, slightly warm white.",
    ))  # fmt: skip
    prompt = _multipart(oa.ultimo)[0]["prompt"]
    assert "Image 1: small natural teeth, slightly warm white. Keep them" in prompt
    assert "no gap between the front teeth" not in prompt


def test_sem_personagem_o_recorte_nao_vai(oa, tmp_path):  # noqa: F811
    quadro, recorte = _png(tmp_path / "quadro.png"), _png(tmp_path / "r.png", 512, 512)
    get_provider("openai-quadro").run(_ctx(
        tmp_path, Cap.KEYFRAME, {"quadro": quadro, "expressao": recorte}, instrucao="camisa azul"
    ))  # fmt: skip
    assert len(_multipart(oa.ultimo)[1]) == 1
    assert "Teeth:" not in _multipart(oa.ultimo)[0]["prompt"]  # a pessoa do vídeo fica como é


def test_recorte_conta_no_limite_de_16(oa, tmp_path):  # noqa: F811
    quadro, rec = _png(tmp_path / "q.png"), _png(tmp_path / "r.png", 512, 512)
    base = {"quadro": quadro, "personagem": quadro, "expressao": rec}
    cabe = base | {"objeto": [_png(tmp_path / f"o{i}.png") for i in range(13)]}  # = 16
    get_provider("openai-quadro").run(_ctx(tmp_path, Cap.KEYFRAME, cabe))
    assert len(_multipart(oa.ultimo)[1]) == 16
    passa = base | {"objeto": [_png(tmp_path / f"p{i}.png") for i in range(14)]}  # = 17
    with pytest.raises(NotCharged, match="até 16 imagens"):
        get_provider("openai-quadro").run(_ctx(tmp_path, Cap.KEYFRAME, passa))


def test_correcao_do_juiz_aponta_para_o_recorte(oa, tmp_path):  # noqa: F811
    quadro, lia = _png(tmp_path / "q.png"), _png(tmp_path / "lia.png", 512, 512)
    rec = _png(tmp_path / "r.png", 512, 512)
    ctx = RunContext(capability=Cap.KEYFRAME, params={},
                     inputs={"quadro": quadro, "personagem": [lia], "expressao": rec},
                     workdir=tmp_path / "w", note="Defeitos: boca quase fechada.")  # fmt: skip
    (tmp_path / "w").mkdir()
    get_provider("openai-quadro").run(ctx)
    prompt = _multipart(oa.ultimo)[0]["prompt"]
    assert "eye openness and eyebrows exactly from Image 3" in prompt
    # na refação os dentes continuam sendo do personagem (prova de 2026-12-10: voltava o espaço)
    assert "the teeth themselves are never copied from Image 3" in prompt
    assert prompt.index("fix it by copying") < prompt.index("Correction requested: Defeitos")


def test_gemini_usa_o_mesmo_texto(tmp_path):
    from fabrica.providers._imagem_por_referencia import EXPRESSAO_DESCRICAO

    quadro, lia = _png(tmp_path / "q.png"), _png(tmp_path / "lia.png", 512, 512)
    rec = _png(tmp_path / "r.png", 512, 512)
    provedor = get_provider("gemini-quadro")
    ctx = _ctx(tmp_path, Cap.KEYFRAME, {"quadro": quadro, "personagem": [lia], "expressao": rec})
    pedido, _ = provedor._montar(ctx)
    assert pedido.descricoes[2] == EXPRESSAO_DESCRICAO
    assert "Image 3 is the EXPRESSION REFERENCE" in provedor._prompt(ctx, pedido)


# ---------------------------------------------------------------- pelo motor


def test_pelo_motor_o_recorte_chega_ao_quadro_chave(oa, clipe_sintetico, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(rosto, "detector", lambda: DetectorFalso())
    with session_scope() as session:
        job_id = _job(session, clipe_sintetico, tmp_path)
    assert engine.run_job(job_id) == Status.WAITING
    recorte = _tarefa(job_id, "t000/rosto-original").attempt
    assert recorte.evidence == Evidence.DETERMINISTIC and recorte.cost_usd == 0
    assert recorte.cost_basis["rosto"] is True and "imagem" in recorte.outputs
    campos, imagens = _multipart(oa.ultimo)
    assert len(imagens) == 3 and "Image 3 — EXPRESSION REFERENCE" in campos["prompt"]
    with session_scope() as session:
        # procedência gravada: mesmo projeto, nasceu de tarefa, pode sair desta máquina
        job = session.get(Job, job_id)
        assert procedencia.motivo_para_nao_enviar(
            session, recorte.outputs["imagem"], job.project_id
        ) is None


def test_pelo_motor_sem_rosto_o_quadro_segue_sem_a_imagem(oa, clipe_sintetico, tmp_path, monkeypatch):  # noqa: F811,E501
    monkeypatch.setattr(rosto, "detector", lambda: SemRosto())
    with session_scope() as session:
        job_id = _job(session, clipe_sintetico, tmp_path)
    assert engine.run_job(job_id) == Status.WAITING
    recorte = _tarefa(job_id, "t000/rosto-original")
    assert recorte.status == Status.DONE
    assert recorte.attempt.outputs == {}
    assert "sem rosto" in recorte.attempt.cost_basis["aviso"]
    campos, imagens = _multipart(oa.ultimo)
    assert len(imagens) == 2 and "EXPRESSION REFERENCE" not in campos["prompt"]


def test_sem_o_detector_baixado_tambem_segue(oa, clipe_sintetico, tmp_path):  # noqa: F811
    # pasta de dados dos testes não tem o YuNet: conclui "sem rosto" e diz o que fazer
    with session_scope() as session:
        job_id = _job(session, clipe_sintetico, tmp_path)
    assert engine.run_job(job_id) == Status.WAITING
    base = _tarefa(job_id, "t000/rosto-original").attempt.cost_basis
    assert base["rosto"] is False and "baixar-modelos" in base["motivo"]
    assert len(_multipart(oa.ultimo)[1]) == 2


def test_fonte_de_terceiros_continua_recusada(oa, clipe_sintetico, tmp_path, monkeypatch):  # noqa: F811
    """O recorte não é atalho: herda "referência" e o provedor externo continua recusado."""
    monkeypatch.setattr(rosto, "detector", lambda: DetectorFalso())
    with session_scope() as session:
        job_id = _job(session, clipe_sintetico, tmp_path, rights=Rights.REFERENCE)
    engine.run_job(job_id)
    recorte = _tarefa(job_id, "t000/rosto-original").attempt
    assert "imagem" in recorte.outputs  # o recorte é local: roda
    chave = _tarefa(job_id, "t000/quadro-chave")
    assert chave.status == Status.FAILED and "referência" in (chave.attempt.error or "")
    assert oa.pedidos == []
    with session_scope() as session:
        job = session.get(Job, job_id)
        aid = recorte.outputs["imagem"]
        assert procedencia.descende_de_referencia(procedencia.origens(session, aid))
        assert procedencia.motivo_para_nao_enviar(session, aid, job.project_id)


# ---------------------------------------------------------------- geometria do recorte


def test_recorte_pega_a_cabeca_inteira_e_fica_dentro_da_imagem():
    # rosto de 200x240 no meio de um quadro 1080x1920
    x, y, lado, _ = rosto.caixa_do_recorte((440, 700, 200, 240), 1080, 1920)
    assert lado == 480
    assert y <= 700 - 0.6 * 240  # cabelo em cima
    assert y + lado >= 700 + 240 + 0.3 * 240  # queixo (e boca aberta) dentro
    assert x <= 440 and x + lado >= 640
    # rosto encostado no topo e na esquerda: a janela desliza para dentro, não encolhe
    x, y, lado, _ = rosto.caixa_do_recorte((0, 10, 200, 200), 1080, 1920)
    assert (x, y, lado) == (0, 0, 400)
    # rosto enorme: o recorte nunca passa do tamanho da imagem
    x, y, lado, _ = rosto.caixa_do_recorte((0, 0, 900, 900), 1080, 1920)
    assert lado == 1080 and x == 0 and y >= 0 and y + lado <= 1920


def test_recorte_grava_png_ampliado(tmp_path, monkeypatch):
    monkeypatch.setattr(rosto, "detector", lambda: DetectorFalso())
    imagem = tmp_path / "quadro.png"
    ffmpeg._ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=360x640:d=1", "-frames:v", "1",
                   str(imagem))  # fmt: skip
    medida = rosto.recortar_expressao(imagem, tmp_path / "saida" / "r.png")
    assert medida["rosto"] is True and medida["recorte"][2] == 180  # 2 x 90 px
    assert (tmp_path / "saida" / "r.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert medida["lado_salvo"] == rosto.RECORTE_LADO_MINIMO


def test_detector_real_sem_rosto_quando_os_modelos_existem(tmp_path, monkeypatch):
    pasta = REPO_ROOT / "dados" / "modelos" / "opencv_zoo"
    if not (pasta / rosto.MODELOS["yunet"].arquivo).is_file():
        pytest.skip("YuNet não baixado nesta máquina")
    monkeypatch.setattr(rosto, "pasta_modelos", lambda: pasta)
    rosto.detector.cache_clear()
    imagem = tmp_path / "cinza.png"
    ffmpeg._ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=200x200:d=1", "-frames:v", "1",
                   str(imagem))  # fmt: skip
    try:
        medida = rosto.recortar_expressao(imagem, tmp_path / "r.png")
    finally:
        rosto.detector.cache_clear()
    assert medida["rosto"] is False and not (tmp_path / "r.png").exists()


# ---------------------------------------------------------------- versões (H10)


def test_versoes_ganham_variacao_que_chega_ao_quadro_chave(oa, tmp_path):  # noqa: F811
    versoes = api_mod._params_das_versoes({"tomadas": [0]}, 4)
    assert "variacao" not in versoes[0]
    textos = [v["variacao"] for v in versoes[1:]]
    assert len(set(textos)) == 3 and all(textos)
    job = _JobFalso({"referencia_artifact": "a"} | versoes[1])
    shot = type("S", (), {"index": 0, "id": "s", "start": 0.0, "end": 2.0, "meta": {}})()
    source = _FONTE
    chave = {s.key: s for s in recipes._plan_modelar(job, source, [shot])}["t000/quadro-chave"]
    ingles = chave.params["variacao"]
    assert ingles == dict(recipes.VARIACOES_DE_VERSAO)[textos[0]]
    quadro, lia = _png(tmp_path / "q.png"), _png(tmp_path / "lia.png", 512, 512)
    get_provider("openai-quadro").run(_ctx(
        tmp_path, Cap.KEYFRAME, {"quadro": quadro, "personagem": [lia]}, variacao=ingles
    ))  # fmt: skip
    prompt = _multipart(oa.ultimo)[0]["prompt"]
    assert f"never changing identity, pose, framing or facial expression: {ingles}." in prompt

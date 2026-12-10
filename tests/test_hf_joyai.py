"""JoyAI-Video-Edit no Hugging Face (ZeroGPU): instrução certa, limites e erros em português.

Nenhum teste toca a rede: o cliente do Space é trocado por um falso que responde como a API
lida no app.py do Space em 2026-12-10 (preview, vídeo editado, status).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from fabrica import artifacts, catalog, engine, procedencia, services
from fabrica.api import chave_necessaria
from fabrica.config import get_settings
from fabrica.db import Evidence, Job, Rights, Status, session_scope
from fabrica.media import ffmpeg
from fabrica.providers import get_provider, hf_spaces
from fabrica.providers.base import Cap, ProviderError, RunContext


class SpaceFalso:
    def __init__(self, erro: Exception | None = None) -> None:
        self.erro = erro
        self.pedidos: list[dict] = []
        self.espacos: list[str] = []

    def cliente(self, space: str) -> SpaceFalso:
        self.espacos.append(space)
        return self

    def submit(self, **kwargs):
        self.pedidos.append(kwargs)
        falso = self

        class Pedido:
            def result(self, timeout=None):
                if falso.erro is not None:
                    raise falso.erro
                origem = Path(kwargs["video_path"])
                saida = origem.parent / "saida_do_space.mp4"
                ffmpeg.cut(origem, saida, start=0.0, end=min(1.0, kwargs["seconds"]))
                return (str(origem), {"video": str(saida), "subtitles": None}, "**done**")

        return Pedido()


@pytest.fixture
def space(monkeypatch: pytest.MonkeyPatch) -> SpaceFalso:
    falso = SpaceFalso()
    monkeypatch.setattr(hf_spaces, "_client", falso.cliente)
    monkeypatch.setattr(hf_spaces, "_file", lambda path: str(path))
    return falso


def _ctx(video: Path, tmp_path: Path, *, quadro: bool = True, **params) -> RunContext:
    imagem = ffmpeg.frame_at(video, tmp_path / "quadro_chave.png", t=0.5)
    workdir = tmp_path / "trabalho"
    workdir.mkdir(exist_ok=True)
    inputs: dict = {"video": video}
    if quadro:
        inputs["quadro"] = imagem
    return RunContext(
        capability=Cap.REPLACE_CHARACTER, params=params, inputs=inputs, workdir=workdir
    )


def _curto(clipe: Path, tmp_path: Path, segundos: float) -> Path:
    return ffmpeg.cut(clipe, tmp_path / f"curto_{segundos}.mp4", start=0.0, end=segundos)


def test_tomada_curta_vai_inteira_com_a_foto_de_referencia(space, clipe_sintetico, tmp_path):
    video = _curto(clipe_sintetico, tmp_path, 2.0)
    ctx = _ctx(video, tmp_path, roupa="a white chef uniform", cenario="a busy kitchen")
    result = get_provider("hf-joyai-video-edit").run(ctx)

    assert space.espacos == ["hugging-apps/jdopensource-joyai-video-edit"]
    pedido = space.pedidos[0]
    assert pedido["api_name"] == "/edit_video_1"
    assert pedido["reference_image"] == str(ctx.inputs["quadro"])
    assert pedido["video_path"] == str(video)  # nada cortado: cabe nos 4 s
    assert pedido["seconds"] == pytest.approx(ffmpeg.probe(video).duration, abs=0.01)
    assert pedido["num_inference_steps"] == 2 and pedido["randomize_seed"] is False
    frase = pedido["instruction"]
    assert "reference image" in frase and "lip movement" in frase
    assert "wearing a white chef uniform" in frase
    assert "Replace the background scene with a busy kitchen." in frase

    assert result.outputs["video"].is_file()
    assert result.evidence == Evidence.GENERATIVE
    assert result.cost_usd == 0.0
    assert result.cost_basis["plano"] == "Hugging Face ZeroGPU (cota gratuita)"
    assert result.cost_basis["instrucao"] == frase
    assert "parcial" not in result.cost_basis
    assert "pesos 0804" in result.model_version


def test_space_trocavel_fica_gravado(space, monkeypatch, clipe_sintetico, tmp_path):
    monkeypatch.setenv("FABRICA_HF_JOYAI_SPACE", "Spider-8251/jdopensource-joyai-video-edit")
    get_settings.cache_clear()
    result = get_provider("hf-joyai-video-edit").run(
        _ctx(_curto(clipe_sintetico, tmp_path, 2.0), tmp_path)
    )
    assert space.espacos == ["Spider-8251/jdopensource-joyai-video-edit"]
    assert result.cost_basis["space"] == "Spider-8251/jdopensource-joyai-video-edit"
    # cópia de terceiro fora de FABRICA_HF_SPACES_COM_TOKEN: vai sem o token (V5)
    assert result.cost_basis["token_hf"] == "sem token (anônimo)"
    assert result.model_version.startswith("Spider-8251/jdopensource-joyai-video-edit")


def test_sem_roupa_e_cenario_escritos_tudo_vem_da_referencia(space, clipe_sintetico, tmp_path):
    video = _curto(clipe_sintetico, tmp_path, 2.0)
    ctx = _ctx(video, tmp_path, instrucao="add a red cap", modo="movimento")
    get_provider("hf-joyai-video-edit").run(ctx)
    frase = space.pedidos[0]["instruction"]
    assert "wearing the clothes from the reference image" in frase
    assert "with the scene from the reference image" in frase
    assert frase.endswith("Also: add a red cap")


def test_pedido_de_correcao_entra_na_frase_e_muda_a_semente(space, clipe_sintetico, tmp_path):
    video = _curto(clipe_sintetico, tmp_path, 2.0)
    ctx = _ctx(video, tmp_path)
    ctx.note = "keep the hands visible"
    get_provider("hf-joyai-video-edit").run(ctx)
    assert space.pedidos[0]["instruction"].endswith("Correction requested: keep the hands visible")
    assert space.pedidos[0]["seed"] != 42


def test_tomada_acima_de_4s_e_recusada_sem_resultado_parcial(space, clipe_sintetico, tmp_path):
    """Time vermelho 3, V4: antes, 4 a 6 s viravam vídeo "parcial" (resto congelado) sem
    aviso no resumo. Agora é recusado, com o que fazer, e nada sai para o Space."""
    ctx = _ctx(clipe_sintetico, tmp_path)  # 6 s
    with pytest.raises(ProviderError, match="no máximo 4 s.*Reimporte.*até 4 s.*outro provedor"):
        get_provider("hf-joyai-video-edit").run(ctx)
    assert space.pedidos == []


def test_tomada_de_quase_4s_vai_inteira(space, clipe_sintetico, tmp_path):
    video = _curto(clipe_sintetico, tmp_path, 3.9)
    result = get_provider("hf-joyai-video-edit").run(_ctx(video, tmp_path))
    assert space.pedidos[0]["video_path"] == str(video)
    assert "parcial" not in result.cost_basis


def test_tomada_longa_demais_e_recusada_sem_chamar_o_space(space, tmp_path):
    longo = ffmpeg.synth_test_clip(tmp_path / "longo.mp4", seconds=7.0, cuts=0)
    with pytest.raises(ProviderError, match="no máximo 4 s.*Reimporte"):
        get_provider("hf-joyai-video-edit").run(_ctx(longo, tmp_path))
    assert space.pedidos == []


def test_sem_quadro_chave_explica_o_que_fazer(space, clipe_sintetico, tmp_path):
    video = _curto(clipe_sintetico, tmp_path, 2.0)
    with pytest.raises(ProviderError, match="precisa do quadro-chave"):
        get_provider("hf-joyai-video-edit").run(_ctx(video, tmp_path, quadro=False))
    assert space.pedidos == []


def test_capacidade_errada_e_recusada(space, clipe_sintetico, tmp_path):
    ctx = _ctx(_curto(clipe_sintetico, tmp_path, 2.0), tmp_path)
    ctx.capability = Cap.KEYFRAME
    with pytest.raises(ProviderError, match="não atende"):
        get_provider("hf-joyai-video-edit").run(ctx)


@pytest.mark.parametrize(
    ("erro", "esperado"),
    [
        (RuntimeError("You have exceeded your free GPU quota"), "cota gratuita de GPU"),
        (RuntimeError("ZeroGPU: GPU duration (60s) is larger than..."), "cota gratuita de GPU"),
        (RuntimeError("This prompt was flagged by a safety filter"), "filtro de segurança"),
        (ValueError("Could not fetch config for https://x.hf.space"), "fora do ar ou dormindo"),
        (TimeoutError(), "não respondeu em 20 minutos"),
        (RuntimeError("erro qualquer"), "recusou o pedido"),
        (
            RuntimeError(
                "The upstream Gradio app has raised an exception but has not enabled verbose "
                "error reporting."
            ),
            "quebrou por dentro.*outro provedor",
        ),
    ],
)
def test_erros_do_space_em_portugues(monkeypatch, clipe_sintetico, tmp_path, erro, esperado):
    falso = SpaceFalso(erro=erro)
    monkeypatch.setattr(hf_spaces, "_client", falso.cliente)
    monkeypatch.setattr(hf_spaces, "_file", lambda path: str(path))
    ctx = _ctx(_curto(clipe_sintetico, tmp_path, 2.0), tmp_path)
    with pytest.raises(ProviderError, match=esperado):
        get_provider("hf-joyai-video-edit").run(ctx)


def test_registro_catalogo_e_chave():
    provedor = get_provider("hf-joyai-video-edit")
    assert provedor.externo is True and not getattr(provedor, "metered", False)
    assert chave_necessaria("hf-joyai-video-edit") == "hf_token"
    entrada = next(e for e in catalog.load() if e.id == "hf-joyai-video-edit")
    assert entrada.capability == Cap.REPLACE_CHARACTER
    assert entrada.state == "candidato"
    assert entrada.raw["licenca"].startswith("Apache-2.0")
    wan = next(e for e in catalog.load() if e.id == "hf-wan22-animate")
    assert "só do rosto" in wan.raw["observacao"]


def _trabalho(clipe: Path, tmp_path: Path, direitos: str) -> str:
    imagem = ffmpeg.frame_at(clipe, tmp_path / "personagem.png", t=3.0)
    with session_scope() as session:
        project = services.create_project(session, f"JoyAI {direitos}")
        source = services.import_source(session, project, clipe, rights=direitos)
        personagem = artifacts.put_file(session, imagem)
        # imagem enviada pela linha de comando: com procedência, pode ir para fora
        procedencia.registrar_envio(session, personagem, project.id, de="teste")
        job = engine.create_job(
            session,
            project_id=project.id,
            source_id=source.id,
            recipe_id="modelar",
            params={
                "tomadas": [0],
                "referencia_artifact": personagem.id,
                "aprovar_quadro": False,
                "roupa": "a white chef uniform",
                "cenario": "a professional kitchen",
            },
            provider_overrides={
                Cap.KEYFRAME: "simulado",
                Cap.REPLACE_CHARACTER: "hf-joyai-video-edit",
            },
        )
        return job.id


def test_pelo_motor_roupa_e_cenario_chegam_ao_video(space, clipe_sintetico, tmp_path):
    job_id = _trabalho(clipe_sintetico, tmp_path, Rights.LICENSED)
    assert engine.run_job(job_id) == Status.DONE
    frase = space.pedidos[0]["instruction"]
    assert "wearing a white chef uniform" in frase and "a professional kitchen" in frase
    with session_scope() as session:
        tarefa = next(
            t for t in session.get(Job, job_id).tasks if t.key == "t000/transformar"
        )
        tentativa = tarefa.last_attempt
        assert tentativa.provider == "hf-joyai-video-edit"
        assert tentativa.cost_usd == 0


def test_video_de_terceiros_nao_vai_para_o_space(space, clipe_sintetico, tmp_path):
    job_id = _trabalho(clipe_sintetico, tmp_path, Rights.REFERENCE)
    assert engine.run_job(job_id) == Status.FAILED
    assert space.pedidos == []

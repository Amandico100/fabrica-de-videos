"""WaveSpeed e Viggle: custo certo, cobrança que não some, nada sai sem chave nem teto.

Nenhum teste toca a rede: as respostas dos serviços são montadas aqui.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import httpx
import pytest

from fabrica import artifacts, engine, services
from fabrica.config import get_settings
from fabrica.db import Evidence, Job, Rights, Status, session_scope
from fabrica.media import ffmpeg
from fabrica.providers import get_provider, viggle, wavespeed
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext


def _ligar(monkeypatch: pytest.MonkeyPatch, teto: float = 2) -> None:
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", str(teto))
    monkeypatch.setenv("WAVESPEED_API_KEY", "chave-ws-secreta")
    monkeypatch.setenv("VIGGLE_API_KEY", "sk-viggle-secreta")
    get_settings.cache_clear()


def _ctx(clipe: Path, tmp_path: Path, **params) -> RunContext:
    imagem = ffmpeg.frame_at(clipe, tmp_path / "pablo.png", t=1.0)
    workdir = tmp_path / "trabalho"
    workdir.mkdir(exist_ok=True)
    return RunContext(
        capability=Cap.REPLACE_CHARACTER,
        params=params,
        inputs={"video": clipe, "personagem": imagem},
        workdir=workdir,
    )


def _cobrados(clipe: Path) -> int:
    """Segundos que o serviço cobra: a duração do vídeo de entrada, arredondada para cima."""
    return math.ceil(ffmpeg.probe(clipe).duration - 1e-6)


def _baixar_falso(origem: Path):
    def baixar(_url: str, out: Path) -> Path:
        return ffmpeg.cut(origem, out, start=0.0, end=1.5)

    return baixar


# ---------------------------------------------------------------- WaveSpeed


class WaveSpeedFalso:
    """Responde como a API do WaveSpeed, conforme a documentação de 2026-12-09."""

    def __init__(self) -> None:
        self.saldo = 1.0
        self.status_do_pedido = 200
        self.estados = ["created", "completed"]
        self.pedidos: list[str] = []
        self.corpo: dict = {}
        self.envios: list[dict] = []

    def cliente(self) -> httpx.Client:
        return httpx.Client(
            transport=httpx.MockTransport(self._responder),
            headers={"Authorization": "Bearer chave-ws-secreta"},
        )

    def _responder(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer chave-ws-secreta"
        path = request.url.path
        self.pedidos.append(f"{request.method} {path}")
        if path.endswith("/balance"):
            return httpx.Response(200, json={"code": 200, "data": {"balance": self.saldo}})
        if path.endswith("/media/uploads"):
            nome = json.loads(request.content)["filename"]
            return httpx.Response(
                200,
                json={
                    "data": {
                        "download_url": f"https://cdn.exemplo.invalid/{nome}",
                        "upload": {
                            "method": "PUT",
                            "url": f"https://envio.exemplo.invalid/{nome}",
                            "headers": {"x-envio": "1"},
                        },
                    }
                },
            )
        if path.endswith("/predictions/pred_1/result"):
            estado = self.estados.pop(0) if len(self.estados) > 1 else self.estados[0]
            data = {"id": "pred_1", "status": estado, "outputs": [], "error": ""}
            if estado == "completed":
                data["outputs"] = ["https://cdn.exemplo.invalid/saida.mp4"]
            if estado == "failed":
                data["error"] = "o modelo não achou uma pessoa no vídeo"
            return httpx.Response(200, json={"code": 200, "data": data})
        if request.method == "POST":
            self.corpo = json.loads(request.content)
            if self.status_do_pedido != 200:
                return httpx.Response(self.status_do_pedido, json={"message": "recusado"})
            return httpx.Response(
                200, json={"code": 200, "data": {"id": "pred_1", "status": "created"}}
            )
        return httpx.Response(404)

    def enviar_bytes(self, method: str, url: str, **kwargs) -> httpx.Response:
        self.envios.append({"method": method, "url": url, "headers": kwargs.get("headers")})
        kwargs["content"].read()
        return httpx.Response(200)


@pytest.fixture
def ws(monkeypatch: pytest.MonkeyPatch, clipe_sintetico: Path) -> WaveSpeedFalso:
    falso = WaveSpeedFalso()
    _ligar(monkeypatch)
    monkeypatch.setattr(wavespeed, "_cliente", falso.cliente)
    monkeypatch.setattr(wavespeed.httpx, "request", falso.enviar_bytes)
    monkeypatch.setattr(wavespeed, "_baixar", _baixar_falso(clipe_sintetico))
    monkeypatch.setattr(wavespeed, "INTERVALO_S", 0.0)
    return falso


def test_wavespeed_cobra_pela_entrada_arredondando_para_cima():
    provedor = get_provider("wavespeed-wan22-animate")
    assert provedor.estimate(2.0, "480p")[0] == pytest.approx(0.12)  # mínimo de 3 s
    assert provedor.estimate(5.0, "480p")[0] == pytest.approx(0.20)
    custo, base = provedor.estimate(5.2, "720p")
    assert custo == pytest.approx(0.48) and base["segundos_cobrados"] == 6
    with pytest.raises(NotCharged, match="até 120 s"):
        provedor.estimate(121.0, "480p")
    # os dois modelos: mesmo preço, endereços diferentes, ambos pagos e de fora da máquina
    scail = get_provider("wavespeed-scail2")
    assert scail.model_path == "wavespeed-ai/scail-2" and scail.metered and scail.externo


def test_wavespeed_troca_o_personagem_e_registra_o_custo(ws, clipe_sintetico, tmp_path):
    resultado = get_provider("wavespeed-scail2").run(_ctx(clipe_sintetico, tmp_path))
    assert resultado.evidence == Evidence.GENERATIVE and resultado.model == "SCAIL-2"
    segundos = _cobrados(clipe_sintetico)  # clipe de 6 s
    assert resultado.cost_usd == pytest.approx(segundos * 0.04)
    assert resultado.cost_basis["entrada"]["segundos_cobrados"] == segundos
    assert resultado.outputs["video"].is_file()
    # o pedido saiu no modo de troca, na resolução mais barata, com os arquivos já enviados
    assert ws.corpo["mode"] == "replace" and ws.corpo["resolution"] == "480p"
    assert ws.corpo["video"].endswith("sintetico.mp4") and ws.corpo["image"].endswith(".png")
    assert "POST /api/v3/wavespeed-ai/scail-2" in ws.pedidos
    # os bytes vão para outro servidor e não levam a nossa chave
    assert len(ws.envios) == 2
    assert all("authorization" not in {k.lower() for k in e["headers"]} for e in ws.envios)


def test_wavespeed_manter_so_o_movimento_pede_o_modo_animate(ws, clipe_sintetico, tmp_path):
    """Com `modo` = "movimento" a cena inteira vem do quadro-chave: o serviço recebe `animate`."""
    provedor = get_provider("wavespeed-wan22-animate")
    resultado = provedor.run(_ctx(clipe_sintetico, tmp_path, modo="movimento"))
    assert ws.corpo["mode"] == "animate"
    assert "animate" in resultado.model_version
    assert resultado.cost_basis["modo_do_servico"] == "animate"
    # "trocar" (ou nada) continua no modo de troca, que mantém o fundo do vídeo
    provedor.run(_ctx(clipe_sintetico, tmp_path, modo="trocar"))
    assert ws.corpo["mode"] == "replace"


def test_wavespeed_recusa_antes_de_cobrar(ws, clipe_sintetico, tmp_path):
    provedor = get_provider("wavespeed-wan22-animate")
    # crédito insuficiente: nem envia arquivo
    ws.saldo = 0.05
    with pytest.raises(NotCharged, match="não cobre este pedido"):
        provedor.run(_ctx(clipe_sintetico, tmp_path))
    assert ws.envios == []
    # pedido recusado com clareza (erro 4xx): não cobra
    ws.saldo, ws.status_do_pedido = 1.0, 400
    with pytest.raises(NotCharged, match="recusou o pedido"):
        provedor.run(_ctx(clipe_sintetico, tmp_path))


def test_wavespeed_na_duvida_a_cobranca_fica(ws, clipe_sintetico, tmp_path):
    provedor = get_provider("wavespeed-wan22-animate")
    # erro do servidor ao pedir: pode ter recebido
    ws.status_do_pedido = 500
    with pytest.raises(ProviderError) as erro:
        provedor.run(_ctx(clipe_sintetico, tmp_path))
    assert not isinstance(erro.value, NotCharged)
    # aceito e depois falhou: pode ter sido cobrado, e o motivo aparece
    ws.status_do_pedido, ws.estados = 200, ["created", "failed"]
    with pytest.raises(ProviderError, match="não achou uma pessoa") as erro:
        provedor.run(_ctx(clipe_sintetico, tmp_path))
    assert not isinstance(erro.value, NotCharged)


def test_sem_teto_ou_sem_chave_nada_sai_da_maquina(monkeypatch):
    monkeypatch.setenv("WAVESPEED_API_KEY", "chave-ws-secreta")
    monkeypatch.setenv("VIGGLE_API_KEY", "sk-viggle-secreta")
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "0")
    get_settings.cache_clear()
    for modulo in (wavespeed, viggle):
        with pytest.raises(NotCharged, match="gasto pago está desligado"):
            modulo._cliente()
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "2")
    monkeypatch.setenv("WAVESPEED_API_KEY", "")
    monkeypatch.setenv("VIGGLE_API_KEY", "")
    get_settings.cache_clear()
    with pytest.raises(NotCharged, match="WAVESPEED_API_KEY"):
        wavespeed._cliente()
    with pytest.raises(NotCharged, match="VIGGLE_API_KEY"):
        viggle._cliente()


# ---------------------------------------------------------------- Viggle


class ViggleFalso:
    def __init__(self) -> None:
        self.status_do_pedido = 200
        self.estados = ["queued", "processing", "ready"]
        self.pedido = b""

    def cliente(self) -> httpx.Client:
        return httpx.Client(
            transport=httpx.MockTransport(self._responder),
            headers={"Authorization": "Bearer sk-viggle-secreta"},
        )

    def _responder(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer sk-viggle-secreta"
        if request.method == "POST" and request.url.path == "/v1/videos":
            self.pedido = request.read()
            if self.status_do_pedido == 402:
                erro = {"code": "INSUFFICIENT_CREDITS", "message": "not enough credits"}
                return httpx.Response(402, json={"error": erro})
            if self.status_do_pedido != 200:
                erro = {"code": "INTERNAL", "message": "falha interna"}
                return httpx.Response(self.status_do_pedido, json={"error": erro})
            return httpx.Response(200, json={"id": "anim_1", "status": "queued"})
        if request.url.path == "/v1/videos/anim_1":
            estado = self.estados.pop(0) if len(self.estados) > 1 else self.estados[0]
            body: dict = {"id": "anim_1", "status": estado}
            if estado == "ready":
                body["video_url"] = "https://cdn.exemplo.invalid/remake.mp4"
            if estado == "failed":
                body["error"] = {"code": "NO_PERSON", "message": "nenhuma pessoa no vídeo guia"}
            return httpx.Response(200, json=body)
        return httpx.Response(404)


@pytest.fixture
def vg(monkeypatch: pytest.MonkeyPatch, clipe_sintetico: Path) -> ViggleFalso:
    falso = ViggleFalso()
    _ligar(monkeypatch)
    monkeypatch.setattr(viggle, "_cliente", falso.cliente)
    monkeypatch.setattr(viggle, "_baixar", _baixar_falso(clipe_sintetico))
    monkeypatch.setattr(viggle, "INTERVALO_S", 0.0)
    return falso


def test_viggle_gera_no_modo_mais_barato_e_cobra_por_segundo(vg, clipe_sintetico, tmp_path):
    resultado = get_provider("viggle-remake").run(_ctx(clipe_sintetico, tmp_path))
    assert resultado.evidence == Evidence.GENERATIVE
    segundos = _cobrados(clipe_sintetico)  # clipe de 6 s: 1 crédito (US$ 0,01) por segundo
    assert resultado.cost_usd == pytest.approx(segundos * 0.01)
    assert resultado.cost_basis["entrada"]["creditos"] == segundos
    # modo normal (o planner, padrão do serviço, custaria 5 vezes mais), sem marca d'água
    assert b'name="enhance_mode"\r\n\r\nnormal' in vg.pedido
    assert b'name="watermark"\r\n\r\nfalse' in vg.pedido
    assert b'name="driving_video"' in vg.pedido and b'name="character_image"' in vg.pedido


def test_viggle_recusa_tomada_fora_de_5_a_16_segundos(vg, clipe_sintetico, tmp_path):
    curto = ffmpeg.cut(clipe_sintetico, tmp_path / "curto.mp4", start=0.0, end=2.0)
    with pytest.raises(NotCharged, match="de 5 a 16 s"):
        get_provider("viggle-remake").run(_ctx(curto, tmp_path))
    assert vg.pedido == b""  # nada foi enviado


def test_viggle_sem_credito_nao_cobra_e_falha_depois_do_aceite_cobra(
    vg, clipe_sintetico, tmp_path
):
    provedor = get_provider("viggle-remake")
    vg.status_do_pedido = 402
    with pytest.raises(NotCharged, match="crédito no Viggle"):
        provedor.run(_ctx(clipe_sintetico, tmp_path))
    vg.status_do_pedido = 503
    with pytest.raises(ProviderError) as erro:
        provedor.run(_ctx(clipe_sintetico, tmp_path))
    assert not isinstance(erro.value, NotCharged)
    vg.status_do_pedido, vg.estados = 200, ["queued", "failed"]
    with pytest.raises(ProviderError, match="nenhuma pessoa no vídeo guia") as erro:
        provedor.run(_ctx(clipe_sintetico, tmp_path))
    assert not isinstance(erro.value, NotCharged)


# ---------------------------------------------------------------- regras gerais


def test_chaves_novas_nao_vazam(monkeypatch):
    _ligar(monkeypatch)
    monkeypatch.setenv("RUNPOD_API_KEY", "rp-segredo")
    monkeypatch.setenv("MODAL_TOKEN_SECRET", "as-segredo-modal")
    get_settings.cache_clear()
    settings = get_settings()
    texto = settings.scrub("erro: chave-ws-secreta sk-viggle-secreta rp-segredo as-segredo-modal")
    assert texto == "erro: *** *** *** ***"
    assert "secreta" not in repr(settings) and "segredo" not in repr(settings)
    presentes = settings.secrets_present()
    assert presentes["wavespeed_api_key"] and presentes["runpod_api_key"]
    assert presentes["hf_token"] is False and set(presentes.values()) <= {True, False}


def test_video_de_terceiros_nao_sai_da_maquina(monkeypatch, clipe_sintetico, tmp_path):
    """Fonte marcada como "referência" nunca vai para serviço de fora, pago ou gratuito."""
    _ligar(monkeypatch)
    chamadas: list[str] = []
    monkeypatch.setattr(wavespeed, "_gerar", lambda *a, **k: chamadas.append("chamou"))
    imagem = ffmpeg.frame_at(clipe_sintetico, tmp_path / "personagem.png", t=3.0)

    def trabalho(direitos: str, provedor: str) -> str:
        with session_scope() as session:
            project = services.create_project(session, f"Projeto {direitos} {provedor}")
            source = services.import_source(session, project, clipe_sintetico, rights=direitos)
            job = engine.create_job(
                session,
                project_id=project.id,
                source_id=source.id,
                recipe_id="modelar",
                params={
                    "tomadas": [0],
                    "referencia_artifact": artifacts.put_file(session, imagem).id,
                    "aprovar_quadro": False,
                },
                provider_overrides={Cap.KEYFRAME: "simulado", Cap.REPLACE_CHARACTER: provedor},
            )
            return job.id

    for provedor in ("wavespeed-scail2", "hf-wan22-animate"):
        job_id = trabalho(Rights.REFERENCE, provedor)
        assert engine.run_job(job_id) == Status.FAILED
        with session_scope() as session:
            tarefa = next(
                t for t in session.get(Job, job_id).tasks if t.key == "t000/transformar"
            )
            assert "vídeo de terceiros" in tarefa.last_attempt.error
            assert tarefa.last_attempt.cost_usd == 0
    assert chamadas == []
    # o simulado roda nesta máquina: a mesma fonte passa
    assert engine.run_job(trabalho(Rights.REFERENCE, "simulado")) == Status.DONE
    # todo provedor que cobra por chamada também se declara "de fora"
    from fabrica.providers import metered_ids

    assert all(getattr(get_provider(p), "externo", False) for p in metered_ids())

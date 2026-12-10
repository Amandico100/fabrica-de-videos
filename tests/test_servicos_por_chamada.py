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
        # Consulta de preço: None = a consulta falha (cai na tabela); número = preço do dia.
        self.preco: float | None = None
        self.consultas_de_preco: list[dict] = []
        # Falhas a devolver na CONSULTA do pedido antes da resposta normal: (status, cabeçalhos)
        # ou "rede" para a conexão cair.
        self.falhas_na_consulta: list = []
        self.criacoes = 0  # quantas vezes o POST que cria (e cobra) o pedido chegou
        self.saida = "https://cdn.exemplo.invalid/saida.mp4"
        self.mensagem_de_recusa = "recusado"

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
        if path.endswith("/model/price"):
            self.consultas_de_preco.append(json.loads(request.content))
            if self.preco is None:
                return httpx.Response(500, json={"message": "indisponível"})
            preco = {"price": self.preco * 1.1, "discounted_price": self.preco}
            return httpx.Response(200, json={"code": 200, "data": preco})
        if path.endswith("/predictions/pred_1/result"):
            if self.falhas_na_consulta:
                falha = self.falhas_na_consulta.pop(0)
                if falha == "rede":
                    raise httpx.ConnectError("a rede caiu", request=request)
                status, cabecalhos = falha
                return httpx.Response(status, headers=cabecalhos, text="ocupado")
            estado = self.estados.pop(0) if len(self.estados) > 1 else self.estados[0]
            data = {"id": "pred_1", "status": estado, "outputs": [], "error": ""}
            if estado == "completed":
                data["outputs"] = [self.saida]
            if estado == "failed":
                data["error"] = "o modelo não achou uma pessoa no vídeo"
            return httpx.Response(200, json={"code": 200, "data": data})
        if request.method == "POST":
            self.corpo = json.loads(request.content)
            self.criacoes += 1
            if self.status_do_pedido != 200:
                return httpx.Response(
                    self.status_do_pedido, json={"message": self.mensagem_de_recusa}
                )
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
    falso.esperas = []
    monkeypatch.setattr(wavespeed, "_dormir", falso.esperas.append)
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


def test_wavespeed_429_5xx_e_queda_na_consulta_nao_derrubam_pedido_pago(
    ws, clipe_sintetico, tmp_path
):
    """Depois do aceite, erro passageiro na CONSULTA espera e tenta de novo, até o prazo."""
    ws.falhas_na_consulta = [
        (429, {"Retry-After": "7"}),
        (503, {}),
        "rede",
        (502, {}),
    ]
    resultado = get_provider("wavespeed-wan22-animate").run(_ctx(clipe_sintetico, tmp_path))
    assert resultado.outputs["video"].is_file()
    assert ws.criacoes == 1  # o POST que cobra saiu uma vez só
    assert 7 in ws.esperas  # respeitou o Retry-After do 429
    # espera crescente entre as falhas seguidas (sem Retry-After); o intervalo normal é 0 aqui
    crescentes = [e for e in ws.esperas if e not in (0, 7)]
    assert len(crescentes) == 3
    assert crescentes == sorted(crescentes) and crescentes[-1] > crescentes[0]


def test_wavespeed_post_que_cria_o_pedido_nunca_e_repetido(ws, clipe_sintetico, tmp_path):
    provedor = get_provider("wavespeed-wan22-animate")
    for status in (500, 503, 429):
        ws.criacoes, ws.status_do_pedido = 0, status
        with pytest.raises(ProviderError):
            provedor.run(_ctx(clipe_sintetico, tmp_path))
        assert ws.criacoes == 1


def test_wavespeed_limite_de_pedidos_ao_mesmo_tempo_nao_cobra(ws, clipe_sintetico, tmp_path):
    ws.status_do_pedido = 429
    ws.mensagem_de_recusa = "too many concurrent requests"
    with pytest.raises(NotCharged, match="tente de novo em instantes"):
        get_provider("wavespeed-wan22-animate").run(_ctx(clipe_sintetico, tmp_path))


def test_wavespeed_prazo_estourado_informa_o_pedido_para_retomar(
    ws, clipe_sintetico, tmp_path, monkeypatch
):
    monkeypatch.setattr(wavespeed, "PRAZO_S", 0)
    ws.estados = ["processing"]
    with pytest.raises(ProviderError) as erro:
        get_provider("wavespeed-wan22-animate").run(_ctx(clipe_sintetico, tmp_path))
    assert not isinstance(erro.value, NotCharged)
    assert "pred_1" in str(erro.value) and "retomar" in str(erro.value)
    # o id e o custo provável vão para o registro da tentativa (o motor grava a base)
    assert erro.value.custo_parcial_usd == pytest.approx(_cobrados(clipe_sintetico) * 0.04)
    assert erro.value.base_custo_parcial["pedido_wavespeed"] == "pred_1"
    # retomar a consulta pelo id, sem mandar o pedido de novo
    monkeypatch.setattr(wavespeed, "PRAZO_S", 60)
    ws.estados, criacoes = ["processing", "completed"], ws.criacoes
    assert wavespeed.retomar("pred_1") == "https://cdn.exemplo.invalid/saida.mp4"
    assert ws.criacoes == criacoes


def test_wavespeed_erro_4xx_na_consulta_depois_do_aceite_nao_vira_nao_cobrado(
    ws, clipe_sintetico, tmp_path
):
    ws.falhas_na_consulta = [(401, {})]
    with pytest.raises(ProviderError) as erro:
        get_provider("wavespeed-wan22-animate").run(_ctx(clipe_sintetico, tmp_path))
    assert not isinstance(erro.value, NotCharged)
    assert "pred_1" in str(erro.value)


def test_wavespeed_preco_vem_da_consulta_do_servico_e_cai_na_tabela(
    ws, clipe_sintetico, tmp_path
):
    provedor = get_provider("wavespeed-wan22-animate")
    tabela = _cobrados(clipe_sintetico) * 0.04
    # consulta respondeu (com desconto): vale o preço do serviço, com a fonte registrada
    ws.preco = 0.15
    resultado = provedor.run(_ctx(clipe_sintetico, tmp_path))
    assert resultado.cost_usd == pytest.approx(0.15)
    assert "model/price" in resultado.cost_basis["fonte_do_preco"]
    assert resultado.cost_basis["preco_tabela_usd"] == pytest.approx(tabela)
    consulta = ws.consultas_de_preco[-1]
    assert consulta["model_id"] == "wavespeed-ai/wan-2.2/animate"
    assert consulta["inputs"]["video"].endswith("sintetico.mp4")  # a entrada real
    # a estimativa (antes da chamada) continua pela tabela, nunca abaixo dela
    assert provedor.estimate_cost(_ctx(clipe_sintetico, tmp_path))[0] == pytest.approx(tabela)
    # consulta falhou: cai na tabela e diz isso
    ws.preco = None
    resultado = provedor.run(_ctx(clipe_sintetico, tmp_path))
    assert resultado.cost_usd == pytest.approx(tabela)
    assert "tabela" in resultado.cost_basis["fonte_do_preco"]
    # preço do dia ACIMA da tabela (o teto foi conferido pela tabela): recusa sem pedir
    ws.preco, ws.criacoes = tabela + 0.5, 0
    with pytest.raises(NotCharged, match="acima da nossa tabela"):
        provedor.run(_ctx(clipe_sintetico, tmp_path))
    assert ws.criacoes == 0


def test_wavespeed_chave_nao_aparece_no_erro(ws, clipe_sintetico, tmp_path):
    ws.status_do_pedido = 400
    ws.mensagem_de_recusa = "chave chave-ws-secreta inválida para este modelo"
    with pytest.raises(NotCharged) as erro:
        get_provider("wavespeed-wan22-animate").run(_ctx(clipe_sintetico, tmp_path))
    assert "chave-ws-secreta" not in str(erro.value) and "***" in str(erro.value)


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

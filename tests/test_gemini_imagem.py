"""Gemini imagem: pedido rotulado, custo certo, recusas traduzidas e chave que nunca vaza.

Nenhum teste toca a rede: as respostas do Gemini são montadas aqui.
"""

from __future__ import annotations

import base64
import json
import struct
from pathlib import Path

import httpx
import pytest

from fabrica import artifacts, catalog, engine, services
from fabrica.config import get_settings
from fabrica.db import Attempt, Evidence, Job, Rights, Status, session_scope
from fabrica.providers import gemini_imagem, get_provider
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext

CHAVE = "AIza-chave-gemini-secreta"
PNG_SAIDA = b"\x89PNG\r\n\x1a\n" + b"imagem-gerada"


def _png(path: Path, largura: int = 360, altura: int = 640) -> Path:
    cabecalho = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
    path.write_bytes(cabecalho + struct.pack(">II", largura, altura) + b"\x08\x02\x00\x00\x00")
    return path


def _enviado(session, path: Path, project_id: str) -> str:
    """Imagem do usuário com procedência registrada (o motor confere antes de mandar)."""
    from fabrica import procedencia

    artifact = artifacts.put_file(session, path)
    procedencia.registrar_envio(session, artifact, project_id)
    return artifact.id


def _ligar(monkeypatch: pytest.MonkeyPatch, teto: float = 2) -> None:
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", str(teto))
    monkeypatch.setenv("GEMINI_API_KEY", CHAVE)
    get_settings.cache_clear()


class GeminiFalso:
    """Responde como a API generateContent do Gemini (formato conferido em 2026-12-09)."""

    def __init__(self) -> None:
        self.status = 200
        self.resposta: dict | None = None
        self.erro = "falhou"
        self.pedidos: list[httpx.Request] = []
        self.corpo: dict = {}

    def _responder(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["x-goog-api-key"] == CHAVE
        assert CHAVE not in str(request.url)
        self.pedidos.append(request)
        self.corpo = json.loads(request.content)
        if self.status != 200:
            return httpx.Response(self.status, json={"error": {"message": self.erro}})
        if self.resposta is not None:
            return httpx.Response(200, json=self.resposta)
        dados = base64.b64encode(PNG_SAIDA).decode()
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": "Aqui está."},
                                {"inlineData": {"mimeType": "image/png", "data": dados}},
                            ]
                        },
                        "finishReason": "STOP",
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 2000,
                    "candidatesTokenCount": 1130,
                    "thoughtsTokenCount": 300,
                    "candidatesTokensDetails": [
                        {"modality": "IMAGE", "tokenCount": 1120},
                        {"modality": "TEXT", "tokenCount": 10},
                    ],
                },
                "modelVersion": "gemini-nano-banana-3",
            },
        )


@pytest.fixture
def gm(monkeypatch: pytest.MonkeyPatch) -> GeminiFalso:
    falso = GeminiFalso()
    _ligar(monkeypatch)
    original = gemini_imagem._cliente

    def cliente() -> httpx.Client:
        real = original()  # confere teto e chave como o de verdade
        headers = dict(real.headers)
        real.close()
        return httpx.Client(transport=httpx.MockTransport(falso._responder), headers=headers)

    monkeypatch.setattr(gemini_imagem, "_cliente", cliente)
    return falso


def _ctx(tmp_path: Path, capacidade: str, inputs: dict, **params) -> RunContext:
    workdir = tmp_path / "trabalho"
    workdir.mkdir(exist_ok=True)
    return RunContext(capability=capacidade, params=params, inputs=inputs, workdir=workdir)


def _textos(corpo: dict) -> list[str]:
    return [p["text"] for p in corpo["contents"][0]["parts"] if "text" in p]


def _imagens(corpo: dict) -> list[dict]:
    return [p["inline_data"] for p in corpo["contents"][0]["parts"] if "inline_data" in p]


# ---------------------------------------------------------------- pedido e custo


def test_quadro_chave_rotula_cada_imagem_e_mantem_a_proporcao(gm, tmp_path):
    quadro = _png(tmp_path / "quadro.png", 360, 640)
    rosto = _png(tmp_path / "rosto.png", 512, 512)
    roupa = _png(tmp_path / "jaqueta.png", 512, 512)
    ctx = _ctx(
        tmp_path,
        Cap.KEYFRAME,
        {"quadro": quadro, "personagem": [rosto], "roupa": roupa},
        instrucao="ela segura uma xícara",
    )
    resultado = get_provider("gemini-quadro").run(ctx)
    corpo = gm.corpo
    textos = _textos(corpo)
    # prompt primeiro; cada imagem vem logo depois do seu rótulo numerado
    assert "keep exactly its framing" in textos[0] and "Image 2" in textos[0]
    assert "outfit shown in Image 3" in textos[0] and "xícara" in textos[0]
    assert textos[1].startswith("Image 1 — ORIGINAL VIDEO FRAME")
    assert textos[2].startswith("Image 2 — CHARACTER")
    assert textos[3].startswith("Image 3 — OUTFIT")
    assert len(_imagens(corpo)) == 3 and _imagens(corpo)[0]["mime_type"] == "image/png"
    config = corpo["generationConfig"]
    assert config["imageConfig"] == {"aspectRatio": "9:16", "imageSize": "1K"}
    assert config["responseModalities"] == ["TEXT", "IMAGE"]
    assert gm.pedidos[0].url.path.endswith("/gemini-nano-banana-3:generateContent")
    # resultado honesto: IA, marca d'água, custo pelo uso e pela tabela
    assert resultado.evidence == Evidence.GENERATIVE
    assert resultado.outputs["imagem"].read_bytes() == PNG_SAIDA
    assert resultado.outputs["imagem"].suffix == ".png"
    base = resultado.cost_basis
    assert base["marca_dagua"] == "SynthID"
    assert base["estimativa_tabela_usd"] == pytest.approx(0.0436)
    esperado = (2000 * 1.5 + 1120 * 30 + (10 + 300) * 7.5) / 1e6
    assert base["pelo_uso_usd"] == pytest.approx(esperado)
    assert resultado.cost_usd == pytest.approx(round(esperado, 4))
    assert [r["papel"] for r in base["imagens"]] == ["quadro", "personagem", "roupa"]


def test_proporcao_segue_o_quadro_original(gm, tmp_path):
    quadro = _png(tmp_path / "deitado.png", 1920, 1080)
    ctx = _ctx(tmp_path, Cap.KEYFRAME, {"quadro": quadro, "personagem": quadro})
    get_provider("gemini-quadro").run(ctx)
    assert gm.corpo["generationConfig"]["imageConfig"]["aspectRatio"] == "16:9"


def test_gerar_do_zero_sai_vertical_e_pede_descricao(gm, tmp_path):
    provedor = get_provider("gemini-imagem")
    resultado = provedor.run(
        _ctx(tmp_path, Cap.IMAGE_GENERATE, {}, prompt="mulher de 30 anos, cozinha", tamanho="2K")
    )
    assert gm.corpo["generationConfig"]["imageConfig"] == {"aspectRatio": "9:16", "imageSize": "2K"}
    assert _textos(gm.corpo) == ["mulher de 30 anos, cozinha"]
    assert resultado.cost_basis["tamanho"] == "2K"
    with pytest.raises(NotCharged, match="prompt"):
        provedor.run(_ctx(tmp_path, Cap.IMAGE_GENERATE, {}))


def test_edicao_troca_a_roupa_mantendo_o_resto(gm, tmp_path):
    base = _png(tmp_path / "base.png", 720, 1280)
    roupa = _png(tmp_path / "vestido.png")
    cenario = _png(tmp_path / "praia.png")
    provedor = get_provider("gemini-edicao")
    provedor.run(
        _ctx(tmp_path, Cap.IMAGE_EDIT, {"imagem": base, "roupa": roupa, "cenario": [cenario]})
    )
    textos = _textos(gm.corpo)
    assert "Keep everything that is not mentioned exactly the same" in textos[0]
    assert "outfit shown in Image 2" in textos[0] and "setting shown in Image 3" in textos[0]
    assert textos[1].startswith("Image 1 — IMAGE TO EDIT")
    # sem referência nem instrução não há o que editar: nada sai
    gm.pedidos.clear()
    with pytest.raises(NotCharged, match="diga o que muda"):
        provedor.run(_ctx(tmp_path, Cap.IMAGE_EDIT, {"imagem": base}))
    assert gm.pedidos == []


def test_estimativa_por_tamanho():
    provedor = get_provider("gemini-quadro")
    assert provedor.metered and provedor.externo

    def custo(**params) -> float:
        ctx = RunContext(capability=Cap.KEYFRAME, params=params, inputs={}, workdir=Path("."))
        return provedor.estimate_cost(ctx)[0]

    assert custo() == pytest.approx(0.0336 + 0.01)  # 1K é o padrão (melhor custo-benefício)
    assert custo(tamanho="2K") == pytest.approx(0.0504 + 0.01)
    assert custo(tamanho="4k") == pytest.approx(0.113 + 0.01)
    assert custo(tamanho="8K") == pytest.approx(0.3402 + 0.01)
    assert custo(resolucao="baixa") == pytest.approx(0.0436)  # parâmetro do vídeo: ignorado
    with pytest.raises(NotCharged, match="não existe"):
        custo(tamanho="16K")


def test_catalogo_declara_os_tres_como_pagos():
    for entrada_id, cap in (
        ("gemini-imagem", Cap.IMAGE_GENERATE),
        ("gemini-quadro", Cap.KEYFRAME),
        ("gemini-edicao", Cap.IMAGE_EDIT),
    ):
        entrada = catalog.choose(cap, entrada_id)
        assert entrada.state == "candidato" and entrada.raw["custo"]["tipo"] == "pago"
        assert get_provider(entrada.provider).metered


# ---------------------------------------------------------------- recusas


def test_sem_chave_ou_sem_teto_nada_sai(monkeypatch, tmp_path):
    chamadas: list[str] = []
    monkeypatch.setattr(
        gemini_imagem.httpx.Client, "post", lambda *a, **k: chamadas.append("saiu")
    )
    quadro = _png(tmp_path / "q.png")
    ctx = _ctx(tmp_path, Cap.KEYFRAME, {"quadro": quadro, "personagem": quadro})
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "2")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    with pytest.raises(NotCharged, match="GEMINI_API_KEY"):
        get_provider("gemini-quadro").run(ctx)
    monkeypatch.setenv("GEMINI_API_KEY", CHAVE)
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "0")
    get_settings.cache_clear()
    with pytest.raises(NotCharged, match="gasto pago está desligado"):
        get_provider("gemini-quadro").run(ctx)
    assert chamadas == []


def test_filtro_de_seguranca_explica_o_motivo_e_mantem_a_reserva(gm, tmp_path):
    quadro = _png(tmp_path / "q.png")
    ctx = _ctx(tmp_path, Cap.KEYFRAME, {"quadro": quadro, "personagem": quadro})
    gm.resposta = {"promptFeedback": {"blockReason": "PROHIBITED_CONTENT"}}
    with pytest.raises(ProviderError, match="filtro de segurança.*PROHIBITED_CONTENT") as erro:
        get_provider("gemini-quadro").run(ctx)
    assert not isinstance(erro.value, NotCharged)  # não confirmado como gratuito
    gm.resposta = {
        "candidates": [
            {"finishReason": "IMAGE_SAFETY", "content": {"parts": [{"text": "não posso"}]}}
        ]
    }
    with pytest.raises(ProviderError, match="IMAGE_SAFETY.*não posso") as erro:
        get_provider("gemini-quadro").run(ctx)
    assert not isinstance(erro.value, NotCharged)


def test_resposta_sem_imagem(gm, tmp_path):
    gm.resposta = {
        "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "Descreva"}]}}]
    }
    with pytest.raises(ProviderError, match="sem imagem.*Descreva") as erro:
        get_provider("gemini-imagem").run(_ctx(tmp_path, Cap.IMAGE_GENERATE, {}, prompt="x"))
    assert not isinstance(erro.value, NotCharged)


def test_limite_de_taxa_e_recusas_claras_nao_cobram(gm, tmp_path):
    provedor = get_provider("gemini-imagem")
    ctx = _ctx(tmp_path, Cap.IMAGE_GENERATE, {}, prompt="x")
    gm.status = 429
    with pytest.raises(NotCharged, match="limite de uso"):
        provedor.run(ctx)
    gm.status = 400
    with pytest.raises(NotCharged, match="recusou o pedido"):
        provedor.run(ctx)
    gm.status = 402  # crédito pré-pago esgotado (visto de verdade em 2026-12-09)
    with pytest.raises(NotCharged, match="falta de crédito pré-pago"):
        provedor.run(ctx)
    gm.status = 403
    with pytest.raises(NotCharged, match="não aceitou a chave"):
        provedor.run(ctx)
    gm.status = 500  # erro do lado deles: na dúvida a reserva fica
    with pytest.raises(ProviderError) as erro:
        provedor.run(ctx)
    assert not isinstance(erro.value, NotCharged)


def test_limite_de_referencias(gm, tmp_path):
    quadro = _png(tmp_path / "q.png")
    provedor = get_provider("gemini-quadro")
    rostos = [_png(tmp_path / f"r{i}.png") for i in range(5)]
    with pytest.raises(NotCharged, match="até 4 imagens de personagem"):
        provedor.run(_ctx(tmp_path, Cap.KEYFRAME, {"quadro": quadro, "personagem": rostos}))
    objetos = [_png(tmp_path / f"o{i}.png") for i in range(10)]  # + o quadro = 11
    with pytest.raises(NotCharged, match="até 14 imagens"):
        entradas = {"quadro": quadro, "personagem": quadro, "objeto": objetos}
        provedor.run(_ctx(tmp_path, Cap.KEYFRAME, entradas))
    assert gm.pedidos == []


def test_a_chave_nunca_aparece_no_erro(gm, tmp_path):
    gm.status, gm.erro = 400, f"API key {CHAVE} inválida para este modelo"
    with pytest.raises(NotCharged) as erro:
        get_provider("gemini-imagem").run(_ctx(tmp_path, Cap.IMAGE_GENERATE, {}, prompt="x"))
    assert CHAVE not in str(erro.value) and "***" in str(erro.value)


# ---------------------------------------------------------------- pelo motor


def test_pelo_motor_o_quadro_para_no_portao_com_custo_registrado(gm, clipe_sintetico, tmp_path):
    rosto = _png(tmp_path / "rosto.png")
    with session_scope() as session:
        project = services.create_project(session, "Gemini no motor")
        source = services.import_source(session, project, clipe_sintetico, rights=Rights.LICENSED)
        job = engine.create_job(
            session,
            project_id=project.id,
            source_id=source.id,
            recipe_id="modelar",
            params={"tomadas": [0], "referencia_artifact": _enviado(session, rosto, project.id)},
            provider_overrides={Cap.KEYFRAME: "gemini-quadro", Cap.REPLACE_CHARACTER: "simulado"},
        )
        job_id = job.id
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        tarefa = next(t for t in session.get(Job, job_id).tasks if t.key == "t000/quadro-chave")
        tentativa: Attempt = tarefa.last_attempt
        assert tentativa.provider == "gemini-quadro"
        # custo medido pelo uso que o serviço informou: é ele que o motor registra
        assert tentativa.cost_basis["pelo_uso_usd"] == pytest.approx(0.038925)
        assert tentativa.cost_usd == pytest.approx(0.0389, abs=1e-4)
        assert tentativa.cost_basis["reservado_usd"] == pytest.approx(0.0436)
        assert tentativa.cost_basis["marca_dagua"] == "SynthID"
    assert len(gm.pedidos) == 1

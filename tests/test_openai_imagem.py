"""OpenAI imagem: pedido rotulado, tamanho vertical, custo certo, recusas traduzidas, chave segura.

Nenhum teste toca a rede: as respostas da OpenAI são montadas aqui (formato da referência
oficial de images/edits, conferido em 2026-12-09).
"""

from __future__ import annotations

import base64
import json
import struct
from fractions import Fraction
from pathlib import Path

import httpx
import pytest

from fabrica import artifacts, catalog, engine, services
from fabrica.config import get_settings
from fabrica.db import Attempt, Evidence, Job, Rights, Status, session_scope
from fabrica.media import ffmpeg
from fabrica.providers import get_provider, openai_imagem
from fabrica.providers._imagem_por_referencia import png_size
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext

CHAVE = "sk-proj-chave-openai-secreta"


def _cabecalho_png(largura: int, altura: int) -> bytes:
    cabecalho = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
    return cabecalho + struct.pack(">II", largura, altura) + b"\x08\x02\x00\x00\x00"


def _png(path: Path, largura: int = 360, altura: int = 640) -> Path:
    path.write_bytes(_cabecalho_png(largura, altura))
    return path


def _enviado(session, path: Path, project_id: str) -> str:
    """Imagem do usuário com procedência registrada (o motor confere antes de mandar)."""
    from fabrica import procedencia

    artifact = artifacts.put_file(session, path)
    procedencia.registrar_envio(session, artifact, project_id)
    return artifact.id


def _ligar(monkeypatch: pytest.MonkeyPatch, teto: float = 2) -> None:
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", str(teto))
    monkeypatch.setenv("OPENAI_API_KEY", CHAVE)
    get_settings.cache_clear()


USO = {
    "input_tokens": 3100,
    "input_tokens_details": {"image_tokens": 3000, "text_tokens": 100},
    "output_tokens": 1400,
    "output_tokens_details": {"image_tokens": 1400, "text_tokens": 0},
    "total_tokens": 4500,
}


class OpenAIFalsa:
    """Responde como /v1/images/generations e /v1/images/edits."""

    def __init__(self) -> None:
        self.status = 200
        self.erro: dict = {"message": "falhou"}
        self.resposta: dict | None = None
        self.saida = _cabecalho_png(864, 1536)
        self.pedidos: list[httpx.Request] = []

    def _responder(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == f"Bearer {CHAVE}"
        assert CHAVE not in str(request.url)
        request.read()
        self.pedidos.append(request)
        if self.status != 200:
            return httpx.Response(self.status, json={"error": self.erro})
        if self.resposta is not None:
            return httpx.Response(200, json=self.resposta)
        dados = base64.b64encode(self.saida).decode()
        return httpx.Response(
            200,
            json={"created": 1, "model": "gpt-image-2.6-sunburst",
                  "data": [{"b64_json": dados}], "usage": USO},
        )  # fmt: skip

    @property
    def ultimo(self) -> httpx.Request:
        return self.pedidos[-1]


@pytest.fixture
def oa(monkeypatch: pytest.MonkeyPatch) -> OpenAIFalsa:
    falsa = OpenAIFalsa()
    _ligar(monkeypatch)
    original = openai_imagem._cliente

    def cliente() -> httpx.Client:
        real = original()  # confere teto e chave como o de verdade
        headers = dict(real.headers)
        real.close()
        return httpx.Client(transport=httpx.MockTransport(falsa._responder), headers=headers)

    monkeypatch.setattr(openai_imagem, "_cliente", cliente)
    return falsa


def _ctx(tmp_path: Path, capacidade: str, inputs: dict, **params) -> RunContext:
    workdir = tmp_path / "trabalho"
    workdir.mkdir(exist_ok=True)
    return RunContext(capability=capacidade, params=params, inputs=inputs, workdir=workdir)


def _multipart(request: httpx.Request) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """Campos de texto e (nome do arquivo, tipo) das imagens, na ordem enviada."""
    tipo = request.headers["content-type"]
    assert tipo.startswith("multipart/form-data")
    fronteira = tipo.split("boundary=")[1].encode()
    campos: dict[str, str] = {}
    imagens: list[tuple[str, str]] = []
    for parte in request.content.split(b"--" + fronteira)[1:-1]:
        cabeca, _, corpo = parte.strip(b"\r\n").partition(b"\r\n\r\n")
        texto = cabeca.decode()
        nome = texto.split('name="')[1].split('"')[0]
        if "filename=" in texto:
            arquivo = texto.split('filename="')[1].split('"')[0]
            mime = texto.split("Content-Type: ")[1].strip()
            assert nome == "image[]"
            imagens.append((arquivo, mime))
        else:
            campos[nome] = corpo.decode()
    return campos, imagens


# ---------------------------------------------------------------- pedido e custo


def test_quadro_chave_manda_as_imagens_na_ordem_com_cada_papel_rotulado(oa, tmp_path):
    quadro = _png(tmp_path / "quadro.png", 360, 640)
    rosto = _png(tmp_path / "rosto.png", 512, 512)
    roupa = _png(tmp_path / "jaqueta.png", 512, 512)
    ctx = _ctx(
        tmp_path,
        Cap.KEYFRAME,
        {"quadro": quadro, "personagem": [rosto], "roupa": roupa},
        instrucao="ela segura uma xícara",
    )
    resultado = get_provider("openai-quadro").run(ctx)
    assert oa.ultimo.url.path == "/v1/images/edits"
    campos, imagens = _multipart(oa.ultimo)
    assert [i[0] for i in imagens] == ["quadro.png", "rosto.png", "jaqueta.png"]
    assert all(i[1] == "image/png" for i in imagens)
    prompt = campos["prompt"]
    assert "keep exactly its framing" in prompt and "Image 2" in prompt
    assert "outfit shown in Image 3" in prompt and "xícara" in prompt
    assert "Image 1 — ORIGINAL VIDEO FRAME" in prompt
    assert "Image 2 — CHARACTER" in prompt and "Image 3 — OUTFIT" in prompt
    assert campos["model"] == "gpt-image-2.6-sunburst"
    assert campos["size"] == "864x1536"  # 9:16 exato, lados múltiplos de 16
    assert campos["quality"] == "medium" and campos["output_format"] == "png"
    # resultado honesto: IA, custo pelo uso e estimativa, sem ajuste de proporção
    assert resultado.evidence == Evidence.GENERATIVE
    assert resultado.outputs["imagem"].read_bytes() == oa.saida
    base = resultado.cost_basis
    esperado = (100 * 5 + 3000 * 8 + 1400 * 30) / 1e6
    assert base["pelo_uso_usd"] == pytest.approx(esperado)
    assert resultado.cost_usd == pytest.approx(round(esperado, 4))
    assert "preço por imagem não publicado" in base["observacao"]
    assert base["ajuste_de_proporcao"]["feito"].startswith("nenhum")
    assert [r["papel"] for r in base["imagens"]] == ["quadro", "personagem", "roupa"]


def test_gerar_so_com_texto_usa_generations_em_json(oa, tmp_path):
    provedor = get_provider("openai-imagem")
    resultado = provedor.run(
        _ctx(tmp_path, Cap.IMAGE_GENERATE, {}, prompt="mulher de 30 anos, cozinha",
             tamanho="2K", qualidade="high")
    )  # fmt: skip
    assert oa.ultimo.url.path == "/v1/images/generations"
    corpo = json.loads(oa.ultimo.content)
    assert corpo["prompt"] == "mulher de 30 anos, cozinha"
    assert corpo["size"] == "1152x2048" and corpo["quality"] == "high" and corpo["n"] == 1
    assert resultado.cost_basis["tamanho"] == "1152x2048"
    with pytest.raises(NotCharged, match="prompt"):
        provedor.run(_ctx(tmp_path, Cap.IMAGE_GENERATE, {}))


def test_edicao_troca_a_roupa_mantendo_o_resto(oa, tmp_path):
    base = _png(tmp_path / "base.png", 720, 1280)
    roupa = _png(tmp_path / "vestido.png")
    cenario = _png(tmp_path / "praia.png")
    provedor = get_provider("openai-edicao")
    provedor.run(
        _ctx(tmp_path, Cap.IMAGE_EDIT, {"imagem": base, "roupa": roupa, "cenario": [cenario]})
    )
    campos, imagens = _multipart(oa.ultimo)
    assert [i[0] for i in imagens] == ["base.png", "vestido.png", "praia.png"]
    assert "Keep everything that is not mentioned exactly the same" in campos["prompt"]
    assert "Image 1 — IMAGE TO EDIT" in campos["prompt"]
    oa.pedidos.clear()
    with pytest.raises(NotCharged, match="diga o que muda"):
        provedor.run(_ctx(tmp_path, Cap.IMAGE_EDIT, {"imagem": base}))
    assert oa.pedidos == []


def test_tamanhos_aceitos_pela_api():
    tamanho = openai_imagem.tamanho_para
    assert tamanho(Fraction(9, 16), "1K") == (864, 1536)
    assert tamanho(Fraction(9, 16), "2K") == (1152, 2048)
    assert tamanho(Fraction(9, 16), "4K") == (2160, 3840)
    assert tamanho(Fraction(16, 9), "1K") == (1536, 864)
    # quadrado em 4K passaria do total de pixels: reduz até caber
    largura, altura = tamanho(Fraction(1, 1), "4K")
    assert largura * altura <= 8_294_400 and largura % 16 == 0 and largura == altura
    # proporção fora de 1:3–3:1 é trazida para o limite
    largura, altura = tamanho(Fraction(1, 5), "1K")
    assert (largura, altura) == (512, 1536)


def test_estimativa_por_tamanho_e_qualidade_erra_para_cima(tmp_path):
    provedor = get_provider("openai-quadro")
    assert provedor.metered and provedor.externo

    def custo(inputs: dict | None = None, **params) -> float:
        ctx = RunContext(
            capability=Cap.KEYFRAME, params=params, inputs=inputs or {}, workdir=tmp_path
        )
        return provedor.estimate_cost(ctx)[0]

    fator = 864 * 1536 / (1024 * 1536)
    assert custo() == pytest.approx(round(1584 * fator * 30 / 1e6 + 0.005, 4), abs=1e-4)
    assert custo(qualidade="high") == pytest.approx(
        round(6240 * fator * 30 / 1e6 + 0.005, 4), abs=1e-4
    )
    assert custo(qualidade="low") < custo() < custo(qualidade="high") < custo(qualidade="xhigh")
    assert custo(qualidade="auto") == custo(qualidade="max")
    assert custo(tamanho="2K") > custo()
    # cada imagem de entrada soma a margem (2000 tokens x US$ 8/1M; medido: ~920)
    quadro = _png(tmp_path / "q.png")
    com_duas = custo({"quadro": quadro, "personagem": [quadro]})
    assert com_duas == pytest.approx(custo() + 2 * 2000 * 8 / 1e6, abs=1e-4)
    # acima do preço por imagem do gpt-image-2 (medium retrato US$ 0,041): trava erra para cima
    assert custo(tamanho="1K") * (1024 * 1536) / (864 * 1536) > 0.041
    with pytest.raises(NotCharged, match="não existe"):
        custo(tamanho="16K")
    with pytest.raises(NotCharged, match="qualidade"):
        custo(qualidade="ultra")


def test_catalogo_declara_os_tres_como_pagos():
    for entrada_id, cap in (
        ("openai-imagem", Cap.IMAGE_GENERATE),
        ("openai-quadro", Cap.KEYFRAME),
        ("openai-edicao", Cap.IMAGE_EDIT),
    ):
        entrada = catalog.choose(cap, entrada_id)
        assert entrada.state == "candidato" and entrada.raw["custo"]["tipo"] == "pago"
        assert get_provider(entrada.provider).metered


def test_linha_do_catalogo_pode_fixar_a_qualidade(tmp_path):
    entrada = catalog.choose(Cap.KEYFRAME, "openai-quadro-alta")
    provedor = get_provider(entrada.provider)
    assert entrada.provider == "openai-quadro"

    def qualidade(params: dict) -> str:
        ctx = RunContext(Cap.KEYFRAME, params, {}, tmp_path, entry=dict(entrada.raw))
        return provedor.estimate_cost(ctx)[1]["qualidade"]

    assert qualidade({}) == "high"
    assert qualidade({"qualidade": "low"}) == "low"  # parâmetro da etapa vence


# ---------------------------------------------------------------- proporção


def _png_real(path: Path, largura: int, altura: int) -> Path:
    ffmpeg._ffmpeg(
        "-f", "lavfi", "-i", f"color=c=red:s={largura}x{altura}", "-frames:v", "1", str(path)
    )  # fmt: skip
    return path


def test_proporcao_diferente_e_recortada_e_escalada_para_o_quadro(oa, tmp_path):
    # quadro 3:5 (não sai exato em múltiplos de 16 no lado de 1536)
    quadro = _png(tmp_path / "quadro.png", 300, 500)
    gerada = _png_real(tmp_path / "gerada.png", 928, 1536)  # o que a "API" devolveu
    oa.saida = gerada.read_bytes()
    ctx = _ctx(tmp_path, Cap.KEYFRAME, {"quadro": quadro, "personagem": quadro})
    resultado = get_provider("openai-quadro").run(ctx)
    campos, _ = _multipart(oa.ultimo)
    assert campos["size"] == "928x1536"
    assert png_size(resultado.outputs["imagem"]) == (300, 500)
    ajuste = resultado.cost_basis["ajuste_de_proporcao"]
    assert ajuste["feito"].startswith("recorte central") and ajuste["final"] == "300x500"
    assert ajuste["gerada"] == "928x1536" and ajuste["recorte"] == "922x1536"


# ---------------------------------------------------------------- recusas


def test_sem_chave_ou_sem_teto_nada_sai(monkeypatch, tmp_path):
    chamadas: list[str] = []
    monkeypatch.setattr(openai_imagem.httpx.Client, "post", lambda *a, **k: chamadas.append("saiu"))
    quadro = _png(tmp_path / "q.png")
    ctx = _ctx(tmp_path, Cap.KEYFRAME, {"quadro": quadro, "personagem": quadro})
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "2")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()
    with pytest.raises(NotCharged, match="OPENAI_API_KEY"):
        get_provider("openai-quadro").run(ctx)
    monkeypatch.setenv("OPENAI_API_KEY", CHAVE)
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "0")
    get_settings.cache_clear()
    with pytest.raises(NotCharged, match="gasto pago está desligado"):
        get_provider("openai-quadro").run(ctx)
    assert chamadas == []


def test_erros_claros_antes_de_gerar_nao_cobram(oa, tmp_path):
    provedor = get_provider("openai-imagem")
    ctx = _ctx(tmp_path, Cap.IMAGE_GENERATE, {}, prompt="x")
    oa.status, oa.erro = 401, {"message": "Incorrect API key", "code": "invalid_api_key"}
    with pytest.raises(NotCharged, match="não aceitou a chave"):
        provedor.run(ctx)
    oa.status = 429
    oa.erro = {"message": "You exceeded your current quota", "code": "insufficient_quota"}
    with pytest.raises(NotCharged, match="sem saldo.*billing"):
        provedor.run(ctx)
    # visto de verdade em 2026-12-10: sem crédito, mas sem o código insufficient_quota
    oa.erro = {"message": "You have no credits remaining. Add credits to continue using the API"}
    with pytest.raises(NotCharged, match="sem saldo.*billing"):
        provedor.run(ctx)
    oa.erro = {"message": "Rate limit reached", "code": "rate_limit_exceeded"}
    with pytest.raises(NotCharged, match="limite de uso"):
        provedor.run(ctx)
    oa.status = 403
    oa.erro = {"message": "Your organization must be verified to use the model "
               "`gpt-image-2.6-sunburst`."}  # fmt: skip
    with pytest.raises(NotCharged, match="organização seja verificada.*Verify Organization"):
        provedor.run(ctx)
    oa.status, oa.erro = 400, {"message": "Invalid size", "code": "invalid_value"}
    with pytest.raises(NotCharged, match="recusou o pedido.*Invalid size"):
        provedor.run(ctx)
    oa.status = 500  # erro do lado deles: na dúvida a reserva fica
    with pytest.raises(ProviderError) as erro:
        provedor.run(ctx)
    assert not isinstance(erro.value, NotCharged)


def test_recusa_por_politica_de_conteudo_explica_o_motivo(oa, tmp_path):
    provedor = get_provider("openai-imagem")
    ctx = _ctx(tmp_path, Cap.IMAGE_GENERATE, {}, prompt="x")
    oa.status = 400
    oa.erro = {
        "message": "Your request was rejected by the safety system.",
        "type": "image_generation_user_error",
        "code": "moderation_blocked",
        "moderation_details": {"moderation_stage": "input", "categories": ["violence"]},
    }
    with pytest.raises(NotCharged, match="política de conteúdo.*input.*violence.*safety"):
        provedor.run(ctx)
    oa.erro["moderation_details"]["moderation_stage"] = "output"
    with pytest.raises(ProviderError, match="política de conteúdo.*output") as erro:
        provedor.run(ctx)
    assert not isinstance(erro.value, NotCharged)  # depois de gerar: reserva fica


def test_resposta_sem_imagem(oa, tmp_path):
    oa.resposta = {"created": 1, "data": [], "usage": USO}
    with pytest.raises(ProviderError, match="sem imagem") as erro:
        get_provider("openai-imagem").run(_ctx(tmp_path, Cap.IMAGE_GENERATE, {}, prompt="x"))
    assert not isinstance(erro.value, NotCharged)


def test_limite_de_16_imagens(oa, tmp_path):
    quadro = _png(tmp_path / "q.png")
    objetos = [_png(tmp_path / f"o{i}.png") for i in range(15)]  # + quadro + personagem = 17
    entradas = {"quadro": quadro, "personagem": quadro, "objeto": objetos}
    with pytest.raises(NotCharged, match="até 16 imagens"):
        get_provider("openai-quadro").run(_ctx(tmp_path, Cap.KEYFRAME, entradas))
    assert oa.pedidos == []


def test_a_chave_nunca_aparece_no_erro(oa, tmp_path):
    oa.status, oa.erro = 400, {"message": f"API key {CHAVE} inválida para este modelo"}
    with pytest.raises(NotCharged) as erro:
        get_provider("openai-imagem").run(_ctx(tmp_path, Cap.IMAGE_GENERATE, {}, prompt="x"))
    assert CHAVE not in str(erro.value) and "***" in str(erro.value)


# ---------------------------------------------------------------- pelo motor


def test_pelo_motor_o_quadro_para_no_portao_com_custo_registrado(oa, clipe_sintetico, tmp_path):
    rosto = _png(tmp_path / "rosto.png")
    with session_scope() as session:
        project = services.create_project(session, "OpenAI no motor")
        source = services.import_source(session, project, clipe_sintetico, rights=Rights.LICENSED)
        job = engine.create_job(
            session,
            project_id=project.id,
            source_id=source.id,
            recipe_id="modelar",
            params={"tomadas": [0], "referencia_artifact": _enviado(session, rosto, project.id)},
            provider_overrides={Cap.KEYFRAME: "openai-quadro", Cap.REPLACE_CHARACTER: "simulado"},
        )
        job_id = job.id
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        tarefa = next(t for t in session.get(Job, job_id).tasks if t.key == "t000/quadro-chave")
        tentativa: Attempt = tarefa.last_attempt
        assert tentativa.provider == "openai-quadro"
        assert tentativa.cost_basis["pelo_uso_usd"] == pytest.approx(0.0665)
        # custo medido pelo uso que o serviço informou: é ele que o motor registra
        assert tentativa.cost_basis["custo_medido"] is True
        assert tentativa.cost_usd == pytest.approx(tentativa.cost_basis["pelo_uso_usd"], abs=1e-4)
        assert tentativa.cost_basis["reservado_usd"] == pytest.approx(
            tentativa.cost_basis["estimativa_tabela_usd"]
        )
    assert len(oa.pedidos) == 1


# ---------------------------------------------------------------- ficha de personagem (SPEC-004)


def test_identidade_da_ficha_manda_o_mestre_como_referencia_de_personagem(oa, tmp_path):
    """`openai-identidade` atende `image.edit_identity`: o rosto-mestre (entrada `referencia`
    da receita `ficha`) vai como imagem de personagem, pelo mesmo caminho do openai-imagem."""
    mestre = _png(tmp_path / "mestre.png", 864, 1536)
    provedor = get_provider("openai-identidade")
    ctx = _ctx(tmp_path, Cap.IMAGE_EDIT_IDENTITY, {"referencia": mestre},
               prompt="Same person, full side profile", papel="perfil", semente=2000)  # fmt: skip
    usd, base = provedor.estimate_cost(ctx)
    assert base["imagens_de_entrada"] == 1 and usd > 0
    resultado = provedor.run(ctx)
    assert oa.ultimo.url.path == "/v1/images/edits"
    campos, imagens = _multipart(oa.ultimo)
    assert [i[0] for i in imagens] == ["mestre.png"]
    assert "full side profile" in campos["prompt"]
    assert "exactly the one shown in Image 1" in campos["prompt"]
    assert campos["size"] == "864x1536"
    assert resultado.evidence == Evidence.GENERATIVE
    assert resultado.outputs["imagem"].name == "variacao.png"
    assert resultado.cost_basis["custo_medido"] is True
    assert "referencia" in ctx.inputs  # o contexto do motor não é alterado
    entrada = catalog.choose(Cap.IMAGE_EDIT_IDENTITY, "openai-identidade")
    assert entrada.raw["custo"]["tipo"] == "pago" and get_provider(entrada.provider).metered
    with pytest.raises(ProviderError, match="não atende"):
        provedor.run(_ctx(tmp_path, Cap.IMAGE_GENERATE, {}, prompt="x"))

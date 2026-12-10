"""OpenAI: tradução, roteiro e juiz. Mesmo formato do Claude, custo certo, chave que não vaza.

Nenhum teste toca a rede: a Responses API é imitada com `httpx.MockTransport` (formato da
documentação oficial, conferido em 2026-12-09).
"""

from __future__ import annotations

import base64
import json
import math
import uuid
from pathlib import Path

import httpx
import pytest

from fabrica import engine, services
from fabrica.config import get_settings
from fabrica.db import Evidence, Job, Rights, Status, session_scope
from fabrica.media import ffmpeg
from fabrica.providers import _texto_comum, get_provider, openai_texto, whisper_local
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext

CHAVE = "sk-proj-chave-openai-texto-secreta"

FALA = [
    {"inicio": 0.2, "fim": 1.0, "texto": "Olá, pessoal!"},
    {"inicio": 1.0, "fim": 5.0, "texto": "Hoje vamos fazer um bolo de cenoura maravilhoso."},
]
TRADUCAO = ["Hey, everyone!", "Today we're making an amazing carrot cake."]
TERRA = (1000 * 2 + 500 * 12) / 1e6  # usage padrão × preço do gpt-5.6-terra
SOL = (1000 * 5 + 500 * 30) / 1e6


def _ligar(monkeypatch: pytest.MonkeyPatch, teto: float = 2) -> None:
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", str(teto))
    monkeypatch.setenv("OPENAI_API_KEY", CHAVE)
    get_settings.cache_clear()


def _dados_transcricao(idioma: str = "pt") -> dict:
    return {
        "idioma": idioma,
        "duracao": 6.0,
        "texto": " ".join(s["texto"] for s in FALA),
        "segmentos": [dict(s) for s in FALA],
    }


def _transcricao(path: Path, idioma: str = "pt") -> Path:
    path.write_text(json.dumps(_dados_transcricao(idioma), ensure_ascii=False), encoding="utf-8")
    return path


def _resposta(
    dados: object = None,
    *,
    texto: str | None = None,
    model: str = "gpt-5.6-terra",
    entrada: int = 1000,
    saida: int = 500,
    cache: int = 0,
    raciocinio: int = 100,
    status: str = "completed",
    recusa: str | None = None,
) -> dict:
    parte = (
        {"type": "refusal", "refusal": recusa}
        if recusa is not None
        else {"type": "output_text", "text": texto if texto is not None else json.dumps(dados),
              "annotations": []}
    )  # fmt: skip
    corpo = {
        "id": "resp_teste",
        "object": "response",
        "status": status,
        "model": model,
        "output": [
            {"type": "reasoning", "id": "rs_1", "summary": []},
            {"type": "message", "id": "msg_1", "role": "assistant", "content": [parte]},
        ],
        "usage": {
            "input_tokens": entrada,
            "input_tokens_details": {"cached_tokens": cache},
            "output_tokens": saida,
            "output_tokens_details": {"reasoning_tokens": raciocinio},
            "total_tokens": entrada + saida,
        },
    }
    if status == "incomplete":
        corpo["incomplete_details"] = {"reason": "max_output_tokens"}
    return corpo


def _traducao_ok(textos: list[str] = TRADUCAO, **kw) -> dict:
    return _resposta({"segmentos": [{"indice": i, "texto": t} for i, t in enumerate(textos)]}, **kw)


def _erro(status: int, codigo: str, mensagem: str) -> tuple[int, dict]:
    return status, {"error": {"message": mensagem, "type": "x", "code": codigo}}


class OpenAIFalsa:
    """Responde como POST /v1/responses."""

    def __init__(self) -> None:
        self.respostas: list[tuple[int, dict] | dict] = []
        self.pedidos: list[dict] = []
        self.brutos: list[bytes] = []

    def _responder(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == f"Bearer {CHAVE}"
        assert str(request.url) == "https://api.openai.com/v1/responses"
        self.brutos.append(request.content)
        self.pedidos.append(json.loads(request.content))
        item = self.respostas.pop(0)
        status, corpo = item if isinstance(item, tuple) else (200, item)
        return httpx.Response(status, json=corpo, headers={"retry-after": "0"})


@pytest.fixture
def oa(monkeypatch: pytest.MonkeyPatch) -> OpenAIFalsa:
    falsa = OpenAIFalsa()
    _ligar(monkeypatch)
    original = openai_texto._cliente

    def cliente() -> httpx.Client:
        real = original()  # confere teto e chave como o de verdade
        headers = dict(real.headers)
        real.close()
        return httpx.Client(transport=httpx.MockTransport(falsa._responder), headers=headers)

    monkeypatch.setattr(openai_texto, "_cliente", cliente)
    monkeypatch.setattr(openai_texto, "_esperar", lambda s: None)
    return falsa


def _ctx(tmp_path: Path, cap: str, params: dict | None = None, **inputs) -> RunContext:
    workdir = tmp_path / "trabalho"
    workdir.mkdir(exist_ok=True)
    return RunContext(capability=cap, params=params or {}, inputs=inputs, workdir=workdir)


def _ctx_traducao(tmp_path: Path, **params) -> RunContext:
    t = _transcricao(tmp_path / "transcricao-original.json")
    return _ctx(tmp_path, Cap.TRANSLATE, {"idioma_destino": "en", **params}, transcricao=t)


# ---------------------------------------------------------------- tradução


def test_pedido_de_traducao_usa_modelo_esquema_estrito_e_nada_que_a_api_recusa(oa, tmp_path):
    oa.respostas = [_traducao_ok()]
    get_provider("openai-traducao").run(_ctx_traducao(tmp_path, tom="descontraído"))
    corpo = oa.pedidos[0]
    assert corpo["model"] == "gpt-5.6-terra"
    formato = corpo["text"]["format"]
    assert formato["type"] == "json_schema" and formato["strict"] is True
    assert formato["schema"] == _texto_comum.SCHEMA_TRADUCAO and formato["name"] == "traducao"
    assert corpo["reasoning"] == {"effort": "low"} and corpo["store"] is False
    assert corpo["instructions"] == _texto_comum.SYSTEM_TRADUCAO
    # limite de saída com o nome da Responses API; nada de amostragem nem nome antigo
    assert not {"temperature", "top_p", "max_tokens", "max_completion_tokens"} & set(corpo)
    assert 0 < corpo["max_output_tokens"] < 2000  # realista: ~2× a entrada + reserva curta
    bloco = corpo["input"][0]["content"][0]
    assert corpo["input"][0]["role"] == "user" and bloco["type"] == "input_text"
    enviado = json.loads(bloco["text"])
    assert enviado["idioma_destino"] == "en" and enviado["tom"] == "descontraído"
    assert enviado["segmentos"][0] == {
        "indice": 0, "duracao_s": 0.8, "max_caracteres": 14, "texto": "Olá, pessoal!"
    }  # fmt: skip
    bruto = oa.brutos[0].decode()
    assert str(tmp_path) not in bruto and str(tmp_path).replace("\\", "\\\\") not in bruto


def test_traducao_preserva_segmentos_e_tempos_no_mesmo_formato_do_claude(oa, tmp_path):
    oa.respostas = [_traducao_ok()]
    resultado = get_provider("openai-traducao").run(_ctx_traducao(tmp_path))
    assert resultado.evidence == Evidence.GENERATIVE and resultado.model == "gpt-5.6-terra"
    assert resultado.model_version == "openai:gpt-5.6-terra · esforço low"
    dados = json.loads(resultado.outputs["transcricao"].read_text(encoding="utf-8"))
    assert set(dados) == {"idioma", "duracao", "texto", "segmentos", "tempos", "traduzido_de"}
    assert dados["idioma"] == "en" and dados["traduzido_de"] == "pt"
    assert dados["tempos"] == "estimados" and dados["duracao"] == 6.0
    assert [s["texto"] for s in dados["segmentos"]] == TRADUCAO
    for seg, original in zip(dados["segmentos"], FALA, strict=True):
        assert (seg["inicio"], seg["fim"]) == (original["inicio"], original["fim"])
        assert [p["palavra"] for p in seg["palavras"]] == seg["texto"].split()
        assert seg["palavras"][-1]["fim"] == seg["fim"]


def test_resposta_invalida_tem_uma_nova_tentativa_e_depois_erro_claro(oa, tmp_path):
    provedor = get_provider("openai-traducao")
    oa.respostas = [_traducao_ok(TRADUCAO[:1]), _traducao_ok()]
    resultado = provedor.run(_ctx_traducao(tmp_path))
    assert len(oa.pedidos) == 2
    reforco = oa.pedidos[1]["input"][0]["content"][-1]["text"]
    assert "vieram 1 segmentos; eram 2" in reforco
    assert resultado.cost_usd == pytest.approx(2 * TERRA)
    assert len(resultado.cost_basis["chamadas"]) == 2
    # duas inválidas: erro claro, e a cobrança fica
    oa.pedidos.clear()
    oa.respostas = [_traducao_ok(["Hey!", "  "]), _resposta(texto="não é json")]
    with pytest.raises(ProviderError, match="fora do formato esperado 2 vezes") as erro:
        provedor.run(_ctx_traducao(tmp_path))
    assert not isinstance(erro.value, NotCharged)
    # cortada pelo limite de saída: a nova tentativa pede o dobro
    oa.pedidos.clear()
    oa.respostas = [_resposta(texto='{"segm', status="incomplete"), _traducao_ok()]
    provedor.run(_ctx_traducao(tmp_path))
    primeiro, segundo = (p["max_output_tokens"] for p in oa.pedidos)
    assert segundo == 2 * primeiro
    # recusa do modelo: cobrada, com o motivo
    oa.respostas = [_resposta(recusa="não posso ajudar com isso")]
    with pytest.raises(ProviderError, match="recusou o pedido") as erro:
        provedor.run(_ctx_traducao(tmp_path))
    assert not isinstance(erro.value, NotCharged)


def test_traducao_sem_fala_ou_no_mesmo_idioma_nao_chama(oa, tmp_path):
    provedor = get_provider("openai-traducao")
    vazia = tmp_path / "vazia.json"
    vazia.write_text(json.dumps(whisper_local.transcricao_vazia(6.0, "pt")), encoding="utf-8")
    ctx = _ctx(tmp_path, Cap.TRANSLATE, {"idioma_destino": "en"}, transcricao=vazia)
    assert provedor.estimate_cost(ctx)[0] == 0
    assert provedor.run(ctx).cost_usd == 0
    with pytest.raises(NotCharged, match="já está em 'pt'"):
        provedor.run(_ctx_traducao(tmp_path, idioma_destino="pt-BR"))
    assert oa.pedidos == []


def test_estimativa_antes_e_custo_real_depois(oa, tmp_path):
    provedor = get_provider("openai-traducao")
    ctx = _ctx_traducao(tmp_path)
    estimado, base = provedor.estimate_cost(ctx)
    texto = _texto_comum.SYSTEM_TRADUCAO + provedor._pedido(ctx)["conteudo"][0]["text"]
    assert base["tokens_texto_aprox"] == math.ceil(len(texto) / 3.5)
    entrada_usuario = math.ceil(len(provedor._pedido(ctx)["conteudo"][0]["text"]) / 3.5)
    reserva = openai_texto.RESERVA_RACIOCINIO_TRADUCAO
    assert base["saida_maxima_tokens"] == reserva + 2 * entrada_usuario
    # uma chamada; a reserva (estimado) cobre o pior caso: as 2 tentativas de formato
    assert base["usd_uma_chamada"] == pytest.approx(
        (base["tokens_texto_aprox"] * 2 + base["saida_maxima_tokens"] * 12) / 1e6
    )
    assert estimado >= 2 * base["usd_uma_chamada"]
    # resposta realista desta tradução: a estimativa não fica muito acima do real
    oa.respostas = [_traducao_ok(entrada=420, saida=180, raciocinio=90)]
    resultado = provedor.run(ctx)
    real = (420 * 2 + 180 * 12) / 1e6
    assert resultado.cost_usd == pytest.approx(real)
    assert base["usd_uma_chamada"] < 5 * real
    basis = resultado.cost_basis
    assert basis["estimado_usd"] == pytest.approx(estimado)
    assert basis["real_usd"] == pytest.approx(real) and basis["tabela_de"] == "2026-12-09"
    assert basis["chamadas"][0]["tokens_raciocinio"] == 90
    # cache conta 10% e nome com data de versão usa o preço do modelo
    oa.respostas = [_traducao_ok(cache=800, model="gpt-5.6-terra-2026-02-16")]
    assert provedor.run(ctx).cost_usd == pytest.approx((200 * 2 + 800 * 0.2 + 500 * 12) / 1e6)
    # outro modelo respondeu: vale o preço maior
    oa.respostas = [_traducao_ok(model="gpt-5.6-sol")]
    assert provedor.run(ctx).cost_usd == pytest.approx(SOL)


# ---------------------------------------------------------------- erros e segredos


def test_sem_teto_ou_sem_chave_recusa_sem_cobrar(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", CHAVE)
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "0")
    get_settings.cache_clear()
    with pytest.raises(NotCharged, match="gasto pago está desligado"):
        openai_texto._cliente()
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "2")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.delenv("FABRICA_OPENAI_API_KEY", raising=False)
    get_settings.cache_clear()
    with pytest.raises(NotCharged, match="OPENAI_API_KEY"):
        get_provider("openai-traducao").run(_ctx_traducao(tmp_path))


def test_erros_da_api_viram_mensagem_clara_e_a_chave_nunca_aparece(oa, tmp_path):
    provedor = get_provider("openai-traducao")
    casos = [
        (_erro(429, "insufficient_quota", "You exceeded your current quota"), NotCharged,
         "sem saldo"),
        (_erro(401, "invalid_api_key", f"Incorrect API key provided: {CHAVE}"), NotCharged,
         "não aceitou a chave"),
        (_erro(400, "invalid_request_error", f"chave {CHAVE} parâmetro ruim"), NotCharged,
         "recusou o pedido"),
        (_erro(500, "server_error", "falha"), ProviderError, "reserva fica"),
    ]  # fmt: skip
    for resposta, tipo, texto in casos:
        oa.pedidos.clear()
        oa.respostas = [resposta, resposta]
        with pytest.raises(ProviderError, match=texto) as erro:
            provedor.run(_ctx_traducao(tmp_path))
        assert isinstance(erro.value, NotCharged) is (tipo is NotCharged)
        assert CHAVE not in str(erro.value)
        assert len(oa.pedidos) == 1  # sem saldo não tenta de novo
    # limite por minuto: espera e tenta UMA vez; se passar, segue normal
    limite = _erro(429, "rate_limit_exceeded", "slow down")
    oa.respostas = [limite, _traducao_ok()]
    assert provedor.run(_ctx_traducao(tmp_path)).cost_usd > 0
    oa.respostas = [limite, limite]
    with pytest.raises(NotCharged, match="limite de uso"):
        provedor.run(_ctx_traducao(tmp_path))
    # 1ª chamada cobrada (inválida) e a 2ª recusada pelo serviço: a cobrança da 1ª fica
    oa.respostas = [_traducao_ok(TRADUCAO[:1]), *([_erro(429, "insufficient_quota", "q")] * 2)]
    with pytest.raises(ProviderError) as erro:
        provedor.run(_ctx_traducao(tmp_path))
    assert not isinstance(erro.value, NotCharged)


# ---------------------------------------------------------------- roteiro

_ROTEIRO = {
    "cenas": [
        {"numero": 1, "fala": "Você joga comida fora toda semana?", "duracao_s": 3,
         "descricao_visual": "geladeira aberta", "texto_de_tela": "Chega de desperdício"},
        {"numero": 2, "fala": "O pote Fresco fecha a vácuo com um clique.", "duracao_s": 5,
         "descricao_visual": "mão fechando o pote", "texto_de_tela": ""},
        {"numero": 3, "fala": "Link na bio.", "duracao_s": 2,
         "descricao_visual": "pote na bancada", "texto_de_tela": "Link na bio"},
    ],
    "chamada_final": "Link na bio.",
}  # fmt: skip


def test_roteiro_do_zero_e_com_transcricao_recusando_copia(oa, tmp_path):
    provedor = get_provider("openai-roteiro")
    oa.respostas = [_resposta(_ROTEIRO, model="gpt-5.6-sol")]
    ctx = _ctx(tmp_path, Cap.SCRIPT, {"oferta": "pote a vácuo Fresco", "duracao_alvo_s": 10})
    resultado = provedor.run(ctx)
    corpo = oa.pedidos[0]
    assert corpo["model"] == "gpt-5.6-sol" and corpo["text"]["format"]["name"] == "roteiro"
    assert corpo["text"]["format"]["schema"] == _texto_comum.SCHEMA_ROTEIRO
    for regra in ("garantido", "depoimento", "sem fonte", "Nunca copie"):
        assert regra in corpo["instructions"]
    roteiro = json.loads(resultado.outputs["roteiro"].read_text(encoding="utf-8"))
    assert roteiro["base"] == "do zero" and roteiro["duracao_total_s"] == 10
    assert set(roteiro["cenas"][0]) == {
        "numero", "fala", "duracao_s", "descricao_visual", "texto_de_tela"
    }  # fmt: skip
    assert resultado.cost_usd == pytest.approx(SOL)
    # com transcrição: o ritmo vai junto e a cópia de 6 palavras é recusada
    oa.pedidos.clear()
    t = _transcricao(tmp_path / "t.json")
    copiado = json.loads(json.dumps(_ROTEIRO))
    copiado["cenas"][1]["fala"] = "Hoje vamos fazer um bolo de cenoura com o pote Fresco."
    oa.respostas = [_resposta(copiado), _resposta(_ROTEIRO)]
    ctx = _ctx(tmp_path, Cap.SCRIPT, {"oferta": "pote a vácuo Fresco"}, transcricao=t)
    roteiro = json.loads(provedor.run(ctx).outputs["roteiro"].read_text(encoding="utf-8"))
    enviado = json.loads(oa.pedidos[0]["input"][0]["content"][0]["text"])
    assert enviado["video_original"]["falas"][1]["fim"] == 5.0
    reforco = oa.pedidos[1]["input"][0]["content"][-1]["text"]
    assert "copiou do original o trecho 'hoje vamos fazer um bolo de'" in reforco
    assert roteiro["base"] == "reescrita do original"


# ---------------------------------------------------------------- juiz


def _imagem(path: Path, tamanho: str) -> Path:
    ffmpeg._ffmpeg("-f", "lavfi", "-i", f"testsrc2=s={tamanho}", "-frames:v", "1", str(path))
    return path


def _parecer(nota: float, n: int) -> dict:
    return {
        "nota": nota,
        "motivo": "mão esquerda com seis dedos no quadro 2",
        "por_criterio": [{"criterio": f"c{i}", "nota": nota, "observacao": "x"} for i in range(n)],
        "defeitos": ["quadro 2: seis dedos na mão esquerda"],
    }


def test_juiz_reduz_imagens_e_devolve_parecer_com_limiar(oa, tmp_path):
    quadros = [_imagem(tmp_path / f"q{i}.png", "1080x1920") for i in range(2)]
    referencia = _imagem(tmp_path / "ref.png", "2000x1500")
    oa.respostas = [_resposta(_parecer(6.5, 6), model="gpt-5.6-sol")]
    ctx = _ctx(tmp_path, Cap.JUDGE, {}, imagens=quadros, referencias=[referencia])
    provedor = get_provider("openai-juiz")
    estimado, base = provedor.estimate_cost(ctx)
    resultado = provedor.run(ctx)
    corpo = oa.pedidos[0]
    assert corpo["model"] == "gpt-5.6-sol"
    imagens = [b for b in corpo["input"][0]["content"] if b["type"] == "input_image"]
    assert len(imagens) == 3
    tamanhos = []
    for i, bloco in enumerate(imagens):
        prefixo = "data:image/jpeg;base64,"
        assert bloco["image_url"].startswith(prefixo) and bloco["detail"] == "high"
        arquivo = tmp_path / f"enviada{i}.jpg"
        arquivo.write_bytes(base64.b64decode(bloco["image_url"][len(prefixo):]))
        info = ffmpeg.probe(arquivo)
        tamanhos.append((info.width, info.height))
    assert tamanhos == [(1024, 768), (576, 1024), (576, 1024)]  # referência vem primeiro
    # blocos de 32 px × 1,2, pela documentação de visão
    assert base["tokens_imagem_aprox"] == math.ceil(32 * 24 * 1.2) + 2 * math.ceil(18 * 32 * 1.2)
    assert estimado > 0
    parecer = json.loads(resultado.outputs["parecer"].read_text(encoding="utf-8"))
    assert parecer["aprovado"] is False and parecer["nota"] == 6.5 and parecer["limiar"] == 7
    assert set(parecer) == {"aprovado", "nota", "limiar", "motivo", "por_criterio", "defeitos",
                            "imagens", "referencias", "nota_modelo", "media_criterios",
                            "criterios_reprovados"}  # fmt: skip
    assert parecer["por_criterio"][0]["criterio"] == _texto_comum.CRITERIOS_PADRAO[0]
    # limiar menor aprova a mesma nota (decisão do código, não do modelo)
    oa.respostas = [_resposta(_parecer(6.5, 5))]
    ctx = _ctx(tmp_path, Cap.JUDGE, {"limiar": 6}, imagens=quadros)
    parecer = json.loads(provedor.run(ctx).outputs["parecer"].read_text(encoding="utf-8"))
    assert parecer["aprovado"] is True and len(parecer["por_criterio"]) == 5


def test_provedores_openai_sao_pagos_externos_e_estao_no_catalogo():
    from fabrica import catalog

    for pid, cap in (("openai-traducao", Cap.TRANSLATE), ("openai-roteiro", Cap.SCRIPT),
                     ("openai-juiz", Cap.JUDGE)):  # fmt: skip
        provedor = get_provider(pid)
        assert provedor.metered and provedor.externo
        entrada = catalog.choose(cap, pid)
        assert entrada.state == "candidato" and entrada.raw["custo"]["tipo"] == "pago"
        preco = openai_texto.PRECOS[provedor.modelo]
        assert entrada.raw["custo"]["usd_por_milhao_tokens_entrada"] == preco[0]
        assert entrada.raw["custo"]["usd_por_milhao_tokens_saida"] == preco[2]


# ---------------------------------------------------------------- receita traduzir


def test_receita_traduzir_com_openai(oa, clipe_sintetico, monkeypatch):
    def falso(path: Path, modelo: str, idioma: str | None) -> dict:
        return _dados_transcricao()

    monkeypatch.setattr(whisper_local, "_transcrever", falso)
    oa.respostas = [_traducao_ok()]
    with session_scope() as session:
        project = services.create_project(session, f"Projeto openai {uuid.uuid4().hex[:8]}")
        source = services.import_source(session, project, clipe_sintetico, rights=Rights.OWN)
        job_id = engine.create_job(
            session, project_id=project.id, source_id=source.id, recipe_id="traduzir",
            params={"idioma_destino": "en", "estilo": "bloco"},
            provider_overrides={Cap.TRANSLATE: "openai-traducao"},
        ).id  # fmt: skip
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        job = session.get(Job, job_id)
        tentativa = next(t for t in job.tasks if t.key == "idioma/traduzir").last_good_attempt
        assert tentativa.provider == "openai-traducao"
        assert tentativa.evidence == Evidence.GENERATIVE
        assert tentativa.cost_basis["real_usd"] == pytest.approx(TERRA)

"""Claude: tradução, roteiro e juiz. Custo certo, formato conferido, chave que não vaza.

Nenhum teste toca a rede: a API da Anthropic é imitada com um transporte falso (httpx2,
o cliente HTTP do SDK oficial).
"""

from __future__ import annotations

import base64
import json
import math
import uuid
from pathlib import Path

import anthropic
import httpx2
import pytest

from fabrica import engine, services
from fabrica.config import get_settings
from fabrica.db import Evidence, Job, Rights, Status, session_scope
from fabrica.media import ffmpeg, legendas
from fabrica.providers import claude_texto, get_provider, whisper_local
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext

CHAVE = "sk-ant-teste-chave-secreta-123"

FALA = [
    {"inicio": 0.2, "fim": 1.0, "texto": "Olá, pessoal!"},
    {"inicio": 1.0, "fim": 5.0, "texto": "Hoje vamos fazer um bolo de cenoura maravilhoso."},
]
TRADUCAO = ["Hey, everyone!", "Today we're making an amazing carrot cake."]


def _ligar(monkeypatch: pytest.MonkeyPatch, teto: float = 2) -> None:
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", str(teto))
    monkeypatch.setenv("ANTHROPIC_API_KEY", CHAVE)
    get_settings.cache_clear()


def _dados_transcricao(idioma: str = "pt") -> dict:
    segmentos = [
        {**s, "palavras": [
            {"inicio": s["inicio"], "fim": s["fim"], "palavra": p} for p in s["texto"].split()
        ]}
        for s in FALA
    ]  # fmt: skip
    return {
        "idioma": idioma,
        "duracao": 6.0,
        "texto": " ".join(s["texto"] for s in FALA),
        "segmentos": segmentos,
    }


def _transcricao(path: Path, idioma: str = "pt") -> Path:
    path.write_text(json.dumps(_dados_transcricao(idioma), ensure_ascii=False), encoding="utf-8")
    return path


def _mensagem(
    dados: object = None,
    *,
    texto: str | None = None,
    model: str = "claude-sonnet-5-5",
    stop: str = "end_turn",
    entrada: int = 1000,
    saida: int = 500,
) -> dict:
    corpo = {
        "id": "msg_teste",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [{"type": "text", "text": texto if texto is not None else json.dumps(dados)}],
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": {"input_tokens": entrada, "output_tokens": saida},
    }
    if stop == "refusal":
        corpo["stop_details"] = {"type": "refusal", "category": "cyber", "explanation": "x"}
    return corpo


def _traducao_ok(textos: list[str] = TRADUCAO) -> dict:
    return _mensagem({"segmentos": [{"indice": i, "texto": t} for i, t in enumerate(textos)]})


class ClaudeFalso:
    """Responde como a API de mensagens da Anthropic (formato da versão 2026-10-21)."""

    def __init__(self) -> None:
        self.respostas: list[tuple[int, dict] | dict] = []
        self.pedidos: list[dict] = []
        self.brutos: list[bytes] = []

    def _responder(self, request: httpx2.Request) -> httpx2.Response:
        # o SDK 2.x manda a chave como "Authorization: Bearer"; o 1.x mandava "x-api-key"
        chave = request.headers.get("x-api-key") or request.headers.get("authorization", "")
        assert chave.removeprefix("Bearer ") == CHAVE
        self.brutos.append(request.content)
        corpo_pedido = json.loads(request.content)
        self.pedidos.append({"headers": dict(request.headers), "corpo": corpo_pedido})
        item = self.respostas.pop(0)
        status, corpo = item if isinstance(item, tuple) else (200, item)
        return httpx2.Response(status, json=corpo, headers={"retry-after-ms": "0"})

    def cliente(self) -> anthropic.Anthropic:
        return anthropic.Anthropic(
            api_key=CHAVE,
            max_retries=0,  # como em produção: as novas tentativas são as da fábrica
            http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(self._responder)),
        )


@pytest.fixture
def claude(monkeypatch: pytest.MonkeyPatch) -> ClaudeFalso:
    falso = ClaudeFalso()
    _ligar(monkeypatch)
    monkeypatch.setattr(claude_texto, "_cliente", falso.cliente)
    monkeypatch.setattr(claude_texto, "_esperar", lambda s: None)
    return falso


def _ctx(tmp_path: Path, cap: str, params: dict | None = None, **inputs) -> RunContext:
    workdir = tmp_path / "trabalho"
    workdir.mkdir(exist_ok=True)
    return RunContext(capability=cap, params=params or {}, inputs=inputs, workdir=workdir)


def _ctx_traducao(tmp_path: Path, **params) -> RunContext:
    t = _transcricao(tmp_path / "transcricao-original.json")
    return _ctx(tmp_path, Cap.TRANSLATE, {"idioma_destino": "en", **params}, transcricao=t)


def _erro_api(status: int, tipo: str, mensagem: str) -> tuple[int, dict]:
    return status, {"type": "error", "error": {"type": tipo, "message": mensagem}}


# ---------------------------------------------------------------- tradução


def test_pedido_de_traducao_usa_modelo_esquema_e_nada_de_temperature(claude, tmp_path):
    claude.respostas = [_traducao_ok()]
    get_provider("claude-traducao").run(_ctx_traducao(tmp_path, tom="descontraído"))
    pedido = claude.pedidos[0]
    corpo, headers = pedido["corpo"], pedido["headers"]
    assert corpo["model"] == "claude-sonnet-5-5"
    formato = corpo["output_config"]["format"]
    assert formato["type"] == "json_schema"
    assert formato["schema"]["properties"]["segmentos"]["items"]["additionalProperties"] is False
    assert corpo["output_config"]["effort"] == "low"
    # a versão atual da API recusa amostragem e pensamento com orçamento fixo
    assert not {"temperature", "top_p", "top_k"} & set(corpo)
    assert "budget_tokens" not in json.dumps(corpo)
    assert headers["anthropic-version"] == "2026-10-21"
    assert corpo["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in headers["anthropic-beta"]
    # o pedido leva só a fala: tempo, limite de caracteres, tom; nenhum caminho local
    texto = corpo["messages"][0]["content"][0]["text"]
    enviado = json.loads(texto)
    assert enviado["idioma_destino"] == "en" and enviado["tom"] == "descontraído"
    assert enviado["segmentos"][0] == {
        "indice": 0, "duracao_s": 0.8, "max_caracteres": 14, "texto": "Olá, pessoal!"
    }  # fmt: skip
    assert enviado["segmentos"][1]["max_caracteres"] == 68  # 4 s × 17 caracteres por segundo
    assert str(tmp_path) not in claude.brutos[0].decode()
    assert str(tmp_path).replace("\\", "\\\\") not in claude.brutos[0].decode()


def test_traducao_preserva_segmentos_e_tempos_e_estima_os_das_palavras(claude, tmp_path):
    claude.respostas = [_traducao_ok()]
    resultado = get_provider("claude-traducao").run(_ctx_traducao(tmp_path))
    assert resultado.evidence == Evidence.GENERATIVE and resultado.model == "claude-sonnet-5-5"
    dados = json.loads(resultado.outputs["transcricao"].read_text(encoding="utf-8"))
    assert dados["idioma"] == "en" and dados["traduzido_de"] == "pt"
    assert dados["tempos"] == "estimados" and dados["duracao"] == 6.0
    assert [s["texto"] for s in dados["segmentos"]] == TRADUCAO
    assert dados["texto"] == " ".join(TRADUCAO)
    for seg, original in zip(dados["segmentos"], FALA, strict=True):
        assert (seg["inicio"], seg["fim"]) == (original["inicio"], original["fim"])
        palavras = seg["palavras"]
        assert [p["palavra"] for p in palavras] == seg["texto"].split()
        assert palavras[0]["inicio"] == seg["inicio"] and palavras[-1]["fim"] == seg["fim"]
        assert all(seg["inicio"] <= p["inicio"] < p["fim"] <= seg["fim"] for p in palavras)
        assert all(a["fim"] == pytest.approx(b["inicio"], abs=0.002)
                   for a, b in zip(palavras, palavras[1:], strict=False))  # fmt: skip
    # palavra mais longa ganha mais tempo
    p = {w["palavra"]: w["fim"] - w["inicio"] for w in dados["segmentos"][1]["palavras"]}
    assert p["amazing"] > p["we're"] > p["an"]


def test_resposta_invalida_tem_uma_nova_tentativa_e_depois_erro_claro(claude, tmp_path):
    provedor = get_provider("claude-traducao")
    # 1ª veio com um segmento a menos; 2ª certa: passa, e as duas chamadas entram no custo
    claude.respostas = [_traducao_ok(TRADUCAO[:1]), _traducao_ok()]
    resultado = provedor.run(_ctx_traducao(tmp_path))
    assert len(claude.pedidos) == 2
    reforco = claude.pedidos[1]["corpo"]["messages"][0]["content"][-1]["text"]
    assert "vieram 1 segmentos; eram 2" in reforco
    assert resultado.cost_usd == pytest.approx(2 * (1000 * 2 + 500 * 10) / 1e6)
    assert len(resultado.cost_basis["chamadas"]) == 2
    # duas inválidas (segmento vazio, depois texto que nem é JSON): erro, e a cobrança fica
    claude.pedidos.clear()
    claude.respostas = [_traducao_ok(["Hey!", "  "]), _mensagem(texto="não é json")]
    with pytest.raises(ProviderError, match="fora do formato esperado 2 vezes") as erro:
        provedor.run(_ctx_traducao(tmp_path))
    assert not isinstance(erro.value, NotCharged)
    assert len(claude.pedidos) == 2


def test_traducao_sem_fala_ou_no_mesmo_idioma_nao_chama(claude, tmp_path):
    provedor = get_provider("claude-traducao")
    vazia = tmp_path / "vazia.json"
    vazia.write_text(json.dumps(whisper_local.transcricao_vazia(6.0, "pt")), encoding="utf-8")
    ctx = _ctx(tmp_path, Cap.TRANSLATE, {"idioma_destino": "en"}, transcricao=vazia)
    assert provedor.estimate_cost(ctx)[0] == 0
    resultado = provedor.run(ctx)
    assert resultado.cost_usd == 0 and resultado.evidence == Evidence.DETERMINISTIC
    assert json.loads(resultado.outputs["transcricao"].read_text())["segmentos"] == []
    with pytest.raises(NotCharged, match="já está em 'pt'"):
        provedor.run(_ctx_traducao(tmp_path, idioma_destino="pt-BR"))
    with pytest.raises(NotCharged, match="idioma_destino"):
        provedor.run(_ctx_traducao(tmp_path, idioma_destino=""))
    assert claude.pedidos == []


def test_estimativa_antes_e_custo_real_depois(claude, tmp_path):
    provedor = get_provider("claude-traducao")
    ctx = _ctx_traducao(tmp_path)
    estimado, base = provedor.estimate_cost(ctx)
    texto = claude_texto._SYSTEM_TRADUCAO + provedor._pedido(ctx)["conteudo"][0]["text"]
    assert base["tokens_texto_aprox"] == math.ceil(len(texto) / 3.5)
    saida = base["saida_maxima_tokens"]
    assert 4000 < saida <= 16000
    # uma chamada; a reserva (estimado) cobre o pior caso: as 2 tentativas de formato
    assert base["usd_uma_chamada"] == pytest.approx(
        (base["tokens_texto_aprox"] * 2 + saida * 10) / 1e6
    )
    assert estimado >= 2 * base["usd_uma_chamada"]
    claude.respostas = [_traducao_ok()]
    resultado = provedor.run(ctx)
    real = (1000 * 2 + 500 * 10) / 1e6  # usage da resposta × preço do Sonnet 5.5
    assert resultado.cost_usd == pytest.approx(real)
    basis = resultado.cost_basis
    assert basis["estimado_usd"] == pytest.approx(estimado)
    assert basis["real_usd"] == pytest.approx(real)
    assert basis["chamadas"][0]["tokens_entrada"] == 1000 and basis["tabela_de"] == "2026-12-09"
    # se outro modelo respondeu (reserva), vale o preço maior dos dois
    claude.respostas = [_mensagem({"segmentos": [{"indice": 0, "texto": "Hey!"},
                                                 {"indice": 1, "texto": "Cake!"}]},
                                  model="claude-opus-5-5")]  # fmt: skip
    assert provedor.run(ctx).cost_usd == pytest.approx((1000 * 4 + 500 * 20) / 1e6)


# ---------------------------------------------------------------- erros e segredos


def test_sem_teto_ou_sem_chave_recusa_sem_cobrar(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", CHAVE)
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "0")
    get_settings.cache_clear()
    with pytest.raises(NotCharged, match="gasto pago está desligado"):
        claude_texto._cliente()
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "2")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.delenv("FABRICA_ANTHROPIC_API_KEY", raising=False)
    get_settings.cache_clear()
    with pytest.raises(NotCharged, match="ANTHROPIC_API_KEY"):
        claude_texto._cliente()


def test_erros_da_api_viram_mensagem_clara_e_a_chave_nunca_aparece(claude, tmp_path):
    provedor = get_provider("claude-traducao")
    casos = [
        (_erro_api(401, "authentication_error", "invalid x-api-key"), NotCharged,
         "não aceitou a chave"),
        (_erro_api(400, "invalid_request_error", f"chave {CHAVE} sem crédito"), NotCharged,
         "recusou o pedido"),
        (_erro_api(400, "invalid_request_error", "Your credit balance is too low to access "
                   "the Anthropic API."), NotCharged, "sem crédito"),
        (_erro_api(529, "overloaded_error", "Overloaded"), NotCharged, "sobrecarregada"),
        (_erro_api(500, "api_error", "falha"), ProviderError, "não sei se cobrou"),
    ]  # fmt: skip
    for resposta, tipo, texto in casos:
        # 429 e 529 têm UMA nova tentativa (nada foi cobrado); 5xx não (pode ter cobrado)
        claude.respostas = [resposta, resposta]
        with pytest.raises(ProviderError, match=texto) as erro:
            provedor.run(_ctx_traducao(tmp_path))
        assert isinstance(erro.value, NotCharged) is (tipo is NotCharged)
        assert CHAVE not in str(erro.value)
    # limite de pedidos: tenta de novo; se passar, segue normal
    limite = _erro_api(429, "rate_limit_error", "slow down")
    claude.respostas = [limite, _traducao_ok()]
    assert provedor.run(_ctx_traducao(tmp_path)).cost_usd > 0
    claude.respostas = [limite, limite]
    with pytest.raises(NotCharged, match="limite de pedidos"):
        provedor.run(_ctx_traducao(tmp_path))
    # recusa do modelo: foi cobrada, e o motivo aparece
    claude.respostas = [_mensagem(texto="", stop="refusal")]
    with pytest.raises(ProviderError, match="recusou o pedido por regra de segurança") as erro:
        provedor.run(_ctx_traducao(tmp_path))
    assert not isinstance(erro.value, NotCharged)
    # 1ª chamada cobrada (inválida) e a 2ª recusada pelo serviço: a cobrança da 1ª fica
    claude.respostas = [_traducao_ok(TRADUCAO[:1]), limite, limite]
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


def test_roteiro_do_zero_usa_opus_e_regras_de_publicidade(claude, tmp_path):
    claude.respostas = [_mensagem(_ROTEIRO, model="claude-opus-5-5")]
    ctx = _ctx(tmp_path, Cap.SCRIPT, {"oferta": "pote a vácuo Fresco", "duracao_alvo_s": 10})
    resultado = get_provider("claude-roteiro").run(ctx)
    corpo = claude.pedidos[0]["corpo"]
    assert corpo["model"] == "claude-opus-5-5" and corpo["output_config"]["effort"] == "high"
    assert not {"temperature", "top_p", "top_k"} & set(corpo)
    for regra in ("garantido", "depoimento", "sem fonte", "Nunca copie"):
        assert regra in corpo["system"]
    enviado = json.loads(corpo["messages"][0]["content"][0]["text"])
    assert "video_original" not in enviado and enviado["idioma"] == "pt-BR"
    roteiro = json.loads(resultado.outputs["roteiro"].read_text(encoding="utf-8"))
    assert roteiro["base"] == "do zero" and len(roteiro["cenas"]) == 3
    assert roteiro["duracao_total_s"] == 10
    assert roteiro["texto"].startswith("Você joga comida fora") and roteiro["chamada_final"]
    assert set(roteiro["cenas"][0]) == {
        "numero", "fala", "duracao_s", "descricao_visual", "texto_de_tela"
    }  # fmt: skip
    assert resultado.cost_usd == pytest.approx((1000 * 4 + 500 * 20) / 1e6)


def test_roteiro_com_transcricao_mantem_estrutura_e_recusa_copia(claude, tmp_path):
    t = _transcricao(tmp_path / "t.json")
    copiado = json.loads(json.dumps(_ROTEIRO))
    copiado["cenas"][1]["fala"] = "Hoje vamos fazer um bolo de cenoura com o pote Fresco."
    claude.respostas = [_mensagem(copiado), _mensagem(_ROTEIRO)]
    ctx = _ctx(tmp_path, Cap.SCRIPT, {"oferta": "pote a vácuo Fresco"}, transcricao=t)
    resultado = get_provider("claude-roteiro").run(ctx)
    enviado = json.loads(claude.pedidos[0]["corpo"]["messages"][0]["content"][0]["text"])
    assert [f["texto"] for f in enviado["video_original"]["falas"]] == [s["texto"] for s in FALA]
    assert enviado["video_original"]["falas"][1]["fim"] == 5.0  # o ritmo vai junto
    reforco = claude.pedidos[1]["corpo"]["messages"][0]["content"][-1]["text"]
    assert "copiou do original o trecho 'hoje vamos fazer um bolo de'" in reforco
    roteiro = json.loads(resultado.outputs["roteiro"].read_text(encoding="utf-8"))
    assert roteiro["base"] == "reescrita do original"
    with pytest.raises(NotCharged, match="oferta"):
        get_provider("claude-roteiro").run(_ctx(tmp_path, Cap.SCRIPT, {}))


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


def test_juiz_reduz_imagens_e_devolve_parecer_com_limiar(claude, tmp_path):
    quadros = [_imagem(tmp_path / f"q{i}.png", "1080x1920") for i in range(2)]
    referencia = _imagem(tmp_path / "ref.png", "2000x1500")
    claude.respostas = [_mensagem(_parecer(6.5, 6), model="claude-opus-5-5")]
    ctx = _ctx(tmp_path, Cap.JUDGE, {}, imagens=quadros, referencias=[referencia])
    provedor = get_provider("claude-juiz")
    estimado, base = provedor.estimate_cost(ctx)
    resultado = provedor.run(ctx)
    corpo = claude.pedidos[0]["corpo"]
    assert corpo["model"] == "claude-opus-5-5"
    imagens = [b for b in corpo["messages"][0]["content"] if b["type"] == "image"]
    assert len(imagens) == 3
    tamanhos = []
    for i, bloco in enumerate(imagens):
        assert bloco["source"]["media_type"] == "image/jpeg"
        arquivo = tmp_path / f"enviada{i}.jpg"
        arquivo.write_bytes(base64.b64decode(bloco["source"]["data"]))
        info = ffmpeg.probe(arquivo)
        tamanhos.append((info.width, info.height))
    assert tamanhos == [(1024, 768), (576, 1024), (576, 1024)]  # referência vem primeiro
    # custo da imagem pela fórmula da documentação, já reduzida
    assert base["tokens_imagem_aprox"] == 37 * 28 + 2 * (21 * 37)
    assert estimado > 0
    instrucao = json.loads(corpo["messages"][0]["content"][-1]["text"])
    assert len(instrucao["criterios"]) == 6 and instrucao["limiar"] == 7
    assert "Não elogie" in corpo["system"] and "Na dúvida" in corpo["system"]
    parecer = json.loads(resultado.outputs["parecer"].read_text(encoding="utf-8"))
    assert parecer["aprovado"] is False and parecer["nota"] == 6.5 and parecer["limiar"] == 7
    assert set(parecer) >= {"aprovado", "nota", "limiar", "motivo", "por_criterio", "defeitos"}
    assert parecer["por_criterio"][0]["criterio"] == claude_texto.CRITERIOS_PADRAO[0]
    assert parecer["defeitos"] == ["quadro 2: seis dedos na mão esquerda"]
    # limiar menor aprova a mesma nota; sem referência, sai o critério de rosto
    claude.respostas = [_mensagem(_parecer(6.5, 5))]
    ctx = _ctx(tmp_path, Cap.JUDGE, {"limiar": 6}, imagens=quadros)
    parecer = json.loads(provedor.run(ctx).outputs["parecer"].read_text(encoding="utf-8"))
    assert parecer["aprovado"] is True and len(parecer["por_criterio"]) == 5


def test_juiz_recusa_lote_grande_e_parecer_fora_do_formato(claude, tmp_path):
    provedor = get_provider("claude-juiz")
    quadro = _imagem(tmp_path / "q.png", "320x568")
    with pytest.raises(NotCharged, match="até 20 imagens"):
        provedor.run(_ctx(tmp_path, Cap.JUDGE, {}, imagens=[quadro] * 21))
    claude.respostas = [_mensagem(_parecer(11, 5)), _mensagem(_parecer(8, 2))]
    with pytest.raises(ProviderError, match="fora do formato"):
        provedor.run(_ctx(tmp_path, Cap.JUDGE, {}, imagens=[quadro]))
    reforco = claude.pedidos[1]["corpo"]["messages"][0]["content"][-1]["text"]
    assert "fora de 0 a 10" in reforco
    assert claude_texto.dimensoes_reduzidas(320, 568) == (320, 568)  # pequena não aumenta


def test_provedores_claude_sao_pagos_externos_e_estao_no_catalogo():
    from fabrica import catalog

    for pid, cap in (("claude-traducao", Cap.TRANSLATE), ("claude-roteiro", Cap.SCRIPT),
                     ("claude-juiz", Cap.JUDGE)):  # fmt: skip
        provedor = get_provider(pid)
        assert provedor.metered and provedor.externo
        entrada = catalog.choose(cap, pid)
        assert entrada.state == "candidato" and entrada.raw["custo"]["tipo"] == "pago"
        preco = claude_texto.PRECOS[provedor.modelo]
        assert entrada.raw["custo"]["usd_por_milhao_tokens_entrada"] == preco[0]
        assert entrada.raw["custo"]["usd_por_milhao_tokens_saida"] == preco[1]
        # ninguém promovido a campeão: sem escolha explícita, erro que lista as opções
        with pytest.raises(catalog.CatalogError, match=pid):
            catalog.choose(cap)


# ---------------------------------------------------------------- receita traduzir


@pytest.fixture
def whisper_falso(monkeypatch: pytest.MonkeyPatch) -> None:
    def falso(path: Path, modelo: str, idioma: str | None) -> dict:
        return _dados_transcricao()

    monkeypatch.setattr(whisper_local, "_transcrever", falso)


def _criar(clipe: Path, receita: str, overrides: dict | None = None, **params) -> str:
    with session_scope() as session:
        project = services.create_project(session, f"Projeto {receita} {uuid.uuid4().hex[:8]}")
        source = services.import_source(session, project, clipe, rights=Rights.OWN)
        return engine.create_job(
            session,
            project_id=project.id,
            source_id=source.id,
            recipe_id=receita,
            params=params,
            provider_overrides=overrides or {},
        ).id


def _plano(job_id: str) -> list[tuple]:
    with session_scope() as session:
        return [
            (t.key, t.capability, t.inputs, t.depends_on, t.params)
            for t in session.get(Job, job_id).tasks
        ]


def test_receita_traduzir_de_ponta_a_ponta(claude, clipe_sintetico, whisper_falso, monkeypatch):
    queimadas: list[str] = []
    dividir = legendas.dividir_em_blocos

    def espiar(transcricao: dict, **kw):
        blocos = dividir(transcricao, **kw)
        queimadas.extend(b.texto for b in blocos)
        return blocos

    monkeypatch.setattr(legendas, "dividir_em_blocos", espiar)
    claude.respostas = [_traducao_ok()]
    job_id = _criar(clipe_sintetico, "traduzir", {Cap.TRANSLATE: "claude-traducao"},
                    idioma_destino="en", estilo="bloco")  # fmt: skip
    assert engine.run_job(job_id) == Status.DONE
    plano = _plano(job_id)
    assert [p[0] for p in plano] == ["final/transcrever", "idioma/traduzir", "final/legendar"]
    legendar = plano[2]
    assert legendar[2]["transcricao"] == {"task": "idioma/traduzir", "output": "transcricao"}
    assert legendar[3] == ["idioma/traduzir"] and legendar[4] == {"estilo_legenda": "bloco"}
    assert plano[1][4] == {"idioma_destino": "en"}
    # a legenda queimada é a traduzida
    texto = " ".join(queimadas)
    assert queimadas[0] == "Hey, everyone!" and texto.split() == " ".join(TRADUCAO).split()
    assert "pessoal" not in texto
    with session_scope() as session:
        job = session.get(Job, job_id)
        tentativa = next(t for t in job.tasks if t.key == "idioma/traduzir").last_good_attempt
        assert tentativa.provider == "claude-traducao"
        assert tentativa.evidence == Evidence.GENERATIVE
        # o motor guarda a reserva (estimativa) quando o custo real vem menor
        assert tentativa.cost_usd >= (1000 * 2 + 500 * 10) / 1e6
        assert tentativa.cost_basis["real_usd"] == pytest.approx((1000 * 2 + 500 * 10) / 1e6)
        summary = engine.summarize(session, job_id)
        assert set(summary.outputs) == {"final/legendar"}
        assert engine.worst_evidence(summary) == Evidence.GENERATIVE


def test_traduzir_exige_idioma_e_escolha_do_tradutor(claude, clipe_sintetico, whisper_falso):
    with pytest.raises(ValueError, match="idioma_destino"):
        _criar(clipe_sintetico, "traduzir", {Cap.TRANSLATE: "claude-traducao"})
    job_id = _criar(clipe_sintetico, "traduzir", idioma_destino="en")
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        tarefa = next(t for t in session.get(Job, job_id).tasks if t.key == "idioma/traduzir")
        assert "claude-traducao" in tarefa.last_attempt.error
        assert tarefa.last_attempt.cost_usd == 0
    assert claude.pedidos == []
    # com som: o som entra depois da legenda traduzida
    job_id = _criar(clipe_sintetico, "traduzir", {Cap.TRANSLATE: "claude-traducao"},
                    idioma_destino="es", som=True)  # fmt: skip
    assert [p[0] for p in _plano(job_id)][-2:] == ["final/legendar", "final/som"]


def test_planos_de_legendar_e_acabar_nao_mudaram(clipe_sintetico):
    fonte = {"video": {"artifact": "?"}}
    legendar = _plano(_criar(clipe_sintetico, "legendar", estilo_legenda="bloco"))
    assert [(k, c, d, p) for k, c, _, d, p in legendar] == [
        ("final/transcrever", Cap.TRANSCRIBE, [], {}),
        ("final/legendar", Cap.CAPTIONS, ["final/transcrever"], {"estilo_legenda": "bloco"}),
    ]
    assert set(legendar[0][2]) == set(fonte)
    assert legendar[1][2]["transcricao"] == {"task": "final/transcrever", "output": "transcricao"}
    acabar = _plano(_criar(clipe_sintetico, "acabar"))
    assert [p[0] for p in acabar] == [
        "final/transcrever", "final/cameras", "final/legendar", "final/som"
    ]  # fmt: skip
    assert acabar[2][2]["transcricao"] == {"task": "final/transcrever", "output": "transcricao"}

"""Texto e juiz por IA com o Claude (Anthropic): tradução de legenda, roteiro e juiz de imagem.

São PAGOS por token (`metered = True`) e mandam conteúdo do vídeo para fora desta máquina
(`externo = True`): o texto da fala, o roteiro ou quadros reduzidos. Nunca vai nome do dono,
e-mail nem caminho de arquivo local. A chave vem de ANTHROPIC_API_KEY no .env.

Usa o SDK oficial (`anthropic`), saída estruturada por esquema (`output_config.format`) e
nenhum `temperature`/`top_p`/`top_k` (a versão 2026-10-21 da API recusa com erro 400).
Preços por milhão de tokens conferidos em 2026-12-09 (docs/pesquisa/R6 e referência oficial).

Como a conta fecha: a estimativa (antes) conta ~3,5 caracteres por token, a imagem pela
fórmula ⌈largura/28⌉ × ⌈altura/28⌉ e a saída MÁXIMA pedida; o custo real (depois) vem do
`usage` da resposta. Os dois ficam em `cost_basis`.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

import anthropic

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.providers._texto_comum import (  # noqa: F401 - nomes reexportados
    CRITERIOS_PADRAO,
    LADO_MAX,
    MAX_IMAGENS,
    TOKENS_REFORCO,
    JuizComum,
    RoteiroComum,
    TextoBase,
    TraducaoComum,
    dimensoes_reduzidas,
    palavras_estimadas,
    reduzir_imagem,
    trecho_copiado,
)
from fabrica.providers._texto_comum import SYSTEM_TRADUCAO as _SYSTEM_TRADUCAO  # noqa: F401
from fabrica.providers.base import (
    TIPO_CUSTO_MEDIDO,
    NotCharged,
    ProviderError,
    RunContext,
    RunResult,
)

PRECOS_EM = "2026-12-09"
# US$ por milhão de tokens: (entrada, saída).
PRECOS: dict[str, tuple[float, float]] = {
    "claude-fable-5-2": (8.0, 40.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-opus-5": (5.0, 25.0),
    "claude-opus-4-8": (5.0, 25.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-sonnet-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
}
_PIOR_PRECO = (max(p[0] for p in PRECOS.values()), max(p[1] for p in PRECOS.values()))
CHARS_POR_TOKEN = 3.5
# Recusa do modelo principal é refeita no servidor por um modelo reserva, na mesma chamada.
BETA_RESERVA = "server-side-fallback-2026-07-01"
TENTATIVAS_DE_FORMATO = 2  # resposta fora do esquema: uma nova tentativa, depois erro claro
# Nova tentativa SÓ quando é certo que nada foi cobrado: a conexão nem abriu (o pedido não
# saiu daqui), limite de pedidos (429) ou sobrecarga (529). O SDK fica com max_retries=0: ele
# não distingue "nem saiu" de "estourou o tempo depois de processado", e um pedido que estourou
# o tempo mas foi processado podia ser cobrado até 3 vezes.
NOVAS_TENTATIVAS_SEM_COBRANCA = 1
ESPERA_MAX_S = 10.0
PRAZO_S = 180.0


def _texto_seguro(texto: object) -> str:
    return get_settings().scrub(str(texto))[:300]


def _cliente() -> anthropic.Anthropic:
    settings = get_settings()
    if settings.spend_cap_usd <= 0:  # segunda tranca: o motor já barra antes
        raise NotCharged("gasto pago está desligado (FABRICA_SPEND_CAP_USD=0)")
    key = settings.secret("anthropic_api_key")
    if not key:
        raise NotCharged("falta a chave da Anthropic: preencha ANTHROPIC_API_KEY no arquivo .env")
    return anthropic.Anthropic(api_key=key, max_retries=0, timeout=PRAZO_S)


def _esperar(segundos: float) -> None:  # separado para os testes não esperarem
    time.sleep(segundos)


def _nem_saiu_daqui(exc: BaseException) -> bool:
    """Falha ao ABRIR a conexão (o pedido não foi enviado): ConnectError/ConnectTimeout."""
    import httpx2

    atual: BaseException | None = exc
    vistos: set[int] = set()
    while atual is not None and id(atual) not in vistos:
        vistos.add(id(atual))
        if isinstance(atual, httpx2.ConnectError | httpx2.ConnectTimeout):
            return True
        atual = atual.__cause__ or atual.__context__
    return False


def _espera_pedida(exc: Any) -> float:
    headers = getattr(getattr(exc, "response", None), "headers", None) or {}
    try:
        if headers.get("retry-after-ms") is not None:
            return float(headers["retry-after-ms"]) / 1000
        return float(headers.get("retry-after", "1"))
    except (TypeError, ValueError):
        return 1.0


def _tokens_texto(texto: str) -> int:
    return math.ceil(len(texto) / CHARS_POR_TOKEN)


def _preco(pedido: str, servido: str | None = None) -> tuple[float, float]:
    """Preço do modelo pedido; se outro modelo respondeu (reserva), vale o maior dos dois."""
    base = PRECOS.get(pedido, _PIOR_PRECO)
    if not servido or servido == pedido:
        return base
    outro = PRECOS.get(servido, _PIOR_PRECO)
    return max(base[0], outro[0]), max(base[1], outro[1])


def _usd(tokens_entrada: float, tokens_saida: float, preco: tuple[float, float]) -> float:
    return (tokens_entrada * preco[0] + tokens_saida * preco[1]) / 1_000_000


# ---------------------------------------------------------------- chamada


def _enviar(
    client: anthropic.Anthropic,
    *,
    modelo: str,
    system: str,
    conteudo: list[dict[str, Any]],
    schema: dict[str, Any],
    max_tokens: int,
    esforco: str,
) -> Any:
    """Uma chamada. Nova tentativa só quando é certo que nada foi cobrado (conexão que nem
    abriu, 429, 529); qualquer outro erro é traduzido por `_traduzir`."""
    for tentativa in range(NOVAS_TENTATIVAS_SEM_COBRANCA + 1):
        ultima = tentativa == NOVAS_TENTATIVAS_SEM_COBRANCA
        try:
            return client.beta.messages.create(
                model=modelo,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": conteudo}],
                output_config={
                    "effort": esforco,
                    "format": {"type": "json_schema", "schema": schema},
                },
                betas=[BETA_RESERVA],
                fallbacks="default",
            )
        except anthropic.APIStatusError as exc:
            if ultima or exc.status_code not in (429, 529):
                _traduzir(exc)
            _esperar(min(max(_espera_pedida(exc), 0.0), ESPERA_MAX_S))
        except anthropic.APIConnectionError as exc:
            if ultima or not _nem_saiu_daqui(exc):
                _traduzir(exc)
            _esperar(1.0)
    raise AssertionError("inalcançável")  # pragma: no cover


def _traduzir(erro: Exception) -> None:
    """Erro do SDK → erro em português. Recusa clara do serviço (4xx, 529, conexão que nem
    abriu) não é cobrada: `NotCharged`; o resto deixa a reserva de custo."""
    try:
        raise erro
    except anthropic.AuthenticationError:
        raise NotCharged(
            "a Anthropic não aceitou a chave ANTHROPIC_API_KEY; confira a chave no arquivo .env"
        ) from None
    except anthropic.PermissionDeniedError as exc:
        raise NotCharged(
            f"a chave da Anthropic não tem permissão para este pedido: {_texto_seguro(exc.message)}"
        ) from None
    except anthropic.RateLimitError:
        raise NotCharged(
            "a Anthropic pediu para esperar (limite de pedidos) mesmo depois de nova "
            "tentativa; rode de novo em alguns minutos"
        ) from None
    except anthropic.BadRequestError as exc:
        if "credit balance" in str(exc.message).lower():
            raise NotCharged(
                "a conta da Anthropic está sem crédito: compre créditos no console da "
                "Anthropic (Plans & Billing) e rode de novo; nada foi cobrado"
            ) from None
        raise NotCharged(f"a Anthropic recusou o pedido: {_texto_seguro(exc.message)}") from None
    except anthropic.APIStatusError as exc:
        if exc.status_code == 529:
            raise NotCharged(
                "a Anthropic está sobrecarregada agora (erro 529), mesmo depois de novas "
                "tentativas; rode de novo em alguns minutos"
            ) from None
        if exc.status_code < 500:
            raise NotCharged(
                f"a Anthropic recusou o pedido (erro {exc.status_code}): "
                f"{_texto_seguro(exc.message)}"
            ) from None
        # Erro do servidor: na dúvida, a reserva de custo fica.
        raise ProviderError(
            f"a Anthropic falhou (erro {exc.status_code}); não sei se cobrou. Tente de novo."
        ) from None
    except anthropic.APIConnectionError as exc:
        if _nem_saiu_daqui(exc):
            raise NotCharged(
                f"não consegui falar com a Anthropic (a conexão nem abriu; nada foi cobrado): "
                f"{_texto_seguro(exc)}"
            ) from None
        raise ProviderError(
            f"a conexão com a Anthropic caiu; não sei se o pedido foi recebido: "
            f"{_texto_seguro(exc)}"
        ) from None


def _texto_final(resposta: Any) -> str:
    """Texto da resposta. Se o modelo reserva assumiu, vale só o que veio depois da troca."""
    blocos = list(resposta.content or [])
    ultimo_troca = max(
        (i for i, b in enumerate(blocos) if getattr(b, "type", "") == "fallback"), default=-1
    )
    return "".join(
        b.text for b in blocos[ultimo_troca + 1 :] if getattr(b, "type", "") == "text"
    )


def _uso(resposta: Any, pedido: str) -> dict[str, Any]:
    usage = getattr(resposta, "usage", None)
    entrada = int(getattr(usage, "input_tokens", 0) or 0)
    saida = int(getattr(usage, "output_tokens", 0) or 0)
    gravado = int(getattr(usage, "cache_creation_input_tokens", 0) or 0)
    lido = int(getattr(usage, "cache_read_input_tokens", 0) or 0)
    servido = str(getattr(resposta, "model", "") or pedido)
    preco = _preco(pedido, servido)
    # Cache não é pedido aqui; se aparecer, conta para cima (gravação 1,25×, leitura 0,1×).
    usd = _usd(entrada + gravado * 1.25 + lido * 0.1, saida, preco)
    return {
        "modelo_servido": servido,
        "tokens_entrada": entrada,
        "tokens_saida": saida,
        "tokens_cache_gravado": gravado,
        "tokens_cache_lido": lido,
        "usd": round(usd, 6),
        # Uso completo = o serviço informou entrada e saída, e a saída não é zero. Sem isso o
        # custo "medido" seria só um pedaço do cobrado.
        "uso_completo": entrada > 0 and saida > 0,
    }


def _pedir_json(
    *,
    modelo: str,
    system: str,
    conteudo: list[dict[str, Any]],
    schema: dict[str, Any],
    max_tokens: int,
    esforco: str,
    validar: Any,
) -> tuple[Any, list[dict[str, Any]]]:
    """Pede JSON no esquema e valida. Fora do formato: UMA nova tentativa, depois erro.

    Devolve o resultado validado e o uso de cada chamada (para o custo real).
    """
    client = _cliente()
    chamadas: list[dict[str, Any]] = []
    motivo = ""
    try:
        for _ in range(TENTATIVAS_DE_FORMATO):
            pedido = list(conteudo)
            if motivo:
                pedido.append(
                    {
                        "type": "text",
                        "text": (
                            f"A resposta anterior foi recusada pela validação: {motivo}. "
                            "Responda de novo, corrigindo isso e seguindo o esquema."
                        ),
                    }
                )
            try:
                resposta = _enviar(
                    client,
                    modelo=modelo,
                    system=system,
                    conteudo=pedido,
                    schema=schema,
                    max_tokens=max_tokens,
                    esforco=esforco,
                )
            except NotCharged as exc:
                if chamadas:  # a primeira chamada já foi cobrada
                    raise _com_custo(ProviderError(str(exc)), chamadas) from None
                raise
            except ProviderError as exc:
                raise _com_custo(exc, chamadas) from None
            chamadas.append(_uso(resposta, modelo))
            if resposta.stop_reason == "refusal":
                detalhes = getattr(resposta, "stop_details", None)
                categoria = getattr(detalhes, "category", None) or "sem categoria"
                raise _com_custo(ProviderError(
                    f"o Claude recusou o pedido por regra de segurança ({categoria}). "
                    "Revise o conteúdo enviado; esta chamada foi cobrada."
                ), chamadas)
            try:
                if resposta.stop_reason == "max_tokens":
                    raise ValueError("a resposta foi cortada por tamanho; seja mais conciso")
                return validar(json.loads(_texto_final(resposta))), chamadas
            except (ValueError, KeyError, TypeError) as exc:
                motivo = str(exc)[:300]
        raise _com_custo(ProviderError(
            f"o Claude respondeu fora do formato esperado {TENTATIVAS_DE_FORMATO} vezes "
            f"({motivo}). Tente de novo; se repetir, troque o modelo no catálogo."
        ), chamadas)
    finally:
        client.close()


def _com_custo(erro: ProviderError, chamadas: list[dict[str, Any]]) -> ProviderError:
    """Anexa ao erro o custo das chamadas que JÁ foram cobradas (o motor grava o maior)."""
    if chamadas and not isinstance(erro, NotCharged):
        erro.custo_parcial_usd = round(sum(c["usd"] for c in chamadas), 6)
        erro.base_custo_parcial = {
            "tipo": TIPO_CUSTO_MEDIDO, "tabela_de": PRECOS_EM, "chamadas": list(chamadas),
            "uso_completo": all(c.get("uso_completo") for c in chamadas),
        }  # fmt: skip
    return erro



# ---------------------------------------------------------------- base dos provedores


class _ClaudeBase(TextoBase):
    id: str
    capability: str
    modelo: str  # troque aqui (e o preço no catálogo) para mudar de modelo
    esforco: str
    metered = True
    externo = True

    # Cada provedor monta o pedido (system, conteúdo, esquema, saída máxima) a partir do ctx.
    def _pedido(self, ctx: RunContext) -> dict[str, Any]:  # pragma: no cover - abstrato
        raise NotImplementedError

    def _bloco_texto(self, texto: str) -> dict[str, Any]:
        return {"type": "text", "text": texto}

    def _bloco_imagem(self, jpeg_base64: str) -> dict[str, Any]:
        return {
            "type": "image",
            "source": {"type": "base64", "media_type": "image/jpeg", "data": jpeg_base64},
        }

    def _tokens_imagem(self, largura: int, altura: int) -> int:
        return tokens_imagem(largura, altura)

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        self._checar(ctx)
        pedido = self._pedido(ctx)
        if pedido.get("vazio"):
            return 0.0, {"motivo": pedido["vazio"]}
        return self._estimativa(pedido)

    def _estimativa(self, pedido: dict[str, Any]) -> tuple[float, dict[str, Any]]:
        textos = pedido["system"] + "".join(
            str(c.get("text", "")) for c in pedido["conteudo"] if c.get("type") == "text"
        )
        t_texto = _tokens_texto(textos)
        t_imagem = int(pedido.get("tokens_imagem", 0))
        preco = _preco(self.modelo)
        uma = _usd(t_texto + t_imagem, pedido["max_tokens"], preco)
        # Pior caso: TODAS as tentativas de formato (a 2ª leva também o aviso do erro).
        usd = TENTATIVAS_DE_FORMATO * uma + (TENTATIVAS_DE_FORMATO - 1) * _usd(
            TOKENS_REFORCO, 0, preco
        )
        return round(usd, 6), {
            "modelo": self.modelo,
            "tokens_texto_aprox": t_texto,
            "tokens_imagem_aprox": t_imagem,
            "saida_maxima_tokens": pedido["max_tokens"],
            "chamadas_no_pior_caso": TENTATIVAS_DE_FORMATO,
            "usd_uma_chamada": round(uma, 6),
            "usd_por_milhao": {"entrada": preco[0], "saida": preco[1]},
            "regra": "texto ~3,5 caracteres por token; imagem ⌈l/28⌉×⌈a/28⌉; saída máxima; "
            f"× {TENTATIVAS_DE_FORMATO} tentativas de formato (pior caso)",
        }

    def _chamar(self, ctx: RunContext, pedido: dict[str, Any], validar: Any) -> tuple[Any, dict]:
        estimado, base_estimativa = self._estimativa(pedido)
        inicio = time.monotonic()
        dados, chamadas = _pedir_json(
            modelo=self.modelo,
            system=pedido["system"],
            conteudo=pedido["conteudo"],
            schema=pedido["schema"],
            max_tokens=pedido["max_tokens"],
            esforco=self.esforco,
            validar=validar,
        )
        real = round(sum(c["usd"] for c in chamadas), 6)
        completo = all(c.get("uso_completo") for c in chamadas)
        basis = {
            "plano": "Anthropic pago por token",
            "tipo": TIPO_CUSTO_MEDIDO if completo else (
                "estimado (pior caso): o serviço não informou o uso completo da resposta"
            ),
            "custo_medido": completo,
            "tabela_de": PRECOS_EM,
            "modelo_pedido": self.modelo,
            "esforco": self.esforco,
            "estimado_usd": estimado,
            "estimativa": base_estimativa,
            "real_usd": real,
            "chamadas": chamadas,
            "espera_total_s": round(time.monotonic() - inicio, 1),
        }
        custo = real if completo else max(real, estimado)
        return dados, {"cost_usd": custo, "basis": basis, "chamadas": chamadas}

    def _resultado(self, outputs: dict[str, Path], custo: dict, extra: dict) -> RunResult:
        servidos = sorted({c["modelo_servido"] for c in custo["chamadas"]})
        return RunResult(
            outputs=outputs,
            evidence=Evidence.GENERATIVE,
            model=self.modelo,
            model_version=f"anthropic:{', '.join(servidos)} · esforço {self.esforco}",
            cost_usd=custo["cost_usd"],
            cost_basis={**custo["basis"], **extra},
        )


def tokens_imagem(largura: int, altura: int) -> int:
    return math.ceil(largura / 28) * math.ceil(altura / 28)


# ---------------------------------------------------------------- provedores
# Instruções, esquemas, validações e arquivos de saída ficam em `_texto_comum` (iguais aos da
# OpenAI, para os dois serem trocáveis). Aqui fica só o que é do Claude: modelo, esforço e
# saída máxima.


class ClaudeTraducao(TraducaoComum, _ClaudeBase):
    """Tradução da transcrição, segmento a segmento, com os tempos de cada segmento mantidos.

    Modelo: Sonnet 5.5 — bom o bastante para legenda curta com tom natural, metade do preço
    do Opus. Esforço baixo: tarefa curta e bem definida, saída previsível (e custo também).
    """

    id = "claude-traducao"
    modelo = "claude-sonnet-5-5"
    esforco = "low"

    def _saida_maxima_traducao(self, texto: str) -> int:
        # folga para o raciocínio curto + ~4× o texto de entrada; teto de 16 mil
        return min(16000, 4000 + 4 * _tokens_texto(texto))


class ClaudeRoteiro(RoteiroComum, _ClaudeBase):
    """Roteiro novo (do zero ou reescrevendo a estrutura de um vídeo original).

    Modelo: Opus 5.5 — o mais capaz de preço razoável; texto de venda pesa na qualidade.
    """

    id = "claude-roteiro"
    modelo = "claude-opus-5-5"
    esforco = "high"
    max_tokens = 12000


class ClaudeJuiz(JuizComum, _ClaudeBase):
    """Juiz automático: olha quadros (e referências) e dá parecer com nota e motivo.

    Modelo: Opus 5.5 — visão do modelo mais capaz de preço razoável; o juiz decide se o
    material segue, então errar para o lado da exigência vale o custo a mais.
    """

    id = "claude-juiz"
    modelo = "claude-opus-5-5"
    esforco = "high"
    max_tokens = 8000

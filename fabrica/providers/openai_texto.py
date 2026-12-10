"""Texto e juiz por IA com a OpenAI: tradução de legenda, roteiro e juiz de imagem.

Alternativa trocável ao Claude (`claude-traducao`, `claude-roteiro`, `claude-juiz`): mesmas
capacidades, entradas, parâmetros, instruções, esquemas, validações e arquivos de saída (tudo
em `_texto_comum`). Basta trocar o provedor em `provider_overrides`.

São PAGOS por token (`metered = True`) e mandam conteúdo do vídeo para fora desta máquina
(`externo = True`): o texto da fala, o roteiro ou quadros reduzidos. Nunca vai nome do dono,
e-mail nem caminho de arquivo local. A chave vem de OPENAI_API_KEY no .env (lida pelo mesmo
`_cliente` do provedor de imagem da OpenAI, que também traduz os erros: 401, 429,
`insufficient_quota`).

Conferido na documentação oficial (developers.openai.com/api/docs) em 2026-12-09:
- `POST /v1/responses` com `instructions` + `input`; saída estruturada por
  `text.format = {type: json_schema, name, schema, strict: true}`; limite de saída é
  `max_output_tokens` e INCLUI os tokens de raciocínio; `reasoning.effort` aceita none, low,
  medium (padrão), high, xhigh e max nos gpt-5.6. Nenhum `temperature`/`top_p` é enviado;
- tokens de raciocínio são cobrados como saída e aparecem em
  `usage.output_tokens_details.reasoning_tokens`; resposta cortada volta com
  `status = "incomplete"` e `incomplete_details.reason = "max_output_tokens"`; recusa do
  modelo volta como item de conteúdo `type = "refusal"`;
- imagem: `input_image` com `image_url` em data URL; nos gpt-5.6 a conta é por blocos de
  32 px: ⌈l/32⌉ × ⌈a/32⌉ × 1,2 (arredondado para cima); `high` cabe em 2048 px e 2.500 blocos.

Como a conta fecha: a estimativa (antes) conta ~3,5 caracteres por token, a imagem pela
fórmula acima e a saída MÁXIMA pedida; o custo real (depois) vem do `usage` da resposta.
Os dois ficam em `cost_basis`.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

import httpx

from fabrica.db import Evidence
from fabrica.providers._texto_comum import (
    TOKENS_REFORCO,
    JuizComum,
    RoteiroComum,
    TextoBase,
    TraducaoComum,
)
from fabrica.providers.base import (
    TIPO_CUSTO_MEDIDO,
    NotCharged,
    ProviderError,
    RunContext,
    RunResult,
)
from fabrica.providers.openai_imagem import _cliente, _OpenAIImagem, _texto

URL = "https://api.openai.com/v1/responses"
PRECOS_EM = "2026-12-09"
FONTE_PRECOS = "https://developers.openai.com/api/docs/pricing"
# US$ por milhão de tokens, nível padrão, contexto curto (até 272 mil tokens de entrada):
# (entrada, entrada em cache, saída).
PRECOS: dict[str, tuple[float, float, float]] = {
    "gpt-5.6-sol": (5.0, 0.5, 30.0),
    "gpt-5.6-terra": (2.0, 0.2, 12.0),
    "gpt-5.6-luna": (0.2, 0.02, 1.2),
    "gpt-5.5": (5.0, 0.5, 30.0),
    "gpt-5.5-pro": (30.0, 30.0, 180.0),
    "gpt-5.4": (2.5, 0.25, 15.0),
    "gpt-5.4-mini": (0.75, 0.075, 4.5),
    "gpt-5.4-nano": (0.2, 0.02, 1.25),
}
_PIOR_PRECO = tuple(max(p[i] for p in PRECOS.values()) for i in range(3))
CHARS_POR_TOKEN = 3.5
MULTIPLICADOR_IMAGEM = 1.2  # gpt-5.6 e gpt-5.5, segundo o guia de visão
TENTATIVAS_DE_FORMATO = 2  # resposta fora do esquema: uma nova tentativa, depois erro claro
NOVAS_TENTATIVAS_429 = 1  # limite de pedidos por minuto: espera curta e tenta de novo
ESPERA_MAX_S = 10.0
TETO_SAIDA = 32000

_conferir_status = _OpenAIImagem._conferir_status  # mesma tradução de erros da imagem


def _esperar(segundos: float) -> None:  # separado para os testes não esperarem
    time.sleep(segundos)


def _tokens_texto(texto: str) -> int:
    return math.ceil(len(texto) / CHARS_POR_TOKEN)


def tokens_imagem(largura: int, altura: int) -> int:
    return math.ceil(math.ceil(largura / 32) * math.ceil(altura / 32) * MULTIPLICADOR_IMAGEM)


def _tabela(modelo: str) -> tuple[float, float, float]:
    """Preço do modelo; aceita o nome com data de versão (ex.: gpt-5.6-terra-2026-02-16)."""
    if modelo in PRECOS:
        return PRECOS[modelo]
    candidatos = [m for m in PRECOS if modelo.startswith(m + "-")]
    return PRECOS[max(candidatos, key=len)] if candidatos else _PIOR_PRECO


def _preco(pedido: str, servido: str | None = None) -> tuple[float, float, float]:
    """Preço do modelo pedido; se outro modelo respondeu, vale o maior dos dois."""
    base = _tabela(pedido)
    if not servido or servido == pedido:
        return base
    outro = _tabela(servido)
    return tuple(max(a, b) for a, b in zip(base, outro, strict=True))  # type: ignore[return-value]


# ---------------------------------------------------------------- chamada


def _enviar(client: httpx.Client, corpo: dict[str, Any]) -> dict[str, Any]:
    """Uma chamada. Recusa clara do serviço (4xx) não é cobrada: `NotCharged`."""
    for tentativa in range(NOVAS_TENTATIVAS_429 + 1):
        try:
            response = client.post(URL, json=corpo)
        except httpx.ConnectError as exc:
            raise NotCharged(f"não consegui falar com a OpenAI: {_texto(exc)}") from None
        except httpx.TimeoutException:
            raise ProviderError(
                "a OpenAI não respondeu a tempo; não sei se ela processou o pedido (a reserva "
                "de custo fica). Tente de novo."
            ) from None
        except httpx.HTTPError as exc:
            raise ProviderError(
                "a conexão caiu ao mandar o pedido; não sei se a OpenAI recebeu "
                f"(a reserva fica): {_texto(exc)}"
            ) from None
        if response.status_code == 429 and tentativa < NOVAS_TENTATIVAS_429:
            try:
                codigo = str((response.json().get("error") or {}).get("code") or "")
            except (ValueError, AttributeError):
                codigo = ""
            if codigo != "insufficient_quota":  # sem saldo não melhora esperando
                try:
                    espera = float(response.headers.get("retry-after", "2"))
                except ValueError:
                    espera = 2.0
                _esperar(min(max(espera, 0.0), ESPERA_MAX_S))
                continue
        _conferir_status(None, response)
        try:
            body = response.json()
        except ValueError:
            raise ProviderError("a OpenAI respondeu num formato inesperado") from None
        if not isinstance(body, dict):
            raise ProviderError("a OpenAI respondeu num formato inesperado")
        return body
    raise AssertionError("inalcançável")  # pragma: no cover


def _texto_e_recusa(body: dict[str, Any]) -> tuple[str, str | None]:
    textos: list[str] = []
    recusa: str | None = None
    for item in body.get("output") or []:
        if not isinstance(item, dict) or item.get("type") != "message":
            continue  # itens de raciocínio e outros não trazem a resposta
        for parte in item.get("content") or []:
            if parte.get("type") == "output_text":
                textos.append(str(parte.get("text") or ""))
            elif parte.get("type") == "refusal":
                recusa = str(parte.get("refusal") or "sem motivo informado")
    return "".join(textos), recusa


def _uso(body: dict[str, Any], pedido: str) -> dict[str, Any]:
    usage = body.get("usage") or {}
    completo = bool(usage.get("input_tokens")) and bool(usage.get("output_tokens"))
    entrada = int(usage.get("input_tokens") or 0)
    cache = int((usage.get("input_tokens_details") or {}).get("cached_tokens") or 0)
    saida = int(usage.get("output_tokens") or 0)
    raciocinio = int((usage.get("output_tokens_details") or {}).get("reasoning_tokens") or 0)
    servido = str(body.get("model") or pedido)
    preco = _preco(pedido, servido)
    # raciocínio já está dentro de output_tokens e é cobrado como saída
    usd = (max(0, entrada - cache) * preco[0] + cache * preco[1] + saida * preco[2]) / 1e6
    return {
        "modelo_servido": servido,
        "tokens_entrada": entrada,
        "tokens_entrada_cache": cache,
        "tokens_saida": saida,
        "tokens_raciocinio": raciocinio,
        "usd": round(usd, 6),
        # Uso completo = o serviço informou entrada e saída, e nenhuma veio zero.
        "uso_completo": completo,
    }


def _pedir_json(
    *,
    modelo: str,
    system: str,
    conteudo: list[dict[str, Any]],
    schema: dict[str, Any],
    nome_schema: str,
    max_tokens: int,
    esforco: str,
    validar: Any,
) -> tuple[Any, list[dict[str, Any]]]:
    """Pede JSON no esquema e valida. Fora do formato: UMA nova tentativa, depois erro.

    Se a resposta foi cortada pelo limite de saída, a nova tentativa pede o dobro.
    Devolve o resultado validado e o uso de cada chamada (para o custo real).
    """
    client = _cliente()
    chamadas: list[dict[str, Any]] = []
    motivo = ""
    limite = max_tokens
    try:
        for _ in range(TENTATIVAS_DE_FORMATO):
            pedido = list(conteudo)
            if motivo:
                pedido.append(
                    {
                        "type": "input_text",
                        "text": (
                            f"A resposta anterior foi recusada pela validação: {motivo}. "
                            "Responda de novo, corrigindo isso e seguindo o esquema."
                        ),
                    }
                )
            corpo = {
                "model": modelo,
                "instructions": system,
                "input": [{"role": "user", "content": pedido}],
                "text": {
                    "format": {
                        "type": "json_schema",
                        "name": nome_schema,
                        "schema": schema,
                        "strict": True,
                    }
                },
                "reasoning": {"effort": esforco},
                "max_output_tokens": limite,
                "store": False,  # nada fica guardado na OpenAI além do necessário
            }
            try:
                body = _enviar(client, corpo)
            except NotCharged as exc:
                if chamadas:  # a primeira chamada já foi cobrada
                    raise _com_custo(ProviderError(str(exc)), chamadas) from None
                raise
            except ProviderError as exc:
                raise _com_custo(exc, chamadas) from None
            chamadas.append(_uso(body, modelo))
            texto, recusa = _texto_e_recusa(body)
            if recusa is not None:
                raise _com_custo(ProviderError(
                    f"o modelo da OpenAI recusou o pedido ({_texto(recusa)}). Revise o "
                    "conteúdo enviado; esta chamada foi cobrada."
                ), chamadas)
            try:
                if body.get("status") == "incomplete":
                    razao = str((body.get("incomplete_details") or {}).get("reason") or "")
                    if razao == "max_output_tokens":
                        limite = min(TETO_SAIDA, 2 * limite)
                        raise ValueError("a resposta foi cortada por tamanho; seja mais conciso")
                    raise ValueError(f"a resposta veio incompleta ({razao or 'sem motivo'})")
                return validar(json.loads(texto)), chamadas
            except (ValueError, KeyError, TypeError) as exc:
                motivo = str(exc)[:300]
        raise _com_custo(ProviderError(
            f"a OpenAI respondeu fora do formato esperado {TENTATIVAS_DE_FORMATO} vezes "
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


def saidas_no_pior_caso(max_tokens: int) -> list[int]:
    """Saída máxima de cada tentativa de formato: a nova tentativa pode pedir o dobro."""
    limites, limite = [], max_tokens
    for _ in range(TENTATIVAS_DE_FORMATO):
        limites.append(limite)
        limite = min(TETO_SAIDA, 2 * limite)
    return limites


# ---------------------------------------------------------------- base dos provedores


class _OpenAITextoBase(TextoBase):
    id: str
    capability: str
    modelo: str  # troque aqui (e o preço no catálogo) para mudar de modelo
    esforco: str
    metered = True
    externo = True

    def _pedido(self, ctx: RunContext) -> dict[str, Any]:  # pragma: no cover - abstrato
        raise NotImplementedError

    def _bloco_texto(self, texto: str) -> dict[str, Any]:
        return {"type": "input_text", "text": texto}

    def _bloco_imagem(self, jpeg_base64: str) -> dict[str, Any]:
        return {
            "type": "input_image",
            "image_url": f"data:image/jpeg;base64,{jpeg_base64}",
            "detail": "high",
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
            str(c.get("text", "")) for c in pedido["conteudo"] if c.get("type") == "input_text"
        )
        t_texto = _tokens_texto(textos)
        t_imagem = int(pedido.get("tokens_imagem", 0))
        preco = _preco(self.modelo)
        saidas = saidas_no_pior_caso(pedido["max_tokens"])
        # Pior caso: TODAS as tentativas de formato, cada uma com a sua saída máxima (a 2ª
        # pode pedir o dobro) e o aviso do erro a mais na entrada.
        entrada = len(saidas) * (t_texto + t_imagem) + (len(saidas) - 1) * TOKENS_REFORCO
        usd = (entrada * preco[0] + sum(saidas) * preco[2]) / 1e6
        uma = ((t_texto + t_imagem) * preco[0] + pedido["max_tokens"] * preco[2]) / 1e6
        return round(usd, 6), {
            "modelo": self.modelo,
            "tokens_texto_aprox": t_texto,
            "tokens_imagem_aprox": t_imagem,
            "saida_maxima_tokens": pedido["max_tokens"],
            "saidas_no_pior_caso": saidas,
            "usd_uma_chamada": round(uma, 6),
            **({"imagens_ainda_nao_existem": pedido["imagens_ainda_nao_existem"],
                "imagem_ausente_contada_como": "1024×1024 (pior caso)"}
               if pedido.get("imagens_ainda_nao_existem") else {}),  # fmt: skip
            "usd_por_milhao": {"entrada": preco[0], "saida": preco[2]},
            "regra": (
                "texto ~3,5 caracteres por token; imagem ⌈l/32⌉×⌈a/32⌉×1,2; saída máxima "
                f"pedida (inclui o raciocínio); × {TENTATIVAS_DE_FORMATO} tentativas de "
                "formato, a 2ª com o dobro da saída (pior caso)"
            ),
        }

    def _chamar(self, ctx: RunContext, pedido: dict[str, Any], validar: Any) -> tuple[Any, dict]:
        estimado, base_estimativa = self._estimativa(pedido)
        # Esforço do catálogo (`esforco` na linha escolhida), se houver; senão o do provedor.
        esforco = str(ctx.entry.get("esforco") or self.esforco)
        inicio = time.monotonic()
        dados, chamadas = _pedir_json(
            modelo=self.modelo,
            system=pedido["system"],
            conteudo=pedido["conteudo"],
            schema=pedido["schema"],
            nome_schema=pedido["nome_schema"],
            max_tokens=pedido["max_tokens"],
            esforco=esforco,
            validar=validar,
        )
        real = round(sum(c["usd"] for c in chamadas), 6)
        completo = all(c.get("uso_completo") for c in chamadas)
        basis = {
            "plano": "OpenAI API pago por token",
            "tipo": TIPO_CUSTO_MEDIDO if completo else (
                "estimado (pior caso): o serviço não informou o uso completo da resposta"
            ),
            "custo_medido": completo,
            "tabela_de": PRECOS_EM,
            "fonte_precos": FONTE_PRECOS,
            "modelo_pedido": self.modelo,
            "esforco": esforco,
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
            model_version=(
                f"openai:{', '.join(servidos)} · esforço "
                f"{custo['basis'].get('esforco', self.esforco)}"
            ),
            cost_usd=custo["cost_usd"],
            cost_basis={**custo["basis"], **extra},
        )


# ---------------------------------------------------------------- provedores

# Esforço "low" numa tradução curta raciocina pouco: na prova real (job_e3f08f2859b9, 3
# segmentos) vieram 0 tokens de raciocínio e 74 de saída. Se um dia cortar, a nova tentativa
# pede o dobro (ver `_pedir_json`).
RESERVA_RACIOCINIO_TRADUCAO = 256


class OpenAITraducao(TraducaoComum, _OpenAITextoBase):
    """Tradução da transcrição, segmento a segmento, com os tempos de cada segmento mantidos.

    Modelo: GPT-5.6 Terra — "equilibra inteligência e custo" (faixa "mini" da família 5.6),
    US$ 2 / US$ 12 por milhão. Legenda curta com tom natural não precisa do topo de linha,
    e o Luna (faixa "nano") arrisca a naturalidade. Esforço "low": tarefa curta e bem
    definida; a saída máxima é ~2× o texto de entrada + uma reserva curta para o raciocínio.
    """

    id = "openai-traducao"
    modelo = "gpt-5.6-terra"
    esforco = "low"

    def _saida_maxima_traducao(self, texto: str) -> int:
        return min(16000, RESERVA_RACIOCINIO_TRADUCAO + 2 * _tokens_texto(texto))


class OpenAIRoteiro(RoteiroComum, _OpenAITextoBase):
    """Roteiro novo (do zero ou reescrevendo a estrutura de um vídeo original).

    Modelo: GPT-5.6 Sol — "modelo principal do GPT-5.6 para trabalho profissional complexo";
    texto de venda pesa na qualidade. Esforço "medium" (o padrão do modelo).
    """

    id = "openai-roteiro"
    modelo = "gpt-5.6-sol"
    esforco = "medium"
    max_tokens = 12000


class OpenAIJuiz(JuizComum, _OpenAITextoBase):
    """Juiz automático: olha quadros (e referências) e dá parecer com nota e motivo.

    Modelo: GPT-5.6 Sol, com visão (`detail: high`). O juiz decide se o material segue, então
    vale o modelo mais capaz da família de preço normal. Esforço "medium".
    """

    id = "openai-juiz"
    modelo = "gpt-5.6-sol"
    esforco = "medium"
    max_tokens = 8000

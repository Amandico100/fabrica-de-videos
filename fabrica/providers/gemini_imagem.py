"""Imagem com o Gemini (Nano Banana 3): gerar, quadro-chave por referência e edição.

São PAGOS (`metered = True`) e mandam imagem para fora desta máquina (`externo = True`).
A chave vem de GEMINI_API_KEY no .env. Formato da API, limites e preços conferidos em
docs/pesquisa/R6 e na documentação oficial em 2026-12-09:

- `POST .../v1beta/models/{modelo}:generateContent`, cabeçalho `x-goog-api-key`;
- imagens de referência vão no próprio pedido, em base64 (`inline_data`);
- até 14 imagens: no máximo 4 de personagens e 10 de objetos/cenários;
- preço por imagem gerada: 1K US$ 0,0336 · 2K US$ 0,0504 · 4K US$ 0,113 · 8K US$ 0,3402;
  entrada US$ 1,50 por 1M de tokens; pensamento cobrado como texto de saída, US$ 7,50/1M;
- toda imagem gerada sai com marca d'água invisível SynthID.

Cobrança: recusa clara do serviço (erro 4xx, inclusive 429) é tratada como não cobrada,
como nos outros provedores pagos. Recusa pelo filtro de segurança DEPOIS de o pedido ser
aceito (resposta 200 sem imagem) NÃO foi confirmada como gratuita na documentação: a reserva
fica, porque o serviço pode ter cobrado a entrada e o pensamento.
"""

from __future__ import annotations

import base64
import time
from pathlib import Path
from typing import Any

import httpx

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.providers._imagem_por_referencia import (
    KEYFRAME_PROMPT,
    Edicao,
    Gerar,
    Pedido,
    Quadro,
    _Referencias,
    tamanho_da_imagem,
)
from fabrica.providers.base import (
    TIPO_CUSTO_MEDIDO,
    NotCharged,
    ProviderError,
    RunContext,
    RunResult,
)

__all__ = ["KEYFRAME_PROMPT", "GeminiEdicao", "GeminiImagem", "GeminiQuadro"]

BASE = "https://generativelanguage.googleapis.com/v1beta/models"
PRECOS_EM = "2026-12-09"
PRAZO_S = 300  # 4K/8K com pensamento alto pode levar minutos (R6)

# Proporções aceitas (14, de 1:8 a 8:1).
PROPORCOES = (
    "1:8", "1:4", "9:16", "2:3", "3:4", "4:5", "1:1",
    "5:4", "4:3", "3:2", "16:9", "21:9", "4:1", "8:1",
)  # fmt: skip

# Motivos de parada que significam "o filtro do serviço barrou".
MOTIVOS_FILTRO = {
    "SAFETY", "IMAGE_SAFETY", "PROHIBITED_CONTENT", "IMAGE_PROHIBITED_CONTENT",
    "BLOCKLIST", "SPII", "RECITATION", "IMAGE_RECITATION",
}  # fmt: skip


def _texto(exc_ou_texto: object) -> str:
    return get_settings().scrub(str(exc_ou_texto))[:300]


def _cliente() -> httpx.Client:
    settings = get_settings()
    if settings.spend_cap_usd <= 0:  # segunda tranca: o motor já barra antes
        raise NotCharged("gasto pago está desligado (FABRICA_SPEND_CAP_USD=0)")
    key = settings.secret("gemini_api_key")
    if not key:
        raise NotCharged("falta a chave do Gemini: preencha GEMINI_API_KEY no arquivo .env")
    return httpx.Client(headers={"x-goog-api-key": key}, timeout=PRAZO_S)


def _proporcao_de(path: Path) -> str:
    """Proporção aceita mais próxima da imagem (para o quadro-chave sair igual ao original)."""
    largura, altura = tamanho_da_imagem(path)
    alvo = largura / altura

    def distancia(p: str) -> float:
        w, h = (int(x) for x in p.split(":"))
        return abs(w / h - alvo)

    return min(PROPORCOES, key=distancia)


class _Pedido(Pedido):
    """Monta as partes do pedido: cada imagem vem logo depois de um rótulo com o seu número."""

    def __init__(self, workdir: Path) -> None:
        super().__init__(workdir)
        self.partes: list[dict[str, Any]] = []

    def _incluir(self, numero: int, descricao: str, path: Path, tipo: str) -> None:
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        self.partes.append({"text": f"Image {numero} — {descricao}:"})
        self.partes.append({"inline_data": {"mime_type": tipo, "data": data}})


class _GeminiImagem(_Referencias):
    """Base comum. Trocar de modelo = mudar `modelo` (e a tabela de preço)."""

    id: str
    capacidade: str
    modelo = "gemini-nano-banana-3"
    nome_modelo = "Gemini Nano Banana 3"
    metered = True
    externo = True
    precos = {"1K": 0.0336, "2K": 0.0504, "4K": 0.113, "8K": 0.3402}
    tokens_por_imagem = {"1K": 1120, "2K": 1680, "4K": 3780, "8K": 11340}
    usd_por_m_entrada = 1.50
    usd_por_m_saida_texto = 7.50  # pensamento e texto
    usd_por_m_saida_imagem = 30.0
    margem_entrada_pensamento = 0.01  # R6: entrada + pensamento ficam abaixo de US$ 0,01
    tamanho_padrao = "1K"  # melhor custo-benefício (R6)
    max_personagens, max_objetos, max_total = 4, 10, 14

    # ------------------------------------------------------------ custo

    def _tamanho(self, ctx: RunContext) -> str:
        for chave in ("tamanho", "resolucao"):
            valor = str(ctx.params.get(chave, "")).upper()
            if valor in self.precos:
                return valor
        if ctx.params.get("tamanho"):
            raise NotCharged(
                f"tamanho de imagem '{ctx.params['tamanho']}' não existe; use "
                + ", ".join(self.precos)
            )
        return self.tamanho_padrao

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        tamanho = self._tamanho(ctx)
        custo = self.precos[tamanho] + self.margem_entrada_pensamento
        return round(custo, 4), {
            "tamanho": tamanho,
            "usd_por_imagem": self.precos[tamanho],
            "margem_entrada_e_pensamento_usd": self.margem_entrada_pensamento,
            "tabela_de": PRECOS_EM,
        }

    @staticmethod
    def _uso_incompleto(uso: dict[str, Any]) -> str | None:
        """Por que o uso informado NÃO serve como custo medido (None = serve)."""
        if not uso:
            return "o Gemini não informou o uso"
        faltando = [c for c in ("promptTokenCount", "candidatesTokenCount") if uso.get(c) is None]
        if faltando:
            return f"o uso informado veio sem {', '.join(faltando)}"
        if not int(uso.get("candidatesTokenCount") or 0):
            return "o uso informado veio com zero tokens de saída"
        detalhes = uso.get("candidatesTokensDetails")
        if detalhes is not None and not any(
            str(d.get("modality", "")).upper() == "IMAGE" and int(d.get("tokenCount") or 0)
            for d in detalhes
        ):
            return "o uso informado não traz tokens de imagem na saída"
        return None

    def _custo_pelo_uso(self, uso: dict[str, Any], tamanho: str) -> tuple[float, dict[str, Any]]:
        entrada = int(uso.get("promptTokenCount") or 0)
        saida = int(uso.get("candidatesTokenCount") or 0)
        pensamento = int(uso.get("thoughtsTokenCount") or 0)
        imagem = sum(
            int(d.get("tokenCount") or 0)
            for d in uso.get("candidatesTokensDetails") or []
            if str(d.get("modality", "")).upper() == "IMAGE"
        )
        if not imagem:
            imagem = min(saida, self.tokens_por_imagem[tamanho]) if saida else 0
        texto = max(0, saida - imagem)
        usd = (
            entrada * self.usd_por_m_entrada
            + imagem * self.usd_por_m_saida_imagem
            + (texto + pensamento) * self.usd_por_m_saida_texto
        ) / 1e6
        return round(usd, 6), {
            "tokens_entrada": entrada,
            "tokens_imagem": imagem,
            "tokens_texto_saida": texto,
            "tokens_pensamento": pensamento,
        }

    # ------------------------------------------------------------ pedido

    def _conferir_limites(self, pedido: _Pedido) -> None:
        personagens = len(pedido.numeros("personagem"))
        total = len(pedido.rotulos)
        objetos = total - personagens
        if personagens > self.max_personagens:
            raise NotCharged(
                f"o {self.nome_modelo} aceita até {self.max_personagens} imagens de personagem; "
                f"foram {personagens}. Escolha as melhores (frente e perfil bastam)."
            )
        if objetos > self.max_objetos or total > self.max_total:
            raise NotCharged(
                f"o {self.nome_modelo} aceita até {self.max_total} imagens por pedido "
                f"({self.max_personagens} de personagem e {self.max_objetos} de roupa, cenário, "
                f"objeto ou quadro); foram {total} ({objetos} sem ser personagem). "
                "Tire algumas referências e tente de novo."
            )

    classe_pedido = _Pedido

    def _proporcao(self, ctx: RunContext, base: Path | None) -> str:
        if ctx.params.get("proporcao"):
            return str(ctx.params["proporcao"])
        return "9:16" if base is None else _proporcao_de(base)

    def corpo(self, ctx: RunContext) -> tuple[dict[str, Any], dict[str, Any]]:
        """Corpo do pedido e o resumo honesto do que foi enviado."""
        pedido, proporcao = self._montar(ctx)
        self._conferir_limites(pedido)
        prompt = self._prompt(ctx, pedido)
        if ctx.note:
            prompt += f" Correction requested: {ctx.note}"
        tamanho = self._tamanho(ctx)
        corpo = {
            "contents": [{"parts": [{"text": prompt}, *pedido.partes]}],
            "generationConfig": {
                "responseModalities": ["TEXT", "IMAGE"],
                "imageConfig": {"aspectRatio": proporcao, "imageSize": tamanho},
            },
        }
        resumo = {"prompt": prompt, "imagens": pedido.rotulos, "proporcao": proporcao,
                  "tamanho": tamanho}  # fmt: skip
        return corpo, resumo

    def _chamar(self, corpo: dict[str, Any]) -> dict[str, Any]:
        client = _cliente()
        try:
            try:
                response = client.post(f"{BASE}/{self.modelo}:generateContent", json=corpo)
            except httpx.TimeoutException:
                raise ProviderError(
                    f"o Gemini não respondeu em {PRAZO_S // 60} minutos; não sei se ele gerou "
                    "a imagem (a reserva de custo fica)"
                ) from None
            except httpx.HTTPError as exc:
                raise ProviderError(
                    f"a conexão caiu ao mandar o pedido; não sei se o Gemini recebeu: {_texto(exc)}"
                ) from None
        finally:
            client.close()
        self._conferir_status(response)
        try:
            body = response.json()
        except ValueError:
            raise ProviderError("o Gemini respondeu num formato inesperado") from None
        return body if isinstance(body, dict) else {}

    def _conferir_status(self, response: httpx.Response) -> None:
        code = response.status_code
        if code < 400:
            return
        try:
            erro = response.json().get("error") or {}
            motivo = erro.get("message") or erro.get("status") or ""
        except (ValueError, AttributeError):
            motivo = response.text
        motivo = _texto(motivo)
        if code in (401, 403):
            raise NotCharged(
                f"o Gemini não aceitou a chave GEMINI_API_KEY (erro {code}). Confira a chave "
                f"no .env e se a API está liberada no projeto do Google: {motivo}"
            )
        if code == 402:
            raise NotCharged(
                "o Gemini recusou por falta de crédito pré-pago na conta do Google (erro 402). "
                "Ponha crédito em https://ai.studio/projects (Faturamento) e tente de novo."
            )
        if code == 429:
            raise NotCharged(
                "o Gemini recusou por limite de uso (erro 429: pedidos demais ou cota do dia "
                f"esgotada). Espere alguns minutos e tente de novo: {motivo}"
            )
        if 400 <= code < 500:
            raise NotCharged(f"o Gemini recusou o pedido (erro {code}): {motivo}")
        raise ProviderError(
            f"o Gemini falhou do lado dele (erro {code}); pode ter cobrado, a reserva fica: "
            f"{motivo}"
        )

    def _imagem_da_resposta(self, body: dict[str, Any]) -> tuple[bytes, str, str]:
        """(bytes, mime, texto que veio junto). Explica a recusa quando não há imagem."""
        bloqueio = (body.get("promptFeedback") or {}).get("blockReason")
        candidatos = body.get("candidates") or []
        if bloqueio and not candidatos:
            raise ProviderError(
                f"o pedido foi recusado pelo filtro de segurança do Gemini (motivo: {bloqueio}). "
                "Mude a instrução ou as imagens. A documentação não garante que recusa assim "
                "seja gratuita, então a reserva de custo fica."
            )
        texto, motivo = [], ""
        for cand in candidatos:
            motivo = motivo or str(cand.get("finishReason") or "")
            for parte in (cand.get("content") or {}).get("parts") or []:
                inline = parte.get("inlineData") or parte.get("inline_data")
                if inline and inline.get("data"):
                    mime = inline.get("mimeType") or inline.get("mime_type") or "image/jpeg"
                    return base64.b64decode(inline["data"]), mime, " ".join(texto)
                if parte.get("text") and not parte.get("thought"):
                    texto.append(str(parte["text"]))
        dito = _texto(" ".join(texto)) if texto else "nenhuma explicação"
        if motivo in MOTIVOS_FILTRO:
            raise ProviderError(
                f"o pedido foi recusado pelo filtro de segurança do Gemini (motivo: {motivo}; "
                f"o serviço disse: {dito}). Mude a instrução ou as imagens. A documentação não "
                "garante que recusa assim seja gratuita, então a reserva de custo fica."
            )
        raise ProviderError(
            f"o Gemini respondeu sem imagem (motivo: {motivo or 'não informado'}; disse: {dito}). "
            "Tente de novo ou reescreva a instrução; a reserva de custo fica."
        )

    # ------------------------------------------------------------ execução

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != self.capacidade:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        ctx.workdir.mkdir(parents=True, exist_ok=True)
        estimativa, base_estimativa = self.estimate_cost(ctx)
        corpo, resumo = self.corpo(ctx)
        started = time.monotonic()
        body = self._chamar(corpo)
        dados, mime, texto = self._imagem_da_resposta(body)
        elapsed = time.monotonic() - started
        ext = {"image/png": ".png", "image/webp": ".webp"}.get(mime, ".jpg")
        out = ctx.workdir / f"{self.nome_saida}{ext}"
        out.write_bytes(dados)
        uso = body.get("usageMetadata") or {}
        cost_basis: dict[str, Any] = {
            "plano": "Gemini API pago por uso (Standard)",
            "tabela_de": PRECOS_EM,
            "estimativa_tabela_usd": estimativa,
            "estimativa": base_estimativa,
            "marca_dagua": "SynthID",
            "espera_s": round(elapsed, 1),
            "modelo_respondeu": body.get("modelVersion") or self.modelo,
            **resumo,
        }
        if texto:
            cost_basis["texto_do_modelo"] = _texto(texto)
        falta = self._uso_incompleto(uso)
        if not falta:
            real, detalhe = self._custo_pelo_uso(uso, resumo["tamanho"])
            piso = self.precos[resumo["tamanho"]]
            cost_basis |= {
                "tipo": TIPO_CUSTO_MEDIDO,
                "pelo_uso_usd": real,
                "uso": detalhe,
                "custo_medido": True,
                # Preço publicado por imagem: o custo nunca fica abaixo dele.
                "piso_usd": piso,
            }
            custo = max(real, piso)
        else:
            # Uso faltando ou sem tokens de saída: "medir" assim contaria só a entrada
            # (~US$ 0,0004 no lugar de ~US$ 0,04). Fica a estimativa, e o motivo.
            cost_basis["tipo"] = f"estimado pela tabela de preço: {falta}"
            if uso:
                cost_basis["uso_informado"] = uso
            custo = estimativa
        return RunResult(
            outputs={"imagem": out},
            evidence=Evidence.GENERATIVE,
            model=self.nome_modelo,
            model_version=f"gemini:{self.modelo} · {resumo['tamanho']} · {resumo['proporcao']}",
            cost_usd=round(custo, 4),
            cost_basis=cost_basis,
        )

    nome_saida = "imagem"


class GeminiImagem(Gerar, _GeminiImagem):
    """Texto → imagem (vertical 9:16 por padrão). Aceita referências opcionais por papel."""

    id = "gemini-imagem"


class GeminiQuadro(Quadro, _GeminiImagem):
    """Quadro-chave por referência (entradas e parâmetros em `Quadro`)."""

    id = "gemini-quadro"


class GeminiEdicao(Edicao, _GeminiImagem):
    """Edição: imagem + referências por papel + instrução → mesma imagem com a troca pedida."""

    id = "gemini-edicao"

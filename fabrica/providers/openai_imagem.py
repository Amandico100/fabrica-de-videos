"""Imagem com a OpenAI (GPT Image 2.6 Sunburst): gerar, quadro-chave por referência e edição.

Alternativa trocável ao Gemini (`gemini-imagem`, `gemini-quadro`, `gemini-edicao`): mesmas
capacidades, mesmas entradas e parâmetros, mesma montagem de papéis (ver
`_imagem_por_referencia`). Basta trocar o provedor em `provider_overrides`.

São PAGOS (`metered = True`) e mandam imagem para fora desta máquina (`externo = True`).
A chave vem de OPENAI_API_KEY no .env. Conferido em docs/pesquisa/R6 e na documentação
oficial (guia de imagem e referência de `images/edits`) em 2026-12-09:

- gerar só com texto: `POST /v1/images/generations` (JSON); com imagens de referência:
  `POST /v1/images/edits` (multipart, campo `image[]` repetido, até 16 imagens);
- `gpt-image-2.6-sunburst` é o indicado "for detailed visual work" (edição precisa); o
  `-flare` é para iteração rápida; mesmo preço. O `gpt-image-2` desliga em 10/02/2027;
- tamanho livre: lados múltiplos de 16, proporção entre 1:3 e 3:1, lado de até 3840 px,
  total entre 655.360 e 8.294.400 pixels. 9:16 exato sai em 864x1536, 1152x2048 e 2160x3840;
- qualidade: low, medium, high, xhigh, max, auto. Sem semente (`semente` é ignorada);
- preço por 1M de tokens: texto de entrada US$ 5, imagem de entrada US$ 8, imagem de saída
  US$ 30. **Preço por imagem não publicado** para o 2.6: a estimativa usa a tabela de tokens
  dos modelos anteriores (a mais cara que a documentação traz) e erra para cima;
- recusa por moderação volta como `error.code = "moderation_blocked"`, com a etapa
  (`input`/`output`) e as categorias.

Cobrança: recusa clara antes de gerar (4xx, inclusive 429 e moderação na ENTRADA) é tratada
como não cobrada. Moderação na SAÍDA, erro 5xx, queda de rede depois do envio ou resposta sem
imagem mantêm a reserva, porque a documentação não garante que não houve cobrança.
"""

from __future__ import annotations

import base64
import math
import time
from fractions import Fraction
from pathlib import Path
from typing import Any

import httpx

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers._imagem_por_referencia import (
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

BASE = "https://api.openai.com/v1/images"
PRECOS_EM = "2026-12-09"
PRAZO_S = 600  # qualidade alta com várias referências pode levar minutos

# Lado maior pedido para cada classe de tamanho (o menor sai da proporção).
LADO_MAIOR = {"1K": 1536, "2K": 2048, "4K": 3840}
MIN_PIXELS, MAX_PIXELS, MAX_LADO = 655_360, 8_294_400, 3840
QUALIDADES = ("low", "medium", "high", "xhigh", "max", "auto")

# Tokens de imagem de saída para 1024x1536 (retrato), tabela oficial dos modelos GPT Image
# anteriores ao gpt-image-2 — é a única tabela de tokens publicada e fica ACIMA dos preços
# por imagem do gpt-image-2 (low US$ 0,005 · medium 0,041 · high 0,165). Para xhigh e max
# não há número publicado: SUPOSIÇÃO conservadora de 2x e 4x o high. "auto" pode escolher
# qualquer uma, então é estimado como max.
TOKENS_RETRATO_1024x1536 = {"low": 408, "medium": 1584, "high": 6240,
                            "xhigh": 2 * 6240, "max": 4 * 6240}  # fmt: skip
PIXELS_RETRATO = 1024 * 1536
# Tokens por imagem de entrada: não publicado. Medido na prova real de 2026-12-10: 1840
# tokens para 2 imagens (~920 cada). Usamos 2000 por imagem (margem de 2x).
TOKENS_POR_IMAGEM_ENTRADA = 2000
MARGEM_TEXTO_USD = 0.005  # instrução de até ~1.000 tokens a US$ 5/1M


def _texto(exc_ou_texto: object) -> str:
    return get_settings().scrub(str(exc_ou_texto))[:300]


def _cliente() -> httpx.Client:
    settings = get_settings()
    if settings.spend_cap_usd <= 0:  # segunda tranca: o motor já barra antes
        raise NotCharged("gasto pago está desligado (FABRICA_SPEND_CAP_USD=0)")
    key = settings.secret("openai_api_key")
    if not key:
        raise NotCharged("falta a chave da OpenAI: preencha OPENAI_API_KEY no arquivo .env")
    return httpx.Client(headers={"Authorization": f"Bearer {key}"}, timeout=PRAZO_S)


def _proporcao_texto(texto: str) -> Fraction:
    try:
        w, h = (int(x) for x in str(texto).replace("x", ":").split(":"))
        return Fraction(w, h)
    except (ValueError, ZeroDivisionError):
        raise NotCharged(f"proporção '{texto}' não entendida; use algo como 9:16") from None


def tamanho_para(proporcao: Fraction, classe: str) -> tuple[int, int]:
    """Largura x altura aceitas pela API, o mais perto possível da proporção pedida."""
    alvo = min(max(float(proporcao), 1 / 3), 3.0)
    lado = LADO_MAIOR[classe]
    if alvo <= 1:
        altura, largura = lado, max(16, round(lado * alvo / 16) * 16)
    else:
        largura, altura = lado, max(16, round(lado / alvo / 16) * 16)
    pixels = largura * altura
    if pixels > MAX_PIXELS or pixels < MIN_PIXELS:
        fator = math.sqrt((MAX_PIXELS if pixels > MAX_PIXELS else MIN_PIXELS) / pixels)
        arredonda = math.floor if pixels > MAX_PIXELS else math.ceil
        largura = min(MAX_LADO, arredonda(largura * fator / 16) * 16)
        altura = min(MAX_LADO, arredonda(altura * fator / 16) * 16)
    return largura, altura


class _PedidoOpenAI(Pedido):
    """Na OpenAI as imagens vão como arquivos; os rótulos entram no texto da instrução."""

    def rotulos_texto(self) -> str:
        linhas = [f"Image {n} — {d}." for n, d in enumerate(self.descricoes, start=1)]
        return "Input images, in this order:\n" + "\n".join(linhas) if linhas else ""


class _OpenAIImagem(_Referencias):
    """Base comum. Trocar de modelo = mudar `modelo` (e os preços, se mudarem)."""

    id: str
    capacidade: str
    modelo = "gpt-image-2.6-sunburst"
    nome_modelo = "OpenAI GPT Image 2.6 Sunburst"
    metered = True
    externo = True
    usd_por_m_texto_entrada = 5.0
    usd_por_m_imagem_entrada = 8.0
    usd_por_m_imagem_saida = 30.0
    tamanho_padrao = "1K"
    # medium: melhor relação custo/qualidade segundo o R6 (no gpt-image-2, retrato custa
    # US$ 0,041 em medium contra US$ 0,165 em high e US$ 0,005 em low, fraco para rosto).
    qualidade_padrao = "medium"
    max_total = 16
    classe_pedido = _PedidoOpenAI
    nome_saida = "imagem"

    # ------------------------------------------------------------ parâmetros

    def _classe_tamanho(self, ctx: RunContext) -> str:
        for chave in ("tamanho", "resolucao"):
            valor = str(ctx.params.get(chave, "")).upper()
            if valor in LADO_MAIOR:
                return valor
        if ctx.params.get("tamanho"):
            raise NotCharged(
                f"tamanho de imagem '{ctx.params['tamanho']}' não existe; use "
                + ", ".join(LADO_MAIOR)
            )
        return self.tamanho_padrao

    def _qualidade(self, ctx: RunContext) -> str:
        # Ordem: parâmetro da etapa > qualidade fixada na linha do catálogo > padrão.
        escolhida = ctx.params.get("qualidade") or ctx.entry.get("qualidade")
        valor = str(escolhida or self.qualidade_padrao).lower()
        if valor not in QUALIDADES:
            raise NotCharged(f"qualidade '{valor}' não existe; use " + ", ".join(QUALIDADES))
        return valor

    def _proporcao(self, ctx: RunContext, base: Path | None) -> dict[str, Any]:
        """Proporção alvo e, quando há imagem base, o tamanho dela (para ajustar no fim)."""
        if ctx.params.get("proporcao"):
            return {"alvo": _proporcao_texto(str(ctx.params["proporcao"])), "base": None}
        if base is None:
            return {"alvo": Fraction(9, 16), "base": None}
        largura, altura = tamanho_da_imagem(base)
        return {"alvo": Fraction(largura, altura), "base": (largura, altura)}

    def _tamanho_estimado(self, ctx: RunContext) -> tuple[int, int]:
        """Tamanho que será pedido, sem montar o pedido (para a estimativa)."""
        classe = self._classe_tamanho(ctx)
        if ctx.params.get("proporcao"):
            alvo = _proporcao_texto(str(ctx.params["proporcao"]))
        else:
            base = ctx.inputs.get("quadro") or ctx.inputs.get("imagem")
            if isinstance(base, Path) and base.exists():
                alvo = Fraction(*tamanho_da_imagem(base))
            else:
                alvo = Fraction(9, 16)
        return tamanho_para(alvo, classe)

    # ------------------------------------------------------------ custo

    def _imagens_de_entrada(self, ctx: RunContext) -> int:
        return sum(
            len(v) if isinstance(v, list) else 1
            for nome, v in ctx.inputs.items()
            if nome != "roteiro"  # texto (JSON do roteiro), não vai como imagem
        )

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        qualidade = self._qualidade(ctx)
        largura, altura = self._tamanho_estimado(ctx)
        chave = "max" if qualidade == "auto" else qualidade
        tokens_saida = math.ceil(
            TOKENS_RETRATO_1024x1536[chave] * (largura * altura) / PIXELS_RETRATO
        )
        entradas = self._imagens_de_entrada(ctx)
        saida_usd = tokens_saida * self.usd_por_m_imagem_saida / 1e6
        entrada_usd = entradas * TOKENS_POR_IMAGEM_ENTRADA * self.usd_por_m_imagem_entrada / 1e6
        custo = saida_usd + entrada_usd + MARGEM_TEXTO_USD
        return round(custo, 4), {
            "tamanho": f"{largura}x{altura}",
            "qualidade": qualidade,
            "tokens_saida_estimados": tokens_saida,
            "imagens_de_entrada": entradas,
            "base": (
                "preço por imagem não publicado para o gpt-image-2.6: tokens de saída da "
                "tabela oficial dos modelos GPT Image anteriores (1024x1536: low 408, medium "
                "1584, high 6240), proporcional aos pixels, x US$ 30/1M; xhigh = 2x high e "
                "max = 4x high são suposição; cada imagem de entrada estimada em 2000 tokens "
                "x US$ 8/1M (medido ~920); + US$ 0,005 de texto"
            ),
            "tabela_de": PRECOS_EM,
        }

    @staticmethod
    def _uso_incompleto(uso: dict[str, Any]) -> str | None:
        """Por que o uso informado NÃO serve como custo medido (None = serve)."""
        if not uso:
            return "a OpenAI não informou o uso"
        faltando = [c for c in ("input_tokens", "output_tokens") if uso.get(c) is None]
        if faltando:
            return f"o uso informado veio sem {', '.join(faltando)}"
        saida = uso.get("output_tokens_details") or {}
        imagem = saida.get("image_tokens", uso.get("output_tokens"))
        if not int(imagem or 0):
            return "o uso informado veio com zero tokens de imagem na saída"
        return None

    def _custo_pelo_uso(self, uso: dict[str, Any]) -> tuple[float, dict[str, Any]]:
        entrada = uso.get("input_tokens_details") or {}
        saida = uso.get("output_tokens_details") or {}
        total_entrada = int(uso.get("input_tokens") or 0)
        img_entrada = int(entrada.get("image_tokens") or 0)
        txt_entrada = int(entrada.get("text_tokens") or max(0, total_entrada - img_entrada))
        total_saida = int(uso.get("output_tokens") or 0)
        # Sem detalhe, toda a saída conta como imagem (o preço mais alto).
        img_saida = int(saida.get("image_tokens") or total_saida)
        txt_saida = max(0, total_saida - img_saida)
        usd = (
            txt_entrada * self.usd_por_m_texto_entrada
            + img_entrada * self.usd_por_m_imagem_entrada
            + (img_saida + txt_saida) * self.usd_por_m_imagem_saida
        ) / 1e6
        return round(usd, 6), {
            "tokens_texto_entrada": txt_entrada,
            "tokens_imagem_entrada": img_entrada,
            "tokens_imagem_saida": img_saida,
            "tokens_texto_saida": txt_saida,
        }

    # ------------------------------------------------------------ pedido

    def _conferir_limites(self, pedido: Pedido) -> None:
        total = len(pedido.rotulos)
        if total > self.max_total:
            raise NotCharged(
                f"o {self.nome_modelo} aceita até {self.max_total} imagens por pedido; foram "
                f"{total}. Tire algumas referências e tente de novo."
            )

    def pedido(self, ctx: RunContext) -> dict[str, Any]:
        """Tudo o que vai ser enviado (sem a chave) e o resumo honesto para o registro."""
        pedido, proporcao = self._montar(ctx)
        self._conferir_limites(pedido)
        prompt = self._prompt(ctx, pedido)
        if ctx.note:
            prompt += f" Correction requested: {ctx.note}"
        assert isinstance(pedido, _PedidoOpenAI)
        if rotulos := pedido.rotulos_texto():
            prompt = f"{prompt}\n\n{rotulos}"
        largura, altura = tamanho_para(proporcao["alvo"], self._classe_tamanho(ctx))
        campos = {
            "model": self.modelo,
            "prompt": prompt,
            "size": f"{largura}x{altura}",
            "quality": self._qualidade(ctx),
            "output_format": "png",
            "n": "1",
        }
        return {
            "campos": campos,
            "arquivos": list(
                zip(pedido.arquivos, [r["tipo"] for r in pedido.rotulos], strict=True)
            ),
            "base": proporcao["base"],
            "resumo": {
                "prompt": prompt,
                "imagens": pedido.rotulos,
                "tamanho": campos["size"],
                "qualidade": campos["quality"],
                "proporcao": str(proporcao["alvo"]).replace("/", ":"),
            },
        }

    def _chamar(self, envio: dict[str, Any]) -> dict[str, Any]:
        client = _cliente()
        try:
            try:
                if envio["arquivos"]:
                    arquivos = [
                        ("image[]", (path.name, path.read_bytes(), tipo))
                        for path, tipo in envio["arquivos"]
                    ]
                    response = client.post(f"{BASE}/edits", data=envio["campos"], files=arquivos)
                else:
                    corpo = dict(envio["campos"], n=1)
                    response = client.post(f"{BASE}/generations", json=corpo)
            except httpx.ConnectError as exc:
                raise NotCharged(f"não consegui falar com a OpenAI: {_texto(exc)}") from None
            except httpx.TimeoutException:
                raise ProviderError(
                    f"a OpenAI não respondeu em {PRAZO_S // 60} minutos; não sei se ela gerou "
                    "a imagem (a reserva de custo fica)"
                ) from None
            except httpx.HTTPError as exc:
                raise ProviderError(
                    "a conexão caiu ao mandar o pedido; não sei se a OpenAI recebeu "
                    f"(a reserva fica): {_texto(exc)}"
                ) from None
        finally:
            client.close()
        self._conferir_status(response)
        try:
            body = response.json()
        except ValueError:
            raise ProviderError("a OpenAI respondeu num formato inesperado") from None
        return body if isinstance(body, dict) else {}

    def _conferir_status(self, response: httpx.Response) -> None:
        code = response.status_code
        if code < 400:
            return
        try:
            body = response.json()
            erro = body.get("error") or {}
        except (ValueError, AttributeError):
            body, erro = {}, {}
        if not isinstance(erro, dict):
            erro = {"message": str(erro)}
        motivo = _texto(erro.get("message") or erro.get("code") or response.text)
        codigo = str(erro.get("code") or "")
        if code == 401:
            raise NotCharged(
                "a OpenAI não aceitou a chave OPENAI_API_KEY (erro 401). Confira a chave no "
                f".env (ela pode ter sido apagada ou trocada no site da OpenAI): {motivo}"
            )
        if "verif" in motivo.lower():
            raise NotCharged(
                "a OpenAI exige que a organização seja verificada para usar o modelo de imagem "
                f"(erro {code}). Entre em https://platform.openai.com/settings/organization/"
                "general, clique em 'Verify Organization' e siga os passos (documento com "
                "foto); a liberação pode levar alguns minutos. Depois tente de novo."
            )
        # A OpenAI avisa "sem crédito" de mais de um jeito (visto em 2026-12-10: 429 sem o
        # código insufficient_quota, só com "You have no credits remaining").
        sem_saldo = codigo in ("insufficient_quota", "billing_hard_limit_reached") or any(
            trecho in motivo.lower()
            for trecho in ("no credits remaining", "add credits", "exceeded your current quota")
        )
        if code == 429 and sem_saldo:
            raise NotCharged(
                "a conta da OpenAI está sem saldo (erro 429, sem crédito). Ponha "
                "crédito em https://platform.openai.com/settings/organization/billing e "
                "tente de novo. Nada foi cobrado."
            )
        if code == 429:
            raise NotCharged(
                "a OpenAI recusou por limite de uso (erro 429: pedidos demais por minuto). "
                f"Espere alguns minutos e tente de novo: {motivo}"
            )
        if codigo == "moderation_blocked":
            detalhes = erro.get("moderation_details") or body.get("moderation_details") or {}
            etapa = str(detalhes.get("moderation_stage") or "unknown")
            categorias = ", ".join(str(c) for c in detalhes.get("categories") or []) or "—"
            texto = (
                f"o pedido foi recusado pela política de conteúdo da OpenAI (etapa: {etapa}; "
                f"categorias: {categorias}; motivo: {motivo}). Mude a instrução ou as imagens."
            )
            if etapa == "input":
                raise NotCharged(texto + " Recusa na entrada: nada foi gerado.")
            raise ProviderError(
                texto + " A recusa veio depois da geração e a documentação não garante que "
                "seja gratuita, então a reserva de custo fica."
            )
        if 400 <= code < 500:
            raise NotCharged(f"a OpenAI recusou o pedido (erro {code}): {motivo}")
        raise ProviderError(
            f"a OpenAI falhou do lado dela (erro {code}); pode ter cobrado, a reserva fica: "
            f"{motivo}"
        )

    def _imagem_da_resposta(self, body: dict[str, Any]) -> bytes:
        for item in body.get("data") or []:
            if isinstance(item, dict) and item.get("b64_json"):
                return base64.b64decode(item["b64_json"])
        raise ProviderError(
            "a OpenAI respondeu sem imagem. Tente de novo ou reescreva a instrução; a reserva "
            "de custo fica."
        )

    # ------------------------------------------------------------ proporção

    def _ajustar(self, out: Path, base: tuple[int, int] | None) -> dict[str, Any]:
        """Recorte central + escala para a resolução da imagem base, se a proporção diferir."""
        if base is None:
            return {"feito": "nenhum (sem imagem base)"}
        largura, altura = tamanho_da_imagem(out)
        bw, bh = base
        if largura * bh == bw * altura:
            return {"feito": "nenhum (proporção já igual à da imagem base)",
                    "gerada": f"{largura}x{altura}"}  # fmt: skip
        if largura * bh > bw * altura:  # gerada mais larga: corta as laterais
            cw, ch = round(altura * bw / bh / 2) * 2, altura
        else:  # gerada mais alta: corta em cima e embaixo
            cw, ch = largura, round(largura * bh / bw / 2) * 2
        bruta = out.with_name(f"{out.stem}_gerada{out.suffix}")
        out.replace(bruta)
        ffmpeg.filter_image(bruta, out, f"crop={cw}:{ch},scale={bw}:{bh}:flags=lanczos")
        return {
            "feito": "recorte central + escala para a resolução da imagem base",
            "gerada": f"{largura}x{altura}",
            "recorte": f"{cw}x{ch}",
            "final": f"{bw}x{bh}",
            "arquivo_gerado": bruta.name,
        }

    # ------------------------------------------------------------ execução

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != self.capacidade:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        ctx.workdir.mkdir(parents=True, exist_ok=True)
        estimativa, base_estimativa = self.estimate_cost(ctx)
        envio = self.pedido(ctx)
        resumo = envio["resumo"]
        started = time.monotonic()
        body = self._chamar(envio)
        dados = self._imagem_da_resposta(body)
        elapsed = time.monotonic() - started
        out = ctx.workdir / f"{self.nome_saida}.png"
        out.write_bytes(dados)
        ajuste = self._ajustar(out, envio["base"])
        uso = body.get("usage") or {}
        cost_basis: dict[str, Any] = {
            "plano": "OpenAI API pago por uso",
            "tabela_de": PRECOS_EM,
            "observacao": "preço por imagem não publicado para o gpt-image-2.6",
            "precos_por_m_tokens_usd": {
                "texto_entrada": self.usd_por_m_texto_entrada,
                "imagem_entrada": self.usd_por_m_imagem_entrada,
                "imagem_saida": self.usd_por_m_imagem_saida,
            },
            "estimativa_tabela_usd": estimativa,
            "estimativa": base_estimativa,
            "marca_dagua": "C2PA e SynthID (segundo a central de ajuda da OpenAI)",
            "espera_s": round(elapsed, 1),
            "modelo_respondeu": body.get("model") or self.modelo,
            "ajuste_de_proporcao": ajuste,
            **resumo,
        }
        falta = self._uso_incompleto(uso)
        if not falta:
            real, detalhe = self._custo_pelo_uso(uso)
            cost_basis |= {
                "tipo": TIPO_CUSTO_MEDIDO,
                "pelo_uso_usd": real,
                "uso": detalhe,
                "custo_medido": True,
            }
            custo = real
        else:
            # Uso faltando ou com saída zero: "medir" assim contaria só a entrada (centavos
            # de menos). Fica a estimativa, e o motivo.
            cost_basis["tipo"] = f"estimado pela tabela: {falta}"
            if uso:
                cost_basis["uso_informado"] = uso
            custo = estimativa
        return RunResult(
            outputs={"imagem": out},
            evidence=Evidence.GENERATIVE,
            model=self.nome_modelo,
            model_version=(f"openai:{self.modelo} · {resumo['tamanho']} · {resumo['qualidade']}"),
            cost_usd=round(custo, 4),
            cost_basis=cost_basis,
        )


class OpenAIImagem(Gerar, _OpenAIImagem):
    """Texto → imagem (vertical 9:16 por padrão). Aceita referências opcionais por papel."""

    id = "openai-imagem"


class OpenAIQuadro(Quadro, _OpenAIImagem):
    """Quadro-chave por referência (entradas e parâmetros em `Quadro`)."""

    id = "openai-quadro"


class OpenAIEdicao(Edicao, _OpenAIImagem):
    """Edição: imagem + referências por papel + instrução → mesma imagem com a troca pedida."""

    id = "openai-edicao"

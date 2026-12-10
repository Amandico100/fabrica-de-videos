"""Imagem por referência no WaveSpeed: quadro-chave de centavos e poses da ficha.

Mesmas entradas, parâmetros e montagem do pedido dos provedores de imagem da OpenAI e do
Gemini (ver `_imagem_por_referencia`: papéis, ordem das imagens, regra dos dentes). Trocar um
pelo outro em `provider_overrides` não muda receita nenhuma. O envio dos arquivos, o preço, o
pedido único e a espera com repetição são os do `wavespeed` (vídeo): nada é reescrito aqui.

São PAGOS (`metered = True`) e mandam imagem para fora desta máquina (`externo = True`).
Esquemas conferidos na listagem `GET /api/v3/models` e preços na consulta gratuita
`POST /api/v3/model/price` em 2026-12-10 (nenhuma imagem foi gerada):

- `wavespeed-ai/flux-2-klein-9b/edit`: `prompt`, `images` (1 a 3), `seed`, `size` ("L*A",
  256 a 2048). US$ 0,016 por imagem, igual com 1 ou 3 referências e em qualquer tamanho;
- `pruna-ai/p-image/edit`: `prompt`, `images` (1 a 5), `aspect_ratio` (1:1, 16:9, 9:16, 4:3,
  3:4, 3:2, 2:3), `output_format`, `seed`. US$ 0,010 por imagem, igual com 1 ou 5 referências;
- `bytedance/seedream-v5.5/edit`: `prompt`, `images` (até 10), `aspect_ratio`, `resolution`
  (1k, 1.5k, 2k, 3k), `output_format`. Sem semente. Preço cheio = base da resolução + US$ 0,008
  por imagem de entrada (1k: 0,028 com 1, 0,044 com 3, 0,100 com 10); desconto do dia de 5%;
- `google/nano-banana-3/edit`: `prompt`, `images` (até 14), `aspect_ratio`, `resolution`
  (1k, 2k, 4k, 8k), `output_format`. Sem semente. Preço cheio = base da resolução + US$ 0,005
  por imagem (1k: 0,055 com 1, 0,065 com 3, 0,120 com 14); desconto do dia de 10%.

A estimativa (antes da chamada, sem rede) é o preço CHEIO da tabela; o custo registrado é o
que a consulta de preço devolver para a entrada real (com desconto), ou a tabela se ela falhar.
"""

from __future__ import annotations

import time
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fabrica.db import Evidence
from fabrica.providers import wavespeed
from fabrica.providers._imagem_por_referencia import Gerar, Pedido, Quadro, _Referencias
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult, seed_for
from fabrica.providers.openai_identidade import OpenAIIdentidade
from fabrica.providers.openai_imagem import _OpenAIImagem, _PedidoOpenAI

PRECOS_EM = "2026-12-10"
PRAZO_S = 600  # imagem sai em segundos; 10 minutos já é sinal de fila travada
LADO_MAIOR_SIZE = 1536  # para os modelos que pedem `size` em pixels (máximo 2048)
EXTENSOES = {".png", ".jpg", ".jpeg", ".webp"}


def _mais_proxima(alvo: Fraction, opcoes: tuple[str, ...]) -> str:
    def distancia(p: str) -> float:
        w, h = (int(x) for x in p.split(":"))
        return abs(w / h - float(alvo))

    return min(opcoes, key=distancia)


def _size(alvo: Fraction) -> str:
    """Tamanho no formato L*A, lado maior em 1536 px, múltiplos de 16, entre 256 e 2048."""
    razao = min(max(float(alvo), 1 / 8), 8.0)
    if razao <= 1:
        altura, largura = LADO_MAIOR_SIZE, round(LADO_MAIOR_SIZE * razao / 16) * 16
    else:
        largura, altura = LADO_MAIOR_SIZE, round(LADO_MAIOR_SIZE / razao / 16) * 16
    return f"{max(256, largura)}*{max(256, altura)}"


class _WaveSpeedImagem(_Referencias):
    """Base comum. Um modelo novo = uma subclasse com o caminho, os limites e o preço."""

    id: str
    capacidade: str
    modelo: str  # caminho na API do WaveSpeed
    nome_modelo: str
    metered = True
    externo = True
    max_total: int
    max_personagens: int
    alternativa = ""  # sugestão quando o pedido passa do limite de imagens
    classe_pedido = _PedidoOpenAI  # imagens por endereço; os rótulos vão no texto
    nome_saida = "imagem"
    # Formato do pedido
    proporcoes: tuple[str, ...] = ()  # valores aceitos em `aspect_ratio` (vazio = não manda)
    usa_size = False  # manda `size` em pixels
    aceita_semente = False
    formato_saida = ""  # `output_format`, quando o modelo aceita
    # Preço cheio da tabela: fixo, ou base por resolução + valor por imagem de entrada
    usd_fixo = 0.0
    resolucoes: dict[str, float] = {}
    resolucao_padrao = "1k"
    usd_por_imagem_entrada = 0.0

    # Mesmo cálculo de proporção e mesmo ajuste final da OpenAI (funções sem estado).
    _proporcao = _OpenAIImagem._proporcao
    _ajustar = _OpenAIImagem._ajustar

    # ------------------------------------------------------------ entradas

    def _resolucao(self, ctx: RunContext) -> str:
        if not self.resolucoes:
            return ""
        for chave in ("tamanho", "resolucao"):
            valor = str(ctx.params.get(chave, "")).lower()
            if valor in self.resolucoes:
                return valor
        if ctx.params.get("tamanho"):
            raise NotCharged(
                f"tamanho de imagem '{ctx.params['tamanho']}' não existe no {self.nome_modelo}; "
                "use " + ", ".join(self.resolucoes)
            )
        return self.resolucao_padrao

    def _cortar_ficha(self, ctx: RunContext) -> tuple[RunContext, list[str]]:
        """Ficha com mais imagens do que o modelo aceita: ficam as primeiras.

        A receita manda `personagens` em ordem de prioridade (a 1ª é a principal, igual a
        `personagem`). As cortadas ficam registradas na tentativa.
        """
        personagens = ctx.inputs.get("personagens")
        if not isinstance(personagens, list) or len(personagens) <= self.max_personagens:
            return ctx, []
        manter = personagens[: self.max_personagens]
        inputs = dict(ctx.inputs)
        if len(manter) == 1:
            inputs.pop("personagens")
            inputs.setdefault("personagem", manter[0])
        else:
            inputs["personagens"] = manter
        return replace(ctx, inputs=inputs), [p.name for p in personagens[self.max_personagens :]]

    def _contar_imagens(self, ctx: RunContext) -> int:
        total = 0
        for nome, valor in ctx.inputs.items():
            if nome == "roteiro" or (nome == "personagem" and "personagens" in ctx.inputs):
                continue  # roteiro é texto; com `personagens`, `personagem` não vai junto
            total += len(valor) if isinstance(valor, list) else 1
        return total

    # ------------------------------------------------------------ custo

    def _preco_tabela(self, imagens: int, resolucao: str) -> float:
        base = self.resolucoes[resolucao] if self.resolucoes else self.usd_fixo
        return base + imagens * self.usd_por_imagem_entrada

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        ctx, _ = self._cortar_ficha(ctx)
        imagens = min(self._contar_imagens(ctx), self.max_total)
        resolucao = self._resolucao(ctx)
        custo = self._preco_tabela(imagens, resolucao)
        base: dict[str, Any] = {
            "modelo_no_servico": self.modelo,
            "imagens_de_entrada": imagens,
            "usd_por_imagem_gerada": round(custo, 6),
            "base": "preço cheio da tabela do WaveSpeed (sem o desconto do dia)",
            "tabela_de": PRECOS_EM,
        }
        if resolucao:
            base["resolucao"] = resolucao
        return round(custo, 4), base

    # ------------------------------------------------------------ pedido

    def _campos(self, ctx: RunContext, alvo: Fraction) -> dict[str, Any]:
        campos: dict[str, Any] = {}
        if self.proporcoes:
            campos["aspect_ratio"] = _mais_proxima(alvo, self.proporcoes)
        if self.usa_size:
            campos["size"] = _size(alvo)
        if self.resolucoes:
            campos["resolution"] = self._resolucao(ctx)
        if self.formato_saida:
            campos["output_format"] = self.formato_saida
        if self.aceita_semente:
            campos["seed"] = seed_for(ctx, 7)
        return campos

    def pedido(self, ctx: RunContext) -> dict[str, Any]:
        """Tudo o que vai ser enviado (sem a chave) e o resumo honesto para o registro."""
        ctx, cortadas = self._cortar_ficha(ctx)
        pedido, proporcao = self._montar(ctx)
        total = len(pedido.rotulos)
        if total == 0:
            raise NotCharged(
                f"o {self.nome_modelo} edita a partir de imagens: mande pelo menos uma "
                "imagem de referência"
            )
        if total > self.max_total:
            outra = f" ou use {self.alternativa}" if self.alternativa else ""
            raise NotCharged(
                f"o {self.nome_modelo} aceita até {self.max_total} imagens por pedido; este "
                f"teria {total} (o quadro, o personagem, a expressão e as referências). Tire "
                f"{total - self.max_total} referência(s){outra} e tente de novo."
            )
        prompt = self._prompt(ctx, pedido)
        if ctx.note:
            prompt += f" Correction requested: {ctx.note}"
        assert isinstance(pedido, _PedidoOpenAI)
        if rotulos := pedido.rotulos_texto():
            prompt = f"{prompt}\n\n{rotulos}"
        campos = self._campos(ctx, proporcao["alvo"])
        return {
            "body": {"prompt": prompt, **campos},
            "arquivos": list(pedido.arquivos),
            "base": proporcao["base"],
            "cortadas": cortadas,
            "resumo": {
                "prompt": prompt,
                "imagens": pedido.rotulos,
                "campos": campos,
                "proporcao": str(proporcao["alvo"]).replace("/", ":"),
            },
        }

    def _novo_pedido(self, ctx: RunContext) -> Pedido:
        return self.classe_pedido(ctx.workdir)

    # ------------------------------------------------------------ execução

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != self.capacidade:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        ctx.workdir.mkdir(parents=True, exist_ok=True)
        estimativa, base_estimativa = self.estimate_cost(ctx)
        envio = self.pedido(ctx)
        started = time.monotonic()
        feito = wavespeed._gerar(
            self.modelo, envio["body"], {"images": envio["arquivos"]}, estimativa, PRAZO_S
        )
        sufixo = Path(urlparse(feito.url).path).suffix.lower()
        out = ctx.workdir / f"{self.nome_saida}{sufixo if sufixo in EXTENSOES else '.png'}"
        wavespeed._baixar(feito.url, out)
        ajuste = self._ajustar(out, envio["base"])
        cost_basis: dict[str, Any] = {
            "plano": "WaveSpeed pago por uso",
            "tipo": feito.tipo_do_custo,
            **feito.base_preco,
            "pedido_wavespeed": feito.task_id,
            "modelo_no_servico": self.modelo,
            "estimativa_tabela_usd": estimativa,
            "estimativa": base_estimativa,
            "espera_s": round(time.monotonic() - started, 1),
            "ajuste_de_proporcao": ajuste,
            **envio["resumo"],
        }
        if envio["cortadas"]:
            cost_basis["personagens_cortadas"] = envio["cortadas"]
        campos = envio["resumo"]["campos"]
        detalhe = campos.get("size") or campos.get("resolution") or campos.get("aspect_ratio")
        return RunResult(
            outputs={"imagem": out},
            evidence=Evidence.GENERATIVE,
            model=self.nome_modelo,
            model_version=f"wavespeed:{self.modelo}" + (f" · {detalhe}" if detalhe else ""),
            cost_usd=round(feito.custo_usd, 4),
            cost_basis=cost_basis,
        )


# ---------------------------------------------------------------- quadro-chave


class WaveSpeedQuadroKlein(Quadro, _WaveSpeedImagem):
    """FLUX.2 [klein] 9B Edit: o quadro-chave mais barato com identidade aceitável (R10)."""

    id = "wavespeed-quadro-klein"
    modelo = "wavespeed-ai/flux-2-klein-9b/edit"
    nome_modelo = "FLUX.2 [klein] 9B Edit (WaveSpeed)"
    max_total, max_personagens = 3, 1  # quadro + personagem + expressão
    alternativa = "o wavespeed-quadro-pruna (até 5 imagens)"
    usa_size = True
    aceita_semente = True
    usd_fixo = 0.016


class WaveSpeedQuadroPruna(Quadro, _WaveSpeedImagem):
    """Pruna P-Image Edit: o mais barato (US$ 0,01) e aceita até 5 imagens."""

    id = "wavespeed-quadro-pruna"
    modelo = "pruna-ai/p-image/edit"
    nome_modelo = "Pruna P-Image Edit (WaveSpeed)"
    max_total, max_personagens = 5, 2
    proporcoes = ("1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3")
    aceita_semente = True
    formato_saida = "png"
    usd_fixo = 0.010


# ---------------------------------------------------------------- ficha (custo de uma vez)


class _WaveSpeedIdentidade(Gerar, _WaveSpeedImagem):
    """Pose da ficha a partir do rosto-mestre (`referencia` vira `personagem`, como na OpenAI)."""

    capacidade = Cap.IMAGE_EDIT_IDENTITY
    nome_saida = "variacao"

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        return super().estimate_cost(OpenAIIdentidade._como_personagem(ctx))

    def pedido(self, ctx: RunContext) -> dict[str, Any]:
        return super().pedido(OpenAIIdentidade._como_personagem(ctx))

    def run(self, ctx: RunContext) -> RunResult:
        return super().run(OpenAIIdentidade._como_personagem(ctx))


class WaveSpeedIdentidadeSeedream(_WaveSpeedIdentidade):
    id = "wavespeed-identidade-seedream"
    modelo = "bytedance/seedream-v5.5/edit"
    nome_modelo = "Seedream 5.5 Edit (WaveSpeed)"
    max_total, max_personagens = 10, 10
    proporcoes = ("1:1", "1:2", "2:1", "1:3", "3:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4",
                  "9:16", "16:9", "9:21", "21:9")  # fmt: skip
    formato_saida = "png"
    resolucoes = {"1k": 0.020, "1.5k": 0.020, "2k": 0.035, "3k": 0.079}
    usd_por_imagem_entrada = 0.008


class WaveSpeedIdentidadeNanoBanana(_WaveSpeedIdentidade):
    id = "wavespeed-identidade-nanobanana"
    modelo = "google/nano-banana-3/edit"
    nome_modelo = "Nano Banana 3 Edit (WaveSpeed)"
    max_total, max_personagens = 14, 14
    proporcoes = ("1:1", "3:2", "2:3", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9",
                  "1:4", "4:1", "1:8", "8:1")  # fmt: skip
    formato_saida = "png"
    resolucoes = {"1k": 0.050, "2k": 0.070, "4k": 0.140}
    usd_por_imagem_entrada = 0.005

"""Editor de imagem por referência num "endpoint público" do RunPod (Nano Banana Pro Edit).

É o editor que a bancada provou para a imagem-base (R13, R15: prova14 e prova16, US$ 0,14 por
imagem, 50 a 150 s): agora dentro do motor, com as MESMAS entradas, parâmetros e montagem do
pedido dos provedores de imagem da OpenAI, do Gemini e do WaveSpeed (`_imagem_por_referencia`:
papéis, ordem das imagens, regra dos dentes). Trocar um pelo outro em `provider_overrides` não
muda receita nenhuma.

Como chama (R12, conferido na bancada `bancada/endpoint_runpod.py` em 2026-12-10):
- arquivos de entrada vão por endereço: envio gratuito do WaveSpeed (`/media/uploads`, guardado
  7 dias), o mesmo que a bancada usou;
- criar: `POST https://api.runpod.ai/v2/<endpoint>/run` com `{"input": {...}}`, UMA vez;
- consultar: `GET .../status/<id>` até `COMPLETED`/`FAILED`;
- resposta: `output.result` (endereço da imagem, baixar na hora) e `output.cost` (o custo
  COBRADO, em dólar: é o número registrado na tentativa).

PAGO (`metered = True`) e manda imagens para fora desta máquina (`externo = True`). Precisa de
RUNPOD_API_KEY e WAVESPEED_API_KEY no .env e de teto em FABRICA_SPEND_CAP_USD.

A camada de rede é `ApiEndpointHttp`; os testes trocam por um dublê (`api=` no construtor).
"""

from __future__ import annotations

import time
from fractions import Fraction
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlparse

import httpx

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.providers._imagem_por_referencia import Edicao, Gerar, Pedido, Quadro, _Referencias
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult
from fabrica.providers.openai_identidade import OpenAIIdentidade
from fabrica.providers.openai_imagem import _OpenAIImagem, _PedidoOpenAI

RUNPOD = "https://api.runpod.ai/v2"
RUNPOD_CONTA = "https://api.runpod.io/v2"
PRECOS_EM = "2026-12-10"
PRAZO_S = 900  # a bancada viu 50 a 150 s; 15 minutos já é fila travada
INTERVALO_S = 6.0
EXTENSOES = {".png", ".jpg", ".jpeg", ".webp"}
TIPO_CUSTO_COBRADO = "cobrado: output.cost devolvido pelo RunPod (conferir no extrato)"


def _texto(exc_ou_texto: object) -> str:
    return get_settings().scrub(str(exc_ou_texto))[:300]


def _esperar(segundos: float) -> None:  # separado para os testes não esperarem
    time.sleep(segundos)


class ApiEndpoint(Protocol):
    """O que o provedor precisa da rede. O dublê dos testes implementa o mesmo."""

    def saldo(self) -> float: ...
    def enviar(self, path: Path) -> str: ...
    def criar(self, endpoint: str, entrada: dict[str, Any]) -> str: ...
    def estado(self, endpoint: str, job_id: str) -> dict[str, Any]: ...
    def baixar(self, url: str, destino: Path) -> Path: ...


class ApiEndpointHttp:
    """Rede de verdade: RunPod (pedido, estado, saldo) + envio gratuito do WaveSpeed."""

    def __init__(self) -> None:
        settings = get_settings()
        if settings.spend_cap_usd <= 0:  # segunda tranca: o motor já barra antes
            raise NotCharged("gasto pago está desligado (FABRICA_SPEND_CAP_USD=0)")
        chave = settings.secret("runpod_api_key")
        if not chave:
            raise NotCharged("falta a chave do RunPod: preencha RUNPOD_API_KEY no arquivo .env")
        if not settings.secret("wavespeed_api_key"):
            raise NotCharged(
                "falta a chave do WaveSpeed (usada só para o envio gratuito das imagens): "
                "preencha WAVESPEED_API_KEY no arquivo .env"
            )
        self._cabecalho = {"Authorization": f"Bearer {chave}"}

    def _cliente(self) -> httpx.Client:
        return httpx.Client(headers=self._cabecalho, timeout=120)

    def saldo(self) -> float:
        with self._cliente() as cliente:
            resposta = cliente.get(f"{RUNPOD_CONTA}/billing/balance")
        if resposta.status_code >= 400:
            raise NotCharged(
                f"não consegui ler o saldo do RunPod (erro {resposta.status_code}); nada foi "
                "pedido. Confira a chave RUNPOD_API_KEY e tente de novo."
            )
        return float(resposta.json()["balanceAmount"])

    def enviar(self, path: Path) -> str:
        from fabrica.providers import wavespeed

        with wavespeed._cliente() as cliente:
            return wavespeed._enviar_arquivo(cliente, path)

    def criar(self, endpoint: str, entrada: dict[str, Any]) -> str:
        try:
            with self._cliente() as cliente:
                resposta = cliente.post(f"{RUNPOD}/{endpoint}/run", json={"input": entrada})
        except httpx.ConnectError as exc:
            raise NotCharged(f"não consegui falar com o RunPod: {_texto(exc)}") from None
        except httpx.HTTPError as exc:
            raise ProviderError(
                "a conexão caiu ao criar o pedido no RunPod; não sei se ele recebeu (a reserva "
                f"de custo fica): {_texto(exc)}"
            ) from None
        if 400 <= resposta.status_code < 500:
            raise NotCharged(
                f"o RunPod recusou o pedido (erro {resposta.status_code}): {_texto(resposta.text)}"
            )
        if resposta.status_code >= 500:
            raise ProviderError(
                f"o RunPod falhou ao criar o pedido (erro {resposta.status_code}); a reserva fica"
            )
        job_id = str((resposta.json() or {}).get("id") or "")
        if not job_id:
            raise ProviderError("o RunPod aceitou o pedido mas não devolveu o número dele")
        return job_id

    def estado(self, endpoint: str, job_id: str) -> dict[str, Any]:
        with self._cliente() as cliente:
            resposta = cliente.get(f"{RUNPOD}/{endpoint}/status/{job_id}")
        if resposta.status_code in (429, 500, 502, 503, 504):
            return {"status": "IN_QUEUE", "transitorio": resposta.status_code}
        resposta.raise_for_status()
        corpo = resposta.json()
        return corpo if isinstance(corpo, dict) else {}

    def baixar(self, url: str, destino: Path) -> Path:
        with httpx.stream("GET", url, timeout=600, follow_redirects=True) as resposta:
            resposta.raise_for_status()
            with destino.open("wb") as handle:
                for pedaco in resposta.iter_bytes():
                    handle.write(pedaco)
        return destino


def _mais_proxima(alvo: Fraction, opcoes: tuple[str, ...]) -> str:
    def distancia(p: str) -> float:
        w, h = (int(x) for x in p.split(":"))
        return abs(w / h - float(alvo))

    return min(opcoes, key=distancia)


class _RunPodEndpointImagem(_Referencias):
    """Base comum. Outro modelo de endpoint público = subclasse com endpoint, limites e preço."""

    id: str
    capacidade: str
    endpoint = "nano-banana-pro-edit"
    nome_modelo = "Nano Banana Pro Edit (endpoint público do RunPod)"
    metered = True
    externo = True
    max_total = 14
    classe_pedido = _PedidoOpenAI  # imagens por endereço; os rótulos vão no texto
    nome_saida = "imagem"
    proporcoes = ("1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9")
    # Tabela do R12 (US$ por imagem): 1K e 2K custam o mesmo, então o padrão é 2K.
    resolucoes = {"1k": 0.14, "2k": 0.14, "4k": 0.24}
    resolucao_padrao = "2k"

    _proporcao = _OpenAIImagem._proporcao
    _ajustar = _OpenAIImagem._ajustar

    def __init__(self, api: ApiEndpoint | None = None) -> None:
        self._api_fixa = api

    def _api(self) -> ApiEndpoint:
        return self._api_fixa or ApiEndpointHttp()

    # ------------------------------------------------------------ entradas e custo

    def _resolucao(self, ctx: RunContext) -> str:
        for chave in ("tamanho", "resolucao"):
            valor = str(ctx.params.get(chave, "")).lower()
            if valor in self.resolucoes:
                return valor
        if ctx.params.get("tamanho"):
            raise NotCharged(
                f"tamanho de imagem '{ctx.params['tamanho']}' não existe no {self.nome_modelo}; "
                "use " + ", ".join(self.resolucoes)
            )
        return str(ctx.entry.get("resolucao") or self.resolucao_padrao)

    def _contexto(self, ctx: RunContext) -> RunContext:
        return ctx

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        ctx = self._contexto(ctx)
        resolucao = self._resolucao(ctx)
        custo = self.resolucoes[resolucao]
        return custo, {
            "endpoint": self.endpoint,
            "resolucao": resolucao,
            "usd_por_imagem": custo,
            "base": "tabela do endpoint público do RunPod (R12); igual com 1 ou 14 imagens",
            "tabela_de": PRECOS_EM,
        }

    # ------------------------------------------------------------ pedido

    def _novo_pedido(self, ctx: RunContext) -> Pedido:
        return self.classe_pedido(ctx.workdir)

    def pedido(self, ctx: RunContext) -> dict[str, Any]:
        """Tudo o que vai ser enviado (sem chave nem endereço) e o resumo para o registro."""
        ctx = self._contexto(ctx)
        pedido, proporcao = self._montar(ctx)
        total = len(pedido.rotulos)
        if total == 0:
            raise NotCharged(
                f"o {self.nome_modelo} edita a partir de imagens: mande pelo menos uma imagem "
                "de referência"
            )
        if total > self.max_total:
            raise NotCharged(
                f"o {self.nome_modelo} aceita até {self.max_total} imagens por pedido; este "
                f"teria {total}. Tire {total - self.max_total} referência(s) e tente de novo."
            )
        prompt = self._prompt(ctx, pedido)
        if ctx.note:
            prompt += f" Correction requested: {ctx.note}"
        assert isinstance(pedido, _PedidoOpenAI)
        if rotulos := pedido.rotulos_texto():
            prompt = f"{prompt}\n\n{rotulos}"
        campos = {
            "aspect_ratio": _mais_proxima(proporcao["alvo"], self.proporcoes),
            "resolution": self._resolucao(ctx),
            "output_format": "png",
            "enable_safety_checker": True,
        }
        return {
            "campos": {"prompt": prompt, **campos},
            "arquivos": list(pedido.arquivos),
            "base": proporcao["base"],
            "resumo": {
                "prompt": prompt,
                "imagens": pedido.rotulos,
                "campos": campos,
                "proporcao": str(proporcao["alvo"]).replace("/", ":"),
            },
        }

    # ------------------------------------------------------------ execução

    def _aguardar(self, api: ApiEndpoint, job_id: str) -> dict[str, Any]:
        inicio = time.monotonic()
        while time.monotonic() - inicio < PRAZO_S:
            try:
                corpo = api.estado(self.endpoint, job_id)
            except (httpx.HTTPError, ValueError):
                corpo = {"status": "IN_QUEUE", "transitorio": "rede"}
            if str(corpo.get("status")) in ("COMPLETED", "FAILED", "CANCELLED", "TIMED_OUT"):
                return corpo
            _esperar(INTERVALO_S)
        raise ProviderError(
            f"o RunPod não terminou em {PRAZO_S // 60} minutos. O pedido {job_id} pode ainda "
            "terminar e ser cobrado (a reserva fica); consulte-o pelo número antes de pedir de "
            "novo."
        )

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != self.capacidade:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        ctx.workdir.mkdir(parents=True, exist_ok=True)
        estimativa, base_estimativa = self.estimate_cost(ctx)
        envio = self.pedido(ctx)
        api = self._api()
        saldo = api.saldo()
        if saldo < estimativa:
            raise NotCharged(
                f"o saldo do RunPod (US$ {saldo:.2f}) não cobre esta imagem (US$ "
                f"{estimativa:.2f}). Ponha crédito no RunPod e tente de novo. Nada foi pedido."
            )
        try:
            enderecos = [api.enviar(path) for path in envio["arquivos"]]
        except ProviderError as exc:  # o envio é gratuito: nada foi cobrado ainda
            raise NotCharged(f"não consegui enviar as imagens: {exc}") from None
        except httpx.HTTPError as exc:
            raise NotCharged(f"não consegui enviar as imagens: {_texto(exc)}") from None
        entrada = dict(envio["campos"], images=enderecos)
        started = time.monotonic()
        job_id = api.criar(self.endpoint, entrada)
        corpo = self._aguardar(api, job_id)
        elapsed = time.monotonic() - started
        estado = str(corpo.get("status"))
        saida = corpo.get("output") if isinstance(corpo.get("output"), dict) else {}
        if estado != "COMPLETED":
            erro = _texto(corpo.get("error") or saida or estado)
            raise ProviderError(
                f"o RunPod não gerou a imagem (estado {estado}, pedido {job_id}): {erro}. A "
                "documentação não garante que a falha seja grátis, então a reserva fica."
            )
        url = saida.get("result") or saida.get("image_url")
        if not url:
            raise ProviderError(
                f"o RunPod terminou o pedido {job_id} sem imagem; a reserva de custo fica"
            )
        sufixo = Path(urlparse(str(url)).path).suffix.lower()
        out = ctx.workdir / f"{self.nome_saida}{sufixo if sufixo in EXTENSOES else '.png'}"
        try:
            api.baixar(str(url), out)
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"a imagem foi gerada (pedido {job_id}, cobrada) mas o download falhou: "
                f"{_texto(exc)}. O endereço vale 7 dias.",
                custo_parcial_usd=_custo(saida.get("cost")),
            ) from None
        ajuste = self._ajustar(out, envio["base"])
        cobrado = _custo(saida.get("cost"))
        cost_basis: dict[str, Any] = {
            "plano": "endpoint público do RunPod, pago por chamada (saldo do RunPod)",
            "endpoint": self.endpoint,
            "pedido_runpod": job_id,
            "estimativa_tabela_usd": estimativa,
            "estimativa": base_estimativa,
            "saldo_antes_usd": round(saldo, 4),
            "espera_s": round(elapsed, 1),
            "tempo_execucao_ms": corpo.get("executionTime"),
            "espera_fila_ms": corpo.get("delayTime"),
            "envio_das_imagens": "envio gratuito do WaveSpeed (endereço vale 7 dias)",
            "ajuste_de_proporcao": ajuste,
            **envio["resumo"],
        }
        if cobrado is not None and cobrado > 0:
            cost_basis |= {"tipo": TIPO_CUSTO_COBRADO, "custo_medido": True,
                           "cobrado_usd": cobrado}  # fmt: skip
            custo = cobrado
        else:
            cost_basis["tipo"] = "estimado pela tabela: o RunPod não devolveu output.cost"
            custo = estimativa
        campos = envio["resumo"]["campos"]
        return RunResult(
            outputs={"imagem": out},
            evidence=Evidence.GENERATIVE,
            model=self.nome_modelo,
            model_version=f"runpod:{self.endpoint} · {campos['resolution']} · "
            f"{campos['aspect_ratio']}",
            cost_usd=round(custo, 4),
            cost_basis=cost_basis,
        )


def _custo(valor: Any) -> float | None:
    try:
        return round(float(valor), 6) if valor is not None else None
    except (TypeError, ValueError):
        return None


class RunPodNanoBananaProQuadro(Quadro, _RunPodEndpointImagem):
    """Imagem-base / quadro-chave por referência (entradas e parâmetros em `Quadro`)."""

    id = "runpod-nanobanana-pro-quadro"


class RunPodNanoBananaProEdicao(Edicao, _RunPodEndpointImagem):
    """Edição: imagem + referências por papel + instrução (entradas em `Edicao`)."""

    id = "runpod-nanobanana-pro-edicao"


class RunPodNanoBananaProIdentidade(Gerar, _RunPodEndpointImagem):
    """Pose da ficha a partir do rosto-mestre (`referencia` vira `personagem`, como na OpenAI)."""

    id = "runpod-nanobanana-pro-identidade"
    capacidade = Cap.IMAGE_EDIT_IDENTITY
    nome_saida = "variacao"

    def _contexto(self, ctx: RunContext) -> RunContext:
        return OpenAIIdentidade._como_personagem(ctx)

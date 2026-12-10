"""Provedores do WaveSpeed — os dois modelos abertos candidatos, por chamada, sem instalar nada.

Conta nova ganha US$ 1 de crédito e não pede cartão. São PAGOS (`metered = True`): crédito
grátis também é dinheiro que acaba, então o motor aplica o teto antes de cada chamada.
A chave vem de WAVESPEED_API_KEY no .env. Preços e formato da API conferidos na documentação
em 2026-12-09:

- cobrança pela duração do vídeo de ENTRADA, arredondada para cima, mínimo 3 s, máximo 120 s;
- 480p US$ 0,04 por segundo · 720p US$ 0,08 por segundo;
- envio de arquivo em dois passos (pede um endereço, depois manda os bytes);
- resultado por consulta: `completed` é sucesso; `failed`, `cancelled`, `timeout` e `deleted`
  são falha; qualquer outro estado é "ainda fazendo".

Robustez (docs/pesquisa/R10, seção 6, conferido em 2026-12-10):

- o POST que cria o pedido NUNCA é repetido (não há chave contra cobrança dupla); recusa por
  limite (429: conta sem recarga aceita 2 pedidos ao mesmo tempo e 5 por minuto) é "não cobrado";
- a CONSULTA do pedido já aceito repete em 429, 5xx e queda de rede, com espera crescente e
  respeitando `Retry-After`, até o prazo;
- todo erro depois do aceite leva o número do pedido (mensagem e `base_custo_parcial`), para
  retomar a consulta com `retomar(numero)` sem pagar de novo;
- o preço vem de `POST /api/v3/model/price` com a entrada real (já com o desconto do dia);
  se a consulta falhar, vale a tabela fixa. A estimativa antes da chamada é sempre a tabela.
"""

from __future__ import annotations

import math
import mimetypes
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult

BASE = "https://api.wavespeed.ai/api/v3"
PRECOS_EM = "2026-12-09"
PRAZO_S = 1800  # sem prazo, uma chamada travada pararia a fila inteira
INTERVALO_S = 3.0  # a documentação pede no mínimo 2 s entre consultas
ESPERA_ERRO_S, ESPERA_MAX_S = 2.0, 60.0  # espera crescente quando a consulta falha
FALHAS = {"failed", "cancelled", "timeout", "deleted"}
_dormir: Callable[[float], None] = time.sleep  # trocado nos testes


def _texto(exc_ou_texto: object) -> str:
    return get_settings().scrub(str(exc_ou_texto))[:300]


def _cliente() -> httpx.Client:
    settings = get_settings()
    if settings.spend_cap_usd <= 0:  # segunda tranca: o motor já barra antes
        raise NotCharged("gasto pago está desligado (FABRICA_SPEND_CAP_USD=0)")
    key = settings.secret("wavespeed_api_key")
    if not key:
        raise NotCharged(
            "falta a chave do WaveSpeed: preencha WAVESPEED_API_KEY no arquivo .env"
        )
    return httpx.Client(headers={"Authorization": f"Bearer {key}"}, timeout=120)


def _dados(response: httpx.Response, o_que: str) -> dict[str, Any]:
    """Corpo `data` de uma resposta, ou um erro que diz o que fazer."""
    if response.status_code == 401:
        raise NotCharged("o WaveSpeed não aceitou a chave WAVESPEED_API_KEY")
    if response.status_code >= 400:
        raise ProviderError(
            f"o WaveSpeed recusou {o_que} (erro {response.status_code}): {_texto(response.text)}"
        )
    body = response.json()
    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, dict):
        raise ProviderError(f"o WaveSpeed respondeu {o_que} num formato inesperado")
    return data


def _saldo(client: httpx.Client) -> float:
    return float(_dados(client.get(f"{BASE}/balance"), "a consulta de saldo").get("balance", 0))


def _enviar_arquivo(client: httpx.Client, path: Path) -> str:
    """Manda o arquivo para o WaveSpeed e devolve o endereço que o modelo vai ler."""
    tipo = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    pedido = client.post(
        f"{BASE}/media/uploads",
        json={"filename": path.name, "size": path.stat().st_size, "content_type": tipo},
    )
    data = _dados(pedido, "o envio do arquivo")
    upload = data.get("upload") or {}
    if not data.get("download_url") or not upload.get("url"):
        raise ProviderError("o WaveSpeed não devolveu o endereço de envio do arquivo")
    # O envio dos bytes vai para outro servidor e NÃO leva a nossa chave.
    with path.open("rb") as handle:
        sent = httpx.request(
            upload.get("method", "PUT"),
            upload["url"],
            headers=upload.get("headers") or {},
            content=handle,
            timeout=600,
        )
    if sent.status_code >= 400:
        raise ProviderError(f"o envio do arquivo falhou (erro {sent.status_code})")
    return str(data["download_url"])


def _retry_after(response: httpx.Response) -> float:
    try:
        return max(0.0, float(response.headers.get("retry-after", "")))
    except ValueError:
        return 0.0


def _como_retomar(task_id: str) -> str:
    return (
        f"para retomar sem pagar de novo, consulte o pedido {task_id} "
        f"(fabrica.providers.wavespeed.retomar('{task_id}'))"
    )


def _esperar(
    client: httpx.Client, task_id: str, modelo: str, prazo_s: float | None = None
) -> str:
    """Consulta até terminar. Devolve o endereço do resultado.

    O pedido já foi aceito (e talvez cobrado): erro passageiro na consulta (429, 5xx, queda de
    rede) espera e tenta de novo até o prazo; nada aqui vira `NotCharged`.
    """
    prazo = PRAZO_S if prazo_s is None else prazo_s
    limite = time.monotonic() + prazo
    falhas = 0
    while True:
        espera, motivo = INTERVALO_S, ""
        try:
            response = client.get(f"{BASE}/predictions/{task_id}/result")
        except httpx.TransportError as exc:
            response, motivo = None, f"queda de rede ({_texto(exc)})"
        if response is not None and (response.status_code == 429 or response.status_code >= 500):
            motivo = f"erro {response.status_code}"
        if motivo:
            falhas += 1
            espera = min(ESPERA_ERRO_S * 2 ** (falhas - 1), ESPERA_MAX_S)
            if response is not None:
                espera = max(espera, _retry_after(response))
        else:
            assert response is not None
            falhas = 0
            try:
                data = _dados(response, "a consulta do pedido")
            except ProviderError as exc:  # inclusive 401: depois do aceite nada é "não cobrado"
                raise ProviderError(
                    f"o WaveSpeed recusou a consulta do pedido {task_id} ({modelo}): {exc}. "
                    f"O pedido pode ter sido cobrado; {_como_retomar(task_id)}."
                ) from None
            status = str(data.get("status", ""))
            if status == "completed":
                outputs = data.get("outputs") or []
                if not outputs or not isinstance(outputs[0], str):
                    raise ProviderError(f"o WaveSpeed terminou sem devolver o resultado ({modelo})")
                return outputs[0]
            if status in FALHAS:
                raise ProviderError(
                    f"o WaveSpeed não concluiu o pedido {task_id} ({modelo}, {status}): "
                    f"{_texto(data.get('error') or 'sem motivo informado')}"
                )
        restante = limite - time.monotonic()
        if restante <= 0:
            ultimo = f" (última consulta: {motivo})" if motivo else ""
            raise ProviderError(
                f"o WaveSpeed não terminou em {prazo / 60:.0f} minuto(s) o pedido {task_id} "
                f"({modelo}){ultimo}. Ele pode ainda estar sendo feito e cobrado; "
                f"{_como_retomar(task_id)}."
            )
        _dormir(min(espera, restante))


def retomar(task_id: str, prazo_s: float | None = None) -> str:
    """Volta a consultar um pedido JÁ aceito (depois de prazo estourado ou queda).

    Não cria pedido novo, então não cobra de novo. Devolve o endereço do resultado.
    Pendente: ligar ao motor ("retomar tentativa") usando o número gravado em
    `base_custo_parcial["pedido_wavespeed"]`.
    """
    client = _cliente()
    try:
        return _esperar(client, task_id, "pedido retomado", prazo_s)
    finally:
        client.close()


def _baixar(url: str, out: Path) -> Path:
    with httpx.stream("GET", url, timeout=600, follow_redirects=True) as response:
        response.raise_for_status()
        with out.open("wb") as handle:
            for chunk in response.iter_bytes():
                handle.write(chunk)
    return out


def _preco(
    client: httpx.Client, modelo: str, body: dict[str, Any], tabela: float
) -> tuple[float, dict[str, Any]]:
    """Preço deste pedido: o do serviço (`/model/price`, com a entrada real) ou a tabela.

    A consulta não executa nem cobra nada. Se o serviço cobrar MAIS do que a tabela, recusa:
    o teto de gasto foi conferido pela tabela antes da chamada.
    """
    base: dict[str, Any] = {"preco_tabela_usd": round(tabela, 6), "tabela_de": PRECOS_EM}
    try:
        response = client.post(f"{BASE}/model/price", json={"model_id": modelo, "inputs": body})
        data = _dados(response, "a consulta de preço")
        servico = float(data.get("discounted_price", data.get("price")))
        if servico <= 0:
            raise ValueError("preço zerado")
    except (httpx.HTTPError, ProviderError, TypeError, ValueError) as exc:
        motivo = _texto(exc) or type(exc).__name__
        return tabela, base | {
            "fonte_do_preco": f"tabela fixa (a consulta de preço falhou: {motivo})"
        }
    if servico > tabela + 1e-6:
        raise NotCharged(
            f"o WaveSpeed cobra hoje US$ {servico:.4f} por este pedido ({modelo}), acima da "
            f"nossa tabela (US$ {tabela:.4f}), que foi a usada para conferir o teto de gasto. "
            "Nada foi cobrado. Atualize o preço no provedor e no catálogo e tente de novo."
        )
    return servico, base | {
        "fonte_do_preco": "consulta de preço do WaveSpeed (/model/price, com o desconto do dia)",
        "preco_servico_usd": servico,
        "preco_cheio_usd": data.get("price"),
    }


@dataclass
class Resultado:
    url: str
    task_id: str
    custo_usd: float
    base_preco: dict[str, Any] = field(default_factory=dict)
    espera_s: float = 0.0

    @property
    def tipo_do_custo(self) -> str:
        if "preco_servico_usd" in self.base_preco:
            return "preço informado pelo serviço antes do pedido; conferir no extrato"
        return "estimado pela tabela de preço; conferir no extrato"


def _recusa_do_pedido(response: httpx.Response, exc: ProviderError) -> ProviderError:
    """Erro do POST que cria o pedido: 4xx é recusa clara (não cobra); o resto fica na dúvida."""
    if response.status_code == 429 or any(
        trecho in response.text.lower() for trecho in ("concurren", "rate limit", "too many")
    ):
        return NotCharged(
            f"o WaveSpeed recusou por limite de pedidos (erro {response.status_code}; a conta "
            "sem recarga aceita 2 pedidos ao mesmo tempo e 5 por minuto). Nada foi cobrado: "
            f"tente de novo em instantes. Detalhe: {_texto(response.text)}"
        )
    if 400 <= response.status_code < 500:
        return NotCharged(str(exc))
    return exc


def _gerar(
    modelo: str,
    body: dict[str, Any],
    arquivos: dict[str, Path | list[Path]],
    custo_tabela: float,
    prazo_s: float | None = None,
) -> Resultado:
    """Envia os arquivos, confere o preço, pede e espera.

    `arquivos`: campo do pedido → arquivo (ou lista de arquivos, na ordem). Tudo o que falha
    ANTES de o pedido ser aceito é `NotCharged`; depois do aceite, qualquer falha pode ter
    sido cobrada e leva o número do pedido para retomar.
    """
    client = _cliente()
    try:
        # 1. Saldo, envio dos arquivos e preço: nada disto é cobrado.
        try:
            saldo = _saldo(client)
            if saldo + 1e-9 < custo_tabela:
                raise NotCharged(
                    f"o crédito no WaveSpeed (US$ {saldo:.2f}) não cobre este pedido "
                    f"(US$ {custo_tabela:.2f})"
                )
            body = dict(body)
            for campo, valor in arquivos.items():
                if isinstance(valor, list):
                    body[campo] = [_enviar_arquivo(client, p) for p in valor]
                else:
                    body[campo] = _enviar_arquivo(client, valor)
        except NotCharged:
            raise
        except ProviderError as exc:
            raise NotCharged(str(exc)) from None
        except httpx.HTTPError as exc:
            raise NotCharged(f"não consegui falar com o WaveSpeed: {_texto(exc)}") from None
        custo, base_preco = _preco(client, modelo, body, custo_tabela)
        # 2. O pedido, uma vez só. Recusa clara (erro 4xx) não cobra; queda de rede ou erro
        #    do servidor deixa a dúvida, e na dúvida a reserva fica.
        try:
            response = client.post(f"{BASE}/{modelo}", json=body)
        except httpx.HTTPError as exc:
            raise ProviderError(
                "a conexão caiu ao mandar o pedido; não sei se o WaveSpeed recebeu (confira o "
                f"histórico de pedidos antes de tentar de novo): {_texto(exc)}"
            ) from None
        try:
            data = _dados(response, "o pedido")
        except ProviderError as exc:
            raise _recusa_do_pedido(response, exc) from None
        task_id = str(data.get("id") or "")
        if not task_id:
            raise ProviderError("o WaveSpeed aceitou o pedido mas não devolveu o número dele")
        # 3. Espera: o pedido já foi aceito.
        started = time.monotonic()
        try:
            url = _esperar(client, task_id, modelo, prazo_s)
        except ProviderError as exc:
            raise ProviderError(
                str(exc),
                custo_parcial_usd=custo,
                base_custo_parcial=base_preco | {
                    "pedido_wavespeed": task_id,
                    "modelo_no_servico": modelo,
                    "como_retomar": _como_retomar(task_id),
                },
            ) from None
        return Resultado(url, task_id, custo, base_preco, time.monotonic() - started)
    finally:
        client.close()


class _WaveSpeedTroca:
    """Troca de personagem guiada pela atuação, em 480p ou 720p.

    Dois modos do serviço: `replace` (padrão: troca só a pessoa e mantém o fundo do vídeo) e
    `animate` (a cena inteira vem da imagem — pessoa, roupa e cenário do quadro-chave — e só o
    movimento vem do vídeo). O segundo é pedido com `modo` = "movimento" (ou o antigo "recriar").
    """

    id: str
    model_path: str
    model_name: str
    metered = True
    externo = True
    prices = {"480p": 0.04, "720p": 0.08}
    resolutions = {"baixa": "480p", "media": "480p", "alta": "720p"}
    min_cobrado_s, max_s = 3, 120

    def _resolution(self, ctx: RunContext) -> str:
        # Sem escolha explícita vale a mais barata; 720p é pedido com resolucao="alta".
        return self.resolutions.get(str(ctx.params.get("resolucao", "baixa")), "480p")

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        return self.estimate(ffmpeg.probe(ctx.one("video")).duration, self._resolution(ctx))

    def estimate(self, seconds: float, resolution: str) -> tuple[float, dict[str, Any]]:
        if seconds > self.max_s + 0.05:
            raise NotCharged(
                f"{self.id} aceita vídeo de até {self.max_s} s; este tem {seconds:.1f} s"
            )
        billed = max(self.min_cobrado_s, math.ceil(seconds - 1e-6))
        return billed * self.prices[resolution], {
            "segundos_de_video": round(seconds, 2),
            "segundos_cobrados": billed,
            "usd_por_segundo": self.prices[resolution],
        }

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.REPLACE_CHARACTER:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        image = ctx.inputs.get("quadro") or ctx.inputs.get("personagem")
        if not isinstance(image, Path):
            raise NotCharged(f"{self.id} precisa de um personagem de referência")
        video = ctx.one("video")
        resolution = self._resolution(ctx)
        cost, basis = self.estimate(ffmpeg.probe(video).duration, resolution)
        offset = sum(ctx.note.encode()) % 9973 if ctx.note else 0
        seed = int(ctx.params.get("semente", 7)) + offset
        mode = "animate" if ctx.params.get("modo") in ("recriar", "movimento") else "replace"
        body: dict[str, Any] = {"mode": mode, "resolution": resolution, "seed": seed}
        if ctx.note:
            body["prompt"] = ctx.note[:2000]
        feito = _gerar(self.model_path, body, {"video": video, "image": image}, cost)
        out = _baixar(feito.url, ctx.workdir / "transformado.mp4")
        return RunResult(
            outputs={"video": out},
            evidence=Evidence.GENERATIVE,
            model=self.model_name,
            model_version=f"wavespeed:{self.model_path} · {mode} · {resolution}",
            cost_usd=round(feito.custo_usd, 4),
            cost_basis={
                "plano": "WaveSpeed pago por uso",
                "tipo": feito.tipo_do_custo,
                **feito.base_preco,
                "pedido_wavespeed": feito.task_id,
                "entrada": basis,
                "espera_total_s": round(feito.espera_s, 1),
                "semente": seed,
                "modo_do_servico": mode,
            },
        )


class WaveSpeedWan22Animate(_WaveSpeedTroca):
    """Wan2.2-Animate-14B (Apache-2.0), o mesmo modelo que queremos rodar por conta própria."""

    id = "wavespeed-wan22-animate"
    model_path = "wavespeed-ai/wan-2.2/animate"
    model_name = "Wan2.2-Animate-14B"


class WaveSpeedScail2(_WaveSpeedTroca):
    """SCAIL-2 (MIT), o segundo candidato aberto a campeão."""

    id = "wavespeed-scail2"
    model_path = "wavespeed-ai/scail-2"
    model_name = "SCAIL-2"

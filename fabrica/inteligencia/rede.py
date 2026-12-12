"""Acesso educado à internet para a varredura.

- Um navegador comum se identificando (sem disfarce rotativo), uma requisição por vez, com
  pausa entre elas, e limite de pedidos por varredura.
- Captcha, desafio de robô ou "faça login" = BARRADO: a fonte para ali e a varredura segue.
  Nunca tentamos contornar (sem resolver captcha, sem trocar endereço, sem conta).
- Os testes trocam `Rede.obter` por respostas gravadas: nenhum teste toca a internet.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import httpx

AGENTE = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Safari/537.36"
)
PAUSA_PADRAO_S = 3.0
TEMPO_LIMITE_S = 30.0
PEDIDOS_MAXIMOS_POR_FONTE = 25

_SINAIS_DE_BARREIRA = (
    "captcha",
    "robot check",
    "verify you are human",
    "unusual traffic",
    "não sou um robô",
    "account-verification",
    "__rd_verify",
)


class Barrado(RuntimeError):
    """A fonte recusou (bloqueio, captcha, login). Não insistimos."""


class PrecisaDeChave(RuntimeError):
    """A fonte só responde com chave/token que ainda não temos."""


def decodificar(conteudo: bytes, charset: str | None = None) -> str:
    """Texto da página. Tenta o que o servidor disse, depois UTF-8, depois Latin-1."""
    for cod in (charset, "utf-8"):
        if not cod:
            continue
        try:
            return conteudo.decode(cod)
        except (LookupError, UnicodeDecodeError):
            continue
    return conteudo.decode("cp1252", errors="replace")


@dataclass
class Resposta:
    status: int
    url_final: str
    texto: str


@dataclass
class Rede:
    pausa_s: float = PAUSA_PADRAO_S
    pedidos_maximos: int = PEDIDOS_MAXIMOS_POR_FONTE
    pedidos: list[str] = field(default_factory=list)
    _ultimo: float = 0.0

    def obter(self, url: str, *, idioma: str = "pt-BR,pt;q=0.9,en;q=0.8") -> Resposta:
        if len(self.pedidos) >= self.pedidos_maximos:
            raise Barrado(
                f"limite educado de {self.pedidos_maximos} pedidos por fonte nesta varredura"
            )
        espera = self.pausa_s - (time.monotonic() - self._ultimo)
        if self._ultimo and espera > 0:
            time.sleep(espera)
        self.pedidos.append(url)
        try:
            with httpx.Client(
                headers={"User-Agent": AGENTE, "Accept-Language": idioma},
                timeout=TEMPO_LIMITE_S,
                follow_redirects=True,
            ) as cliente:
                r = cliente.get(url)
        except httpx.HTTPError as exc:
            raise Barrado(f"sem resposta ({type(exc).__name__})") from None
        finally:
            self._ultimo = time.monotonic()
        texto = decodificar(r.content, r.charset_encoding)
        resposta = Resposta(r.status_code, str(r.url), texto)
        conferir(resposta)
        return resposta


def conferir(resposta: Resposta) -> None:
    """Levanta Barrado/PrecisaDeChave conforme a resposta. Página boa passa."""
    if resposta.status in (401,):
        raise PrecisaDeChave(f"a fonte pediu chave de acesso (HTTP {resposta.status})")
    if resposta.status in (403, 429, 503):
        raise Barrado(f"a fonte recusou o pedido (HTTP {resposta.status})")
    if resposta.status >= 400:
        raise Barrado(f"a fonte respondeu com erro (HTTP {resposta.status})")
    amostra = (resposta.url_final + resposta.texto[:20000]).lower()
    for sinal in _SINAIS_DE_BARREIRA:
        if sinal in amostra:
            raise Barrado(f"a fonte pediu verificação de robô ou login ('{sinal}')")

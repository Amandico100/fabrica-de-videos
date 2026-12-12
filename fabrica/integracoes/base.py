"""Contrato único das integrações com as redes (contas, números e postagem).

Cada conta cadastrada no projeto (`fabrica.contas.Conta`) é atendida por UMA porta:

- ``publica``: leitura pública sem login (yt-dlp). Não usa a conta; risco zero de bloqueio.
- ``youtube``: API oficial do YouTube (envio de Short e números). Gratuita.
- ``uploadpost``: serviço agregador aprovado pelas redes (Upload-Post). Pago à parte.
- ``manual``: pasta pronta + o dono posta + cola o link; os números entram pela leitura pública.

Toda porta expõe as mesmas quatro ações: ``situacao()``, ``listar_videos()``,
``ler_metricas()`` e ``publicar()``. A porta declara o que suporta em ``suporta``; o que não
suporta levanta ``NaoSuportado`` com uma frase em português dizendo o que fazer.

Regras que valem para todas as portas:
- Nada de login com usuário e senha da rede, navegador disfarçado, robô que cria conta,
  rodízio de endereço nem "aquecimento" automático.
- Segredos só fora do git (``.env`` ou ``dados/segredos``); a API só informa presença.
- Publicar exige aprovação registrada (ver ``fabrica.integracoes.publicacao``).
- Teste nunca publica: o transporte de verdade se recusa a rodar dentro do pytest.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from fabrica.services import ServiceError

# Estados da situação de uma conta.
LIGADA = "ligada"  # lê e publica pela porta
SO_LEITURA = "so_leitura"  # lê números; postagem é manual (pasta pronta)
PRECISA_AUTORIZAR = "precisa_autorizar"  # falta o dono clicar no link de autorização
PRECISA_CHAVE = "precisa_chave"  # falta a chave do serviço no .env
DESLIGADA = "desligada"  # o dono desligou a integração desta conta
COM_ERRO = "com_erro"

ACOES = ("ler", "listar", "publicar", "agendar", "selo_ia", "publicidade", "rascunho")


class IntegracaoErro(ServiceError):
    """Falha esperada de uma integração, já em português e dizendo o que fazer.

    ``talvez_enviado``: o pedido pode ter chegado ao serviço antes da falha (conexão caiu
    depois de mandar, erro 5xx). Numa publicação isso vira "incerta", nunca "pode reenviar".
    """

    def __init__(self, mensagem: str = "", *, talvez_enviado: bool = False) -> None:
        super().__init__(mensagem)
        self.talvez_enviado = talvez_enviado


class NaoSuportado(IntegracaoErro):
    """A porta escolhida não faz esta ação."""


class ConexaoFalhou(IntegracaoErro):
    """A conexão com o serviço caiu ou demorou demais (erro do HTTP, não resposta do serviço)."""

    def __init__(self, mensagem: str = "", *, talvez_enviado: bool = True) -> None:
        super().__init__(mensagem, talvez_enviado=talvez_enviado)


@dataclass
class Situacao:
    estado: str
    porta: str
    mensagem: str
    pode_ler: bool = False
    pode_publicar: bool = False
    link_autorizar: str | None = None
    detalhe: dict[str, Any] = field(default_factory=dict)

    def dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class VideoLido:
    """Um vídeo da conta, como a rede mostrou. Número nulo = "não informado", nunca zero."""

    id_externo: str
    endereco: str
    titulo: str = ""
    publicado_em: datetime | None = None
    duracao: float | None = None
    visualizacoes: int | None = None
    curtidas: int | None = None
    comentarios: int | None = None
    compartilhamentos: int | None = None
    salvos: int | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class PedidoPublicacao:
    video: Path
    legenda: str = ""
    titulo: str = ""
    hashtags: list[str] = field(default_factory=list)
    link: str = ""
    selo_ia: bool = True  # decisão do dono: ligado por padrão
    publicidade: bool = True  # afiliado = publicidade (CONAR 2026)
    horario: datetime | None = None  # nulo = agora
    rascunho: bool = False  # TikTok: cai na caixa de entrada para o dono finalizar no app

    def texto(self) -> str:
        partes = [self.legenda.strip()]
        if self.link:
            partes.append(self.link.strip())
        tags = [t if t.startswith("#") else f"#{t}" for t in self.hashtags if t.strip()]
        if self.publicidade and "#publi" not in tags:
            tags.append("#publi")
        if tags:
            partes.append(" ".join(dict.fromkeys(tags)))
        return "\n".join(p for p in partes if p)


@dataclass
class ResultadoPublicacao:
    estado: str  # publicada | agendada | enviada (processando) | manual
    id_externo: str = ""
    endereco: str = ""
    id_pedido: str = ""  # id do pedido no serviço (para ler números e acompanhar)
    mensagem: str = ""
    detalhe: dict[str, Any] = field(default_factory=dict)


class Integracao(Protocol):
    porta: str
    suporta: frozenset[str]

    def situacao(self) -> Situacao: ...

    def listar_videos(self, limite: int = 30) -> list[VideoLido]: ...

    def ler_metricas(self, enderecos: list[str]) -> list[VideoLido]: ...

    def publicar(self, pedido: PedidoPublicacao) -> ResultadoPublicacao: ...


# ---------------------------------------------------------------- transporte HTTP

# (método, url, kwargs do httpx) -> resposta com .status_code, .json(), .text, .headers
Transporte = Callable[..., Any]


def _dentro_de_teste() -> bool:
    return "PYTEST_CURRENT_TEST" in os.environ


def transporte_real(metodo: str, url: str, **kwargs: Any) -> Any:
    """Chamada HTTP de verdade. Dentro do pytest ela se recusa: teste nunca fala com rede
    social de verdade (nem para ler, nem para publicar)."""
    if _dentro_de_teste():
        raise IntegracaoErro("teste tentou falar com uma rede de verdade: use um dublê")
    import httpx

    kwargs.setdefault("timeout", 120)
    return chamar_convertendo(httpx.request, metodo, url, **kwargs)


def chamar_convertendo(funcao: Callable[..., Any], metodo: str, url: str, **kwargs: Any) -> Any:
    """Chama o HTTP e troca erro de conexão do httpx por ``ConexaoFalhou`` (em português).

    Se nem conectou, o pedido com certeza não saiu (``talvez_enviado=False``); qualquer outra
    falha (tempo esgotado na resposta, conexão cortada no meio) pode ter acontecido DEPOIS de
    o serviço receber o pedido."""
    import httpx

    try:
        return funcao(metodo, url, **kwargs)
    except httpx.HTTPError as exc:
        from urllib.parse import urlsplit

        host = urlsplit(url).hostname or url
        nao_conectou = isinstance(exc, httpx.ConnectError | httpx.ConnectTimeout)
        texto = ("não consegui conectar em" if nao_conectou
                 else "a conexão caiu ou demorou demais com")  # fmt: skip
        raise ConexaoFalhou(f"{texto} {host} ({type(exc).__name__}). Confira a internet e "
                            "tente de novo em alguns minutos.",
                            talvez_enviado=not nao_conectou) from None  # fmt: skip


def resposta_json(resposta: Any, servico: str) -> dict[str, Any]:
    """Corpo JSON da resposta ou erro em português com o motivo que o serviço deu."""
    try:
        corpo = resposta.json()
    except Exception:  # noqa: BLE001
        corpo = {"texto": str(getattr(resposta, "text", ""))[:300]}
    status = int(getattr(resposta, "status_code", 0))
    if status >= 400:
        motivo = ""
        if isinstance(corpo, dict):
            erro = corpo.get("error") or corpo.get("message") or corpo.get("texto") or ""
            if isinstance(erro, dict):
                erro = erro.get("message") or str(erro)
            motivo = str(erro)[:300]
        if status in (401, 403):
            raise IntegracaoErro(
                f"{servico} recusou a autorização ({status}). Confira a chave no .env ou "
                f"autorize a conta de novo pelo painel. Detalhe: {motivo}"
            )
        if status == 429:
            raise IntegracaoErro(f"{servico} pediu para esperar (limite de pedidos). Tente de "
                                 "novo em alguns minutos.")  # fmt: skip
        raise IntegracaoErro(f"{servico} respondeu erro {status}: {motivo or 'sem detalhe'}",
                             talvez_enviado=status >= 500)  # fmt: skip
    return corpo if isinstance(corpo, dict) else {"dados": corpo}

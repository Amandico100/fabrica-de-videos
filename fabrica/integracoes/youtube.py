"""Porta ``youtube``: API oficial do YouTube (Data API v3). Gratuita.

- Publicar Short: ``videos.insert`` (envio retomável), com ``status.containsSyntheticMedia``
  (selo de IA) ligado por padrão. Short = vídeo vertical curto; não há marcação própria.
  Cota: balde próprio de 100 envios por dia por projeto Google (R21, 📊 2026-06-01).
- Ler números: ``channels.list`` → lista de envios → ``videos.list?part=statistics``.
- Leitura sem autorização: com ``YOUTUBE_API_KEY`` (chave simples) dá para ler os números
  públicos de qualquer canal pelo @, sem a conta autorizar nada.

Autorização da conta (uma vez): o dono clica no link do painel, entra na conta Google do
canal e aceita. A fábrica guarda só o "token de renovação" em ``dados/segredos`` (fora do
git). Precisa de ``YOUTUBE_CLIENT_ID`` e ``YOUTUBE_CLIENT_SECRET`` no .env (projeto no
Google Cloud, tipo "app para computador"; passo a passo no relatório da frente).
"""

from __future__ import annotations

import json
import secrets
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

from fabrica.integracoes import segredos
from fabrica.integracoes.base import (
    LIGADA,
    PRECISA_AUTORIZAR,
    PRECISA_CHAVE,
    SO_LEITURA,
    IntegracaoErro,
    PedidoPublicacao,
    ResultadoPublicacao,
    Situacao,
    Transporte,
    VideoLido,
    resposta_json,
    transporte_real,
)

AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
ESCOPOS = ("https://www.googleapis.com/auth/youtube.upload "
           "https://www.googleapis.com/auth/youtube.readonly")  # fmt: skip
RETORNO_PADRAO = "http://127.0.0.1:8600/api/integracoes/youtube/retorno"
SERVICO = "O YouTube"
SEM_CLIENTE = (
    "Falta ligar o YouTube na fábrica (uma vez só): crie o projeto no Google Cloud, ative a "
    "'YouTube Data API v3', crie a credencial 'ID do cliente OAuth' do tipo 'App para "
    "computador' e cole no .env YOUTUBE_CLIENT_ID=... e YOUTUBE_CLIENT_SECRET=..."
)


def _num(valor: Any) -> int | None:
    try:
        return None if valor is None else int(valor)
    except (TypeError, ValueError):
        return None


def _duracao_iso(texto: str | None) -> float | None:
    """PT1M5S -> 65.0"""
    if not texto or not texto.startswith("PT"):
        return None
    total, numero = 0.0, ""
    for c in texto[2:]:
        if c.isdigit() or c == ".":
            numero += c
            continue
        valor = float(numero or 0)
        total += valor * {"H": 3600, "M": 60, "S": 1}.get(c, 0)
        numero = ""
    return total


def link_de_autorizacao(conta_id: str, retorno: str = RETORNO_PADRAO) -> str:
    cliente = segredos.chave("YOUTUBE_CLIENT_ID")
    if not cliente:
        raise IntegracaoErro(SEM_CLIENTE)
    estado = secrets.token_urlsafe(16)
    segredos.guardar("_oauth_pendente", estado, {"conta_id": conta_id, "retorno": retorno})
    return AUTH + "?" + urlencode({
        "client_id": cliente, "redirect_uri": retorno, "response_type": "code",
        "scope": ESCOPOS, "access_type": "offline", "prompt": "consent", "state": estado,
    })  # fmt: skip


def concluir_autorizacao(estado: str, codigo: str, transporte: Transporte | None = None) -> str:
    """Troca o código que o Google devolveu pelo token de renovação. Devolve o id da conta."""
    pendente = segredos.ler("_oauth_pendente", estado)
    if not isinstance(pendente, dict) or not pendente.get("conta_id"):
        raise IntegracaoErro("link de autorização vencido ou desconhecido: clique em "
                             "'Conectar' de novo no painel")  # fmt: skip
    cliente, segredo = segredos.chave("YOUTUBE_CLIENT_ID"), segredos.chave("YOUTUBE_CLIENT_SECRET")
    if not cliente or not segredo:
        raise IntegracaoErro(SEM_CLIENTE)
    http = transporte or transporte_real
    corpo = resposta_json(http("POST", TOKEN, data={
        "code": codigo, "client_id": cliente, "client_secret": segredo,
        "redirect_uri": pendente.get("retorno") or RETORNO_PADRAO,
        "grant_type": "authorization_code",
    }), SERVICO)  # fmt: skip
    renovacao = corpo.get("refresh_token")
    if not renovacao:
        raise IntegracaoErro("o Google não mandou a autorização duradoura: tire o acesso da "
                             "'fábrica' em myaccount.google.com/permissions e conecte de novo")
    conta_id = str(pendente["conta_id"])
    segredos.guardar(conta_id, "youtube_refresh_token", renovacao)
    segredos.guardar("_oauth_pendente", estado, None)
    return conta_id


class YouTubeOficial:
    porta = "youtube"
    suporta = frozenset({"ler", "listar", "publicar", "agendar", "selo_ia"})

    def __init__(self, conta_id: str, arroba: str, transporte: Transporte | None = None) -> None:
        self.conta_id = conta_id
        self.arroba = arroba if arroba.startswith("@") else f"@{arroba}"
        self._http = transporte or transporte_real
        self._acesso: str | None = None

    # ------------------------------------------------------------ autorização

    def _renovacao(self) -> str | None:
        return segredos.ler(self.conta_id, "youtube_refresh_token")

    def _token(self) -> str:
        if self._acesso:
            return self._acesso
        renovacao = self._renovacao()
        if not renovacao:
            raise IntegracaoErro("o canal ainda não foi autorizado: clique em 'Conectar' no "
                                 "painel e entre na conta Google do canal")  # fmt: skip
        cliente = segredos.chave("YOUTUBE_CLIENT_ID")
        segredo = segredos.chave("YOUTUBE_CLIENT_SECRET")
        if not cliente or not segredo:
            raise IntegracaoErro(SEM_CLIENTE)
        corpo = resposta_json(self._http("POST", TOKEN, data={
            "client_id": cliente, "client_secret": segredo, "refresh_token": renovacao,
            "grant_type": "refresh_token",
        }), SERVICO)  # fmt: skip
        self._acesso = str(corpo.get("access_token") or "")
        if not self._acesso:
            raise IntegracaoErro("o Google não renovou o acesso: conecte o canal de novo")
        return self._acesso

    def _get(self, caminho: str, params: dict[str, Any]) -> dict[str, Any]:
        if self._renovacao():
            headers = {"Authorization": f"Bearer {self._token()}"}
        else:
            chave = segredos.chave("YOUTUBE_API_KEY")
            if not chave:
                raise IntegracaoErro("sem autorização do canal e sem YOUTUBE_API_KEY: use a "
                                     "leitura pública ou conecte o canal")  # fmt: skip
            headers, params = {}, params | {"key": chave}
        return resposta_json(self._http("GET", f"{API}/{caminho}", headers=headers,
                                        params=params), SERVICO)  # fmt: skip

    # ------------------------------------------------------------ situação

    def situacao(self) -> Situacao:
        tem_cliente = bool(segredos.chave("YOUTUBE_CLIENT_ID")
                           and segredos.chave("YOUTUBE_CLIENT_SECRET"))  # fmt: skip
        if self._renovacao() and tem_cliente:
            return Situacao(LIGADA, self.porta, "Canal autorizado: lê números e publica Shorts "
                            "pela API oficial do YouTube (grátis).", pode_ler=True,
                            pode_publicar=True)  # fmt: skip
        if segredos.chave("YOUTUBE_API_KEY"):
            msg = "Lendo números pela chave pública do YouTube (sem usar a conta)."
            if tem_cliente:
                msg += " Para publicar, clique em 'Conectar'."
            return Situacao(SO_LEITURA, self.porta, msg, pode_ler=True)
        if tem_cliente:
            return Situacao(PRECISA_AUTORIZAR, self.porta, "Clique em 'Conectar' e entre na "
                            "conta Google do canal (1 minuto).")  # fmt: skip
        return Situacao(PRECISA_CHAVE, self.porta, SEM_CLIENTE)

    # ------------------------------------------------------------ leitura

    def _id_do_canal_e_envios(self) -> str:
        params = {"part": "contentDetails"}
        params |= {"mine": "true"} if self._renovacao() else {"forHandle": self.arroba}
        corpo = self._get("channels", params)
        itens = corpo.get("items") or []
        if not itens:
            raise IntegracaoErro(f"o YouTube não achou o canal {self.arroba}: confira o @")
        return str(itens[0]["contentDetails"]["relatedPlaylists"]["uploads"])

    def listar_videos(self, limite: int = 30) -> list[VideoLido]:
        envios = self._id_do_canal_e_envios()
        corpo = self._get("playlistItems", {"part": "contentDetails", "playlistId": envios,
                                            "maxResults": max(1, min(limite, 50))})  # fmt: skip
        ids = [i["contentDetails"]["videoId"] for i in corpo.get("items") or []
               if (i.get("contentDetails") or {}).get("videoId")]  # fmt: skip
        return self._videos(ids)

    def _videos(self, ids: list[str]) -> list[VideoLido]:
        saida: list[VideoLido] = []
        for inicio in range(0, len(ids), 50):
            corpo = self._get("videos", {"part": "snippet,statistics,contentDetails",
                                         "id": ",".join(ids[inicio:inicio + 50])})  # fmt: skip
            for item in corpo.get("items") or []:
                est, trecho = item.get("statistics") or {}, item.get("snippet") or {}
                publicado = trecho.get("publishedAt")
                saida.append(VideoLido(
                    id_externo=str(item.get("id")),
                    endereco=f"https://www.youtube.com/shorts/{item.get('id')}",
                    titulo=str(trecho.get("title") or ""),
                    publicado_em=datetime.fromisoformat(publicado.replace("Z", "+00:00"))
                    if publicado else None,
                    duracao=_duracao_iso((item.get("contentDetails") or {}).get("duration")),
                    visualizacoes=_num(est.get("viewCount")),
                    curtidas=_num(est.get("likeCount")),
                    comentarios=_num(est.get("commentCount")),
                ))  # fmt: skip
        return saida

    def ler_metricas(self, enderecos: list[str]) -> list[VideoLido]:
        from urllib.parse import parse_qs, urlsplit

        ids = []
        for endereco in enderecos:
            partes = urlsplit(endereco)
            vid = parse_qs(partes.query).get("v", [""])[0] or partes.path.rstrip("/").split("/")[-1]
            if vid:
                ids.append(vid)
        return self._videos(ids)

    # ------------------------------------------------------------ publicação

    def metadados(self, pedido: PedidoPublicacao) -> dict[str, Any]:
        titulo = (pedido.titulo or pedido.legenda or "Vídeo").strip().splitlines()[0][:95]
        if "#shorts" not in titulo.lower() and len(titulo) <= 87:
            titulo = f"{titulo} #shorts"
        status: dict[str, Any] = {"privacyStatus": "public", "selfDeclaredMadeForKids": False,
                                  "containsSyntheticMedia": bool(pedido.selo_ia)}  # fmt: skip
        if pedido.horario is not None:
            horario = pedido.horario if pedido.horario.tzinfo else pedido.horario.replace(
                tzinfo=UTC)  # fmt: skip
            # Agendar no YouTube = enviar privado com hora de publicação.
            status |= {"privacyStatus": "private",
                       "publishAt": horario.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
        return {
            "snippet": {"title": titulo, "description": pedido.texto()[:4900],
                        "tags": [t.lstrip("#") for t in pedido.hashtags][:30],
                        "categoryId": "22"},
            "status": status,
        }  # fmt: skip

    def publicar(self, pedido: PedidoPublicacao) -> ResultadoPublicacao:
        if not pedido.video.is_file():
            raise IntegracaoErro("o arquivo do vídeo não foi encontrado no depósito")
        token = self._token()
        tamanho = pedido.video.stat().st_size
        inicio = self._http(
            "POST", UPLOAD, params={"uploadType": "resumable", "part": "snippet,status"},
            headers={"Authorization": f"Bearer {token}",
                     "Content-Type": "application/json; charset=UTF-8",
                     "X-Upload-Content-Type": "video/mp4",
                     "X-Upload-Content-Length": str(tamanho)},
            content=json.dumps(self.metadados(pedido)).encode("utf-8"),
        )  # fmt: skip
        if int(getattr(inicio, "status_code", 0)) >= 400:
            resposta_json(inicio, SERVICO)
        destino = (getattr(inicio, "headers", {}) or {}).get("Location") or \
            (getattr(inicio, "headers", {}) or {}).get("location")  # fmt: skip
        if not destino:
            raise IntegracaoErro("o YouTube não abriu o envio; tente de novo em alguns minutos")
        with pedido.video.open("rb") as arquivo:
            corpo = resposta_json(self._http(
                "PUT", destino, headers={"Authorization": f"Bearer {token}",
                                         "Content-Type": "video/mp4"},
                content=arquivo.read()), SERVICO)  # fmt: skip
        vid = str(corpo.get("id") or "")
        if not vid:
            raise IntegracaoErro("o YouTube recebeu o vídeo mas não devolveu o id")
        estado = "agendada" if pedido.horario is not None else "publicada"
        return ResultadoPublicacao(estado, id_externo=vid,
                                   endereco=f"https://www.youtube.com/shorts/{vid}",
                                   detalhe={"status": corpo.get("status")})  # fmt: skip

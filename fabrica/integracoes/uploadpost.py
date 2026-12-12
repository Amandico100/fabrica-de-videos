"""Porta ``uploadpost``: serviço agregador Upload-Post (aprovado/auditado pelas redes).

Por que este (ver relatório R21 e o item A da frente "redes ligadas ao painel"):
- cobra por MARCA (perfil), que é o nosso "projeto";
- é integração auditada do TikTok (posta público e também como rascunho);
- repassa o selo de IA de TikTok, Instagram, YouTube e Facebook (Reels);
- o dono liga cada rede clicando num link (OAuth da própria rede), sem cadastro técnico.

Contrato usado (documentação lida em 2026-12-11, https://docs.upload-post.com):
- autorização: cabeçalho ``Authorization: Apikey <UPLOAD_POST_API_KEY>``;
- ``POST /api/uploadposts/users`` {username, display_name} cria o perfil (marca);
- ``POST /api/uploadposts/users/generate-jwt`` {username, platforms, redirect_url} devolve
  ``access_url`` (link de 48 h onde o dono conecta a conta da rede);
- ``GET /api/uploadposts/users/{username}`` devolve ``profile.social_accounts``;
- ``POST /api/upload`` (multipart) publica; campos por rede: ``is_aigc``, ``post_mode``,
  ``brand_content_toggle`` (TikTok), ``media_type``/``is_ai_generated`` (Instagram),
  ``containsSyntheticMedia``/``privacyStatus`` (YouTube), ``facebook_page_id``/
  ``facebook_is_ai_generated`` (Facebook);
- ``GET /api/uploadposts/status?request_id=`` acompanha envio assíncrono;
- ``GET /api/uploadposts/post-analytics/{request_id}`` e
  ``GET /api/uploadposts/post-analytics/cached?user=&platform=`` dão os números por post.

O formato exato das respostas de status e de números NÃO foi testado contra o serviço real
(não há conta): a leitura abaixo é tolerante e qualquer campo que falte fica nulo.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fabrica.integracoes import segredos
from fabrica.integracoes.base import (
    LIGADA,
    PRECISA_AUTORIZAR,
    PRECISA_CHAVE,
    IntegracaoErro,
    NaoSuportado,
    PedidoPublicacao,
    ResultadoPublicacao,
    Situacao,
    Transporte,
    VideoLido,
    resposta_json,
    transporte_real,
)

BASE = "https://api.upload-post.com"
SERVICO = "O Upload-Post"
# rede da fábrica -> nome da plataforma no Upload-Post
PLATAFORMAS = {"tiktok": "tiktok", "instagram": "instagram", "youtube": "youtube",
               "facebook": "facebook", "pinterest": "pinterest", "threads": "threads",
               "x": "x"}  # fmt: skip
SEM_CHAVE = (
    "Falta a chave do Upload-Post. Crie a conta em upload-post.com (plano Basic, US$ 24/mês, "
    "para ter TikTok), copie a chave em 'API Keys' e cole no .env como "
    "UPLOAD_POST_API_KEY=... Depois reinicie a fábrica."
)


def _num(valor: Any) -> int | None:
    if valor is None or isinstance(valor, bool):
        return None
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return None


def _data(valor: Any) -> datetime | None:
    if not valor:
        return None
    if isinstance(valor, int | float):
        return datetime.fromtimestamp(float(valor), UTC)
    try:
        data = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    except ValueError:
        return None
    return data if data.tzinfo else data.replace(tzinfo=UTC)


def _primeiro(d: dict[str, Any], *chaves: str) -> Any:
    for chave in chaves:
        if d.get(chave) not in (None, ""):
            return d[chave]
    return None


def video_de_post(post: dict[str, Any]) -> VideoLido:
    metricas = post.get("post_metrics") or post.get("metrics") or post
    if not isinstance(metricas, dict):
        metricas = {}
    return VideoLido(
        id_externo=str(_primeiro(post, "platform_post_id", "post_id", "id", "publish_id") or ""),
        endereco=str(_primeiro(post, "url", "post_url", "permalink") or ""),
        titulo=str(_primeiro(post, "title", "caption", "description") or "")[:300],
        publicado_em=_data(_primeiro(post, "published_at", "created_at", "timestamp")),
        visualizacoes=_num(_primeiro(metricas, "views", "video_views", "plays", "impressions")),
        curtidas=_num(_primeiro(metricas, "likes", "like_count")),
        comentarios=_num(_primeiro(metricas, "comments", "comment_count")),
        compartilhamentos=_num(_primeiro(metricas, "shares", "share_count", "reposts")),
        salvos=_num(_primeiro(metricas, "saves", "saved", "favorites")),
        extra={k: v for k, v in metricas.items() if isinstance(v, int | float)
               and k not in ("views", "likes", "comments", "shares", "saves")},
    )  # fmt: skip


def _lista_de_posts(corpo: dict[str, Any]) -> list[dict[str, Any]]:
    for chave in ("posts", "items", "data", "results", "analytics"):
        valor = corpo.get(chave)
        if isinstance(valor, list):
            return [p for p in valor if isinstance(p, dict)]
        if isinstance(valor, dict):
            # resultados por plataforma: {"tiktok": {...}}
            return [v | {"_plataforma": k} for k, v in valor.items() if isinstance(v, dict)]
    return []


class UploadPost:
    porta = "uploadpost"
    suporta = frozenset({"ler", "listar", "publicar", "agendar", "selo_ia", "publicidade",
                         "rascunho"})  # fmt: skip

    def __init__(self, rede: str, perfil: str, *, facebook_page_id: str | None = None,
                 transporte: Transporte | None = None) -> None:  # fmt: skip
        if rede not in PLATAFORMAS:
            raise NaoSuportado(
                f"o Upload-Post não posta no {rede}: use a pasta pronta para esta conta"
            )
        self.rede = rede
        self.plataforma = PLATAFORMAS[rede]
        self.perfil = perfil
        self.facebook_page_id = facebook_page_id
        self._http = transporte or transporte_real

    # ------------------------------------------------------------ http

    def _cabecalho(self) -> dict[str, str]:
        chave = segredos.chave("UPLOAD_POST_API_KEY")
        if not chave:
            raise IntegracaoErro(SEM_CHAVE)
        return {"Authorization": f"Apikey {chave}"}

    def _get(self, caminho: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        resposta = self._http("GET", BASE + caminho, headers=self._cabecalho(), params=params)
        return resposta_json(resposta, SERVICO)

    def _post(self, caminho: str, **kwargs: Any) -> dict[str, Any]:
        resposta = self._http("POST", BASE + caminho, headers=self._cabecalho(), **kwargs)
        return resposta_json(resposta, SERVICO)

    # ------------------------------------------------------------ situação e conexão

    def situacao(self) -> Situacao:
        if not segredos.chave("UPLOAD_POST_API_KEY"):
            return Situacao(PRECISA_CHAVE, self.porta, SEM_CHAVE)
        resposta = self._http("GET", f"{BASE}/api/uploadposts/users/{self.perfil}",
                              headers=self._cabecalho())  # fmt: skip
        if int(getattr(resposta, "status_code", 0)) == 404:
            return Situacao(PRECISA_AUTORIZAR, self.porta,
                            "Conta ainda não conectada: clique em 'Conectar' e entre na rede "
                            "pelo link que abrir (leva 1 minuto).")  # fmt: skip
        corpo = resposta_json(resposta, SERVICO)
        contas = (corpo.get("profile") or {}).get("social_accounts") or {}
        conta = contas.get(self.plataforma)
        if not conta:
            return Situacao(PRECISA_AUTORIZAR, self.porta,
                            f"O {self.rede} ainda não foi conectado neste projeto: clique em "
                            "'Conectar' e entre na rede pelo link que abrir.")  # fmt: skip
        if isinstance(conta, dict) and conta.get("reauth_required"):
            return Situacao(PRECISA_AUTORIZAR, self.porta,
                            f"O {self.rede} pediu para autorizar de novo: clique em 'Conectar'.")
        detalhe = {"arroba_na_rede": (conta or {}).get("handle") if isinstance(conta, dict)
                   else None}  # fmt: skip
        return Situacao(LIGADA, self.porta, "Conectada: lê números e publica pelo Upload-Post.",
                        pode_ler=True, pode_publicar=True, detalhe=detalhe)  # fmt: skip

    def link_para_conectar(self, *, nome_exibicao: str = "", retorno: str | None = None) -> str:
        """Cria o perfil da marca (se faltar) e devolve o link onde o dono conecta a rede."""
        resposta = self._http("POST", f"{BASE}/api/uploadposts/users", headers=self._cabecalho(),
                              json={"username": self.perfil,
                                    "display_name": (nome_exibicao or self.perfil)[:100]})
        if int(getattr(resposta, "status_code", 0)) not in (200, 201, 400, 409):
            resposta_json(resposta, SERVICO)  # levanta o erro legível
        corpo: dict[str, Any] = {"username": self.perfil, "platforms": [self.plataforma],
                                 "language": "pt"}  # fmt: skip
        if retorno:
            corpo["redirect_url"] = retorno
        dados = self._post("/api/uploadposts/users/generate-jwt", json=corpo)
        link = dados.get("access_url")
        if not link:
            raise IntegracaoErro(f"{SERVICO} não devolveu o link de conexão; tente de novo")
        return str(link)

    # ------------------------------------------------------------ leitura

    def listar_videos(self, limite: int = 30) -> list[VideoLido]:
        corpo = self._get("/api/uploadposts/post-analytics/cached",
                          {"user": self.perfil, "platform": self.plataforma,
                           "limit": max(1, min(limite, 200))})  # fmt: skip
        return [video_de_post(p) for p in _lista_de_posts(corpo)][:limite]

    def ler_metricas(self, enderecos: list[str]) -> list[VideoLido]:
        alvo = set(enderecos)
        return [v for v in self.listar_videos(200) if v.endereco in alvo or v.id_externo in alvo]

    def ler_pedido(self, id_pedido: str) -> list[VideoLido]:
        corpo = self._get(f"/api/uploadposts/post-analytics/{id_pedido}",
                          {"platform": self.plataforma})  # fmt: skip
        posts = _lista_de_posts(corpo) or [corpo]
        return [video_de_post(p) for p in posts]

    def acompanhar(self, id_pedido: str) -> ResultadoPublicacao:
        """Situação de um envio assíncrono ou agendado."""
        corpo = self._get("/api/uploadposts/status", {"request_id": id_pedido})
        for post in _lista_de_posts(corpo):
            if post.get("_plataforma", self.plataforma) != self.plataforma \
                    and post.get("platform", self.plataforma) != self.plataforma:  # fmt: skip
                continue
            if post.get("success") is False or post.get("error"):
                return ResultadoPublicacao("falhou", id_pedido=id_pedido,
                                           mensagem=str(post.get("error") or "falhou"))
            url = str(_primeiro(post, "url", "post_url") or "")
            pid = str(_primeiro(post, "platform_post_id", "post_id", "publish_id") or "")
            if url or pid:
                return ResultadoPublicacao("publicada", id_externo=pid, endereco=url,
                                           id_pedido=id_pedido)  # fmt: skip
        estado = str(corpo.get("status") or "enviada")
        return ResultadoPublicacao("falhou" if estado in ("failed", "error") else "enviada",
                                   id_pedido=id_pedido, mensagem=estado)  # fmt: skip

    # ------------------------------------------------------------ publicação

    def campos(self, pedido: PedidoPublicacao) -> list[tuple[str, str]]:
        """Campos do envio. Separado para o teste conferir selo, publicidade e horário."""
        texto = pedido.texto()
        titulo = (pedido.titulo or pedido.legenda or "Vídeo").strip().splitlines()[0][:100]
        campos: list[tuple[str, str]] = [
            ("user", self.perfil), ("platform[]", self.plataforma), ("title", titulo),
            ("description", texto), ("async_upload", "true"),
        ]  # fmt: skip
        if pedido.horario is not None:
            horario = pedido.horario if pedido.horario.tzinfo else pedido.horario.replace(
                tzinfo=UTC)  # fmt: skip
            campos.append(("scheduled_date", horario.astimezone(UTC).isoformat()))
        sim = "true"
        if self.rede == "tiktok":
            campos.append(("post_mode", "MEDIA_UPLOAD" if pedido.rascunho else "DIRECT_POST"))
            campos.append(("privacy_level", "PUBLIC_TO_EVERYONE"))
            if pedido.selo_ia:
                campos.append(("is_aigc", sim))
            if pedido.publicidade:
                campos.append(("brand_content_toggle", sim))
        elif self.rede == "instagram":
            campos.append(("media_type", "REELS"))
            if pedido.selo_ia:
                campos.append(("is_ai_generated", sim))
        elif self.rede == "youtube":
            campos.append(("privacyStatus", "public"))
            if pedido.selo_ia:
                campos.append(("containsSyntheticMedia", sim))
            for tag in pedido.hashtags:
                campos.append(("tags[]", tag.lstrip("#")))
        elif self.rede == "facebook":
            if self.facebook_page_id:
                campos.append(("facebook_page_id", self.facebook_page_id))
            if pedido.selo_ia:
                campos.append(("facebook_is_ai_generated", sim))
        if pedido.publicidade and self.rede != "tiktok":
            campos.append(("paid_partnership", sim))
        return campos

    def publicar(self, pedido: PedidoPublicacao) -> ResultadoPublicacao:
        if not pedido.video.is_file():
            raise IntegracaoErro("o arquivo do vídeo não foi encontrado no depósito")
        with pedido.video.open("rb") as arquivo:
            corpo = self._post("/api/upload", data=self.campos(pedido),
                               files={"video": (pedido.video.name, arquivo, "video/mp4")})
        id_pedido = str(_primeiro(corpo, "request_id", "job_id") or "")
        resultados = corpo.get("results")
        if isinstance(resultados, dict) and isinstance(resultados.get(self.plataforma), dict):
            r = resultados[self.plataforma]
            if r.get("success") is False:
                raise IntegracaoErro(f"{SERVICO} não publicou: {r.get('error') or 'sem motivo'}")
            return ResultadoPublicacao(
                "publicada", id_externo=str(_primeiro(r, "platform_post_id", "post_id",
                                                      "publish_id") or ""),
                endereco=str(r.get("url") or ""), id_pedido=id_pedido, detalhe=r)  # fmt: skip
        estado = "agendada" if pedido.horario is not None else "enviada"
        return ResultadoPublicacao(estado, id_pedido=id_pedido,
                                   mensagem=str(corpo.get("message") or ""))  # fmt: skip

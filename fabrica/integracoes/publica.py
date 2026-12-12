"""Porta ``publica``: leitura de números SEM login, pelo yt-dlp.

Não usa a conta (nem senha, nem token, nem cookie): olha a página pública do perfil ou do
vídeo como qualquer visitante. Por isso o risco de bloqueio da conta é zero. O que pode
acontecer é a rede não mostrar o número sem login (Instagram costuma pedir), e aí a
situação diz isso em português.

Não publica nada: ``publicar`` levanta ``NaoSuportado`` (o caminho é a pasta pronta).
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from fabrica.integracoes.base import (
    SO_LEITURA,
    IntegracaoErro,
    NaoSuportado,
    PedidoPublicacao,
    ResultadoPublicacao,
    Situacao,
    VideoLido,
)

# O que a leitura pública alcança em cada rede (medido em 2026-12-11; ver o relatório).
EXTRATORES = (r"youtube.*", r"tiktok.*", r"vm\.tiktok", r"instagram.*", r"facebook.*")
# Teste real de 2026-12-11 (yt-dlp 2026.12.06, sem login): YouTube e TikTok trouxeram perfil e
# vídeo com números; Instagram (perfil, aba de Reels e post) e Facebook (vídeo e Reels)
# falharam pedindo login ou travaram. Instagram e Facebook ficam só com "tentar pelo link".
LISTA_PERFIL = {"youtube", "tiktok"}  # redes em que o perfil inteiro é listável
LE_VIDEO = {"youtube", "tiktok", "instagram", "facebook"}  # vídeo avulso: tenta pelo link
PAUSA_S = 1.5
TEMPO_MAXIMO_S = 300.0  # tempo TOTAL de uma leitura de vários vídeos (além dos 30 s por conexão)


def _youtube_dl(opts: dict[str, Any]) -> Any:
    """Cria o YoutubeDL. Os testes trocam esta função: nenhum teste usa a internet."""
    import yt_dlp

    return yt_dlp.YoutubeDL(opts)


def endereco_do_perfil(rede: str, arroba: str, endereco: str | None = None) -> str | None:
    """Endereço público do perfil a partir do @ (ou o endereço colado pelo dono)."""
    if endereco:
        return endereco.strip()
    nome = arroba.strip().lstrip("@")
    if not nome:
        return None
    if rede == "youtube":
        return f"https://www.youtube.com/@{nome}/shorts"
    if rede == "tiktok":
        return f"https://www.tiktok.com/@{nome}"
    if rede == "instagram":
        return f"https://www.instagram.com/{nome}/"
    if rede == "kwai":
        return f"https://www.kwai.com/@{nome}"
    if rede == "facebook":
        return f"https://www.facebook.com/{nome}"
    return None


def rede_do_endereco(endereco: str) -> str:
    host = (urlsplit(endereco.strip()).hostname or "").lower()
    for prefixo in ("www.", "m.", "vm.", "vt."):
        host = host.removeprefix(prefixo)
    if host in ("youtube.com", "youtu.be") or host.endswith(".youtube.com"):
        return "youtube"
    if host == "tiktok.com" or host.endswith(".tiktok.com"):
        return "tiktok"
    if host == "instagram.com" or host.endswith(".instagram.com"):
        return "instagram"
    if host in ("facebook.com", "fb.watch") or host.endswith(".facebook.com"):
        return "facebook"
    if host == "kwai.com" or host.endswith(".kwai.com") or host.endswith(".kwai.net"):
        return "kwai"
    if "shopee" in host:
        return "shopee"
    return "outra"


def _conferir(endereco: str) -> None:
    from fabrica import coleta

    partes = urlsplit(endereco)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        raise IntegracaoErro("endereço inválido: cole o link completo, começando com https://")
    try:
        coleta._conferir_destino(partes.hostname)
    except coleta.ColetaError as exc:
        raise IntegracaoErro(str(exc)) from None


def _int(valor: Any) -> int | None:
    if valor is None or isinstance(valor, bool):
        return None
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def video_de_info(info: dict[str, Any]) -> VideoLido:
    from fabrica.providers.ytdlp import normalizar_video

    base = normalizar_video(info)
    publicado = None
    if base.get("publicado_em"):
        publicado = datetime.fromisoformat(base["publicado_em"])
    return VideoLido(
        id_externo=base["id_externo"],
        endereco=base["endereco"],
        titulo=base["titulo"],
        publicado_em=publicado,
        duracao=base["duracao"],
        visualizacoes=base["visualizacoes"],
        curtidas=base["curtidas"],
        comentarios=base["comentarios"],
        compartilhamentos=_int(info.get("repost_count")),
        salvos=_int(info.get("save_count")),
    )


def _juntar(raso: VideoLido, completo: VideoLido) -> VideoLido:
    """O detalhe vence nos números; o endereço da lista (o do Short) é mantido."""
    completo.endereco = raso.endereco or completo.endereco
    return completo


class LeitorPublico:
    porta = "publica"
    suporta = frozenset({"ler", "listar"})

    def __init__(self, rede: str, arroba: str, endereco_perfil: str | None = None,
                 pausa_s: float = PAUSA_S) -> None:  # fmt: skip
        self.rede = rede
        self.arroba = arroba
        self.endereco_perfil = endereco_do_perfil(rede, arroba, endereco_perfil)
        self.pausa_s = pausa_s

    # ------------------------------------------------------------ situação

    def situacao(self) -> Situacao:
        if self.rede in LISTA_PERFIL:
            msg = ("Números lidos da página pública, sem usar a conta (risco zero de bloqueio)."
                   " Postagem: pasta pronta, ou ligue o serviço de postagem.")  # fmt: skip
            return Situacao(SO_LEITURA, self.porta, msg, pode_ler=True,
                            detalhe={"perfil": self.endereco_perfil})  # fmt: skip
        if self.rede in LE_VIDEO:
            return Situacao(
                SO_LEITURA, self.porta,
                "Esta rede esconde os números de quem não está logado: a leitura pública só "
                "tenta pelo link de cada vídeo e costuma falhar. Para números garantidos, ligue "
                "o serviço de postagem (Upload-Post) nesta conta, ou digite os números.",
                pode_ler=True,
            )  # fmt: skip
        return Situacao(
            SO_LEITURA, self.porta,
            "Esta rede não tem leitura pública que a fábrica consiga usar. Poste pela pasta "
            "pronta e digite os números (ou importe o relatório da plataforma).",
            pode_ler=False,
        )  # fmt: skip

    # ------------------------------------------------------------ leitura

    def _opcoes(self) -> dict[str, Any]:
        from fabrica.providers.ytdlp import _Calado

        return {"quiet": True, "no_warnings": True, "noprogress": True, "logger": _Calado(),
                "socket_timeout": 30, "retries": 2,
                "allowed_extractors": list(EXTRATORES)}  # fmt: skip

    def _extrair(self, ydl: Any, endereco: str) -> dict[str, Any]:
        from fabrica.providers.ytdlp import traduzir_erro

        try:
            info = ydl.extract_info(endereco, download=False)
        except Exception as exc:  # noqa: BLE001
            raise IntegracaoErro(traduzir_erro(exc, self.rede)) from None
        if not isinstance(info, dict):
            raise IntegracaoErro("a rede não devolveu nada para esse endereço")
        return info

    def listar_videos(self, limite: int = 30) -> list[VideoLido]:
        if self.rede not in LISTA_PERFIL or not self.endereco_perfil:
            raise NaoSuportado(
                f"a leitura pública não lista perfis do {self.rede}: cole o link de cada vídeo"
            )
        _conferir(self.endereco_perfil)
        opts = self._opcoes() | {"extract_flat": "in_playlist", "playlistend": limite}
        with _youtube_dl(opts) as ydl:
            info = self._extrair(ydl, self.endereco_perfil)
        entradas = [e for e in (info.get("entries") or []) if isinstance(e, dict)][:limite]
        videos = [video_de_info(e) for e in entradas]
        # A lista rasa do TikTok e do YouTube já traz visualizações; o que faltar é lido um
        # vídeo por vez, com pausa (educação com a rede, nada de paralelo).
        faltando = [v.endereco for v in videos if v.visualizacoes is None and v.endereco]
        if faltando:
            # casar pelo id: o detalhe volta com outro endereço (watch?v= em vez de /shorts/)
            detalhados = {v.id_externo: v for v in self.ler_metricas(faltando, ignorar_erros=True)}
            videos = [_juntar(v, detalhados[v.id_externo]) if v.id_externo in detalhados else v
                      for v in videos]  # fmt: skip
        return [v for v in videos if v.id_externo]

    def ler_metricas(self, enderecos: list[str], *, ignorar_erros: bool = False
                     ) -> list[VideoLido]:  # fmt: skip
        saida: list[VideoLido] = []
        inicio = time.monotonic()
        with _youtube_dl(self._opcoes() | {"noplaylist": True}) as ydl:
            for i, endereco in enumerate(enderecos):
                if time.monotonic() - inicio > TEMPO_MAXIMO_S:
                    if ignorar_erros:
                        break
                    raise IntegracaoErro(f"a leitura passou de {TEMPO_MAXIMO_S:.0f} s: o resto "
                                         "fica para a próxima sincronização")  # fmt: skip
                if i and self.pausa_s > 0:
                    time.sleep(self.pausa_s)
                try:
                    _conferir(endereco)
                    if rede_do_endereco(endereco) not in LE_VIDEO:
                        raise NaoSuportado(
                            "a leitura pública não lê vídeos desta rede: digite os números à mão"
                        )
                    lido = video_de_info(self._extrair(ydl, endereco))
                    if not lido.endereco:
                        lido.endereco = endereco
                    saida.append(lido)
                except IntegracaoErro:
                    if not ignorar_erros:
                        raise
        return saida

    def publicar(self, pedido: PedidoPublicacao) -> ResultadoPublicacao:
        raise NaoSuportado(
            "esta conta está só em leitura: use a pasta pronta (você posta e cola o link) ou "
            "ligue o serviço de postagem para esta conta"
        )

"""Provedor YT-DLP: coleta de vídeos de referência (SPEC-010).

Atende duas capacidades, pelo mesmo contrato `run(ctx)` dos outros provedores:

- `collect.list`: lista os vídeos de um perfil/canal e as métricas públicas, sem baixar.
  Devolve um JSON (`lista`), no mesmo estilo em que a transcrição devolve `transcricao`.
- `collect.download`: baixa UM vídeo (até 1080p, mp4) e devolve `video` + `info` (JSON).

`externo = False`: ele TRAZ dados para esta máquina; nunca envia mídia nossa para fora.
Nada de contornar proteção, proxy ou paralelismo: uma chamada por vez, com pausa entre
vídeos. Quando a rede pede login, a mensagem diz isso em português e para por aí.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult

PAUSA_ENTRE_VIDEOS_S = 1.5
ALTURA_MAXIMA = 1080
MB = 1024 * 1024

NOME_PLATAFORMA = {"youtube": "O YouTube", "tiktok": "O TikTok", "instagram": "O Instagram"}
# Nomes dos extratores do yt-dlp (expressões, sem diferença de maiúscula) que podem rodar.
EXTRATORES_PERMITIDOS = (r"youtube.*", r"tiktok.*", r"instagram.*")
PLATAFORMAS_ACEITAS = "YouTube, TikTok ou Instagram"
TAREFA_COOKIES = '"Arquivo de cookies para a coleta" em Preciso de você'


def _youtube_dl(opts: dict[str, Any]) -> Any:
    """Cria o YoutubeDL. Os testes trocam esta função por um falso: nenhum teste usa a rede."""
    import yt_dlp

    return yt_dlp.YoutubeDL(opts)


def _versao() -> str:
    try:
        from yt_dlp.version import __version__

        return __version__
    except Exception:  # noqa: BLE001
        return ""


class _Calado:
    """Logger mudo: os erros chegam pela exceção (já traduzida), não pelo terminal."""

    def debug(self, _msg: str) -> None: ...

    def info(self, _msg: str) -> None: ...

    def warning(self, _msg: str) -> None: ...

    def error(self, _msg: str) -> None: ...


# ---------------------------------------------------------------- tradução de erros

_PRIVADO_PRIMEIRO = ("private video", "video is private", "account is private", "is private")
_LOGIN = (
    "sign in", "log in", "login", "logged-in", "cookies", "confirm your age", "age-restricted",
    "age restricted", "inappropriate for some users", "not a bot", "captcha", "rate-limit",
    "rate limit", "authentication", "verify",
)  # fmt: skip
_REMOVIDO = (
    "has been removed", "video unavailable", "no longer available", "been terminated",
    "not available", "does not exist", "http error 404", "deleted", "unavailable",
)  # fmt: skip
_ENDERECO = ("unsupported url", "is not a valid url", "no suitable extractor")
_SEM_REDE = (
    "getaddrinfo", "failed to resolve", "name or service not known", "nodename nor servname",
    "temporary failure in name resolution", "network is unreachable", "timed out",
    "connection refused", "connection reset", "urlopen error", "no route to host",
    "errno 11001", "unable to connect", "connectionerror",
)  # fmt: skip


def traduzir_erro(exc: BaseException | str, plataforma: str = "outro") -> str:
    """Erro do coletor → frase em português que diz o que fazer. Sem caminho de cookies."""
    settings = get_settings()
    texto = settings.scrub(str(exc))
    # O marcador do arquivo de cookies não conta como pista de "pediu login".
    low = texto.replace("[arquivo de cookies]", "").lower()
    nome = NOME_PLATAFORMA.get(plataforma, "A rede")
    if any(k in low for k in _PRIVADO_PRIMEIRO):
        return (
            "Este conteúdo é privado: só o dono e quem ele autorizou conseguem ver. "
            "A fábrica não acessa conteúdo privado; escolha outro vídeo ou perfil."
        )
    if any(k in low for k in _LOGIN):
        if settings.cookies_file:
            return (
                f"{nome} pediu login mesmo com o arquivo de cookies configurado. O arquivo "
                f"pode ter vencido: gere um novo (veja a tarefa {TAREFA_COOKIES})."
            )
        return (
            f'{nome} pediu login ou confirmação (idade ou "não sou robô") para mostrar este '
            "conteúdo. A fábrica não contorna essa proteção. Se esta rede for importante, "
            f"veja a tarefa {TAREFA_COOKIES}."
        )
    if any(k in low for k in _ENDERECO):
        return (
            "Endereço não reconhecido. Cole o endereço completo de um perfil ou de um vídeo "
            f"do {PLATAFORMAS_ACEITAS}, começando com https://."
        )
    if any(k in low for k in _SEM_REDE):
        return (
            "Sem internet ou a rede não respondeu. Confira a conexão e tente de novo em "
            "alguns minutos."
        )
    if any(k in low for k in _REMOVIDO):
        return (
            "Este vídeo foi removido ou não está disponível (pode estar bloqueado no seu país). "
            "Confira o endereço abrindo no navegador."
        )
    linha = texto.strip().splitlines()[0] if texto.strip() else type(exc).__name__
    linha = linha.removeprefix("ERROR: ").strip()
    return f"A coleta falhou: {linha[:300]}"


# ---------------------------------------------------------------- normalização


def _int(value: Any) -> int | None:
    """Número informado ou None. Desconhecido nunca vira zero."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _data(info: dict[str, Any]) -> str | None:
    """Data de publicação em ISO (UTC), ou None quando a rede não informou."""
    for key in ("timestamp", "release_timestamp"):
        ts = _float(info.get(key))
        if ts:
            return datetime.fromtimestamp(ts, UTC).isoformat()
    for key in ("upload_date", "release_date"):
        raw = info.get(key)
        if isinstance(raw, str) and len(raw) == 8 and raw.isdigit():
            return datetime.strptime(raw, "%Y%m%d").replace(tzinfo=UTC).isoformat()
    return None


def _endereco(info: dict[str, Any]) -> str:
    for key in ("webpage_url", "original_url", "url"):
        value = info.get(key)
        if isinstance(value, str) and value.startswith("http"):
            return value
    return ""


def normalizar_video(info: dict[str, Any]) -> dict[str, Any]:
    return {
        "id_externo": str(info.get("id") or ""),
        "endereco": _endereco(info),
        "titulo": str(info.get("title") or ""),
        "autor": str(info.get("uploader") or info.get("channel") or info.get("creator") or ""),
        "duracao": _float(info.get("duration")),
        "publicado_em": _data(info),
        "visualizacoes": _int(info.get("view_count")),
        "curtidas": _int(info.get("like_count")),
        "comentarios": _int(info.get("comment_count")),
        "altura": _int(info.get("height")),
    }


def _mesclar(raso: dict[str, Any], completo: dict[str, Any]) -> dict[str, Any]:
    """O detalhe do vídeo vence; o que ele não trouxe fica como veio da lista."""
    return {k: v if completo.get(k) in (None, "") else completo[k] for k, v in raso.items()}


# ---------------------------------------------------------------- provedor


class YtDlp:
    id = "yt-dlp"
    externo = False  # traz dados públicos para cá; não envia mídia nossa para fora

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability == Cap.COLLECT_LIST:
            return self._listar(ctx)
        if ctx.capability == Cap.COLLECT_DOWNLOAD:
            return self._baixar(ctx)
        raise ProviderError(f"yt-dlp não atende a capacidade {ctx.capability}")

    @staticmethod
    def _opcoes() -> dict[str, Any]:
        opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "logger": _Calado(),
            "socket_timeout": 30,
            "retries": 2,
            # Só os extratores das redes aceitas. Sem o extrator genérico, um endereço (ou um
            # redirecionamento) para um site qualquer, inclusive da rede interna, não é aberto.
            "allowed_extractors": list(EXTRATORES_PERMITIDOS),
        }
        cookies = get_settings().cookies_file
        if cookies:
            if not Path(cookies).is_file():
                raise ProviderError(
                    "O arquivo de cookies indicado em FABRICA_COOKIES_FILE não foi encontrado. "
                    f"Confira o .env (veja a tarefa {TAREFA_COOKIES})."
                )
            opts["cookiefile"] = str(cookies)
        return opts

    @staticmethod
    def _extrair(ydl: Any, url: str, plataforma: str) -> dict[str, Any]:
        try:
            info = ydl.extract_info(url, download=False)
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001 - qualquer falha do coletor vira frase legível
            raise ProviderError(traduzir_erro(exc, plataforma)) from None
        if not isinstance(info, dict):
            raise ProviderError("A rede não devolveu nenhuma informação para esse endereço.")
        return info

    # ------------------------------------------------------------ listar

    def _listar(self, ctx: RunContext) -> RunResult:
        url = str(ctx.params["endereco"])
        plataforma = str(ctx.params.get("plataforma", "outro"))
        limite = max(1, int(ctx.params.get("limite", 30)))
        detalhar = bool(ctx.params.get("detalhar", True))
        pausa = float(ctx.params.get("pausa_s", PAUSA_ENTRE_VIDEOS_S))
        base = self._opcoes()
        with _youtube_dl(base | {"extract_flat": "in_playlist", "playlistend": limite}) as ydl:
            info = self._extrair(ydl, url, plataforma)
        if info.get("_type") in ("playlist", "multi_video") or "entries" in info:
            entradas = [e for e in (info.get("entries") or []) if isinstance(e, dict)][:limite]
        else:
            entradas = [info]  # colaram o endereço de um vídeo só
        videos: list[dict[str, Any]] = []
        avisos: list[str] = []
        detalhados = 0
        with _youtube_dl(base | {"noplaylist": True}) as ydl:
            for i, entrada in enumerate(entradas):
                video = normalizar_video(entrada)
                if video["endereco"]:
                    try:  # o endereço de cada vídeo veio da rede: confere antes de abrir
                        conferir_enderecos_finais({"webpage_url": video["endereco"]})
                    except ProviderError as exc:
                        avisos.append(f"{video['id_externo'] or video['endereco']}: {exc}")
                        continue
                if detalhar and video["endereco"]:
                    if i > 0 and pausa > 0:
                        time.sleep(pausa)  # educação com a rede: um vídeo por vez
                    try:
                        completo = self._extrair(ydl, video["endereco"], plataforma)
                        video = _mesclar(video, normalizar_video(completo))
                        detalhados += 1
                    except ProviderError as exc:
                        avisos.append(f"{video['id_externo'] or video['endereco']}: {exc}")
                if video["id_externo"]:
                    videos.append(video)
        perfil = {
            "nome": str(info.get("channel") or info.get("uploader") or info.get("title") or ""),
            "seguidores": _int(info.get("channel_follower_count")),
        }
        out = ctx.workdir / "lista.json"
        out.write_text(
            json.dumps({"perfil": perfil, "videos": videos, "avisos": avisos}, ensure_ascii=False),
            encoding="utf-8",
        )
        return RunResult(
            outputs={"lista": out},
            evidence=Evidence.EXTERNAL,  # dados de fora da fábrica, não gerados aqui
            model="yt-dlp",
            model_version=_versao(),
            cost_basis={"tipo": "cpu-local", "videos": len(videos), "detalhados": detalhados},
        )

    # ------------------------------------------------------------ baixar

    def _baixar(self, ctx: RunContext) -> RunResult:
        url = str(ctx.params["endereco"])
        plataforma = str(ctx.params.get("plataforma", "outro"))
        max_s = float(ctx.params.get("max_segundos", 180))
        max_mb = float(ctx.params.get("max_mb", 200))
        limite_bytes = int(max_mb * MB)
        h = ALTURA_MAXIMA
        opts = self._opcoes() | {
            "noplaylist": True,
            "format": (
                f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/b[height<={h}][ext=mp4]/"
                f"bv*[height<={h}]+ba/b[height<={h}]"
            ),
            "merge_output_format": "mp4",
            "outtmpl": str(ctx.workdir / "%(id)s.%(ext)s"),
            "max_filesize": limite_bytes,
            "ffmpeg_location": str(Path(get_settings().tool("ffmpeg")).parent),
        }
        with _youtube_dl(opts) as ydl:
            info = self._extrair(ydl, url, plataforma)
            if info.get("_type") in ("playlist", "multi_video") or "entries" in info:
                raise ProviderError(
                    "Esse endereço é de um perfil ou lista, não de um vídeo. "
                    "Cole o endereço de um vídeo só."
                )
            duracao = _float(info.get("duration"))
            if duracao is not None and duracao > max_s:
                raise ProviderError(_longo_demais(duracao, max_s))
            previsto = _tamanho_previsto(info)
            if previsto is not None and previsto > limite_bytes:
                raise ProviderError(_grande_demais(previsto, max_mb))
            conferir_enderecos_finais(info)
            try:
                info = ydl.process_ie_result(info, download=True) or info
            except Exception as exc:  # noqa: BLE001
                raise ProviderError(traduzir_erro(exc, plataforma)) from None
        arquivo = _arquivo_baixado(info, ctx.workdir)
        if arquivo is None:
            raise ProviderError(
                "O download não terminou. O vídeo pode ser maior que o limite de "
                f"{max_mb:.0f} MB; tente outro vídeo ou aumente o limite."
            )
        tamanho = arquivo.stat().st_size
        if tamanho > limite_bytes:
            arquivo.unlink(missing_ok=True)
            raise ProviderError(_grande_demais(tamanho, max_mb))
        medido = ffmpeg.probe(arquivo).duration
        if medido > max_s + 1:
            arquivo.unlink(missing_ok=True)
            raise ProviderError(_longo_demais(medido, max_s))
        meta = normalizar_video(info) | {"bytes": tamanho, "duracao_medida": medido}
        if not meta["endereco"]:
            meta["endereco"] = url
        info_path = ctx.workdir / "info.json"
        info_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        return RunResult(
            outputs={"video": arquivo, "info": info_path},
            evidence=Evidence.EXTERNAL,
            model="yt-dlp",
            model_version=_versao(),
            cost_basis={"tipo": "cpu-local", "bytes": tamanho},
        )


def _longo_demais(segundos: float, max_s: float) -> str:
    return (
        f"O vídeo tem {segundos:.0f} s e o limite é {max_s:.0f} s. Escolha um vídeo mais curto "
        "ou aumente o limite de duração."
    )


def _grande_demais(bytes_: float, max_mb: float) -> str:
    return (
        f"O vídeo tem cerca de {bytes_ / MB:.0f} MB e o limite é {max_mb:.0f} MB. Escolha um "
        "vídeo menor ou aumente o limite de tamanho."
    )


def _hosts_finais(info: dict[str, Any]) -> list[str]:
    """Hosts de onde o vídeo vai ser de fato puxado (página final e arquivos dos formatos)."""
    from urllib.parse import urlsplit

    urls = [info.get("webpage_url"), info.get("url")]
    for formato in info.get("requested_formats") or []:
        if isinstance(formato, dict):
            urls.append(formato.get("url"))
    hosts: list[str] = []
    for url in urls:
        if isinstance(url, str) and url.startswith(("http://", "https://")):
            host = urlsplit(url).hostname or ""
            if host and host not in hosts:
                hosts.append(host)
    return hosts


def conferir_enderecos_finais(info: dict[str, Any]) -> None:
    """Confere de novo, DEPOIS da extração, os endereços que o yt-dlp vai abrir para baixar.

    A conferência do endereço colado acontece antes; a rede pode ter mandado para outro
    lugar (redirecionamento) no caminho. Mesma regra da coleta: interno ou que não resolve
    é recusado e nada é baixado.
    """
    from fabrica import coleta

    for host in _hosts_finais(info):
        try:
            coleta._conferir_destino(host)
        except coleta.ColetaError as exc:
            raise ProviderError(
                f"A rede mandou baixar o vídeo de outro endereço, que não passou na conferência "
                f"({host}): {exc} Nada foi baixado."
            ) from None


def _tamanho_previsto(info: dict[str, Any]) -> int | None:
    formatos = info.get("requested_formats") or [info]
    total = 0
    for f in formatos:
        size = _int(f.get("filesize")) or _int(f.get("filesize_approx"))
        if size is None:
            return None
        total += size
    return total or None


def _arquivo_baixado(info: dict[str, Any], workdir: Path) -> Path | None:
    for item in info.get("requested_downloads") or []:
        path = item.get("filepath")
        if path and Path(path).is_file():
            return Path(path)
    for suffix in (".mp4", ".mkv", ".webm", ".mov"):
        found = sorted(workdir.glob(f"*{suffix}"))
        if found:
            return found[0]
    return None

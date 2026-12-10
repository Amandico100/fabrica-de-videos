"""Coleta e mineração de vídeos de referência (SPEC-010).

Fluxo: o projeto ACOMPANHA perfis/canais de outras pessoas → a fábrica RECOLHE a lista de
vídeos com métricas públicas → aponta os que saíram FORA DA CURVA daquele perfil → o dono
BAIXA os melhores como fonte de "referência" (vídeo de terceiros, só estudo local).

Coleta não é um trabalho do motor (não transforma vídeo): é um serviço que escolhe o
coletor pelo catálogo (`collect.list` / `collect.download`), chama pelo contrato comum
`Provider.run(ctx)` e registra quem fez, quanto tempo levou e quando.
"""

from __future__ import annotations

import json
import re
import shutil
import statistics
import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from fabrica import catalog, services
from fabrica.config import get_settings
from fabrica.db import Perfil, Rights, Source, VideoMinerado, now, session_scope
from fabrica.providers import get_provider
from fabrica.providers.base import Cap, ProviderError, RunContext

# ---------------------------------------------------------------- regras (constantes com nome)

MINIMO_VIDEOS_PARA_MEDIANA = 5  # com menos que isto, "vezes a mediana" fica nulo
VEZES_ESTOUROU = 5.0  # ≥ 5× a mediana do perfil
VEZES_ACIMA_DO_NORMAL = 2.0  # ≥ 2× a mediana do perfil
LIMITE_PADRAO = 30  # vídeos por coleta
DURACAO_MAXIMA_PADRAO_S = 180.0
TAMANHO_MAXIMO_PADRAO_MB = 200.0

ESTOUROU = "estourou"
ACIMA_DO_NORMAL = "acima_do_normal"
NORMAL = "normal"

SITUACOES = ("novo", "coletando", "pronto", "erro")


class ColetaError(services.ServiceError):
    """Falha esperada da coleta, já em português e dizendo o que fazer."""


# ---------------------------------------------------------------- endereços


def plataforma_de(endereco: str) -> str:
    host = (urlsplit(endereco.strip()).hostname or "").lower()
    host = host.removeprefix("www.").removeprefix("m.")
    if host in ("youtube.com", "youtu.be", "music.youtube.com") or host.endswith(".youtube.com"):
        return "youtube"
    if host == "tiktok.com" or host.endswith(".tiktok.com"):
        return "tiktok"
    if host == "instagram.com" or host.endswith(".instagram.com"):
        return "instagram"
    return "outro"


_CANAL_YOUTUBE = re.compile(r"^/(@[^/]+|channel/[^/]+|c/[^/]+|user/[^/]+)/?$")
_NOMES_INTERNOS = ("localhost", "localhost.localdomain", "ip6-localhost", "ip6-loopback")
_SUFIXOS_INTERNOS = (".localhost", ".local", ".internal", ".lan", ".home.arpa")


def _resolver(host: str) -> list[str]:
    """IPs para os quais o nome aponta. Separado para os testes trocarem (sem DNS em teste)."""
    import socket

    try:
        return sorted({info[4][0] for info in socket.getaddrinfo(host, None)})
    except (OSError, UnicodeError):
        return []  # não resolveu: `_conferir_destino` recusa (não dá para conferir)


def _ipv4_antigo(texto: str) -> str | None:
    """IPv4 escrito no jeito antigo que o sistema ainda aceita (`127.1`, `0x7f.1`,
    `2130706433`, `0177.0.0.1`) → forma normal ("127.0.0.1"). None se não for isso."""
    partes = texto.split(".")
    if not 1 <= len(partes) <= 4:
        return None
    numeros: list[int] = []
    for parte in partes:
        try:
            if parte.lower().startswith("0x"):
                numeros.append(int(parte[2:] or "0", 16))
            elif len(parte) > 1 and parte.startswith("0"):
                numeros.append(int(parte, 8))
            else:
                numeros.append(int(parte, 10))
        except ValueError:
            return None
    # O último pedaço ocupa todos os bytes que sobraram (regra do inet_aton).
    *altos, ultimo = numeros
    if any(n > 255 for n in altos) or ultimo >= 256 ** (4 - len(altos)):
        return None
    valor = ultimo
    for i, n in enumerate(altos):
        valor += n << (8 * (3 - i))
    return ".".join(str((valor >> s) & 255) for s in (24, 16, 8, 0))


def _ip_interno(texto: str) -> bool:
    import ipaddress

    texto = texto.split("%")[0]
    try:
        ip = ipaddress.ip_address(_ipv4_antigo(texto) or texto)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return not ip.is_global or ip.is_multicast


def _conferir_destino(host: str) -> None:
    """Recusa endereço da própria máquina ou da rede interna (loopback, IP privado,
    link-local, `localhost`...), nome que aponta para qualquer um desses e nome que não
    resolve na hora da conferência. A coleta busca coisas da
    internet; apontar para dentro deixaria qualquer página fazer a fábrica falar com o painel
    (127.0.0.1:8600) ou com o roteador."""
    host = host.strip("[]").rstrip(".").lower()
    recusa = ColetaError(
        "Esse endereço aponta para esta máquina ou para a rede interna, e a coleta só busca "
        "vídeos na internet. Cole o endereço público do perfil ou do vídeo (https://...)."
    )
    if host in _NOMES_INTERNOS or host.endswith(_SUFIXOS_INTERNOS) or _ip_interno(host):
        raise recusa
    if "." not in host and ":" not in host:
        raise recusa  # nome sem domínio (ex.: "roteador") só existe na rede interna
    ips = _resolver(host)
    if not ips:
        # Sem endereço não dá para conferir; e um nome que só "resolve" depois (ex.: troca
        # de DNS) não pode passar sem conferência.
        raise ColetaError(
            "Não consegui achar o endereço desse site agora (sem internet ou nome errado). "
            "Confira o endereço e a conexão e tente de novo."
        )
    # Basta UM endereço interno para recusar: o coletor pode usar qualquer um da lista.
    if any(_ip_interno(ip) for ip in ips):
        raise recusa


def normalizar_endereco(endereco: str) -> str:
    """Confere que é um endereço web público e arruma o de canal do YouTube (aba Vídeos)."""
    endereco = (endereco or "").strip()
    partes = urlsplit(endereco)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        raise ColetaError(
            "Endereço não reconhecido. Cole o endereço completo de um perfil ou de um vídeo, "
            "começando com https://."
        )
    _conferir_destino(partes.hostname)
    if plataforma_de(endereco) == "youtube" and _CANAL_YOUTUBE.match(partes.path):
        # A raiz do canal mostra abas; a lista de vídeos mora em /videos (ou /shorts).
        return f"{partes.scheme}://{partes.netloc}{partes.path.rstrip('/')}/videos"
    return endereco


# ---------------------------------------------------------------- pontuação (função pura)


@dataclass(frozen=True)
class Pontuacao:
    vezes_a_mediana: float | None
    visualizacoes_por_dia: float | None
    selo: str | None  # estourou | acima_do_normal | normal | None (sem base para comparar)
    motivo: str = ""  # por que não deu para comparar, quando selo é None


def classificar(vezes: float | None) -> str | None:
    if vezes is None:
        return None
    if vezes >= VEZES_ESTOUROU:
        return ESTOUROU
    if vezes >= VEZES_ACIMA_DO_NORMAL:
        return ACIMA_DO_NORMAL
    return NORMAL


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def visualizacoes_por_dia(
    views: int | None, publicado: datetime | None, agora: datetime
) -> float | None:
    """Visualizações por dia desde a publicação (mínimo de 1 dia). Nulo se faltar dado."""
    publicado = _utc(publicado)
    if views is None or publicado is None:
        return None
    dias = max((_utc(agora) - publicado).total_seconds() / 86400, 1.0)  # type: ignore[operator]
    return round(views / dias, 1)


def pontuar(
    videos: Sequence[tuple[int | None, datetime | None]], agora: datetime | None = None
) -> list[Pontuacao]:
    """Para cada (visualizações, publicado_em) de UM perfil: quantas vezes a mediana do perfil.

    Regra simples, não estudo estatístico: a mediana dos vídeos recolhidos é o "normal"
    daquele perfil. Visualização desconhecida não entra na conta e nunca vira zero.
    """
    agora = _utc(agora) or datetime.now(UTC)
    conhecidas = [v for v, _ in videos if v is not None]
    mediana: float | None = None
    motivo_geral = ""
    if len(conhecidas) < MINIMO_VIDEOS_PARA_MEDIANA:
        motivo_geral = (
            f"precisa de pelo menos {MINIMO_VIDEOS_PARA_MEDIANA} vídeos com visualizações "
            f"conhecidas neste perfil (há {len(conhecidas)})"
        )
    else:
        mediana = float(statistics.median(conhecidas))
        if mediana <= 0:
            mediana, motivo_geral = None, "a mediana de visualizações deste perfil é zero"
    resultado: list[Pontuacao] = []
    for views, publicado in videos:
        por_dia = visualizacoes_por_dia(views, publicado, agora)
        if views is None:
            resultado.append(Pontuacao(None, por_dia, None, "visualizações não informadas"))
        elif mediana is None:
            resultado.append(Pontuacao(None, por_dia, None, motivo_geral))
        else:
            vezes = round(views / mediana, 2)
            resultado.append(Pontuacao(vezes, por_dia, classificar(vezes)))
    return resultado


# ---------------------------------------------------------------- perfis


def _projeto(session: Session, projeto: str):
    return services.get_project(session, projeto)


def acompanhar(projeto: str, endereco: str) -> str:
    """Cadastra o perfil no projeto (ou devolve o que já existe). Devolve o id."""
    endereco = normalizar_endereco(endereco)
    with session_scope() as session:
        project = _projeto(session, projeto)
        existente = session.scalar(
            select(Perfil).where(Perfil.project_id == project.id, Perfil.endereco == endereco)
        )
        if existente:
            return existente.id
        perfil = Perfil(
            project_id=project.id, endereco=endereco, plataforma=plataforma_de(endereco)
        )
        session.add(perfil)
        session.flush()
        return perfil.id


def remover_perfil(perfil_id: str) -> None:
    """Para de acompanhar. Vídeo já baixado continua (vira avulso); o resto sai da lista."""
    with session_scope() as session:
        perfil = session.get(Perfil, perfil_id)
        if perfil is None:
            raise ColetaError("perfil não encontrado")
        for video in session.scalars(
            select(VideoMinerado).where(VideoMinerado.perfil_id == perfil_id)
        ):
            if video.source_id:
                video.perfil_id = None
            else:
                session.delete(video)
        session.flush()
        session.delete(perfil)


def perfis(projeto: str) -> list[dict[str, Any]]:
    with session_scope() as session:
        project = _projeto(session, projeto)
        lista = session.scalars(
            select(Perfil).where(Perfil.project_id == project.id).order_by(Perfil.criado_em)
        ).all()
        return [perfil_dict(session, p) for p in lista]


def perfil_dict(session: Session, perfil: Perfil) -> dict[str, Any]:
    total = len(
        session.scalars(select(VideoMinerado.id).where(VideoMinerado.perfil_id == perfil.id)).all()
    )
    return {
        "id": perfil.id,
        "projeto_id": perfil.project_id,
        "endereco": perfil.endereco,
        "plataforma": perfil.plataforma,
        "nome": perfil.nome,
        "seguidores": perfil.seguidores,
        "situacao": perfil.situacao,
        "criado_em": _iso(perfil.criado_em),
        "ultima_coleta_em": _iso(perfil.ultima_coleta_em),
        "ultimo_erro": perfil.ultimo_erro,
        "videos_total": total,
        "ultima_coleta": perfil.meta,
    }


def marcar_coletando(perfil_id: str) -> None:
    with session_scope() as session:
        perfil = session.get(Perfil, perfil_id)
        if perfil is None:
            raise ColetaError("perfil não encontrado")
        perfil.situacao = "coletando"
        perfil.ultimo_erro = ""


def recuperar_presas() -> list[str]:
    """Coleta que estava "coletando" quando a fábrica fechou vira erro com motivo legível."""
    with session_scope() as session:
        presas = session.scalars(select(Perfil).where(Perfil.situacao == "coletando")).all()
        for perfil in presas:
            perfil.situacao = "erro"
            perfil.ultimo_erro = (
                "A coleta foi interrompida (a fábrica foi fechada). Clique em Atualizar."
            )
        return [p.id for p in presas]


def _workdir(project_id: str, tipo: str) -> Path:
    # Sempre dentro de dados/ (fora do git): vídeo de terceiros não sai desta pasta.
    folder = get_settings().coleta_dir / project_id / tipo / uuid.uuid4().hex[:10]
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _rodar(capacidade: str, params: dict[str, Any], workdir: Path):
    """Escolhe o coletor pelo catálogo e roda. Devolve (resultado, entrada, segundos)."""
    entry = catalog.choose(capacidade)
    provider = get_provider(entry.provider)
    inicio = time.monotonic()
    ctx = RunContext(capability=capacidade, params=params, inputs={}, workdir=workdir,
                     entry=entry.raw)  # fmt: skip
    result = provider.run(ctx)
    return result, entry, round(time.monotonic() - inicio, 2)


def recolher(perfil_id: str, *, limite: int = LIMITE_PADRAO, detalhar: bool = True) -> dict:
    """Recolhe a lista de vídeos do perfil com métricas públicas. Pode levar minutos."""
    with session_scope() as session:
        perfil = session.get(Perfil, perfil_id)
        if perfil is None:
            raise ColetaError("perfil não encontrado")
        perfil.situacao = "coletando"
        perfil.ultimo_erro = ""
        endereco, plataforma, project_id = perfil.endereco, perfil.plataforma, perfil.project_id
    try:
        endereco = normalizar_endereco(endereco)  # perfil antigo, gravado antes desta regra
    except ColetaError as exc:
        _anotar_erro(perfil_id, str(exc))
        raise
    workdir = _workdir(project_id, "listas")
    params = {"endereco": endereco, "plataforma": plataforma, "limite": limite,
              "detalhar": detalhar}  # fmt: skip
    try:
        result, entry, segundos = _rodar(Cap.COLLECT_LIST, params, workdir)
        dados = json.loads(result.outputs["lista"].read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - o erro fica escrito no perfil, para o painel
        motivo = _motivo(exc)
        _anotar_erro(perfil_id, motivo)
        raise ColetaError(motivo) from None
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    coletado_em = now()
    with session_scope() as session:
        perfil = session.get(Perfil, perfil_id)
        assert perfil is not None
        for video in dados.get("videos", []):
            _gravar_video(session, project_id, perfil_id, plataforma, video, coletado_em)
        session.flush()
        _atualizar_pontuacao(session, perfil_id)
        info = dados.get("perfil") or {}
        perfil.nome = info.get("nome") or perfil.nome
        perfil.seguidores = info.get("seguidores")
        perfil.situacao = "pronto"
        perfil.ultima_coleta_em = coletado_em
        perfil.ultimo_erro = ""
        perfil.meta = {
            "provedor": entry.provider,
            "modelo": entry.id,
            "versao": result.model_version,
            "segundos": segundos,
            "videos": len(dados.get("videos", [])),
            "avisos": dados.get("avisos", [])[:10],
            "custo_usd": 0.0,
            "base_custo": result.cost_basis,
            "evidencia": result.evidence,
        }
        return perfil_dict(session, perfil)


def _motivo(exc: BaseException) -> str:
    if isinstance(exc, ProviderError | services.ServiceError | catalog.CatalogError):
        return get_settings().scrub(str(exc))
    return get_settings().scrub(f"A coleta falhou por um erro interno: {exc!r}")


def _anotar_erro(perfil_id: str, motivo: str) -> None:
    with session_scope() as session:
        perfil = session.get(Perfil, perfil_id)
        if perfil is not None:
            perfil.situacao = "erro"
            perfil.ultimo_erro = motivo


def _parse_data(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return _utc(datetime.fromisoformat(str(value)))
    except ValueError:
        return None


def _gravar_video(
    session: Session,
    project_id: str,
    perfil_id: str | None,
    plataforma: str,
    video: dict[str, Any],
    coletado_em: datetime,
) -> VideoMinerado | None:
    """Cria ou atualiza (nunca duplica) o vídeo pelo (projeto, plataforma, id externo)."""
    id_externo = str(video.get("id_externo") or "")
    if not id_externo:
        return None
    registro = session.scalar(
        select(VideoMinerado).where(
            VideoMinerado.project_id == project_id,
            VideoMinerado.plataforma == plataforma,
            VideoMinerado.id_externo == id_externo,
        )
    )
    if registro is None:
        registro = VideoMinerado(
            project_id=project_id, plataforma=plataforma, id_externo=id_externo,
            endereco=video.get("endereco") or "",
        )  # fmt: skip
        session.add(registro)
    if perfil_id:
        registro.perfil_id = perfil_id
    registro.endereco = video.get("endereco") or registro.endereco
    registro.titulo = video.get("titulo") or registro.titulo or ""
    registro.autor = video.get("autor") or registro.autor or ""
    if video.get("duracao") is not None:
        registro.duracao = video["duracao"]
    registro.publicado_em = _parse_data(video.get("publicado_em")) or registro.publicado_em
    # Métricas são uma foto desta coleta: o que veio nulo fica nulo ("não informado").
    registro.visualizacoes = video.get("visualizacoes")
    registro.curtidas = video.get("curtidas")
    registro.comentarios = video.get("comentarios")
    registro.coletado_em = coletado_em
    return registro


def _atualizar_pontuacao(session: Session, perfil_id: str) -> None:
    videos = session.scalars(
        select(VideoMinerado).where(VideoMinerado.perfil_id == perfil_id)
    ).all()
    for video, nota in zip(
        videos, pontuar([(v.visualizacoes, v.publicado_em) for v in videos]), strict=True
    ):
        video.pontuacao = nota.vezes_a_mediana


# ---------------------------------------------------------------- vídeos minerados


def _iso(value: datetime | None) -> str | None:
    return _utc(value).isoformat() if value else None


def video_dict(video: VideoMinerado, nota: Pontuacao) -> dict[str, Any]:
    return {
        "id": video.id,
        "projeto_id": video.project_id,
        "perfil_id": video.perfil_id,
        "plataforma": video.plataforma,
        "id_externo": video.id_externo,
        "endereco": video.endereco,
        "titulo": video.titulo,
        "autor": video.autor,
        "duracao": video.duracao,
        "publicado_em": _iso(video.publicado_em),
        # null = "não informado" pela rede; nunca zero no lugar de desconhecido.
        "visualizacoes": video.visualizacoes,
        "curtidas": video.curtidas,
        "comentarios": video.comentarios,
        "coletado_em": _iso(video.coletado_em),
        "vezes_a_mediana": nota.vezes_a_mediana,
        "visualizacoes_por_dia": nota.visualizacoes_por_dia,
        "selo": nota.selo,
        "motivo": nota.motivo,
        "fonte_id": video.source_id,
    }


def listar_videos(
    projeto: str, *, so_estourados: bool = False, perfil_id: str | None = None
) -> list[dict[str, Any]]:
    """Vídeos do projeto, do mais fora da curva para o menos. Sem base de comparação: no fim."""
    agora = datetime.now(UTC)
    with session_scope() as session:
        project = _projeto(session, projeto)
        query = select(VideoMinerado).where(VideoMinerado.project_id == project.id)
        if perfil_id:
            query = query.where(VideoMinerado.perfil_id == perfil_id)
        todos = session.scalars(query).all()
        grupos: dict[str | None, list[VideoMinerado]] = {}
        for video in todos:
            grupos.setdefault(video.perfil_id, []).append(video)
        linhas: list[dict[str, Any]] = []
        for grupo_id, videos in grupos.items():
            if grupo_id is None:
                avulso = "vídeo avulso: sem perfil para comparar"
                notas = [
                    Pontuacao(None, visualizacoes_por_dia(v.visualizacoes, v.publicado_em, agora),
                              None, avulso)
                    for v in videos
                ]  # fmt: skip
            else:
                notas = pontuar([(v.visualizacoes, v.publicado_em) for v in videos], agora)
            linhas.extend(video_dict(v, n) for v, n in zip(videos, notas, strict=True))
    if so_estourados:
        linhas = [x for x in linhas if x["selo"] == ESTOUROU]
    linhas.sort(
        key=lambda x: (
            x["vezes_a_mediana"] is None,
            -(x["vezes_a_mediana"] or 0),
            -(x["visualizacoes"] or 0),
        )
    )
    return linhas


# ---------------------------------------------------------------- baixar


@dataclass
class Baixado:
    fonte_id: str
    video_id: str
    ja_existia: bool


def baixar(
    projeto: str,
    alvo: str,
    *,
    max_segundos: float = DURACAO_MAXIMA_PADRAO_S,
    max_mb: float = TAMANHO_MAXIMO_PADRAO_MB,
) -> Baixado:
    """Baixa um vídeo (id minerado `vmn_...` ou endereço) e registra como fonte "referência".

    Direitos são SEMPRE "referencia": vídeo de terceiros, só estudo local. Baixar de novo o
    mesmo vídeo no mesmo projeto devolve a fonte que já existe.
    """
    alvo = (alvo or "").strip()
    with session_scope() as session:
        project = _projeto(session, projeto)
        project_id = project.id
        if alvo.startswith("vmn_"):
            minerado = session.get(VideoMinerado, alvo)
            if minerado is None or minerado.project_id != project_id:
                raise ColetaError("vídeo minerado não encontrado neste projeto")
            endereco, plataforma = minerado.endereco, minerado.plataforma
        else:
            endereco = normalizar_endereco(alvo)
            plataforma = plataforma_de(endereco)
            minerado = session.scalar(
                select(VideoMinerado).where(
                    VideoMinerado.project_id == project_id, VideoMinerado.endereco == endereco
                )
            )
        if minerado is not None and _fonte_viva(session, minerado.source_id):
            return Baixado(minerado.source_id, minerado.id, True)  # type: ignore[arg-type]
        if not endereco:
            raise ColetaError("este vídeo não tem endereço guardado; recolha o perfil de novo")
        # O endereço de um vídeo minerado veio da rede (webpage_url): confere de novo antes
        # de mandar baixar.
        endereco = normalizar_endereco(endereco)
        perfil = session.get(Perfil, minerado.perfil_id or "") if minerado else None
        perfil_endereco = perfil.endereco if perfil else ""
    workdir = _workdir(project_id, "downloads")
    params = {"endereco": endereco, "plataforma": plataforma, "max_segundos": max_segundos,
              "max_mb": max_mb}  # fmt: skip
    try:
        try:
            result, entry, segundos = _rodar(Cap.COLLECT_DOWNLOAD, params, workdir)
        except Exception as exc:  # noqa: BLE001
            raise ColetaError(_motivo(exc)) from None
        info = json.loads(result.outputs["info"].read_text(encoding="utf-8"))
        coletado_em = now()
        with session_scope() as session:
            project = _projeto(session, project_id)
            dados = info | {"endereco": info.get("endereco") or endereco}
            registro = _gravar_video(session, project_id, None, plataforma, dados, coletado_em)
            if registro is None and minerado is not None:
                registro = session.get(VideoMinerado, minerado.id)
            if registro is None:
                raise ColetaError("a rede não informou o identificador do vídeo")
            session.flush()
            if _fonte_viva(session, registro.source_id):
                return Baixado(registro.source_id, registro.id, True)  # type: ignore[arg-type]
            origem = {
                "endereco": registro.endereco or endereco,
                "plataforma": plataforma,
                "autor": registro.autor,
                "perfil": perfil_endereco,
                "titulo": registro.titulo,
                "id_externo": registro.id_externo,
                "publicado_em": _iso(registro.publicado_em),
                "metricas": {
                    "visualizacoes": registro.visualizacoes,
                    "curtidas": registro.curtidas,
                    "comentarios": registro.comentarios,
                },
                "coletado_em": _iso(coletado_em),
                "provedor": entry.provider,
                "modelo": entry.id,
                "versao": result.model_version,
                "segundos": segundos,
                "bytes": info.get("bytes"),
                "aviso": "vídeo de terceiros: só referência de estudo, não sai desta máquina",
            }
            source = services.import_source(
                session,
                project,
                result.outputs["video"],
                rights=Rights.REFERENCE,  # sempre: não existe opção de mudar aqui
                title=registro.titulo or registro.id_externo,
                origin=registro.endereco or endereco,
                meta={"coleta": origem},
            )
            registro.source_id = source.id
            return Baixado(source.id, registro.id, False)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def _fonte_viva(session: Session, source_id: str | None) -> bool:
    return bool(source_id) and session.get(Source, source_id) is not None


# ---------------------------------------------------------------- apagar (LGPD e limpeza)

CONFIRMACAO_APAGAR = "APAGAR"


def _trabalhos_que_usam(session: Session, source: Source) -> list[str]:
    """Trabalhos (de qualquer projeto) que usam a fonte ou o arquivo dela como entrada."""
    from sqlalchemy import String, cast

    from fabrica.db import Job, Task

    ids = set(session.scalars(select(Job.id).where(Job.source_id == source.id)))
    marca = f'%"{source.artifact_id}"%'
    ids |= set(
        session.scalars(select(Task.job_id).where(cast(Task.inputs, String).like(marca)))
    )
    return sorted(ids)


def _arquivo_em_uso(session: Session, artifact_id: str, *, fora_da_fonte: str) -> list[str]:
    """Onde mais o arquivo aparece (outra fonte, biblioteca, personagem, etapa)."""
    from sqlalchemy import String, cast

    from fabrica.db import Attempt, CharacterAsset, Referencia, Task

    usos: list[str] = []
    outras = session.scalars(
        select(Source.id).where(Source.artifact_id == artifact_id, Source.id != fora_da_fonte)
    ).all()
    usos += [f"fonte {s}" for s in outras]
    usos += [
        f"biblioteca {r}"
        for r in session.scalars(select(Referencia.id).where(Referencia.artifact_id == artifact_id))
    ]
    usos += [
        f"personagem {c}"
        for c in session.scalars(
            select(CharacterAsset.character_id).where(CharacterAsset.artifact_id == artifact_id)
        )
    ]
    marca = f'%"{artifact_id}"%'
    if session.scalar(select(Attempt.id).where(cast(Attempt.outputs, String).like(marca))):
        usos.append("resultado de etapa")
    if session.scalar(select(Task.id).where(cast(Task.inputs, String).like(marca))):
        usos.append("entrada de etapa")
    return usos


def _apagar_fonte(session: Session, source: Source) -> dict[str, Any]:
    """Apaga a fonte, as tomadas dela e (se ninguém mais usa) o arquivo do depósito."""
    from fabrica import artifacts
    from fabrica.db import Artifact, Shot

    artifact_id = source.artifact_id
    for minerado in session.scalars(
        select(VideoMinerado).where(VideoMinerado.source_id == source.id)
    ):
        minerado.source_id = None
    for shot in session.scalars(select(Shot).where(Shot.source_id == source.id)):
        session.delete(shot)
    session.flush()
    session.delete(source)
    session.flush()
    usos = _arquivo_em_uso(session, artifact_id, fora_da_fonte=source.id)
    resultado: dict[str, Any] = {"fonte": source.id, "arquivo": artifact_id}
    if usos:
        # Depósito por conteúdo: o mesmo arquivo serve a outro registro e fica.
        resultado["arquivo_mantido"] = f"o mesmo arquivo ainda é usado em: {', '.join(usos)}"
        return resultado
    artifact = session.get(Artifact, artifact_id)
    if artifact is not None:
        caminho = artifacts.local_path(artifact)
        session.delete(artifact)
        session.flush()
        caminho.unlink(missing_ok=True)
        resultado["arquivo_apagado"] = True
    return resultado


def apagar(alvo: str, *, confirmar: str, com_baixados: bool = False) -> dict[str, Any]:
    """Apaga um vídeo minerado (`vmn_...`) ou um perfil (`pfl_...`) e o que a coleta trouxe.

    - Vídeo minerado: some o registro (métricas, autor, título). Se ele foi baixado como
      fonte "referência" e NENHUM trabalho usa essa fonte, a fonte também some, e o arquivo
      sai do depósito quando nenhum outro registro aponta para o mesmo conteúdo. Se algum
      trabalho usa, nada é apagado e a mensagem diz quais trabalhos.
    - Perfil: para de acompanhar e apaga os vídeos minerados não baixados (o que a SPEC-010
      promete). Com `com_baixados`, apaga também os baixados que nenhum trabalho usa; os em
      uso ficam e aparecem em `mantidos` com o motivo.

    `confirmar` precisa ser exatamente "APAGAR": apagar não tem volta.
    """
    if confirmar != CONFIRMACAO_APAGAR:
        raise ColetaError(
            f'Apagar não tem volta. Para confirmar, mande confirmar="{CONFIRMACAO_APAGAR}".'
        )
    alvo = (alvo or "").strip()
    if alvo.startswith("vmn_"):
        with session_scope() as session:
            video = session.get(VideoMinerado, alvo)
            if video is None:
                raise ColetaError("vídeo minerado não encontrado")
            return {"apagado": alvo, **_apagar_video(session, video)}
    if alvo.startswith("pfl_"):
        if com_baixados:
            with session_scope() as session:
                if session.get(Perfil, alvo) is None:
                    raise ColetaError("perfil não encontrado")
                baixados = session.scalars(
                    select(VideoMinerado.id).where(
                        VideoMinerado.perfil_id == alvo, VideoMinerado.source_id.is_not(None)
                    )
                ).all()
        else:
            baixados = []
        apagados: list[str] = []
        mantidos: list[dict[str, str]] = []
        for video_id in baixados:
            try:
                with session_scope() as session:
                    _apagar_video(session, session.get(VideoMinerado, video_id))
                apagados.append(video_id)
            except ColetaError as exc:
                mantidos.append({"video": video_id, "motivo": str(exc)})
        with session_scope() as session:
            nao_baixados = session.scalars(
                select(VideoMinerado.id).where(
                    VideoMinerado.perfil_id == alvo, VideoMinerado.source_id.is_(None)
                )
            ).all()
        remover_perfil(alvo)
        return {"apagado": alvo, "videos_apagados": len(nao_baixados) + len(apagados),
                "baixados_apagados": apagados, "mantidos": mantidos}  # fmt: skip
    raise ColetaError(
        "Não reconheci o que apagar. Use o id de um vídeo minerado (vmn_...) ou de um "
        "perfil (pfl_...); eles aparecem na aba Mineração e em `fabrica coletar lista`."
    )


def _apagar_video(session: Session, video: VideoMinerado) -> dict[str, Any]:
    resultado: dict[str, Any] = {}
    source = session.get(Source, video.source_id) if video.source_id else None
    if source is not None:
        if source.rights != Rights.REFERENCE:
            raise ColetaError(
                f"a fonte {source.id} deste vídeo não é de referência (direitos "
                f"'{source.rights}'); apague-a pelo projeto, não pela coleta"
            )
        usam = _trabalhos_que_usam(session, source)
        if usam:
            raise ColetaError(
                f"Este vídeo é a fonte {source.id}, usada pelos trabalhos {', '.join(usam)}. "
                "Nada foi apagado. Apague esses trabalhos primeiro ou mantenha o vídeo."
            )
        resultado = _apagar_fonte(session, source)
    session.delete(video)
    session.flush()
    return resultado

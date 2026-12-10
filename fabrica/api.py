"""API HTTP da fábrica. O painel web e o conector MCP falam só com ela.

Rodar: `fabrica servir` → http://127.0.0.1:8600  (documentação automática em /docs)
"""

from __future__ import annotations

import logging
import queue
import tempfile
import threading
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from fabrica import (
    __version__,
    artifacts,
    catalog,
    coleta,
    engine,
    locks,
    pendencias,
    personagens,
    referencias,
    roteiro,
    services,
)
from fabrica.config import REPO_ROOT, get_settings
from fabrica.db import (
    Artifact,
    Attempt,
    Character,
    Evidence,
    Job,
    Perfil,
    Project,
    Rights,
    Source,
    Status,
    Task,
    VideoMinerado,
    session_scope,
)
from fabrica.media import ffmpeg
from fabrica.providers import metered_ids, registered
from fabrica.providers.base import Cap, ProviderError
from fabrica.recipes import all_recipes

log = logging.getLogger("fabrica.api")


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    # Se o programa foi fechado no meio de um trabalho, ele não fica "rodando" para sempre.
    recovered = engine.recover_stuck_jobs()
    if recovered:
        log.warning("trabalhos interrompidos recuperados: %s", ", ".join(recovered))
    coleta.recuperar_presas()
    yield


app = FastAPI(title="Fábrica de vídeos", version=__version__, lifespan=_lifespan)

LOCAL_HOSTS = ("127.0.0.1", "localhost", "testserver")


@app.middleware("http")
async def _so_o_proprio_painel(request: Request, call_next):
    """Pedido que altera algo só vale se partiu do próprio painel.

    Sem login, uma página qualquer aberta no mesmo navegador conseguiria mandar um
    formulário para 127.0.0.1. O navegador conta de onde o pedido saiu (`Sec-Fetch-Site`
    e `Origin`); o que vem de outro site é recusado. Linha de comando e testes não mandam
    esses cabeçalhos e passam.
    """
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        site = request.headers.get("sec-fetch-site", "")
        origin = request.headers.get("origin", "")
        foreign_origin = bool(origin) and urlsplit(origin).hostname not in LOCAL_HOSTS
        if site in ("cross-site", "same-site") or foreign_origin:
            return JSONResponse(
                {"detail": "pedido recusado: só o próprio painel pode alterar a fábrica"},
                status_code=403,
            )
    return await call_next(request)


# Ainda não existe login: a API só responde quando chamada pelo endereço da máquina local
# (fecha o ataque de troca de endereço, "DNS rebinding"). Quem barra página de terceiros é
# a conferência de origem acima.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(LOCAL_HOSTS))

WEB_DIST = REPO_ROOT / "web" / "dist"

VIDEO_SUFFIXES = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


# ---------------------------------------------------------------- execução em segundo plano


class Runner:
    """Fila única de execução: um trabalho por vez nesta máquina (a GPU fica fora dela)."""

    def __init__(self) -> None:
        self._queue: queue.Queue[str] = queue.Queue()
        self._active: set[str] = set()
        self._again: set[str] = set()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    def submit(self, job_id: str) -> bool:
        """Enfileira o trabalho. Se ele já está na fila ou rodando, fica anotado para rodar
        mais uma vez ao terminar (assim uma aprovação feita no último instante não se perde).
        Devolve False nesse caso."""
        with self._lock:
            if job_id in self._active:
                self._again.add(job_id)
                return False
            self._active.add(job_id)
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._loop, daemon=True, name="fabrica")
                self._thread.start()
        self._queue.put(job_id)
        return True

    def is_active(self, job_id: str) -> bool:
        with self._lock:
            return job_id in self._active

    def _loop(self) -> None:
        while True:
            job_id = self._queue.get()
            try:
                engine.run_job(job_id)
            except locks.Busy as exc:
                self._note(job_id, str(exc), failed=False)
            except Exception as exc:  # noqa: BLE001 - a fila não pode morrer por causa de um trabalho
                log.exception("trabalho %s caiu", job_id)
                self._note(job_id, f"o trabalho caiu por um erro interno: {exc!r}", failed=True)
            finally:
                with self._lock:
                    again = job_id in self._again
                    self._again.discard(job_id)
                    if not again:
                        self._active.discard(job_id)
                if again:
                    self._queue.put(job_id)

    @staticmethod
    def _note(job_id: str, reason: str, *, failed: bool) -> None:
        """Deixa o motivo escrito no trabalho, para o painel mostrar."""
        try:
            with session_scope() as session:
                job = session.get(Job, job_id)
                if job is not None:
                    job.error = get_settings().scrub(reason)
                    if failed:
                        job.status = Status.FAILED
        except Exception:  # noqa: BLE001
            log.exception("não consegui anotar o erro do trabalho %s", job_id)


runner = Runner()


class ColetaRunner:
    """Fila única de coletas (SPEC-010): um perfil por vez, sem paralelismo com a rede."""

    def __init__(self) -> None:
        self._queue: queue.Queue[tuple[str, int]] = queue.Queue()
        self._active: set[str] = set()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    def submit(self, perfil_id: str, limite: int) -> bool:
        with self._lock:
            if perfil_id in self._active:
                return False
            self._active.add(perfil_id)
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._loop, daemon=True, name="coleta")
                self._thread.start()
        coleta.marcar_coletando(perfil_id)
        self._queue.put((perfil_id, limite))
        return True

    def is_active(self, perfil_id: str) -> bool:
        with self._lock:
            return perfil_id in self._active

    def _loop(self) -> None:
        while True:
            perfil_id, limite = self._queue.get()
            try:
                coleta.recolher(perfil_id, limite=limite)
            except coleta.ColetaError:
                pass  # o motivo já ficou escrito no perfil
            except Exception as exc:  # noqa: BLE001 - a fila não pode morrer por uma coleta
                log.exception("coleta %s caiu", perfil_id)
                coleta._anotar_erro(perfil_id, get_settings().scrub(f"erro interno: {exc!r}"))
            finally:
                with self._lock:
                    self._active.discard(perfil_id)


coletas = ColetaRunner()


# ---------------------------------------------------------------- serialização


def _brl(usd: float) -> float:
    return round(usd * get_settings().usd_brl, 4)


def _artifact_url(artifact_id: str | None) -> str | None:
    return f"/api/artefatos/{artifact_id}" if artifact_id else None


def _attempt(attempt: Attempt) -> dict[str, Any]:
    return {
        "id": attempt.id,
        "numero": attempt.number,
        # Nota do conferente (SPEC-004): {aprovado, nota, limiar, motivo}; nulo se não houve.
        "veredito": attempt.veredito,
        "versao_trabalho": attempt.job_version,
        "provedor": attempt.provider,
        "modelo": attempt.model,
        "modelo_versao": attempt.model_version,
        "evidencia": attempt.evidence,
        "estado": attempt.status,
        "segundos": attempt.duration_s,
        "custo_usd": attempt.cost_usd,
        "custo_brl": _brl(attempt.cost_usd),
        "base_custo": attempt.cost_basis,
        "erro": attempt.error.splitlines()[0] if attempt.error else "",
        "pago": attempt.provider in metered_ids(),
        # Custo de mentira de uma etapa simulada: serve para testar a conta, não é gasto.
        "ficticio": attempt.evidence == Evidence.SIMULATED and attempt.cost_usd > 0,
        "saidas": {name: _artifact_url(aid) for name, aid in attempt.outputs.items()},
        "iniciou_em": attempt.started_at.isoformat(),
    }


def _task(task: Task) -> dict[str, Any]:
    good = task.last_good_attempt
    waiting = task.gate and task.status == Status.DONE and not task.approved
    last_verdict = (task.last_attempt.veredito or {}) if task.last_attempt else {}
    chosen = next((a.number for a in task.attempts if a.id == task.escolhida), None)
    return {
        # Conferência (SPEC-004): qual etapa esta confere e se parou reprovada.
        "confere": task.confere,
        "max_tentativas": task.max_tentativas,
        "escolhida": chosen,
        "reprovada_pelo_conferente": bool(
            task.confere and waiting and last_verdict and not last_verdict.get("aprovado")
        ),
        "chave": task.key,
        "tomada": task.shot.index if task.shot else None,
        "capacidade": task.capability,
        "estado": task.status,
        "portao": task.gate,
        "aprovada": task.approved,
        "aguardando_aprovacao": task.gate and task.status == Status.DONE and not task.approved,
        "nota": task.note,
        "provedor_escolhido": task.provider_override,
        "depende_de": task.depends_on,
        "resultado": {
            name: _artifact_url(aid) for name, aid in (good.outputs if good else {}).items()
        },
        "tentativas": [_attempt(a) for a in task.attempts],
    }


def _job_brief(session: Session, job: Job) -> dict[str, Any]:
    summary = engine.summarize(session, job.id)
    return {
        "id": job.id,
        "projeto_id": job.project_id,
        "fonte_id": job.source_id,
        "projeto_slug": job.project.slug,
        "fonte_titulo": job.source.title if job.source else "",
        # "referencia" = vídeo de terceiros, só para estudo: o painel avisa para não publicar.
        "fonte_direitos": job.source.rights if job.source else "",
        "erro": job.error,
        "receita": job.recipe,
        "modo": job.mode,
        "estado": job.status,
        "na_fila": runner.is_active(job.id),
        "versao": job.version,
        "criado_em": job.created_at.isoformat(),
        "resumo": summary.as_dict() | {"evidencia": engine.worst_evidence(summary)},
        "videos": {name.split("/")[1]: _artifact_url(aid) for name, aid in summary.outputs.items()},
    }


def _job_detail(session: Session, job: Job) -> dict[str, Any]:
    return _job_brief(session, job) | {
        "params": job.params,
        "tarefas": [_task(t) for t in job.tasks],
        "aguardando": [t.key for t in engine.waiting_approval(job)],
    }


def _source(source: Source, *, shots: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": source.id,
        "projeto_id": source.project_id,
        "titulo": source.title,
        "origem": source.origin,
        "direitos": source.rights,
        "video": _artifact_url(source.artifact_id),
        "medidas": source.probe,
        "tomadas_total": len(source.shots),
        "criado_em": source.created_at.isoformat(),
        # Origem de um vídeo baixado pela coleta: endereço, autor, métricas e data da coleta.
        "coleta": (source.meta or {}).get("coleta"),
    }
    if shots:
        data["tomadas"] = [
            {"indice": s.index, "inicio": s.start, "fim": s.end, "duracao": round(s.duration, 3),
             "tipo": s.kind, "enquadramento": (s.meta or {}).get("enquadramento")}
            for s in source.shots
        ]  # fmt: skip
    return data


def _character(character: Character) -> dict[str, Any]:
    return {
        "id": character.id,
        "projeto_id": character.project_id,
        "nome": character.name,
        "ficha": character.bible,
        "imagens": [
            {
                "id": a.id,
                "papel": a.role,
                "artefato_id": a.artifact_id,
                "url": _artifact_url(a.artifact_id),
                # Proveniência (SPEC-004): nota de semelhança (nula no mestre), estado, rótulo.
                "nota_semelhanca": (a.meta or {}).get("nota_semelhanca"),
                "estado": (a.meta or {}).get("estado"),
                "evidencia": (a.meta or {}).get("evidencia"),
                "meta": a.meta or {},
            }
            for a in character.assets
        ],  # fmt: skip
    }


def _project(session: Session, project: Project, *, full: bool = False) -> dict[str, Any]:
    jobs = session.scalars(
        select(Job).where(Job.project_id == project.id).order_by(Job.created_at.desc())
    ).all()
    data: dict[str, Any] = {
        "id": project.id,
        "slug": project.slug,
        "nome": project.name,
        "nicho": project.niche,
        "idioma": project.language,
        "config": project.settings,
        "fontes_total": len(project.sources),
        "personagens_total": len(project.characters),
        "trabalhos_total": len(jobs),
        "criado_em": project.created_at.isoformat(),
    }
    if full:
        data["fontes"] = [_source(s) for s in project.sources]
        data["personagens"] = [_character(c) for c in project.characters]
        data["trabalhos"] = [_job_brief(session, j) for j in jobs]
    return data


def _or_404(value: Any, what: str) -> Any:
    if value is None:
        raise HTTPException(404, f"{what} não encontrado")
    return value


def _save_upload(upload: UploadFile, allowed: set[str]) -> Path:
    """Guarda o envio numa pasta temporária, recusando tipo ou tamanho fora do combinado.

    A extensão vem do nome que o navegador mandou, então só entra o que está na lista:
    um ".html" ou ".svg" guardado aqui seria servido de volta como página.
    """
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(
            400, f"tipo de arquivo não aceito ({suffix or 'sem extensão'}); use: "
            + ", ".join(sorted(allowed))
        )  # fmt: skip
    limit = get_settings().max_upload_mb * 1024 * 1024
    written = 0
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
        path = Path(handle.name)
        try:
            while chunk := upload.file.read(1024 * 1024):
                written += len(chunk)
                if written > limit:
                    raise HTTPException(413, f"arquivo maior que {get_settings().max_upload_mb} MB")
                handle.write(chunk)
        except BaseException:
            handle.close()
            path.unlink(missing_ok=True)
            raise
    return path


def _save_image(upload: UploadFile) -> Path:
    """Aceita só imagem de verdade: o arquivo é lido e regravado como PNG."""
    raw = _save_upload(upload, IMAGE_SUFFIXES)
    clean = raw.with_name(raw.stem + "_limpa.png")
    try:
        ffmpeg.to_png(raw, clean)
    except Exception as exc:  # noqa: BLE001
        clean.unlink(missing_ok=True)
        raise HTTPException(400, "o arquivo enviado não é uma imagem válida") from exc
    finally:
        raw.unlink(missing_ok=True)
    return clean


# ---------------------------------------------------------------- corpo dos pedidos


class NovoProjeto(BaseModel):
    nome: str = Field(min_length=2)
    nicho: str = ""
    idioma: str = "pt-BR"


class NovoTrabalho(BaseModel):
    fonte_id: str
    receita: str = "modelar"
    modo: str = "normal"
    personagem_id: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    provedores: dict[str, str] = Field(default_factory=dict)  # capacidade -> id do catálogo
    iniciar: bool = True


class Refazer(BaseModel):
    tarefa: str
    nota: str = ""
    provedor: str | None = None


class Aprovar(BaseModel):
    tarefa: str | None = None
    todas: bool = False  # aprovar tudo de uma vez só com pedido explícito


class MarcarPendencia(BaseModel):
    feito: bool = True


class NovoPerfil(BaseModel):
    endereco: str = Field(min_length=8)
    recolher: bool = True  # já manda recolher a lista
    limite: int = Field(default=coleta.LIMITE_PADRAO, ge=1, le=200)


class Recolher(BaseModel):
    limite: int = Field(default=coleta.LIMITE_PADRAO, ge=1, le=200)


class Baixar(BaseModel):
    endereco: str | None = None  # só no download avulso
    max_segundos: float = Field(default=coleta.DURACAO_MAXIMA_PADRAO_S, gt=0, le=3600)
    max_mb: float = Field(default=coleta.TAMANHO_MAXIMO_PADRAO_MB, gt=0, le=2048)


# ---------------------------------------------------------------- rotas


@app.get("/api/saude")
def saude() -> dict[str, Any]:
    settings = get_settings()
    return {
        "versao": __version__,
        "dados": str(settings.data_dir),
        "cambio_usd_brl": settings.usd_brl,
        # Só presença, nunca o valor.
        "hf_token": bool(settings.secret("hf_token")),
        "fal_key": bool(settings.secret("fal_key")),
        "chaves": settings.secrets_present(),
        "teto_gasto_usd": settings.spend_cap_usd,
        # Arquivo de cookies da coleta: só se está configurado, nunca o caminho.
        "cookies_coleta": bool(settings.cookies_file),
        "provedores": registered(),
    }


@app.get("/api/receitas")
def receitas() -> list[dict[str, Any]]:
    return [
        {"id": r.id, "titulo": r.title, "descricao": r.description, "params": r.params_help}
        for r in all_recipes()
    ]


@app.get("/api/catalogo")
def catalogo() -> list[dict[str, Any]]:
    extras = ("modelo", "licenca", "fonte", "observacao", "custo", "limites", "manual")
    paid = metered_ids()
    return [
        {"id": e.id, "capacidade": e.capability, "provedor": e.provider, "estado": e.state}
        | {k: v for k, v in e.raw.items() if k in extras}
        | {"pago": e.provider in paid}
        for e in catalog.load()
    ]


@app.get("/api/projetos")
def listar_projetos() -> list[dict[str, Any]]:
    with session_scope() as session:
        projects = session.scalars(select(Project).order_by(Project.created_at)).all()
        return [_project(session, p) for p in projects]


@app.post("/api/projetos", status_code=201)
def criar_projeto(body: NovoProjeto) -> dict[str, Any]:
    with session_scope() as session:
        try:
            project = services.create_project(
                session, body.nome, niche=body.nicho, language=body.idioma
            )
        except services.ServiceError as exc:
            raise HTTPException(409, str(exc)) from exc
        return _project(session, project)


@app.get("/api/projetos/{slug}")
def ver_projeto(slug: str) -> dict[str, Any]:
    with session_scope() as session:
        try:
            project = services.get_project(session, slug)
        except services.ServiceError as exc:
            raise HTTPException(404, str(exc)) from exc
        return _project(session, project, full=True)


@app.post("/api/projetos/{slug}/fontes", status_code=201)
def importar_fonte(
    slug: str,
    arquivo: UploadFile = File(...),
    direitos: str = Form(...),  # obrigatório: ninguém importa vídeo sem dizer de quem é
    titulo: str | None = Form(None),
) -> dict[str, Any]:
    if direitos not in Rights.ALL:
        raise HTTPException(400, f"direitos inválidos '{direitos}' (use: {', '.join(Rights.ALL)})")
    temp = _save_upload(arquivo, VIDEO_SUFFIXES)
    try:
        with session_scope() as session:
            project = services.get_project(session, slug)
            source = services.import_source(
                session,
                project,
                temp,
                rights=direitos,
                title=titulo or Path(arquivo.filename or "video").stem,
                origin=f"envio:{arquivo.filename}",
            )
            return _source(source, shots=True)
    except services.ServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - arquivo ilegível vira erro legível
        raise HTTPException(400, f"não consegui ler o vídeo: {exc}") from exc
    finally:
        temp.unlink(missing_ok=True)


@app.get("/api/fontes/{source_id}")
def ver_fonte(source_id: str) -> dict[str, Any]:
    with session_scope() as session:
        return _source(_or_404(session.get(Source, source_id), "fonte"), shots=True)


@app.post("/api/projetos/{slug}/personagens", status_code=201)
def criar_personagem(
    slug: str,
    nome: str = Form(...),
    imagem: UploadFile | None = File(None),
    papel: str = Form("frente"),
) -> dict[str, Any]:
    """Com imagem: personagem com foto (papel antigo `frente`). Sem imagem: personagem nova,
    que nasce da bíblia escrita e dos rostos gerados (SPEC-004)."""
    temp = _save_image(imagem) if imagem is not None else None
    try:
        with session_scope() as session:
            project = services.get_project(session, slug)
            images = {papel: temp} if temp is not None else None
            character = services.create_character(session, project, nome, images=images)
            session.refresh(character)
            return _character(character)
    except services.ServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


# ---------------------------------------------------------------- ficha de personagem (SPEC-004)


class NovosRostos(BaseModel):
    quantidade: int = Field(default=8, ge=1, le=16)
    semente: int | None = None
    provedor: str | None = None  # id do catálogo para image.generate (até haver campeão)
    iniciar: bool = True


class EscolherMestre(BaseModel):
    trabalho_id: str
    tarefa: str
    aceitar_simulado: bool = False  # só para teste: o mestre fica marcado "simulado"


class NovaFicha(BaseModel):
    tamanho: str = "minima"
    provedor: str | None = None  # image.edit_identity
    conferente: str | None = None  # image.face_similarity (padrão: o campeão local)
    semente: int | None = None
    limiar: float | None = None
    papeis: list[str] | None = None
    iniciar: bool = True


class AprovarFicha(BaseModel):
    trabalho_id: str


class AprovarMelhor(BaseModel):
    tarefa: str  # a conferência (ou a etapa conferida)
    tentativa: int | None = None  # vazio = a de maior nota


class Desistir(BaseModel):
    tarefa: str


def _character_action(character_id: str, action) -> dict[str, Any]:
    with session_scope() as session:
        character = _or_404(session.get(Character, character_id), "personagem")
        try:
            action(session, character)
        except (services.ServiceError, catalog.CatalogError) as exc:
            raise HTTPException(400, str(exc)) from exc
        session.flush()
        session.refresh(character)
        return _character(character)


@app.get("/api/personagens/{character_id}")
def ver_personagem(character_id: str) -> dict[str, Any]:
    with session_scope() as session:
        return _character(_or_404(session.get(Character, character_id), "personagem"))


@app.put("/api/personagens/{character_id}/biblia")
def salvar_biblia(character_id: str, biblia: dict[str, Any]) -> dict[str, Any]:
    return _character_action(
        character_id, lambda s, c: personagens.salvar_biblia(s, c, biblia)
    )


def _character_job(character_id: str, create, iniciar: bool) -> dict[str, Any]:
    with session_scope() as session:
        character = _or_404(session.get(Character, character_id), "personagem")
        try:
            job_id = create(session, character).id
        except (services.ServiceError, catalog.CatalogError) as exc:
            raise HTTPException(400, str(exc)) from exc
    if iniciar:
        runner.submit(job_id)
    with session_scope() as session:
        return _job_detail(session, session.get(Job, job_id))


@app.post("/api/personagens/{character_id}/rostos", status_code=201)
def gerar_rostos(character_id: str, body: NovosRostos) -> dict[str, Any]:
    return _character_job(
        character_id,
        lambda s, c: personagens.criar_rostos(
            s, c, quantidade=body.quantidade, semente=body.semente, provedor=body.provedor
        ),
        body.iniciar,
    )


@app.post("/api/personagens/{character_id}/mestre")
def escolher_mestre(character_id: str, body: EscolherMestre) -> dict[str, Any]:
    return _character_action(
        character_id,
        lambda s, c: personagens.escolher_mestre(
            s, c, body.trabalho_id, body.tarefa, aceitar_simulado=body.aceitar_simulado
        ),
    )


@app.post("/api/personagens/{character_id}/ficha", status_code=201)
def gerar_ficha(character_id: str, body: NovaFicha) -> dict[str, Any]:
    return _character_job(
        character_id,
        lambda s, c: personagens.criar_ficha(
            s, c, tamanho=body.tamanho, provedor=body.provedor, conferente=body.conferente,
            semente=body.semente, limiar=body.limiar, papeis=body.papeis,
        ),  # fmt: skip
        body.iniciar,
    )


@app.post("/api/personagens/{character_id}/ficha/aprovar")
def aprovar_ficha(character_id: str, body: AprovarFicha) -> dict[str, Any]:
    return _character_action(
        character_id, lambda s, c: personagens.aprovar_ficha(s, c, body.trabalho_id)
    )


@app.post("/api/personagens/{character_id}/imagens", status_code=201)
def adicionar_imagem(
    character_id: str, imagem: UploadFile = File(...), papel: str = Form(...)
) -> dict[str, Any]:
    temp = _save_image(imagem)
    try:
        with session_scope() as session:
            character = _or_404(session.get(Character, character_id), "personagem")
            services.add_character_asset(session, character, papel, temp)
            session.refresh(character)
            return _character(character)
    except services.ServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        temp.unlink(missing_ok=True)


# ---------------------------------------------------------------- referências do projeto


def _referencia(ref: Any) -> dict[str, Any]:
    return {
        "id": ref.id,
        "projeto_id": ref.project_id,
        "tipo": ref.tipo,
        "nome": ref.nome,
        "artefato_id": ref.artifact_id,
        "url": _artifact_url(ref.artifact_id),
        "criado_em": ref.criado_em.isoformat(),
    }


class RenomearReferencia(BaseModel):
    nome: str = Field(min_length=1, max_length=120)


@app.get("/api/projetos/{slug}/referencias")
def listar_referencias(slug: str) -> dict[str, Any]:
    with session_scope() as session:
        try:
            project = services.get_project(session, slug)
        except services.ServiceError as exc:
            raise HTTPException(404, str(exc)) from exc
        return {
            "tipos": list(referencias.TIPOS),
            "limite": referencias.LIMITE_POR_PROJETO,
            "referencias": [_referencia(r) for r in referencias.listar(session, project)],
        }


@app.post("/api/projetos/{slug}/referencias", status_code=201)
def enviar_referencia(
    slug: str,
    imagem: UploadFile = File(...),
    tipo: str = Form(...),
    nome: str = Form(""),
) -> dict[str, Any]:
    if tipo not in referencias.TIPOS:
        raise HTTPException(
            400, f"tipo de referência inválido '{tipo}' (use: {', '.join(referencias.TIPOS)})"
        )
    temp = _save_image(imagem)
    try:
        with session_scope() as session:
            try:
                project = services.get_project(session, slug)
            except services.ServiceError as exc:
                raise HTTPException(404, str(exc)) from exc
            ref = referencias.adicionar(
                session, project, tipo, temp, nome or Path(imagem.filename or "").stem
            )
            return _referencia(ref)
    except services.ServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        temp.unlink(missing_ok=True)


@app.patch("/api/referencias/{ref_id}")
def renomear_referencia(ref_id: str, body: RenomearReferencia) -> dict[str, Any]:
    with session_scope() as session:
        try:
            return _referencia(referencias.renomear(session, ref_id, body.nome))
        except services.ServiceError as exc:
            raise HTTPException(404 if "não existe" in str(exc) else 400, str(exc)) from exc


@app.delete("/api/referencias/{ref_id}")
def apagar_referencia(ref_id: str) -> dict[str, str]:
    with session_scope() as session:
        try:
            referencias.remover(session, ref_id)
        except services.ServiceError as exc:
            raise HTTPException(404, str(exc)) from exc
    return {"removido": ref_id}


@app.get("/api/trabalhos")
def listar_trabalhos(projeto: str | None = None, limite: int = 50) -> list[dict[str, Any]]:
    with session_scope() as session:
        query = select(Job).order_by(Job.created_at.desc()).limit(limite)
        if projeto:
            try:
                query = query.where(Job.project_id == services.get_project(session, projeto).id)
            except services.ServiceError as exc:
                raise HTTPException(404, str(exc)) from exc
        return [_job_brief(session, j) for j in session.scalars(query).all()]


@app.post("/api/trabalhos", status_code=201)
def criar_trabalho(body: NovoTrabalho) -> dict[str, Any]:
    with session_scope() as session:
        source = _or_404(session.get(Source, body.fonte_id), "fonte")
        params = dict(body.params)
        if body.personagem_id:
            character = _or_404(session.get(Character, body.personagem_id), "personagem")
            # SPEC-004: a API não escolhe mais UMA imagem; passa a ficha por papel e a receita
            # escolhe por tomada, pelo enquadramento (medido aqui se a fonte for antiga).
            try:
                params |= personagens.params_para_modelar(session, character, source)
            except services.ServiceError as exc:
                raise HTTPException(400, str(exc)) from exc
        unknown = set(body.provedores) - {v for k, v in vars(Cap).items() if k.isupper()}
        if unknown:
            raise HTTPException(400, f"capacidades desconhecidas: {sorted(unknown)}")
        try:
            for capability, chosen in body.provedores.items():
                catalog.choose(capability, chosen)
            job = engine.create_job(
                session,
                project_id=source.project_id,
                source_id=source.id,
                recipe_id=body.receita,
                params=params,
                mode=body.modo,
                provider_overrides=body.provedores,
            )
        except (engine.EngineError, catalog.CatalogError, KeyError, ValueError) as exc:
            raise HTTPException(400, str(exc).strip("'\"")) from exc
        session.flush()
        job_id = job.id
    if body.iniciar:
        runner.submit(job_id)
    with session_scope() as session:
        return _job_detail(session, session.get(Job, job_id))


@app.get("/api/trabalhos/{job_id}")
def ver_trabalho(job_id: str) -> dict[str, Any]:
    with session_scope() as session:
        return _job_detail(session, _or_404(session.get(Job, job_id), "trabalho"))


@app.post("/api/trabalhos/{job_id}/continuar")
def continuar_trabalho(job_id: str) -> dict[str, Any]:
    # Relê o .env: quem acabou de colar uma chave não precisa desligar e ligar a fábrica.
    get_settings.cache_clear()
    with session_scope() as session:
        _or_404(session.get(Job, job_id), "trabalho")
        if not runner.is_active(job_id):
            engine.retry_failed(session, job_id)
    runner.submit(job_id)
    with session_scope() as session:
        return _job_detail(session, session.get(Job, job_id))


@app.post("/api/trabalhos/{job_id}/aprovar")
def aprovar(job_id: str, body: Aprovar) -> dict[str, Any]:
    with session_scope() as session:
        job = _or_404(session.get(Job, job_id), "trabalho")
        if body.tarefa is None and not body.todas:
            raise HTTPException(400, "diga qual quadro aprovar (tarefa) ou mande todas=true")
        if not engine.waiting_approval(job):
            raise HTTPException(409, "não há nada aguardando aprovação neste trabalho")
        try:
            engine.approve_task(session, job_id, body.tarefa)
        except engine.EngineError as exc:
            raise HTTPException(409, str(exc)) from exc
    runner.submit(job_id)
    with session_scope() as session:
        return _job_detail(session, session.get(Job, job_id))


@app.post("/api/trabalhos/{job_id}/aprovar-melhor")
def aprovar_melhor(job_id: str, body: AprovarMelhor) -> dict[str, Any]:
    """Conferência reprovada 3 vezes: aprova uma das tentativas mesmo assim (SPEC-004)."""
    if runner.is_active(job_id):
        raise HTTPException(409, "o trabalho está rodando; espere terminar")
    with session_scope() as session:
        _or_404(session.get(Job, job_id), "trabalho")
        try:
            engine.approve_best(session, job_id, body.tarefa, body.tentativa)
        except engine.EngineError as exc:
            raise HTTPException(409, str(exc)) from exc
    runner.submit(job_id)
    with session_scope() as session:
        return _job_detail(session, session.get(Job, job_id))


@app.post("/api/trabalhos/{job_id}/desistir")
def desistir(job_id: str, body: Desistir) -> dict[str, Any]:
    """Conferência reprovada: desiste da etapa (ela e o trabalho ficam "falhou")."""
    if runner.is_active(job_id):
        raise HTTPException(409, "o trabalho está rodando; espere terminar")
    with session_scope() as session:
        _or_404(session.get(Job, job_id), "trabalho")
        try:
            engine.give_up(session, job_id, body.tarefa)
        except engine.EngineError as exc:
            raise HTTPException(409, str(exc)) from exc
    with session_scope() as session:
        return _job_detail(session, session.get(Job, job_id))


@app.post("/api/trabalhos/{job_id}/refazer")
def refazer(job_id: str, body: Refazer) -> dict[str, Any]:
    if runner.is_active(job_id):
        raise HTTPException(409, "o trabalho está rodando; espere terminar para pedir a correção")
    with session_scope() as session:
        _or_404(session.get(Job, job_id), "trabalho")
        try:
            engine.redo_task(session, job_id, body.tarefa, note=body.nota, provider=body.provedor)
        except (engine.EngineError, catalog.CatalogError, ProviderError) as exc:
            raise HTTPException(400, str(exc)) from exc
    runner.submit(job_id)
    with session_scope() as session:
        return _job_detail(session, session.get(Job, job_id))


@app.post("/api/trabalhos/{job_id}/entregar")
def entregar_quadro(
    job_id: str, tarefa: str = Form(...), imagem: UploadFile = File(...)
) -> dict[str, Any]:
    """Entrega um quadro-chave feito fora da fábrica. Fica marcado como EXTERNO para sempre."""
    if runner.is_active(job_id):
        raise HTTPException(409, "o trabalho está rodando; espere terminar para entregar o quadro")
    # Confere trabalho e etapa ANTES de gravar qualquer coisa: pedido errado não deixa
    # arquivo nem pasta para trás.
    with session_scope() as session:
        job = _or_404(session.get(Job, job_id), "trabalho")
        target = next((t for t in job.tasks if t.key == tarefa), None)
        if target is None or target.capability != Cap.KEYFRAME:
            raise HTTPException(400, "só dá para entregar arquivo numa etapa de quadro-chave")
        folder_name, task_id = job.id, target.id
    clean = _save_image(imagem)
    # Nomes de pasta e arquivo vêm do banco, nunca do que o navegador mandou.
    folder = get_settings().data_dir / "entregas" / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    kept = folder / f"{task_id}_{uuid.uuid4().hex[:8]}.png"
    clean.replace(kept)
    with session_scope() as session:
        try:
            engine.redo_task(
                session,
                job_id,
                tarefa,
                note="quadro entregue pelo painel",
                provider="arquivo",
                params={"arquivo": str(kept), "origem_declarada": "envio pelo painel"},
            )
        except (engine.EngineError, catalog.CatalogError) as exc:
            raise HTTPException(400, str(exc)) from exc
    runner.submit(job_id)
    with session_scope() as session:
        return _job_detail(session, session.get(Job, job_id))


# ---------------------------------------------------------------- coleta (SPEC-010)


def _perfil(perfil_id: str) -> dict[str, Any]:
    with session_scope() as session:
        perfil = _or_404(session.get(Perfil, perfil_id), "perfil")
        return coleta.perfil_dict(session, perfil) | {"na_fila": coletas.is_active(perfil_id)}


@app.get("/api/projetos/{slug}/perfis")
def listar_perfis(slug: str) -> list[dict[str, Any]]:
    try:
        lista = coleta.perfis(slug)
    except services.ServiceError as exc:
        raise HTTPException(404, str(exc)) from exc
    return [p | {"na_fila": coletas.is_active(p["id"])} for p in lista]


@app.post("/api/projetos/{slug}/perfis", status_code=201)
def acompanhar_perfil(slug: str, body: NovoPerfil) -> dict[str, Any]:
    try:
        perfil_id = coleta.acompanhar(slug, body.endereco)
    except coleta.ColetaError as exc:
        raise HTTPException(400, str(exc)) from exc
    except services.ServiceError as exc:
        raise HTTPException(404, str(exc)) from exc
    if body.recolher:
        coletas.submit(perfil_id, body.limite)
    return _perfil(perfil_id)


@app.get("/api/perfis/{perfil_id}")
def ver_perfil(perfil_id: str) -> dict[str, Any]:
    return _perfil(perfil_id)


@app.post("/api/perfis/{perfil_id}/recolher", status_code=202)
def recolher_perfil(perfil_id: str, body: Recolher) -> dict[str, Any]:
    _perfil(perfil_id)  # 404 se não existe
    coletas.submit(perfil_id, body.limite)
    return _perfil(perfil_id)


@app.delete("/api/perfis/{perfil_id}")
def remover_perfil(perfil_id: str) -> dict[str, Any]:
    if coletas.is_active(perfil_id):
        raise HTTPException(409, "a coleta deste perfil está rodando; espere terminar")
    try:
        coleta.remover_perfil(perfil_id)
    except coleta.ColetaError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"removido": perfil_id}


@app.get("/api/projetos/{slug}/minerados")
def listar_minerados(
    slug: str, so_estourados: bool = False, perfil: str | None = None
) -> list[dict[str, Any]]:
    try:
        return coleta.listar_videos(slug, so_estourados=so_estourados, perfil_id=perfil)
    except services.ServiceError as exc:
        raise HTTPException(404, str(exc)) from exc


def _baixar(slug: str, alvo: str, body: Baixar) -> dict[str, Any]:
    try:
        baixado = coleta.baixar(slug, alvo, max_segundos=body.max_segundos, max_mb=body.max_mb)
    except coleta.ColetaError as exc:
        raise HTTPException(400, str(exc)) from exc
    except services.ServiceError as exc:
        raise HTTPException(404, str(exc)) from exc
    with session_scope() as session:
        source = session.get(Source, baixado.fonte_id)
        return {
            "fonte": _source(source),
            "video_id": baixado.video_id,
            "ja_existia": baixado.ja_existia,
        }


@app.post("/api/minerados/{video_id}/baixar", status_code=201)
def baixar_minerado(video_id: str, body: Baixar | None = None) -> dict[str, Any]:
    with session_scope() as session:
        video = _or_404(session.get(VideoMinerado, video_id), "vídeo minerado")
        project_id = video.project_id
    return _baixar(project_id, video_id, body or Baixar())


@app.post("/api/projetos/{slug}/baixar", status_code=201)
def baixar_avulso(slug: str, body: Baixar) -> dict[str, Any]:
    if not body.endereco:
        raise HTTPException(400, "cole o endereço do vídeo")
    return _baixar(slug, body.endereco, body)


@app.get("/api/artefatos/{artifact_id}")
def baixar_artefato(artifact_id: str) -> FileResponse:
    with session_scope() as session:
        artifact = _or_404(session.get(Artifact, artifact_id), "artefato")
        path = artifacts.local_path(artifact)
        kind = artifact.kind
    if not path.is_file():
        raise HTTPException(404, "arquivo do artefato sumiu do depósito")
    # nosniff: o navegador não "adivinha" que um arquivo é página. O que não é mídia só baixa.
    headers = {"X-Content-Type-Options": "nosniff"}
    if kind not in ("video", "imagem", "audio"):
        headers["Content-Disposition"] = f'attachment; filename="{path.name}"'
    # FileResponse aceita pedidos parciais (Range), necessário para o player de vídeo.
    return FileResponse(path, headers=headers)


@app.get("/api/resumo")
def resumo() -> dict[str, Any]:
    with session_scope() as session:
        attempts = session.scalars(select(Attempt)).all()
        jobs = session.scalars(select(Job)).all()
        cost = sum(a.cost_usd for a in attempts if a.evidence != Evidence.SIMULATED)
        paid = sum(a.cost_usd for a in attempts if a.provider in metered_ids())
        by_status: dict[str, int] = {}
        for job in jobs:
            by_status[job.status] = by_status.get(job.status, 0) + 1
        return {
            "projetos": len(session.scalars(select(Project)).all()),
            "fontes": len(session.scalars(select(Source)).all()),
            "trabalhos": len(jobs),
            "trabalhos_por_estado": by_status,
            "tentativas": len(attempts),
            "custo_usd": round(cost, 4),
            "custo_brl": _brl(cost),
            # Dinheiro de verdade (provedores pagos) contra o teto definido no .env.
            "gasto_pago_usd": round(paid, 4),
            "teto_gasto_usd": get_settings().spend_cap_usd,
            "segundos_de_maquina": round(sum(a.duration_s for a in attempts), 1),
        }


def _pendencia(item: pendencias.Pendencia) -> dict[str, Any]:
    return {
        "numero": item.numero,
        "titulo": item.titulo,
        "feito": item.feito,
        "campos": item.campos,
        "corpo": item.corpo,
    }


@app.get("/api/pendencias")
def listar_pendencias() -> dict[str, Any]:
    """Tarefas que dependem do fundador (arquivo TAREFAS-DO-AMANDUS.md)."""
    intro, itens = pendencias.ler()
    return {
        "introducao": intro,
        "abertas": sum(1 for i in itens if not i.feito),
        "tarefas": [_pendencia(i) for i in itens],
    }


@app.post("/api/pendencias/{numero}")
def marcar_pendencia(numero: int, body: MarcarPendencia) -> dict[str, Any]:
    try:
        return _pendencia(pendencias.marcar(numero, body.feito))
    except pendencias.PendenciaError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/api/roteiro")
def ver_roteiro() -> dict[str, Any]:
    """O que falta até a escala (arquivo ROTEIRO.md), com contagem por situação."""
    intro, etapas = roteiro.ler()
    return {
        "introducao": intro,
        "contagem": {s: sum(1 for e in etapas if e.situacao == s) for s in roteiro.SITUACOES},
        "etapas": [
            {
                "numero": e.numero,
                "titulo": e.titulo,
                "situacao": e.situacao,
                "campos": e.campos,
                "corpo": e.corpo,
            }
            for e in etapas
        ],
    }


# O painel compilado (web/dist) é servido na raiz. Precisa vir depois das rotas /api.
if WEB_DIST.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="painel")

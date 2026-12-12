"""API HTTP da fábrica. O painel web e o conector MCP falam só com ela.

Rodar: `fabrica servir` → http://127.0.0.1:8600  (documentação automática em /docs)
"""

from __future__ import annotations

import contextlib
import dataclasses
import logging
import queue
import random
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
from sqlalchemy.orm import Session, selectinload
from starlette.middleware.trustedhost import TrustedHostMiddleware

from fabrica import (
    __version__,
    artifacts,
    catalog,
    coleta,
    engine,
    gastos,
    locks,
    padroes,
    pendencias,
    personagens,
    procedencia,
    recipes,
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
    new_id,
    session_scope,
)
from fabrica.media import ffmpeg
from fabrica.providers import get_provider, metered_ids, registered
from fabrica.providers.base import Cap, ProviderError, RunContext
from fabrica.recipes import all_recipes

log = logging.getLogger("fabrica.api")


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    # Se o programa foi fechado no meio de um trabalho, ele não fica "rodando" para sempre.
    recovered = engine.recover_stuck_jobs()
    if recovered:
        log.warning("trabalhos interrompidos recuperados: %s", ", ".join(recovered))
    coleta.recuperar_presas()
    from fabrica.inteligencia import agendador, varredura  # inteligência de mercado

    varredura.recuperar_presas()
    log.info(agendador.ligar())
    from fabrica import campanhas  # teto do dia: o vídeo parado volta sozinho quando o dia vira

    log.info(campanhas.ligar_retomada(runner.submit))
    yield
    agendador.desligar()
    campanhas.desligar_retomada()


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
        self._atual: str | None = None  # o trabalho que está rodando agora (só leitura)

    def atual(self) -> str | None:
        return self._atual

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
            self._atual = job_id
            try:
                engine.run_job(job_id)
            except locks.Busy as exc:
                self._note(job_id, str(exc), failed=False)
            except Exception as exc:  # noqa: BLE001 - a fila não pode morrer por causa de um trabalho
                log.exception("trabalho %s caiu", job_id)
                self._note(job_id, f"o trabalho caiu por um erro interno: {exc!r}", failed=True)
            finally:
                self._atual = None
                avisos_placa.esquecer(job_id)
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


class AvisosPlaca(logging.Handler):
    """Guarda, por trabalho, o aviso "na fila da placa alugada" que a sessão da placa escreve
    no registro (logger `fabrica.placa`), para o painel mostrar no trabalho. Qualquer outra
    linha da placa para o mesmo trabalho quer dizer que ele já pegou a placa: o aviso sai."""

    PREFIXO = "na fila da placa"

    def __init__(self, atual: Any) -> None:
        super().__init__(level=logging.INFO)
        self._atual = atual  # função que diz qual trabalho roda agora
        self._avisos: dict[str, str] = {}
        self._trava = threading.Lock()

    def emit(self, record: logging.LogRecord) -> None:
        job_id = self._atual()
        if not job_id:
            return
        try:
            texto = record.getMessage()
        except Exception:  # noqa: BLE001 - registro mal formado não pode derrubar a placa
            return
        with self._trava:
            if texto.startswith(self.PREFIXO):
                self._avisos[job_id] = texto
            else:
                self._avisos.pop(job_id, None)

    def de(self, job_id: str) -> str | None:
        with self._trava:
            return self._avisos.get(job_id)

    def esquecer(self, job_id: str) -> None:
        with self._trava:
            self._avisos.pop(job_id, None)


avisos_placa = AvisosPlaca(runner.atual)
_log_placa = logging.getLogger("fabrica.placa")
_log_placa.addHandler(avisos_placa)
if _log_placa.level == logging.NOTSET or _log_placa.level > logging.INFO:
    _log_placa.setLevel(logging.INFO)  # o aviso é INFO: sem isto, o registro o descartava antes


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
        # SPEC-008: conferência aprovada pelo juiz (pode estar esperando o fundador, se o
        # portão humano estiver ligado) e se o portão foi planejado pela receita.
        "aprovada_pelo_conferente": engine.approved_by_judge(task),
        "portao_humano": bool((task.params or {}).get("portao_humano")),
        "chave": task.key,
        "tomada": task.shot.index if task.shot else None,
        "capacidade": task.capability,
        "estado": task.status,
        "portao": task.gate,
        # "" = portão comum (entra no "aprovar todos"); "texto" = leitura obrigatória (ex.:
        # roteiro): o painel mostra o texto (em `resultado`) e só aprova esta etapa sozinha.
        "portao_tipo": task.gate_tipo or "",
        "leitura_obrigatoria": bool(task.gate and task.gate_tipo == engine.GATE_TEXT),
        "aprovada": task.approved,
        "aguardando_aprovacao": task.gate and task.status == Status.DONE and not task.approved,
        "nota": task.note,
        "provedor_escolhido": task.provider_override,
        "depende_de": task.depends_on,
        "resultado": {
            name: _artifact_url(aid) for name, aid in (good.outputs if good else {}).items()
        },
        "tentativas": [_attempt(a) for a in task.attempts],
        # Candidatas guardadas pelo laço de qualidade (vazio = etapa sem finalistas); escolha
        # outra com POST /api/trabalhos/{id}/finalista.
        "finalistas": engine.finalistas(task),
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
        # Parado por teto (SPEC-016): {tipo, motivo, desde, libera_em, teto_usd...}.
        "parada": job.parada,
        "receita": job.recipe,
        "modo": job.mode,
        "estado": job.status,
        "na_fila": runner.is_active(job.id),
        # Esperando a vez da placa alugada (outro vídeo está usando): o texto do aviso, ou None.
        "fila_placa": avisos_placa.de(job.id) if runner.is_active(job.id) else None,
        "versao": job.version,
        "criado_em": job.created_at.isoformat(),
        "resumo": summary.as_dict() | {"evidencia": engine.worst_evidence(summary)},
        "videos": {name.split("/")[1]: _artifact_url(aid) for name, aid in summary.outputs.items()},
        # Vídeo pronto feito com material de terceiros (ex.: foto de produto de outra loja):
        # só teste, nunca vai para a pasta de postar. None = ainda não há vídeo pronto.
        "material_terceiros": (terceiros := _material_terceiros(session, summary.outputs)),
        # Rótulo honesto ao lado: MODELADO de vídeo de terceiros (modelar na placa, nada da
        # imagem nem do som gravado do original) pode ir para a pasta de postar e para a rede.
        "modelado_de_terceiros": (
            None if terceiros is None
            else bool(terceiros and procedencia.modelado_sem_material_original(job))
        ),
    }


_TERCEIROS_CACHE: dict[tuple[str, ...], bool] = {}


def _material_terceiros(session: Session, outputs: dict[str, str]) -> bool | None:
    """Mesmo critério do lote (`campanhas.resumo_item`): algum vídeo entregue descende de
    material marcado como de terceiros. Arquivo pronto não muda: a resposta fica guardada."""
    chaves = recipes.delivered_keys(outputs)
    if not chaves:
        return None
    ids = tuple(outputs[k] for k in chaves)
    if ids not in _TERCEIROS_CACHE:
        _TERCEIROS_CACHE[ids] = any(
            procedencia.descende_de_referencia(procedencia.origens(session, aid)) for aid in ids
        )
    return _TERCEIROS_CACHE[ids]


def _lote(session: Session, job: Job) -> list[dict[str, Any]]:
    """Versões irmãs (mesmo `lote` nos parâmetros), em ordem; vazio se o trabalho é único."""
    lote = (job.params or {}).get("lote")
    if not lote:
        return []
    jobs = session.scalars(select(Job).where(Job.project_id == job.project_id)).all()
    irmas = sorted(
        (j for j in jobs if (j.params or {}).get("lote") == lote),
        key=lambda j: int((j.params or {}).get("versao_lote") or 0),
    )
    return [
        {"id": j.id, "versao": (j.params or {}).get("versao_lote"), "estado": j.status,
         "na_fila": runner.is_active(j.id), "quadros": _quadros(j)}
        for j in irmas
    ]  # fmt: skip


def _quadros(job: Job) -> list[str]:
    """Imagens de quadro-chave já prontas (para mostrar as versões lado a lado)."""
    urls = []
    for task in job.tasks:
        good = task.last_good_attempt
        if task.capability == Cap.KEYFRAME and good and good.outputs.get("imagem"):
            urls.append(_artifact_url(good.outputs["imagem"]))
    return urls


def _job_detail(session: Session, job: Job) -> dict[str, Any]:
    return _job_brief(session, job) | {
        "params": job.params,
        # Fotografia dos padrões usados (SPEC-016); {} = criado antes dos padrões.
        "padroes": job.padroes or {},
        "tarefas": [_task(t) for t in job.tasks],
        "aguardando": [t.key for t in engine.waiting_approval(job)],
        "lote": _lote(session, job),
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
        # Legenda já queimada no vídeo (medida uma vez, na primeira estimativa com legenda).
        "legenda_existente": (source.meta or {}).get("legenda_existente"),
    }
    if shots:
        data["tomadas"] = [
            {"indice": s.index, "inicio": s.start, "fim": s.end, "duracao": round(s.duration, 3),
             "tipo": s.kind, "enquadramento": (s.meta or {}).get("enquadramento")}
            for s in source.shots
        ]  # fmt: skip
    return data


def _character_image(a: Any) -> dict[str, Any]:
    return {
        "id": a.id,
        "papel": a.role,
        "artefato_id": a.artifact_id,
        "url": _artifact_url(a.artifact_id),
        # Proveniência (SPEC-004): nota de semelhança (nula no mestre), estado, rótulo.
        "nota_semelhanca": (a.meta or {}).get("nota_semelhanca"),
        "estado": (a.meta or {}).get("estado"),
        "evidencia": (a.meta or {}).get("evidencia"),
        # Ficha v2: como foi conferida (medidor, juiz_ia ou olho) e em que versão entrou.
        "conferido_por": (a.meta or {}).get("conferido_por"),
        "ficha_versao": (a.meta or {}).get("ficha_versao"),
        "meta": a.meta or {},
    }


def _character(character: Character) -> dict[str, Any]:
    # Só as imagens em uso; as substituídas por uma versão nova ficam guardadas à parte.
    return {
        "id": character.id,
        "projeto_id": character.project_id,
        "nome": character.name,
        "ficha": character.bible,
        "imagens": [_character_image(a) for a in personagens.imagens_ativas(character)],
        "imagens_anteriores": [
            _character_image(a) for a in character.assets if not personagens.ativa(a)
        ],
        "ficha_info": personagens.resumo_da_ficha(character),
    }


# Listagens carregam tarefas e tentativas de uma vez (antes: uma consulta por tarefa).
_TAREFAS_JUNTO = (selectinload(Job.tasks).selectinload(Task.attempts),)


def _project(session: Session, project: Project, *, full: bool = False) -> dict[str, Any]:
    query = select(Job).where(Job.project_id == project.id).order_by(Job.created_at.desc())
    if full:
        query = query.options(*_TAREFAS_JUNTO)
    jobs = session.scalars(query).all()
    data: dict[str, Any] = {
        "id": project.id,
        "slug": project.slug,
        "nome": project.name,
        "nicho": project.niche,
        "idioma": project.language,
        "config": project.settings,
        "padroes_versao": padroes.versao_em_vigor(project),
        # Trava de vídeo de terceiros (SPEC-017, K25): nível atual, quem e quando mudou.
        "terceiros": procedencia.info_terceiros(project),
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
    # Receita que não precisa de vídeo (precisa_de_fonte = False) manda `projeto` (slug).
    fonte_id: str | None = None
    projeto: str | None = None
    receita: str = "modelar"
    modo: str = "normal"
    personagem_id: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    provedores: dict[str, str] = Field(default_factory=dict)  # capacidade -> id do catálogo
    iniciar: bool = True
    # SPEC-016: junta trabalho > padrões do projeto > fábrica. False = ignora o projeto.
    usar_padroes: bool = True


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


class ApagarColeta(BaseModel):
    alvo: str  # vmn_... (vídeo minerado) ou pfl_... (perfil)
    confirmar: str = ""  # tem de ser exatamente "APAGAR"
    com_baixados: bool = False  # perfil: apaga também os baixados que nenhum trabalho usa


# ---------------------------------------------------------------- rotas


@app.get("/api/saude")
def saude() -> dict[str, Any]:
    from fabrica import formatos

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
        # Receitas que não carregaram (ex.: formatos de loja): o painel mostra o aviso.
        "receitas_com_erro": formatos.erros_de_carga(),
    }


@app.get("/api/receitas")
def receitas() -> list[dict[str, Any]]:
    """Receitas e o formulário de cada uma (`campos`): o painel desenha a tela a partir daqui."""
    return [
        {
            "id": r.id,
            "titulo": r.title,
            "descricao": r.description,
            "params": r.params_help,
            "precisa_de_fonte": r.precisa_de_fonte,
            "campos": [dataclasses.asdict(c) for c in r.campos],
        }
        for r in all_recipes()
    ]


# Segredo de que cada provedor precisa (nome do campo em config.SECRET_FIELDS). Provedor que
# roda sem chave (nesta máquina, cota anônima, simulado) não aparece aqui.
_CHAVE_POR_PREFIXO = {
    "openai-": "openai_api_key",
    "gemini-": "gemini_api_key",
    "claude-": "anthropic_api_key",
    "elevenlabs-": "elevenlabs_api_key",
    "fal-": "fal_key",
    "wavespeed-": "wavespeed_api_key",
    "viggle-": "viggle_api_key",
    "runpod-": "runpod_api_key",  # placa alugada (fabrica/placa)
}
_CHAVE_POR_PROVEDOR = {"hf-wan22-animate": "hf_token", "hf-joyai-video-edit": "hf_token"}


def chave_necessaria(provider_id: str) -> str | None:
    """Nome do segredo que o provedor exige (ex.: openai_api_key) ou None."""
    if provider_id in _CHAVE_POR_PROVEDOR:
        return _CHAVE_POR_PROVEDOR[provider_id]
    return next((v for k, v in _CHAVE_POR_PREFIXO.items() if provider_id.startswith(k)), None)


def _chave_info(provider_id: str) -> dict[str, Any]:
    """Só o NOME da variável e se ela está preenchida; nunca o valor."""
    nome = chave_necessaria(provider_id)
    presente = True if nome is None else bool(get_settings().secret(nome))
    return {"chave": nome.upper() if nome else None, "chave_presente": presente}


@app.get("/api/catalogo")
def catalogo() -> list[dict[str, Any]]:
    extras = ("modelo", "licenca", "fonte", "observacao", "custo", "limites", "manual")
    paid = metered_ids()
    return [
        {"id": e.id, "capacidade": e.capability, "provedor": e.provider, "estado": e.state}
        | {k: v for k, v in e.raw.items() if k in extras}
        | {"pago": e.provider in paid}
        | _chave_info(e.provider)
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


class NivelTerceiros(BaseModel):
    nivel: str
    confirmacao: str = ""


@app.get("/api/projetos/{slug}/terceiros")
def ver_terceiros(slug: str) -> dict[str, Any]:
    """Nível da trava de vídeo de terceiros deste projeto (SPEC-017, K25)."""
    with session_scope() as session:
        try:
            project = services.get_project(session, slug)
        except services.ServiceError as exc:
            raise HTTPException(404, str(exc)) from exc
        return procedencia.info_terceiros(project)


@app.post("/api/projetos/{slug}/terceiros")
def mudar_terceiros(slug: str, body: NivelTerceiros) -> dict[str, Any]:
    """Muda o nível da trava (fechado · placa_alugada · servicos) com confirmação escrita;
    grava quem (painel) e quando. Não é padrão nem parâmetro de trabalho."""
    with session_scope() as session:
        try:
            project = services.get_project(session, slug)
        except services.ServiceError as exc:
            raise HTTPException(404, str(exc)) from exc
        try:
            return procedencia.mudar_nivel_terceiros(
                session, project, body.nivel, body.confirmacao, por="painel"
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc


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
            # SPEC-016 (decisão 12): o tamanho de tomada é padrão de importação do projeto.
            versao_padroes, valores = padroes.vigentes(session, project)
            source = services.import_source(
                session,
                project,
                temp,
                rights=direitos,
                title=titulo or Path(arquivo.filename or "video").stem,
                origin=f"envio:{arquivo.filename}",
                max_shot_seconds=valores.get("importacao.tomada_max_s"),
                versao_padroes=versao_padroes,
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
    biblia: str | None = Form(None),
) -> dict[str, Any]:
    """Com imagem: personagem com foto (papel antigo `frente`). Sem imagem: personagem nova,
    que nasce da bíblia escrita e dos rostos gerados (SPEC-004). `biblia` (JSON, opcional):
    conferida ANTES de criar; com erro, nada é criado e cada erro vem com o seu campo."""
    bible = _biblia_valida(_ler_biblia(biblia)) if biblia else None
    temp = _save_image(imagem) if imagem is not None else None
    try:
        with session_scope() as session:
            project = services.get_project(session, slug)
            images = {papel: temp} if temp is not None else None
            character = services.create_character(session, project, nome, images=images)
            if bible is not None:
                personagens.salvar_biblia(session, character, bible)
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
    # Ficha completa (versão 2): grupos a gerar, limiar de perfil/de cima/de baixo (💭) e o
    # juiz por IA das imagens sem medidor local (desligado por padrão).
    grupos: list[str] | None = None
    limiar_angulo: float | None = None
    juiz_olho: str | None = None
    juiz: str | None = None  # judge.vision

    def criar(self, session: Session, character: Character) -> Job:
        return personagens.criar_ficha(
            session, character, tamanho=self.tamanho, provedor=self.provedor,
            conferente=self.conferente, semente=self.semente, limiar=self.limiar,
            papeis=self.papeis, grupos=self.grupos, limiar_angulo=self.limiar_angulo,
            juiz_olho=self.juiz_olho, juiz=self.juiz,
        )  # fmt: skip


class AprovarFicha(BaseModel):
    trabalho_id: str


class AprovarMelhor(BaseModel):
    tarefa: str  # a conferência (ou a etapa conferida)
    tentativa: int | None = None  # vazio = a de maior nota


class EscolherFinalista(BaseModel):
    tarefa: str  # chave da etapa (ex.: t000/quadro)
    finalista: int  # 1 = a escolhida pelo juiz; 2 e 3 = as seguintes


class Desistir(BaseModel):
    tarefa: str | None = None  # vazio: desistir do trabalho parado por teto


class NovoTeto(BaseModel):
    teto_por_video_usd: float
    motivo: str = ""


class SalvarPadroes(BaseModel):
    valores: dict[str, Any] = Field(default_factory=dict)
    nota: str = ""
    versao_base: int | None = None


class Redividir(BaseModel):
    tomada_max_s: float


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


def _ler_biblia(texto: str) -> dict[str, Any]:
    import json

    try:
        data = json.loads(texto)
    except ValueError:
        raise HTTPException(400, "a bíblia não veio num formato que eu entenda (JSON)") from None
    if not isinstance(data, dict):
        raise HTTPException(400, "a bíblia precisa ser um objeto (campos e valores)")
    return data


def _biblia_valida(biblia: dict[str, Any], *, para_aprovar: bool = False) -> dict[str, Any]:
    """Recusa a bíblia com um erro POR CAMPO, no formato dos erros de validação da API
    (`[{loc: ["body", campo], msg}]`), para o painel pôr cada aviso embaixo do campo certo."""
    from fabrica import ficha

    erros = ficha.erros_por_campo(biblia, para_aprovar=para_aprovar)
    if erros:
        raise HTTPException(
            400, [{"loc": ["body", campo], "msg": msg, "type": "biblia"} for campo, msg in erros]
        )
    return biblia


@app.get("/api/personagens/{character_id}")
def ver_personagem(character_id: str) -> dict[str, Any]:
    """A personagem e os trabalhos de rostos e de ficha dela (o mais novo primeiro)."""
    with session_scope() as session:
        character = _or_404(session.get(Character, character_id), "personagem")
        jobs = session.scalars(
            select(Job)
            .where(Job.project_id == character.project_id, Job.recipe.in_(("rostos", "ficha")))
            .order_by(Job.created_at.desc())
        ).all()
        mine = [j for j in jobs if (j.params or {}).get("personagem_id") == character.id]
        return _character(character) | {"trabalhos": [_job_brief(session, j) for j in mine]}


@app.put("/api/personagens/{character_id}/biblia")
def salvar_biblia(character_id: str, biblia: dict[str, Any]) -> dict[str, Any]:
    _biblia_valida(biblia)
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
    return _character_job(character_id, body.criar, body.iniciar)


def _estimar_personagem(character_id: str, create, receita: str) -> dict[str, Any]:
    """Custo ANTES de gerar rostos ou ficha: monta o plano como na criação, estima cada etapa
    paga e desfaz tudo (nada fica gravado). Mesmo formato de POST /api/trabalhos/estimar."""
    from fabrica import custos_tabela

    with session_scope() as session:
        character = _or_404(session.get(Character, character_id), "personagem")
        try:
            job = create(session, character)
        except (services.ServiceError, catalog.CatalogError) as exc:
            raise HTTPException(400, str(exc)) from exc
        session.flush()
        tarefas = [_estimar_tarefa(session, t) for t in job.tasks]
        # Refação automática (conferente reprovou) repete a etapa conferida: pior caso. Um
        # conferente pago (juiz por IA) também roda de novo a cada refação.
        repete = {t.confere: t.max_tentativas for t in job.tasks if t.confere}

        def vezes(t: Task) -> int:
            return repete.get(t.key) or (t.max_tentativas if t.confere else 1)

        maximo = sum(
            item.get("usd", 0.0) * vezes(t)
            for t, item in zip(job.tasks, tarefas, strict=True)
            if item["estimado"]
        )
        por_grupo = _custo_por_grupo(job.tasks, tarefas, vezes)
        gasto = gastos.gasto_pago_usd(session, metered_ids())
        tipico = custos_tabela.tipico_da_ficha(session, list(job.tasks), tarefas)
        session.rollback()
    resultado = _resumir_estimativa(receita, tarefas, gasto, rights="", versoes=1)
    if por_grupo:
        for g in por_grupo:
            g["tipico_usd"] = round(tipico["por_grupo"].get(g["grupo"], 0.0), 4)
        resultado["por_grupo"] = por_grupo
    resultado["minimo_usd"] = resultado["total_usd"]
    # O que se MOSTRA é o típico (cada imagem passa de primeira); a reserva (pior caso, tudo
    # refeito) vai ao lado, em letra pequena (fabrica/custos_tabela.py).
    resultado["tipico_usd"] = tipico["tipico_usd"]
    resultado["tipico_brl"] = _brl(tipico["tipico_usd"])
    resultado["reserva_usd"] = round(max(maximo, resultado["total_usd"], tipico["tipico_usd"]), 4)
    resultado["tipico_texto"] = custos_tabela.texto_da_ficha(tipico, maximo)
    if maximo > resultado["total_usd"] + 1e-9:
        # "até": se todas as imagens forem refeitas até o limite de tentativas.
        resultado["total_usd"] = round(maximo, 4)
        resultado["total_brl"] = _brl(maximo)
        if resultado["etapas"] and any(e["pago"] for e in resultado["etapas"]):
            restante = resultado["restante_usd"]
            if resultado["teto_usd"] > 0 and maximo > restante + 1e-9:
                resultado["avisos"].append(
                    f"No pior caso (todas refeitas), passa do que resta do teto de gasto "
                    f"(US$ {restante:.2f}). A fábrica para sozinha quando chegar no teto."
                )
    return resultado


def _custo_por_grupo(tasks: list[Task], tarefas: list[dict[str, Any]], vezes) -> list[dict]:
    """Ficha completa: custo de cada grupo (giro, expressões...), mínimo e pior caso."""
    from fabrica import ficha

    grupo_do_papel = {
        t.params["papel"]: t.params["grupo"] for t in tasks
        if t.capability == Cap.IMAGE_EDIT_IDENTITY and t.params.get("grupo")
    }  # fmt: skip
    grupos: dict[str, dict[str, Any]] = {}
    for t, item in zip(tasks, tarefas, strict=True):
        grupo = grupo_do_papel.get(t.params.get("papel"))
        if not grupo:
            continue
        g = grupos.setdefault(grupo, {"grupo": grupo, "rotulo": ficha.ROTULO_GRUPO[grupo],
                                      "imagens": 0, "minimo_usd": 0.0, "ate_usd": 0.0})  # fmt: skip
        if t.capability == Cap.IMAGE_EDIT_IDENTITY:
            g["imagens"] += 1
        usd = float(item.get("usd", 0.0)) if item["estimado"] else 0.0
        g["minimo_usd"] += usd
        g["ate_usd"] += usd * vezes(t)
    ordem = {g: i for i, g in enumerate(ficha.GRUPOS)}
    return [
        g | {"minimo_usd": round(g["minimo_usd"], 4), "ate_usd": round(g["ate_usd"], 4)}
        for g in sorted(grupos.values(), key=lambda g: ordem[g["grupo"]])
    ]


@app.post("/api/personagens/{character_id}/rostos/estimar")
def estimar_rostos(character_id: str, body: NovosRostos) -> dict[str, Any]:
    return _estimar_personagem(
        character_id,
        lambda s, c: personagens.criar_rostos(
            s, c, quantidade=body.quantidade, semente=body.semente, provedor=body.provedor
        ),
        "rostos",
    )


@app.post("/api/personagens/{character_id}/ficha/estimar")
def estimar_ficha(character_id: str, body: NovaFicha) -> dict[str, Any]:
    return _estimar_personagem(character_id, body.criar, "ficha")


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
        query = select(Job).options(*_TAREFAS_JUNTO).order_by(Job.created_at.desc()).limit(limite)
        if projeto:
            try:
                query = query.where(Job.project_id == services.get_project(session, projeto).id)
            except services.ServiceError as exc:
                raise HTTPException(404, str(exc)) from exc
        return [_job_brief(session, j) for j in session.scalars(query).all()]


MAX_VERSOES = 4
# Imagens por pedido de quadro-chave quando o provedor não declara limite: o menor entre os
# provedores de imagem por referência (Gemini: 14; OpenAI: 16).
LIMITE_IMAGENS_PADRAO = 14
_PAPEIS_IMAGEM = ("quadro", "personagem", *referencias.TIPOS)
# Parâmetros com id de artefato que só o servidor preenche (achado 1 da revisão).
# Também os campos internos do plano da ficha (time vermelho 3, V3): âncora de corpo, bíblia
# já validada, versão-base do rascunho e o personagem dono do trabalho.
_PARAMS_SO_DO_SERVIDOR = frozenset({"ficha", "referencia_artifact", "referencias_por_papel",
                                    "ficha_versao", "dentes", "corpo_mestre", "biblia_pedido",
                                    "ficha_versao_base", "personagem_id",
                                    "oferta",
                                    # trava de terceiros: só pela rota própria (K25, K27)
                                    "terceiros", "terceiros_nivel"})  # fmt: skip
# Receitas que só nascem pelas rotas do personagem (elas validam bíblia, mestre e corpo).
_RECEITAS_DO_PERSONAGEM = frozenset({"ficha", "rostos"})


def _pedido_do_trabalho(
    session: Session, body: NovoTrabalho
) -> tuple[str, Source | None, dict[str, Any], int, padroes.Juncao]:
    """Confere o pedido e devolve (projeto, fonte, parâmetros, número de versões, junção).

    Junta trabalho > padrões do projeto > fábrica (SPEC-016), lendo a versão dos padrões
    nesta mesma sessão. Resolve o personagem (ficha por papel, na versão do padrão) e as
    referências da biblioteca (por papel, só do mesmo projeto). Nada é gravado aqui além do
    que a ficha já fazia (medir enquadramento).
    """
    source: Source | None = None
    if body.fonte_id:
        source = _or_404(session.get(Source, body.fonte_id), "fonte")
        project_id = source.project_id
    elif body.projeto:
        try:
            project_id = services.get_project(session, body.projeto).id
        except services.ServiceError as exc:
            raise HTTPException(404, str(exc)) from exc
    else:
        raise HTTPException(400, "escolha o vídeo de origem (fonte_id) ou o projeto")
    params = dict(body.params)
    # Ids de artefato só entram pelo servidor (a partir de personagem_id e referencias, que
    # conferem projeto e procedência). Vindos direto do cliente, passariam sem conferência.
    proibidas = sorted(set(params) & _PARAMS_SO_DO_SERVIDOR)
    if proibidas:
        raise HTTPException(
            400,
            f"o pedido não pode trazer {', '.join(proibidas)}: esses campos são preenchidos "
            "pela fábrica. Escolha o personagem (personagem_id) e as imagens da biblioteca "
            "do projeto (referencias); uma imagem nova entra pela biblioteca de referências.",
        )
    try:
        juncao = padroes.preparar(
            session, session.get(Project, project_id), body.receita, params, body.provedores,
            body.personagem_id, usar=body.usar_padroes,
        )  # fmt: skip
    except padroes.PadroesErro as exc:
        raise HTTPException(400, str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(400, str(exc).strip("'\"")) from exc
    params = juncao.params
    if params.get("oferta_id"):  # SPEC-020: a fotografia da oferta só entra pelo servidor
        from fabrica import ofertas

        try:
            params["oferta"] = ofertas.snapshot(session, str(params["oferta_id"]), project_id)
        except services.ServiceError as exc:
            raise HTTPException(400, str(exc)) from exc
    try:
        versoes = int(params.pop("versoes", 1) or 1)
    except (TypeError, ValueError):
        raise HTTPException(400, "versões: use um número de 1 a 4") from None
    if not 1 <= versoes <= MAX_VERSOES:
        raise HTTPException(400, f"versões: de 1 a {MAX_VERSOES}")
    if juncao.personagem_id:
        character = _or_404(session.get(Character, juncao.personagem_id), "personagem")
        if character.project_id != project_id:
            raise HTTPException(400, "o personagem é de outro projeto")
        # SPEC-004: a API não escolhe mais UMA imagem; passa a ficha por papel e a receita
        # escolhe por tomada, pelo enquadramento (medido aqui se a fonte for antiga).
        # SPEC-016: com padrão do projeto, a ficha congelada da versão escolhida.
        versao_ficha = juncao.ficha_versao
        try:
            if source is not None:
                params |= personagens.params_para_modelar(session, character, source,
                                                          versao_ficha)  # fmt: skip
            else:
                params |= personagens.params_do_personagem(character, versao_ficha)
        except services.ServiceError as exc:
            raise HTTPException(400, str(exc)) from exc
    ids = params.get("referencias")
    grupos_do_pedido: set[str] = set()
    if ids:
        if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
            raise HTTPException(400, "referências: mande a lista de ids da biblioteca")
        try:
            grupos = referencias.agrupar_por_papel(session, ids, project_id)
        except services.ServiceError as exc:
            raise HTTPException(400, str(exc)) from exc
        params["referencias_por_papel"] = {
            papel: [item["artifact"] for item in itens] for papel, itens in grupos.items()
        }
        grupos_do_pedido = set(grupos)
    try:
        padroes.aplicar_imagens(session, juncao, params, grupos_do_pedido)
    except padroes.PadroesErro as exc:
        raise HTTPException(400, str(exc)) from exc
    if isinstance(params.get("instrucao"), str):
        params["instrucao"] = params["instrucao"].strip()
        if not params["instrucao"]:
            del params["instrucao"]
    unknown = set(juncao.provedores) - {v for k, v in vars(Cap).items() if k.isupper()}
    if unknown:
        raise HTTPException(400, f"capacidades desconhecidas: {sorted(unknown)}")
    try:
        for capability, chosen in juncao.provedores.items():
            catalog.choose(capability, chosen)
    except catalog.CatalogError as exc:
        raise HTTPException(400, str(exc)) from exc
    for capability, chosen in juncao.provedores.items():
        # Preferido do projeto aposentado ou sem chave: erro claro, nunca troca por outro.
        if juncao.origem_provedores.get(capability) == padroes.ORIGEM_PROJETO and (
            motivo := padroes.conferir_modelo(capability, chosen)
        ):
            raise HTTPException(400, f"padrão do projeto: {motivo}")
    return project_id, source, params, versoes, juncao


def _params_das_versoes(params: dict[str, Any], versoes: int) -> list[dict[str, Any]]:
    """Uma versão: os parâmetros como vieram. Várias: mesmo lote, sementes diferentes."""
    if versoes == 1:
        return [params]
    lote = new_id("lote")
    semente = params.get("semente")
    base = int(semente) if semente not in (None, "") else random.randint(1, 999_999)
    lista = []
    for i in range(versoes):
        versao = params | {"lote": lote, "versao_lote": i + 1, "versoes": versoes,
                           "semente": base + i * 1000}  # fmt: skip
        # Semente sozinha não muda nada na OpenAI: da 2ª em diante, uma variação pequena
        # (roupa, cabelo, luz) que nunca mexe em identidade, pose, enquadramento ou expressão.
        if (variacao := recipes.variacao_da_versao(i + 1)) and not params.get("variacao"):
            versao["variacao"] = variacao
        lista.append(versao)
    return lista


def _criar_um(
    session: Session, body: NovoTrabalho, project_id: str, source: Source | None,
    params: dict[str, Any], juncao: padroes.Juncao,
) -> Job:  # fmt: skip
    try:
        job = engine.create_job(
            session,
            project_id=project_id,
            source_id=source.id if source else None,
            recipe_id=body.receita,
            params=params,
            mode=body.modo,
            provider_overrides=juncao.provedores,
        )
        # Fotografia dos padrões e modelos congelados, na mesma sessão (SPEC-016).
        padroes.gravar(session, job, juncao, source, por="painel")
    except (engine.EngineError, catalog.CatalogError, KeyError, ValueError) as exc:
        raise HTTPException(400, str(exc).strip("'\"")) from exc
    _conferir_imagens_do_quadro(job)
    _conferir_juiz(job)
    return job


def _conferir_juiz(job: Job) -> None:
    """Juiz por IA sem modelo escolhido vira erro claro ANTES de gastar (SPEC-008)."""
    for task in job.tasks:
        if task.capability != Cap.JUDGE:
            continue
        try:
            catalog.choose(task.capability, task.provider_override)
        except catalog.CatalogError:
            raise HTTPException(
                400,
                "o juiz por IA precisa de um modelo: escolha em 'Modelo do juiz por IA' "
                "(ou troque o juiz para 'rosto' ou 'nenhum').",
            ) from None


def _conferir_imagens_do_quadro(job: Job) -> None:
    """Pedido de quadro-chave com imagens demais vira erro claro ANTES de gastar."""
    for task in job.tasks:
        if task.capability != Cap.KEYFRAME:
            continue
        try:
            entry = catalog.choose(task.capability, task.provider_override)
        except catalog.CatalogError:
            continue  # sem modelo escolhido: o motor avisa na hora de rodar
        provider = get_provider(entry.provider)
        contagem = {
            papel: len(v) if isinstance(v, list) else 1
            for papel, v in task.inputs.items()
            if papel in _PAPEIS_IMAGEM
        }
        # Ficha com várias imagens: o provedor recebe a lista "personagens" no lugar da única.
        if isinstance(task.inputs.get("personagens"), list):
            contagem["personagem"] = len(task.inputs["personagens"])
        max_personagens = getattr(provider, "max_personagens", None)
        if max_personagens and contagem.get("personagem", 0) > max_personagens:
            raise HTTPException(
                400,
                f"o quadro-chave teria {contagem['personagem']} imagens do personagem, mas o "
                f"{entry.raw.get('modelo') or entry.id} aceita até {max_personagens}. Diminua "
                "'imagens da ficha por quadro' (referencias_personagem).",
            )
        total = sum(contagem.values())
        limite = int(getattr(provider, "max_total", 0) or LIMITE_IMAGENS_PADRAO)
        sem_personagem = total - contagem.get("personagem", 0)
        max_objetos = getattr(provider, "max_objetos", None)
        tomada = f"da tomada {task.shot.index + 1}" if task.shot else ""
        nome = entry.raw.get("modelo") or entry.id
        if total > limite:
            raise HTTPException(
                400,
                f"o quadro-chave {tomada} teria {total} imagens (o quadro original, o "
                f"personagem e as referências), mas o {nome} aceita até {limite}. Tire "
                f"{total - limite} referência(s) e tente de novo.",
            )
        if max_objetos and sem_personagem > max_objetos:
            raise HTTPException(
                400,
                f"o quadro-chave {tomada} teria {sem_personagem} imagens de roupa, cenário, "
                f"objeto ou quadro, mas o {nome} aceita até {max_objetos}. Tire "
                f"{sem_personagem - max_objetos} referência(s) e tente de novo.",
            )


@app.post("/api/trabalhos", status_code=201)
def criar_trabalho(body: NovoTrabalho) -> dict[str, Any]:
    """Cria o trabalho. Com `params.versoes` > 1, cria um trabalho por versão (mesmo `lote`)
    e devolve o primeiro, com a lista das versões em `lote`."""
    if body.receita in _RECEITAS_DO_PERSONAGEM:
        # Só a estimativa genérica aceita estas receitas (não cria nada).
        raise HTTPException(
            400,
            f"a receita '{body.receita}' não é criada por aqui: use a tela do personagem "
            "(rotas /api/personagens/...), que confere a bíblia, o rosto-mestre e o corpo.",
        )
    with session_scope() as session:
        project_id, source, params, versoes, juncao = _pedido_do_trabalho(session, body)
        job_ids = []
        for version_params in _params_das_versoes(params, versoes):
            job = _criar_um(session, body, project_id, source, version_params, juncao)
            session.flush()
            job_ids.append(job.id)
    if body.iniciar:
        for job_id in job_ids:
            runner.submit(job_id)
    with session_scope() as session:
        job = session.get(Job, job_ids[0])
        # Avisos da criação (ex.: gasto pago desligado, etapa sem modelo campeão).
        return _job_detail(session, job) | {"avisos": list((job.padroes or {}).get("avisos", []))}


def _caminho_para_estimar(session: Session, value: Any) -> Path | list[Path]:
    """Entrada de uma etapa para a estimativa: artefato que já existe vira o arquivo; saída
    de etapa que ainda não rodou vira um caminho que não existe (o provedor usa o padrão)."""
    items = value if isinstance(value, list) else [value]
    paths: list[Path] = []
    for item in items:
        artifact = session.get(Artifact, item["artifact"]) if "artifact" in item else None
        paths.append(
            artifacts.local_path(artifact) if artifact
            else Path(f"ainda-nao-existe/{item.get('task', '?')}")
        )  # fmt: skip
    return paths if isinstance(value, list) else paths[0]


def _itens(value: Any) -> list[dict[str, Any]]:
    return [i for i in (value if isinstance(value, list) else [value]) if isinstance(i, dict)]


def _entradas_que_ainda_nao_existem(task: Task) -> set[str]:
    """Entradas da etapa que são saída de outra etapa (na estimativa, nada rodou ainda)."""
    return {
        nome for nome, value in (task.inputs or {}).items()
        if _itens(value) and all("task" in i for i in _itens(value))
    }  # fmt: skip


def _segundos_para_aproximar(task: Task) -> float | None:
    """Duração em que a faixa aproximada se baseia: o roteiro lê a fala da fonte (duração da
    fonte); a voz lê o roteiro (duração alvo) ou a fala da fonte."""
    job = task.job
    fonte = float((job.source.probe or {}).get("duration") or 0) if job.source else 0.0
    alvo = next(
        (float(t.params["duracao_alvo_s"]) for t in job.tasks if t.params.get("duracao_alvo_s")),
        0.0,
    )
    if task.capability == Cap.SCRIPT:
        return fonte or None
    return alvo or fonte or None


def _estimar_tarefa(session: Session, task: Task) -> dict[str, Any]:
    """Custo previsto de uma etapa, sem chamar nada pago."""
    try:
        entry = catalog.choose(task.capability, task.provider_override)
    except catalog.CatalogError as exc:
        # SPEC-016 (P6b): etapa sem campeão e sem modelo escolhido fica "não estimado".
        motivo = str(exc)  # já em português, dizendo onde escolher (catalog.choose)
        return {"capacidade": task.capability, "modelo_id": None, "estimado": False,
                "pago": False, "motivo": motivo}  # fmt: skip
    provider = get_provider(entry.provider)
    pago = bool(getattr(provider, "metered", False))
    info: dict[str, Any] = {
        "capacidade": task.capability,
        "modelo_id": entry.id,
        "modelo": entry.raw.get("modelo") or entry.id,
        "provedor": entry.provider,
        "tipo_custo": (entry.raw.get("custo") or {}).get("tipo", ""),
        "pago": pago,
        "externo": bool(getattr(provider, "externo", False)),
        "usd": 0.0,
        "estimado": True,
        **_chave_info(entry.provider),
    }
    if not pago:
        return info
    ctx = RunContext(
        capability=task.capability,
        params=dict(task.params),
        inputs={n: _caminho_para_estimar(session, v) for n, v in task.inputs.items()},
        workdir=get_settings().work_dir / "estimativa",
        entry=dict(entry.raw),
    )
    ainda_nao = _entradas_que_ainda_nao_existem(task)
    depende = getattr(provider, "entradas_do_custo", None)
    falta = sorted(set(depende(ctx)) & ainda_nao) if callable(depende) else []
    if falta:
        # O custo depende de um texto que só existe depois de outra etapa rodar (ex.: a voz
        # lê a transcrição ou o roteiro). Estimar com o arquivo ausente daria US$ 0,00
        # "estimado": fica fora da conta, com o motivo e, se der, uma faixa aproximada.
        origem = next(
            (item.get("task") for item in _itens(task.inputs[falta[0]]) if "task" in item), "?"
        )
        out = info | {
            "estimado": False,
            "motivo": f"o custo depende de '{falta[0]}', que só existe depois da etapa "
            f"{origem}; o valor exato aparece quando ela rodar",
        }
        segundos = _segundos_para_aproximar(task)
        faixa = getattr(provider, "faixa_por_duracao", None)
        if segundos and callable(faixa):
            with contextlib.suppress(Exception):  # sem faixa, fica só o motivo
                out["aproximado"] = faixa(ctx, segundos) | {
                    "segundos_base": round(segundos, 1), "rotulo": "💭 aproximado"
                }  # fmt: skip
        return out
    try:
        usd, base = provider.estimate_cost(ctx)  # type: ignore[attr-defined]
    except Exception as exc:  # noqa: BLE001 - estimativa que não fecha vira motivo escrito
        # Vídeo de uma tomada que ainda não existe: estima pela duração da tomada.
        seconds = task.shot.duration if task.shot else None
        try:
            if seconds is None or not hasattr(provider, "estimate"):
                raise exc
            resolution = provider._resolution(ctx) if hasattr(provider, "_resolution") else None
            usd, base = provider.estimate(seconds, resolution)  # type: ignore[attr-defined]
        except Exception as exc2:  # noqa: BLE001
            return info | {"estimado": False,
                           "motivo": get_settings().scrub(str(exc2))[:300]}  # fmt: skip
    return info | {"usd": round(float(usd), 4), "base": base}


@app.post("/api/trabalhos/estimar")
def estimar_trabalho(body: NovoTrabalho) -> dict[str, Any]:
    """Custo ANTES de gerar: monta o plano como na criação, estima cada etapa paga e desfaz
    tudo (nada fica gravado). Mesmo corpo de POST /api/trabalhos."""
    if body.personagem_id and body.fonte_id:
        # Fonte antiga sem enquadramento medido: a medição (lenta) fica gravada numa sessão
        # própria ANTES do plano. Sem isso, o rollback do fim a descartava e cada estimativa
        # (a cada tecla no painel) media tudo de novo.
        with session_scope() as session:
            source = session.get(Source, body.fonte_id)
            if source is not None:
                services.ensure_framing(session, source)
    with session_scope() as session:
        project_id, source, params, versoes, juncao = _pedido_do_trabalho(session, body)
        first = _params_das_versoes(params, versoes)[0]
        job = _criar_um(session, body, project_id, source, first, juncao)
        session.flush()
        fotografia = dict(job.padroes or {})
        rights = source.rights if source else ""
        terceiros_nivel = procedencia.nivel_terceiros(session.get(Project, project_id))
        tarefas = [_estimar_tarefa(session, t) for t in job.tasks]
        repete = _repeticoes_no_pior_caso(job)
        maximo = sum(
            item.get("usd", 0.0) * repete.get(t.key, 1)
            for t, item in zip(job.tasks, tarefas, strict=True)
            if item["estimado"]
        )
        gasto = gastos.gasto_pago_usd(session, metered_ids())
        tem_legenda = any(t.capability == Cap.CAPTIONS for t in job.tasks)
        session.rollback()  # o plano foi só para a conta: nada fica no banco
    resultado = _resumir_estimativa(body.receita, tarefas, gasto, rights=rights, versoes=versoes,
                                    terceiros_nivel=terceiros_nivel)  # fmt: skip
    if repete:
        _aplicar_pior_caso(resultado, maximo * versoes, max(repete.values()))
    if tem_legenda and body.fonte_id:
        aviso = _aviso_legenda_existente(body.fonte_id, str(first.get("legenda_posicao") or "auto"))
        if aviso:
            resultado["avisos"].append(aviso)
    # SPEC-016: os padrões usados e o pior caso por vídeo contra o teto por vídeo.
    resultado["padroes"] = fotografia
    teto_video = (fotografia.get("tetos") or {}).get("por_video_usd")
    resultado["teto_por_video_usd"] = teto_video
    pior_por_video = resultado["total_usd"] / max(versoes, 1)
    resultado["pior_caso_por_video_usd"] = round(pior_por_video, 4)
    if teto_video and pior_por_video > teto_video + 1e-9:
        resultado["avisos"].append(
            f"No pior caso, cada vídeo custa até US$ {pior_por_video:.2f}, acima do teto por "
            f"vídeo (US$ {teto_video:.2f}): o vídeo para no teto e espera você aumentar."
        )
    return resultado


def _aviso_legenda_existente(fonte_id: str, posicao: str) -> str | None:
    """A fonte já tem legenda queimada? Mede uma vez e guarda na fonte (como o enquadramento)."""
    from fabrica.media import texto_queimado

    with session_scope() as session:
        source = session.get(Source, fonte_id)
        if source is None:
            return None
        return texto_queimado.aviso_da_fonte(texto_queimado.medida_da_fonte(session, source),
                                             posicao)  # fmt: skip


def _repeticoes_no_pior_caso(job: Job) -> dict[str, int]:
    """Etapas que a refação automática pode repetir: a conferida E a conferência (o juiz
    pago olha de novo a cada tentativa). {chave: quantas vezes no máximo}."""
    repete: dict[str, int] = {}
    for task in job.tasks:
        if task.confere:
            repete[task.confere] = max(repete.get(task.confere, 1), task.max_tentativas)
            repete[task.key] = max(repete.get(task.key, 1), task.max_tentativas)
    return repete


def _aplicar_pior_caso(resultado: dict[str, Any], maximo: float, tentativas: int) -> None:
    """Total da estimativa = pior caso (todas as tentativas usadas), dito em palavras."""
    resultado["minimo_usd"] = resultado["total_usd"]
    resultado["max_tentativas"] = tentativas
    resultado["pior_caso"] = (
        f"No pior caso, cada quadro-chave é refeito até {tentativas} vezes e, a cada vez, o "
        "juiz confere de novo: até "
        f"{tentativas} × (quadro + juiz). Se o juiz aprovar de primeira, sai pelo mínimo."
    )
    if maximo <= resultado["total_usd"] + 1e-9:
        return
    resultado["total_usd"] = round(maximo, 4)
    resultado["total_brl"] = _brl(maximo)
    teto, restante = resultado["teto_usd"], resultado["restante_usd"]
    if teto > 0 and maximo > restante + 1e-9 and any(e["pago"] for e in resultado["etapas"]):
        resultado["avisos"].append(
            f"No pior caso (todas as tentativas usadas, até US$ {maximo:.2f}), passa do que "
            f"resta do teto de gasto (US$ {restante:.2f}). A fábrica para sozinha no teto."
        )


def _resumir_estimativa(
    receita: str | None,
    tarefas: list[dict[str, Any]],
    gasto: float,
    *,
    rights: str,
    versoes: int,
    terceiros_nivel: str = "fechado",
) -> dict[str, Any]:
    """Agrupa as etapas estimadas por capacidade e modelo, soma e escreve os avisos."""
    settings = get_settings()
    grupos: dict[tuple[str, str | None], dict[str, Any]] = {}
    for item in tarefas:
        key = (item["capacidade"], item.get("modelo_id"))
        grupo = grupos.setdefault(key, {**item, "quantidade": 0, "usd_total": 0.0})
        grupo["quantidade"] += 1
        grupo["usd_total"] = round(grupo["usd_total"] + item.get("usd", 0.0), 4)
        if not item["estimado"]:
            grupo["estimado"] = False
            grupo["motivo"] = item.get("motivo", "")
        if item.get("aproximado"):
            soma = grupo.setdefault(
                "aproximado_total", {**item["aproximado"], "usd_min": 0.0, "usd_max": 0.0}
            )
            soma["usd_min"] = round(soma["usd_min"] + item["aproximado"].get("usd_min", 0.0), 4)
            soma["usd_max"] = round(soma["usd_max"] + item["aproximado"].get("usd_max", 0.0), 4)
    etapas = [g | {"usd_cada": g.pop("usd", 0.0)} for g in grupos.values()]
    por_versao = round(sum(e["usd_total"] for e in etapas if e["estimado"]), 4)
    total = round(por_versao * versoes, 4)
    fora = [e for e in etapas if not e["estimado"]]
    aprox = [e["aproximado_total"] for e in fora if e.get("aproximado_total")]
    teto = settings.spend_cap_usd
    restante = round(max(0.0, teto - gasto), 4)
    pagas = [e for e in etapas if e["pago"]]
    avisos: list[str] = []
    for e in etapas:
        if not e.get("chave_presente", True):
            avisos.append(
                f"{e['modelo']}: falta a chave {e['chave']} no arquivo .env. Sem ela, esta "
                "etapa para com erro. Escolha outro modelo ou peça a chave."
            )
        if (rights == Rights.REFERENCE and e.get("externo")
                and not procedencia.pode_sair(terceiros_nivel, e.get("provedor", ""), True)):
            # Mesma regra do motor (procedencia.pode_sair), pelo nível do projeto.
            avisos.append(
                f"{e['modelo']} manda imagens para fora desta máquina, e este vídeo é de "
                f"terceiros (referência) com a trava do projeto no nível '{terceiros_nivel}': "
                "a fábrica vai recusar. Use um vídeo próprio, licenciado ou sintético, um "
                "modelo que rode nesta máquina, ou peça a quem cuida da instalação para "
                "mudar o nível (fabrica terceiros -p <projeto> --nivel servicos --confirmo "
                "\"…\")."
            )  # fmt: skip
    if pagas and teto <= 0:
        avisos.append(
            "O gasto pago está desligado (FABRICA_SPEND_CAP_USD=0 no .env): o vídeo vai parar "
            f"na primeira etapa paga. {gastos.PARA_LIBERAR[0].upper()}{gastos.PARA_LIBERAR[1:]}."
        )
    elif pagas and total > restante + 1e-9:
        avisos.append(
            f"A estimativa (até US$ {total:.2f}) passa do que resta do teto de gasto "
            f"(US$ {restante:.2f} de US$ {teto:.2f}). Faça menos versões ou aumente "
            "FABRICA_SPEND_CAP_USD no .env."
        )
    return {
        "receita": receita,
        "versoes": versoes,
        "etapas": etapas,
        "por_versao_usd": por_versao,
        "total_usd": total,
        "total_brl": _brl(total),
        "gratis": sorted({
            e["capacidade"] for e in etapas
            if not e["pago"] and e["estimado"] and e.get("tipo_custo") != "ficticio"
        }),  # fmt: skip
        # Simulação: custo zero porque não é de verdade (nunca aparece como "grátis").
        "simulado": sorted({e["capacidade"] for e in etapas if e.get("tipo_custo") == "ficticio"}),
        "nao_estimado": [
            {"capacidade": e["capacidade"], "modelo": e.get("modelo"), "motivo": e["motivo"],
             **({"aproximado": e["aproximado_total"]} if e.get("aproximado_total") else {})}
            for e in etapas if not e["estimado"]
        ],  # fmt: skip
        # "ate": tudo que pode cobrar está na conta; "a_partir_de": há etapa fora da conta
        # (ver nao_estimado), então o total é o mínimo, não o teto.
        "total_tipo": "a_partir_de" if fora else "ate",
        # 💭 Faixa aproximada do que ficou fora da conta (pela duração), já × versões.
        "aproximado_fora_da_conta_usd": (
            {"usd_min": round(sum(a["usd_min"] for a in aprox) * versoes, 4),
             "usd_max": round(sum(a["usd_max"] for a in aprox) * versoes, 4),
             "rotulo": "💭 aproximado"} if aprox else None
        ),  # fmt: skip
        "avisos": list(dict.fromkeys(avisos)),
        "teto_usd": teto,
        "gasto_usd": round(gasto, 4),
        "restante_usd": restante,
        # O vídeo pago só roda depois de alguém aprovar o quadro-chave.
        "tem_portao": any(e["capacidade"] == Cap.KEYFRAME for e in etapas),
    }


@app.get("/api/trabalhos/{job_id}")
def ver_trabalho(job_id: str) -> dict[str, Any]:
    with session_scope() as session:
        return _job_detail(session, _or_404(session.get(Job, job_id), "trabalho"))


@app.post("/api/trabalhos/{job_id}/continuar")
def continuar_trabalho(job_id: str) -> dict[str, Any]:
    # Relê o .env: quem acabou de colar uma chave não precisa desligar e ligar a fábrica.
    get_settings.cache_clear()
    with session_scope() as session:
        job = _or_404(session.get(Job, job_id), "trabalho")
        if job.parada and engine.condicao_continua(session, job):
            # Parado por teto e nada mudou: não roda nada (SPEC-016).
            raise HTTPException(409, f"o trabalho continua parado: {job.parada.get('motivo')}")
        if not runner.is_active(job_id):
            engine.retry_failed(session, job_id)
    runner.submit(job_id)
    with session_scope() as session:
        return _job_detail(session, session.get(Job, job_id))


@app.post("/api/trabalhos/{job_id}/teto")
def aumentar_teto(job_id: str, body: NovoTeto) -> dict[str, Any]:
    """Novo teto por vídeo para um trabalho criado (SPEC-016, decisão 11). Se cobrir a
    próxima etapa, limpa a parada e põe o trabalho na fila."""
    get_settings.cache_clear()
    with session_scope() as session:
        _or_404(session.get(Job, job_id), "trabalho")
        try:
            resultado = engine.aumentar_teto(session, job_id, body.teto_por_video_usd,
                                             motivo=body.motivo, por="painel")  # fmt: skip
        except engine.EngineError as exc:
            raise HTTPException(400, str(exc)) from exc
    if resultado["liberou"]:
        runner.submit(job_id)
    with session_scope() as session:
        return _job_detail(session, session.get(Job, job_id)) | {"teto": resultado}


@app.get("/api/projetos/{slug}/padroes")
def ver_padroes(slug: str) -> dict[str, Any]:
    with session_scope() as session:
        try:
            project = services.get_project(session, slug)
        except services.ServiceError as exc:
            raise HTTPException(404, str(exc)) from exc
        return padroes.efetivos(session, project)


@app.put("/api/projetos/{slug}/padroes")
def salvar_padroes(slug: str, body: SalvarPadroes) -> dict[str, Any]:
    """Grava a versão N+1 dos padrões. `versao_base` velha → 409."""
    get_settings.cache_clear()
    with session_scope() as session:
        try:
            project = services.get_project(session, slug)
        except services.ServiceError as exc:
            raise HTTPException(404, str(exc)) from exc
        try:
            linha, antigos = padroes.salvar(session, project, body.valores, nota=body.nota,
                                            versao_base=body.versao_base)  # fmt: skip
        except padroes.Conflito as exc:
            raise HTTPException(409, str(exc)) from exc
        except padroes.PadroesErro as exc:
            raise HTTPException(400, str(exc)) from exc
        return padroes.efetivos(session, project) | {
            "salvo": {"versao": linha.versao, "trabalhos_em_versao_antiga": antigos},
            "mensagem": f"Padrões salvos (versão {linha.versao}). Valem para os próximos "
            f"vídeos." + (f" {antigos} já criado(s) continuam numa versão anterior."
                          if antigos else ""),
        }  # fmt: skip


def _versao_dict(linha: Any) -> dict[str, Any]:
    return {"versao": linha.versao, "valores": linha.valores, "nota": linha.nota,
            "criado_em": linha.criado_em.isoformat()}  # fmt: skip


@app.get("/api/projetos/{slug}/padroes/versoes")
def historico_padroes(slug: str) -> list[dict[str, Any]]:
    with session_scope() as session:
        try:
            project = services.get_project(session, slug)
        except services.ServiceError as exc:
            raise HTTPException(404, str(exc)) from exc
        return [_versao_dict(v) for v in padroes.historico(session, project)]


@app.get("/api/projetos/{slug}/padroes/versoes/{n}")
def versao_dos_padroes(slug: str, n: int) -> dict[str, Any]:
    with session_scope() as session:
        try:
            project = services.get_project(session, slug)
            return _versao_dict(padroes.versao(session, project, n))
        except services.ServiceError as exc:
            raise HTTPException(404, str(exc)) from exc


@app.get("/api/padroes/comparar")
def comparar_padroes(a: str, b: str) -> dict[str, Any]:
    with session_scope() as session:
        try:
            return padroes.comparar(session, a, b)
        except padroes.PadroesErro as exc:
            raise HTTPException(404, str(exc)) from exc


@app.post("/api/fontes/{source_id}/redividir")
def redividir_fonte(source_id: str, body: Redividir) -> dict[str, Any]:
    with session_scope() as session:
        source = _or_404(session.get(Source, source_id), "fonte")
        try:
            services.redividir(session, source, body.tomada_max_s)
        except services.ServiceError as exc:
            raise HTTPException(409, str(exc)) from exc
        session.refresh(source)
        return _source(source, shots=True)


@app.post("/api/trabalhos/{job_id}/aprovar")
def aprovar(job_id: str, body: Aprovar) -> dict[str, Any]:
    with session_scope() as session:
        job = _or_404(session.get(Job, job_id), "trabalho")
        if body.tarefa is None and not body.todas:
            raise HTTPException(400, "diga qual quadro aprovar (tarefa) ou mande todas=true")
        if not engine.waiting_approval(job):
            raise HTTPException(409, "não há nada aguardando aprovação neste trabalho")
        try:
            if body.tarefa is None:
                # "Aprovar todos": só portões comuns de quadro/imagem (achado 4).
                aprovacao = engine.approve_all(session, job_id)
            else:
                aprovadas = engine.approve_task(session, job_id, body.tarefa)
                aprovacao = {"aprovadas": aprovadas, "quantidade_aprovadas": len(aprovadas),
                             "de_fora": []}  # fmt: skip
        except engine.EngineError as exc:
            raise HTTPException(409, str(exc)) from exc
        if not aprovacao["aprovadas"]:
            motivos = "; ".join(f"{d['tarefa']}: {d['motivo']}" for d in aprovacao["de_fora"])
            raise HTTPException(
                409, f"nada foi aprovado em lote. Cada uma destas precisa da sua ação: {motivos}"
            )
    runner.submit(job_id)
    with session_scope() as session:
        return _job_detail(session, session.get(Job, job_id)) | {"aprovacao": aprovacao}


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


@app.post("/api/trabalhos/{job_id}/finalista")
def escolher_finalista(job_id: str, body: EscolherFinalista) -> dict[str, Any]:
    """O dono troca a imagem de uma etapa por outra finalista do laço de qualidade. Nada é
    gerado de novo; as etapas que dependem dela rodam de novo pelo caminho normal."""
    if runner.is_active(job_id):
        raise HTTPException(409, "o trabalho está rodando; espere terminar para trocar a imagem")
    with session_scope() as session:
        _or_404(session.get(Job, job_id), "trabalho")
        try:
            troca = engine.escolher_finalista(session, job_id, body.tarefa, body.finalista)
        except engine.SemFinalistas as exc:
            raise HTTPException(409, str(exc)) from exc
        except engine.EngineError as exc:
            raise HTTPException(400, str(exc)) from exc
    if troca["mudou"]:
        runner.submit(job_id)
    with session_scope() as session:
        return _job_detail(session, session.get(Job, job_id)) | {"troca": troca}


@app.post("/api/trabalhos/{job_id}/desistir")
def desistir(job_id: str, body: Desistir) -> dict[str, Any]:
    """Conferência reprovada: desiste da etapa (ela e o trabalho ficam "falhou"). Sem
    tarefa, com o trabalho parado por teto: desiste do trabalho (SPEC-016)."""
    if runner.is_active(job_id):
        raise HTTPException(409, "o trabalho está rodando; espere terminar")
    with session_scope() as session:
        _or_404(session.get(Job, job_id), "trabalho")
        try:
            if body.tarefa is None:
                engine.desistir_do_parado(session, job_id)
            else:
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


@app.post("/api/coleta/apagar")
def apagar_da_coleta(body: ApagarColeta) -> dict[str, Any]:
    """Apaga vídeo minerado ou perfil (e a fonte baixada sem uso). Exige confirmar="APAGAR"."""
    if body.alvo.startswith("pfl_") and coletas.is_active(body.alvo):
        raise HTTPException(409, "a coleta deste perfil está rodando; espere terminar")
    try:
        return coleta.apagar(body.alvo, confirmar=body.confirmar, com_baixados=body.com_baixados)
    except coleta.ColetaError as exc:
        codigo = 404 if "não encontrado" in str(exc) else 400
        if "usada pelos trabalhos" in str(exc):
            codigo = 409
        raise HTTPException(codigo, str(exc)) from exc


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


from fabrica.api_maquina import router as _rotas_da_maquina  # noqa: E402 (SPEC-020)

app.include_router(_rotas_da_maquina)

from fabrica.api_integracoes import router as _rotas_das_redes  # noqa: E402 (redes no painel)

app.include_router(_rotas_das_redes)

from fabrica.api_midia import router as _rotas_de_midia  # noqa: E402 (miniaturas e prévias)

app.include_router(_rotas_de_midia)

from fabrica.api_inteligencia import router as _rotas_da_inteligencia  # noqa: E402 (mercado)

app.include_router(_rotas_da_inteligencia)

from fabrica.api_placa import router as _rotas_da_placa  # noqa: E402 (modelar na placa)

app.include_router(_rotas_da_placa)

from fabrica.api_loja import router as _rotas_da_loja  # noqa: E402 (formatos de loja)

app.include_router(_rotas_da_loja)

from fabrica.api_custos import router as _rotas_de_custos  # noqa: E402 (tabela de custos)

app.include_router(_rotas_de_custos)

from fabrica.api_tomadas import router as _rotas_das_tomadas  # noqa: E402 (cortes à mão)

app.include_router(_rotas_das_tomadas)

from fabrica.api_blocos import router as _rotas_dos_blocos  # noqa: E402 (formatos de blocos)

app.include_router(_rotas_dos_blocos)

# O painel compilado (web/dist) é servido na raiz. Precisa vir depois das rotas /api.
if WEB_DIST.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="painel")

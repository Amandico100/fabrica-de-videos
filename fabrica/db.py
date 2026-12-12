"""Modelo de dados da fábrica.

Hierarquia: Projeto → (Personagens, Fontes) → Trabalho → Tarefas → Tentativas → Artefatos.

- Uma FONTE é um vídeo importado, dividido em TOMADAS (shots).
- Um TRABALHO (job) aplica uma RECEITA (o "app") a uma fonte e vira um grafo de TAREFAS.
- Cada TAREFA pede uma CAPACIDADE (ex.: video.replace_character); quem a executa é um
  provedor escolhido pelo catálogo. Cada execução é uma TENTATIVA com tempo, custo e
  classe de evidência registrados.
- Refazer uma tarefa cria nova tentativa e invalida só o que depende dela.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    sessionmaker,
)

from fabrica.config import get_settings


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON, list[str]: JSON}


# ---------------------------------------------------------------- estados


class Rights:
    """De onde veio o material e o que podemos fazer com ele."""

    OWN = "proprio"  # gravado/gerado por nós
    LICENSED = "licenciado"  # licença explícita (banco de imagens, autorização escrita)
    SYNTHETIC = "sintetico"  # gerado por IA dentro da fábrica
    REFERENCE = "referencia"  # de terceiros: só estudo local, nunca publicar o derivado direto
    ALL = (OWN, LICENSED, SYNTHETIC, REFERENCE)


class Status:
    PENDING = "pendente"
    RUNNING = "rodando"
    DONE = "concluido"
    FAILED = "falhou"
    STALE = "desatualizado"  # precisa rodar de novo porque algo antes mudou
    WAITING = "aguardando"  # parado num portão: falta aprovação humana
    # Parado por um teto (SPEC-016): nenhuma tentativa foi aberta; o motivo e o que fazer
    # ficam em `Job.parada`. Não é falha: liberado o teto, segue de onde parou.
    PARADO = "parado"


class Evidence:
    """Três tipos de prova que nunca se misturam."""

    DETERMINISTIC = "montagem"  # corte/colagem em CPU, sem IA
    SIMULATED = "simulado"  # provedor de mentira, só valida o encanamento
    GENERATIVE = "generativo"  # modelo de IA de verdade transformou o vídeo
    EXTERNAL = "externo"  # arquivo entregue pronto, feito fora da fábrica
    NONE = "nenhuma"  # tentativa que ainda não produziu nada (rodando ou falhou)


# ---------------------------------------------------------------- tabelas


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("prj"))
    slug: Mapped[str] = mapped_column(String, unique=True, index=True)
    name: Mapped[str] = mapped_column(String)
    niche: Mapped[str] = mapped_column(String, default="")
    language: Mapped[str] = mapped_column(String, default="pt-BR")
    settings: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(default=now)

    characters: Mapped[list[Character]] = relationship(back_populates="project")
    sources: Mapped[list[Source]] = relationship(back_populates="project")


class Character(Base):
    """Personagem do projeto. `bible` é a ficha escrita; as imagens ficam em CharacterAsset."""

    __tablename__ = "characters"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("chr"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    name: Mapped[str] = mapped_column(String)
    bible: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(default=now)

    project: Mapped[Project] = relationship(back_populates="characters")
    assets: Mapped[list[CharacterAsset]] = relationship(back_populates="character")


class CharacterAsset(Base):
    __tablename__ = "character_assets"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("cas"))
    character_id: Mapped[str] = mapped_column(ForeignKey("characters.id"), index=True)
    # Papel: lista fechada em personagens.PAPEIS (mestre, perfil...); "frente" = antigo.
    role: Mapped[str] = mapped_column(String)
    artifact_id: Mapped[str] = mapped_column(ForeignKey("artifacts.id"))
    # Proveniência: tentativa, modelo, versao, pedido, semente, data, nota_semelhanca, estado.
    meta: Mapped[dict[str, Any]] = mapped_column(default=dict)

    character: Mapped[Character] = relationship(back_populates="assets")
    artifact: Mapped[Artifact] = relationship()


class Artifact(Base):
    """Arquivo guardado pelo conteúdo (sha256). O mesmo conteúdo nunca é gravado duas vezes."""

    __tablename__ = "artifacts"

    id: Mapped[str] = mapped_column(String, primary_key=True)  # art_<sha256[:16]>
    sha256: Mapped[str] = mapped_column(String, unique=True, index=True)
    kind: Mapped[str] = mapped_column(String)  # video, audio, imagem, json, texto
    path: Mapped[str] = mapped_column(String)  # relativo à pasta de artefatos
    bytes: Mapped[int] = mapped_column(Integer)
    meta: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(default=now)


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("src"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    title: Mapped[str] = mapped_column(String)
    origin: Mapped[str] = mapped_column(String)  # caminho ou URL de onde veio
    rights: Mapped[str] = mapped_column(String, default=Rights.REFERENCE)
    artifact_id: Mapped[str] = mapped_column(ForeignKey("artifacts.id"))
    probe: Mapped[dict[str, Any]] = mapped_column(default=dict)
    # Informações extras sobre a origem (ex.: "coleta": endereço, autor, métricas e data).
    meta: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(default=now)

    project: Mapped[Project] = relationship(back_populates="sources")
    artifact: Mapped[Artifact] = relationship()
    shots: Mapped[list[Shot]] = relationship(back_populates="source", order_by="Shot.index")


class Shot(Base):
    """Tomada: trecho contínuo entre dois cortes do vídeo de origem."""

    __tablename__ = "shots"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("sht"))
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"), index=True)
    index: Mapped[int] = mapped_column(Integer)
    start: Mapped[float] = mapped_column(Float)
    end: Mapped[float] = mapped_column(Float)
    kind: Mapped[str] = mapped_column(String, default="indefinido")
    meta: Mapped[dict[str, Any]] = mapped_column(default=dict)

    source: Mapped[Source] = relationship(back_populates="shots")

    @property
    def duration(self) -> float:
        return self.end - self.start


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("job"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    recipe: Mapped[str] = mapped_column(String)
    params: Mapped[dict[str, Any]] = mapped_column(default=dict)
    mode: Mapped[str] = mapped_column(String, default="normal")  # normal | aaa
    status: Mapped[str] = mapped_column(String, default=Status.PENDING)
    version: Mapped[int] = mapped_column(Integer, default=0)  # sobe a cada refação
    created_at: Mapped[datetime] = mapped_column(default=now)
    finished_at: Mapped[datetime | None] = mapped_column(nullable=True)
    error: Mapped[str] = mapped_column(Text, default="")  # motivo legível quando o trabalho cai
    # Fotografia dos padrões usados na criação (SPEC-016): versão, valor e origem de cada
    # campo, ficha, modelos, semente, tetos e alterações. `{}` = criado antes dos padrões.
    padroes: Mapped[dict[str, Any]] = mapped_column(default=dict)
    # Parada por teto (SPEC-016): {tipo, motivo, desde, libera_em, ...}; nulo = não parado.
    parada: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    project: Mapped[Project] = relationship()
    source: Mapped[Source | None] = relationship()
    tasks: Mapped[list[Task]] = relationship(back_populates="job", order_by="Task.order")


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("tsk"))
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    key: Mapped[str] = mapped_column(String)  # único dentro do trabalho, ex.: "t003/transformar"
    order: Mapped[int] = mapped_column(Integer, default=0)
    shot_id: Mapped[str | None] = mapped_column(ForeignKey("shots.id"), nullable=True)
    capability: Mapped[str] = mapped_column(String)
    params: Mapped[dict[str, Any]] = mapped_column(default=dict)
    # nome da entrada -> {"artifact": id} ou {"task": chave, "output": nome}
    inputs: Mapped[dict[str, Any]] = mapped_column(default=dict)
    depends_on: Mapped[list[str]] = mapped_column(default=list)
    status: Mapped[str] = mapped_column(String, default=Status.PENDING)
    provider_override: Mapped[str | None] = mapped_column(String, nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")  # pedido de correção do revisor
    # Portão: quem depende desta tarefa só roda depois de um humano aprovar o resultado.
    gate: Mapped[bool] = mapped_column(Boolean, default=False)
    # Tipo do portão: "" = comum (quadro/imagem, entra no "aprovar todos"); "texto" = leitura
    # obrigatória (ex.: roteiro): nunca é aprovado em lote, só um a um.
    gate_tipo: Mapped[str] = mapped_column(String, default="")
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    # Conferência (SPEC-004): esta etapa dá nota à etapa `confere` e manda refazê-la até
    # `max_tentativas` vezes antes de parar para o fundador.
    confere: Mapped[str | None] = mapped_column(String, nullable=True)
    max_tentativas: Mapped[int] = mapped_column(Integer, default=3)
    # Na etapa conferida: vereditos recebidos desde o último pedido de correção humano.
    rodadas_auto: Mapped[int] = mapped_column(Integer, default=0)
    # Tentativa escolhida pelo fundador ("aprovar a melhor"); vale mais que a última.
    escolhida: Mapped[str | None] = mapped_column(String, nullable=True)

    job: Mapped[Job] = relationship(back_populates="tasks")
    shot: Mapped[Shot | None] = relationship()
    attempts: Mapped[list[Attempt]] = relationship(back_populates="task", order_by="Attempt.number")

    @property
    def last_attempt(self) -> Attempt | None:
        return self.attempts[-1] if self.attempts else None

    @property
    def last_good_attempt(self) -> Attempt | None:
        """A tentativa que vale: a escolhida pelo fundador, se houver; senão a última pronta."""
        if self.escolhida:
            for attempt in self.attempts:
                if attempt.id == self.escolhida and attempt.status == Status.DONE:
                    return attempt
        for attempt in reversed(self.attempts):
            if attempt.status == Status.DONE:
                return attempt
        return None


class Attempt(Base):
    __tablename__ = "attempts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("att"))
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    job_version: Mapped[int] = mapped_column(Integer, default=0)
    provider: Mapped[str] = mapped_column(String)
    model: Mapped[str] = mapped_column(String, default="")
    model_version: Mapped[str] = mapped_column(String, default="")
    evidence: Mapped[str] = mapped_column(String, default=Evidence.NONE)
    status: Mapped[str] = mapped_column(String, default=Status.RUNNING)
    started_at: Mapped[datetime] = mapped_column(default=now)
    finished_at: Mapped[datetime | None] = mapped_column(nullable=True)
    duration_s: Mapped[float] = mapped_column(Float, default=0.0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    cost_basis: Mapped[dict[str, Any]] = mapped_column(default=dict)  # como o custo foi calculado
    outputs: Mapped[dict[str, Any]] = mapped_column(default=dict)  # nome -> artifact_id
    error: Mapped[str] = mapped_column(Text, default="")
    # Nota do conferente sobre esta tentativa (na conferência e na etapa conferida).
    veredito: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    task: Mapped[Task] = relationship(back_populates="attempts")


class Perfil(Base):
    """Perfil/canal de outra pessoa que o projeto acompanha (SPEC-010). Só métricas públicas."""

    __tablename__ = "perfis"
    __table_args__ = (UniqueConstraint("project_id", "endereco"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("pfl"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    endereco: Mapped[str] = mapped_column(String)
    plataforma: Mapped[str] = mapped_column(String)  # youtube, tiktok, instagram, outro
    nome: Mapped[str] = mapped_column(String, default="")
    seguidores: Mapped[int | None] = mapped_column(Integer, nullable=True)  # nulo = não informado
    situacao: Mapped[str] = mapped_column(String, default="novo")  # novo|coletando|pronto|erro
    criado_em: Mapped[datetime] = mapped_column(default=now)
    ultima_coleta_em: Mapped[datetime | None] = mapped_column(nullable=True)
    ultimo_erro: Mapped[str] = mapped_column(Text, default="")
    # Quem fez a última coleta (provedor, modelo do catálogo, segundos, vídeos).
    meta: Mapped[dict[str, Any]] = mapped_column(default=dict)


class VideoMinerado(Base):
    """Vídeo de terceiros visto numa coleta. Métrica nula = "não informado", nunca zero."""

    __tablename__ = "videos_minerados"
    __table_args__ = (UniqueConstraint("project_id", "plataforma", "id_externo"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("vmn"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    perfil_id: Mapped[str | None] = mapped_column(
        ForeignKey("perfis.id"), nullable=True, index=True
    )  # nulo = vídeo avulso
    plataforma: Mapped[str] = mapped_column(String)
    id_externo: Mapped[str] = mapped_column(String)
    endereco: Mapped[str] = mapped_column(String)
    titulo: Mapped[str] = mapped_column(String, default="")
    autor: Mapped[str] = mapped_column(String, default="")
    duracao: Mapped[float | None] = mapped_column(Float, nullable=True)
    publicado_em: Mapped[datetime | None] = mapped_column(nullable=True)
    visualizacoes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    curtidas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comentarios: Mapped[int | None] = mapped_column(Integer, nullable=True)
    coletado_em: Mapped[datetime] = mapped_column(default=now)
    pontuacao: Mapped[float | None] = mapped_column(Float, nullable=True)  # vezes a mediana
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)


class Referencia(Base):
    """Imagem de referência do projeto: roupa, cenário, objeto ou produto para o vídeo novo."""

    __tablename__ = "referencias"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("ref"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    tipo: Mapped[str] = mapped_column(String)  # roupa, cenario, objeto, produto, outro
    nome: Mapped[str] = mapped_column(String, default="")
    artifact_id: Mapped[str] = mapped_column(ForeignKey("artifacts.id"))
    criado_em: Mapped[datetime] = mapped_column(default=now)

    artifact: Mapped[Artifact] = relationship()


class PadroesProjeto(Base):
    """Uma versão dos padrões do projeto (SPEC-016). Nunca alterada nem apagada: salvar
    cria a versão seguinte. A versão em vigor fica em `Project.settings["padroes_versao"]`."""

    __tablename__ = "padroes_projeto"
    __table_args__ = (UniqueConstraint("project_id", "versao"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("pdr"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    versao: Mapped[int] = mapped_column(Integer)
    valores: Mapped[dict[str, Any]] = mapped_column(default=dict)  # só os campos definidos
    nota: Mapped[str] = mapped_column(Text, default="")
    criado_em: Mapped[datetime] = mapped_column(default=now)


# ---------------------------------------------------------------- sessão

_engine: Engine | None = None
_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    global _engine, _factory
    if _engine is None:
        url = get_settings().db_url
        # timeout: quanto uma escrita espera a outra terminar antes de "database is locked".
        sqlite = url.startswith("sqlite")
        connect_args = {"check_same_thread": False, "timeout": 30} if sqlite else {}
        _engine = create_engine(url, connect_args=connect_args)
        if sqlite:
            with _engine.connect() as conn:
                conn.exec_driver_sql("PRAGMA journal_mode=WAL")
        _registrar_tabelas_da_maquina()
        Base.metadata.create_all(_engine)
        _add_missing_columns(_engine)
        _factory = sessionmaker(_engine, expire_on_commit=False)
    return _engine


# Colunas criadas depois da primeira versão do banco: (tabela, coluna, definição SQL).
# `create_all` não altera tabela que já existe, então elas são acrescentadas aqui.
_NEW_COLUMNS = [
    ("jobs", "error", "TEXT NOT NULL DEFAULT ''"),
    ("sources", "meta", "JSON NOT NULL DEFAULT '{}'"),
    ("tasks", "confere", "VARCHAR"),
    ("tasks", "max_tentativas", "INTEGER NOT NULL DEFAULT 3"),
    ("tasks", "rodadas_auto", "INTEGER NOT NULL DEFAULT 0"),
    ("tasks", "escolhida", "VARCHAR"),
    ("tasks", "gate_tipo", "VARCHAR NOT NULL DEFAULT ''"),
    ("attempts", "veredito", "JSON"),
    ("jobs", "padroes", "JSON NOT NULL DEFAULT '{}'"),
    ("jobs", "parada", "JSON"),
    # SPEC-020, segunda fase (tabelas da máquina criadas na primeira fase).
    ("campanhas", "estrategia", "JSON"),
    ("lotes_producao", "teto_usd", "FLOAT"),
    ("lotes_producao", "alteracoes_teto", "JSON"),
]


def _registrar_tabelas_da_maquina() -> None:
    """Tabelas da estrutura da máquina (SPEC-020) moram nos módulos delas. Importá-los aqui
    garante que `create_all` as crie mesmo quando ninguém mais importou esses módulos."""
    from fabrica import campanhas, contas, ofertas  # noqa: F401
    from fabrica.integracoes import modelos  # noqa: F401 (redes ligadas ao painel)
    from fabrica.inteligencia import modelos as _intel  # noqa: F401 (inteligência de mercado)


def _add_missing_columns(engine: Engine) -> None:
    if engine.dialect.name != "sqlite":
        return
    with engine.begin() as conn:
        for table, column, ddl in _NEW_COLUMNS:
            existing = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
            if existing and column not in existing:
                conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def reset_engine() -> None:
    """Usado nos testes para apontar para outro banco."""
    global _engine, _factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _factory = None


@contextmanager
def session_scope() -> Iterator[Session]:
    get_engine()
    assert _factory is not None
    session = _factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

"""Tabelas da inteligência de mercado (aditivas: nenhuma tabela antiga muda).

- `Descoberta`: um produto, uma busca em alta ou um vídeo visto numa fonte pública. Uma linha
  por (fonte, país, tipo, id externo), atualizada a cada varredura.
- `FotoDiaria`: os números daquela descoberta num dia. Uma por dia (a última do dia vale).
  Número nulo = "a fonte não informou", nunca zero.
- `PerfilVigiado`: perfil de outra pessoa que a varredura acompanha todo dia (além dos perfis
  que os projetos já acompanham na Mineração).
- `Varredura`: o registro de cada passada (o que cada fonte respondeu, quanto tempo levou).
- `SugestaoMercado`: as sugestões de nicho e de projeto escritas a partir dos sinais.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from fabrica import db as _db
from fabrica.db import Base, new_id, now

TIPOS = ("produto", "busca", "video", "anuncio", "hashtag", "criador")
ESTADOS = ("nova", "quero_modelar", "nao_interessa")


class Descoberta(Base):
    __tablename__ = "int_descobertas"
    __table_args__ = (UniqueConstraint("fonte", "pais", "tipo", "id_externo"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("dsc"))
    tipo: Mapped[str] = mapped_column(String, index=True)  # produto|busca|video|anuncio|hashtag
    fonte: Mapped[str] = mapped_column(String, index=True)  # id da fonte (ex.: amazon-br)
    pais: Mapped[str] = mapped_column(String, index=True)  # BR, US
    nicho: Mapped[str] = mapped_column(String, default="", index=True)  # nosso rótulo
    categoria: Mapped[str] = mapped_column(String, default="")  # rótulo da própria fonte
    id_externo: Mapped[str] = mapped_column(String)
    titulo: Mapped[str] = mapped_column(Text, default="")
    autor: Mapped[str] = mapped_column(String, default="")  # perfil/canal/loja, se houver
    link: Mapped[str] = mapped_column(Text, default="")
    miniatura_url: Mapped[str] = mapped_column(Text, default="")
    miniatura_arquivo: Mapped[str] = mapped_column(Text, default="")  # dentro de dados/
    publicado_em: Mapped[datetime | None] = mapped_column(nullable=True)
    primeira_vez_em: Mapped[datetime] = mapped_column(default=now)
    ultima_vez_em: Mapped[datetime] = mapped_column(default=now)
    estado: Mapped[str] = mapped_column(String, default="nova", index=True)
    projeto_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"), nullable=True)
    marcado_em: Mapped[datetime | None] = mapped_column(nullable=True)
    # Ligação com o que já existe: vídeo minerado (vmn_) ou fonte (src_) criada ao modelar.
    ligado_a: Mapped[dict[str, Any]] = mapped_column(default=dict)
    meta: Mapped[dict[str, Any]] = mapped_column(default=dict)


class FotoDiaria(Base):
    __tablename__ = "int_fotos_diarias"
    __table_args__ = (UniqueConstraint("descoberta_id", "dia"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("fto"))
    descoberta_id: Mapped[str] = mapped_column(ForeignKey("int_descobertas.id"), index=True)
    dia: Mapped[str] = mapped_column(String, index=True)  # AAAA-MM-DD (UTC)
    coletado_em: Mapped[datetime] = mapped_column(default=now)
    varredura_id: Mapped[str] = mapped_column(String, default="")
    posicao: Mapped[int | None] = mapped_column(Integer, nullable=True)  # no ranking da fonte
    visualizacoes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    curtidas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comentarios: Mapped[int | None] = mapped_column(Integer, nullable=True)
    compartilhamentos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dias_no_ar: Mapped[float | None] = mapped_column(Float, nullable=True)
    vendas_estimadas: Mapped[float | None] = mapped_column(Float, nullable=True)
    avaliacoes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    nota: Mapped[float | None] = mapped_column(Float, nullable=True)
    preco: Mapped[float | None] = mapped_column(Float, nullable=True)
    moeda: Mapped[str] = mapped_column(String, default="")
    # Número próprio da fonte (ex.: tráfego aproximado do Google Trends), com o rótulo dele.
    valor: Mapped[float | None] = mapped_column(Float, nullable=True)
    valor_rotulo: Mapped[str] = mapped_column(String, default="")
    # "publicado pela fonte" | "estimado pela fonte" | "calculado aqui"
    evidencia: Mapped[str] = mapped_column(String, default="publicado pela fonte")
    extra: Mapped[dict[str, Any]] = mapped_column(default=dict)


class PerfilVigiado(Base):
    __tablename__ = "int_perfis_vigiados"
    __table_args__ = (UniqueConstraint("endereco"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("pvg"))
    endereco: Mapped[str] = mapped_column(String)
    plataforma: Mapped[str] = mapped_column(String)
    pais: Mapped[str] = mapped_column(String, default="BR")
    nicho: Mapped[str] = mapped_column(String, default="")
    motivo: Mapped[str] = mapped_column(Text, default="")  # por que acompanhar (e a fonte)
    ativo: Mapped[bool] = mapped_column(default=True)
    criado_em: Mapped[datetime] = mapped_column(default=now)
    ultimo_erro: Mapped[str] = mapped_column(Text, default="")
    # De onde veio a indicação (ex.: "Cruvalytics top 10 BR", "marca d'água de vídeo do dono").
    origem: Mapped[str] = mapped_column(Text, default="")
    # Só conta como confirmado quando o yt-dlp listou vídeos dele de verdade.
    confirmado_em: Mapped[datetime | None] = mapped_column(nullable=True)
    ultima_coleta_em: Mapped[datetime | None] = mapped_column(nullable=True)
    falhas_seguidas: Mapped[int] = mapped_column(Integer, default=0)
    # O dono deixou de seguir: some da lista e a varredura não lê mais (o histórico fica).
    removido_em: Mapped[datetime | None] = mapped_column(nullable=True)


# Colunas acrescentadas depois que a tabela já existia (o banco do dono já tem a tabela de
# 11/12): entram pela mesma lista de colunas novas do `fabrica.db`, sem mexer no arquivo dele.
_COLUNAS_NOVAS = [
    ("int_perfis_vigiados", "origem", "TEXT NOT NULL DEFAULT ''"),
    ("int_perfis_vigiados", "confirmado_em", "DATETIME"),
    ("int_perfis_vigiados", "ultima_coleta_em", "DATETIME"),
    ("int_perfis_vigiados", "falhas_seguidas", "INTEGER NOT NULL DEFAULT 0"),
    ("int_perfis_vigiados", "removido_em", "DATETIME"),
]
for _coluna in _COLUNAS_NOVAS:
    if _coluna not in _db._NEW_COLUMNS:
        _db._NEW_COLUMNS.append(_coluna)


class Varredura(Base):
    __tablename__ = "int_varreduras"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("var"))
    iniciada_em: Mapped[datetime] = mapped_column(default=now)
    terminada_em: Mapped[datetime | None] = mapped_column(nullable=True)
    situacao: Mapped[str] = mapped_column(String, default="rodando")  # rodando|pronta|erro
    origem: Mapped[str] = mapped_column(String, default="manual")  # manual|agendada
    # fonte -> {situacao, itens, segundos, erro, pedidos}
    resultado: Mapped[dict[str, Any]] = mapped_column(default=dict)


class SugestaoMercado(Base):
    __tablename__ = "int_sugestoes"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("sgm"))
    criada_em: Mapped[datetime] = mapped_column(default=now)
    provedor: Mapped[str] = mapped_column(String)
    modelo: Mapped[str] = mapped_column(String, default="")
    evidencia: Mapped[str] = mapped_column(String)  # montagem | generativo | simulado
    custo_usd: Mapped[float] = mapped_column(Float, default=0.0)
    base_custo: Mapped[dict[str, Any]] = mapped_column(default=dict)
    conteudo: Mapped[dict[str, Any]] = mapped_column(default=dict)  # {"sugestoes": [...]}
    sinais: Mapped[dict[str, Any]] = mapped_column(default=dict)  # o que foi lido

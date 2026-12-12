"""Tabelas novas (aditivas) das integrações com as redes.

- ``integracoes_conta``: qual porta atende cada conta, ligada ou não, última sincronização.
  Sem segredo nenhum (tokens ficam em ``dados/segredos``).
- ``publicacoes``: "este vídeo foi postado na conta Y, link Z". Liga o número de volta ao
  trabalho (vídeo), lote, campanha, oferta e formato. Vídeos da conta que a fábrica não fez
  também entram (origem ``descoberta``): contam para a mediana da conta.
- ``medidas_publicacao``: série no tempo (uma linha por leitura).
- ``vendas_afiliado``: vendas e comissões importadas (arquivo da plataforma ou API).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from fabrica import db as _db
from fabrica.db import Base, new_id, now

PORTAS = ("publica", "youtube", "uploadpost", "manual")
ORIGENS = ("painel", "manual", "descoberta")
ESTADOS_PUBLICACAO = (
    "aguardando_aprovacao",  # pedida pelo painel, falta o dono aprovar
    "aprovada",  # aprovada, ainda não enviada
    "enviando",  # a fábrica está mandando agora: nunca é reenviada sozinha
    "incerta",  # a conexão caiu no meio do envio: o dono confere na rede antes de reenviar
    "enviada",  # o serviço recebeu e está processando
    "agendada",  # vai ao ar no horário marcado
    "manual",  # vai pela pasta pronta: o dono posta e cola o link
    "publicada",  # no ar, com link
    "falhou",
    "cancelada",
)


class IntegracaoConta(Base):
    __tablename__ = "integracoes_conta"

    conta_id: Mapped[str] = mapped_column(ForeignKey("contas.id"), primary_key=True)
    porta: Mapped[str] = mapped_column(String, default="publica")
    ligada: Mapped[bool] = mapped_column(Boolean, default=True)
    # Só o que não é segredo: perfil no agregador, id da Página do Facebook, endereço do perfil.
    config: Mapped[dict[str, Any]] = mapped_column(default=dict)
    estado: Mapped[str] = mapped_column(String, default="")
    mensagem: Mapped[str] = mapped_column(Text, default="")
    ultima_sincronizacao: Mapped[datetime | None] = mapped_column(nullable=True)
    ultimo_erro: Mapped[str] = mapped_column(Text, default="")
    atualizado_em: Mapped[datetime] = mapped_column(default=now)


class Publicacao(Base):
    __tablename__ = "publicacoes"
    __table_args__ = (UniqueConstraint("conta_id", "id_externo"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("pub"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    conta_id: Mapped[str] = mapped_column(ForeignKey("contas.id"), index=True)
    rede: Mapped[str] = mapped_column(String)
    # Nulo até a rede dar o id (pedido ainda não publicado). Único por conta quando existe.
    id_externo: Mapped[str | None] = mapped_column(String, nullable=True)
    endereco: Mapped[str] = mapped_column(String, default="")
    titulo: Mapped[str] = mapped_column(Text, default="")
    legenda: Mapped[str] = mapped_column(Text, default="")
    hashtags: Mapped[list[str]] = mapped_column(default=list)
    link: Mapped[str] = mapped_column(String, default="")
    selo_ia: Mapped[bool] = mapped_column(Boolean, default=True)
    # Por que o selo "feito com IA" está ligado ou desligado (o painel mostra ao dono).
    selo_ia_motivo: Mapped[str] = mapped_column(Text, default="")
    publicidade: Mapped[bool] = mapped_column(Boolean, default=True)
    rascunho: Mapped[bool] = mapped_column(Boolean, default=False)
    # Ligação com a fábrica (todas opcionais: vídeo "descoberto" não tem).
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id"), nullable=True, index=True)
    lote_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    campanha_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    oferta_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    formato: Mapped[str | None] = mapped_column(String, nullable=True)
    origem: Mapped[str] = mapped_column(String, default="manual")
    estado: Mapped[str] = mapped_column(String, default="publicada")
    horario: Mapped[datetime | None] = mapped_column(nullable=True)  # pedido de agendamento
    aprovado_por: Mapped[str] = mapped_column(String, default="")
    aprovado_em: Mapped[datetime | None] = mapped_column(nullable=True)
    id_pedido: Mapped[str] = mapped_column(String, default="")  # id no serviço de postagem
    enviando_desde: Mapped[datetime | None] = mapped_column(nullable=True)
    publicado_em: Mapped[datetime | None] = mapped_column(nullable=True)
    erro: Mapped[str] = mapped_column(Text, default="")
    criado_em: Mapped[datetime] = mapped_column(default=now)


class MedidaPublicacao(Base):
    __tablename__ = "medidas_publicacao"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("mdp"))
    publicacao_id: Mapped[str] = mapped_column(ForeignKey("publicacoes.id"), index=True)
    medido_em: Mapped[datetime] = mapped_column(default=now, index=True)
    visualizacoes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    curtidas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comentarios: Mapped[int | None] = mapped_column(Integer, nullable=True)
    compartilhamentos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salvos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fonte: Mapped[str] = mapped_column(String, default="publica")  # porta que leu, ou "digitado"
    extra: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class VendaAfiliado(Base):
    __tablename__ = "vendas_afiliado"
    __table_args__ = (UniqueConstraint("project_id", "plataforma", "chave"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("vnd"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    plataforma: Mapped[str] = mapped_column(String)  # shopee, tiktok_shop, mercado_livre, outra
    chave: Mapped[str] = mapped_column(String)  # pedido+item: evita contar duas vezes
    pedido: Mapped[str] = mapped_column(String, default="")
    data: Mapped[datetime | None] = mapped_column(nullable=True)
    produto: Mapped[str] = mapped_column(Text, default="")
    valor_brl: Mapped[float | None] = mapped_column(Float, nullable=True)
    comissao_brl: Mapped[float | None] = mapped_column(Float, nullable=True)
    # A coluna do arquivo era de comissão ESTIMADA (não é dinheiro confirmado).
    comissao_estimada: Mapped[bool] = mapped_column(Boolean, default=False)
    situacao: Mapped[str] = mapped_column(String, default="")  # como a plataforma escreveu
    sub_id: Mapped[str] = mapped_column(String, default="")  # rastreio (ex.: id do vídeo)
    conteudo: Mapped[str] = mapped_column(String, default="")  # id/link do vídeo, se o arquivo traz
    publicacao_id: Mapped[str | None] = mapped_column(ForeignKey("publicacoes.id"),
                                                      nullable=True, index=True)  # fmt: skip
    oferta_id: Mapped[str | None] = mapped_column(String, nullable=True)
    origem: Mapped[str] = mapped_column(String, default="arquivo")  # arquivo | api
    arquivo: Mapped[str] = mapped_column(String, default="")
    importado_em: Mapped[datetime] = mapped_column(default=now)


# Colunas acrescentadas depois que as tabelas já existiam (banco do dono): entram pela lista
# de colunas novas do `fabrica.db`, sem mexer no arquivo dele.
_COLUNAS_NOVAS = [
    ("publicacoes", "selo_ia_motivo", "TEXT NOT NULL DEFAULT ''"),
    ("publicacoes", "enviando_desde", "DATETIME"),
    ("vendas_afiliado", "comissao_estimada", "BOOLEAN NOT NULL DEFAULT 0"),
]
for _coluna in _COLUNAS_NOVAS:
    if _coluna not in _db._NEW_COLUMNS:
        _db._NEW_COLUMNS.append(_coluna)

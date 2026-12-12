"""Contas do projeto nas redes (SPEC-020). SÓ CADASTRO.

Limite do projeto (plano 7.2): a fábrica não guarda senha nem token, não faz login, não cria
conta por robô e não disfarça aparelho ou rede. A conta é criada à mão pelo dono; aqui fica
só o que a máquina precisa saber para planejar: rede, arroba, idioma, país, limite por dia
e saúde.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from fabrica.db import Base, Project, new_id, now
from fabrica.services import ServiceError

# Acrescentar rede é só pôr o nome aqui (ordem = ordem no formulário); nunca renomear.
REDES = ("tiktok", "instagram", "facebook", "youtube", "kwai", "shopee", "mercadolivre",
         "pinterest", "x", "threads", "outra")  # fmt: skip
SAUDE = ("ok", "atencao", "parada")
LIMITE_PADRAO = 2  # conta nova: 1 a 2 por dia (plano 7.3)
LIMITE_SEM_AVISO = 3
LIMITE_MAXIMO = 15  # TikTok: "cerca de 15 por dia" (SPEC-011); nunca acima disso
# Nada que pareça credencial entra no cadastro.
_PROIBIDOS = ("senha", "password", "token", "cookie", "login", "segredo", "secret",
              "chave", "api_key", "sessao")  # fmt: skip
CAMPOS = ("rede", "arroba", "titular", "idioma", "pais", "limite_dia", "saude", "observacao")


class Conta(Base):
    __tablename__ = "contas"
    __table_args__ = (UniqueConstraint("project_id", "rede", "arroba"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("cta"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    rede: Mapped[str] = mapped_column(String)
    arroba: Mapped[str] = mapped_column(String)
    titular: Mapped[str] = mapped_column(String, default="")
    idioma: Mapped[str] = mapped_column(String, default="pt-BR")
    pais: Mapped[str] = mapped_column(String, default="BR")
    limite_dia: Mapped[int] = mapped_column(Integer, default=LIMITE_PADRAO)
    saude: Mapped[str] = mapped_column(String, default="ok")
    observacao: Mapped[str] = mapped_column(Text, default="")
    criado_em: Mapped[datetime] = mapped_column(default=now)
    atualizado_em: Mapped[datetime] = mapped_column(default=now)


def _recusar_credenciais(dados: dict[str, Any]) -> None:
    suspeitos = [k for k in dados if any(p in k.lower() for p in _PROIBIDOS)]
    if suspeitos:
        raise ServiceError(
            "a fábrica não guarda senha, token nem login de rede social (limite do projeto): "
            f"tire {', '.join(sorted(suspeitos))} do cadastro. A conta é criada e acessada só "
            "por você, no aplicativo da rede."
        )


def _texto(valor: Any, campo: str, maximo: int = 200) -> str:
    if valor is None:
        return ""
    if not isinstance(valor, str):
        raise ServiceError(f"{campo}: use um texto")
    return valor.strip()[:maximo]


def _aplicar(conta: Conta, dados: dict[str, Any]) -> None:
    if "rede" in dados:
        rede = str(dados["rede"] or "").strip().lower()
        if rede not in REDES:
            raise ServiceError(f"rede inválida '{rede}' (use: {', '.join(REDES)})")
        conta.rede = rede
    if "arroba" in dados:
        arroba = _texto(dados["arroba"], "arroba", 120).replace(" ", "")
        if len(arroba.lstrip("@")) < 2:
            raise ServiceError("informe o @ da conta (pelo menos 2 letras)")
        conta.arroba = arroba if arroba.startswith("@") else f"@{arroba}"
    if "titular" in dados:
        conta.titular = _texto(dados["titular"], "titular")
    if "idioma" in dados:
        conta.idioma = _texto(dados["idioma"], "idioma", 20) or "pt-BR"
    if "pais" in dados:
        conta.pais = (_texto(dados["pais"], "país", 10) or "BR").upper()
    if "limite_dia" in dados:
        valor = dados["limite_dia"]
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ServiceError("limite de postagens por dia: use um número inteiro")
        if not 1 <= valor <= LIMITE_MAXIMO:
            raise ServiceError(f"limite de postagens por dia: de 1 a {LIMITE_MAXIMO}")
        conta.limite_dia = valor
    if "saude" in dados:
        saude = str(dados["saude"] or "").strip().lower()
        if saude not in SAUDE:
            raise ServiceError(f"saúde inválida '{saude}' (use: {', '.join(SAUDE)})")
        conta.saude = saude
    if "observacao" in dados:
        conta.observacao = _texto(dados["observacao"], "observação", 2000)


def _conferir_repetida(session: Session, conta: Conta) -> None:
    outra = session.scalar(
        select(Conta.id).where(
            Conta.project_id == conta.project_id,
            Conta.rede == conta.rede,
            Conta.arroba == conta.arroba,
            Conta.id != conta.id,
        )
    )
    if outra:
        raise ServiceError(f"a conta {conta.arroba} no {conta.rede} já está cadastrada neste "
                           "projeto")  # fmt: skip


def criar(session: Session, project: Project, dados: dict[str, Any]) -> Conta:
    _recusar_credenciais(dados)
    for obrigatorio in ("rede", "arroba"):
        if not dados.get(obrigatorio):
            raise ServiceError(f"falta o campo '{obrigatorio}' da conta")
    desconhecidos = sorted(set(dados) - set(CAMPOS))
    if desconhecidos:
        raise ServiceError(f"campos que a conta não tem: {', '.join(desconhecidos)}")
    conta = Conta(project_id=project.id, rede="", arroba="", limite_dia=LIMITE_PADRAO,
                  saude="ok", idioma=project.language or "pt-BR", pais="BR")  # fmt: skip
    _aplicar(conta, dados)
    conta.id = new_id("cta")
    _conferir_repetida(session, conta)
    session.add(conta)
    session.flush()
    return conta


def obter(session: Session, conta_id: str) -> Conta:
    conta = session.get(Conta, conta_id)
    if conta is None:
        raise ServiceError(f"conta '{conta_id}' não existe")
    return conta


def listar(session: Session, project: Project) -> list[Conta]:
    return list(
        session.scalars(
            select(Conta).where(Conta.project_id == project.id).order_by(Conta.rede, Conta.arroba)
        )
    )


def atualizar(session: Session, conta_id: str, dados: dict[str, Any]) -> Conta:
    _recusar_credenciais(dados)
    conta = obter(session, conta_id)
    desconhecidos = sorted(set(dados) - set(CAMPOS))
    if desconhecidos:
        raise ServiceError(f"campos que a conta não tem: {', '.join(desconhecidos)}")
    _aplicar(conta, dados)
    _conferir_repetida(session, conta)
    conta.atualizado_em = now()
    session.flush()
    return conta


class ContaEmUso(ServiceError):
    """A conta está numa campanha: tire-a da campanha antes de apagar (409)."""


def remover(session: Session, conta_id: str) -> None:
    from fabrica.campanhas import Campanha

    conta = obter(session, conta_id)
    do_projeto = select(Campanha).where(Campanha.project_id == conta.project_id)
    for campanha in session.scalars(do_projeto):
        if conta.id in (campanha.contas or []):
            raise ContaEmUso(
                f"a conta {conta.arroba} está na campanha '{campanha.nome}': tire-a da campanha "
                "antes de apagar (ou marque a saúde como 'parada')"
            )
    session.delete(conta)


def avisos(conta: Conta) -> list[str]:
    saida = []
    if conta.limite_dia > LIMITE_SEM_AVISO:
        saida.append(f"{conta.limite_dia} por dia é muito para conta nova: o plano recomenda 1 a 2 "
                     "(no máximo 3) até 30 dias sem nenhum aviso da rede")  # fmt: skip
    if conta.saude == "atencao":
        saida.append("conta em atenção: poste menos e sem variações quase iguais")
    if conta.saude == "parada":
        saida.append("conta parada: a pasta pronta não gera arquivo para ela")
    return saida

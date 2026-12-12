"""Serviço das redes ligadas ao painel: situação, sincronização, publicações e números.

Quem chama: ``fabrica/api_integracoes.py`` (painel) e ``fabrica redes ...`` (linha de comando).
O ``transporte`` (HTTP) e o ``leitor`` (leitura pública) podem ser trocados por dublês: é
assim que os testes rodam sem internet e sem nunca publicar de verdade.
"""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from fabrica import artifacts, engine
from fabrica.config import get_settings
from fabrica.contas import Conta
from fabrica.db import Artifact, Evidence, Job, Project, Status, now, session_scope
from fabrica.integracoes import metricas, segredos
from fabrica.integracoes.base import (
    COM_ERRO,
    DESLIGADA,
    Integracao,
    IntegracaoErro,
    NaoSuportado,
    PedidoPublicacao,
    Situacao,
    Transporte,
    VideoLido,
)
from fabrica.integracoes.modelos import (
    PORTAS,
    IntegracaoConta,
    MedidaPublicacao,
    Publicacao,
    VendaAfiliado,
)
from fabrica.integracoes.publica import LeitorPublico, rede_do_endereco
from fabrica.services import ServiceError

ATIVAS = ("enviada", "agendada", "publicada")  # contam no limite por dia
_CONFIG_PERMITIDA = ("perfil", "facebook_page_id", "endereco_perfil")
_PROIBIDOS = ("senha", "password", "token", "cookie", "login", "secret", "segredo", "chave",
              "api_key")  # fmt: skip

# Qual porta cada rede pode usar (a primeira é a recomendada quando o dono liga a postagem).
PORTAS_POR_REDE: dict[str, tuple[str, ...]] = {
    "tiktok": ("uploadpost", "publica", "manual"),
    "instagram": ("uploadpost", "publica", "manual"),
    "facebook": ("uploadpost", "publica", "manual"),
    "youtube": ("youtube", "uploadpost", "publica", "manual"),
    "pinterest": ("uploadpost", "manual"),
    "threads": ("uploadpost", "manual"),
    "x": ("uploadpost", "manual"),
    "kwai": ("manual", "publica"),
    "shopee": ("manual",),
    "outra": ("manual",),
}

LeitorFabrica = Callable[[Conta, dict[str, Any]], Any]


class EstadoInvalido(ServiceError):
    """A ação não vale no estado atual (409)."""


def _leitor_padrao(conta: Conta, config: dict[str, Any]) -> LeitorPublico:
    return LeitorPublico(conta.rede, conta.arroba, config.get("endereco_perfil"))


# Os testes trocam isto por um leitor falso (sem internet).
fabricar_leitor: LeitorFabrica = _leitor_padrao


class _Manual(LeitorPublico):
    """Porta ``manual``: pasta pronta; números pela leitura pública (quando a rede deixa)."""

    porta = "manual"

    def situacao(self) -> Situacao:
        base = super().situacao()
        base.porta = "manual"
        base.mensagem = ("Postagem pela pasta pronta: você posta no aplicativo e cola o link "
                         "aqui. " + base.mensagem.split(". ", 1)[-1])  # fmt: skip
        return base


# ---------------------------------------------------------------- integração por conta


def obter_conta(session: Session, conta_id: str) -> Conta:
    conta = session.get(Conta, conta_id)
    if conta is None:
        raise ServiceError(f"conta '{conta_id}' não existe")
    return conta


def integracao_de(session: Session, conta: Conta) -> IntegracaoConta:
    registro = session.get(IntegracaoConta, conta.id)
    if registro is None:
        registro = IntegracaoConta(conta_id=conta.id, porta="publica", ligada=True, config={})
        if conta.rede not in ("youtube", "tiktok", "instagram", "facebook"):
            registro.porta = "manual"
        session.add(registro)
        session.flush()
    return registro


def configurar(session: Session, conta_id: str, dados: dict[str, Any]) -> IntegracaoConta:
    conta = obter_conta(session, conta_id)
    suspeitos = [k for k in [*dados, *(dados.get("config") or {})]
                 if any(p in str(k).lower() for p in _PROIBIDOS)]  # fmt: skip
    if suspeitos:
        raise ServiceError("a fábrica não guarda senha nem token no banco: a autorização é "
                           "feita pelo botão 'Conectar' (tire " + ", ".join(suspeitos) + ")")
    extras = sorted(set(dados) - {"porta", "ligada", "config"})
    if extras:
        raise ServiceError(f"campos que a integração não tem: {', '.join(extras)}")
    registro = integracao_de(session, conta)
    if "porta" in dados:
        porta = str(dados["porta"] or "")
        if porta not in PORTAS:
            raise ServiceError(f"porta inválida '{porta}' (use: {', '.join(PORTAS)})")
        if porta not in PORTAS_POR_REDE.get(conta.rede, ("manual",)):
            raise ServiceError(f"a porta '{porta}' não atende o {conta.rede}; opções: "
                               f"{', '.join(PORTAS_POR_REDE.get(conta.rede, ('manual',)))}")
        registro.porta = porta
    if "ligada" in dados:
        if not isinstance(dados["ligada"], bool):
            raise ServiceError("ligada: use true ou false")
        registro.ligada = dados["ligada"]
    if "config" in dados:
        config = dados["config"] or {}
        if not isinstance(config, dict):
            raise ServiceError("config: mande {campo: valor}")
        desconhecidos = sorted(set(config) - set(_CONFIG_PERMITIDA))
        if desconhecidos:
            raise ServiceError(f"config não aceita {', '.join(desconhecidos)} (use: "
                               f"{', '.join(_CONFIG_PERMITIDA)})")  # fmt: skip
        registro.config = {**(registro.config or {}),
                           **{k: str(v).strip() for k, v in config.items() if v}}  # fmt: skip
    registro.atualizado_em = now()
    session.flush()
    return registro


def porta_da_conta(session: Session, conta: Conta, *, transporte: Transporte | None = None
                   ) -> Integracao:  # fmt: skip
    registro = integracao_de(session, conta)
    config = registro.config or {}
    if registro.porta == "uploadpost":
        from fabrica.integracoes.uploadpost import UploadPost

        projeto = session.get(Project, conta.project_id)
        perfil = config.get("perfil") or (projeto.slug if projeto else conta.project_id)
        return UploadPost(conta.rede, perfil, facebook_page_id=config.get("facebook_page_id"),
                          transporte=transporte)  # fmt: skip
    if registro.porta == "youtube":
        from fabrica.integracoes.youtube import YouTubeOficial

        return YouTubeOficial(conta.id, conta.arroba, transporte=transporte)
    if registro.porta == "manual":
        leitor = fabricar_leitor(conta, config)
        if isinstance(leitor, LeitorPublico) and not isinstance(leitor, _Manual):
            manual = _Manual(conta.rede, conta.arroba, config.get("endereco_perfil"))
            return manual
        return leitor
    return fabricar_leitor(conta, config)


def situacao(session: Session, conta: Conta, *, transporte: Transporte | None = None,
             consultar: bool = True) -> dict[str, Any]:  # fmt: skip
    registro = integracao_de(session, conta)
    if not registro.ligada:
        sit = Situacao(DESLIGADA, registro.porta, "Integração desligada para esta conta: nada é "
                       "lido nem publicado. Ligue quando quiser.")  # fmt: skip
    elif not consultar and registro.estado:
        sit = Situacao(registro.estado, registro.porta, registro.mensagem,
                       pode_ler=registro.estado in ("ligada", "so_leitura"),
                       pode_publicar=registro.estado == "ligada")  # fmt: skip
    else:
        try:
            sit = porta_da_conta(session, conta, transporte=transporte).situacao()
        except IntegracaoErro as exc:
            sit = Situacao(COM_ERRO, registro.porta, segredos.limpar_texto(str(exc)))
        registro.estado, registro.mensagem = sit.estado, sit.mensagem
    hoje = publicacoes_do_dia(session, conta, now())
    dados = sit.dict() | {
        "conta_id": conta.id, "rede": conta.rede, "arroba": conta.arroba,
        "ligada": registro.ligada, "config": registro.config or {},
        "portas_possiveis": list(PORTAS_POR_REDE.get(conta.rede, ("manual",))),
        "autorizacao_guardada": segredos.presenca_da_conta(conta.id),
        "ultima_sincronizacao": _iso(registro.ultima_sincronizacao),
        "ultimo_erro": registro.ultimo_erro,
        "postagens_hoje": hoje, "limite_dia": conta.limite_dia,
    }  # fmt: skip
    return dados


def link_para_conectar(session: Session, conta_id: str, *, retorno: str | None = None,
                       transporte: Transporte | None = None) -> str:  # fmt: skip
    conta = obter_conta(session, conta_id)
    porta = porta_da_conta(session, conta, transporte=transporte)
    if porta.porta == "uploadpost":
        projeto = session.get(Project, conta.project_id)
        return porta.link_para_conectar(  # type: ignore[attr-defined]
            nome_exibicao=projeto.name if projeto else "", retorno=retorno)
    if porta.porta == "youtube":
        from fabrica.integracoes.youtube import RETORNO_PADRAO, link_de_autorizacao

        return link_de_autorizacao(conta.id, retorno or RETORNO_PADRAO)
    raise NaoSuportado("esta conta não precisa de autorização: a leitura é pública. Para "
                       "publicar pelo painel, troque a porta para o serviço de postagem.")


# ---------------------------------------------------------------- endereços


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() if d else None


def _utc(d: datetime | None) -> datetime | None:
    if d is None:
        return None
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)


_PADROES_ID = (
    re.compile(r"/video/(\d+)"),  # tiktok
    re.compile(r"/(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)"),  # instagram / facebook reel
    re.compile(r"/shorts/([A-Za-z0-9_-]{6,})"),  # youtube shorts
    re.compile(r"/photo/(\d+)"),  # tiktok carrossel
)


def id_do_endereco(endereco: str) -> str | None:
    """Id do vídeo dentro do link (quando o link traz). Link curto (vm.tiktok) não traz."""
    partes = urlsplit(endereco.strip())
    v = parse_qs(partes.query).get("v")
    if v:
        return v[0]
    if (partes.hostname or "").endswith("youtu.be"):
        return partes.path.strip("/") or None
    for padrao in _PADROES_ID:
        achado = padrao.search(partes.path)
        if achado:
            return achado.group(1)
    return None


# ---------------------------------------------------------------- publicações


def _ligar_ao_trabalho(session: Session, pub: Publicacao, job_id: str | None) -> None:
    if not job_id:
        return
    job = session.get(Job, job_id)
    if job is None:
        raise ServiceError(f"trabalho '{job_id}' não existe")
    if job.project_id != pub.project_id:
        raise ServiceError("o vídeo é de outro projeto que a conta")
    params = job.params or {}
    pub.job_id = job.id
    pub.lote_id = params.get("lote_producao") or pub.lote_id
    pub.campanha_id = params.get("campanha_id") or pub.campanha_id
    pub.oferta_id = params.get("oferta_id") or pub.oferta_id
    if pub.campanha_id:
        from fabrica.campanhas import Campanha

        campanha = session.get(Campanha, pub.campanha_id)
        if campanha is not None:
            pub.formato = campanha.formato


def registrar(session: Session, conta_id: str, endereco: str, *, job_id: str | None = None,
              publicado_em: datetime | None = None, titulo: str = "",
              selo_ia: bool | None = None) -> Publicacao:  # fmt: skip
    """O dono colou o link de um vídeo postado (à mão). Liga ao vídeo da fábrica, se disser."""
    conta = obter_conta(session, conta_id)
    endereco = (endereco or "").strip()
    if not endereco.startswith(("http://", "https://")):
        raise ServiceError("cole o link completo do vídeo publicado (começando com https://)")
    rede = rede_do_endereco(endereco)
    if rede not in (conta.rede, "outra"):
        raise ServiceError(f"esse link é do {rede}, mas a conta {conta.arroba} é do {conta.rede}")
    id_externo = id_do_endereco(endereco)
    existente = None
    if id_externo:
        existente = session.scalar(select(Publicacao).where(
            Publicacao.conta_id == conta.id, Publicacao.id_externo == id_externo))  # fmt: skip
    if existente is None:
        existente = session.scalar(select(Publicacao).where(
            Publicacao.conta_id == conta.id, Publicacao.endereco == endereco))  # fmt: skip
    pub = existente or Publicacao(project_id=conta.project_id, conta_id=conta.id, rede=conta.rede,
                                  origem="manual", estado="publicada")  # fmt: skip
    pub.endereco = endereco
    pub.id_externo = id_externo or pub.id_externo
    if titulo:
        pub.titulo = titulo[:500]
    if publicado_em:
        pub.publicado_em = _utc(publicado_em)
    if selo_ia is not None:
        pub.selo_ia = selo_ia
    if pub.estado in ("manual", "aprovada", "aguardando_aprovacao"):
        pub.estado = "publicada"
    if pub.publicado_em is None:
        pub.publicado_em = now()
    if existente is None:
        session.add(pub)
    _ligar_ao_trabalho(session, pub, job_id)
    session.flush()
    return pub


def anotar_numeros(session: Session, pub_id: str, dados: dict[str, Any]) -> MedidaPublicacao:
    """Números digitados pelo dono (redes sem leitura: Kwai, Shopee Vídeo)."""
    pub = obter_publicacao(session, pub_id)
    campos = ("visualizacoes", "curtidas", "comentarios", "compartilhamentos", "salvos")
    extras = sorted(set(dados) - {*campos, "medido_em"})
    if extras:
        raise ServiceError(f"campos desconhecidos: {', '.join(extras)}")
    valores: dict[str, int | None] = {}
    for campo in campos:
        valor = dados.get(campo)
        if valor is not None and (isinstance(valor, bool) or not isinstance(valor, int)
                                  or valor < 0):  # fmt: skip
            raise ServiceError(f"{campo}: use um número inteiro (0 ou mais)")
        valores[campo] = valor
    if all(v is None for v in valores.values()):
        raise ServiceError("informe pelo menos um número (por exemplo, visualizações)")
    medido = dados.get("medido_em")
    medida = MedidaPublicacao(publicacao_id=pub.id, fonte="digitado",
                              medido_em=_utc(datetime.fromisoformat(medido)) if medido else now(),
                              **valores)  # fmt: skip
    session.add(medida)
    session.flush()
    return medida


def obter_publicacao(session: Session, pub_id: str) -> Publicacao:
    pub = session.get(Publicacao, pub_id)
    if pub is None:
        raise ServiceError(f"publicação '{pub_id}' não existe")
    return pub


def publicacoes_do_dia(session: Session, conta: Conta, dia: datetime) -> int:
    inicio = _utc(dia).replace(hour=0, minute=0, second=0, microsecond=0)  # type: ignore[union-attr]
    fim = inicio + timedelta(days=1)
    total = 0
    for pub in session.scalars(select(Publicacao).where(Publicacao.conta_id == conta.id,
                                                        Publicacao.estado.in_(ATIVAS))):
        quando = _utc(pub.horario if pub.estado == "agendada" and pub.horario
                      else pub.publicado_em)  # fmt: skip
        if quando is not None and inicio <= quando < fim:
            total += 1
    return total


def _video_do_trabalho(session: Session, job: Job) -> tuple[Path, str]:
    resumo = engine.summarize(session, job.id)
    if not resumo.delivered:
        raise EstadoInvalido("o trabalho não entregou vídeo")
    artefato = session.get(Artifact, resumo.outputs[resumo.delivered])
    if artefato is None:
        raise EstadoInvalido("o vídeo do trabalho sumiu do depósito")
    return artifacts.local_path(artefato), engine.worst_evidence(resumo)


def _conferir_trabalho(session: Session, job_id: str, conta: Conta) -> tuple[Job, Path, str]:
    job = session.get(Job, job_id)
    if job is None:
        raise ServiceError(f"trabalho '{job_id}' não existe")
    if job.project_id != conta.project_id:
        raise ServiceError("o vídeo é de outro projeto que a conta")
    if job.status != Status.DONE:
        raise EstadoInvalido("só vídeo pronto (com todas as etapas aprovadas) pode ser publicado")
    caminho, evidencia = _video_do_trabalho(session, job)
    if evidencia == Evidence.SIMULATED:
        raise EstadoInvalido("vídeo SIMULADO (teste) nunca é publicado em conta real")
    return job, caminho, evidencia


def pedir(session: Session, *, job_id: str, conta_id: str, legenda: str | None = None,
          titulo: str = "", hashtags: list[str] | None = None, link: str | None = None,
          selo_ia: bool = True, publicidade: bool = True, horario: datetime | None = None,
          rascunho: bool = False) -> Publicacao:  # fmt: skip
    """Pede a publicação de um vídeo pronto numa conta. Nasce esperando a aprovação do dono."""
    conta = obter_conta(session, conta_id)
    if conta.saude == "parada":
        raise EstadoInvalido(f"a conta {conta.arroba} está parada: nada é publicado nela")
    job, _, evidencia = _conferir_trabalho(session, job_id, conta)
    if not selo_ia and evidencia != Evidence.DETERMINISTIC:
        raise ServiceError("este vídeo tem etapa feita por IA: o selo 'feito com IA' fica "
                           "ligado (regra das redes e decisão do dono)")  # fmt: skip
    pub = Publicacao(project_id=conta.project_id, conta_id=conta.id, rede=conta.rede,
                     origem="painel", estado="aguardando_aprovacao", selo_ia=selo_ia,
                     publicidade=publicidade, rascunho=rascunho, titulo=titulo[:300],
                     horario=_utc(horario))  # fmt: skip
    _ligar_ao_trabalho(session, pub, job.id)
    campanha = None
    if pub.campanha_id:
        from fabrica.campanhas import Campanha

        campanha = session.get(Campanha, pub.campanha_id)
    pub.legenda = (legenda if legenda is not None else (campanha.legenda if campanha else ""))
    pub.legenda = (pub.legenda or "").strip()[:2200]
    pub.hashtags = list(hashtags if hashtags is not None else
                        (campanha.hashtags if campanha else []))[:30]  # fmt: skip
    if link is None and pub.oferta_id:
        from fabrica import ofertas

        try:
            link = ofertas.link_para(ofertas.snapshot_livre(session, pub.oferta_id), conta.rede)
        except ServiceError:
            link = ""
    pub.link = (link or "").strip()
    session.add(pub)
    session.flush()
    return pub


def aprovar(session: Session, pub_id: str, *, quem: str = "dono") -> Publicacao:
    pub = obter_publicacao(session, pub_id)
    if pub.estado != "aguardando_aprovacao":
        raise EstadoInvalido(f"esta publicação está '{pub.estado}': só aprova o que espera "
                             "aprovação")  # fmt: skip
    pub.estado = "aprovada"
    pub.aprovado_por = (quem or "dono")[:80]
    pub.aprovado_em = now()
    session.flush()
    return pub


def cancelar(session: Session, pub_id: str) -> Publicacao:
    pub = obter_publicacao(session, pub_id)
    if pub.estado not in ("aguardando_aprovacao", "aprovada", "manual", "falhou"):
        raise EstadoInvalido("publicação já enviada à rede: apague pelo aplicativo da rede")
    pub.estado = "cancelada"
    session.flush()
    return pub


def _pasta_manual(session: Session, pub: Publicacao, video: Path) -> Path:
    projeto = session.get(Project, pub.project_id)
    pasta = get_settings().data_dir / "publicar" / (projeto.slug if projeto else "projeto") \
        / "avulsos" / pub.id  # fmt: skip
    pasta.mkdir(parents=True, exist_ok=True)
    shutil.copy2(video, pasta / f"{pub.id}{video.suffix or '.mp4'}")
    pedido = _pedido(pub, video)
    linhas = [pedido.texto()]
    if pub.selo_ia:
        linhas.append("Conteúdo feito com IA.")
    linhas += ["", "---- para você (não copie esta parte) ----",
               "Poste no aplicativo e cole o link do vídeo no painel (botão 'Colei o link').",
               "Os números entram sozinhos depois."]  # fmt: skip
    if pub.selo_ia:
        linhas.append("Antes de postar, ligue no app a opção de conteúdo gerado por IA.")
    (pasta / "legenda.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return pasta


def _pedido(pub: Publicacao, video: Path) -> PedidoPublicacao:
    return PedidoPublicacao(video=video, legenda=pub.legenda, titulo=pub.titulo,
                            hashtags=list(pub.hashtags or []), link=pub.link,
                            selo_ia=pub.selo_ia, publicidade=pub.publicidade,
                            horario=_utc(pub.horario), rascunho=pub.rascunho)  # fmt: skip


def enviar(session: Session, pub_id: str, *, transporte: Transporte | None = None
           ) -> Publicacao:  # fmt: skip
    """Manda a publicação APROVADA para a rede (ou para a pasta pronta)."""
    pub = obter_publicacao(session, pub_id)
    if pub.estado != "aprovada" or not pub.aprovado_em:
        raise EstadoInvalido("falta a sua aprovação registrada para publicar este vídeo")
    conta = obter_conta(session, pub.conta_id)
    if conta.saude == "parada":
        raise EstadoInvalido(f"a conta {conta.arroba} está parada: nada é publicado nela")
    if not pub.job_id:
        raise EstadoInvalido("publicação sem vídeo da fábrica")
    _, video, _ = _conferir_trabalho(session, pub.job_id, conta)
    dia = _utc(pub.horario) or now()
    if publicacoes_do_dia(session, conta, dia) >= conta.limite_dia:
        raise EstadoInvalido(f"a conta {conta.arroba} já tem {conta.limite_dia} postagem(ns) "
                             f"em {dia.date().isoformat()} (limite por dia da conta): escolha "
                             "outro dia ou aumente o limite da conta")  # fmt: skip
    registro = integracao_de(session, conta)
    porta = porta_da_conta(session, conta, transporte=transporte)
    if not registro.ligada or "publicar" not in porta.suporta:
        pasta = _pasta_manual(session, pub, video)
        pub.estado = "manual"
        pub.erro = ""
        pub.id_pedido = str(pasta)
        session.flush()
        return pub
    try:
        resultado = porta.publicar(_pedido(pub, video))
    except IntegracaoErro as exc:
        pub.estado = "falhou"
        pub.erro = segredos.limpar_texto(str(exc))
        session.flush()
        raise
    pub.estado = resultado.estado
    pub.id_pedido = resultado.id_pedido
    pub.id_externo = resultado.id_externo or pub.id_externo
    pub.endereco = resultado.endereco or pub.endereco
    pub.erro = ""
    if resultado.estado == "publicada":
        pub.publicado_em = now()
    elif resultado.estado == "agendada":
        pub.publicado_em = _utc(pub.horario)
    else:
        pub.publicado_em = now()
    session.flush()
    return pub


# ---------------------------------------------------------------- sincronização


def _gravar_lido(session: Session, conta: Conta, lido: VideoLido, fonte: str,
                 quando: datetime) -> Publicacao:  # fmt: skip
    pub = None
    if lido.id_externo:
        pub = session.scalar(select(Publicacao).where(Publicacao.conta_id == conta.id,
                                                      Publicacao.id_externo == lido.id_externo))
    if pub is None and lido.endereco:
        pub = session.scalar(select(Publicacao).where(Publicacao.conta_id == conta.id,
                                                      Publicacao.endereco == lido.endereco))
    if pub is None:
        pub = Publicacao(project_id=conta.project_id, conta_id=conta.id, rede=conta.rede,
                         origem="descoberta", estado="publicada", selo_ia=False,
                         publicidade=False)  # fmt: skip
        session.add(pub)
    pub.id_externo = lido.id_externo or pub.id_externo
    pub.endereco = pub.endereco or lido.endereco
    if lido.titulo and not pub.titulo:
        pub.titulo = lido.titulo[:500]
    if lido.publicado_em:
        pub.publicado_em = _utc(lido.publicado_em)
    elif pub.publicado_em is None:
        pub.publicado_em = None
    if pub.estado in ("enviada", "agendada"):
        pub.estado = "publicada"
    session.flush()
    if any(v is not None for v in (lido.visualizacoes, lido.curtidas, lido.comentarios,
                                   lido.compartilhamentos, lido.salvos)):  # fmt: skip
        session.add(MedidaPublicacao(
            publicacao_id=pub.id, medido_em=quando, visualizacoes=lido.visualizacoes,
            curtidas=lido.curtidas, comentarios=lido.comentarios,
            compartilhamentos=lido.compartilhamentos, salvos=lido.salvos, fonte=fonte,
            extra=lido.extra or {}))  # fmt: skip
    return pub


def sincronizar_conta(conta_id: str, *, limite: int = 30,
                      transporte: Transporte | None = None) -> dict[str, Any]:  # fmt: skip
    """Lê a conta agora: lista de vídeos e números de cada um, guardando a série no tempo."""
    with session_scope() as session:
        conta = obter_conta(session, conta_id)
        registro = integracao_de(session, conta)
        if not registro.ligada:
            return {"conta_id": conta.id, "ok": False, "lidos": 0,
                    "mensagem": "integração desligada para esta conta"}  # fmt: skip
        porta = porta_da_conta(session, conta, transporte=transporte)
        quando = now()
        avisos: list[str] = []
        # 1) envios pendentes no serviço de postagem
        if hasattr(porta, "acompanhar"):
            pendentes = session.scalars(select(Publicacao).where(
                Publicacao.conta_id == conta.id, Publicacao.estado.in_(("enviada", "agendada")),
                Publicacao.id_pedido != ""))  # fmt: skip
            for pub in pendentes:
                try:
                    res = porta.acompanhar(pub.id_pedido)  # type: ignore[attr-defined]
                except IntegracaoErro as exc:
                    avisos.append(segredos.limpar_texto(str(exc)))
                    continue
                if res.estado == "publicada":
                    pub.estado = "publicada"
                    pub.id_externo = res.id_externo or pub.id_externo
                    pub.endereco = res.endereco or pub.endereco
                elif res.estado == "falhou":
                    pub.estado, pub.erro = "falhou", res.mensagem
        # 2) números
        conhecidos = [p.endereco for p in session.scalars(select(Publicacao).where(
            Publicacao.conta_id == conta.id, Publicacao.estado == "publicada",
            Publicacao.endereco != ""))]  # fmt: skip
        lidos: list[VideoLido] = []
        erros: list[str] = []
        try:
            lidos = porta.listar_videos(limite)
        except NaoSuportado:
            lidos = []
        except IntegracaoErro as exc:  # a lista do perfil falhou: os links colados ainda valem
            erros.append("lista do perfil: " + segredos.limpar_texto(str(exc)))
        achados = {v.endereco for v in lidos} | {v.id_externo for v in lidos}
        faltam = [e for e in conhecidos if e not in achados
                  and (id_do_endereco(e) or "") not in achados]  # fmt: skip
        if faltam:
            leitor = porta if "ler" in porta.suporta else fabricar_leitor(conta, {})
            for endereco in faltam:  # um por vez: um link quebrado não esconde os outros
                try:
                    lidos += leitor.ler_metricas([endereco])
                except NaoSuportado as exc:
                    avisos.append(str(exc))
                    break
                except IntegracaoErro as exc:
                    erros.append(f"{endereco}: " + segredos.limpar_texto(str(exc)))
        if lidos and erros:  # leu alguma coisa: o erro vira aviso, não falha
            avisos += erros
            erros = []
        erro = "; ".join(erros)
        for lido in lidos:
            _gravar_lido(session, conta, lido, porta.porta, quando)
        registro.ultima_sincronizacao = quando
        registro.ultimo_erro = erro
        return {"conta_id": conta.id, "rede": conta.rede, "arroba": conta.arroba,
                "porta": porta.porta, "ok": not erro, "lidos": len(lidos), "erro": erro,
                "avisos": avisos, "quando": quando.isoformat()}  # fmt: skip


def sincronizar_tudo(projeto: str | None = None, *, limite: int = 30,
                     transporte: Transporte | None = None) -> list[dict[str, Any]]:  # fmt: skip
    from fabrica import services

    with session_scope() as session:
        consulta = select(Conta.id)
        if projeto:
            consulta = consulta.where(Conta.project_id == services.get_project(session,
                                                                               projeto).id)
        ids = list(session.scalars(consulta.order_by(Conta.rede, Conta.arroba)))
    saida = []
    for conta_id in ids:
        try:
            saida.append(sincronizar_conta(conta_id, limite=limite, transporte=transporte))
        except ServiceError as exc:
            saida.append({"conta_id": conta_id, "ok": False, "lidos": 0,
                          "erro": segredos.limpar_texto(str(exc))})  # fmt: skip
    return saida


# ---------------------------------------------------------------- números


def _serie(session: Session, pub_id: str) -> list[MedidaPublicacao]:
    return list(session.scalars(select(MedidaPublicacao).where(
        MedidaPublicacao.publicacao_id == pub_id).order_by(MedidaPublicacao.medido_em)))


def _ultima(serie: list[MedidaPublicacao]) -> MedidaPublicacao | None:
    for medida in reversed(serie):
        if medida.visualizacoes is not None:
            return medida
    return serie[-1] if serie else None


def _comissao(session: Session, pub_id: str) -> tuple[float | None, float | None, int]:
    vendas = list(session.scalars(select(VendaAfiliado).where(
        VendaAfiliado.publicacao_id == pub_id)))  # fmt: skip
    if not vendas:
        return None, None, 0
    comissao = sum(v.comissao_brl or 0 for v in vendas)
    valor = sum(v.valor_brl or 0 for v in vendas)
    return round(comissao, 2), round(valor, 2), len(vendas)


def numeros_da_conta(session: Session, conta: Conta, agora: datetime | None = None
                     ) -> dict[str, Any]:  # fmt: skip
    pubs = list(session.scalars(select(Publicacao).where(
        Publicacao.conta_id == conta.id, Publicacao.estado == "publicada"
    ).order_by(Publicacao.publicado_em.desc())))  # fmt: skip
    series = {p.id: _serie(session, p.id) for p in pubs}
    ultimas = {p.id: _ultima(series[p.id]) for p in pubs}
    views = [m.visualizacoes if m else None for m in (ultimas[p.id] for p in pubs)]
    med = metricas.mediana(views)
    pontos = {p.id: [(_utc(m.medido_em), m.visualizacoes) for m in series[p.id]] for p in pubs}
    medianas_marco = {}
    for marco in metricas.MARCOS_H:
        valores = [metricas.valor_no_marco(p.publicado_em, pontos[p.id], marco, agora)
                   .visualizacoes for p in pubs]  # fmt: skip
        medianas_marco[marco] = metricas.mediana(valores)
    comissoes = {p.id: _comissao(session, p.id) for p in pubs}
    por_mil = [c / (ultimas[p.id].visualizacoes / 1000) for p in pubs
               if (c := comissoes[p.id][0]) is not None and ultimas[p.id]
               and ultimas[p.id].visualizacoes]  # fmt: skip
    mediana_por_mil = float(sorted(por_mil)[len(por_mil) // 2]) if por_mil else None
    itens = []
    for p in pubs:
        ultima = ultimas[p.id]
        comissao, valor, n_vendas = comissoes[p.id]
        leitura = metricas.avaliar(
            visualizacoes=ultima.visualizacoes if ultima else None, publicado_em=p.publicado_em,
            serie=pontos[p.id], mediana_conta=med, medianas_marco=medianas_marco,
            comissao_brl=comissao, mediana_comissao_por_mil=mediana_por_mil, agora=agora)
        itens.append(publicacao_dict(p, ultima) | {
            "leitura": leitura.dict(), "vendas": n_vendas, "comissao_brl": comissao,
            "valor_vendido_brl": valor, "medidas": len(series[p.id])})  # fmt: skip
    return {"conta_id": conta.id, "rede": conta.rede, "arroba": conta.arroba,
            "mediana_visualizacoes": med, "medianas_marco": medianas_marco,
            "mediana_comissao_por_mil": mediana_por_mil, "publicacoes": itens}  # fmt: skip


def publicacao_dict(p: Publicacao, ultima: MedidaPublicacao | None = None) -> dict[str, Any]:
    return {
        "id": p.id, "projeto_id": p.project_id, "conta_id": p.conta_id, "rede": p.rede,
        "id_externo": p.id_externo, "endereco": p.endereco, "titulo": p.titulo,
        "legenda": p.legenda, "hashtags": p.hashtags or [], "link": p.link,
        "selo_ia": p.selo_ia, "publicidade": p.publicidade, "rascunho": p.rascunho,
        "job_id": p.job_id, "lote_id": p.lote_id, "campanha_id": p.campanha_id,
        "oferta_id": p.oferta_id, "formato": p.formato, "origem": p.origem, "estado": p.estado,
        "horario": _iso(p.horario), "aprovado_por": p.aprovado_por,
        "aprovado_em": _iso(p.aprovado_em), "publicado_em": _iso(p.publicado_em),
        "erro": p.erro, "criado_em": _iso(p.criado_em),
        "visualizacoes": ultima.visualizacoes if ultima else None,
        "curtidas": ultima.curtidas if ultima else None,
        "comentarios": ultima.comentarios if ultima else None,
        "compartilhamentos": ultima.compartilhamentos if ultima else None,
        "salvos": ultima.salvos if ultima else None,
        "medido_em": _iso(ultima.medido_em) if ultima else None,
    }  # fmt: skip


def serie_dict(session: Session, pub_id: str) -> list[dict[str, Any]]:
    return [{"medido_em": _iso(m.medido_em), "visualizacoes": m.visualizacoes,
             "curtidas": m.curtidas, "comentarios": m.comentarios,
             "compartilhamentos": m.compartilhamentos, "salvos": m.salvos, "fonte": m.fonte}
            for m in _serie(session, pub_id)]  # fmt: skip


AGRUPAMENTOS = ("conta", "campanha", "oferta", "formato", "trabalho", "lote")
_CAMPO_GRUPO = {"conta": "conta_id", "campanha": "campanha_id", "oferta": "oferta_id",
                "formato": "formato", "trabalho": "job_id", "lote": "lote_id"}  # fmt: skip


def resumo(session: Session, project: Project, por: str = "conta",
           agora: datetime | None = None) -> dict[str, Any]:  # fmt: skip
    """Números somados por conta, campanha, oferta, formato, vídeo (trabalho) ou lote."""
    if por not in AGRUPAMENTOS:
        raise ServiceError(f"agrupar por: use {', '.join(AGRUPAMENTOS)}")
    contas = list(session.scalars(select(Conta).where(Conta.project_id == project.id)))
    grupos: dict[str, dict[str, Any]] = {}
    for conta in contas:
        for item in numeros_da_conta(session, conta, agora)["publicacoes"]:
            chave = item.get(_CAMPO_GRUPO[por]) or "(sem)"
            g = grupos.setdefault(chave, {"chave": chave, "publicacoes": 0,
                                          "visualizacoes": 0, "curtidas": 0, "comentarios": 0,
                                          "vendas": 0, "comissao_brl": 0.0,
                                          "valor_vendido_brl": 0.0, "promissores": 0,
                                          "vencedores": 0, "sem_numero": 0})  # fmt: skip
            g["publicacoes"] += 1
            if item["visualizacoes"] is None:
                g["sem_numero"] += 1
            for campo in ("visualizacoes", "curtidas", "comentarios"):
                g[campo] += item[campo] or 0
            g["vendas"] += item["vendas"]
            g["comissao_brl"] = round(g["comissao_brl"] + (item["comissao_brl"] or 0), 2)
            g["valor_vendido_brl"] = round(g["valor_vendido_brl"]
                                           + (item["valor_vendido_brl"] or 0), 2)  # fmt: skip
            g["promissores"] += item["leitura"]["selo_72h"] == "promissor"
            g["vencedores"] += item["leitura"]["selo_7d"] == "vencedor"
    # vendas que não acharam vídeo também aparecem (para não sumir dinheiro)
    soltas = list(session.scalars(select(VendaAfiliado).where(
        VendaAfiliado.project_id == project.id, VendaAfiliado.publicacao_id.is_(None))))
    return {"projeto": project.slug, "por": por,
            "grupos": sorted(grupos.values(), key=lambda g: -g["visualizacoes"]),
            "vendas_sem_video": {"quantidade": len(soltas),
                                 "comissao_brl": round(sum(v.comissao_brl or 0
                                                           for v in soltas), 2)}}  # fmt: skip


def publicacoes_do_trabalho(session: Session, job_id: str) -> list[dict[str, Any]]:
    pubs = session.scalars(select(Publicacao).where(Publicacao.job_id == job_id))
    return [publicacao_dict(p, _ultima(_serie(session, p.id))) for p in pubs]


def publicacoes_pendentes(session: Session, project: Project) -> list[dict[str, Any]]:
    pubs = session.scalars(select(Publicacao).where(
        Publicacao.project_id == project.id,
        or_(Publicacao.estado == "aguardando_aprovacao", Publicacao.estado == "aprovada",
            Publicacao.estado == "manual", Publicacao.estado == "falhou"),
    ).order_by(Publicacao.criado_em))  # fmt: skip
    return [publicacao_dict(p) for p in pubs]

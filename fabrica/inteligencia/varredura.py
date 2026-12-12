"""Varredura: chama cada fonte que funciona e guarda a foto do dia de cada descoberta.

Uma varredura por vez. Cada fonte é independente: se uma for barrada, as outras seguem, e o
registro da varredura diz o que cada uma respondeu. Nunca baixa vídeo: só os números e, para
os itens novos, a miniatura (imagem pequena, de endereços de imagem conhecidos, em dados/).
"""

from __future__ import annotations

import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from fabrica.config import get_settings
from fabrica.db import now, session_scope
from fabrica.inteligencia import fontes as F
from fabrica.inteligencia.modelos import Descoberta, FotoDiaria, PerfilVigiado, Varredura
from fabrica.inteligencia.nichos import OUTRO, nicho_de
from fabrica.inteligencia.rede import AGENTE, Barrado, PrecisaDeChave, Rede

PAISES_PADRAO = ("BR", "US", "GB")
VARREDURA_PRESA_APOS = timedelta(hours=2)
MINIATURAS_POR_VARREDURA = 80
TAMANHO_MAXIMO_MINIATURA = 1_500_000  # bytes
HOSTS_DE_IMAGEM = (
    "i.ytimg.com", "images-na.ssl-images-amazon.com", "m.media-amazon.com",
    "http2.mlstatic.com", "encrypted-tbn0.gstatic.com", "encrypted-tbn1.gstatic.com",
    "encrypted-tbn2.gstatic.com", "encrypted-tbn3.gstatic.com",
)  # fmt: skip
# Servidores de imagem com nome variável (p16-oec-sg.ibyteimg.com etc.): fotos de produto do
# TikTok Shop vindas da EchoTik e a capa de vídeo trocada pela EchoTik (link assinado).
SUFIXOS_DE_IMAGEM = (
    ".ibyteimg.com", ".tiktokcdn.com", ".tiktokcdn-us.com",
    "echosell-images.tos-ap-southeast-1.volces.com",
)  # fmt: skip


def _host_de_imagem(host: str) -> bool:
    return host in HOSTS_DE_IMAGEM or any(
        host.endswith(s) if s.startswith(".") else host == s for s in SUFIXOS_DE_IMAGEM
    )


# Perfis-semente confirmados pelo yt-dlp, com país, nicho e de onde veio a indicação.
ARQUIVO_SEMENTES = Path(__file__).with_name("sementes.json")
# Rodízio educado: em cada varredura só uma parte dos perfis é lida.
FRACAO_POR_VARREDURA = 3  # um terço por vez
MINIMO_POR_VARREDURA = 10
MAXIMO_POR_VARREDURA = 25
FALHAS_PARA_PAUSAR = 3


def sementes() -> list[dict[str, str]]:
    import json

    return json.loads(ARQUIVO_SEMENTES.read_text(encoding="utf-8"))


_trava = threading.Lock()


class VarreduraError(RuntimeError):
    """Falha esperada, em português e dizendo o que fazer."""


def dia_de(quando: datetime) -> str:
    return quando.astimezone(UTC).date().isoformat()


# ---------------------------------------------------------------- perfis vigiados


def garantir_sementes(session: Session) -> None:
    """Põe as sementes que ainda não estão no banco. Semente que o dono desligou continua
    desligada (só entra o que nunca esteve lá)."""
    existentes = set(session.scalars(select(PerfilVigiado.endereco)))
    for s in sementes():
        if s["endereco"] not in existentes:
            session.add(PerfilVigiado(
                endereco=s["endereco"], plataforma=s["plataforma"], pais=s["pais"],
                nicho=s.get("nicho", ""), motivo=s.get("motivo", ""),
                origem=s.get("origem", ""),
            ))  # fmt: skip
    session.flush()


def _quando(p: PerfilVigiado) -> datetime:
    if p.ultima_coleta_em is None:
        return datetime.min.replace(tzinfo=UTC)
    x = p.ultima_coleta_em
    return x if x.tzinfo else x.replace(tzinfo=UTC)


def perfis_para_varrer(session: Session, *, todos: bool = False) -> list[dict[str, str]]:
    """Só perfis marcados para a inteligência (os da Mineração de projetos ficam fora: lá há
    canais que não são de venda). Rodízio: primeiro os nunca lidos, depois os lidos há mais
    tempo; um terço por varredura (no mínimo 10, no máximo 25)."""
    garantir_sementes(session)
    ativos = session.scalars(select(PerfilVigiado).where(
        PerfilVigiado.ativo.is_(True), PerfilVigiado.removido_em.is_(None))).all()  # fmt: skip
    ativos = sorted(ativos, key=_quando)
    if not todos:
        quantos = -(-len(ativos) // FRACAO_POR_VARREDURA)
        quantos = min(max(quantos, MINIMO_POR_VARREDURA), MAXIMO_POR_VARREDURA)
        ativos = ativos[:quantos]
    return [{"endereco": p.endereco, "plataforma": p.plataforma, "pais": p.pais,
             "nicho": p.nicho} for p in ativos]  # fmt: skip


def anotar_perfis(resultado: dict[str, str], agora: datetime) -> dict[str, int]:
    """Depois da leitura: quem respondeu fica confirmado; quem falhou 3 vezes seguidas sai do
    rodízio (com o motivo escrito)."""
    contagem = {"responderam": 0, "falharam": 0, "pausados": 0}
    with session_scope() as session:
        for endereco, erro in resultado.items():
            p = session.scalar(select(PerfilVigiado).where(PerfilVigiado.endereco == endereco))
            if p is None:
                continue
            p.ultima_coleta_em = agora
            if not erro:
                contagem["responderam"] += 1
                p.confirmado_em = p.confirmado_em or agora
                p.falhas_seguidas, p.ultimo_erro = 0, ""
                continue
            contagem["falharam"] += 1
            p.falhas_seguidas = (p.falhas_seguidas or 0) + 1
            p.ultimo_erro = erro[:500]
            if p.falhas_seguidas >= FALHAS_PARA_PAUSAR:
                p.ativo = False
                motivo = f"pausado depois de {p.falhas_seguidas} falhas seguidas: {erro}"
                p.ultimo_erro = motivo[:500]
                contagem["pausados"] += 1
    return contagem


def candidatos_dos_rankings(itens: list[F.Item], pais: str, origem: str) -> int:
    """Criadores que aparecem nos rankings públicos viram candidatos. Só contam como
    confirmados depois que o yt-dlp listar vídeos deles (no rodízio)."""
    novos = 0
    with session_scope() as session:
        existentes = set(session.scalars(select(PerfilVigiado.endereco)))
        for item in itens:
            if item.tipo != "criador" or not item.link or item.link in existentes:
                continue
            session.add(PerfilVigiado(
                endereco=item.link, plataforma="tiktok", pais=pais,
                motivo=f"{item.posicao}º no ranking: {item.valor_rotulo}",
                origem=origem,
            ))  # fmt: skip
            existentes.add(item.link)
            novos += 1
    return novos


def vigiar(endereco: str, *, pais: str = "BR", nicho: str = "", motivo: str = "") -> str:
    from fabrica import coleta

    endereco = coleta.normalizar_endereco(endereco)
    plataforma = coleta.plataforma_de(endereco)
    if plataforma == "outro":
        raise VarreduraError(
            "Só dá para acompanhar perfis do TikTok, YouTube ou Instagram. Cole o endereço do "
            "perfil (ex.: https://www.tiktok.com/@nome)."
        )
    pais = (pais or "BR").upper()
    with session_scope() as session:
        garantir_sementes(session)
        existente = session.scalar(select(PerfilVigiado).where(PerfilVigiado.endereco == endereco))
        if existente:
            existente.ativo = True
            existente.removido_em = None  # voltou a seguir
            existente.falhas_seguidas = 0
            existente.pais, existente.nicho = pais, nicho or existente.nicho
            existente.motivo = motivo or existente.motivo
            return existente.id
        perfil = PerfilVigiado(endereco=endereco, plataforma=plataforma, pais=pais,
                               nicho=nicho, motivo=motivo,
                               origem="cadastrado à mão (painel ou linha de comando)")  # fmt: skip
        session.add(perfil)
        session.flush()
        return perfil.id


def deixar_de_seguir(perfil_id: str) -> dict[str, Any]:
    """O dono deixou de seguir o perfil: ele some da lista e a varredura não o lê mais. O
    histórico (vídeos e números já lidos) fica guardado; seguir de novo pelo mesmo endereço
    reativa. Semente removida não volta sozinha."""
    with session_scope() as session:
        perfil = session.get(PerfilVigiado, perfil_id)
        if perfil is None or perfil.removido_em is not None:
            raise VarreduraError(f"perfil '{perfil_id}' não existe (ou já foi removido)")
        perfil.ativo = False
        perfil.removido_em = now()
        return {"id": perfil.id, "endereco": perfil.endereco, "removido": True}


def perfis_dict(session: Session) -> list[dict[str, Any]]:
    """Perfis que a inteligência segue (os removidos pelo dono não aparecem)."""
    garantir_sementes(session)
    return [
        {"id": p.id, "endereco": p.endereco, "plataforma": p.plataforma, "pais": p.pais,
         "nicho": p.nicho, "motivo": p.motivo, "ativo": p.ativo, "origem": p.origem,
         "confirmado_em": p.confirmado_em.isoformat() if p.confirmado_em else None,
         "ultimo_erro": p.ultimo_erro}
        for p in session.scalars(select(PerfilVigiado).where(
            PerfilVigiado.removido_em.is_(None)).order_by(PerfilVigiado.criado_em))
    ]  # fmt: skip


# ---------------------------------------------------------------- gravar


def _dias_no_ar(publicado: datetime | None, agora: datetime) -> float | None:
    if publicado is None:
        return None
    return round(max((agora - publicado).total_seconds(), 0) / 86400, 1)


def gravar(
    session: Session, fonte_id: str, pais: str, itens: list[F.Item], varredura_id: str,
    agora: datetime, nicho_do_grupo: dict[str, str] | None = None,
) -> int:  # fmt: skip
    dia = dia_de(agora)
    nicho_do_grupo = nicho_do_grupo or {}
    gravados = 0
    for item in itens:
        if not item.id_externo:
            continue
        d = session.scalar(
            select(Descoberta).where(
                Descoberta.fonte == fonte_id, Descoberta.pais == pais,
                Descoberta.tipo == item.tipo, Descoberta.id_externo == item.id_externo,
            )
        )  # fmt: skip
        if d is None:
            d = Descoberta(fonte=fonte_id, pais=pais, tipo=item.tipo,
                           id_externo=item.id_externo, primeira_vez_em=agora)  # fmt: skip
            session.add(d)
        d.titulo = item.titulo[:2000]
        d.categoria = item.categoria
        d.autor = item.autor or d.autor or ""
        d.link = item.link or d.link or ""
        d.miniatura_url = item.miniatura_url or d.miniatura_url or ""
        d.publicado_em = item.publicado_em or d.publicado_em
        d.ultima_vez_em = agora
        nicho = nicho_de(item.titulo, item.categoria)
        if nicho == OUTRO and nicho_do_grupo.get(item.grupo):
            nicho = nicho_do_grupo[item.grupo]
        d.nicho = nicho
        d.meta = {**(d.meta or {}), "grupo": item.grupo, "duracao": item.duracao,
                  **({"plataforma": item.extra["plataforma"]} if "plataforma" in item.extra
                     else {})}  # fmt: skip
        session.flush()
        foto = session.scalar(
            select(FotoDiaria).where(FotoDiaria.descoberta_id == d.id, FotoDiaria.dia == dia)
        )
        if foto is None:
            foto = FotoDiaria(descoberta_id=d.id, dia=dia)
            session.add(foto)
        foto.coletado_em = agora
        foto.varredura_id = varredura_id
        foto.posicao = item.posicao
        foto.visualizacoes = item.visualizacoes
        foto.curtidas = item.curtidas
        foto.comentarios = item.comentarios
        foto.compartilhamentos = item.compartilhamentos
        foto.dias_no_ar = _dias_no_ar(d.publicado_em, agora)
        foto.vendas_estimadas = item.vendas_estimadas
        foto.avaliacoes = item.avaliacoes
        foto.nota = item.nota
        foto.preco = item.preco
        foto.moeda = item.moeda
        foto.valor = item.valor
        foto.valor_rotulo = item.valor_rotulo
        foto.evidencia = item.evidencia
        foto.extra = item.extra
        gravados += 1
    session.flush()
    return gravados


# ---------------------------------------------------------------- miniaturas


def pasta_miniaturas() -> Path:
    pasta = get_settings().data_dir / "inteligencia" / "miniaturas"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def _baixar_miniatura(url: str, destino: Path) -> bool:
    """Imagem pequena, só de servidores de imagem conhecidos. Os testes trocam esta função."""
    partes = urlsplit(url)
    if partes.scheme != "https" or not _host_de_imagem(partes.hostname or ""):
        return False
    try:
        with httpx.Client(headers={"User-Agent": AGENTE}, timeout=20,
                          follow_redirects=False) as cliente:  # fmt: skip
            r = cliente.get(url)
    except httpx.HTTPError:
        return False
    tipo = r.headers.get("content-type", "")
    if (
        r.status_code != 200
        or not tipo.startswith("image/")
        or len(r.content) > TAMANHO_MAXIMO_MINIATURA
    ):
        return False
    destino.write_bytes(r.content)
    return True


def baixar_miniaturas(limite: int = MINIATURAS_POR_VARREDURA, pausa_s: float = 0.5) -> int:
    with session_scope() as session:
        pendentes = session.scalars(
            select(Descoberta)
            .where(Descoberta.miniatura_url != "", Descoberta.miniatura_arquivo == "")
            .order_by(Descoberta.ultima_vez_em.desc())
            .limit(limite)
        ).all()
        alvos = [(d.id, d.miniatura_url) for d in pendentes]
    pasta = pasta_miniaturas()
    feitas = 0
    for i, (descoberta_id, url) in enumerate(alvos):
        if i and pausa_s:
            time.sleep(pausa_s)
        destino = pasta / f"{descoberta_id}.jpg"
        if _baixar_miniatura(url, destino):
            feitas += 1
            with session_scope() as session:
                d = session.get(Descoberta, descoberta_id)
                if d is not None:
                    d.miniatura_arquivo = str(destino.relative_to(get_settings().data_dir))
    return feitas


# ---------------------------------------------------------------- varrer


def recuperar_presas() -> list[str]:
    limite = now() - VARREDURA_PRESA_APOS
    with session_scope() as session:
        presas = session.scalars(select(Varredura).where(Varredura.situacao == "rodando")).all()
        ids = []
        for v in presas:
            iniciada = v.iniciada_em if v.iniciada_em.tzinfo else v.iniciada_em.replace(tzinfo=UTC)
            if iniciada < limite or not _trava.locked():
                v.situacao = "erro"
                v.terminada_em = now()
                v.resultado = {**(v.resultado or {}),
                               "_erro": "interrompida (a fábrica foi fechada no meio)"}  # fmt: skip
                ids.append(v.id)
        return ids


def varrer(
    *,
    fontes_ids: list[str] | None = None,
    paises: tuple[str, ...] | list[str] = PAISES_PADRAO,
    origem: str = "manual",
    miniaturas: bool = True,
    rede: Rede | None = None,
    consultas: dict[str, list[str]] | None = None,
    todos_os_perfis: bool = False,
) -> dict[str, Any]:
    """Uma passada pelas fontes que funcionam (ou só pelas pedidas pelo nome, inclusive as
    instáveis). Devolve o resumo por fonte."""
    if not _trava.acquire(blocking=False):
        raise VarreduraError("Já há uma varredura rodando. Espere ela terminar (leva minutos).")
    try:
        recuperar_presas()
        escolhidas = F.que_funcionam()
        if fontes_ids:
            desconhecidas = set(fontes_ids) - {f.id for f in F.FONTES}
            if desconhecidas:
                raise VarreduraError(
                    f"Fonte desconhecida: {', '.join(sorted(desconhecidas))}. Veja a lista com "
                    "`fabrica inteligencia fontes`."
                )
            escolhidas = [f for f in F.FONTES if f.id in fontes_ids and f.coletar is not None]
        paises = [p.upper() for p in paises]
        with session_scope() as session:
            v = Varredura(origem=origem)
            session.add(v)
            session.flush()
            varredura_id = v.id
            perfis = perfis_para_varrer(session, todos=todos_os_perfis)
        nicho_do_grupo = {p["endereco"]: p.get("nicho", "") for p in perfis}
        resultado: dict[str, Any] = {}
        for fonte in escolhidas:
            for pais in paises:
                if pais not in fonte.paises:
                    continue
                chave = f"{fonte.id}:{pais}"
                ctx = F.Contexto(rede=rede or Rede(), perfis=perfis,
                                 consultas=consultas or {})  # fmt: skip
                inicio = time.monotonic()
                registro: dict[str, Any] = {"fonte": fonte.id, "pais": pais}
                try:
                    itens = fonte.coletar(ctx, pais)  # type: ignore[misc]
                    agora = now()
                    with session_scope() as session:
                        registro["itens"] = gravar(session, fonte.id, pais, itens,
                                                   varredura_id, agora, nicho_do_grupo)  # fmt: skip
                    registro["situacao"] = "ok" if itens else "vazia"
                    if fonte.id in ("cruvalytics-tiktok-shop", "echotik"):
                        nome = "Cruvalytics" if fonte.id != "echotik" else "EchoTik"
                        registro["perfis_candidatos_novos"] = candidatos_dos_rankings(
                            itens, pais, f"{nome} top 10 criadores {pais} (varredura)"
                        )
                except Barrado as exc:
                    registro.update(situacao="barrado", erro=str(exc))
                except PrecisaDeChave as exc:
                    registro.update(situacao="precisa_de_chave", erro=str(exc))
                except Exception as exc:  # noqa: BLE001 - uma fonte não derruba a varredura
                    motivo = get_settings().scrub(f"{type(exc).__name__}: {exc}")
                    registro.update(situacao="erro", erro=motivo[:400])
                registro["segundos"] = round(time.monotonic() - inicio, 1)
                registro["pedidos"] = len(ctx.rede.pedidos)
                if ctx.avisos:
                    registro["avisos"] = ctx.avisos[:15]
                if ctx.resultado_perfis:
                    registro["perfis"] = anotar_perfis(ctx.resultado_perfis, now())
                resultado[chave] = registro
                with session_scope() as session:
                    v = session.get(Varredura, varredura_id)
                    assert v is not None
                    v.resultado = dict(resultado)
        if miniaturas:
            try:
                resultado["_miniaturas"] = {"baixadas": baixar_miniaturas()}
            except Exception as exc:  # noqa: BLE001
                resultado["_miniaturas"] = {"erro": str(exc)[:200]}
        with session_scope() as session:
            v = session.get(Varredura, varredura_id)
            assert v is not None
            v.resultado = resultado
            v.terminada_em = now()
            ok = any(r.get("situacao") == "ok" for k, r in resultado.items() if ":" in k)
            v.situacao = "pronta" if ok else "erro"
            return varredura_dict(v)
    finally:
        _trava.release()


def rodando() -> bool:
    return _trava.locked()


def varredura_dict(v: Varredura) -> dict[str, Any]:
    def iso(x: datetime | None) -> str | None:
        if x is None:
            return None
        return (x if x.tzinfo else x.replace(tzinfo=UTC)).isoformat()

    return {
        "id": v.id, "iniciada_em": iso(v.iniciada_em), "terminada_em": iso(v.terminada_em),
        "situacao": v.situacao, "origem": v.origem, "resultado": v.resultado,
    }  # fmt: skip


def ultimas_varreduras(limite: int = 10) -> list[dict[str, Any]]:
    with session_scope() as session:
        lista = session.scalars(
            select(Varredura).order_by(Varredura.iniciada_em.desc()).limit(limite)
        ).all()
        return [varredura_dict(v) for v in lista]

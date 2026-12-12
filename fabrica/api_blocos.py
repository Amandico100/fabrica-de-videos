"""Rotas dos formatos de blocos (fatia F6): formato = um arquivo YAML; variação por eixos.

- GET  /api/blocos/formatos   — formatos (de fábrica e instalados), com entradas e erros de carga
- GET  /api/blocos/tipos      — tipos de bloco (construído ou não) e os campos que cada um aceita
- POST /api/blocos/plano      — formato + entradas -> plano conferido (não cria nada)
- POST /api/blocos/variacoes  — plano + n + semente -> N planos diferentes
- POST /api/blocos/trabalhos  — cria 1 trabalho ou um lote de N variações (receita `blocos`)

A criação passa pelo MESMO caminho de POST /api/trabalhos (`_pedido_do_trabalho` e
`_criar_um` de fabrica/api.py): padrões do projeto, tetos, trava de terceiros e procedência
não são repetidos aqui.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from fabrica import blocos as registro
from fabrica.blocos import modelos
from fabrica.blocos import plano as pl
from fabrica.blocos import variar as var

router = APIRouter()

# O que cada tipo usa do bloco (para o painel montar o formulário do bloco).
CAMPOS_POR_TIPO: dict[str, dict[str, Any]] = {
    "cartela_de_texto": {
        "precisa": ["texto.tela"],
        "aceita": ["fonte.material (foto ou vídeo de fundo, escurecido)", "estilo.fundo",
                   "estilo.legenda", "estilo.entrada", "estilo.posicao_texto",
                   "estilo.transicao", "estilo.camera", "sobreposicoes"],
    },
    "close_do_produto": {
        "precisa": ["fonte.material OU fonte.trecho OU fonte.tomadas OU elementos.produto"],
        "aceita": ["texto.tela", "estilo.camera", "estilo.legenda", "estilo.transicao",
                   "estilo.posicao_texto", "sobreposicoes"],
    },
    "b_roll": {
        "precisa": ["fonte.material OU fonte.trecho OU fonte.tomadas OU elementos.produto"],
        "aceita": ["texto.tela", "estilo.camera", "estilo.legenda", "estilo.transicao",
                   "estilo.posicao_texto", "sobreposicoes"],
    },
    "tela_de_aplicativo": {
        "precisa": ["fonte.material (gravação de tela) OU fonte.trecho"],
        "aceita": ["estilo.quadro", "estilo.fundo", "texto.tela", "estilo.legenda",
                   "estilo.transicao", "sobreposicoes"],
    },
    "antes_e_depois": {
        "precisa": ["fonte.material com 2 arquivos: [antes, depois]"],
        "aceita": ["estilo.comparacao", "estilo.legenda", "estilo.transicao", "texto.tela",
                   "sobreposicoes"],
    },
    "fala_para_camera": {
        "precisa": ["fonte.tomadas OU fonte.trecho do vídeo de origem (de lá vêm o movimento "
                    "e a fala)", "o personagem (elementos.personagem ou o do trabalho)"],
        "aceita": ["elementos.produto", "elementos.cenario", "elementos.roupa", "texto.tela",
                   "estilo.transicao", "instrucao", "revisar"],
    },
    "produto_na_mao": {
        "precisa": ["fonte.tomadas OU fonte.trecho do vídeo de origem", "elementos.produto",
                    "o personagem (elementos.personagem ou o do trabalho)"],
        "aceita": ["elementos.cenario", "elementos.roupa", "texto.tela", "estilo.transicao",
                   "instrucao", "revisar"],
    },
    "cena_gerada": {
        "precisa": ["fonte.roteiro"],
        "aceita": ["elementos.personagem", "elementos.cenario", "texto.tela",
                   "estilo.transicao"],
    },
}  # fmt: skip


def _nucleo() -> Any:
    """fabrica/api.py, importado na hora (ele inclui este arquivo no fim dele), com a receita
    `blocos` já registrada (fabrica/receitas_blocos.py, carregado pelo formatos.py)."""
    from fabrica import api, formatos

    formatos.carregar_receitas_extras()
    return api


def _erro(exc: Exception) -> HTTPException:
    erros = getattr(exc, "erros", None) or [str(exc)]
    return HTTPException(400, str(exc) if len(erros) > 1 else str(exc).strip("'\""))


# ------------------------------------------------------------------ leitura


@router.get("/api/blocos/formatos")
def listar_formatos() -> list[dict[str, Any]]:
    """Todos os formatos de blocos; arquivo com erro aparece com `valido: false` e `erro`."""
    return [f.publico() for f in modelos.carregar()]


@router.get("/api/blocos/tipos")
def listar_tipos() -> dict[str, Any]:
    from fabrica.media import estilos_loja

    tipos = [t | {"campos": CAMPOS_POR_TIPO.get(t["id"], {"precisa": [], "aceita": []})}
             for t in registro.lista_publica()]  # fmt: skip
    return {
        "tipos": tipos,
        "opcoes": {
            "legenda": list(estilos_loja.ESTILOS), "transicao": list(pl.TRANSICOES),
            "camera": list(pl.CAMERAS), "entrada": list(pl.ENTRADAS),
            "quadro": list(pl.QUADROS), "comparacao": list(pl.COMPARACOES),
            "posicao": list(pl.POSICOES), "posicao_texto": list(pl.POSICOES_TEXTO),
            "qualidade": list(pl.QUALIDADES),
        },
        "eixos_de_variacao": list(var.CHAVES_EIXOS),
        "tipos_de_entrada": dict(modelos.TIPOS_DE_ENTRADA),
        "limites": {"blocos_max": pl.BLOCOS_MAX, "duracao_min_s": pl.DURACAO_MIN_S,
                    "duracao_max_s": pl.DURACAO_MAX_S, "total_max_s": pl.TOTAL_MAX_S,
                    "variacoes_max": var.MAX_VARIACOES},
    }  # fmt: skip


# ------------------------------------------------------------------ plano


class PedidoPlano(BaseModel):
    formato: str = Field(min_length=1)
    entradas: dict[str, Any] = Field(default_factory=dict)
    projeto: str | None = None  # com projeto: o motor confere os arquivos e estima o custo
    fonte_id: str | None = None


def _plano_do_formato(formato_id: str, entradas: dict[str, Any]
                      ) -> tuple[dict[str, Any], str | None]:  # fmt: skip
    try:
        formato = modelos.obter(formato_id)
        return modelos.montar_plano(formato, entradas), modelos.fonte_das_entradas(formato,
                                                                                   entradas)
    except modelos.FormatoInvalido as exc:
        raise _erro(exc) from exc


def _estimativa(plano: dict[str, Any], pendentes: list[str], projeto: str | None,
                fonte_id: str | None) -> dict[str, Any]:  # fmt: skip
    """Custo previsto. Só tipos grátis: R$ 0 calculado. Com projeto, o motor confere os
    arquivos e faz a conta de verdade (nada fica gravado)."""
    tipos = pl.tipos_usados(pl.normalizar(plano, exigir_construidos=False))
    gratis = all(registro.obter(t).gratis for t in tipos)
    local: dict[str, Any] = (
        {"calculada": True, "usd": 0.0, "brl": 0.0, "marca": "calculado", "fonte": "tipos",
         "texto": "R$ 0,00 🧮: montagem nesta máquina, sem placa nem serviço pago"}
        if gratis else
        {"calculada": False, "marca": "estimado", "fonte": "tipos",
         "texto": "tem bloco animado (placa alugada): o custo sai quando o plano for criado "
         "num projeto"}
    )  # fmt: skip
    if pendentes:
        local["texto"] += f" (ainda não construído: {', '.join(pendentes)})"
        return local
    if not projeto and not fonte_id:
        return local
    api = _nucleo()
    corpo = api.NovoTrabalho(projeto=projeto, fonte_id=fonte_id, receita="blocos",
                             params={"plano": plano}, iniciar=False)  # fmt: skip
    try:
        motor = api.estimar_trabalho(corpo)
    except HTTPException as exc:
        return local | {"conferencia": {"ok": False, "erro": str(exc.detail)}}
    return {"calculada": True, "fonte": "motor", "usd": motor.get("total_usd", 0.0),
            "marca": "calculado", "texto": local["texto"] if gratis else "",
            "conferencia": {"ok": True}, "motor": motor}  # fmt: skip


@router.post("/api/blocos/plano")
def montar_plano(body: PedidoPlano) -> dict[str, Any]:
    """Formato + entradas -> plano conferido na forma (não cria nada). Erro: 400 com todos os
    problemas juntos."""
    plano, fonte = _plano_do_formato(body.formato, body.entradas)
    fonte = body.fonte_id or fonte
    pendentes = modelos.pendentes(plano)
    normal = pl.normalizar(plano, exigir_construidos=False)
    return {
        "formato": body.formato, "plano": plano, "fonte_id": fonte,
        "pendentes": pendentes, "pronto_para_criar": not pendentes,
        "duracao_s": pl.duracao_total(normal), "blocos": [b["id"] for b in normal["blocos"]],
        "combinacoes": var.combinacoes(plano),
        "estimativa": _estimativa(plano, pendentes, body.projeto, fonte),
    }  # fmt: skip


class PedidoEstimarPlano(BaseModel):
    plano: dict[str, Any] | str
    projeto: str | None = None
    fonte_id: str | None = None


def _resumo_do_plano(plano: dict[str, Any], projeto: str | None, fonte_id: str | None
                     ) -> dict[str, Any]:  # fmt: skip
    pendentes = modelos.pendentes(plano)
    normal = pl.normalizar(plano, exigir_construidos=False)
    return {"pendentes": pendentes, "pronto_para_criar": not pendentes,
            "duracao_s": pl.duracao_total(normal), "blocos": [b["id"] for b in normal["blocos"]],
            "estimativa": _estimativa(plano, pendentes, projeto, fonte_id)}  # fmt: skip


@router.post("/api/blocos/estimar")
def estimar_plano(body: PedidoEstimarPlano) -> dict[str, Any]:
    """Plano pronto (ex.: o rascunho do decompositor depois de editado) -> duração e custo
    previsto. Não cria nada."""
    try:
        plano = pl.ler(body.plano)
        return _resumo_do_plano(plano, body.projeto, body.fonte_id)
    except pl.PlanoInvalido as exc:
        raise _erro(exc) from exc


# ------------------------------------------------------------------ decompositor (F5)

# Tipos que fazem sentido para UMA tomada do vídeo de origem (o painel deixa trocar entre eles).
TIPOS_DA_TOMADA = ("fala_para_camera", "produto_na_mao", "close_do_produto", "b_roll")


class PedidoDecompor(BaseModel):
    tomadas: list[int] | None = None
    produto: str | None = None
    qualidade: str | None = None


@router.post("/api/fontes/{source_id}/plano-de-blocos")
def plano_de_blocos(source_id: str, body: PedidoDecompor | None = None) -> dict[str, Any]:
    """Vídeo de origem -> rascunho de plano de blocos (uma tomada = um bloco), com `revisar`
    (confiança e aviso) em cada bloco para o dono conferir. Nada pago, nada medido de novo,
    nada criado."""
    from fabrica.blocos import decompor as dec
    from fabrica.db import Source, session_scope

    pedido = body or PedidoDecompor()
    if pedido.qualidade is not None and pedido.qualidade not in pl.QUALIDADES:
        raise HTTPException(400, f"qualidade '{pedido.qualidade}' não existe: use "
                            f"{', '.join(pl.QUALIDADES)}")  # fmt: skip
    with session_scope() as session:
        source = session.get(Source, source_id)
        if source is None:
            raise HTTPException(404, "vídeo de origem não encontrado; confira se ele ainda está "
                                "no projeto")  # fmt: skip
        try:
            plano = dec.decompor(session, source, tomadas=pedido.tomadas or None,
                                 produto=pedido.produto, qualidade=pedido.qualidade)  # fmt: skip
        except ValueError as exc:
            raise _erro(exc) from exc
        tem_transcricao = dec.transcricao_guardada(session, source) is not None
        projeto_id = source.project_id
    tipos = [{"id": t["id"], "nome": t["nome"], "construido": t["construido"],
              "gratis": t["gratis"]}
             for t in registro.lista_publica() if t["id"] in TIPOS_DA_TOMADA]  # fmt: skip
    return {"fonte_id": source_id, "projeto_id": projeto_id, "plano": plano,
            "tipos_permitidos": tipos, "tem_transcricao": tem_transcricao,
            **_resumo_do_plano(plano, None, source_id)}  # fmt: skip


# ------------------------------------------------------------------ variações


class PedidoVariacoes(BaseModel):
    plano: dict[str, Any] | str
    n: int = Field(default=3, ge=1, le=var.MAX_VARIACOES)
    semente: int | None = None
    mesma_cara: bool | None = None


def _variacoes(plano: Any, n: int, semente: int | None, mesma_cara: bool | None
               ) -> list[dict[str, Any]]:  # fmt: skip
    try:
        return var.variar(plano, n, semente, mesma_cara=mesma_cara)
    except pl.PlanoInvalido as exc:
        raise _erro(exc) from exc


@router.post("/api/blocos/variacoes")
def variacoes(body: PedidoVariacoes) -> dict[str, Any]:
    planos = _variacoes(body.plano, body.n, body.semente, body.mesma_cara)
    primeira = planos[0]["variacao"]
    return {"semente": primeira["semente"], "n": len(planos),
            "combinacoes": primeira["combinacoes"], "mesma_cara": primeira["mesma_cara"],
            "planos": planos}  # fmt: skip


# ------------------------------------------------------------------ criar


class PedidoTrabalhos(BaseModel):
    projeto: str | None = None
    fonte_id: str | None = None
    formato: str | None = None
    entradas: dict[str, Any] = Field(default_factory=dict)
    plano: dict[str, Any] | str | None = None
    n: int = Field(default=1, ge=1, le=var.MAX_VARIACOES)
    semente: int | None = None
    mesma_cara: bool | None = None
    qualidade: str | None = None  # rascunho | padrao | maximo (vale para o plano todo)
    modo: str = "normal"
    provedores: dict[str, str] = Field(default_factory=dict)
    usar_padroes: bool = True
    iniciar: bool = True


@router.post("/api/blocos/trabalhos", status_code=201)
def criar_trabalhos(body: PedidoTrabalhos) -> dict[str, Any]:
    """1 trabalho (n = 1) ou um lote de N variações (mesmo `lote` nos parâmetros, como as
    versões de POST /api/trabalhos). Tudo ou nada: se uma versão for recusada, nenhuma fica."""
    from fabrica.db import Job, new_id, session_scope

    if (body.formato is None) == (body.plano is None):
        raise HTTPException(400, "mande o formato (com as entradas) OU o plano pronto")
    fonte_id = body.fonte_id
    if body.formato is not None:
        plano, fonte = _plano_do_formato(body.formato, body.entradas)
        fonte_id = fonte_id or fonte
    else:
        try:
            plano = pl.ler(body.plano)
        except pl.PlanoInvalido as exc:
            raise _erro(exc) from exc
    if body.qualidade is not None:
        if body.qualidade not in pl.QUALIDADES:
            raise HTTPException(400, f"qualidade '{body.qualidade}' não existe: use "
                                f"{', '.join(pl.QUALIDADES)}")  # fmt: skip
        plano = dict(plano)
        plano["global"] = dict(plano.get("global") or {}) | {"qualidade": body.qualidade}
    if body.n > 1:
        planos = _variacoes(plano, body.n, body.semente, body.mesma_cara)
    else:
        try:
            pl.normalizar(plano, exigir_construidos=False)
        except pl.PlanoInvalido as exc:
            raise _erro(exc) from exc
        planos = [plano]
    api = _nucleo()
    lote = new_id("lote") if len(planos) > 1 else None
    job_ids: list[str] = []
    with session_scope() as session:
        for i, um in enumerate(planos, start=1):
            corpo = api.NovoTrabalho(
                fonte_id=fonte_id, projeto=body.projeto, receita="blocos", modo=body.modo,
                params={"plano": um}, provedores=body.provedores,
                usar_padroes=body.usar_padroes, iniciar=body.iniciar,
            )  # fmt: skip
            project_id, source, params, _versoes, juncao = api._pedido_do_trabalho(session,
                                                                                    corpo)
            if lote:
                params |= {"lote": lote, "versao_lote": i, "versoes": len(planos)}
            job = api._criar_um(session, corpo, project_id, source, params, juncao)
            session.flush()
            job_ids.append(job.id)
    if body.iniciar:
        for job_id in job_ids:
            api.runner.submit(job_id)
    with session_scope() as session:
        primeiro = session.get(Job, job_ids[0])
        detalhe = api._job_detail(session, primeiro)
        avisos = list((primeiro.padroes or {}).get("avisos", []))
    return detalhe | {
        "avisos": avisos, "lote_id": lote, "trabalhos": job_ids,
        "variacoes": [p.get("variacao") for p in planos],
    }  # fmt: skip

"""Vendas e comissões de afiliado: arquivo de relatório (CSV) e, na Shopee, a API oficial.

O que foi confirmado (2026-12-11):
- Shopee: existe a "Open API" do afiliado (GraphQL em ``open-api.affiliate.shopee.com.br``,
  App ID e senha gerados pelo próprio afiliado no painel, em "Open API"; assinatura
  SHA256). Confirmado pela central de ajuda da Shopee (Singapura) e por fontes secundárias;
  a documentação brasileira não abriu. A consulta ``conversionReport`` abaixo segue os nomes
  de campo das fontes secundárias e NÃO foi testada contra a API real.
- TikTok Shop (afiliado): API só para "parceiro" aprovado no Partner Center; no Brasil não
  confirmado. Caminho: baixar o relatório no painel do afiliado e importar aqui.
- Mercado Livre (afiliados): não achei API pública de comissões. Caminho: relatório (CSV).

O importador reconhece as colunas pelos nomes mais comuns em português e inglês; o que não
reconhecer, diz em português quais colunas faltaram.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import time
import unicodedata
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from fabrica.db import Project
from fabrica.integracoes import segredos
from fabrica.integracoes.base import IntegracaoErro, Transporte, resposta_json, transporte_real
from fabrica.integracoes.modelos import Publicacao, VendaAfiliado
from fabrica.services import ServiceError

PLATAFORMAS = ("shopee", "tiktok_shop", "mercado_livre", "outra")

COLUNAS: dict[str, tuple[str, ...]] = {
    "pedido": ("id do pedido", "numero do pedido", "n do pedido", "pedido", "order id",
               "order_id", "id pedido", "codigo do pedido"),
    "produto": ("nome do item", "nome do produto", "produto", "item name", "product name",
                "titulo do produto", "titulo", "anuncio"),
    "produto_id": ("id do item", "id do produto", "item id", "product id", "sku", "id item"),
    "data": ("horario do pedido", "data do pedido", "hora do pedido", "data da compra",
             "horario da compra", "order time", "purchase time", "created time", "data"),
    "valor": ("valor de compra", "valor da compra", "valor do pedido", "valor da venda",
              "preco do item", "preco", "gmv", "purchase value", "order amount", "valor",
              "valor (r$)"),
    "comissao": ("comissao total", "comissao total do pedido", "comissao liquida do afiliado",
                 "comissao do afiliado", "comissao estimada", "comissao liquida", "comissao",
                 "total commission", "estimated commission", "commission",
                 "comissao (r$)"),
    "situacao": ("status do pedido", "status da comissao", "situacao", "status",
                 "order status"),
    "sub_id": ("sub_id1", "sub_id", "sub id", "subid", "sub id 1", "utm_content", "utm content"),
    "conteudo": ("id do conteudo", "id do video", "link do conteudo", "link do video",
                 "content id", "video id", "content link", "conteudo"),
}  # fmt: skip


def _norm(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    texto = re.sub(r"\([^)]*\)", " ", texto)  # "Valor de Compra(R$)" -> "valor de compra"
    return " ".join(texto.lower().replace("_", " ").replace("º", "").split()).strip(" :")


def _numero(texto: Any) -> float | None:
    if texto is None:
        return None
    if isinstance(texto, int | float):
        return float(texto)
    t = str(texto).strip().replace("R$", "").replace("BRL", "").replace(" ", "")
    if not t or t in ("-", "--"):
        return None
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") \
            else t.replace(",", "")  # fmt: skip
    elif "," in t:
        t = t.replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", t):
        # ponto seguido de exatamente 3 dígitos é milhar ("R$ 1.500" = mil e quinhentos), a
        # mesma regra da inteligência (fabrica.inteligencia.fontes.numero)
        t = t.replace(".", "")
    try:
        return round(float(t), 2)
    except ValueError:
        return None


_FORMATOS_DATA = ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S",
                  "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M",
                  "%d-%m-%Y %H:%M:%S", "%d-%m-%Y")  # fmt: skip


def _data(texto: Any) -> datetime | None:
    if not texto:
        return None
    t = str(texto).strip()
    if t.isdigit() and len(t) >= 10:
        return datetime.fromtimestamp(int(t[:10]), UTC)
    try:
        d = datetime.fromisoformat(t.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=UTC)
    except ValueError:
        pass
    for formato in _FORMATOS_DATA:
        try:
            return datetime.strptime(t, formato).replace(tzinfo=UTC)
        except ValueError:
            continue
    return None


# Situação do pedido -> tipo da comissão. Só "confirmada" é dinheiro; "cancelada" não conta;
# o resto (pendente, em análise, sem situação) é estimativa.
_CANCELADA = ("cancel", "devolv", "reembols", "estorn", "refund", "invalid", "fraud",
              "rejeit", "recusad", "expir", "failed")  # fmt: skip
_PENDENTE = ("pendent", "pending", "unpaid", "nao pag", "aguard", "analise", "process",
             "em transito", "a pagar")  # fmt: skip
_CONFIRMADA = ("conclu", "complet", "pago", "paid", "liquidad", "settled", "aprovad",
               "approved", "validad", "entregue", "delivered", "finaliz")  # fmt: skip


def tipo_da_comissao(situacao: str, *, estimada: bool = False) -> str:
    """'confirmada' | 'pendente' | 'cancelada' a partir do que a plataforma escreveu."""
    texto = _norm(situacao)
    if any(p in texto for p in _CANCELADA):
        return "cancelada"
    if estimada or any(p in texto for p in _PENDENTE):
        return "pendente"
    if any(p in texto for p in _CONFIRMADA):
        return "confirmada"
    return "pendente"


def _ler_texto(conteudo: bytes) -> str:
    if conteudo[:2] == b"PK":
        raise ServiceError("esse arquivo é planilha do Excel (.xlsx): abra no Excel ou no Google "
                           "Planilhas e salve como CSV, depois importe de novo")  # fmt: skip
    for codificacao in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return conteudo.decode(codificacao)
        except UnicodeDecodeError:
            continue
    return conteudo.decode("utf-8", errors="replace")


def mapear_colunas(cabecalho: list[str]) -> dict[str, str]:
    """{campo nosso: nome da coluna no arquivo}. A primeira coluna que bater vence."""
    normalizadas = {_norm(c): c for c in cabecalho}
    mapa: dict[str, str] = {}
    for campo, nomes in COLUNAS.items():
        for nome in map(_norm, nomes):
            if nome in normalizadas and normalizadas[nome] not in mapa.values():
                mapa[campo] = normalizadas[nome]
                break
    return mapa


def _publicacao_da_venda(session: Session, project_id: str, sub_id: str, conteudo: str
                         ) -> Publicacao | None:  # fmt: skip
    pistas = [p for p in (sub_id or "").replace("-", " ").split() if len(p) >= 4]
    if conteudo:
        pistas.append(conteudo.strip())
    for pista in pistas:
        pub = session.scalar(select(Publicacao).where(
            Publicacao.project_id == project_id,
            or_(Publicacao.id == pista, Publicacao.job_id == pista,
                Publicacao.id_externo == pista, Publicacao.endereco == pista)))  # fmt: skip
        if pub is not None:
            return pub
        if pista.startswith("http"):
            from fabrica.integracoes.servico import id_do_endereco

            ident = id_do_endereco(pista)
            if ident:
                pub = session.scalar(select(Publicacao).where(
                    Publicacao.project_id == project_id, Publicacao.id_externo == ident))
                if pub is not None:
                    return pub
    return None


def _gravar(session: Session, project: Project, plataforma: str, linha: dict[str, Any],
            origem: str, arquivo: str) -> str:  # fmt: skip
    """Grava (ou atualiza) uma venda. Devolve 'nova' | 'atualizada'."""
    chave = "|".join(str(linha.get(c) or "") for c in ("pedido", "produto_id", "produto"))
    if not linha.get("pedido"):
        chave = hashlib.sha256(json.dumps(linha, sort_keys=True, default=str).encode()
                               ).hexdigest()[:24]  # fmt: skip
    venda = session.scalar(select(VendaAfiliado).where(
        VendaAfiliado.project_id == project.id, VendaAfiliado.plataforma == plataforma,
        VendaAfiliado.chave == chave))  # fmt: skip
    nova = venda is None
    if venda is None:
        venda = VendaAfiliado(project_id=project.id, plataforma=plataforma, chave=chave)
        session.add(venda)
    venda.pedido = str(linha.get("pedido") or "")
    venda.produto = str(linha.get("produto") or "")[:500]
    venda.data = linha.get("data")
    venda.valor_brl = linha.get("valor")
    venda.comissao_brl = linha.get("comissao")
    venda.comissao_estimada = bool(linha.get("comissao_estimada"))
    venda.situacao = str(linha.get("situacao") or "")[:80]
    venda.sub_id = str(linha.get("sub_id") or "")[:200]
    venda.conteudo = str(linha.get("conteudo") or "")[:500]
    venda.origem, venda.arquivo = origem, arquivo[:200]
    pub = _publicacao_da_venda(session, project.id, venda.sub_id, venda.conteudo)
    if pub is not None:
        venda.publicacao_id = pub.id
        venda.oferta_id = pub.oferta_id
    session.flush()
    return "nova" if nova else "atualizada"


def importar_csv(session: Session, project: Project, plataforma: str, conteudo: bytes,
                 nome_arquivo: str = "") -> dict[str, Any]:  # fmt: skip
    if plataforma not in PLATAFORMAS:
        raise ServiceError(f"plataforma inválida '{plataforma}' (use: {', '.join(PLATAFORMAS)})")
    texto = _ler_texto(conteudo)
    amostra = texto[:4096]
    try:
        dialeto = csv.Sniffer().sniff(amostra, delimiters=",;\t")
    except csv.Error:
        dialeto = csv.excel
    leitor = csv.DictReader(io.StringIO(texto), dialect=dialeto)
    try:
        cabecalho = leitor.fieldnames or []
    except csv.Error as exc:
        raise _csv_quebrado(exc, 1) from None
    mapa = mapear_colunas(cabecalho)
    if "comissao" not in mapa and "valor" not in mapa:
        raise ServiceError(
            "não achei a coluna de comissão nem a de valor no arquivo. Colunas que vieram: "
            f"{', '.join(cabecalho[:15]) or '(nenhuma)'}. Baixe o relatório de pedidos/"
            "comissões da plataforma (CSV) e tente de novo."
        )
    resultado = {"novas": 0, "atualizadas": 0, "ignoradas": 0, "ligadas_a_video": 0,
                 "colunas_reconhecidas": mapa,
                 "colunas_que_faltaram": sorted(set(COLUNAS) - set(mapa))}  # fmt: skip
    estimada = "estimad" in _norm(mapa.get("comissao", "")) or "estimated" in _norm(
        mapa.get("comissao", ""))  # fmt: skip
    resultado["comissao_estimada"] = estimada
    linhas = iter(leitor)
    while True:
        try:
            bruta = next(linhas)
        except StopIteration:
            break
        except csv.Error as exc:
            raise _csv_quebrado(exc, leitor.line_num) from None
        linha: dict[str, Any] = {campo: (bruta.get(coluna) or "").strip()
                                 for campo, coluna in mapa.items()}  # fmt: skip
        linha["valor"] = _numero(linha.get("valor"))
        linha["comissao"] = _numero(linha.get("comissao"))
        linha["comissao_estimada"] = estimada
        linha["data"] = _data(linha.get("data"))
        if linha["valor"] is None and linha["comissao"] is None:
            resultado["ignoradas"] += 1
            continue
        estado = _gravar(session, project, plataforma, linha, "arquivo", nome_arquivo)
        resultado["novas" if estado == "nova" else "atualizadas"] += 1
    resultado["ligadas_a_video"] = len(list(session.scalars(select(VendaAfiliado.id).where(
        VendaAfiliado.project_id == project.id, VendaAfiliado.plataforma == plataforma,
        VendaAfiliado.publicacao_id.is_not(None)))))  # fmt: skip
    return resultado


def _csv_quebrado(exc: Exception, linha: int) -> ServiceError:
    return ServiceError(
        f"o arquivo tem uma linha quebrada (perto da linha {linha}): {str(exc)[:120]}. Baixe "
        "o relatório de novo pela plataforma, em CSV, sem abrir e salvar no Excel, e importe "
        "outra vez."
    )


def religar(session: Session, project: Project) -> int:
    """Tenta ligar a vídeos as vendas que chegaram antes do link do vídeo ser colado."""
    ligadas = 0
    for venda in session.scalars(select(VendaAfiliado).where(
            VendaAfiliado.project_id == project.id, VendaAfiliado.publicacao_id.is_(None))):
        pub = _publicacao_da_venda(session, project.id, venda.sub_id, venda.conteudo)
        if pub is not None:
            venda.publicacao_id, venda.oferta_id = pub.id, pub.oferta_id
            ligadas += 1
    session.flush()
    return ligadas


def listar(session: Session, project: Project, limite: int = 500) -> list[dict[str, Any]]:
    vendas = session.scalars(select(VendaAfiliado).where(VendaAfiliado.project_id == project.id)
                             .order_by(VendaAfiliado.data.desc()).limit(limite))  # fmt: skip
    return [{"id": v.id, "plataforma": v.plataforma, "pedido": v.pedido, "produto": v.produto,
             "data": v.data.isoformat() if v.data else None, "valor_brl": v.valor_brl,
             "comissao_brl": v.comissao_brl, "situacao": v.situacao,
             "tipo_comissao": tipo_da_comissao(v.situacao, estimada=bool(v.comissao_estimada)),
             "sub_id": v.sub_id,
             "conteudo": v.conteudo, "publicacao_id": v.publicacao_id, "origem": v.origem}
            for v in vendas]  # fmt: skip


# ---------------------------------------------------------------- Shopee (API oficial)

SHOPEE_URL = "https://open-api.affiliate.shopee.com.br/graphql"
_CONSULTA = """{ conversionReport(purchaseTimeStart: %d, purchaseTimeEnd: %d, limit: 500%s) {
 nodes { purchaseTime conversionId totalCommission utmContent
  orders { orderId orderStatus items { itemId itemName actualAmount itemTotalCommission } } }
 pageInfo { hasNextPage scrollId } } }"""


def _assinatura(app_id: str, segredo: str, carimbo: int, corpo: str) -> str:
    base = f"{app_id}{carimbo}{corpo}{segredo}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def sincronizar_shopee(session: Session, project: Project, *, desde: datetime,
                       ate: datetime | None = None, transporte: Transporte | None = None
                       ) -> dict[str, Any]:  # fmt: skip
    app_id = segredos.chave("SHOPEE_AFILIADO_APP_ID")
    segredo = segredos.chave("SHOPEE_AFILIADO_SECRET")
    if not app_id or not segredo:
        raise IntegracaoErro(
            "Falta a chave da Shopee: no painel de afiliado da Shopee, abra 'Open API', gere o "
            "App ID e a senha e cole no .env como SHOPEE_AFILIADO_APP_ID=... e "
            "SHOPEE_AFILIADO_SECRET=... (ou importe o relatório CSV pelo painel)."
        )
    http = transporte or transporte_real
    ate = ate or datetime.now(UTC)
    resultado = {"novas": 0, "atualizadas": 0, "paginas": 0}
    rolagem = ""
    for _ in range(50):
        extra = f', scrollId: "{rolagem}"' if rolagem else ""
        consulta = _CONSULTA % (int(desde.timestamp()), int(ate.timestamp()), extra)
        corpo = json.dumps({"query": consulta}, separators=(",", ":"))
        carimbo = int(time.time())
        cabecalho = {"Content-Type": "application/json",
                     "Authorization": f"SHA256 Credential={app_id}, Timestamp={carimbo}, "
                                      f"Signature={_assinatura(app_id, segredo, carimbo, corpo)}"}
        dados = resposta_json(http("POST", SHOPEE_URL, headers=cabecalho, content=corpo),
                              "A Shopee")  # fmt: skip
        if dados.get("errors"):
            erro = dados["errors"][0]
            raise IntegracaoErro(f"a Shopee recusou a consulta: {erro.get('message', erro)}")
        relatorio = ((dados.get("data") or {}).get("conversionReport") or {})
        resultado["paginas"] += 1
        for no in relatorio.get("nodes") or []:
            for pedido in no.get("orders") or []:
                for item in pedido.get("items") or []:
                    linha = {
                        "pedido": pedido.get("orderId"), "produto_id": item.get("itemId"),
                        "produto": item.get("itemName"),
                        "data": _data(no.get("purchaseTime")),
                        "valor": _numero(item.get("actualAmount")),
                        "comissao": _numero(item.get("itemTotalCommission")),
                        "situacao": pedido.get("orderStatus"),
                        "sub_id": no.get("utmContent") or "", "conteudo": "",
                    }  # fmt: skip
                    estado = _gravar(session, project, "shopee", linha, "api", "open-api")
                    resultado["novas" if estado == "nova" else "atualizadas"] += 1
        pagina = relatorio.get("pageInfo") or {}
        rolagem = str(pagina.get("scrollId") or "")
        if not pagina.get("hasNextPage") or not rolagem:
            break
    return resultado

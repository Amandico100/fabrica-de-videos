"""`fabrica blocos ...`: formatos de blocos pela linha de comando (fatia F6)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from fabrica import blocos as registro
from fabrica.blocos import modelos
from fabrica.blocos import plano as pl
from fabrica.blocos import variar as var

app = typer.Typer(no_args_is_help=True,
                  help="Formatos de blocos: um arquivo YAML por formato, variação por eixos.")


def _say(texto: str = "") -> None:
    typer.echo(texto)


def _fail(mensagem: str) -> None:
    typer.secho(mensagem, fg=typer.colors.RED, err=True)
    raise typer.Exit(1)


def _entradas(pares: list[str] | None) -> dict[str, str]:
    saida: dict[str, str] = {}
    for par in pares or []:
        chave, sinal, valor = par.partition("=")
        if not sinal or not chave.strip():
            _fail(f"entrada '{par}': use chave=valor (ex.: --entrada gancho=\"Olha isso\")")
        saida[chave.strip()] = valor.strip()
    return saida


def _ler_json(caminho: Path) -> dict:
    try:
        return pl.ler(caminho.read_text(encoding="utf-8"))
    except OSError:
        _fail(f"não achei o arquivo '{caminho}'")
    except pl.PlanoInvalido as exc:
        _fail(str(exc))
    raise AssertionError  # nunca chega aqui


def _plano(formato_id: str | None, entradas: dict[str, str], arquivo: Path | None
           ) -> tuple[dict, str | None]:  # fmt: skip
    if (formato_id is None) == (arquivo is None):
        _fail("use --formato (com --entrada) OU --plano arquivo.json")
    if arquivo is not None:
        return _ler_json(arquivo), None
    try:
        formato = modelos.obter(formato_id or "")
        return (modelos.montar_plano(formato, entradas),
                modelos.fonte_das_entradas(formato, entradas))
    except modelos.FormatoInvalido as exc:
        _fail(str(exc))
    raise AssertionError


@app.command("formatos")
def formatos() -> None:
    """Lista os formatos (de fábrica e os instalados na pasta de dados/formatos)."""
    for formato in modelos.carregar():
        if not formato.valido:
            typer.secho(f"  {formato.arquivo:<28} COM ERRO: {formato.erro}", fg=typer.colors.RED)
            continue
        info = formato.publico()
        marca = "pronto" if info["pronto"] else "usa bloco ainda não construído"
        _say(f"  {formato.id:<24} {formato.nome}  ({formato.origem}, {marca}, "
             f"~{info['duracao_aprox_s']:g} s)")  # fmt: skip
        for e in formato.entradas:
            obrig = "obrigatória" if e.obrigatoria else "opcional"
            exemplo = f"  ex.: {e.exemplo}" if e.exemplo not in (None, "") else ""
            _say(f"      {e.id:<16} {e.rotulo} [{e.tipo}, {obrig}]{exemplo}")
    _say(f"\nInstale um formato novo pondo o .yaml em {modelos.pastas()[1][0]}")


@app.command("tipos")
def tipos() -> None:
    """Lista os tipos de bloco e se já funcionam."""
    for tipo in registro.tipos():
        situacao = "funciona" if tipo.construido else "ainda não construído"
        custo = "grátis" if tipo.gratis else "placa alugada"
        _say(f"  {tipo.id:<20} {tipo.nome} ({situacao}, {custo}): {tipo.descricao}")


@app.command("plano")
def plano(
    formato: Annotated[str, typer.Argument(help="Id do formato (veja 'fabrica blocos formatos')")],
    entrada: Annotated[list[str] | None, typer.Option("--entrada", "-e",
                                                      help="chave=valor (repita)")] = None,
    salvar: Annotated[Path | None, typer.Option("--salvar", help="Grava o plano em JSON")] = None,
) -> None:
    """Monta o plano de um formato com as suas entradas (não cria nada)."""
    montado, fonte = _plano(formato, _entradas(entrada), None)
    normal = pl.normalizar(montado, exigir_construidos=False)
    _say(f"Plano '{formato}': {len(normal['blocos'])} blocos, {pl.duracao_total(normal):g} s; "
         f"{var.combinacoes(montado)} combinações de variação.")  # fmt: skip
    for b in normal["blocos"]:
        _say(f"  {b['id']:<16} {b['tipo']:<20} {b['duracao_s']:g} s  {b['texto']['tela']}")
    pendentes = modelos.pendentes(montado)
    if pendentes:
        typer.secho(f"  Aviso: ainda não construído: {', '.join(pendentes)}",
                    fg=typer.colors.YELLOW)  # fmt: skip
    if fonte:
        _say(f"  Vídeo de origem: {fonte}")
    if salvar is not None:
        salvar.write_text(json.dumps(montado, ensure_ascii=False, indent=2), encoding="utf-8")
        _say(f"Plano salvo em {salvar}")


@app.command("decompor")
def decompor(
    fonte: Annotated[str, typer.Argument(help="Vídeo de origem (src_...)")],
    tomadas: Annotated[str | None, typer.Option("--tomadas",
                                                help="Só estas tomadas, ex.: 2,3,4")] = None,
    produto: Annotated[str | None, typer.Option("--produto",
                                                help="Oferta ou referência de produto")] = None,
    qualidade: Annotated[str | None, typer.Option("--qualidade",
                                                  help="rascunho, padrao ou maximo")] = None,
    salvar: Annotated[Path | None, typer.Option("--salvar", help="Grava o plano em JSON")] = None,
) -> None:
    """Sugere um plano de blocos a partir do vídeo de origem (uma tomada = um bloco).
    Nada pago e nada criado: confira os avisos e depois crie com 'fabrica blocos criar --plano'."""
    from fabrica import services
    from fabrica.blocos import decompor as dec
    from fabrica.db import session_scope

    indices: list[int] | None = None
    if tomadas:
        try:
            indices = [int(t) for t in tomadas.replace(";", ",").split(",") if t.strip()]
        except ValueError:
            _fail(f"--tomadas '{tomadas}': use os números das tomadas separados por vírgula, "
                  "ex.: 2,3,4")  # fmt: skip
    if qualidade is not None and qualidade not in pl.QUALIDADES:
        _fail(f"--qualidade '{qualidade}' não existe: use {', '.join(pl.QUALIDADES)}")
    try:
        with session_scope() as session:
            source = services.get_source(session, fonte)
            plano_rascunho = dec.decompor(session, source, tomadas=indices, produto=produto,
                                          qualidade=qualidade)  # fmt: skip
    except (services.ServiceError, ValueError) as exc:
        _fail(str(exc))
    normal = pl.normalizar(plano_rascunho, exigir_construidos=False)
    _say(f"Plano sugerido: {len(normal['blocos'])} blocos, {pl.duracao_total(normal):g} s.")
    for b in plano_rascunho["blocos"]:
        revisar = b.get("revisar") or {}
        _say(f"  {b['id']:<8} {b['tipo']:<20} {b['duracao_s']:g} s  "
             f"confiança {revisar.get('confianca', '?')}")  # fmt: skip
        if revisar.get("aviso"):
            typer.secho(f"           confira: {revisar['aviso']}", fg=typer.colors.YELLOW)
    if salvar is not None:
        salvar.write_text(json.dumps(plano_rascunho, ensure_ascii=False, indent=2),
                          encoding="utf-8")  # fmt: skip
        _say(f"Plano salvo em {salvar}. Para criar: fabrica blocos criar -p <projeto> "
             f"--plano {salvar} --fonte {fonte}")  # fmt: skip


@app.command("variar")
def variar(
    arquivo: Annotated[Path, typer.Argument(help="Plano em JSON")],
    n: Annotated[int, typer.Option("-n", help="Quantas versões")] = 3,
    semente: Annotated[int | None, typer.Option("--semente")] = None,
    mesma_cara: Annotated[bool, typer.Option("--mesma-cara", help="Só o texto varia")] = False,
    pasta: Annotated[Path | None, typer.Option("--salvar", help="Pasta para os JSON")] = None,
) -> None:
    """Gera N versões diferentes do plano (mesma semente, mesmo resultado)."""
    try:
        planos = var.variar(_ler_json(arquivo), n, semente, mesma_cara=mesma_cara or None)
    except pl.PlanoInvalido as exc:
        _fail(str(exc))
    info = planos[0]["variacao"]
    _say(f"{len(planos)} versões, semente {info['semente']} ({info['combinacoes']} "
         "combinações possíveis)")  # fmt: skip
    for p in planos:
        _say(f"  versão {p['variacao']['indice']}:")
        for linha in p["variacao"]["resumo"] or ["(igual: o plano não tem eixos de variação)"]:
            _say(f"    - {linha}")
        if pasta is not None:
            pasta.mkdir(parents=True, exist_ok=True)
            destino = pasta / f"{arquivo.stem}_v{p['variacao']['indice']}.json"
            destino.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")
    if pasta is not None:
        _say(f"Versões salvas em {pasta}")


@app.command("criar")
def criar(
    projeto: Annotated[str, typer.Option("--projeto", "-p", help="Slug ou id do projeto")],
    formato: Annotated[str | None, typer.Option("--formato", "-f")] = None,
    entrada: Annotated[list[str] | None, typer.Option("--entrada", "-e",
                                                      help="chave=valor (repita)")] = None,
    arquivo: Annotated[Path | None, typer.Option("--plano", help="Plano em JSON")] = None,
    n: Annotated[int, typer.Option("-n", help="Quantas versões (variações)")] = 1,
    semente: Annotated[int | None, typer.Option("--semente")] = None,
    mesma_cara: Annotated[bool, typer.Option("--mesma-cara", help="Só o texto varia")] = False,
    fonte: Annotated[str | None, typer.Option("--fonte", help="Vídeo de origem (src_...)")] = None,
    rodar: Annotated[bool, typer.Option("--rodar", help="Já executa (um por vez)")] = False,
) -> None:
    """Cria 1 trabalho ou um lote de N variações com a receita `blocos`."""
    from fabrica import cli as principal
    from fabrica import engine, formatos, services
    from fabrica.db import new_id, session_scope

    formatos.carregar_receitas_extras()  # registra a receita `blocos`
    montado, fonte_do_formato = _plano(formato, _entradas(entrada), arquivo)
    fonte = fonte or fonte_do_formato
    try:
        planos = (var.variar(montado, n, semente, mesma_cara=mesma_cara or None) if n > 1
                  else [pl.ler(montado)])  # fmt: skip
        for um in planos:
            pl.normalizar(um)  # recusa já aqui tipo ainda não construído
    except pl.PlanoInvalido as exc:
        _fail(str(exc))
    lote = new_id("lote") if len(planos) > 1 else None
    ids: list[str] = []
    try:
        with session_scope() as session:
            project = services.get_project(session, projeto)
            source = services.get_source(session, fonte) if fonte else None
            for i, um in enumerate(planos, start=1):
                params: dict = {"plano": um}
                job = principal._criar_com_padroes(session, project=project, source=source,
                                                   recipe_id="blocos", params=params,
                                                   overrides={})  # fmt: skip
                if lote:
                    job.params = dict(job.params) | {"lote": lote, "versao_lote": i,
                                                     "versoes": len(planos)}
                session.flush()
                ids.append(job.id)
    except (services.ServiceError, ValueError) as exc:
        _fail(str(exc))
    _say(f"{len(ids)} trabalho(s) criado(s){f' no lote {lote}' if lote else ''}:")
    for job_id, um in zip(ids, planos, strict=True):
        resumo = "; ".join((um.get("variacao") or {}).get("resumo") or [])
        _say(f"  {job_id}  {resumo}")
    if rodar:
        for job_id in ids:
            _say(f"Rodando {job_id}...")
            _say(f"  terminou: {engine.run_job(job_id)}")
    else:
        _say("Para rodar: fabrica continuar <id> (ou use --rodar).")

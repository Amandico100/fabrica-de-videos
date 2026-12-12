"""``fabrica redes ...``: situação das contas, sincronizar números, registrar link, vendas.

``fabrica redes sincronizar`` é o comando único para agendar fora da fábrica (a fábrica não
instala tarefa agendada no Windows).
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Annotated

import typer

from fabrica import services
from fabrica.contas import Conta
from fabrica.db import session_scope
from fabrica.integracoes import CAMINHOS, segredos, servico, vendas

app = typer.Typer(no_args_is_help=True,
                  help="Redes ligadas ao painel: contas, números e postagem.")  # fmt: skip


def _say(texto: str) -> None:
    typer.echo(texto)


def _fail(texto: str) -> None:
    typer.secho(f"Erro: {texto}", fg=typer.colors.RED, err=True)
    raise typer.Exit(1)


def _num(v: int | float | None) -> str:
    return "—" if v is None else f"{v:,.0f}".replace(",", ".")


@app.command("caminhos")
def caminhos() -> None:
    """Por qual porta cada rede é lida e publicada, e as chaves presentes (só sim/não)."""
    for rede, c in CAMINHOS.items():
        _say(f"{rede:<10} nota {c['nota']:>3}  recomendado: {c['recomendado']}")
        _say(f"           ler: {c['ler']}")
        _say(f"           publicar: {c['publicar']}")
    _say("chaves no .env: " + ", ".join(f"{k}={'sim' if v else 'não'}"
                                        for k, v in segredos.presenca_de_chaves().items()))


@app.command("situacao")
def situacao(projeto: Annotated[str, typer.Option("--projeto", "-p")],
             consultar: Annotated[bool, typer.Option(help="Perguntar ao serviço agora")] = False
             ) -> None:  # fmt: skip
    """Situação de cada conta do projeto."""
    with session_scope() as session:
        try:
            project = services.get_project(session, projeto)
        except services.ServiceError as exc:
            _fail(str(exc))
        for conta in session.query(Conta).filter(Conta.project_id == project.id):
            s = servico.situacao(session, conta, consultar=consultar)
            _say(f"{conta.id}  {conta.rede:<9} {conta.arroba:<24} porta={s['porta']:<10} "
                 f"{s['estado']:<18} hoje {s['postagens_hoje']}/{s['limite_dia']}")
            _say(f"    {s['mensagem']}")


@app.command("sincronizar")
def sincronizar(
    projeto: Annotated[str | None, typer.Option("--projeto", "-p", help="Só este projeto")] = None,
    conta: Annotated[str | None, typer.Option("--conta", help="Só esta conta (cta_...)")] = None,
    limite: Annotated[int, typer.Option(help="Vídeos recentes por conta")] = 30,
    a_cada_horas: Annotated[float, typer.Option(
        help="Repetir a cada N horas (0 = uma vez; fica rodando até Ctrl+C)")] = 0,
) -> None:
    """Lê agora os números das contas (série no tempo). Comando único, bom para agendar."""
    if a_cada_horas and a_cada_horas < 1:
        _fail("intervalo mínimo: 1 hora")
    while True:
        try:
            if conta:
                resultados = [servico.sincronizar_conta(conta, limite=limite)]
            else:
                resultados = servico.sincronizar_tudo(projeto, limite=limite)
        except services.ServiceError as exc:
            _fail(str(exc))
        if not resultados:
            _say("Nenhuma conta cadastrada.")
        for r in resultados:
            marca = "ok " if r.get("ok") else "ERRO"
            _say(f"{marca} {r.get('rede', ''):<9} {r.get('arroba', r['conta_id']):<24} "
                 f"lidos={r.get('lidos', 0)}  {r.get('erro') or r.get('mensagem') or ''}")
            for aviso in r.get("avisos") or []:
                typer.secho(f"     aviso: {aviso}", fg=typer.colors.YELLOW)
        if not a_cada_horas:
            break
        _say(f"Próxima leitura em {a_cada_horas:g} h (Ctrl+C para parar).")
        time.sleep(a_cada_horas * 3600)


@app.command("numeros")
def numeros(conta: Annotated[str, typer.Argument(help="Id da conta (cta_...)")]) -> None:
    """Números de cada vídeo da conta: vezes a mediana e marcos de 24 h, 72 h e 7 dias."""
    with session_scope() as session:
        try:
            dados = servico.numeros_da_conta(session, servico.obter_conta(session, conta))
        except services.ServiceError as exc:
            _fail(str(exc))
    _say(f"{dados['arroba']} ({dados['rede']})  mediana={_num(dados['mediana_visualizacoes'])}")
    for p in dados["publicacoes"]:
        lei = p["leitura"]
        vezes = f"{lei['vezes_a_mediana']:.1f}x" if lei["vezes_a_mediana"] is not None else "—"
        selos = " ".join(s for s in (lei["selo_24h"], lei["selo_72h"], lei["selo_7d"]) if s)
        _say(f"  {p['id']}  views={_num(p['visualizacoes']):>9} {vezes:>6}  {selos:<30} "
             f"{'vídeo ' + p['job_id'] if p['job_id'] else p['origem']}  {p['endereco'][:60]}")


@app.command("registrar")
def registrar(conta: Annotated[str, typer.Argument(help="Id da conta (cta_...)")],
              endereco: Annotated[str, typer.Argument(help="Link do vídeo publicado")],
              trabalho: Annotated[str | None, typer.Option("--trabalho", help="job_...")] = None
              ) -> None:  # fmt: skip
    """Registra um vídeo postado à mão (colando o link) e lê os números dele."""
    try:
        with session_scope() as session:
            pub = servico.registrar(session, conta, endereco, job_id=trabalho)
            pub_id = pub.id
        r = servico.sincronizar_conta(conta, limite=10)
    except services.ServiceError as exc:
        _fail(str(exc))
    _say(f"Publicação {pub_id} registrada. Leitura: {'ok' if r['ok'] else r['erro']}")


@app.command("importar-vendas")
def importar_vendas(arquivo: Annotated[Path, typer.Argument(exists=True, dir_okay=False)],
                    projeto: Annotated[str, typer.Option("--projeto", "-p")],
                    plataforma: Annotated[str, typer.Option(help=", ".join(vendas.PLATAFORMAS))]
                    = "shopee") -> None:  # fmt: skip
    """Importa o relatório de vendas/comissões (CSV) baixado da plataforma de afiliado."""
    try:
        with session_scope() as session:
            r = vendas.importar_csv(session, services.get_project(session, projeto), plataforma,
                                    arquivo.read_bytes(), arquivo.name)  # fmt: skip
    except services.ServiceError as exc:
        _fail(str(exc))
    _say(f"novas={r['novas']} atualizadas={r['atualizadas']} ignoradas={r['ignoradas']} "
         f"ligadas a vídeo={r['ligadas_a_video']}")
    if r["colunas_que_faltaram"]:
        _say("colunas não achadas: " + ", ".join(r["colunas_que_faltaram"]))

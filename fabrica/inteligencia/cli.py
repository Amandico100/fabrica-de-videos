"""`fabrica inteligencia ...`: varrer, ver o ranking, sugerir projetos, marcar descobertas."""

from __future__ import annotations

import json
from typing import Annotated

import typer

from fabrica import coleta, services
from fabrica.inteligencia import agendador, descobertas, fontes, sinais, sugestoes, varredura

app = typer.Typer(
    no_args_is_help=True,
    help="Inteligência de mercado: o que está vendendo e viralizando agora.",
)


def _falhar(texto: str) -> None:
    typer.secho(f"ERRO: {texto}", fg=typer.colors.RED, err=True)
    raise typer.Exit(1)


@app.command("fontes")
def ver_fontes() -> None:
    """Cada fonte, a situação medida na prova de acesso, custo e limite."""
    for f in fontes.FONTES:
        typer.echo(f"[{f.situacao:<16}] {f.id:<26} {', '.join(f.paises):<6} {f.nome}")
        typer.echo(f"      entrega: {f.entrega}")
        typer.echo(f"      custo: {f.custo} · limite: {f.limite}")
        typer.echo(f"      prova ({fontes.PROVA_DE_ACESSO_EM}): {f.prova}")
    typer.echo(agendador.situacao())


@app.command("varrer")
def varrer(
    paises: Annotated[str, typer.Option(help="Países separados por vírgula")] = "BR,US",
    fonte: Annotated[list[str] | None, typer.Option(help="Só esta fonte (pode repetir)")] = None,
    sem_miniaturas: Annotated[bool, typer.Option("--sem-miniaturas")] = False,
    todos_os_perfis: Annotated[
        bool, typer.Option("--todos-os-perfis", help="Lê todos os perfis (sem rodízio)")
    ] = False,
) -> None:
    """Uma varredura completa agora (leva alguns minutos). Pode ser agendada 1–2×/dia."""
    try:
        r = varredura.varrer(fontes_ids=fonte or None, origem="linha de comando",
                             paises=[p.strip() for p in paises.split(",") if p.strip()],
                             miniaturas=not sem_miniaturas,
                             todos_os_perfis=todos_os_perfis)  # fmt: skip
    except varredura.VarreduraError as exc:
        _falhar(str(exc))
        return
    typer.echo(f"Varredura {r['id']}: {r['situacao']}")
    for chave, reg in r["resultado"].items():
        if chave.startswith("_"):
            typer.echo(f"  {chave}: {reg}")
            continue
        linha = (
            f"  {chave:<34} {reg.get('situacao'):<16} itens={reg.get('itens', 0):<4} "
            f"{reg.get('segundos')} s"
        )
        typer.echo(linha + (f"  — {reg['erro']}" if reg.get("erro") else ""))
        for aviso in reg.get("avisos", [])[:5]:
            typer.secho(f"      aviso: {aviso}", fg=typer.colors.YELLOW)


@app.command("ranking")
def ver_ranking(
    pais: Annotated[str | None, typer.Option(help="BR ou US")] = None,
    nicho: Annotated[str | None, typer.Option()] = None,
    limite: Annotated[int, typer.Option()] = 10,
    como_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Produtos em alta, vídeos para modelar e nichos sugeridos (com números e fontes)."""
    r = sinais.ranking(pais=pais, nicho=nicho, limite=limite)
    if como_json:
        typer.echo(json.dumps(r, ensure_ascii=False, indent=1, default=str))
        return
    typer.echo(f"Último dia com dados: {r['ultimo_dia_com_dados']}")
    typer.secho("\nPRODUTOS E BUSCAS EM ALTA", bold=True)
    for p in r["produtos_em_alta"]:
        typer.echo(f"  {p['pontos']:>5}  [{p['pais']}] {p['titulo'][:70]}  ({p['fonte']})")
        typer.echo(f"         {p['motivo']}  · {p['id']}")
    typer.secho("\nVÍDEOS PARA MODELAR", bold=True)
    for v in r["videos_para_modelar"]:
        typer.echo(f"  {v['pontos']:>5}  [{v['pais']}] {v['titulo'][:60]} — {v['autor']}")
        typer.echo(f"         {v['visualizacoes']} visualizações · {v['motivo']} · {v['link']}")
        typer.echo(f"         {v['id']}")
    typer.secho("\nNICHOS SUGERIDOS", bold=True)
    for n in r["nichos_sugeridos"]:
        typer.echo(f"  {n['pontos']:>5}  {n['nicho']} ({', '.join(n['paises'])}): {n['motivo']}")


@app.command("sugerir")
def sugerir(
    provedor: Annotated[
        str | None,
        typer.Option(help="mercado-montagem (grátis, padrão) ou openai-mercado (pago, centavos)"),
    ] = None,
    pais: Annotated[str | None, typer.Option()] = None,
) -> None:
    """3 a 5 sugestões de projeto em português simples, cada número com a fonte."""
    try:
        s = sugestoes.sugerir(provedor=provedor, pais=pais)
    except sugestoes.SugestaoError as exc:
        _falhar(str(exc))
        return
    typer.echo(f"{s['id']} · {s['provedor']} · {s['evidencia']} · US$ {s['custo_usd']:.4f}")
    for i, item in enumerate(s["sugestoes"], 1):
        typer.echo(f"\n{i}. {item['projeto']}\n   Porque: {item['porque']}")
        typer.echo(f"   Formato: {item['formato']}\n   Fontes: {', '.join(item['fontes'])}")


@app.command("modelar")
def modelar(
    descoberta: Annotated[str, typer.Argument(help="Id da descoberta (dsc_...)")],
    projeto: Annotated[str, typer.Option("--projeto", "-p")],
    baixar: Annotated[bool, typer.Option(help="Já baixa o vídeo como referência")] = False,
) -> None:
    """'Quero modelar este': vídeo vai para a Mineração do projeto; produto vira oferta."""
    try:
        d = descobertas.quero_modelar(descoberta, projeto, baixar=baixar)
    except (services.ServiceError, coleta.ColetaError) as exc:
        _falhar(str(exc))
        return
    typer.echo(f"{d['id']} marcado para o projeto {d['projeto_id']}: {d['ligado_a']}")


@app.command("descartar")
def descartar(
    descoberta: Annotated[str, typer.Argument()],
    desfazer: Annotated[bool, typer.Option()] = False,
) -> None:
    """'Não interessa': tira do ranking (com --desfazer, volta)."""
    try:
        d = descobertas.descartar(descoberta, desfazer=desfazer)
    except services.ServiceError as exc:
        _falhar(str(exc))
        return
    typer.echo(f"{d['id']}: {d['estado']}")


@app.command("perfil")
def perfil(
    endereco: Annotated[str, typer.Argument(help="https://www.tiktok.com/@nome")],
    pais: Annotated[str, typer.Option()] = "BR",
    nicho: Annotated[str, typer.Option()] = "",
    motivo: Annotated[str, typer.Option()] = "",
) -> None:
    """Acompanha um perfil em toda varredura (vídeos com visualizações e vezes a mediana)."""
    try:
        pid = varredura.vigiar(endereco, pais=pais, nicho=nicho, motivo=motivo)
    except (coleta.ColetaError, varredura.VarreduraError) as exc:
        _falhar(str(exc))
        return
    typer.echo(f"Acompanhando: {pid}")

"""Padrões do projeto (SPEC-016): as configurações que valem para todo vídeo novo.

Regras que este arquivo garante:
1. Precedência: o que o trabalho diz > padrão do projeto > padrão da fábrica.
2. Padrão da fábrica não é materializado: a junção só grava a origem `fabrica` e deixa o
   plano decidir (como antes). Projeto sem padrões gera o mesmo plano de antes.
3. Salvar cria a versão N+1 (`PadroesProjeto`); nenhuma versão é editada depois.
4. Cada trabalho grava a fotografia do que usou (`Job.padroes`): versão, valor e origem de
   cada campo, ficha, modelos, semente, tetos. Mudar o padrão depois não muda o trabalho.
5. Travas não são padrões: selo de IA, vídeo de terceiros, teto da instalação, leitura do
   roteiro escrito por IA, sem queda silenciosa para simulado. Nome de trava é recusado.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from fabrica import catalog, gastos, procedencia, services
from fabrica.config import get_settings
from fabrica.db import Character, Job, PadroesProjeto, Project, Referencia, Source, now
from fabrica.providers import metered_ids
from fabrica.providers.base import Cap
from fabrica.recipes import JUIZES, get_recipe


class PadroesErro(services.ServiceError):
    """Valor de padrão recusado (mensagem em português que diz o que fazer)."""


class Conflito(PadroesErro):
    """Os padrões mudaram desde que a tela foi aberta (versão base velha → 409)."""


ROTEIRO_SEMPRE_LIDO = "o roteiro escrito por IA sempre passa pela sua leitura"

# Travas (lista fechada): nunca viram padrão nem parâmetro que se desliga.
TRAVAS = {
    "aprovar_roteiro": ROTEIRO_SEMPRE_LIDO,
    "selo_ia": "o selo de IA é obrigatório em todo vídeo gerado",
    # K20: o texto mostrado sai do nível do projeto (procedencia.texto_da_trava); este é o
    # geral. Muda só por POST /api/projetos/{slug}/terceiros ou `fabrica terceiros`.
    "terceiros": "vídeo de terceiros: nível da trava escolhido por projeto, com confirmação "
                 "escrita; nunca entra no git, nunca é publicado como está",
    "teto_instalacao": "o teto da instalação só muda no arquivo .env (FABRICA_SPEND_CAP_USD)",
    "sem_queda_para_simulado": "a fábrica nunca troca sozinha um modelo por um simulado",
}

# Nome antigo da trava de terceiros: continua recusado em PUT /padroes como sinônimo (K20).
SINONIMOS_DE_TRAVA = {"referencia_nao_sai": "terceiros"}

ORIGEM_TRABALHO, ORIGEM_PROJETO, ORIGEM_FABRICA = "trabalho", "projeto", "fabrica"

# Níveis de qualidade (SPEC-020): padrão do projeto e `params.qualidade` por trabalho. Aqui só
# se guarda e valida; quem interpreta o nível são as receitas.
NIVEIS_QUALIDADE = ("rascunho", "padrao", "maximo")
QUALIDADE_PADRAO = "padrao"
QUALIDADES = (
    {"id": "rascunho", "nome": "Rascunho",
     "descricao": "O mais barato e rápido, para testar a ideia. Uma tentativa, resolução menor."},
    {"id": "padrao", "nome": "Padrão",
     "descricao": "O dia a dia: qualidade para postar, com o custo de sempre."},
    {"id": "maximo", "nome": "Máximo",
     "descricao": "O melhor possível: imagem-base caprichada, melhor de 2 ou 3 tentativas "
                  "pelos medidores e ampliação. Custa mais."},
)  # fmt: skip


@dataclass(frozen=True)
class Def:
    """Um campo do padrão do projeto. `param`: parâmetro da receita em que ele vira."""

    nome: str
    tipo: str  # opcao | sim_nao | numero | inteiro | texto | lista | mapa | id
    grupo: str
    rotulo: str
    param: str | None = None
    opcoes: tuple[str, ...] = ()
    minimo: float | None = None
    maximo: float | None = None
    rotulos: tuple[str, ...] = ()
    ajuda: str = ""


_L = "Legenda"
CAMPOS: tuple[Def, ...] = (
    Def("personagem_id", "id", "Personagem", "Personagem"),
    Def("ficha_versao", "inteiro", "Personagem", "Versão da ficha", minimo=1,
        ajuda="Quando sai uma ficha nova, os vídeos continuam na versão escolhida aqui."),
    Def("roupa.modo", "opcao", "Roupa", "Roupa", opcoes=("assinatura", "original", "referencia"),
        rotulos=("Roupa assinatura", "Roupa do vídeo original", "Roupa de uma referência")),
    Def("roupa.referencia_id", "id", "Roupa", "Referência de roupa"),
    Def("roupa.texto", "texto", "Roupa", "Roupa escrita", param="roupa"),
    Def("cenario.modo", "opcao", "Cenário", "Cenário",
        opcoes=("padrao", "original", "novo_por_video"),
        rotulos=("Cenário do projeto", "Cenário do vídeo original",
                 "Escolher um cenário novo em cada vídeo")),
    Def("cenario.referencia_id", "id", "Cenário", "Referência de cenário"),
    Def("cenario.texto", "texto", "Cenário", "Cenário escrito", param="cenario"),
    Def("voz.provedor", "id", "Voz", "Modelo de voz"),
    Def("voz.id", "texto", "Voz", "Voz", param="voz"),
    Def("voz.estilo", "texto", "Voz", "Jeito de falar", param="estilo_voz"),
    Def("idioma", "texto", "Idioma", "Idioma"),
    Def("legenda.ligada", "sim_nao", _L, "Legendas", param="legendas"),
    Def("legenda.estilo", "opcao", _L, "Estilo da legenda", param="estilo_legenda",
        opcoes=("destaque", "bloco"), rotulos=("Palavra falada em amarelo", "Tudo em branco")),
    Def("legenda.cor", "texto", _L, "Cor da palavra falada", param="cor_destaque"),
    Def("legenda.posicao", "opcao", _L, "Posição da legenda", param="legenda_posicao",
        opcoes=("auto", "baixo", "meio", "topo")),
    Def("legenda.existente", "opcao", _L, "Legenda que já está no vídeo",
        param="legenda_existente", opcoes=("manter", "cobrir")),
    Def("legenda.vocabulario", "lista", _L, "Palavras do projeto",
        ajuda="Ainda não é usado pela transcrição: fica guardado para a próxima etapa."),
    Def("cameras", "sim_nao", "Acabamento", "Jogo de câmeras", param="cameras"),
    Def("som", "sim_nao", "Acabamento", "Acabamento de som", param="som"),
    Def("efeitos", "opcao", "Acabamento", "Efeitos nos cortes", param="efeitos",
        opcoes=("nenhum", "sutil", "marcado")),
    Def("juiz.tipo", "opcao", "Juiz", "Quem confere o quadro-chave", param="juiz",
        opcoes=JUIZES),
    Def("juiz.limiar_rosto", "numero", "Juiz", "Nota mínima do juiz rosto (0 a 1)",
        param="limiar_rosto", minimo=0.0, maximo=1.0),
    Def("juiz.limiar_ia", "numero", "Juiz", "Nota mínima do juiz IA (0 a 10)",
        param="limiar_ia", minimo=0.0, maximo=10.0),
    Def("juiz.max_tentativas", "inteiro", "Juiz", "Tentativas por quadro",
        param="max_tentativas", minimo=1, maximo=5),
    Def("juiz.aprovar_sozinho", "sim_nao", "Juiz", "Seguir sem me esperar quando o juiz aprovar",
        param="aprovar_sozinho"),
    Def("juiz.provedor", "id", "Juiz", "Modelo do juiz por IA"),
    Def("aprovar_quadro", "sim_nao", "Aprovações", "Aprovar cada quadro-chave antes do vídeo",
        param="aprovar_quadro"),
    Def("aprovar_imagens", "sim_nao", "Aprovações", "Aprovar as imagens antes da montagem",
        param="aprovar_imagens"),
    Def("versoes", "inteiro", "Versões", "Quantas versões", param="versoes", minimo=1, maximo=4),
    Def("provedores", "mapa", "Modelos", "Modelo preferido por etapa"),
    Def("congelar_modelos", "sim_nao", "Modelos", "Congelar o modelo na criação do vídeo"),
    Def("resolucao", "opcao", "Modelos", "Resolução", param="resolucao",
        opcoes=("baixa", "media", "alta")),
    Def("semente_base", "inteiro", "Semente", "Semente-base", minimo=0),
    Def("teto_por_video_usd", "numero", "Dinheiro", "Teto por vídeo (US$)", minimo=0.0),
    Def("teto_por_dia_usd", "numero", "Dinheiro", "Teto por dia (US$)", minimo=0.0,
        ajuda="Guardado agora; aplicado pela fila em lote (SPEC-009)."),
    Def("importacao.tomada_max_s", "numero", "Importação", "Tamanho máximo da tomada (s)",
        minimo=5.0, maximo=10.0, ajuda="Vale para os próximos vídeos importados."),
    Def("qualidade", "opcao", "Qualidade", "Nível de qualidade", param="qualidade",
        opcoes=NIVEIS_QUALIDADE, rotulos=("Rascunho", "Padrão", "Máximo"),
        ajuda="Vale para todo vídeo novo; cada campanha, lote ou vídeo pode trocar."),
)  # fmt: skip
POR_NOME = {d.nome: d for d in CAMPOS}

# Idioma do projeto vira o parâmetro de idioma de cada receita (as demais: não se aplica).
_IDIOMA_DA_RECEITA = {"criar": "idioma", "narrar": "idioma_voz"}
# Semente que o plano usa quando ninguém informa (a fotografia só copia, nunca sorteia).
_SEMENTE_DO_PLANO = {"criar": 3000, "rostos": 1000, "ficha": 2000}
# Campos do pedido que só a junção lê (nunca chegam ao plano).
_SO_DA_JUNCAO = ("roupa_modo", "cenario_modo", "teto_por_video_usd")
_RECEITAS_COM_PERSONAGEM = frozenset({"modelar", "criar"})
_RECEITAS_COM_REFERENCIAS = frozenset({"modelar"})


def _params_da_receita(recipe_id: str) -> set[str]:
    recipe = get_recipe(recipe_id)
    return {c.nome for c in recipe.campos} | set(recipe.params_help)


def _vazio(valor: Any) -> bool:
    return valor is None or valor == "" or valor == [] or valor == {}


def _teto_ou_none(valor: Any) -> float | None:
    """Teto em dólares. None/vazio = sem teto próprio; texto que não é número é recusado."""
    if _vazio(valor):
        return None
    if isinstance(valor, bool):
        raise PadroesErro("teto: use um valor em dólares maior que zero, ex.: 1.50")
    try:
        return float(valor)
    except (TypeError, ValueError):
        raise PadroesErro("teto: use um valor em dólares maior que zero, ex.: 1.50") from None


# ---------------------------------------------------------------- versões


def versao_em_vigor(project: Project) -> int:
    return int((project.settings or {}).get("padroes_versao") or 0)


def vigentes(session: Session, project: Project) -> tuple[int, dict[str, Any]]:
    """(versão em vigor, valores). Lidos juntos, na sessão de quem vai usar."""
    versao = versao_em_vigor(project)
    if versao == 0:
        return 0, {}
    linha = _linha(session, project, versao)
    return versao, dict(linha.valores or {}) if linha else {}


def _linha(session: Session, project: Project, versao: int) -> PadroesProjeto | None:
    return session.scalar(
        select(PadroesProjeto).where(
            PadroesProjeto.project_id == project.id, PadroesProjeto.versao == versao
        )
    )


def historico(session: Session, project: Project) -> list[PadroesProjeto]:
    return list(
        session.scalars(
            select(PadroesProjeto)
            .where(PadroesProjeto.project_id == project.id)
            .order_by(PadroesProjeto.versao)
        )
    )


def versao(session: Session, project: Project, n: int) -> PadroesProjeto:
    linha = _linha(session, project, n)
    if linha is None:
        raise PadroesErro(f"a versão {n} dos padrões não existe neste projeto")
    return linha


# ---------------------------------------------------------------- validação


def _conferir_tipo(d: Def, valor: Any) -> str | None:
    if d.tipo == "sim_nao":
        return None if isinstance(valor, bool) else "use sim ou não"
    if d.tipo in ("numero", "inteiro"):
        if isinstance(valor, bool) or not isinstance(valor, int | float):
            return "use um número"
        if d.tipo == "inteiro" and int(valor) != valor:
            return "use um número inteiro"
        if d.minimo is not None and valor < d.minimo:
            return f"use um número a partir de {d.minimo:g}"
        if d.maximo is not None and valor > d.maximo:
            return f"use um número até {d.maximo:g}"
        return None
    if d.tipo == "opcao":
        return None if valor in d.opcoes else f"use uma destas opções: {', '.join(d.opcoes)}"
    if d.tipo in ("texto", "id"):
        return None if isinstance(valor, str) else "use um texto"
    if d.tipo == "lista":
        ok = isinstance(valor, list) and all(isinstance(v, str) for v in valor)
        return None if ok else "use uma lista de palavras"
    if d.tipo == "mapa":
        ok = isinstance(valor, dict) and all(
            isinstance(k, str) and isinstance(v, str) for k, v in valor.items()
        )
        return None if ok else "use {etapa: modelo}"
    return "tipo desconhecido"


def conferir_modelo(capacidade: str, modelo: str) -> str | None:
    """Por que este modelo preferido não serve (None = serve). Nunca troca por outro."""
    from fabrica.api import chave_necessaria  # import tardio: a API importa este módulo

    entradas = [e for e in catalog.load() if e.capability == capacidade]
    entry = next((e for e in entradas if modelo in (e.id, e.provider)), None)
    if entry is None:
        opcoes = ", ".join(e.id for e in entradas if e.state != "aposentado") or "nenhuma"
        return (f"o modelo '{modelo}' não está no catálogo para {capacidade}. "
                f"Opções: {opcoes}")  # fmt: skip
    if entry.state == "aposentado":
        return f"o modelo '{modelo}' está aposentado no catálogo: escolha outro para {capacidade}"
    nome = chave_necessaria(entry.provider)
    if nome and not get_settings().secret(nome):
        return (f"o modelo '{modelo}' precisa da chave {nome.upper()} no arquivo .env, que não "
                "está preenchida. Coloque a chave ou escolha outro modelo.")  # fmt: skip
    return None


def _ficha_tem(character: Character, versao: int | None, prefixo: str) -> bool:
    from fabrica import personagens

    if versao is None:
        imagens = personagens.ficha_do_personagem(character)
    else:
        imagens, _ = personagens.ficha_da_versao(character, versao)
    return any(p.startswith(prefixo) for p in imagens)


def validar(session: Session, project: Project, valores: dict[str, Any]) -> dict[str, Any]:
    """Confere os valores e devolve só os definidos. Erro claro, em português."""
    from fabrica import personagens

    if not isinstance(valores, dict):
        raise PadroesErro("mande os padrões como {campo: valor}")
    erros: list[str] = []
    limpos: dict[str, Any] = {}
    for nome, valor in valores.items():
        trava = SINONIMOS_DE_TRAVA.get(nome, nome)
        if trava in TRAVAS:
            erros.append(f"'{nome}' não é um padrão, é uma trava: {TRAVAS[trava]}")
            continue
        d = POR_NOME.get(nome)
        if d is None:
            erros.append(f"'{nome}' não é um campo dos padrões do projeto")
            continue
        if _vazio(valor):
            continue  # vazio = volta ao padrão da fábrica
        motivo = _conferir_tipo(d, valor)
        if motivo:
            erros.append(f"{d.rotulo} ({nome}): {motivo}")
            continue
        limpos[nome] = valor
    if erros:
        raise PadroesErro("; ".join(erros))
    teto = get_settings().spend_cap_usd
    for nome in ("teto_por_video_usd", "teto_por_dia_usd"):
        if nome in limpos:
            if limpos[nome] <= 0:
                erros.append(f"{POR_NOME[nome].rotulo}: use um valor maior que zero")
            elif limpos[nome] > teto + 1e-9:
                erros.append(
                    f"{POR_NOME[nome].rotulo}: US$ {limpos[nome]:.2f} passa do teto da "
                    f"instalação (US$ {teto:.2f}, FABRICA_SPEND_CAP_USD no .env)"
                    + (" — hoje o gasto pago está desligado" if teto <= 0 else "")
                )
    character = None
    if "personagem_id" in limpos:
        character = session.get(Character, limpos["personagem_id"])
        if character is None or character.project_id != project.id:
            erros.append("o personagem escolhido não existe ou é de outro projeto")
            character = None
    if "ficha_versao" in limpos:
        if character is None:
            erros.append("a versão da ficha só vale com um personagem escolhido")
        elif limpos["ficha_versao"] > max(personagens.versao_da_ficha(character), 1):
            erros.append(
                f"a ficha v{limpos['ficha_versao']} não existe: {character.name} está na "
                f"v{personagens.versao_da_ficha(character)}"
            )
    versao_ficha = limpos.get("ficha_versao")
    if limpos.get("roupa.modo") == "assinatura":
        if character is None:
            erros.append("roupa assinatura precisa de um personagem escolhido")
        elif not erros and not _ficha_tem(character, versao_ficha, "roupa:assinatura"):
            erros.append("a ficha não tem roupa assinatura: gere o grupo Roupa assinatura na "
                         "ficha do personagem")  # fmt: skip
    if limpos.get("roupa.modo") == "referencia" and "roupa.referencia_id" not in limpos:
        erros.append("roupa de uma referência: escolha a referência de roupa")
    for tipo in ("roupa", "cenario"):
        ref_id = limpos.get(f"{tipo}.referencia_id")
        if ref_id:
            ref = session.get(Referencia, ref_id)
            if ref is None or ref.project_id != project.id:
                erros.append(f"a referência de {tipo} não existe ou é de outro projeto")
            elif ref.tipo != tipo:
                erros.append(f"a referência '{ref.nome}' é de {ref.tipo}, não de {tipo}")
    if limpos.get("cenario.modo") == "padrao" and not limpos.get("cenario.referencia_id"):
        tem = (character is not None and not erros
               and _ficha_tem(character, versao_ficha, "cenario:"))  # fmt: skip
        if not tem:
            erros.append("cenário do projeto: escolha uma referência de cenário ou gere o grupo "
                         "Cenário na ficha do personagem")  # fmt: skip
    modelos = dict(limpos.get("provedores") or {})
    caps = {v for k, v in vars(Cap).items() if k.isupper()}
    for cap in sorted(set(modelos) - caps):
        erros.append(f"etapa desconhecida em provedores: {cap}")
    for cap, nome in ((Cap.SPEECH, "voz.provedor"), (Cap.JUDGE, "juiz.provedor")):
        if nome in limpos:
            modelos.setdefault(cap, limpos[nome])
            if limpos[nome] != modelos[cap]:
                erros.append(f"{POR_NOME[nome].rotulo} diferente do escolhido em provedores")
    for cap, modelo in sorted(modelos.items()):
        if cap in caps and (motivo := conferir_modelo(cap, modelo)):
            erros.append(motivo)
    juiz = limpos.get("juiz.tipo", "nenhum")
    if "ia" in str(juiz).split("+") and Cap.JUDGE not in modelos:
        erros.append("o juiz por IA precisa de um modelo: escolha o modelo do juiz por IA")
    if limpos.get("juiz.aprovar_sozinho") and juiz == "nenhum":
        erros.append("'seguir sem me esperar' só funciona com juiz: escolha quem confere")
    if erros:
        raise PadroesErro("; ".join(erros))
    return limpos


def salvar(
    session: Session,
    project: Project,
    valores: dict[str, Any],
    *,
    nota: str = "",
    versao_base: int | None = None,
) -> tuple[PadroesProjeto, int]:
    """Grava a versão N+1. `versao_base` diferente da em vigor = `Conflito` (409).

    Devolve (linha nova, quantos trabalhos ainda não começados seguem em versão antiga).
    """
    atual = versao_em_vigor(project)
    if versao_base is not None and int(versao_base) != atual:
        raise Conflito(
            f"os padrões mudaram enquanto você editava (agora estão na versão {atual}, você "
            f"abriu a {versao_base}). Recarregue a tela e salve de novo."
        )
    limpos = validar(session, project, valores)
    linha = PadroesProjeto(project_id=project.id, versao=atual + 1, valores=limpos,
                           nota=str(nota or ""))  # fmt: skip
    session.add(linha)
    project.settings = {**(project.settings or {}), "padroes_versao": atual + 1}
    session.flush()
    return linha, len(trabalhos_em_versao_antiga(session, project))


def trabalhos_em_versao_antiga(session: Session, project: Project) -> list[str]:
    """Trabalhos não começados (nenhuma tentativa) criados numa versão anterior à em vigor."""
    atual = versao_em_vigor(project)
    ids = []
    for job in session.scalars(select(Job).where(Job.project_id == project.id)):
        feita = (job.padroes or {}).get("versao_projeto")
        if feita is None or feita >= atual:
            continue
        if not any(t.attempts for t in job.tasks):
            ids.append(job.id)
    return ids


# ---------------------------------------------------------------- junção (pura)


@dataclass
class Juncao:
    """Resultado da junção trabalho > projeto > fábrica, antes de resolver no banco."""

    recipe_id: str
    versao: int
    params: dict[str, Any]
    provedores: dict[str, str]
    origem_provedores: dict[str, str]
    personagem_id: str | None
    ficha_versao: int | None
    campos: dict[str, dict[str, Any]]
    roupa: dict[str, Any] = field(default_factory=dict)
    cenario: dict[str, Any] = field(default_factory=dict)
    teto_video: float | None = None
    teto_dia: float | None = None
    congelar: bool = True
    avisos: list[str] = field(default_factory=list)

    def mudados(self) -> list[str]:
        return [n for n, c in self.campos.items() if c.get("origem") == ORIGEM_TRABALHO]


def _entrada(origem: str, valor: Any = None, **extra: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"origem": origem}
    if origem != ORIGEM_FABRICA:
        out["valor"] = valor
    return out | extra


def juntar(
    recipe_id: str,
    pedido: dict[str, Any],
    provedores_pedido: dict[str, str],
    personagem_pedido: str | None,
    valores: dict[str, Any],
    versao: int,
) -> Juncao:
    """Junção pura (sem banco). Só materializa o que o trabalho ou o projeto disseram."""
    params = {k: v for k, v in pedido.items() if k not in _SO_DA_JUNCAO}
    conhecidos = _params_da_receita(recipe_id)
    campos: dict[str, dict[str, Any]] = {}

    def escolher(nome: str, param: str | None, valor_pedido: Any, aplica: bool) -> Any:
        """Grava a origem; devolve o valor efetivo (None = fábrica decide)."""
        do_projeto = valores.get(nome)
        if not aplica:
            campos[nome] = {"aplica": False}
            return None
        if not _vazio(valor_pedido):
            if do_projeto is not None and do_projeto == valor_pedido:
                campos[nome] = _entrada(ORIGEM_PROJETO, valor_pedido, repetido_pelo_pedido=True)
            else:
                campos[nome] = _entrada(ORIGEM_TRABALHO, valor_pedido)
            return valor_pedido
        if do_projeto is not None:
            campos[nome] = _entrada(ORIGEM_PROJETO, do_projeto)
            if param:
                params[param] = do_projeto
            return do_projeto
        campos[nome] = _entrada(ORIGEM_FABRICA)
        return None

    for d in CAMPOS:
        if d.param is None:
            continue
        escolher(d.nome, d.param, pedido.get(d.param), d.param in conhecidos)
    # Idioma e semente: o parâmetro depende da receita.
    p_idioma = _IDIOMA_DA_RECEITA.get(recipe_id)
    escolher("idioma", p_idioma, pedido.get(p_idioma) if p_idioma else None,
             bool(p_idioma and p_idioma in conhecidos))  # fmt: skip
    escolher("semente_base", "semente", pedido.get("semente"), "semente" in conhecidos)
    # Vídeo longo da `criar`: cenas padrão = duração ÷ tomada do projeto (só acima de 2 min).
    if "tomada_max_s" in conhecidos and valores.get("importacao.tomada_max_s") \
            and "tomada_max_s" not in params:  # fmt: skip
        params["tomada_max_s"] = valores["importacao.tomada_max_s"]
    campos["legenda.vocabulario"] = (
        _entrada(ORIGEM_PROJETO, valores["legenda.vocabulario"], aplica=False,
                 motivo="ainda não usado pela transcrição")
        if valores.get("legenda.vocabulario") else {"aplica": False}
    )  # fmt: skip
    # Personagem e versão da ficha.
    com_personagem = recipe_id in _RECEITAS_COM_PERSONAGEM
    personagem = escolher("personagem_id", None, personagem_pedido, com_personagem)
    if not com_personagem:
        # O padrão do projeto não se aplica (ex.: `ficha`, `rostos`), mas o personagem pedido
        # pelo próprio trabalho continua valendo: sem ele a receita não acha o rosto-mestre.
        personagem = personagem_pedido or None
    ficha_versao = None
    if com_personagem and personagem and valores.get("ficha_versao") is not None \
            and personagem == valores.get("personagem_id"):  # fmt: skip
        ficha_versao = int(valores["ficha_versao"])
        campos["ficha_versao"] = _entrada(ORIGEM_PROJETO, ficha_versao)
    else:
        campos["ficha_versao"] = _entrada(ORIGEM_FABRICA) if com_personagem else {"aplica": False}
    # Roupa e cenário (modos): só a `modelar` recebe imagens por papel.
    com_refs = recipe_id in _RECEITAS_COM_REFERENCIAS
    roupa = {
        "modo": escolher("roupa.modo", None, pedido.get("roupa_modo"), com_refs),
        "referencia_id": escolher("roupa.referencia_id", None, None, com_refs),
    }
    cenario = {
        "modo": escolher("cenario.modo", None, pedido.get("cenario_modo"), com_refs),
        "referencia_id": escolher("cenario.referencia_id", None, None, com_refs),
    }
    # Modelos: o pedido escolhe por etapa; o projeto preenche o resto.
    preferidos = dict(valores.get("provedores") or {})
    if valores.get("voz.provedor"):
        preferidos.setdefault(Cap.SPEECH, valores["voz.provedor"])
    if valores.get("juiz.provedor"):
        preferidos.setdefault(Cap.JUDGE, valores["juiz.provedor"])
    provedores = dict(provedores_pedido)
    origem_provedores = {cap: ORIGEM_TRABALHO for cap in provedores}
    for cap, modelo in preferidos.items():
        if cap in provedores:
            if provedores[cap] == modelo:
                origem_provedores[cap] = ORIGEM_PROJETO
            continue
        provedores[cap] = modelo
        origem_provedores[cap] = ORIGEM_PROJETO
    for nome, cap in (("voz.provedor", Cap.SPEECH), ("juiz.provedor", Cap.JUDGE)):
        origem = origem_provedores.get(cap, ORIGEM_FABRICA)
        campos[nome] = _entrada(origem, provedores.get(cap))
    campos["provedores"] = (
        _entrada(ORIGEM_PROJETO, valores["provedores"]) if valores.get("provedores")
        else _entrada(ORIGEM_FABRICA)
    )  # fmt: skip
    congelar = valores.get("congelar_modelos")
    campos["congelar_modelos"] = (
        _entrada(ORIGEM_PROJETO, congelar) if congelar is not None else _entrada(ORIGEM_FABRICA)
    )
    # Tetos: o trabalho pode pedir um teto próprio (conferido contra a instalação na API).
    teto_video = escolher("teto_por_video_usd", None, pedido.get("teto_por_video_usd"), True)
    teto_dia = valores.get("teto_por_dia_usd")
    campos["teto_por_dia_usd"] = (
        _entrada(ORIGEM_PROJETO, teto_dia) if teto_dia is not None else _entrada(ORIGEM_FABRICA)
    )
    return Juncao(
        recipe_id=recipe_id,
        versao=versao,
        params=params,
        provedores=provedores,
        origem_provedores=origem_provedores,
        personagem_id=personagem,
        ficha_versao=ficha_versao,
        campos=campos,
        roupa=roupa,
        cenario=cenario,
        # Zero NUNCA vira "sem teto": só None (ninguém pediu) é sem teto; 0 e negativo seguem
        # adiante e `preparar` recusa com mensagem.
        teto_video=_teto_ou_none(teto_video),
        teto_dia=_teto_ou_none(teto_dia),
        congelar=congelar is not False,
    )


# ---------------------------------------------------------------- resolver no banco


def preparar(
    session: Session,
    project: Project,
    recipe_id: str,
    pedido: dict[str, Any],
    provedores: dict[str, str],
    personagem_id: str | None,
    *,
    usar: bool = True,
) -> Juncao:
    """Lê a versão em vigor e os valores NA SESSÃO de quem cria o trabalho e junta."""
    if pedido.get("aprovar_roteiro") is False or str(pedido.get("aprovar_roteiro")).lower() in (
        "false", "0", "nao", "não"
    ):  # fmt: skip
        raise PadroesErro(ROTEIRO_SEMPRE_LIDO)
    if pedido.get("qualidade") not in (None, "", *NIVEIS_QUALIDADE):
        raise PadroesErro(f"nível de qualidade '{pedido['qualidade']}' não existe: use "
                          f"{', '.join(NIVEIS_QUALIDADE)}")  # fmt: skip
    pedido = {k: v for k, v in pedido.items() if k != "aprovar_roteiro"}
    versao, valores = vigentes(session, project) if usar else (0, {})
    juncao = juntar(recipe_id, pedido, provedores, personagem_id, valores, versao)
    if juncao.teto_video is not None:
        teto = get_settings().spend_cap_usd
        if juncao.teto_video <= 0:
            raise PadroesErro(
                f"teto por vídeo de US$ {juncao.teto_video:.2f}: use um valor maior que zero "
                "(zero não quer dizer \"sem teto\"; para não ter teto próprio, deixe em branco)"
            )
        if juncao.teto_video > teto + 1e-9:
            raise PadroesErro(
                f"teto por vídeo de US$ {juncao.teto_video:.2f}: precisa ser maior que zero e "
                f"até o teto da instalação (US$ {teto:.2f}, FABRICA_SPEND_CAP_USD no .env)"
            )
    if juncao.teto_dia is not None and juncao.teto_dia <= 0:
        raise PadroesErro(
            f"o teto por dia do projeto está em US$ {juncao.teto_dia:.2f}: use um valor maior "
            "que zero nos padrões do projeto (ou deixe em branco para não ter teto por dia)"
        )
    if usar and valores.get("cenario.modo") == "novo_por_video" and \
            juncao.campos.get("cenario.modo", {}).get("origem") == ORIGEM_PROJETO:  # fmt: skip
        juncao.cenario["exigir"] = True
    return juncao


def aplicar_imagens(
    session: Session, juncao: Juncao, params: dict[str, Any], grupos_do_pedido: set[str]
) -> None:
    """Roupa e cenário do projeto viram imagens por papel (`referencias_por_papel`).

    `grupos_do_pedido`: papéis que o próprio trabalho já trouxe nas referências (roupa,
    cenário...). O que o trabalho trouxe vale mais que o padrão do projeto.
    """
    if juncao.recipe_id not in _RECEITAS_COM_REFERENCIAS:
        return
    porpapel: dict[str, list[str]] = {
        k: list(v) for k, v in (params.get("referencias_por_papel") or {}).items()
    }
    ficha_roles: dict[str, str] = dict(params.get("ficha") or {})
    for tipo, info, prefixo in (("roupa", juncao.roupa, "roupa:assinatura"),
                                ("cenario", juncao.cenario, "cenario:")):  # fmt: skip
        modo = info.get("modo")
        trouxe = tipo in grupos_do_pedido or not _vazio(params.get(tipo)) and \
            juncao.campos.get(f"{tipo}.texto", {}).get("origem") == ORIGEM_TRABALHO
        if info.get("exigir") and not trouxe:
            raise PadroesErro(
                "este projeto pede um cenário novo em cada vídeo: escolha uma referência de "
                "cenário ou escreva o cenário deste vídeo"
            )
        if trouxe or modo in (None, "original", "novo_por_video"):
            if trouxe and modo not in (None, "original"):
                juncao.campos[f"{tipo}.modo"]["ignorado"] = "o vídeo trouxe o próprio " + tipo
            continue
        ids: list[str] = []
        ref_id = info.get("referencia_id")
        if modo in ("referencia", "padrao") and ref_id:
            ref = session.get(Referencia, ref_id)
            if ref is None or ref.tipo != tipo:
                raise PadroesErro(f"a referência de {tipo} dos padrões não existe mais: "
                                  "escolha outra na aba Padrões")  # fmt: skip
            ids = [ref.artifact_id]
        elif modo in ("assinatura", "padrao"):
            ids = [aid for papel, aid in sorted(ficha_roles.items()) if papel.startswith(prefixo)]
        if not ids:
            raise PadroesErro(
                f"o padrão de {tipo} do projeto ('{modo}') não tem imagem: "
                + ("gere o grupo Roupa assinatura na ficha" if tipo == "roupa"
                   else "escolha uma referência de cenário ou gere o grupo Cenário na ficha")
            )  # fmt: skip
        porpapel[tipo] = [*porpapel.get(tipo, []), *(i for i in ids
                                                    if i not in porpapel.get(tipo, []))]
        juncao.campos[f"{tipo}.modo"]["imagens"] = ids
    if porpapel:
        params["referencias_por_papel"] = porpapel


def gravar(
    session: Session, job: Job, juncao: Juncao, source: Source | None, *, por: str = "painel"
) -> dict[str, Any]:
    """Fotografia no trabalho + modelos congelados (decisões 5 e 6). Mesma sessão da criação."""
    modelos: dict[str, dict[str, Any]] = {}
    for task in job.tasks:
        cap = task.capability
        if task.provider_override:
            entry = catalog.choose(cap, task.provider_override)
            modelos.setdefault(cap, {"id": entry.id,
                                     "origem": juncao.origem_provedores.get(cap, ORIGEM_TRABALHO)})
            continue
        try:
            entry = catalog.choose(cap)
        except catalog.CatalogError:
            modelos[cap] = {"id": None, "motivo": "sem campeão no catálogo"}
            continue
        if juncao.congelar:
            task.provider_override = entry.id  # congelado: trocar o campeão não muda este
        modelos.setdefault(cap, {"id": entry.id, "origem": ORIGEM_FABRICA, "campeao": True,
                                 "congelado": juncao.congelar})  # fmt: skip
    sem_campeao = sorted(c for c, m in modelos.items() if m["id"] is None)
    avisos = list(juncao.avisos)
    for cap in sem_campeao:
        avisos.append(
            f"falta escolher quem faz {catalog.nome_amigavel(cap)[0]}: o vídeo vai parar nessa "
            f"parte até você escolher uma opção em '{catalog.nome_amigavel(cap)[1]}'"
        )
    pagos = set(metered_ids())
    usa_pago = any(
        m["id"] and catalog.choose(cap, m["id"]).provider in pagos for cap, m in modelos.items()
    )
    if usa_pago and get_settings().spend_cap_usd <= 0:
        avisos.append(
            f"este vídeo tem etapa paga e o gasto pago está desligado: {gastos.PARA_LIBERAR}. "
            "Até lá, ele para na "
            "primeira etapa paga (sem gastar nada)."
        )
    params = job.params or {}
    ficha_info = None
    if params.get("personagem_id") and "ficha" in params:
        ficha_info = {"personagem_id": params["personagem_id"],
                      "versao": params.get("ficha_versao"),
                      "artefatos": dict(params.get("ficha") or {})}  # fmt: skip
    semente = params.get("semente", _SEMENTE_DO_PLANO.get(job.recipe))
    if "semente_base" in juncao.campos and juncao.campos["semente_base"].get("aplica", True):
        juncao.campos["semente_base"].setdefault("valor_usado", semente)
    fotografia = {
        "versao_projeto": juncao.versao,
        "receita": job.recipe,
        "campos": juncao.campos,
        "mudados_neste_video": juncao.mudados(),
        "ficha": ficha_info,
        "modelos": modelos,
        "semente_base": semente,
        "tetos": {"por_video_usd": juncao.teto_video, "por_dia_usd": juncao.teto_dia,
                  "instalacao_usd": get_settings().spend_cap_usd},
        "fonte_divisao": ((source.meta or {}).get("divisao") if source else None),
        "alteracoes": [],
        "avisos": avisos,
        "criado_por": por,
        "criado_em": now().isoformat(),
    }  # fmt: skip
    job.padroes = fotografia
    session.flush()
    return fotografia


# ---------------------------------------------------------------- leitura e comparação


def efetivos(session: Session, project: Project) -> dict[str, Any]:
    """Para a aba Padrões: versão, valores e, por campo, o valor efetivo e a origem."""
    from fabrica import personagens

    versao_atual, valores = vigentes(session, project)
    campos = []
    for d in CAMPOS:
        definido = d.nome in valores
        campos.append({
            "nome": d.nome, "rotulo": d.rotulo, "grupo": d.grupo, "tipo": d.tipo,
            "opcoes": list(d.opcoes), "rotulos": list(d.rotulos), "ajuda": d.ajuda,
            "valor": valores.get(d.nome), "origem": ORIGEM_PROJETO if definido else ORIGEM_FABRICA,
            "minimo": d.minimo, "maximo": d.maximo,
        })  # fmt: skip
    avisos: list[str] = []
    pid = valores.get("personagem_id")
    character = session.get(Character, pid) if pid else None
    ficha_atual = None
    if character is not None:
        ficha_atual = personagens.versao_da_ficha(character)
        usada = valores.get("ficha_versao")
        if usada and ficha_atual > usada:
            avisos.append(f"há ficha v{ficha_atual}; seus vídeos usam a v{usada}")
    try:
        catalog.choose(Cap.REPLACE_CHARACTER, (valores.get("provedores") or {}).get(
            Cap.REPLACE_CHARACTER))
    except catalog.CatalogError:
        avisos.append("o modelo de vídeo (troca de personagem) não tem campeão no catálogo: "
                      "escolha um em Modelos, senão o vídeo para nessa etapa")  # fmt: skip
    simulados = [
        f"{cap}: {modelo}" for cap, modelo in (valores.get("provedores") or {}).items()
        if "simulado" in modelo or _estado(cap, modelo) == "bancada"
    ]  # fmt: skip
    if simulados:
        avisos.append("modelo de teste (simulado) escolhido — o vídeo sai SIMULADO: "
                      + ", ".join(simulados))  # fmt: skip
    if get_settings().spend_cap_usd <= 0:
        avisos.append("gasto pago desligado: etapas pagas param até você definir "
                      "FABRICA_SPEND_CAP_USD no .env")  # fmt: skip
    # Para o formulário "Novo trabalho": o valor do projeto já com o nome do parâmetro.
    parametros = {d.param: valores[d.nome] for d in CAMPOS if d.param and d.nome in valores}
    if "semente_base" in valores:
        parametros["semente"] = valores["semente_base"]
    preferidos = dict(valores.get("provedores") or {})
    if valores.get("voz.provedor"):
        preferidos.setdefault(Cap.SPEECH, valores["voz.provedor"])
    if valores.get("juiz.provedor"):
        preferidos.setdefault(Cap.JUDGE, valores["juiz.provedor"])
    return {
        "versao": versao_atual,
        "valores": valores,
        "parametros": parametros,
        "parametros_com_padrao": sorted({d.param for d in CAMPOS if d.param} | {"semente"}),
        "provedores": preferidos,
        "personagem_id": valores.get("personagem_id"),
        "campos": campos,
        "travas": [
            {"nome": k, "texto": procedencia.texto_da_trava(procedencia.nivel_terceiros(project))
             if k == "terceiros" else v}
            for k, v in TRAVAS.items()
        ],  # fmt: skip
        "terceiros": procedencia.info_terceiros(project),
        "avisos": avisos,
        "ficha_atual": ficha_atual,
        "teto_instalacao_usd": get_settings().spend_cap_usd,
        "trabalhos_em_versao_antiga": trabalhos_em_versao_antiga(session, project),
    }


def _estado(cap: str, modelo: str) -> str | None:
    return next((e.state for e in catalog.load()
                 if e.capability == cap and modelo in (e.id, e.provider)), None)  # fmt: skip


def _achatar(fotografia: dict[str, Any]) -> dict[str, Any]:
    plano: dict[str, Any] = {}
    for nome, c in (fotografia.get("campos") or {}).items():
        plano[f"campo:{nome}"] = (c.get("valor"), c.get("origem"))
    for cap, m in (fotografia.get("modelos") or {}).items():
        plano[f"modelo:{cap}"] = m.get("id")
    ficha_info = fotografia.get("ficha") or {}
    plano["ficha:versao"] = ficha_info.get("versao")
    plano["ficha:artefatos"] = ficha_info.get("artefatos")
    plano["versao_projeto"] = fotografia.get("versao_projeto")
    plano["semente_base"] = fotografia.get("semente_base")
    plano["tetos"] = fotografia.get("tetos", {}).get("por_video_usd")
    return plano


def comparar(session: Session, job_a: str, job_b: str) -> dict[str, Any]:
    """Só o que difere entre as fotografias de dois trabalhos + modelo de cada entregue."""
    a, b = session.get(Job, job_a), session.get(Job, job_b)
    if a is None or b is None:
        raise PadroesErro("trabalho não encontrado para comparar")
    pa, pb = _achatar(a.padroes or {}), _achatar(b.padroes or {})
    diferentes = [
        {"campo": k, "a": pa.get(k), "b": pb.get(k)}
        for k in sorted(set(pa) | set(pb)) if pa.get(k) != pb.get(k)
    ]  # fmt: skip

    def entregues(job: Job) -> dict[str, Any]:
        out = {}
        for task in job.tasks:
            good = task.last_good_attempt
            if good is not None:
                out[task.key] = {"modelo": good.model, "versao": good.model_version,
                                 "provedor": good.provider}  # fmt: skip
        return out

    return {
        "a": job_a, "b": job_b,
        "antigos": [j for j, p in ((job_a, a.padroes), (job_b, b.padroes)) if not p],
        "diferentes": diferentes,
        "tentativas": {"a": entregues(a), "b": entregues(b)},
    }  # fmt: skip

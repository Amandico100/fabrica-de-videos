"""Ficha de personagem (SPEC-004): regras puras, sem banco.

- Lista fechada de papéis de imagem e os dois tamanhos de ficha (mínima e padrão).
- Formato e validação da bíblia escrita (`Character.bible`).
- Escolha das imagens da ficha pelo enquadramento medido de cada tomada.

Quem tem sessão de banco (API, linha de comando, `fabrica.personagens`) usa estas regras;
as receitas também, e continuam puras.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

MESTRE = "mestre"
LEGADO_FRENTE = "frente"  # personagens antigos: vale como mestre quando não há mestre

PAPEIS_FIXOS = (
    MESTRE,
    "tres_quartos_esq",
    "tres_quartos_dir",
    "perfil",
    "meio_corpo",
    "corpo_inteiro",
    "maos",
    # ficha completa (versão 2)
    "perfil_esq",
    "perfil_dir",
    "de_cima",
    "de_baixo",
    "nuca",
    "dentes",
    "corpo_tres_quartos",
    "corpo_perfil",
    "corpo_costas",
    "sentado",
    "maos_dorso",
    "maos_palma",
    "maos_objeto",
)
PREFIXOS = ("expressao:", "roupa:", "cenario:")

FICHA_MINIMA = ["tres_quartos_esq", "tres_quartos_dir", "perfil", "meio_corpo", "corpo_inteiro"]
EXPRESSOES = [
    "sorriso", "gargalhada", "seria", "surpresa", "pensativa", "falando",
    "piscando", "preocupada", "confiante", "triste", "empolgada", "duvida",
]  # fmt: skip
FICHA_PADRAO = [*FICHA_MINIMA, *(f"expressao:{e}" for e in EXPRESSOES), "maos", "roupa:assinatura"]
TAMANHOS = {"minima": FICHA_MINIMA, "padrao": FICHA_PADRAO}  # "completa": ver POSES_COMPLETA

# Imagem sem rosto visível não recebe nota de semelhança: vai direto para revisão manual.
SEM_ROSTO = {"maos"}

# ------------------------------------------------------------------ ficha completa (versão 2)

# Tipo de conferência de cada pose. Nunca mostrar como "conferida" o que não foi medido.
CONF_ROSTO = "rosto"  # rosto de frente ou 3/4: semelhança local (YuNet+SFace), limiar do conferente
CONF_ANGULO = "angulo"  # perfil, de cima, de baixo: semelhança local com limiar próprio
CONF_OLHO = "olho"  # nuca, costas, mãos, dentes, cenário: sem medidor local, conferir no olho
# 💭 Não calibrado: o SFace dá nota mais baixa de perfil (prova5: perfil 0,58 contra 0,76–0,89
# das outras). Configurável por `limiar_angulo`; calibrar no D3 com pares por ângulo.
LIMIAR_ANGULO_PADRAO = 0.30

NIVEIS = ("minima", "padrao", "completa")
GRUPOS = ("giro", "expressoes", "dentes", "corpo", "maos", "roupa", "cenario")
ROTULO_GRUPO = {
    "giro": "Giro do rosto",
    "expressoes": "Expressões",
    "dentes": "Dentes",
    "corpo": "Corpo",
    "maos": "Mãos",
    "roupa": "Roupa assinatura",
    "cenario": "Cenário padrão",
}
# Âncora de corpo: as poses do grupo "corpo" depois da primeira usam o rosto-mestre E esta
# imagem aprovada, para o corpo não mudar de uma pose para outra.
CORPO_MESTRE = "corpo_inteiro"

ROUPA_NEUTRA = (
    "Wearing the same plain neutral clothing: a fitted plain light-gray t-shirt and dark "
    "jeans, no logos, no accessories covering the face."
)
FUNDO_NEUTRO = "Plain light-gray background, soft even diffuse light"


@dataclass(frozen=True)
class Pose:
    """Uma imagem da ficha completa: chave estável (o papel), grupo, pedido e conferência."""

    papel: str
    grupo: str
    rotulo: str  # em português, para o painel
    detalhe: str  # pedaço do pedido em inglês
    conferencia: str
    boca_aberta: bool = False  # leva a descrição dos dentes no pedido
    roupa: str = "neutra"  # neutra | assinatura
    sem_pessoa: bool = False  # cenário vazio
    ancora_corpo: bool = False  # mestre + corpo-mestre aprovado


def _p(papel: str, grupo: str, rotulo: str, detalhe: str, conferencia: str, **kw: Any) -> Pose:
    return Pose(papel, grupo, rotulo, detalhe, conferencia, **kw)


POSES_COMPLETA: tuple[Pose, ...] = (
    # giro (7): mesma roupa neutra, fundo cinza
    _p("tres_quartos_esq", "giro", "3/4 esquerda",
       "head and shoulders, head turned three-quarters toward the left side of the frame",
       CONF_ROSTO),
    _p("tres_quartos_dir", "giro", "3/4 direita",
       "head and shoulders, head turned three-quarters toward the right side of the frame",
       CONF_ROSTO),
    _p("perfil_esq", "giro", "Perfil esquerdo",
       "head and shoulders, full side profile, nose pointing to the left side of the frame",
       CONF_ANGULO),
    _p("perfil_dir", "giro", "Perfil direito",
       "head and shoulders, full side profile, nose pointing to the right side of the frame",
       CONF_ANGULO),
    _p("de_cima", "giro", "De cima",
       "head and shoulders seen slightly from above (high camera angle), looking up at the "
       "camera", CONF_ANGULO),
    _p("de_baixo", "giro", "De baixo",
       "head and shoulders seen slightly from below (low camera angle), looking at the camera",
       CONF_ANGULO),
    _p("nuca", "giro", "Nuca", "back of the head and shoulders, seen from behind, face not "
       "visible, showing the hair from the back", CONF_OLHO),
    # expressões (9): close de frente
    _p("expressao:sorriso_fechado", "expressoes", "Sorriso fechado",
       "close-up portrait, front view, gentle closed-mouth smile", CONF_ROSTO),
    _p("expressao:sorriso_dentes", "expressoes", "Sorriso com dentes (frente)",
       "close-up portrait, front view, wide open smile showing the upper teeth clearly",
       CONF_ROSTO, boca_aberta=True),
    _p("expressao:sorriso_dentes_tres_quartos", "expressoes", "Sorriso com dentes (3/4)",
       "close-up portrait, head turned three-quarters to the left, wide open smile showing the "
       "upper teeth clearly", CONF_ROSTO, boca_aberta=True),
    _p("expressao:riso", "expressoes", "Riso",
       "close-up portrait, front view, laughing naturally with the mouth open", CONF_ROSTO,
       boca_aberta=True),
    _p("expressao:falando_a", "expressoes", "Falando \"A\"",
       "close-up portrait, front view, mid-speech saying the vowel 'A', mouth open", CONF_ROSTO,
       boca_aberta=True),
    _p("expressao:falando_o", "expressoes", "Falando \"O\"",
       "close-up portrait, front view, mid-speech saying the vowel 'O', lips rounded",
       CONF_ROSTO, boca_aberta=True),
    _p("expressao:surpresa", "expressoes", "Surpresa",
       "close-up portrait, front view, surprised expression, eyebrows raised, mouth slightly "
       "open", CONF_ROSTO, boca_aberta=True),
    _p("expressao:seria", "expressoes", "Séria",
       "close-up portrait, front view, serious neutral expression, mouth closed", CONF_ROSTO),
    _p("expressao:olhos_fechados", "expressoes", "Olhos fechados",
       "close-up portrait, front view, eyes gently closed, relaxed face, mouth closed",
       CONF_ROSTO),
    # dentes (1): a régua dos dentes
    _p("dentes", "dentes", "Close dos dentes",
       "extreme close-up of the mouth only, smiling wide, upper and lower teeth sharp and in "
       "focus, lips and chin visible, eyes out of frame", CONF_OLHO, boca_aberta=True),
    # corpo (6): o primeiro é o corpo-mestre; os outros ancoram nele
    _p("corpo_inteiro", "corpo", "Corpo inteiro (frente)",
       "full body shot from head to feet, standing, facing the camera, arms relaxed",
       CONF_ROSTO),
    _p("corpo_tres_quartos", "corpo", "Corpo inteiro (3/4)",
       "full body shot from head to feet, standing, body turned three-quarters to the left",
       CONF_ROSTO, ancora_corpo=True),
    _p("corpo_perfil", "corpo", "Corpo inteiro (perfil)",
       "full body shot from head to feet, standing, full side profile facing the left side of "
       "the frame", CONF_ANGULO, ancora_corpo=True),
    _p("corpo_costas", "corpo", "Corpo inteiro (costas)",
       "full body shot from head to feet, standing, seen from behind, face not visible",
       CONF_OLHO, ancora_corpo=True),
    _p("meio_corpo", "corpo", "Meio corpo",
       "medium shot from the waist up, facing the camera, arms visible", CONF_ROSTO,
       ancora_corpo=True),
    _p("sentado", "corpo", "Sentada",
       "full body, sitting on a simple stool, facing the camera, hands resting on the knees",
       CONF_ROSTO, ancora_corpo=True),
    # mãos (3)
    _p("maos_dorso", "maos", "Mãos (dorso)",
       "close-up of both hands only, back of the hands toward the camera, five fingers each, no "
       "face in frame", CONF_OLHO),
    _p("maos_palma", "maos", "Mãos (palma)",
       "close-up of both hands only, palms open toward the camera, five fingers each, no face "
       "in frame", CONF_OLHO),
    _p("maos_objeto", "maos", "Mãos segurando objeto",
       "close-up of one hand holding a small plain white box the size of a product, five "
       "fingers, no face in frame", CONF_OLHO),
    # roupa assinatura (2)
    _p("roupa:assinatura_meio_corpo", "roupa", "Roupa assinatura (meio corpo)",
       "medium shot from the waist up, facing the camera", CONF_ROSTO, roupa="assinatura"),
    _p("roupa:assinatura_corpo_inteiro", "roupa", "Roupa assinatura (corpo inteiro)",
       "full body shot from head to feet, standing, facing the camera", CONF_ROSTO,
       roupa="assinatura"),
    # cenário padrão (3): sem pessoa
    _p("cenario:frente", "cenario", "Cenário (de frente)",
       "the empty set seen from the front, vertical 9:16 framing as in a talking-head video",
       CONF_OLHO, sem_pessoa=True),
    _p("cenario:esquerda", "cenario", "Cenário (lado esquerdo)",
       "the empty set seen from slightly to the left, vertical 9:16 framing", CONF_OLHO,
       sem_pessoa=True),
    _p("cenario:direita", "cenario", "Cenário (lado direito)",
       "the empty set seen from slightly to the right, vertical 9:16 framing", CONF_OLHO,
       sem_pessoa=True),
)  # fmt: skip
POSES = {p.papel: p for p in POSES_COMPLETA}
TOTAL_COMPLETA = len(POSES_COMPLETA) + 1  # + o rosto-mestre = 32
# Imagens da ficha que mostram os dentes do personagem (vão junto no quadro-chave e no juiz).
PAPEIS_DENTES = ("expressao:sorriso_dentes", "dentes")


def conferencia_de(papel: str) -> str:
    """Como a imagem deste papel é conferida: rosto, angulo (limiar próprio) ou olho."""
    if papel in POSES:
        return POSES[papel].conferencia
    if papel in SEM_ROSTO:
        return CONF_OLHO
    if papel == "perfil":
        return CONF_ANGULO
    return CONF_ROSTO


def papeis_do_nivel(nivel: str, grupos: list[str] | None = None) -> list[str]:
    """Papéis a gerar (sem o mestre). Na completa dá para pedir só alguns grupos."""
    if nivel not in NIVEIS:
        raise ValueError(f"nível de ficha '{nivel}' não existe (use minima, padrao ou completa)")
    if nivel != "completa":
        if grupos:
            raise ValueError("grupos só existem na ficha completa (use --nivel completa)")
        return list(TAMANHOS[nivel])
    pedidos = list(grupos or GRUPOS)
    invalidos = [g for g in pedidos if g not in GRUPOS]
    if invalidos:
        raise ValueError(
            f"grupo(s) {', '.join(invalidos)} não existe(m). Use: {', '.join(GRUPOS)}"
        )
    return [p.papel for p in POSES_COMPLETA if p.grupo in pedidos]


def progresso(papeis_presentes: set[str] | list[str]) -> dict[str, Any]:
    """Quanto da ficha completa já existe: "12 de 32", por grupo e por pose."""
    presentes = set(papeis_presentes)
    grupos = []
    for grupo in GRUPOS:
        poses = [p for p in POSES_COMPLETA if p.grupo == grupo]
        grupos.append({
            "grupo": grupo,
            "rotulo": ROTULO_GRUPO[grupo],
            "feitas": sum(p.papel in presentes for p in poses),
            "total": len(poses),
            "poses": [
                {"papel": p.papel, "rotulo": p.rotulo, "feita": p.papel in presentes,
                 "conferencia": p.conferencia}
                for p in poses
            ],
        })  # fmt: skip
    feitas = sum(g["feitas"] for g in grupos) + (1 if MESTRE in presentes else 0)
    return {"feitas": feitas, "total": TOTAL_COMPLETA, "grupos": grupos}

# Convenção de lado: "esq" = rosto virado para a ESQUERDA do quadro (nariz apontando para a
# esquerda de quem olha). Vale igual para o medidor de enquadramento e para os pedidos.
_PEDIDOS = {
    "tres_quartos_esq": "head turned three-quarters toward the left side of the frame",
    "tres_quartos_dir": "head turned three-quarters toward the right side of the frame",
    "perfil": "full side profile view, face turned 90 degrees",
    "meio_corpo": "medium shot from the waist up, arms visible",
    "corpo_inteiro": "full body shot from head to feet, standing",
    "maos": "close-up of the hands only, no face in frame",
}


def papel_valido(papel: str) -> bool:
    if papel in PAPEIS_FIXOS:
        return True
    return any(papel.startswith(p) and re.fullmatch(r"[a-z0-9_]+", papel[len(p):])
               for p in PREFIXOS)  # fmt: skip


def chave(papel: str) -> str:
    """Pedaço de chave de tarefa seguro para nome de pasta (o Windows não aceita ':')."""
    return papel.replace(":", "-")


def dentes_do_pedido(biblia: dict[str, Any] | None) -> str:
    """Descrição dos dentes: a da bíblia ou, vazia, o padrão de dentes bonitos e naturais."""
    from fabrica.providers._imagem_por_referencia import DENTES_PADRAO

    texto = str((biblia or {}).get("dentes") or "").strip().rstrip(".")
    return texto or DENTES_PADRAO


def roupa_assinatura(biblia: dict[str, Any] | None) -> str:
    """Roupa assinatura: o campo próprio ou, se vazio, a 1ª do guarda-roupa (SPEC-004)."""
    b = biblia or {}
    texto = str(b.get("roupa_assinatura") or "").strip()
    if not texto and isinstance(b.get("guarda_roupa"), list) and b["guarda_roupa"]:
        primeira = b["guarda_roupa"][0]
        texto = str(primeira.get("descricao") or primeira.get("nome") or "").strip()
    return texto


def pedido_completo(papel: str, biblia: dict[str, Any] | None, *, ancora_corpo: bool) -> str:
    """Pedido de uma pose da ficha completa (inglês). Toda imagem parte do rosto-mestre
    congelado (Image 1); com `ancora_corpo`, a Image 2 é o corpo-mestre aprovado."""
    pose = POSES[papel]
    b = biblia or {}
    aparencia = str(b.get("aparencia") or "").strip()
    if pose.sem_pessoa:
        cenario = str(b.get("cenario_padrao") or "").strip().rstrip(".")
        if not cenario:
            raise ValueError(
                "escreva o cenário padrão na bíblia (campo 'cenário padrão') antes de gerar "
                "o grupo cenário"
            )
        return (
            f"Photorealistic photo of the empty set where the person in the reference image "
            f"records her videos: {cenario}. {pose.detalhe}. No person, no people, no body "
            "parts in the image; the reference image is only for the mood, not to be drawn. "
            "Natural light, real textures, no text, no watermark."
        )
    frases = [
        "Same person as in Image 1, keeping exactly the same face, identity, skin tone and "
        f"hair. {pose.detalhe}."
    ]
    if pose.roupa == "assinatura":
        roupa = roupa_assinatura(b).rstrip(".")
        if not roupa:
            raise ValueError(
                "escreva a roupa assinatura na bíblia (campo 'roupa assinatura') antes de gerar "
                "o grupo roupa"
            )
        frases.append(f"Wearing the signature outfit: {roupa}.")
    else:
        frases.append(ROUPA_NEUTRA)
    if ancora_corpo:
        frases.append(
            "Image 2 is the approved full-body photo of this same person: keep exactly the same "
            "body shape, height, proportions and clothing; only the pose changes."
        )
    if pose.boca_aberta:
        frases.append(
            f"Teeth: {dentes_do_pedido(b)}. The teeth look photorealistic, with the small "
            "irregularities of real teeth, never a flat white strip."
        )
    ignorar = [str(t).strip() for t in (b.get("tracos_a_ignorar") or []) if str(t).strip()]
    if ignorar:
        frases.append(f"Never add these traits: {'; '.join(ignorar)}.")
    frases.append(f"{FUNDO_NEUTRO}, photorealistic, natural skin texture.")
    if aparencia:
        frases.append(f"Person: {aparencia}")
    return " ".join(frases)


# ------------------------------------------------------------------ ficha feita fora (ChatGPT)

# Pacote de pedidos para gerar a ficha completa fora da fábrica e importar depois. O número
# de cada arquivo é FIXO (a posição da pose em POSES_COMPLETA), então o nome não muda quando
# o pacote pula grupos ou papéis já aprovados, e o corpo-mestre (18) vem antes das poses que
# ancoram nele (19 a 23).
ARQUIVO_MESTRE_EXTERNO = "00-rosto-mestre.png"
ARQUIVO_CORPO_EXTERNO = "00-corpo-mestre.png"  # corpo-mestre já aprovado, quando há
EXTERNA_EXTENSOES = (".png", ".jpg", ".jpeg", ".webp")
EXTERNA_MAX_MB = 25
_NOME_EXTERNO = re.compile(r"(\d{2})-([a-z0-9_]+(?:-[a-z0-9_]+)?)")


def numero_externo(papel: str) -> int:
    return [p.papel for p in POSES_COMPLETA].index(papel) + 1


def nome_externo(papel: str, extensao: str = ".png") -> str:
    """Nome do arquivo a salvar para a pose: `03-perfil_esq.png`. O ':' dos papéis com
    prefixo vira '-' (o Windows não aceita ':'); a volta é única (`papel_do_nome`)."""
    return f"{numero_externo(papel):02d}-{chave(papel)}{extensao}"


def _partes_do_nome(nome: str) -> tuple[int, str] | None:
    """(número, papel) de um nome de arquivo no formato do pacote, sem conferir o número."""
    baixo = nome.lower()
    extensao = next((e for e in EXTERNA_EXTENSOES if baixo.endswith(e)), None)
    if extensao is None:
        return None
    achado = _NOME_EXTERNO.fullmatch(baixo[: -len(extensao)])
    if achado is None:
        return None
    papel = achado.group(2).replace("-", ":", 1)
    if papel not in POSES:
        return None
    return int(achado.group(1)), papel


def papel_do_nome(nome: str) -> str | None:
    """Papel de um arquivo do pacote (`03-perfil_esq.png` → `perfil_esq`); None se o nome não
    é exatamente um dos do pacote (número e pose certos, extensão de imagem)."""
    partes = _partes_do_nome(nome)
    if partes is None or partes[0] != numero_externo(partes[1]):
        return None
    return partes[1]


def dica_do_nome(nome: str) -> str:
    """Por que o nome não casou, dizendo o que fazer."""
    partes = _partes_do_nome(nome)
    if partes is not None:
        return f"número errado no nome: o certo é {nome_externo(partes[1])}"
    return (
        "nome não reconhecido: salve com o nome exato que está no PEDIDOS.md "
        "(ex.: 03-perfil_esq.png)"
    )


def pedidos_externos(
    biblia: dict[str, Any] | None, papeis: list[str]
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Pedidos do pacote externo, na ordem do pacote: ([pedido], [papel sem pedido + motivo]).

    O texto é EXATAMENTE `pedido_completo` (mesma fonte da ficha gerada pelo motor). As poses
    que ancoram no corpo-mestre saem com a frase da Image 2: quem gera anexa o corpo inteiro.
    """
    pedidos: list[dict[str, Any]] = []
    faltam: list[dict[str, str]] = []
    for pose in POSES_COMPLETA:
        if pose.papel not in papeis:
            continue
        try:
            texto = pedido_completo(pose.papel, biblia, ancora_corpo=pose.ancora_corpo)
        except ValueError as exc:
            faltam.append({"papel": pose.papel, "rotulo": pose.rotulo, "motivo": str(exc)})
            continue
        pedidos.append({
            "numero": numero_externo(pose.papel),
            "papel": pose.papel,
            "rotulo": pose.rotulo,
            "grupo": pose.grupo,
            "arquivo": nome_externo(pose.papel),
            "conferencia": pose.conferencia,
            "ancora_corpo": pose.ancora_corpo,
            "sem_pessoa": pose.sem_pessoa,
            "pedido": texto,
        })  # fmt: skip
    return pedidos, faltam


def pedido(papel: str, aparencia: str) -> str:
    """Pedido de imagem para um papel da ficha, mantendo a mesma pessoa da referência."""
    if papel.startswith("expressao:"):
        detalhe = f"facial expression: {papel.split(':', 1)[1].replace('_', ' ')}, front view"
    elif papel.startswith("roupa:"):
        detalhe = f"full body, wearing the signature outfit '{papel.split(':', 1)[1]}'"
    else:
        detalhe = _PEDIDOS.get(papel, papel.replace("_", " "))
    base = (
        "Same person as in the reference image, keeping exactly the same face, identity, "
        f"skin tone and hair. {detalhe}. Plain light-gray background, soft even light, "
        "photorealistic, natural skin texture."
    )
    return f"{base} Person: {aparencia}" if aparencia else base


def pedido_rosto(aparencia: str) -> str:
    return (
        f"Photorealistic smartphone photo of {aparencia}. Front-facing, looking at the camera, "
        "neutral and friendly expression, head and shoulders, whole face visible, plain "
        "light-gray background, soft natural light, no heavy makeup, real skin texture with "
        "pores, not retouched."
    )


# ------------------------------------------------------------------ bíblia

_TITULO_REGULAMENTADO = re.compile(
    r"\b(dr|dra|doutor|doutora|crm|cro|oab|crea|crp|crn|coren|crf|crefito|cref|crmv|"
    r"cau|crc|cfm|cfo)\b\.?",
    re.IGNORECASE,
)


def _tem_data(valor: Any, campo: str) -> bool:
    return isinstance(valor, dict) and valor.get(campo) is True and bool(valor.get("data"))


def validar_biblia(biblia: dict[str, Any], *, para_aprovar: bool = False) -> list[str]:
    """Problemas da bíblia, em português e dizendo o que fazer. Lista vazia = válida.

    `para_aprovar`: também exige as duas declarações que liberam a ficha.
    """
    return [msg for _, msg in erros_por_campo(biblia, para_aprovar=para_aprovar)]


def erros_por_campo(biblia: dict[str, Any], *, para_aprovar: bool = False) -> list[tuple[str, str]]:
    """Os mesmos problemas de `validar_biblia`, cada um com o campo a que pertence (para o
    painel mostrar o erro embaixo do campo certo)."""
    erros: list[tuple[str, str]] = []
    aparencia = biblia.get("aparencia")
    if not isinstance(aparencia, str) or not aparencia.strip():
        erros.append((
            "aparencia", "escreva a aparência (um parágrafo: rosto, cabelo, corpo; sem cenário)"
        ))
    idade = biblia.get("idade_aparente")
    if isinstance(idade, bool) or not isinstance(idade, int | float):
        erros.append(("idade_aparente", "informe a idade aparente (um número, 21 ou mais)"))
    elif idade < 21:
        erros.append(("idade_aparente", "a idade aparente precisa ser 21 ou mais"))
    profissao = biblia.get("profissao_declarada")
    if profissao is not None:
        if not isinstance(profissao, str):
            erros.append(("profissao_declarada", "a profissão declarada precisa ser um texto"))
        elif _TITULO_REGULAMENTADO.search(profissao):
            erros.append((
                "profissao_declarada",
                "a profissão declarada não pode ter título de profissão regulamentada "
                "(Dr., Dra., CRM, CRO, OAB, CREA e semelhantes); descreva sem o título",
            ))  # fmt: skip
    nunca = biblia.get("nunca_muda")
    if not isinstance(nunca, list) or not nunca or not all(isinstance(x, str) for x in nunca):
        erros.append((
            "nunca_muda", "liste os traços que nunca mudam (ex.: cor dos olhos, pinta, rosto)"
        ))
    for campo in ("pode_mudar",):
        valor = biblia.get(campo)
        if valor is not None and not (
            isinstance(valor, list) and all(isinstance(x, str) for x in valor)
        ):
            erros.append((campo, f"'{campo}' precisa ser uma lista de textos"))
    roupas = biblia.get("guarda_roupa")
    if roupas is not None and not (
        isinstance(roupas, list)
        and all(isinstance(r, dict) and r.get("nome") and "descricao" in r for r in roupas)
    ):
        erros.append(("guarda_roupa", "o guarda-roupa precisa ser uma lista de {nome, descricao}"))
    erros += _erros_campos_v2(biblia)
    if para_aprovar:
        if not _tem_data(biblia.get("nao_e_pessoa_real"), "declarado"):
            erros.append((
                "nao_e_pessoa_real",
                "declare, com data, que a personagem não é uma pessoa real "
                "(campo nao_e_pessoa_real) antes de aprovar a ficha",
            ))  # fmt: skip
        if not _tem_data(biblia.get("busca_reversa"), "feita"):
            erros.append((
                "busca_reversa",
                "faça a busca reversa da imagem (Google Lens, TinEye) e marque a caixa, com "
                "data (campo busca_reversa), antes de aprovar a ficha",
            ))  # fmt: skip
    return erros


TEXTO_MAX = 600  # dentes, roupa assinatura, cenário padrão: vão em todo pedido de imagem
TRACOS_MAX_ITENS = 20  # traços a ignorar: itens, letras por item (o total segue TEXTO_MAX)
TRACO_MAX = 200
GUARDA_ROUPA_MAX_ITENS = 30
ROUPA_NOME_MAX = 100
VOZ_CAMPOS = ("provedor", "modelo", "voz_id", "ajustes", "amostra")
VOZ_CAMPOS_ANTIGOS = ("tom", "bordoes", "velocidade")  # formato da 1ª versão da SPEC-004
# Chaves da bíblia que só a fábrica escreve (versão da ficha): salvar a bíblia não as apaga.
CHAVES_DO_SERVIDOR = ("ficha_aprovada", "ficha_versao", "ficha_versoes")


def _erros_campos_v2(biblia: dict[str, Any]) -> list[tuple[str, str]]:
    """Campos opcionais da ficha completa (versão 2). Personagem antiga sem eles é válida."""
    erros: list[tuple[str, str]] = []
    nomes = {"dentes": "a descrição dos dentes", "roupa_assinatura": "a roupa assinatura",
             "cenario_padrao": "o cenário padrão"}  # fmt: skip
    for campo, nome in nomes.items():
        valor = biblia.get(campo)
        if valor is None:
            continue
        if not isinstance(valor, str):
            erros.append((campo, f"{nome} precisa ser um texto"))
        elif len(valor) > TEXTO_MAX:
            erros.append((campo, f"{nome} pode ter até {TEXTO_MAX} letras (encurte o texto)"))
    tracos = biblia.get("tracos_a_ignorar")
    if tracos is not None and not (
        isinstance(tracos, list) and all(isinstance(x, str) for x in tracos)
    ):
        erros.append(("tracos_a_ignorar", "os traços a ignorar precisam ser uma lista de textos"))
    elif tracos is not None:
        # Vão em todo pedido de imagem da ficha: teto de itens, de cada item e do total (V8).
        campo = "tracos_a_ignorar"
        if len(tracos) > TRACOS_MAX_ITENS:
            erros.append((campo, f"os traços a ignorar podem ter até {TRACOS_MAX_ITENS} itens"))
        if any(len(x) > TRACO_MAX for x in tracos):
            erros.append((campo, f"cada traço a ignorar pode ter até {TRACO_MAX} letras "
                                 "(encurte o texto)"))  # fmt: skip
        if sum(len(x) for x in tracos) > TEXTO_MAX:
            erros.append((campo, f"os traços a ignorar somados podem ter até {TEXTO_MAX} "
                                 "letras (encurte ou tire algum)"))  # fmt: skip
    roupas = biblia.get("guarda_roupa")
    if isinstance(roupas, list):
        # A 1ª roupa vira a roupa assinatura quando ela está vazia: mesmo teto dela (V8).
        if len(roupas) > GUARDA_ROUPA_MAX_ITENS:
            erros.append(("guarda_roupa", "o guarda-roupa pode ter até "
                                          f"{GUARDA_ROUPA_MAX_ITENS} roupas"))  # fmt: skip
        dicts = [r for r in roupas if isinstance(r, dict)]  # o formato é conferido antes
        if any(len(str(r.get("nome") or "")) > ROUPA_NOME_MAX for r in dicts):
            erros.append(("guarda_roupa", "o nome de cada roupa pode ter até "
                                          f"{ROUPA_NOME_MAX} letras"))  # fmt: skip
        if any(len(str(r.get("descricao") or "")) > TEXTO_MAX for r in dicts):
            erros.append(("guarda_roupa", f"a descrição de cada roupa pode ter até {TEXTO_MAX} "
                                          "letras (encurte o texto)"))  # fmt: skip
    voz = biblia.get("voz")
    if voz is not None:
        if not isinstance(voz, dict):
            erros.append(("voz", "a voz precisa ter campos (provedor, modelo, voz_id, ajustes, "
                                 "amostra)"))  # fmt: skip
        else:
            estranhos = sorted(set(voz) - set(VOZ_CAMPOS) - set(VOZ_CAMPOS_ANTIGOS))
            if estranhos:
                erros.append(("voz", f"campo(s) de voz desconhecido(s): {', '.join(estranhos)}. "
                                     f"Use: {', '.join(VOZ_CAMPOS)}"))  # fmt: skip
            for campo in ("provedor", "modelo", "voz_id", "amostra"):
                if voz.get(campo) is not None and not isinstance(voz[campo], str):
                    erros.append(("voz", f"o campo '{campo}' da voz precisa ser um texto"))
            ajustes = voz.get("ajustes")
            if ajustes is not None and not (
                isinstance(ajustes, dict)
                and all(isinstance(k, str) and isinstance(v, int | float | str | bool)
                        for k, v in ajustes.items())
            ):  # fmt: skip
                erros.append(("voz", "os ajustes da voz precisam ser nome → valor (ex.: "
                                     "estabilidade: 0.5)"))  # fmt: skip
    return erros


def declarou_nao_real(biblia: dict[str, Any]) -> bool:
    return _tem_data(biblia.get("nao_e_pessoa_real"), "declarado")


# ------------------------------------------------------------------ enquadramento → referência

# Limiares 💭 (calibrar no D5): rosto ÷ altura do quadro e fração de quadros de perfil.
CLOSE_MIN = 0.35
MEIO_MIN = 0.12
PERFIL_MIN = 0.30


def classificar(tamanho: float | None, perfil_fracao: float, lado_perfil: str) -> tuple[str, str]:
    """(tipo, lado) a partir das medidas da tomada."""
    if tamanho is None:
        return "sem_rosto", "frente"
    tipo = "close" if tamanho >= CLOSE_MIN else "meio" if tamanho >= MEIO_MIN else "corpo"
    lado = lado_perfil if perfil_fracao >= PERFIL_MIN else "frente"
    return tipo, lado


def escolher_referencias(
    ficha: dict[str, str], enquadramento: dict[str, Any] | None
) -> tuple[list[str], str]:
    """Papéis da ficha a enviar (na ordem) para uma tomada, e o motivo de cair no mestre.

    `ficha`: papel -> id do artefato; tem de ter `mestre`. Devolve (papéis, motivo).
    """
    if not enquadramento or enquadramento.get("erro") or not enquadramento.get("tipo"):
        return [MESTRE], "tomada sem enquadramento medido; usei o mestre"
    tipo = enquadramento["tipo"]
    lado = enquadramento.get("lado", "frente")
    # Cada posição aceita alternativas: a ficha completa tem perfil por lado; a mínima, um só.
    desejados: list[tuple[str, ...]]
    if tipo == "close" and lado in ("esq", "dir"):
        desejados = [(f"tres_quartos_{lado}",), (f"perfil_{lado}", "perfil"), (MESTRE,)]
    elif tipo == "close":
        desejados = [(MESTRE,), ("tres_quartos_esq",)]
    elif tipo == "meio":
        desejados = [("meio_corpo",), (MESTRE,)]
    elif tipo == "corpo":
        desejados = [("corpo_inteiro",), (MESTRE,)]
    else:
        desejados = [(MESTRE,)]
    faltam = [opcoes[-1] for opcoes in desejados if not any(p in ficha for p in opcoes)]
    escolhidos = [
        next(p for p in opcoes if p in ficha) for opcoes in desejados
        if any(p in ficha for p in opcoes)
    ] or [MESTRE]  # fmt: skip
    motivo = ""
    if faltam:
        motivo = f"a ficha não tem {', '.join(faltam)}; usei {', '.join(escolhidos)}"
    return escolhidos, motivo


REFS_QUADRO_PADRAO = 4  # imagens do personagem por quadro-chave (Gemini aceita até 4)
REFS_QUADRO_MAX = 8


def referencias_do_quadro(
    ficha: dict[str, str], enquadramento: dict[str, Any] | None, maximo: int = REFS_QUADRO_PADRAO
) -> tuple[list[str], str]:
    """Até `maximo` papéis da ficha para o quadro-chave de uma tomada, e o motivo da queda.

    Sempre o rosto-mestre; o ângulo mais próximo do enquadramento medido (a 1ª escolha de
    `escolher_referencias`, que continua sendo a imagem principal); o sorriso com dentes e/ou
    o close de dentes quando existirem; o corpo inteiro quando a tomada é de corpo. O que
    sobrar da escolha por enquadramento entra se ainda couber.
    """
    base, motivo = escolher_referencias(ficha, enquadramento)
    tipo = (enquadramento or {}).get("tipo") if not (enquadramento or {}).get("erro") else None
    dentes = [p for p in PAPEIS_DENTES if p in ficha]
    corpo = [CORPO_MESTRE] if tipo == "corpo" and CORPO_MESTRE in ficha else []
    prioridade = list(dict.fromkeys([base[0], MESTRE, *dentes, *corpo, *base]))
    ficam = set(prioridade[: max(1, maximo)])
    ordem = list(dict.fromkeys([*base, *dentes, *corpo]))
    return [p for p in ordem if p in ficam], motivo

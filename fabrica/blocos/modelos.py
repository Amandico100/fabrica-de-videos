"""Formato de blocos = UM arquivo YAML, sem código (fatia F6).

Onde a fábrica procura:
- `catalogo/formatos_blocos/*.yaml` — os formatos de fábrica (versionados);
- `<pasta de dados>/formatos/*.yaml` — os que o dono instala sem mexer no código (um arquivo
  com o mesmo `id` de um de fábrica fica no lugar dele).

Cada arquivo:

    id: tres_motivos                 # letras minúsculas, números e _
    nome: 3 motivos para ter
    descricao: Uma frase para o painel.
    entradas:                        # o que o criador precisa dar
      produto: {rotulo: Produto, tipo: oferta, obrigatoria: true, exemplo: ofr_EXEMPLO}
      gancho:  {rotulo: Frase de abertura, tipo: texto, obrigatoria: true, exemplo: Olha isso}
    global: {estilo: impacto}
    blocos:                          # o modelo do plano (fabrica/blocos/plano.py)
      - {id: abre, tipo: cartela_de_texto, duracao_s: 2, movel: false,
         texto: {tela: "{{gancho}}"}}
      - {id: prova, tipo: antes_e_depois, duracao_s: 3, se: [antes, depois], opcional: true,
         fonte: {material: ["{{antes}}", "{{depois}}"]}}
    variar: {textos: {abre: [...]}, legenda: [impacto, neon], ordem: true}

Marcadores `{{entrada}}`: valor inteiro quando o texto é só o marcador (lista, número); dentro
de um texto, vira texto. Entrada opcional não preenchida: o campo some (e, numa lista, o item
some). Nos blocos, `se: [entradas]` só põe o bloco se todas vierem; `opcional: true` deixa a
variação tirar o bloco. `duracao_s: "{{um_trecho}}"` faz o bloco durar o trecho escolhido.
`variar` vira `eixos` no plano (fabrica/blocos/variar.py).

Arquivo inválido não derruba a lista: aparece com o erro em português.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from fabrica import blocos as registro
from fabrica.blocos import plano as pl
from fabrica.blocos import variar as var
from fabrica.config import REPO_ROOT, get_settings

PASTA_FABRICA = REPO_ROOT / "catalogo" / "formatos_blocos"
_ID = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_MARCADOR = re.compile(r"\{\{\s*([a-z][a-z0-9_]*)\s*\}\}")
_CHAVES_ARQUIVO = ("id", "nome", "descricao", "entradas", "global", "blocos", "variar")
_CHAVES_ENTRADA = ("rotulo", "tipo", "obrigatoria", "exemplo", "ajuda", "opcoes", "padrao")
_CHAVES_SO_DO_MODELO = ("se", "opcional")  # chaves de bloco que só existem no arquivo
NOME_MAX, DESCRICAO_MAX = 60, 240

# Tipo de entrada -> o que o painel mostra como ajuda (e como o valor é lido).
TIPOS_DE_ENTRADA: dict[str, str] = {
    "texto": "um texto curto",
    "texto_longo": "um texto mais longo (fala, roteiro)",
    "lista": "uma lista de textos (separe por vírgula ou por linha)",
    "numero": "um número",
    "sim_nao": "sim ou não",
    "cor": "uma cor (#1A1A2E) ou duas para gradiente (#1A1A2E,#E94560)",
    "opcao": "uma das opções da lista",
    "oferta": "o produto ou oferta do projeto (id ofr_...)",
    "personagem": "o personagem do projeto",
    "material": "uma foto ou vídeo do projeto (id art_...)",
    "imagem": "uma foto do projeto (id art_...), para aparecer por cima",
    "materiais": "fotos ou vídeos do projeto (ids art_..., na ordem)",
    "trecho": "início e fim em segundos, ex.: 2-5.5",
    "video_de_origem": "o vídeo de origem do trabalho (id src_...)",
}
_LISTAS = ("lista", "materiais")
_SIM = ("sim", "s", "true", "1", "verdadeiro", "yes")
_NAO = ("nao", "não", "n", "false", "0", "falso", "no", "")


class FormatoInvalido(ValueError):
    """Formato ou entradas com problemas. `erros`: um texto por problema, dizendo o que fazer."""

    def __init__(self, erros: list[str], formato: str = "") -> None:
        self.erros = list(erros)
        nome = f"O formato '{formato}'" if formato else "O formato"
        if len(erros) == 1:
            texto = f"{nome} tem um problema: {erros[0]}"
        else:
            texto = f"{nome} tem {len(erros)} problemas:\n" + "\n".join(f"- {e}" for e in erros)
        super().__init__(texto)


@dataclass(frozen=True)
class Entrada:
    id: str
    rotulo: str
    tipo: str
    obrigatoria: bool = False
    exemplo: Any = None
    ajuda: str = ""
    opcoes: tuple[str, ...] = ()
    padrao: Any = None

    def publica(self) -> dict[str, Any]:
        return {"id": self.id, "rotulo": self.rotulo, "tipo": self.tipo,
                "obrigatoria": self.obrigatoria, "exemplo": self.exemplo,
                "ajuda": self.ajuda or TIPOS_DE_ENTRADA.get(self.tipo, ""),
                "opcoes": list(self.opcoes), "padrao": self.padrao}  # fmt: skip


@dataclass
class FormatoDeBlocos:
    id: str
    nome: str
    descricao: str
    arquivo: str
    origem: str  # fabrica | instalado
    entradas: list[Entrada] = field(default_factory=list)
    blocos: list[dict[str, Any]] = field(default_factory=list)
    variar: dict[str, Any] = field(default_factory=dict)
    global_: dict[str, Any] = field(default_factory=dict)
    erro: str | None = None

    @property
    def valido(self) -> bool:
        return self.erro is None

    def entrada(self, entrada_id: str) -> Entrada | None:
        return next((e for e in self.entradas if e.id == entrada_id), None)

    def exemplo(self) -> dict[str, Any]:
        """As entradas de exemplo do arquivo (servem de teste e de modelo no painel)."""
        return {e.id: e.exemplo for e in self.entradas if e.exemplo not in (None, "")}

    def publico(self) -> dict[str, Any]:
        """Para o painel e a API."""
        blocos = []
        for b in self.blocos:
            tipo_id = str(b.get("tipo") or "")
            try:
                tipo = registro.obter(tipo_id)
                construido, gratis, nome_tipo = tipo.construido, tipo.gratis, tipo.nome
            except ValueError:
                construido, gratis, nome_tipo = False, False, tipo_id
            se = b.get("se") or []
            blocos.append({
                "id": b.get("id"), "tipo": tipo_id, "nome_do_tipo": nome_tipo,
                "duracao_s": b.get("duracao_s"), "construido": construido, "gratis": gratis,
                "animado": not gratis, "se": [se] if isinstance(se, str) else list(se),
                "opcional": bool(b.get("opcional")) or bool(se),
                "movel": b.get("movel", True) is not False,
            })  # fmt: skip
        sempre = [b for b in blocos if not b["opcional"]]
        return {
            "id": self.id, "nome": self.nome, "descricao": self.descricao,
            "arquivo": self.arquivo, "origem": self.origem, "valido": self.valido,
            "erro": self.erro,
            "entradas": [e.publica() for e in self.entradas],
            "exemplo": self.exemplo(),
            "blocos": blocos,
            "pronto": self.valido and all(b["construido"] for b in sempre),
            "gratis": all(b["gratis"] for b in sempre),
            "tem_animado_opcional": any(b["animado"] for b in blocos if b["opcional"]),
            "variar": copy.deepcopy(self.variar),
            "duracao_aprox_s": round(sum(float(pl._numero(b["duracao_s"]) or 0)
                                         for b in sempre), 1),
        }  # fmt: skip


# ------------------------------------------------------------------ leitura do arquivo


def _texto(valor: Any) -> str:
    return "" if valor is None else str(valor).strip()


def _marcadores(valor: Any) -> set[str]:
    if isinstance(valor, str):
        return set(_MARCADOR.findall(valor))
    if isinstance(valor, dict):
        return set().union(*(_marcadores(v) for v in valor.values())) if valor else set()
    if isinstance(valor, list):
        return set().union(*(_marcadores(v) for v in valor)) if valor else set()
    return set()


def _entradas(bruto: Any, erros: list[str]) -> list[Entrada]:
    if bruto in (None, {}):
        return []
    if not isinstance(bruto, dict):
        erros.append("'entradas' precisa ser um objeto {id_da_entrada: {rotulo, tipo, ...}}")
        return []
    saida = []
    for entrada_id, dado in bruto.items():
        onde = f"entrada '{entrada_id}'"
        if not isinstance(entrada_id, str) or not _ID.match(entrada_id):
            erros.append(f"{onde}: o id só pode ter letras minúsculas sem acento, números e _")
            continue
        if not isinstance(dado, dict):
            erros.append(f"{onde}: precisa ser um objeto com rotulo e tipo")
            continue
        sobrando = sorted(set(dado) - set(_CHAVES_ENTRADA))
        if sobrando:
            erros.append(f"{onde}: campo(s) que não existem: {', '.join(sobrando)} (use só: "
                         f"{', '.join(_CHAVES_ENTRADA)})")  # fmt: skip
        tipo = _texto(dado.get("tipo")) or "texto"
        if tipo not in TIPOS_DE_ENTRADA:
            erros.append(f"{onde}: o tipo '{tipo}' não existe; use {', '.join(TIPOS_DE_ENTRADA)}")
        if not _texto(dado.get("rotulo")):
            erros.append(f"{onde}: falta o 'rotulo' (o nome que o painel mostra)")
        obrigatoria = dado.get("obrigatoria", False)
        if not isinstance(obrigatoria, bool):
            erros.append(f"{onde}: 'obrigatoria' é true ou false")
            obrigatoria = False
        opcoes = dado.get("opcoes") or []
        if tipo == "opcao" and (not isinstance(opcoes, list) or not opcoes):
            erros.append(f"{onde}: o tipo 'opcao' precisa da lista 'opcoes'")
            opcoes = []
        if obrigatoria and dado.get("exemplo") in (None, "") and dado.get("padrao") in (None, ""):
            erros.append(f"{onde}: entrada obrigatória precisa de um 'exemplo' (vira o modelo "
                         "no painel e o teste do formato)")  # fmt: skip
        saida.append(Entrada(entrada_id, _texto(dado.get("rotulo")), tipo, obrigatoria,
                             dado.get("exemplo"), _texto(dado.get("ajuda")),
                             tuple(str(o) for o in opcoes if isinstance(opcoes, list)),
                             dado.get("padrao")))  # fmt: skip
    return saida


def ler_arquivo(caminho: Path, origem: str) -> FormatoDeBlocos:
    """Lê e confere um arquivo de formato. Nunca levanta: problema vira `erro`."""
    nome_arquivo = caminho.name
    formato = FormatoDeBlocos(caminho.stem, caminho.stem, "", nome_arquivo, origem)
    try:
        dado = yaml.safe_load(caminho.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        marca = getattr(exc, "problem_mark", None)
        onde = f" (linha {marca.line + 1}, coluna {marca.column + 1})" if marca else ""
        formato.erro = (f"o arquivo {nome_arquivo} não é um YAML válido{onde}: confira a "
                        "indentação, os dois-pontos e as aspas")  # fmt: skip
        return formato
    except (OSError, UnicodeDecodeError) as exc:
        formato.erro = f"não consegui ler {nome_arquivo} ({exc.__class__.__name__}); salve em UTF-8"
        return formato
    if not isinstance(dado, dict):
        formato.erro = f"o arquivo {nome_arquivo} precisa ser um objeto com id, nome e blocos"
        return formato
    erros: list[str] = []
    sobrando = sorted(set(dado) - set(_CHAVES_ARQUIVO))
    if sobrando:
        erros.append(f"campo(s) que não existem: {', '.join(sobrando)} (use só: "
                     f"{', '.join(_CHAVES_ARQUIVO)})")  # fmt: skip
    formato_id = _texto(dado.get("id"))
    if not _ID.match(formato_id):
        erros.append("falta o 'id' ou ele tem caractere inválido (letras minúsculas sem acento, "
                     "números e _; ex.: tres_motivos)")  # fmt: skip
    else:
        formato.id = formato_id
    formato.nome = _texto(dado.get("nome")) or formato.id
    formato.descricao = _texto(dado.get("descricao"))
    if not _texto(dado.get("nome")):
        erros.append("falta o 'nome' (como o formato aparece no painel)")
    elif len(formato.nome) > NOME_MAX:
        erros.append(f"o nome passa de {NOME_MAX} letras; encurte")
    if len(formato.descricao) > DESCRICAO_MAX:
        erros.append(f"a descrição passa de {DESCRICAO_MAX} letras; uma frase basta")
    formato.entradas = _entradas(dado.get("entradas"), erros)
    blocos = dado.get("blocos")
    if not isinstance(blocos, list) or not blocos or not all(isinstance(b, dict) for b in blocos):
        erros.append("'blocos' precisa ser uma lista de blocos (cada um com tipo e duracao_s)")
        blocos = []
    formato.blocos = blocos
    formato.global_ = dado.get("global") if isinstance(dado.get("global"), dict) else {}
    if dado.get("global") not in (None, {}) and not isinstance(dado.get("global"), dict):
        erros.append("'global' precisa ser um objeto {estilo, chamada, ...}")
    formato.variar = dado.get("variar") if isinstance(dado.get("variar"), dict) else {}
    if dado.get("variar") not in (None, {}) and not isinstance(dado.get("variar"), dict):
        erros.append("'variar' precisa ser um objeto com os eixos (textos, legenda, ordem...)")
    declaradas = {e.id for e in formato.entradas}
    usados = _marcadores([formato.global_, blocos, formato.variar])
    for b in blocos:
        se = b.get("se") or []
        usados |= set([se] if isinstance(se, str) else se if isinstance(se, list) else [])
    faltam = sorted(usados - declaradas)
    if faltam:
        erros.append(f"o modelo usa {', '.join('{{' + f + '}}' for f in faltam)}, mas essa(s) "
                     "entrada(s) não estão em 'entradas'")  # fmt: skip
    if not erros:  # o próprio exemplo do arquivo tem de montar um plano válido
        try:
            montar_plano(formato, formato.exemplo())
        except FormatoInvalido as exc:
            erros += [f"com as entradas de exemplo: {e}" for e in exc.erros]
    if erros:
        formato.erro = "; ".join(erros)
    return formato


def pastas() -> list[tuple[Path, str]]:
    return [(PASTA_FABRICA, "fabrica"), (get_settings().data_dir / "formatos", "instalado")]


def carregar() -> list[FormatoDeBlocos]:
    """Todos os formatos (os de fábrica, depois os instalados), inválidos incluídos com o erro.
    Lido a cada chamada: arquivo novo na pasta aparece sem reiniciar nada."""
    por_id: dict[str, FormatoDeBlocos] = {}
    for pasta, origem in pastas():
        if not pasta.is_dir():
            continue
        for caminho in sorted([*pasta.glob("*.yaml"), *pasta.glob("*.yml")]):
            formato = ler_arquivo(caminho, origem)
            chave = formato.id if formato.valido else f"{origem}:{caminho.name}"
            if formato.valido and chave in por_id and por_id[chave].origem == origem:
                formato.erro = (f"o id '{formato.id}' se repete em {por_id[chave].arquivo} e "
                                f"{caminho.name}; cada formato tem um id único")  # fmt: skip
                chave = f"{origem}:{caminho.name}"
            por_id[chave] = formato
    return list(por_id.values())


def obter(formato_id: str) -> FormatoDeBlocos:
    """O formato pelo id. Inexistente ou inválido: `FormatoInvalido` dizendo o que fazer."""
    lista = carregar()
    for formato in lista:
        if formato.id == formato_id and formato.valido:
            return formato
    quebrado = next((f for f in lista if f.id == formato_id), None)
    if quebrado is not None:
        raise FormatoInvalido([f"o arquivo {quebrado.arquivo} tem erro: {quebrado.erro}"],
                              formato_id)  # fmt: skip
    validos = ", ".join(f.id for f in lista if f.valido) or "nenhum"
    raise FormatoInvalido([f"não existe; use um destes: {validos}"], formato_id)


# ------------------------------------------------------------------ entradas -> plano


class _Falta:
    """Marca de entrada opcional não preenchida (o campo some do plano)."""


_FALTA = _Falta()


def _vazio(valor: Any) -> bool:
    return valor is None or (isinstance(valor, str | list | dict) and not valor)


def _converter(entrada: Entrada, valor: Any, erros: list[str]) -> Any:
    """Valor como o plano espera (texto, lista, número...). Texto vindo da linha de comando
    ou de um formulário também serve."""
    onde = f"'{entrada.rotulo}' ({entrada.id})"
    tipo = entrada.tipo
    if tipo in _LISTAS:
        if isinstance(valor, str):
            valor = [x.strip() for x in re.split(r"[,\n]", valor) if x.strip()]
        if not isinstance(valor, list) or not all(isinstance(v, str) and v.strip() for v in valor):
            erros.append(f"{onde}: mande uma lista de textos")
            return _FALTA
        return [v.strip() for v in valor]
    if tipo == "numero":
        numero = pl._numero(valor)
        if numero is None:
            erros.append(f"{onde}: mande um número (veio '{valor}')")
            return _FALTA
        return int(numero) if numero.is_integer() else numero
    if tipo == "sim_nao":
        if isinstance(valor, bool):
            return valor
        texto = _texto(valor).lower()
        if texto in _SIM or texto in _NAO:
            return texto in _SIM
        erros.append(f"{onde}: responda sim ou não")
        return _FALTA
    if tipo == "trecho":
        partes = valor if isinstance(valor, list) else re.split(r"\s*[-–;]\s*|\s+a\s+",
                                                                _texto(valor))  # fmt: skip
        numeros = [pl._numero(p) for p in partes if _texto(p)]
        if len(numeros) != 2 or None in numeros or not 0 <= numeros[0] < numeros[1]:  # type: ignore[operator]
            erros.append(f"{onde}: mande início e fim em segundos, ex.: 2-5.5 (veio '{valor}')")
            return _FALTA
        return numeros
    if isinstance(valor, list | dict):
        erros.append(f"{onde}: mande um texto só, não uma lista")
        return _FALTA
    texto = _texto(valor)
    if tipo == "opcao" and texto not in entrada.opcoes:
        erros.append(f"{onde}: '{texto}' não é opção; use {', '.join(entrada.opcoes)}")
        return _FALTA
    if tipo == "cor":
        cores = [c.strip() for c in texto.split(",")]
        if not (1 <= len(cores) <= 2 and all(pl._COR.match(c) for c in cores)):
            erros.append(f"{onde}: use uma cor (#1A1A2E) ou duas (#1A1A2E,#E94560)")
            return _FALTA
    return texto


def _como_texto(valor: Any) -> str:
    if isinstance(valor, list):
        return ", ".join(str(v) for v in valor)
    if isinstance(valor, bool):
        return "sim" if valor else "não"
    if isinstance(valor, float):
        return f"{valor:g}".replace(".", ",")
    return str(valor)


def _preencher(modelo: Any, valores: dict[str, Any]) -> Any:
    """Troca os marcadores. Marcador sozinho de entrada que faltou vira `_FALTA`; o campo some
    do objeto e o item some da lista (um item-objeto com campo faltando some inteiro)."""
    if isinstance(modelo, str):
        inteiro = _MARCADOR.fullmatch(modelo.strip())
        if inteiro:
            valor = valores.get(inteiro.group(1), _FALTA)
            return copy.deepcopy(valor) if valor is not _FALTA else _FALTA

        def trocar(m: re.Match[str]) -> str:
            valor = valores.get(m.group(1), _FALTA)
            return "" if valor is _FALTA else _como_texto(valor)

        return re.sub(r"[ \t]{2,}", " ", _MARCADOR.sub(trocar, modelo)).strip()
    if isinstance(modelo, dict):
        saida = {}
        for chave, valor in modelo.items():
            novo = _preencher(valor, valores)
            if novo is not _FALTA:
                saida[chave] = novo
        return saida
    if isinstance(modelo, list):
        itens = []
        for item in modelo:
            if isinstance(item, dict) and any(
                isinstance(v, str) and (m := _MARCADOR.fullmatch(v.strip()))
                and valores.get(m.group(1), _FALTA) is _FALTA for v in item.values()
            ):  # fmt: skip
                continue
            novo = _preencher(item, valores)
            if novo is not _FALTA and novo != "":
                itens.append(novo)
        return itens
    return copy.deepcopy(modelo)


def _valores(formato: FormatoDeBlocos, entradas: dict[str, Any], erros: list[str]
             ) -> dict[str, Any]:  # fmt: skip
    if not isinstance(entradas, dict):
        erros.append("as entradas precisam ser um objeto {id_da_entrada: valor}")
        return {}
    declaradas = {e.id for e in formato.entradas}
    sobrando = sorted(set(entradas) - declaradas)
    if sobrando:
        erros.append(f"entrada(s) que este formato não usa: {', '.join(sobrando)} (use: "
                     f"{', '.join(sorted(declaradas)) or 'nenhuma'})")  # fmt: skip
    valores: dict[str, Any] = {}
    for entrada in formato.entradas:
        valor = entradas.get(entrada.id)
        if _vazio(valor) and entrada.tipo != "sim_nao":
            valor = entrada.padrao
        if _vazio(valor) and not (entrada.tipo == "sim_nao" and valor is False):
            if entrada.obrigatoria:
                exemplo = f" (ex.: {_como_texto(entrada.exemplo)})" if entrada.exemplo else ""
                erros.append(f"falta '{entrada.rotulo}' ({entrada.id}){exemplo}")
            continue
        convertido = _converter(entrada, valor, erros)
        if convertido is not _FALTA and not (entrada.tipo == "sim_nao" and convertido is False):
            valores[entrada.id] = convertido
    return valores


def montar_plano(formato: FormatoDeBlocos, entradas: dict[str, Any] | None) -> dict[str, Any]:
    """Formato + entradas -> plano (válido para `plano.normalizar`, na forma).

    Junta TODOS os problemas (entradas faltando, valores errados, plano que não fecha) num só
    `FormatoInvalido`, em português. O plano sai com `eixos` (a variação do formato)."""
    if formato.erro:
        raise FormatoInvalido([f"o arquivo {formato.arquivo} tem erro: {formato.erro}"],
                              formato.id)  # fmt: skip
    erros: list[str] = []
    valores = _valores(formato, entradas or {}, erros)
    if erros:  # o plano só é conferido com as entradas certas (senão os erros se repetem)
        raise FormatoInvalido(erros, formato.id)
    blocos: list[dict[str, Any]] = []
    opcionais: list[str] = []
    for modelo in formato.blocos:
        se = modelo.get("se") or []
        se = [se] if isinstance(se, str) else list(se) if isinstance(se, list) else []
        if any(s not in valores for s in se):
            continue
        bloco = _preencher({k: v for k, v in modelo.items() if k not in _CHAVES_SO_DO_MODELO},
                           valores)  # fmt: skip
        if isinstance(bloco.get("duracao_s"), list) and len(bloco["duracao_s"]) == 2:
            # duracao_s: "{{um_trecho}}" = o bloco dura o mesmo que o trecho escolhido
            inicio, fim = (float(x) for x in bloco["duracao_s"])
            bloco["duracao_s"] = round(fim - inicio, 3)
        if modelo.get("opcional"):
            opcionais.append(_texto(bloco.get("id")))
        blocos.append(bloco)
    ids = [_texto(b.get("id")).lower() or f"b{i}" for i, b in enumerate(blocos, start=1)]
    eixos = _preencher(copy.deepcopy(formato.variar), valores)
    # Eixos que citam blocos que não entraram (por falta de entrada) saem sem barulho.
    for chave in ("textos", "duracao"):
        if isinstance(eixos.get(chave), dict):
            eixos[chave] = {k: v for k, v in eixos[chave].items() if k in ids}
            for bloco_id, opcoes in list(eixos[chave].items()):
                if chave == "textos" and isinstance(opcoes, list):
                    eixos[chave][bloco_id] = [o for o in opcoes if _texto(o)]
    do_arquivo = eixos.get("opcionais") or []
    if isinstance(do_arquivo, list):  # lista errada fica para o conferir_eixos dizer
        juntos = [o for o in dict.fromkeys([*do_arquivo, *opcionais]) if o in ids]
        eixos.pop("opcionais", None)
        if juntos:
            eixos["opcionais"] = juntos
    plano: dict[str, Any] = {"formato": formato.id,
                             "global": _preencher(copy.deepcopy(formato.global_), valores),
                             "blocos": blocos}  # fmt: skip
    if not blocos:
        erros.append("nenhum bloco entrou: preencha as entradas dos blocos")
    else:
        erros += var.conferir_eixos(eixos, ids)
        if eixos:
            plano["eixos"] = eixos
        try:
            pl.normalizar(plano, exigir_construidos=False)
        except pl.PlanoInvalido as exc:
            erros += exc.erros
    if erros:
        raise FormatoInvalido(erros, formato.id)
    return plano


def fonte_das_entradas(formato: FormatoDeBlocos, entradas: dict[str, Any] | None) -> str | None:
    """O vídeo de origem do trabalho (entrada do tipo `video_de_origem`), se houver."""
    for entrada in formato.entradas:
        if entrada.tipo == "video_de_origem" and _texto((entradas or {}).get(entrada.id)):
            return _texto((entradas or {})[entrada.id])
    return None


def pendentes(plano: dict[str, Any]) -> list[str]:
    """Tipos do plano que ainda não foram construídos (o plano só vira trabalho sem eles)."""
    return [t for t in pl.tipos_usados(pl.normalizar(plano, exigir_construidos=False))
            if not registro.obter(t).construido]


# ------------------------------------------------------------------ cartões do painel


def _brl(valor: float) -> str:
    return f"{valor:.2f}".replace(".", ",")


def cartoes(registradas: set[str], ordem_inicial: int = 100) -> list[dict[str, Any]]:
    """Cartões no mesmo molde de `formatos.cartao` (GET /api/formatos), com `familia`
    "blocos": o genérico (plano livre) e um por arquivo de formato."""
    pronta = "blocos" in registradas
    bloqueio_receita = None if pronta else "falta a receita 'blocos' no motor"
    custo_zero = {"min_brl": 0.0, "max_brl": 0.0, "por": "vídeo", "marca": "calculado",
                  "simbolo": "🧮", "texto": f"R$ {_brl(0)} por vídeo 🧮 (montagem nesta máquina)"}
    base = {
        "receita": "blocos", "receita_registrada": pronta, "tem_rosto": False,
        "selo_ia": "so_se_houver_ia", "precisa_de_fonte": False, "estrategia": None,
        "familia": "blocos", "aceita_campanha": False, "criar_por": "/api/blocos/trabalhos",
    }  # fmt: skip
    saida = [base | {
        "id": "blocos", "ordem": ordem_inicial, "nome": "Vídeo por blocos (formato livre)",
        "descricao": "Monte qualquer vídeo como uma sequência de blocos (texto, close do "
        "produto, imagem de apoio, tela de aplicativo, antes e depois), cada um com o seu "
        "estilo e imagens por cima.",
        "situacao": "pronto" if pronta else "em_construcao", "bloqueio": bloqueio_receita,
        "pede_do_dono": ["o plano dos blocos (ou escolha um formato pronto abaixo)",
                         "as fotos e os vídeos reais do projeto"],
        "custo": dict(custo_zero), "formato_blocos": None, "entradas": [],
    }]  # fmt: skip
    for k, formato in enumerate(carregar(), start=1):
        info = formato.publico()
        bloqueio = bloqueio_receita
        if not formato.valido:
            bloqueio = f"o arquivo {formato.arquivo} tem erro: {formato.erro}"
        elif not info["pronto"]:
            bloqueio = "usa um bloco que ainda não foi construído"
        custo = dict(custo_zero)
        if not info["gratis"]:
            custo |= {"marca": "estimado", "simbolo": "💭",
                      "texto": "tem bloco animado (placa alugada): o custo aparece ao montar o "
                      "plano 💭"}  # fmt: skip
        elif info["tem_animado_opcional"]:
            custo["texto"] += "; blocos animados opcionais custam à parte"
        saida.append(base | {
            "id": f"blocos.{formato.id}", "ordem": ordem_inicial + k, "nome": formato.nome,
            "descricao": formato.descricao, "situacao": "em_construcao" if bloqueio else "pronto",
            "bloqueio": bloqueio,
            "pede_do_dono": [e.rotulo for e in formato.entradas if e.obrigatoria],
            "custo": custo, "formato_blocos": formato.id, "entradas": info["entradas"],
            "tem_rosto": any(b["tipo"] in ("fala_para_camera", "produto_na_mao")
                             for b in info["blocos"] if not b["opcional"]),
            "origem": formato.origem,
        })  # fmt: skip
    return saida

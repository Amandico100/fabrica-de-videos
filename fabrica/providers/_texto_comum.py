"""Partes comuns dos provedores de texto e juiz por IA (Claude e OpenAI).

Os dois atendem as mesmas capacidades (`text.translate`, `text.script`, `judge.vision`) com as
mesmas entradas, parâmetros, instruções, esquemas JSON, validações e arquivos de saída — por
isso são trocáveis por `provider_overrides`. O que muda de um para o outro fica no provedor:
o formato de cada bloco do pedido (texto e imagem), a conta de tokens por imagem, a saída
máxima pedida e a chamada em si (`_chamar` e `_resultado`).
"""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult

# ---------------------------------------------------------------- arquivos


def ler_json(path: Path, o_que: str) -> dict[str, Any]:
    try:
        dados = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise NotCharged(f"não consegui ler {o_que} ({exc}); refaça a etapa anterior") from None
    if not isinstance(dados, dict):
        raise NotCharged(f"{o_que} não está no formato esperado; refaça a etapa anterior")
    return dados


def gravar(path: Path, dados: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def idioma_base(codigo: str) -> str:
    return codigo.strip().lower().replace("_", "-").split("-")[0]


# ---------------------------------------------------------------- base dos provedores


class TextoBase:
    """O que cada provedor precisa oferecer às capacidades abaixo."""

    id: str
    capability: str

    def _bloco_texto(self, texto: str) -> dict[str, Any]:  # pragma: no cover - abstrato
        raise NotImplementedError

    def _bloco_imagem(self, jpeg_base64: str) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError

    def _tokens_imagem(self, largura: int, altura: int) -> int:  # pragma: no cover
        raise NotImplementedError

    def _chamar(self, ctx: RunContext, pedido: dict[str, Any], validar: Any) -> tuple[Any, dict]:
        raise NotImplementedError  # pragma: no cover

    def _resultado(self, outputs: dict[str, Path], custo: dict, extra: dict) -> RunResult:
        raise NotImplementedError  # pragma: no cover

    def _checar(self, ctx: RunContext) -> None:
        if ctx.capability != self.capability:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")


# ---------------------------------------------------------------- tradução

CPS_LEGENDA = 17  # caracteres por segundo de fala: régua comum de legenda curta
MIN_CARACTERES = 12
# Faixa de caracteres por segundo de fala para a estimativa aproximada (💭) sem transcrição.
CARACTERES_POR_SEGUNDO_FAIXA = (10, 18)
# Tokens a mais na nova tentativa de formato (o aviso "a resposta anterior foi recusada...").
TOKENS_REFORCO = 150

SYSTEM_TRADUCAO = """Você traduz legendas de vídeos curtos de rede social (Reels, TikTok, Shorts).

Regras:
- Traduza cada segmento separadamente, mantendo o mesmo número de segmentos e o mesmo índice.
- Linguagem natural e falada, no tom de rede social, como um nativo diria; nada de tradução \
literal ou formal demais.
- Não alongue: respeite `max_caracteres` de cada segmento (limite de leitura por segundo de \
fala). Se não couber, use a forma mais curta que mantenha o sentido.
- Não junte, não divida, não pule e não deixe segmento vazio. Não acrescente informação.
- Nomes próprios e marcas ficam como estão, salvo indicação no glossário.
- Responda só no esquema pedido."""

SCHEMA_TRADUCAO = {
    "type": "object",
    "properties": {
        "segmentos": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"indice": {"type": "integer"}, "texto": {"type": "string"}},
                "required": ["indice", "texto"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["segmentos"],
    "additionalProperties": False,
}


def limite_caracteres(inicio: float, fim: float) -> int:
    return max(MIN_CARACTERES, round(CPS_LEGENDA * max(fim - inicio, 0.0)))


def palavras_estimadas(texto: str, inicio: float, fim: float) -> list[dict[str, Any]]:
    """Reparte o tempo do segmento entre as palavras, proporcional ao tamanho de cada uma."""
    tokens = texto.split()
    if not tokens:
        return []
    pesos = [len(t) + 1 for t in tokens]
    total, span = sum(pesos), max(fim - inicio, 0.0)
    palavras, acumulado = [], 0
    for token, peso in zip(tokens, pesos, strict=True):
        ini = inicio + span * acumulado / total
        acumulado += peso
        palavras.append(
            {
                "inicio": round(ini, 3),
                "fim": round(inicio + span * acumulado / total, 3),
                "palavra": token,
            }
        )
    palavras[-1]["fim"] = round(fim, 3)
    return palavras


def validar_traducao(n: int):
    def validar(dados: Any) -> list[str]:
        itens = dados["segmentos"]
        if len(itens) != n:
            raise ValueError(f"vieram {len(itens)} segmentos; eram {n}")
        por_indice = {int(i["indice"]): str(i["texto"]).strip() for i in itens}
        if sorted(por_indice) != list(range(n)):
            raise ValueError(f"os índices precisam ser exatamente 0 a {n - 1}, um de cada")
        vazios = [i for i, t in por_indice.items() if not t]
        if vazios:
            raise ValueError(f"segmento(s) vazio(s): {vazios}")
        return [por_indice[i] for i in range(n)]

    return validar


class TraducaoComum(TextoBase):
    """Tradução da transcrição, segmento a segmento, com os tempos de cada segmento mantidos."""

    capability = Cap.TRANSLATE

    def _saida_maxima_traducao(self, texto: str) -> int:  # pragma: no cover - abstrato
        raise NotImplementedError

    def entradas_do_custo(self, ctx: RunContext) -> tuple[str, ...]:
        return ("transcricao",)

    def faixa_por_duracao(self, ctx: RunContext, segundos: float) -> dict[str, Any]:
        """💭 Faixa aproximada quando a transcrição ainda não existe (pela duração da fala)."""
        valores = []
        for cps in CARACTERES_POR_SEGUNDO_FAIXA:
            # O pedido leva a fala em JSON por segmento (tempo, limite): ~2× o texto puro.
            texto = "x" * max(1, round(cps * segundos * 2))
            pedido = {"system": SYSTEM_TRADUCAO, "conteudo": [self._bloco_texto(texto)],
                      "max_tokens": self._saida_maxima_traducao(texto)}  # fmt: skip
            valores.append(self._estimativa(pedido)[0])
        return {"usd_min": round(valores[0], 6), "usd_max": round(valores[1], 6),
                "base": "fala de 10 a 18 caracteres por segundo, em JSON por segmento, pior "
                "caso das tentativas de formato"}  # fmt: skip

    def _pedido(self, ctx: RunContext) -> dict[str, Any]:
        destino = str(ctx.params.get("idioma_destino") or "").strip()
        if not destino:
            raise NotCharged("diga para qual idioma traduzir: idioma_destino (ex.: en, es)")
        transcricao = ler_json(ctx.one("transcricao"), "a transcrição")
        segmentos = [
            s for s in transcricao.get("segmentos") or [] if str(s.get("texto", "")).strip()
        ]
        origem = str(transcricao.get("idioma") or "")
        if origem and idioma_base(origem) == idioma_base(destino):
            raise NotCharged(f"a fala já está em '{origem}'; escolha outro idioma de destino")
        if not segmentos:
            return {"vazio": "transcrição sem fala: nada para traduzir", "transcricao": transcricao}
        corpo: dict[str, Any] = {
            "idioma_origem": origem or "detectar",
            "idioma_destino": destino,
            "segmentos": [
                {
                    "indice": i,
                    "duracao_s": round(float(s["fim"]) - float(s["inicio"]), 2),
                    "max_caracteres": limite_caracteres(float(s["inicio"]), float(s["fim"])),
                    "texto": str(s["texto"]).strip(),
                }
                for i, s in enumerate(segmentos)
            ],
        }
        for nome in ("tom", "glossario"):
            if ctx.params.get(nome):
                corpo[nome] = ctx.params[nome]
        if ctx.note:
            corpo["pedido_do_editor"] = ctx.note[:1000]
        texto = json.dumps(corpo, ensure_ascii=False)
        return {
            "system": SYSTEM_TRADUCAO,
            "conteudo": [self._bloco_texto(texto)],
            "schema": SCHEMA_TRADUCAO,
            "nome_schema": "traducao",
            "max_tokens": self._saida_maxima_traducao(texto),
            "segmentos": segmentos,
            "transcricao": transcricao,
            "origem": origem,
            "destino": destino,
        }

    def run(self, ctx: RunContext) -> RunResult:
        self._checar(ctx)
        pedido = self._pedido(ctx)
        out = ctx.workdir / "transcricao.json"
        if pedido.get("vazio"):
            original = pedido["transcricao"]
            vazia = {**original, "idioma": ctx.params["idioma_destino"], "segmentos": []}
            return RunResult(
                outputs={"transcricao": gravar(out, vazia)},
                evidence=Evidence.DETERMINISTIC,
                model="nenhum",
                cost_basis={"tipo": "sem chamada", "motivo": pedido["vazio"]},
            )
        segmentos = pedido["segmentos"]
        textos, custo = self._chamar(ctx, pedido, validar_traducao(len(segmentos)))
        novos = []
        longos = 0
        for seg, texto in zip(segmentos, textos, strict=True):
            ini, fim = float(seg["inicio"]), float(seg["fim"])
            longos += len(texto) > limite_caracteres(ini, fim)
            novos.append(
                {
                    "inicio": round(ini, 3),
                    "fim": round(fim, 3),
                    "texto": texto,
                    "palavras": palavras_estimadas(texto, ini, fim),
                }
            )
        original = pedido["transcricao"]
        traduzida = {
            "idioma": pedido["destino"],
            "duracao": original.get("duracao"),
            "texto": " ".join(s["texto"] for s in novos),
            "segmentos": novos,
            "tempos": "estimados",
            "traduzido_de": pedido["origem"] or "desconhecido",
        }
        extra = {
            "segmentos": len(novos),
            "acima_do_limite_de_caracteres": longos,
            "idioma_origem": pedido["origem"],
            "idioma_destino": pedido["destino"],
        }
        return self._resultado({"transcricao": gravar(out, traduzida)}, custo, extra)


# ---------------------------------------------------------------- roteiro

SYSTEM_ROTEIRO = """Você é roteirista de vídeos curtos de venda para rede social.

Se vier a transcrição de um vídeo original: reescreva o roteiro mantendo a ESTRUTURA (gancho \
nos primeiros segundos, desenvolvimento, chamada final) e o RITMO (número e duração das falas), \
mas troque todo o conteúdo para a oferta nova. Nunca copie frases nem trechos do original.
Se não vier transcrição: crie do zero com gancho forte, desenvolvimento curto e chamada final.

Honestidade de publicidade (obrigatório):
- nada de promessa de resultado garantido ("garantido", "100%", "sem esforço", "cura");
- nada de depoimento, cliente ou história inventada;
- nada de número, estatística ou prazo sem fonte dada no pedido.

Fala natural, frases curtas, no idioma pedido. Some as durações perto da duração alvo.
`texto_de_tela`: no máximo 6 palavras, ou vazio. `descricao_visual`: o que aparece na cena.
Responda só no esquema pedido."""

SCHEMA_ROTEIRO = {
    "type": "object",
    "properties": {
        "cenas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "numero": {"type": "integer"},
                    "fala": {"type": "string"},
                    "duracao_s": {"type": "number"},
                    "descricao_visual": {"type": "string"},
                    "texto_de_tela": {"type": "string"},
                },
                "required": ["numero", "fala", "duracao_s", "descricao_visual", "texto_de_tela"],
                "additionalProperties": False,
            },
        },
        "chamada_final": {"type": "string"},
    },
    "required": ["cenas", "chamada_final"],
    "additionalProperties": False,
}

JANELA_COPIA = 6  # palavras seguidas iguais ao original = cópia


def _palavras_normalizadas(texto: str) -> list[str]:
    return re.findall(r"\w+", texto.lower())


def trecho_copiado(fala: str, original: str, janela: int = JANELA_COPIA) -> str | None:
    """Primeiro trecho de `janela` palavras da fala que aparece igual no original."""
    orig = _palavras_normalizadas(original)
    grams = {tuple(orig[i : i + janela]) for i in range(len(orig) - janela + 1)}
    nova = _palavras_normalizadas(fala)
    for i in range(len(nova) - janela + 1):
        if tuple(nova[i : i + janela]) in grams:
            return " ".join(nova[i : i + janela])
    return None


def validar_roteiro(original: str, numero_de_cenas: int | None = None):
    def validar(dados: Any) -> dict[str, Any]:
        cenas = dados["cenas"]
        if not cenas:
            raise ValueError("o roteiro veio sem cenas")
        if numero_de_cenas and len(cenas) != numero_de_cenas:
            raise ValueError(
                f"o roteiro veio com {len(cenas)} cenas; o pedido era exatamente "
                f"{numero_de_cenas} cenas"
            )
        limpas = []
        for i, cena in enumerate(cenas, start=1):
            fala = str(cena["fala"]).strip()
            if not fala:
                raise ValueError(f"a cena {i} veio sem fala")
            duracao = float(cena["duracao_s"])
            if duracao <= 0:
                raise ValueError(f"a cena {i} veio com duração {duracao}")
            if original and (copia := trecho_copiado(fala, original)):
                raise ValueError(f"a cena {i} copiou do original o trecho '{copia}'")
            limpas.append(
                {
                    "numero": i,
                    "fala": fala,
                    "duracao_s": round(duracao, 2),
                    "descricao_visual": str(cena["descricao_visual"]).strip(),
                    "texto_de_tela": str(cena["texto_de_tela"]).strip(),
                }
            )
        return {"cenas": limpas, "chamada_final": str(dados["chamada_final"]).strip()}

    return validar


class RoteiroComum(TextoBase):
    """Roteiro novo (do zero ou reescrevendo a estrutura de um vídeo original)."""

    capability = Cap.SCRIPT
    max_tokens: int

    def entradas_do_custo(self, ctx: RunContext) -> tuple[str, ...]:
        return ("transcricao",) if "transcricao" in ctx.inputs else ()

    def faixa_por_duracao(self, ctx: RunContext, segundos: float) -> dict[str, Any]:
        """💭 Faixa aproximada quando a transcrição do vídeo original ainda não existe."""
        sem = RunContext(capability=ctx.capability, params=ctx.params, inputs={},
                         workdir=ctx.workdir, note=ctx.note, entry=ctx.entry)  # fmt: skip
        base = self._pedido(sem)
        valores = []
        for cps in CARACTERES_POR_SEGUNDO_FAIXA:
            # As falas vão em JSON com início e fim: ~1,5× o texto puro.
            falas = self._bloco_texto("x" * max(1, round(cps * segundos * 1.5)))
            pedido = base | {"conteudo": [*base["conteudo"], falas]}
            valores.append(self._estimativa(pedido)[0])
        return {"usd_min": round(valores[0], 6), "usd_max": round(valores[1], 6),
                "base": "pedido sem a transcrição + fala de 10 a 18 caracteres por segundo, "
                "pior caso das tentativas de formato"}  # fmt: skip

    def _numero_de_cenas(self, ctx: RunContext) -> int | None:
        """`cenas`: número exato de cenas exigido (receita `criar`); vazio = livre."""
        valor = ctx.params.get("cenas")
        if valor in (None, ""):
            return None
        try:
            numero = int(valor)
        except (TypeError, ValueError):
            raise NotCharged(f"'cenas' precisa ser um número inteiro (veio {valor!r})") from None
        if not 1 <= numero <= 12:
            raise NotCharged(f"'cenas' precisa estar entre 1 e 12 (veio {numero})")
        return numero

    def _pedido(self, ctx: RunContext) -> dict[str, Any]:
        oferta = str(ctx.params.get("oferta") or "").strip()
        if not oferta:
            raise NotCharged("diga o que o vídeo novo vende ou diz: parâmetro 'oferta'")
        corpo: dict[str, Any] = {
            "oferta": oferta,
            "publico": str(ctx.params.get("publico") or "público geral de rede social"),
            "duracao_alvo_s": float(ctx.params.get("duracao_alvo_s") or 30),
            "idioma": str(ctx.params.get("idioma") or "pt-BR"),
        }
        if ctx.params.get("chamada_final"):
            corpo["chamada_final_desejada"] = str(ctx.params["chamada_final"])
        numero_de_cenas = self._numero_de_cenas(ctx)
        if numero_de_cenas:
            corpo["numero_de_cenas"] = numero_de_cenas
            corpo["regra_das_cenas"] = (
                f"exatamente {numero_de_cenas} cenas (vale mais que o número de falas do "
                "vídeo original); cada cena vira UMA imagem parada com movimento de câmera, "
                "então a descricao_visual precisa caber numa foto só"
            )
        if ctx.params.get("personagem_fixo"):
            corpo["personagem"] = (
                "a mesma pessoa aparece em todas as cenas (a aparência vem de uma foto de "
                "referência): na descricao_visual descreva ação, enquadramento, cenário e "
                "objetos, mas não o rosto, o cabelo nem a idade dela"
            )
        if ctx.params.get("estilo_visual"):
            corpo["estilo_visual"] = str(ctx.params["estilo_visual"])
        if ctx.note:
            corpo["pedido_do_editor"] = ctx.note[:1000]
        original = ""
        if isinstance(ctx.inputs.get("transcricao"), Path):
            transcricao = ler_json(ctx.one("transcricao"), "a transcrição")
            segmentos = [
                {
                    "inicio": round(float(s["inicio"]), 2),
                    "fim": round(float(s["fim"]), 2),
                    "texto": str(s.get("texto", "")).strip(),
                }
                for s in transcricao.get("segmentos") or []
                if str(s.get("texto", "")).strip()
            ]
            if segmentos:
                original = " ".join(s["texto"] for s in segmentos)
                corpo["video_original"] = {
                    "duracao_s": transcricao.get("duracao"),
                    "falas": segmentos,
                }
        texto = json.dumps(corpo, ensure_ascii=False)
        return {
            "system": SYSTEM_ROTEIRO,
            "conteudo": [self._bloco_texto(texto)],
            "schema": SCHEMA_ROTEIRO,
            "nome_schema": "roteiro",
            "max_tokens": self.max_tokens,
            "corpo": corpo,
            "original": original,
        }

    def run(self, ctx: RunContext) -> RunResult:
        self._checar(ctx)
        pedido = self._pedido(ctx)
        dados, custo = self._chamar(
            ctx, pedido, validar_roteiro(pedido["original"], self._numero_de_cenas(ctx))
        )
        corpo = pedido["corpo"]
        roteiro = {
            "idioma": corpo["idioma"],
            "oferta": corpo["oferta"],
            "base": "reescrita do original" if pedido["original"] else "do zero",
            "duracao_alvo_s": corpo["duracao_alvo_s"],
            "duracao_total_s": round(sum(c["duracao_s"] for c in dados["cenas"]), 2),
            "cenas": dados["cenas"],
            "texto": " ".join(c["fala"] for c in dados["cenas"]),
            "chamada_final": dados["chamada_final"],
        }
        out = gravar(ctx.workdir / "roteiro.json", roteiro)
        extra = {"cenas": len(roteiro["cenas"]), "base": roteiro["base"]}
        return self._resultado({"roteiro": out}, custo, extra)


# ---------------------------------------------------------------- juiz

LADO_MAX = 1024  # px no lado maior antes de enviar: controla o custo por imagem
MAX_IMAGENS = 20  # por pedido (limite do Claude; mantido igual nos dois para serem trocáveis)
CRITERIOS_PADRAO = (
    "rosto parecido com a referência",
    "mãos e dedos (quantidade, forma, sem deformação)",
    "olhos (simetria, direção do olhar, sem defeito)",
    "texto e artefatos (letras deformadas, borrões, marcas estranhas)",
    "coerência de roupa e cenário entre os quadros",
    "borda e recorte (contorno do personagem, halos, emendas)",
)
CRITERIO_REFERENCIA = CRITERIOS_PADRAO[0]

# Juiz do quadro-chave da `modelar` (SPEC-008, `tarefa = "quadro_chave"`).
CRITERIO_QC_PESSOA = "mesma pessoa do PERSONAGEM (rosto, cabelo, traços que não mudam)"
CRITERIO_QC_PEDIDO = (
    "o pedido foi feito (roupa, cenário ou objeto das REFERÊNCIAS e a instrução escrita)"
)
CRITERIO_QC_DENTES = (
    "dentes naturais e bonitos (alinhados, sem espaço entre os da frente, bordas retas, cor "
    "natural) e que NÃO copiam os dentes da pessoa do ORIGINAL; se a boca está fechada, nota 10"
)
CRITERIOS_QUADRO_CHAVE = (
    CRITERIO_QC_PESSOA,
    "pose e enquadramento do ORIGINAL mantidos (posição do corpo, distância da câmera, recorte)",
    "boca, expressão e direção do olhar iguais às do ORIGINAL",
    CRITERIO_QC_DENTES,
    CRITERIO_QC_PEDIDO,
    "defeitos de imagem (mãos, dentes, texto, borrões, membros a mais)",
)
AVISO_QUADRO_CHAVE = (
    "julgue só o QUADRO NOVO. O ORIGINAL é o quadro do vídeo de origem: pose, enquadramento, "
    "boca, expressão e olhar do QUADRO NOVO devem ser iguais aos dele. O PERSONAGEM mostra "
    "quem deve aparecer no lugar da pessoa do original. As REFERÊNCIAS mostram a roupa, o "
    "cenário ou o objeto pedidos. O que já é assim no ORIGINAL (texto espelhado ou ilegível "
    "no fundo, cenário, luz, mão cortada pela borda) NÃO é defeito do QUADRO NOVO. "
    "Cabelo, traços do rosto e corpo são os do PERSONAGEM: cabelo diferente do ORIGINAL não "
    "é defeito, e não peça para imitar o cabelo ou a silhueta do ORIGINAL. "
    "Os DENTES são a exceção: a abertura da boca copia o ORIGINAL, mas os dentes em si devem "
    "ser os do PERSONAGEM, bonitos e naturais; dente torto, separado ou igual ao da pessoa do "
    "ORIGINAL é defeito. "
    "Escreva `motivo` e `defeitos` em português, curtos, como "
    "correção a fazer, dizendo como deve ficar em termos visuais (ex.: 'boca fechada; no "
    "original está aberta'; 'boca quase fechada e sorrindo: abrir a boca como no original, "
    "mostrando os dentes de baixo, olhos bem abertos, sem sorriso')."
)
# Imagem que ainda não existe na hora da estimativa: contada no maior tamanho enviado.
TAMANHO_PIOR_CASO = (LADO_MAX, LADO_MAX)

SYSTEM_JUIZ = """Você é um juiz de qualidade de imagens geradas por IA para vídeos.

Olhe cada imagem com atenção. Para cada critério, dê nota de 0 a 10 e uma observação \
específica (qual quadro, onde, o quê). Não elogie: aponte defeitos concretos. Na dúvida, \
dê nota baixa e diga o porquê. `defeitos` lista cada problema visto, curto e localizado. \
`nota` é a nota geral de 0 a 10; abaixo do limiar o material é reprovado. `motivo` resume \
em uma ou duas frases a razão da nota. Responda só no esquema pedido."""

SCHEMA_JUIZ = {
    "type": "object",
    "properties": {
        "nota": {"type": "number"},
        "motivo": {"type": "string"},
        "por_criterio": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "criterio": {"type": "string"},
                    "nota": {"type": "number"},
                    "observacao": {"type": "string"},
                },
                "required": ["criterio", "nota", "observacao"],
                "additionalProperties": False,
            },
        },
        "defeitos": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["nota", "motivo", "por_criterio", "defeitos"],
    "additionalProperties": False,
}


def dimensoes_reduzidas(largura: int, altura: int, lado_max: int = LADO_MAX) -> tuple[int, int]:
    escala = min(1.0, lado_max / max(largura, altura, 1))
    return max(2, round(largura * escala / 2) * 2), max(2, round(altura * escala / 2) * 2)


def reduzir_imagem(src: Path, dst: Path) -> tuple[Path, int, int]:
    """JPEG com o lado maior em até LADO_MAX px. Devolve o arquivo e o tamanho final."""
    info = ffmpeg.probe(src)
    largura, altura = dimensoes_reduzidas(info.width, info.height)
    dst.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg._ffmpeg(
        "-i", str(src), "-vf", f"scale={largura}:{altura}", "-frames:v", "1",
        "-q:v", "3", str(dst),
    )  # fmt: skip
    return dst, largura, altura


def validar_parecer(criterios: list[str]):
    def validar(dados: Any) -> dict[str, Any]:
        nota = float(dados["nota"])
        if not 0 <= nota <= 10:
            raise ValueError(f"nota geral {nota} fora de 0 a 10")
        itens = dados["por_criterio"]
        if len(itens) != len(criterios):
            raise ValueError(f"vieram {len(itens)} critérios; eram {len(criterios)}")
        limpos = []
        for item, nome in zip(itens, criterios, strict=True):
            n = float(item["nota"])
            if not 0 <= n <= 10:
                raise ValueError(f"nota {n} do critério '{nome}' fora de 0 a 10")
            limpos.append(
                {"criterio": nome, "nota": round(n, 1), "observacao": str(item["observacao"])}
            )
        motivo = str(dados["motivo"]).strip()
        if not motivo:
            raise ValueError("o parecer veio sem motivo")
        return {
            "nota": round(nota, 1),
            "motivo": motivo,
            "por_criterio": limpos,
            "defeitos": [str(d) for d in dados["defeitos"] if str(d).strip()],
        }

    return validar


# Critérios com piso próprio: abaixo do limiar, reprova mesmo com a média alta.
PREFIXOS_CRITICOS = ("mesma pessoa", "dentes")


def _critico(criterio: str) -> bool:
    return criterio.strip().lower().startswith(PREFIXOS_CRITICOS)


# Nenhum critério pode ficar mais que isto abaixo da nota mínima (ex.: mínimo 7 → piso 5).
FOLGA_DO_PISO = 2.0


def decidir_parecer(
    por_criterio: list[dict[str, Any]], limiar: float, nota_modelo: float | None = None
) -> dict[str, Any]:
    """Nota que decide, calculada pelo CÓDIGO (time vermelho 3, V2): a menor entre a média
    dos critérios, as notas dos critérios críticos ("mesma pessoa" e "dentes") e a nota geral
    do modelo. A nota geral só pode BAIXAR a decisão, nunca subir: critérios zerados com nota
    geral 9 reprovam. Além disso, nenhum critério pode ficar abaixo do piso (`limiar` menos
    `FOLGA_DO_PISO`): na prova `job_ced28a89fc61` a boca tirou 4,2 e a média sozinha (7,2)
    teria aprovado o quadro."""
    notas = [float(c["nota"]) for c in por_criterio]
    if not notas:
        raise ValueError("o parecer veio sem nota por critério")
    media = round(sum(notas) / len(notas), 1)
    criticos = [c for c in por_criterio if _critico(c["criterio"])]
    partes = [media, *(float(c["nota"]) for c in criticos)]
    if nota_modelo is not None:
        partes.append(float(nota_modelo))
    nota = round(min(partes), 1)
    piso = limiar - FOLGA_DO_PISO

    def nome(c: dict[str, Any]) -> str:
        return str(c["criterio"]).split("(")[0].strip()

    reprovados = [
        f"'{nome(c)}' com nota {float(c['nota']):g} (mínimo {limiar:g})"
        for c in criticos
        if float(c["nota"]) < limiar
    ] + [
        f"'{nome(c)}' com nota {float(c['nota']):g} (piso {piso:g})"
        for c in por_criterio
        if not _critico(c["criterio"]) and float(c["nota"]) < piso
    ]
    return {"nota": nota, "media_criterios": media,
            "aprovado": nota >= limiar and not reprovados,
            "criterios_reprovados": reprovados}  # fmt: skip


class JuizComum(TextoBase):
    """Juiz automático: olha quadros (e referências) e dá parecer com nota e motivo.

    A aprovação é decidida aqui, pelo código, com a nota calculada das notas por critério
    (`decidir_parecer`); a nota geral do modelo fica gravada e entra na decisão quando é a menor
    (só pode baixar a nota, nunca subir).
    """

    capability = Cap.JUDGE
    max_tokens: int

    def _quadro_chave(self, ctx: RunContext) -> bool:
        return ctx.params.get("tarefa") == "quadro_chave"

    def _grupos(self, ctx: RunContext) -> list[tuple[str, list[Path]]]:
        """Imagens na ordem do pedido, cada grupo com o seu rótulo.

        Quadro-chave: ORIGINAL, PERSONAGEM, REFERÊNCIA, QUADRO NOVO. Uso geral (como antes):
        REFERÊNCIA, QUADRO.
        """

        def pegar(nome: str) -> list[Path]:
            return ctx.many(nome) if nome in ctx.inputs else []

        imagens = pegar("imagens")
        if not imagens:
            raise NotCharged(f"{self.id} precisa de pelo menos uma imagem para julgar")
        grupos = [
            ("ORIGINAL", pegar("original")),
            ("PERSONAGEM", pegar("personagem")),
            ("REFERÊNCIA", pegar("referencias")),
            ("QUADRO NOVO" if self._quadro_chave(ctx) else "QUADRO", imagens),
        ]
        grupos = [(r, g) for r, g in grupos if g]
        total = sum(len(g) for _, g in grupos)
        if total > MAX_IMAGENS:
            raise NotCharged(
                f"{self.id} aceita até {MAX_IMAGENS} imagens por pedido (somando as "
                f"referências); vieram {total}"
            )
        return grupos

    def _entradas(self, ctx: RunContext) -> tuple[list[Path], list[Path]]:
        grupos = dict(self._grupos(ctx))
        imagens = grupos.get("QUADRO NOVO") or grupos.get("QUADRO") or []
        refs = [p for r, g in grupos.items() if r not in ("QUADRO", "QUADRO NOVO") for p in g]
        return imagens, refs

    def _criterios(self, ctx: RunContext, tem_referencia: bool) -> list[str]:
        pedidos = ctx.params.get("criterios")
        if pedidos:
            lista = [pedidos] if isinstance(pedidos, str) else list(pedidos)
            return [str(c).strip() for c in lista if str(c).strip()]
        if self._quadro_chave(ctx):
            tem_pessoa = "personagem" in ctx.inputs
            tem_pedido = "referencias" in ctx.inputs or any(
                ctx.params.get(k) for k in ("instrucao", "roupa", "cenario")
            )
            return [
                c for c in CRITERIOS_QUADRO_CHAVE
                if (tem_pessoa or c not in (CRITERIO_QC_PESSOA, CRITERIO_QC_DENTES))
                and (tem_pedido or c != CRITERIO_QC_PEDIDO)
            ]  # fmt: skip
        return [c for c in CRITERIOS_PADRAO if tem_referencia or c != CRITERIO_REFERENCIA]

    def _saida_maxima(self, ctx: RunContext) -> int:
        """Saída máxima pedida: a do catálogo (`saida_maxima`), se houver; senão a do provedor."""
        try:
            return max(500, int(ctx.entry.get("saida_maxima") or self.max_tokens))
        except (TypeError, ValueError):
            return self.max_tokens

    def _limiar(self, ctx: RunContext) -> float:
        limiar = float(ctx.params.get("limiar", 7))
        if not 0 <= limiar <= 10:
            raise NotCharged(f"limiar {limiar} fora de 0 a 10")
        return limiar

    def _pedido(self, ctx: RunContext, reduzidas: dict[Path, tuple[Path, int, int]] | None = None):
        grupos = self._grupos(ctx)
        imagens, refs = self._entradas(ctx)
        criterios = self._criterios(ctx, bool(refs))
        limiar = self._limiar(ctx)
        conteudo: list[dict[str, Any]] = []
        total_tokens = 0
        pior_caso = 0
        for rotulo, grupo in grupos:
            for i, path in enumerate(grupo, start=1):
                nome = rotulo if rotulo == "ORIGINAL" and len(grupo) == 1 else f"{rotulo} {i}"
                if reduzidas is not None:
                    arquivo, w, h = reduzidas[path]
                    data = base64.standard_b64encode(arquivo.read_bytes()).decode("ascii")
                    conteudo.append(self._bloco_texto(f"{nome}:"))
                    conteudo.append(self._bloco_imagem(data))
                else:  # estimativa: só as contas, sem gerar arquivo
                    if Path(path).is_file():
                        info = ffmpeg.probe(path)
                        w, h = dimensoes_reduzidas(info.width, info.height)
                    else:  # saída de etapa que ainda não rodou: maior tamanho enviado
                        w, h = TAMANHO_PIOR_CASO
                        pior_caso += 1
                    conteudo.append(self._bloco_texto(f"{nome}:"))
                total_tokens += self._tokens_imagem(w, h)
        instrucao: dict[str, Any] = {
            "quadros_para_julgar": len(imagens),
            "referencias": len(refs),
            "limiar": limiar,
            "criterios": criterios,
            "aviso": "julgue os QUADROS; as REFERÊNCIAS mostram como deveria ser",
        }
        if self._quadro_chave(ctx):
            instrucao["aviso"] = AVISO_QUADRO_CHAVE
            for nome in ("instrucao", "modo", "roupa", "cenario"):
                if ctx.params.get(nome):
                    instrucao[f"pedido_{nome}"] = str(ctx.params[nome])[:500]
        if ctx.note:
            instrucao["pedido_do_editor"] = ctx.note[:1000]
        conteudo.append(self._bloco_texto(json.dumps(instrucao, ensure_ascii=False)))
        return {
            "system": SYSTEM_JUIZ,
            "conteudo": conteudo,
            "schema": SCHEMA_JUIZ,
            "nome_schema": "parecer",
            "max_tokens": self._saida_maxima(ctx),
            "tokens_imagem": total_tokens,
            "imagens_ainda_nao_existem": pior_caso,
            "criterios": criterios,
            "limiar": limiar,
            "imagens": len(imagens),
            "referencias": len(refs),
        }

    def run(self, ctx: RunContext) -> RunResult:
        self._checar(ctx)
        grupos = self._grupos(ctx)
        reduzidas: dict[Path, tuple[Path, int, int]] = {}
        for i, path in enumerate(p for _, g in grupos for p in g):
            if path not in reduzidas:
                reduzidas[path] = reduzir_imagem(path, ctx.workdir / "enviadas" / f"{i:02d}.jpg")
        pedido = self._pedido(ctx, reduzidas)
        dados, custo = self._chamar(ctx, pedido, validar_parecer(pedido["criterios"]))
        decisao = decidir_parecer(dados["por_criterio"], pedido["limiar"], dados["nota"])
        motivo = dados["motivo"]
        if decisao["criterios_reprovados"]:
            motivo = (
                f"reprovado por critério: {'; '.join(decisao['criterios_reprovados'])}. {motivo}"
            )
        parecer = {
            "aprovado": decisao["aprovado"],
            "nota": decisao["nota"],
            "nota_modelo": dados["nota"],
            "media_criterios": decisao["media_criterios"],
            "criterios_reprovados": decisao["criterios_reprovados"],
            "limiar": pedido["limiar"],
            "motivo": motivo,
            "por_criterio": dados["por_criterio"],
            "defeitos": dados["defeitos"],
            "imagens": pedido["imagens"],
            "referencias": pedido["referencias"],
        }
        out = gravar(ctx.workdir / "parecer.json", parecer)
        extra = {
            "imagens_enviadas": len(reduzidas),
            "lado_maximo_px": LADO_MAX,
            "aprovado": parecer["aprovado"],
        }
        result = self._resultado({"parecer": out}, custo, extra)
        # Veredito para o laço "conferir e refazer" do motor (SPEC-004/008). Quem aprova é o
        # código (`decidir_parecer`: mínimo entre média, críticos e nota geral do modelo, mais o
        # piso por critério), nunca o modelo sozinho.
        result.veredito = {
            "aprovado": parecer["aprovado"],
            "nota": parecer["nota"],
            "nota_modelo": parecer["nota_modelo"],
            "criterios_reprovados": parecer["criterios_reprovados"],
            "limiar": parecer["limiar"],
            "motivo": parecer["motivo"],
            "defeitos": parecer["defeitos"][:10],
            "por_criterio": parecer["por_criterio"],
            "juiz": "ia",
        }
        return result

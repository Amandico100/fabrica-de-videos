"""Laço de qualidade "nível máximo" para imagens que se pagam uma vez (ficha e imagem-base).

Pedido do dono (2026-12-11): fichas e imagens-base "triplo A", com juiz exigente e laço até
atingir o nível, mas sem jogar dinheiro fora. Medida nossa (📊, R13/R15): a imagem-base é o que
mais pesa no vídeo modelado (luz uniforme no rosto deu a melhor nota de boca) e a identidade vem
de fotos nítidas.

O laço (`rodar_laco`), puro e testável (gerar, medir e julgar entram como funções):

1. gera N candidatas (cada uma é uma chamada paga ao gerador do catálogo);
2. mede de graça, nesta máquina: rosto achado, identidade contra as fotos de referência (YuNet +
   SFace, o mesmo conferente da ficha), luz no rosto (metade esquerda contra a direita),
   nitidez e estouro. Candidata que reprova aqui NÃO vai ao juiz pago;
3. o juiz por visão (catálogo `judge.vision`) olha as que sobraram, na ordem da medida local,
   com a régua escrita em `REGUA`; para na primeira aprovada;
4. nenhuma passou: a correção (o que o juiz e o medidor apontaram) vai no pedido da rodada
   seguinte;
5. para quando passa, quando acabam as rodadas ou quando a próxima chamada passaria do TETO de
   gasto. As três condições são obrigatórias.

Três níveis (`NIVEIS`): rascunho (1 candidata, sem juiz), padrao (2 candidatas, juiz uma vez,
sem correção) e maximo (laço completo, régua mais alta). Ficha e imagem-base saem no máximo por
padrão: pagam-se uma vez por personagem ou por cena.

O provedor `QualidadeImagem` (id `qualidade-imagem`) põe o laço dentro do motor: atende a
mesma capacidade do gerador que embrulha (linha do catálogo com `gerador` e `juiz`), registra
cada chamada (provedor, modelo, tempo, custo, base do custo, evidência) no `cost_basis` da
tentativa e devolve a vencedora (`imagem`), as finalistas e a folha lado a lado.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from fabrica.db import Evidence
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult

# ---------------------------------------------------------------- níveis


@dataclass(frozen=True)
class Nivel:
    id: str
    nome: str
    candidatas: int  # por rodada
    rodadas: int  # rodadas com correção (1 = sem laço)
    juiz: bool
    limiar_juiz: float  # nota mínima do juiz (0 a 10); cada critério tem piso = limiar − 2
    limiar_identidade: float  # cosseno SFace mínimo contra as fotos de referência
    luz_minima: float  # razão escuro/claro entre as metades do rosto (só rosto de frente)
    teto_usd: float  # teto padrão de gasto por imagem final (gerar + julgar)
    descricao: str


NIVEIS: dict[str, Nivel] = {
    "rascunho": Nivel(
        "rascunho", "Rascunho", candidatas=1, rodadas=1, juiz=False, limiar_juiz=0.0,
        limiar_identidade=0.363, luz_minima=0.0, teto_usd=0.30,
        descricao="1 imagem, sem juiz: para testar a ideia antes de gastar.",
    ),
    "padrao": Nivel(
        "padrao", "Padrão", candidatas=2, rodadas=1, juiz=True, limiar_juiz=7.0,
        limiar_identidade=0.363, luz_minima=0.0, teto_usd=0.80,
        descricao="2 imagens, o juiz olha uma vez e escolhe; sem nova rodada.",
    ),
    "maximo": Nivel(
        "maximo", "Máximo", candidatas=2, rodadas=3, juiz=True, limiar_juiz=8.5,
        limiar_identidade=0.40, luz_minima=0.55, teto_usd=1.50,
        descricao=(
            "2 imagens por rodada, juiz exigente e até 3 rodadas com correção, até passar ou "
            "bater o teto. Padrão da ficha e da imagem-base (pagam-se uma vez)."
        ),
    ),
}  # fmt: skip
NIVEL_PADRAO = "maximo"
# 💭 Limiares de identidade e de luz: identidade 0,363 é o padrão publicado do SFace (fotos
# nítidas da mesma pessoa dão 0,6 a 0,8; a imagem-base escolhida no R13 deu 0,32–0,42 contra
# fotos reais); luz 0,55 ainda não calibrada. Perfis e poses sem rosto de frente não passam
# pela regra da luz.


def nivel(nome: str | None) -> Nivel:
    chave = str(nome or NIVEL_PADRAO).strip().lower()
    if chave not in NIVEIS:
        raise ValueError(
            f"nível de qualidade de imagem '{nome}' não existe: use rascunho, padrao ou maximo"
        )
    return NIVEIS[chave]


def nivel_dos_params(params: dict[str, Any], padrao: str = NIVEL_PADRAO) -> Nivel:
    """`qualidade_imagem` vale mais; `qualidade` só conta se for um dos três níveis."""
    if params.get("qualidade_imagem"):
        return nivel(str(params["qualidade_imagem"]))
    if str(params.get("qualidade") or "").lower() in NIVEIS:
        return nivel(str(params["qualidade"]))
    return nivel(padrao)


# ---------------------------------------------------------------- régua do juiz

# Começar por "mesma pessoa" ou "dentes" torna o critério CRÍTICO no juiz (piso = limiar).
CRITERIO_IDENTIDADE = (
    "mesma pessoa do PERSONAGEM (formato do rosto, olhos, nariz, boca, sobrancelhas, cabelo, "
    "tom de pele e traços que não mudam)"
)
REGUA = (
    "parece foto de verdade tirada com celular: ninguém diria que é IA (sem brilho de "
    "plástico, sem simetria perfeita, sem acabamento de ilustração)",
    "pele e textura reais: poros, pequenas manchas e imperfeições naturais; sem pele lisa de "
    "plástico, sem retoque pesado, sem borrão",
    "olhos e dentes: íris, reflexos e olhar coerentes e no mesmo ponto; dentes naturais, "
    "alinhados e sem faixa branca chapada (se os dentes não aparecem, julgue só os olhos)",
    "mãos e dedos: cinco dedos, juntas e unhas naturais, sem dedos fundidos (se não aparecem "
    "mãos, dê 10)",
    "cabelo: fios soltos e linha do cabelo naturais, sem massa borrada nem fios derretidos",
    "proporções naturais de cabeça, pescoço, ombros e corpo",
    "luz coerente com o ambiente e UNIFORME no rosto: sem metade do rosto escura, sem "
    "estouro de branco, sem sombra dura na boca",
    "fundo plausível: objetos inteiros, perspectiva certa, nada derretido ou repetido",
    "sem texto, letras, logotipo, marca inventada ou marca d'água",
)
CRITERIOS_QUADRO = (
    "pose e enquadramento do ORIGINAL mantidos (posição do corpo, distância da câmera, recorte)",
    "boca, expressão e direção do olhar iguais às do ORIGINAL",
)
AVISO_REGUA = (
    "Régua de nível máximo: esta imagem vai virar a base de um vídeo e precisa passar por FOTO "
    "REAL. Seja exigente: nota 9 ou 10 só se você não acharia defeito olhando com lupa; "
    "qualquer cara de IA, pele de plástico, dedo errado, texto inventado ou rosto diferente "
    "derruba a nota. Aponte cada defeito com o lugar exato, para a próxima tentativa corrigir."
)


# Com produto do projeto na cena (UGC): o rótulo é texto que TEM de aparecer e ser fiel. Sem
# isto o juiz reprovava a imagem certa por "texto na imagem" (medido em 12/12/2026: rótulo
# perfeito, nota 2 nesse critério).
CRITERIO_SEM_TEXTO = REGUA[-1]
CRITERIO_SEM_TEXTO_COM_PRODUTO = (
    "sem texto, letras, logotipo ou marca d'água FORA do produto: o rótulo do PRODUTO das "
    "referências pode e deve aparecer; legenda, texto de tela e marca inventada continuam "
    "proibidos"
)
CRITERIO_PRODUTO = (
    "produto igual ao das REFERÊNCIAS de produto: mesma forma, cores, tampa e rótulo com as "
    "mesmas palavras, legível e sem letra inventada, no tamanho e na posição do objeto do "
    "ORIGINAL, segurado de forma natural (se o produto não aparece nesta imagem, dê 10)"
)
# O primeiro quadro de uma tomada de UGC muitas vezes pega a mão em movimento: o borrão é do
# original e copiá-lo é o certo (o vídeo nasce desse quadro).
CRITERIO_MAOS = REGUA[3]
CRITERIO_MAOS_COM_ORIGINAL = (
    "mãos e dedos: cinco dedos, juntas e unhas naturais, sem dedos fundidos; mão borrada de "
    "movimento só é defeito se no ORIGINAL ela estiver nítida (se não aparecem mãos, dê 10)"
)


def criterios(
    *, tem_personagem: bool, tem_original: bool, tem_produto: bool = False
) -> list[str]:
    lista: list[str] = []
    if tem_personagem:
        lista.append(CRITERIO_IDENTIDADE)
    for criterio in REGUA:
        if criterio == CRITERIO_SEM_TEXTO and tem_produto:
            criterio = CRITERIO_SEM_TEXTO_COM_PRODUTO
        elif criterio == CRITERIO_MAOS and tem_original:
            criterio = CRITERIO_MAOS_COM_ORIGINAL
        lista.append(criterio)
    if tem_produto:
        lista.append(CRITERIO_PRODUTO)
    if tem_original:
        lista += CRITERIOS_QUADRO
    return lista


# ---------------------------------------------------------------- medida local (grátis)


def medir_local(
    imagem: Path,
    referencias: list[Path],
    *,
    comparador: Any = None,
) -> dict[str, Any]:
    """Medidas grátis nesta máquina. Nunca lança: o que não deu para medir fica dito.

    - `rosto`: achado ou não, largura em px e se está de frente (pelos 5 pontos do YuNet);
    - `identidade`: cosseno SFace contra cada referência (máximo e média);
    - `luz`: razão entre o brilho médio da metade mais escura e da mais clara do rosto;
    - `nitidez`: variância do Laplaciano no rosto (só registro, sem régua ainda);
    - `estouro`: fração de pixels quase brancos ou quase pretos na imagem inteira.
    """
    inicio = time.monotonic()
    medida: dict[str, Any] = {"medido": False}
    try:
        import cv2
        import numpy as np

        from fabrica.media import rosto as rosto_mod

        comp = comparador or rosto_mod.comparador()
        img = rosto_mod._ler_imagem(imagem)
        cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        medida["estouro"] = round(float(np.mean((cinza > 250) | (cinza < 5))), 4)
        caixa = comp.rosto(img)
        if caixa is None:
            medida |= {"medido": True, "rosto": False, "motivo": "nenhum rosto achado"}
            return medida | {"segundos": round(time.monotonic() - inicio, 3)}
        x, y, w, h = (int(round(float(v))) for v in caixa[:4])
        pontos = [float(v) for v in caixa[4:14]]
        olho_d, olho_e, nariz = pontos[0:2], pontos[2:4], pontos[4:6]
        dist_olhos = max(1.0, abs(olho_e[0] - olho_d[0]))
        meio_olhos = (olho_d[0] + olho_e[0]) / 2
        desvio = abs(nariz[0] - meio_olhos) / dist_olhos
        de_frente = desvio < 0.15
        H, W = cinza.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + w), min(H, y + h)
        recorte = cinza[y0:y1, x0:x1]
        luz = None
        nitidez = None
        if recorte.size and recorte.shape[1] >= 8:
            metade = recorte.shape[1] // 2
            esq = float(np.mean(recorte[:, :metade]))
            dir_ = float(np.mean(recorte[:, metade:]))
            luz = round(min(esq, dir_) / max(esq, dir_, 1.0), 3)
            nitidez = round(float(cv2.Laplacian(recorte, cv2.CV_64F).var()), 1)
        medida |= {
            "medido": True,
            "rosto": True,
            "largura_rosto": w,
            "de_frente": de_frente,
            "desvio_nariz": round(desvio, 3),
            "luz": luz,
            "nitidez": nitidez,
        }
        notas = []
        for ref in referencias:
            comparacao = comp.comparar(ref, imagem)
            if comparacao.get("medido"):
                notas.append(float(comparacao["nota"]))
            else:
                medida.setdefault("identidade_avisos", []).append(
                    f"{Path(ref).name}: {comparacao.get('motivo')}"
                )
        if notas:
            medida["identidade"] = {
                "maxima": round(max(notas), 4),
                "media": round(sum(notas) / len(notas), 4),
                "referencias": len(notas),
            }
    except Exception as exc:  # noqa: BLE001 - a medida grátis nunca derruba o laço
        medida |= {"medido": False, "motivo": f"não consegui medir nesta máquina: {exc}"[:300]}
    return medida | {"segundos": round(time.monotonic() - inicio, 3)}


def reprovacao_local(
    medida: dict[str, Any], nv: Nivel, *, espera_rosto: bool, exige_luz: bool
) -> list[str]:
    """Motivos (em português) para a candidata NEM ir ao juiz pago. Vazio = segue."""
    if not medida.get("medido"):
        return []  # sem medida, o juiz decide (nunca reprovar pelo que não foi medido)
    motivos: list[str] = []
    if espera_rosto and medida.get("rosto") is False:
        motivos.append("nenhum rosto achado na imagem")
    ident = (medida.get("identidade") or {}).get("maxima")
    if espera_rosto and ident is not None and ident < nv.limiar_identidade:
        motivos.append(
            f"não parece a mesma pessoa das fotos (semelhança {ident:.2f}; mínimo "
            f"{nv.limiar_identidade:.2f})"
        )
    luz = medida.get("luz")
    de_frente = bool(medida.get("de_frente"))
    if exige_luz and de_frente and luz is not None and luz < nv.luz_minima:
        motivos.append(
            f"luz desigual no rosto (lado escuro com {luz:.0%} do brilho do lado claro; "
            f"mínimo {nv.luz_minima:.0%})"
        )
    return motivos


def _nota_local(medida: dict[str, Any]) -> float:
    """Ordem de ida ao juiz: identidade primeiro (a mais parecida vai antes)."""
    ident = (medida.get("identidade") or {}).get("maxima")
    return float(ident) if ident is not None else 0.0


# ---------------------------------------------------------------- correção do pedido

_CORRECAO_LOCAL = {
    "nenhum rosto": "the face must be clearly visible and in focus",
    "mesma pessoa": "the face must be EXACTLY the person of the reference images (same face "
    "shape, eyes, nose, mouth, eyebrows, hairline and skin tone)",
    "luz desigual": "soft, even, diffuse light on the whole face, both sides equally lit, no "
    "half of the face in shadow, no hard shadow on the mouth",
}


def correcao(candidatas: list[Candidata]) -> str:
    """Texto que vai como "Correction requested" na rodada seguinte."""
    partes: list[str] = []
    for c in candidatas:
        for motivo in c.motivos_locais:
            for chave, texto in _CORRECAO_LOCAL.items():
                if chave in motivo and texto not in partes:
                    partes.append(texto)
    julgadas = sorted(
        (c for c in candidatas if c.parecer), key=lambda c: -float(c.parecer.get("nota") or 0)
    )
    if julgadas:
        melhor = julgadas[0].parecer
        defeitos = [str(d) for d in melhor.get("defeitos") or []][:8]
        baixos = [
            f"{str(item['criterio']).split(':')[0]} ({item['observacao']})"
            for item in melhor.get("por_criterio") or []
            if float(item.get("nota") or 0) < 8.5
        ][:6]
        if defeitos:
            partes.append("Fix these defects seen by the reviewer: " + "; ".join(defeitos))
        if baixos:
            partes.append("Weak points to improve: " + "; ".join(baixos))
    partes.append(
        "It must look like a real unretouched smartphone photo: real skin texture with pores, "
        "natural hair strands, correct hands, no text or logos"
    )
    return ". ".join(partes)[:1800]


# ---------------------------------------------------------------- laço (puro)


@dataclass
class Gerado:
    caminho: Path
    custo_usd: float
    registro: dict[str, Any]
    evidencia: str = Evidence.GENERATIVE


@dataclass
class Julgado:
    aprovado: bool
    nota: float
    motivo: str
    parecer: dict[str, Any]
    custo_usd: float
    registro: dict[str, Any]


@dataclass
class Candidata:
    rodada: int
    indice: int
    caminho: Path
    custo_usd: float
    registro: dict[str, Any]
    evidencia: str
    medida: dict[str, Any] = field(default_factory=dict)
    motivos_locais: list[str] = field(default_factory=list)
    parecer: dict[str, Any] | None = None
    juiz_registro: dict[str, Any] | None = None
    aprovada: bool = False
    situacao: str = "gerada"

    @property
    def nome(self) -> str:
        return f"r{self.rodada}c{self.indice}"

    def resumo(self) -> dict[str, Any]:
        return {
            "candidata": self.nome,
            "rodada": self.rodada,
            "arquivo": self.caminho.name,
            "situacao": self.situacao,
            "aprovada": self.aprovada,
            "custo_usd": round(self.custo_usd, 6),
            "geracao": self.registro,
            "evidencia": self.evidencia,
            "medida_local": self.medida,
            "reprovada_na_medida_local": self.motivos_locais,
            "juiz": (
                {
                    "nota": self.parecer.get("nota"),
                    "aprovado": self.parecer.get("aprovado"),
                    "motivo": self.parecer.get("motivo"),
                    "defeitos": self.parecer.get("defeitos"),
                    "por_criterio": self.parecer.get("por_criterio"),
                    "chamada": self.juiz_registro,
                }
                if self.parecer
                else None
            ),
        }


@dataclass
class ResultadoLaco:
    nivel: str
    vencedora: Candidata | None
    candidatas: list[Candidata]
    gasto_usd: float
    teto_usd: float
    parada: str  # aprovada | rodadas | teto | erro | sem_juiz
    rodadas_feitas: int
    erros: list[str] = field(default_factory=list)
    correcoes: list[str] = field(default_factory=list)

    @property
    def atingiu(self) -> bool:
        return self.vencedora is not None and self.vencedora.aprovada

    def finalistas(self, quantas: int = 3) -> list[Candidata]:
        def chave(c: Candidata) -> tuple:
            nota = float((c.parecer or {}).get("nota") or -1)
            return (c.aprovada, not c.motivos_locais, nota, _nota_local(c.medida))

        ordem = sorted(self.candidatas, key=chave, reverse=True)
        if self.vencedora is not None and self.vencedora in ordem:
            ordem.remove(self.vencedora)
            ordem.insert(0, self.vencedora)
        return ordem[:quantas]


def rodar_laco(
    *,
    nv: Nivel,
    teto_usd: float,
    gerar: Callable[[str, int, int], Gerado],
    medir: Callable[[Path], dict[str, Any]],
    julgar: Callable[[Path, str], Julgado] | None,
    est_gerar_usd: float,
    est_julgar_usd: float,
    espera_rosto: bool = True,
    exige_luz: bool = True,
    nota_inicial: str = "",
) -> ResultadoLaco:
    """O laço. `gerar(nota, rodada, indice)`; `julgar(caminho, nota_do_juiz)`.

    Antes de CADA chamada paga confere: gasto real até aqui + estimativa da próxima ≤ teto.
    """
    if teto_usd <= 0:
        raise NotCharged("o laço de qualidade precisa de um teto de gasto maior que zero")
    if nv.juiz and julgar is None:
        raise NotCharged(f"o nível {nv.nome} usa juiz: escolha um juiz (judge.vision)")
    gasto = 0.0
    todas: list[Candidata] = []
    erros: list[str] = []
    correcoes: list[str] = []
    nota = nota_inicial
    parada = "rodadas"
    vencedora: Candidata | None = None
    rodada = 0
    for rodada in range(1, nv.rodadas + 1):
        da_rodada: list[Candidata] = []
        for indice in range(1, nv.candidatas + 1):
            if gasto + est_gerar_usd > teto_usd + 1e-9:
                parada = "teto"
                break
            try:
                feito = gerar(nota, rodada, indice)
            except NotCharged as exc:
                erros.append(f"r{rodada}c{indice}: {exc}")
                parada = "erro"
                break
            except ProviderError as exc:
                parcial = exc.custo_parcial_usd
                gasto += float(parcial if parcial is not None else est_gerar_usd)
                erros.append(f"r{rodada}c{indice}: {exc}")
                parada = "erro"
                break
            gasto += float(feito.custo_usd)
            cand = Candidata(rodada, indice, feito.caminho, float(feito.custo_usd),
                             feito.registro, feito.evidencia)  # fmt: skip
            cand.medida = medir(feito.caminho)
            cand.motivos_locais = reprovacao_local(
                cand.medida, nv, espera_rosto=espera_rosto, exige_luz=exige_luz
            )
            if cand.motivos_locais:
                cand.situacao = "reprovada na medida local (não foi ao juiz)"
            da_rodada.append(cand)
            todas.append(cand)
        if parada in ("teto", "erro") and not da_rodada:
            break
        fila = sorted((c for c in da_rodada if not c.motivos_locais),
                      key=lambda c: -_nota_local(c.medida))  # fmt: skip
        if not nv.juiz:
            if fila or da_rodada:
                vencedora = (fila or da_rodada)[0]
                vencedora.aprovada = not vencedora.motivos_locais
                vencedora.situacao = "escolhida sem juiz (rascunho)"
            parada = "sem_juiz"
            break
        assert julgar is not None
        for cand in fila:
            if gasto + est_julgar_usd > teto_usd + 1e-9:
                parada = "teto"
                cand.situacao = "não julgada: o juiz passaria do teto"
                continue
            try:
                parecer = julgar(cand.caminho, AVISO_REGUA)
            except NotCharged as exc:
                erros.append(f"juiz {cand.nome}: {exc}")
                parada = "erro"
                break
            except ProviderError as exc:
                parcial = exc.custo_parcial_usd
                gasto += float(parcial if parcial is not None else est_julgar_usd)
                erros.append(f"juiz {cand.nome}: {exc}")
                parada = "erro"
                break
            gasto += float(parecer.custo_usd)
            cand.parecer = dict(parecer.parecer, nota=parecer.nota, aprovado=parecer.aprovado,
                                motivo=parecer.motivo)  # fmt: skip
            cand.juiz_registro = parecer.registro
            if parecer.aprovado:
                cand.aprovada = True
                cand.situacao = f"aprovada pelo juiz (nota {parecer.nota:g})"
                vencedora = cand
                parada = "aprovada"
                break
            cand.situacao = f"reprovada pelo juiz (nota {parecer.nota:g})"
        if vencedora is not None or parada in ("teto", "erro"):
            break
        if rodada < nv.rodadas:
            nota = correcao(da_rodada)
            correcoes.append(nota)
    if vencedora is None and todas:
        # Nenhuma atingiu o nível: a melhor vai para o dono decidir no portão, marcada.
        julgadas = [c for c in todas if c.parecer]
        if julgadas:
            vencedora = max(julgadas, key=lambda c: float(c.parecer.get("nota") or 0))
        else:
            vencedora = max(todas, key=lambda c: (not c.motivos_locais, _nota_local(c.medida)))
    return ResultadoLaco(
        nivel=nv.id, vencedora=vencedora, candidatas=todas, gasto_usd=round(gasto, 6),
        teto_usd=teto_usd, parada=parada, rodadas_feitas=rodada, erros=erros,
        correcoes=correcoes,
    )  # fmt: skip


# ---------------------------------------------------------------- estimativa antes de gerar


def estimar(nv: Nivel, usd_gerar: float, usd_julgar: float, teto_usd: float | None = None,
            usd_brl: float = 5.70) -> dict[str, Any]:  # fmt: skip
    """Custo de UMA imagem final no nível, antes de gerar.

    - mínimo 🧮: a 1ª rodada já passa (todas as candidatas geradas, 1 juiz);
    - pior caso 🧮: todas as rodadas, todas julgadas, limitado ao teto;
    - o teto é a garantia: o laço nunca passa dele.
    Os preços unitários vêm das estimativas dos provedores (📊 quando o catálogo traz o preço
    cobrado medido, como os US$ 0,14 do Nano Banana Pro; 🧮 quando vêm de tabela de tokens).
    """
    teto = float(teto_usd if teto_usd is not None else nv.teto_usd)
    juizes_min = 1 if nv.juiz else 0
    minimo = nv.candidatas * usd_gerar + juizes_min * usd_julgar
    juizes_max = nv.candidatas * nv.rodadas if nv.juiz else 0
    pior = nv.candidatas * nv.rodadas * usd_gerar + juizes_max * usd_julgar
    pior_limitado = min(pior, teto)

    def brl(v: float) -> float:
        return round(v * usd_brl, 2)

    return {
        "nivel": nv.id,
        "nome": nv.nome,
        "descricao": nv.descricao,
        "candidatas_por_rodada": nv.candidatas,
        "rodadas_maximas": nv.rodadas,
        "juiz": nv.juiz,
        "limiar_juiz": nv.limiar_juiz,
        "minimo_usd": round(minimo, 4),
        "minimo_brl": brl(minimo),
        "pior_caso_usd": round(pior_limitado, 4),
        "pior_caso_brl": brl(pior_limitado),
        "teto_usd": round(teto, 4),
        "teto_brl": brl(teto),
        "rotulo": "🧮 conta com o preço unitário de cada chamada; o teto é garantido pelo laço",
    }


# ---------------------------------------------------------------- provedor do motor

_PARAMS_DO_LACO = ("qualidade_imagem", "teto_imagem_usd", "gerador", "juiz_imagem",
                   "candidatas", "rodadas")  # fmt: skip
# Imagens de identidade: o que cada capacidade usa como "fotos do personagem".
_ENTRADAS_IDENTIDADE = ("referencia", "corpo", "personagens", "personagem")


def _paths(valor: Any) -> list[Path]:
    if valor is None:
        return []
    return [p for p in (valor if isinstance(valor, list) else [valor]) if isinstance(p, Path)]


def _resumo_base(cost_basis: dict[str, Any]) -> dict[str, Any]:
    chaves = ("tipo", "custo_medido", "plano", "tabela_de", "estimativa_tabela_usd",
              "pelo_uso_usd", "cobrado_usd", "pedido_runpod", "tamanho", "qualidade", "espera_s",
              "prompt")  # fmt: skip
    resumo = {k: cost_basis[k] for k in chaves if k in cost_basis}
    if isinstance(resumo.get("prompt"), str):
        resumo["prompt"] = resumo["prompt"][:1500]
    return resumo


def _folha(caminhos: list[Path], destino: Path) -> Path | None:
    """Finalistas lado a lado (mesma altura), para o dono comparar no portão."""
    if len(caminhos) < 2:
        return None
    try:
        from fabrica.media import ffmpeg

        args: list[str] = []
        for c in caminhos:
            args += ["-i", str(c)]
        escalas = "".join(f"[{i}:v]scale=-2:1024,setsar=1[v{i}];" for i in range(len(caminhos)))
        juntar = "".join(f"[v{i}]" for i in range(len(caminhos)))
        filtro = f"{escalas}{juntar}hstack=inputs={len(caminhos)}[s]"
        ffmpeg._ffmpeg(*args, "-filter_complex", filtro, "-map", "[s]", "-frames:v", "1",
                       "-q:v", "3", str(destino))  # fmt: skip
        return destino if destino.exists() else None
    except Exception:  # noqa: BLE001 - a folha é conforto, não pode derrubar o resultado
        return None


class QualidadeImagem:
    """Provedor `qualidade-imagem`: o laço dentro do motor.

    Linha do catálogo: `capacidade` = a do gerador; `gerador` = id do catálogo do gerador
    (mesma capacidade); `juiz` = id do catálogo de `judge.vision`; `nivel_padrao`; opcional
    `qualidade_gerador` ({nível: qualidade do gerador, ex. high}) e `teto_usd` ({nível: US$}).
    Parâmetros da etapa: `qualidade_imagem` (ou `qualidade` com um dos níveis),
    `teto_imagem_usd`, `gerador`, `juiz_imagem` (trocam os do catálogo).
    """

    id = "qualidade-imagem"
    metered = True
    externo = True  # os geradores e o juiz mandam as imagens para fora

    # ------------------------------------------------------------ peças

    def _nivel(self, ctx: RunContext) -> Nivel:
        try:
            return nivel_dos_params(ctx.params, str(ctx.entry.get("nivel_padrao") or NIVEL_PADRAO))
        except ValueError as exc:
            raise NotCharged(str(exc)) from None

    def _teto(self, ctx: RunContext, nv: Nivel) -> float:
        valor = ctx.params.get("teto_imagem_usd")
        if valor in (None, ""):
            valor = (ctx.entry.get("teto_usd") or {}).get(nv.id, nv.teto_usd)
        try:
            teto = float(valor)
        except (TypeError, ValueError):
            raise NotCharged(f"teto de gasto da imagem '{valor}' não é um número") from None
        if teto <= 0:
            raise NotCharged("o teto de gasto da imagem precisa ser maior que zero")
        return teto

    def _linha(self, capacidade: str, escolha: Any, o_que: str):
        from fabrica import catalog
        from fabrica.providers import get_provider

        if not escolha:
            raise NotCharged(f"a linha do catálogo do laço não diz qual {o_que} usar")
        try:
            entry = catalog.choose(capacidade, str(escolha))
        except catalog.CatalogError as exc:
            raise NotCharged(str(exc)) from None
        if entry.provider == self.id:
            raise NotCharged(f"o {o_que} do laço não pode ser o próprio laço")
        return entry, get_provider(entry.provider)

    def _gerador(self, ctx: RunContext):
        return self._linha(ctx.capability, ctx.params.get("gerador") or ctx.entry.get("gerador"),
                           "gerador")  # fmt: skip

    def _juiz(self, ctx: RunContext):
        return self._linha(Cap.JUDGE, ctx.params.get("juiz_imagem") or ctx.entry.get("juiz"),
                           "juiz")  # fmt: skip

    def _params_gerador(self, ctx: RunContext, nv: Nivel) -> dict[str, Any]:
        params = {k: v for k, v in ctx.params.items() if k not in _PARAMS_DO_LACO}
        if str(params.get("qualidade") or "").lower() in NIVEIS:
            params.pop("qualidade")
        qualidade = (ctx.entry.get("qualidade_gerador") or {}).get(nv.id)
        if qualidade:
            params["qualidade"] = qualidade
        return params

    def _ctx_gerador(self, ctx: RunContext, nv: Nivel, entry: Any, nota: str, n: int,
                     pasta: str) -> RunContext:  # fmt: skip
        return replace(
            ctx,
            params=self._params_gerador(ctx, nv),
            workdir=ctx.workdir / pasta,
            note=" ".join(p for p in (ctx.note, nota) if p).strip(),
            entry=dict(entry.raw),
            attempt=(max(ctx.attempt, 1) - 1) * 100 + n,
        )

    def _ctx_juiz(self, ctx: RunContext, nv: Nivel, entry: Any, imagem: Path, aviso: str,
                  pasta: str) -> RunContext:  # fmt: skip
        refs = self._referencias(ctx)
        inputs: dict[str, Path | list[Path]] = {"imagens": [imagem]}
        if refs:
            inputs["personagem"] = refs
        original = _paths(ctx.inputs.get("quadro"))
        if original:
            inputs["original"] = original[0]
        extras = [p for nome in ("roupa", "cenario", "objeto", "produto")
                  for p in _paths(ctx.inputs.get(nome))]  # fmt: skip
        if extras:
            inputs["referencias"] = extras
        params: dict[str, Any] = {
            "juiz": "ia",
            "tarefa": "quadro_chave" if original else "imagem_maxima",
            "criterios": criterios(
                tem_personagem=bool(refs), tem_original=bool(original),
                tem_produto=any(_paths(ctx.inputs.get(n)) for n in ("produto", "objeto")),
            ),
            "limiar": nv.limiar_juiz,
            "devolver_motivo": True,
        }
        for nome in ("instrucao", "modo", "roupa", "cenario"):
            if isinstance(ctx.params.get(nome), str) and ctx.params.get(nome):
                params[nome] = ctx.params[nome]
        return RunContext(
            capability=Cap.JUDGE, params=params, inputs=inputs, workdir=ctx.workdir / pasta,
            note=aviso, entry=dict(entry.raw), upstream_evidence=ctx.upstream_evidence,
        )  # fmt: skip

    def _referencias(self, ctx: RunContext) -> list[Path]:
        """Fotos de identidade (mestre, corpo, ficha). Sem personagem: nenhuma."""
        vistos: list[Path] = []
        for nome in _ENTRADAS_IDENTIDADE:
            for p in _paths(ctx.inputs.get(nome)):
                if p not in vistos:
                    vistos.append(p)
        return vistos

    def _espera_rosto(self, ctx: RunContext) -> bool:
        from fabrica import ficha

        conferencia = ctx.params.get("conferencia")
        if conferencia == ficha.CONF_OLHO:
            return False
        return bool(self._referencias(ctx))

    def _exige_luz(self, ctx: RunContext) -> bool:
        from fabrica import ficha

        if ctx.params.get("exigir_luz_uniforme") is not None:
            return bool(ctx.params["exigir_luz_uniforme"])
        return ctx.params.get("conferencia") in (None, ficha.CONF_ROSTO)

    # ------------------------------------------------------------ custo

    def _estimativas(self, ctx: RunContext, nv: Nivel) -> tuple[float, float, dict[str, Any]]:
        g_entry, g_prov = self._gerador(ctx)
        g_ctx = self._ctx_gerador(ctx, nv, g_entry, "", 1, "_estimativa")
        est_g, base_g = g_prov.estimate_cost(g_ctx)  # type: ignore[attr-defined]
        est_j, base_j = 0.0, {}
        if nv.juiz:
            j_entry, j_prov = self._juiz(ctx)
            imagem = self._referencias(ctx)[:1] or _paths(ctx.inputs.get("quadro"))[:1]
            alvo = imagem[0] if imagem else ctx.workdir / "_ainda_nao_existe.png"
            j_ctx = self._ctx_juiz(ctx, nv, j_entry, alvo, AVISO_REGUA, "_estimativa_juiz")
            est_j, base_j = j_prov.estimate_cost(j_ctx)  # type: ignore[attr-defined]
            # O juiz estima o pior caso com as novas tentativas de formato (até 3x o preço).
            # O laço confere o teto com ESSE pior caso: uma nova tentativa de formato nunca
            # leva o gasto para cima do teto. O preço de UMA chamada fica só para exibir.
        return float(est_g), float(est_j), {"gerador": base_g, "juiz": base_j}

    @staticmethod
    def _juiz_uma_chamada(est_j: float, bases: dict[str, Any]) -> float:
        """Preço típico do juiz (uma chamada), só para a conta mostrada ao dono."""
        uma = (bases.get("juiz") or {}).get("usd_uma_chamada")
        if isinstance(uma, int | float) and 0 < uma < est_j:
            return float(uma)
        return est_j

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        from fabrica.config import get_settings

        nv = self._nivel(ctx)
        teto = self._teto(ctx, nv)
        est_g, est_j, bases = self._estimativas(ctx, nv)
        uma = self._juiz_uma_chamada(est_j, bases)
        conta = estimar(nv, est_g, uma, teto, get_settings().usd_brl)
        # A reserva usa o pior caso do juiz (com as novas tentativas de formato), limitado ao
        # teto; a conta mostrada usa o preço típico de uma chamada.
        pior = estimar(nv, est_g, est_j, teto, get_settings().usd_brl)["pior_caso_usd"]
        reserva = min(teto, max(pior, est_g))
        # Quem é o gerador e o juiz: a tabela de custos (fabrica/custos_tabela.py) usa isso para
        # MOSTRAR o custo típico (mediana do que já foi cobrado), sem mexer na reserva acima.
        g_entry, _ = self._gerador(ctx)
        j_entry = self._juiz(ctx)[0] if nv.juiz else None
        return round(reserva, 4), {
            "base": "laço de qualidade: reserva = pior caso do nível, limitado ao teto",
            "estimativa_do_nivel": conta,
            "usd_por_imagem_gerada": est_g,
            "usd_por_juiz": uma,
            "usd_por_juiz_pior_caso": est_j,
            "bases": bases,
            "gerador": {"linha": g_entry.id, "provedor": g_entry.provider,
                        "qualidade": (bases.get("gerador") or {}).get("qualidade")},
            "juiz": ({"linha": j_entry.id, "provedor": j_entry.provider} if j_entry else None),
            "tipico_calculado_usd": conta["minimo_usd"],
        }

    # ------------------------------------------------------------ execução

    def run(self, ctx: RunContext) -> RunResult:
        from fabrica.config import get_settings

        ctx.workdir.mkdir(parents=True, exist_ok=True)
        nv = self._nivel(ctx)
        teto = self._teto(ctx, nv)
        g_entry, g_prov = self._gerador(ctx)
        j_entry, j_prov = self._juiz(ctx) if nv.juiz else (None, None)
        est_g, est_j, _ = self._estimativas(ctx, nv)
        refs = self._referencias(ctx)
        contador = {"n": 0}

        def gerar(nota: str, rodada: int, indice: int) -> Gerado:
            contador["n"] += 1
            sub = self._ctx_gerador(ctx, nv, g_entry, nota, contador["n"], f"r{rodada}c{indice}")
            sub.workdir.mkdir(parents=True, exist_ok=True)
            inicio = time.monotonic()
            res = g_prov.run(sub)
            caminho = res.outputs.get("imagem") or next(iter(res.outputs.values()))
            final = ctx.workdir / f"candidata_r{rodada}c{indice}{Path(caminho).suffix or '.png'}"
            Path(caminho).replace(final)
            return Gerado(
                caminho=final,
                custo_usd=float(res.cost_usd or 0.0),
                evidencia=res.evidence,
                registro={
                    "provedor": g_entry.provider,
                    "linha_do_catalogo": g_entry.id,
                    "modelo": res.model,
                    "versao_do_modelo": res.model_version,
                    "tempo_s": round(time.monotonic() - inicio, 2),
                    "custo_usd": round(float(res.cost_usd or 0.0), 6),
                    "base_do_custo": _resumo_base(res.cost_basis),
                    "evidencia": res.evidence,
                    "correcao_pedida": nota[:1800] if nota else "",
                },
            )

        def medir(caminho: Path) -> dict[str, Any]:
            return medir_local(caminho, refs)

        def julgar(caminho: Path, aviso: str) -> Julgado:
            assert j_entry is not None and j_prov is not None
            sub = self._ctx_juiz(ctx, nv, j_entry, caminho, aviso, f"juiz_{caminho.stem}")
            sub.workdir.mkdir(parents=True, exist_ok=True)
            inicio = time.monotonic()
            res = j_prov.run(sub)
            veredito = res.veredito or {}
            return Julgado(
                aprovado=bool(veredito.get("aprovado")),
                nota=float(veredito.get("nota") or 0.0),
                motivo=str(veredito.get("motivo") or ""),
                parecer=dict(veredito),
                custo_usd=float(res.cost_usd or 0.0),
                registro={
                    "provedor": j_entry.provider,
                    "linha_do_catalogo": j_entry.id,
                    "modelo": res.model,
                    "versao_do_modelo": res.model_version,
                    "tempo_s": round(time.monotonic() - inicio, 2),
                    "custo_usd": round(float(res.cost_usd or 0.0), 6),
                    "base_do_custo": _resumo_base(res.cost_basis),
                    "evidencia": res.evidence,
                },
            )

        resultado = rodar_laco(
            nv=nv, teto_usd=teto, gerar=gerar, medir=medir,
            julgar=julgar if nv.juiz else None, est_gerar_usd=est_g, est_julgar_usd=est_j,
            espera_rosto=self._espera_rosto(ctx), exige_luz=self._exige_luz(ctx),
        )  # fmt: skip
        if resultado.vencedora is None:
            texto = "; ".join(resultado.erros) or "nenhuma candidata foi gerada"
            if resultado.gasto_usd > 0:
                raise ProviderError(
                    f"o laço de qualidade não conseguiu nenhuma imagem: {texto}",
                    custo_parcial_usd=resultado.gasto_usd,
                    base_custo_parcial={"laco": [c.resumo() for c in resultado.candidatas]},
                )
            raise NotCharged(f"o laço de qualidade não conseguiu nenhuma imagem: {texto}")
        return self._resultado(ctx, nv, resultado, g_entry, j_entry, get_settings().usd_brl)

    def _resultado(self, ctx: RunContext, nv: Nivel, r: ResultadoLaco, g_entry: Any,
                   j_entry: Any, usd_brl: float) -> RunResult:  # fmt: skip
        assert r.vencedora is not None
        finalistas = r.finalistas(3)
        outputs: dict[str, Path] = {"imagem": r.vencedora.caminho}
        for i, cand in enumerate(finalistas[1:], start=2):
            outputs[f"finalista_{i}"] = cand.caminho
        folha = _folha([c.caminho for c in finalistas], ctx.workdir / "finalistas_lado_a_lado.jpg")
        if folha is not None:
            outputs["finalistas"] = folha
        resumo_rodadas = [c.resumo() for c in r.candidatas]
        juizes = [c for c in r.candidatas if c.juiz_registro]
        chamadas = [c.registro for c in r.candidatas] + [c.juiz_registro for c in juizes]
        medido = bool(chamadas) and all(
            (ch or {}).get("base_do_custo", {}).get("custo_medido") for ch in chamadas
        )
        evidencias = {c.evidencia for c in r.candidatas} | {
            (c.juiz_registro or {}).get("evidencia") for c in juizes
        }
        evidencia = Evidence.SIMULATED if Evidence.SIMULATED in evidencias else Evidence.GENERATIVE
        if r.atingiu:
            situacao = f"atingiu o nível {nv.nome} ({r.vencedora.situacao})"
        else:
            situacao = (
                f"NÃO atingiu o nível {nv.nome} (parou por: {r.parada}); a melhor candidata vai "
                "para você decidir. Aprove se servir, ou peça correção dizendo o que mudar."
            )
        relatorio = {
            "nivel": nv.id,
            "situacao": situacao,
            "atingiu": r.atingiu,
            "parada": r.parada,
            "rodadas_feitas": r.rodadas_feitas,
            "vencedora": r.vencedora.nome,
            "finalistas": [c.nome for c in finalistas],
            "ordem_da_folha": [c.nome for c in finalistas] if folha else [],
            "gasto_usd": r.gasto_usd,
            "gasto_brl": round(r.gasto_usd * usd_brl, 2),
            "teto_usd": r.teto_usd,
            "erros": r.erros,
            "correcoes": r.correcoes,
            "candidatas": resumo_rodadas,
        }
        caminho_rel = ctx.workdir / "laco_qualidade.json"
        caminho_rel.write_text(json.dumps(relatorio, ensure_ascii=False, indent=1,
                                          default=str), encoding="utf-8")  # fmt: skip
        outputs["relatorio"] = caminho_rel
        cost_basis: dict[str, Any] = {
            "plano": "laço de qualidade (soma das chamadas pagas de dentro)",
            "tipo": (
                "soma das chamadas de dentro, cada uma medida pelo serviço"
                if medido
                else "soma das chamadas de dentro (alguma estimada pela tabela)"
            ),
            "custo_medido": medido,
            "gerador": g_entry.id,
            "juiz": j_entry.id if j_entry is not None else None,
            "chamadas": len(chamadas),
            "laco": {k: v for k, v in relatorio.items() if k != "candidatas"},
            "rodadas": resumo_rodadas,
        }
        return RunResult(
            outputs=outputs,
            evidence=evidencia,
            model=f"laço {nv.nome}: {r.vencedora.registro.get('modelo') or g_entry.id}",
            model_version=f"qualidade-imagem · {nv.id} · gerador {g_entry.id}"
            + (f" · juiz {j_entry.id}" if j_entry is not None else ""),
            cost_usd=round(r.gasto_usd, 4),
            cost_basis=cost_basis,
        )


# ---------------------------------------------------------------- conjunto da ficha (grátis)

# 💭 Folga do conjunto: uma pose de frente/3/4 cuja semelhança média com as outras fica mais de
# 0,15 abaixo da mediana do conjunto "destoa", mesmo acima do limiar absoluto. A calibrar.
FOLGA_CONJUNTO = 0.15


def _cosseno(comp: Any, a: Any, b: Any) -> float:
    """Cosseno do SFace entre duas assinaturas (o dublê dos testes traz `semelhanca`)."""
    if hasattr(comp, "semelhanca"):
        return float(comp.semelhanca(a, b))
    import cv2

    return float(comp._reconhecedor.match(a, b, cv2.FaceRecognizerSF_FR_COSINE))


def coerencia_do_conjunto(
    imagens: dict[str, Path],
    *,
    conferencias: dict[str, str] | None = None,
    comparador: Any = None,
    limiar: float = 0.363,
    limiar_angulo: float = 0.30,
    folga: float = FOLGA_CONJUNTO,
    ancora: str = "mestre",
) -> dict[str, Any]:
    """Todas contra todas: o conjunto é o mesmo rosto? Qual imagem destoa?

    `imagens`: papel → arquivo (inclui a âncora, o rosto-mestre, que nunca é rejeitada).
    Perfil, de cima e de baixo usam `limiar_angulo` e não entram na regra da mediana (o SFace
    dá nota mais baixa de lado). Imagem sem rosto medível fica em `nao_medidas`, nunca destoa.
    """
    from fabrica.media import rosto as rosto_mod

    comp = comparador or rosto_mod.comparador()
    conferencias = conferencias or {}
    vetores: dict[str, Any] = {}
    nao_medidas: dict[str, str] = {}
    for papel, caminho in imagens.items():
        vetor, motivo, _ = comp.assinatura(rosto_mod._ler_imagem(caminho))
        if vetor is None:
            nao_medidas[papel] = motivo
        else:
            vetores[papel] = vetor
    papeis = list(vetores)
    pares: list[dict[str, Any]] = []
    notas: dict[str, list[float]] = {p: [] for p in papeis}
    for i, a in enumerate(papeis):
        for b in papeis[i + 1 :]:
            nota = _cosseno(comp, vetores[a], vetores[b])
            pares.append({"a": a, "b": b, "nota": round(nota, 4)})
            notas[a].append(nota)
            notas[b].append(nota)
    medias = {p: round(sum(v) / len(v), 4) for p, v in notas.items() if v}
    frente = sorted(m for p, m in medias.items() if conferencias.get(p) != "angulo")
    mediana = frente[len(frente) // 2] if frente else None
    destoam: list[dict[str, Any]] = []
    for papel, media in medias.items():
        if papel == ancora:
            continue
        de_lado = conferencias.get(papel) == "angulo"
        minimo = limiar_angulo if de_lado else limiar
        motivo = ""
        if media < minimo:
            motivo = f"semelhança média {media:.2f} com o conjunto, abaixo do mínimo {minimo:.2f}"
        elif not de_lado and mediana is not None and len(frente) >= 3 and media < mediana - folga:
            motivo = (
                f"semelhança média {media:.2f}, bem abaixo do resto do conjunto (mediana "
                f"{mediana:.2f})"
            )
        if motivo:
            destoam.append({"papel": papel, "media": media, "motivo": motivo})
    return {
        "medidas": len(papeis),
        "medias": medias,
        "mediana": mediana,
        "pares": pares,
        "destoam": destoam,
        "nao_medidas": nao_medidas,
        "limiar": limiar,
        "limiar_angulo": limiar_angulo,
        "folga": folga,
        "calibrado": False,
    }


class ConjuntoRostoLocal:
    """Provedor `conjunto-rosto-local` (`image.set_identity`): grátis, nesta máquina.

    Entradas: `mestre` e `imagens` (na ordem de `params.papeis`). Imagem que destoa faz a etapa
    falhar com o que fazer (refazer aquela pose); assim nenhuma ficha "aprovada" leva um rosto
    diferente. Com imagens simuladas não mede nada (diz isso e sai como simulado).
    """

    id = "conjunto-rosto-local"
    metered = False
    externo = False

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.SET_IDENTITY:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        ctx.workdir.mkdir(parents=True, exist_ok=True)
        papeis = [str(p) for p in ctx.params.get("papeis") or []]
        imagens = _paths(ctx.inputs.get("imagens"))
        if len(papeis) != len(imagens):
            raise ProviderError("a conferência do conjunto recebeu papéis e imagens desencontrados")
        conjunto = {"mestre": ctx.one("mestre"), **dict(zip(papeis, imagens, strict=True))}
        conferencias = dict(ctx.params.get("conferencias") or {})
        if ctx.upstream_evidence == Evidence.SIMULATED:
            relatorio: dict[str, Any] = {
                "medidas": 0, "destoam": [], "simulado": True,
                "motivo": "imagens simuladas: o conjunto não foi medido",
            }  # fmt: skip
            evidencia = Evidence.SIMULATED
        else:
            relatorio = coerencia_do_conjunto(
                conjunto, conferencias=conferencias,
                limiar=float(ctx.params.get("limiar") or 0.363),
                limiar_angulo=float(ctx.params.get("limiar_angulo") or 0.30),
            )  # fmt: skip
            evidencia = Evidence.GENERATIVE  # modelo de IA local (como o conferente de rosto)
        caminho = ctx.workdir / "conjunto.json"
        caminho.write_text(json.dumps(relatorio, ensure_ascii=False, indent=1), encoding="utf-8")
        if relatorio["destoam"]:
            lista = "; ".join(f"{d['papel']}: {d['motivo']}" for d in relatorio["destoam"])
            raise ProviderError(
                f"a ficha não ficou com o mesmo rosto em todas as imagens. Destoa(m): {lista}. "
                "Refaça essa(s) pose(s) (botão refazer na etapa '<pose>/gerar') e a conferência "
                "do conjunto roda de novo sozinha."
            )
        return RunResult(
            outputs={"relatorio": caminho},
            evidence=evidencia,
            model="YuNet + SFace (OpenCV Zoo), todas contra todas",
            model_version="conjunto-rosto-local",
            cost_basis={"tipo": "cpu-local", "conjunto": relatorio},
        )


def resumo_publico(r: ResultadoLaco) -> dict[str, Any]:
    """Para a bancada e o painel: o laço sem os objetos internos."""
    return {"nivel": r.nivel, "parada": r.parada, "gasto_usd": r.gasto_usd,
            "atingiu": r.atingiu, "vencedora": r.vencedora.nome if r.vencedora else None,
            "candidatas": [c.resumo() for c in r.candidatas]}  # fmt: skip

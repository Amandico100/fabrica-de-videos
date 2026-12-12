# ruff: noqa: E501  (chamadas e textos ao fundador ficam numa linha só; fmt: skip nos blocos)
"""Níveis de qualidade da `modelar` na placa e a estimativa de custo antes de gerar.

Cada número leva a marca de onde veio (regra do projeto):
    📊 medido      — saiu de uma prova paga (pasta e arquivo citados em `fonte`)
    🧮 calculado   — conta feita sobre números medidos (ex.: medido × preço da hora)
    💭 estimado    — palpite que ainda não foi medido

Medidas usadas (docs/pesquisa/R15, seções 9 a 11; dados/insumos/prova19 e prova21):
- RTX 5090 SECURE do RunPod, US$ 1,39/h; 480×832, 4 passos, 121 quadros a 24 qps (5 s):
  166 s sem acelerador (quente), 152 s com SageAttention na 1ª rodada, 138 s com SageAttention quente.
- A40 SECURE, US$ 0,59/h: 420 s pelos mesmos 5 s (prova 21). RTX A6000: 386 s (rodada 3).
- Tempo fixo da sessão na 5090 (criar, subir, teste de saúde, instalar, ComfyUI): 4,35 min (prova 19).
- Voz (Seed-VC v1): 78 s de placa para 35 s de fala (prova 19).
- 16 qps custa 1/1,9 do tempo de 24 qps (R15, item 5 do ESTADO).
- Mais passos não melhora (6 e 10 passos = 4 passos): o "máximo" NÃO usa mais passos.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

MEDIDO, CALCULADO, ESTIMADO = "📊 medido", "🧮 calculado", "💭 estimado"

PASSOS = 4  # medido: 6 e 10 passos não melhoram (R15)
LARGURA, ALTURA = 480, 832  # retrato; paisagem inverte


@dataclass(frozen=True)
class Nivel:
    id: str
    nome: str
    qps: int  # quadros por segundo da geração (24 = boca fiel, medido)
    voz: bool  # troca a voz pela do personagem (Seed-VC)
    tentativas: int  # gerações por tomada; com mais de uma, o medidor escolhe a melhor
    ampliar: bool  # ampliação na CPU local (lanczos + nitidez; sem IA)
    acabamento: bool  # acabamento de som ligado por padrão (volume das redes)
    descricao: str = ""


NIVEIS: dict[str, Nivel] = {
    "rascunho": Nivel(
        "rascunho", "Rascunho", qps=16, voz=False, tentativas=1, ampliar=False, acabamento=False,
        descricao="16 quadros por segundo, sem troca de voz, sem ampliação: para ver se vale. "
        "A boca fica menos fiel (medido) e o vídeo sai sem som (o som gravado do original nunca "
        "vai para o vídeo final).",
    ),
    "padrao": Nivel(
        "padrao", "Padrão", qps=24, voz=True, tentativas=1, ampliar=False, acabamento=True,
        descricao="24 quadros por segundo (boca fiel, medido), voz do personagem e acabamento.",
    ),
    "maximo": Nivel(
        "maximo", "Máximo", qps=24, voz=True, tentativas=2, ampliar=True, acabamento=True,
        descricao="Padrão + duas gerações por tomada, a melhor escolhida pelo medidor, e "
        "ampliação. Mais passos não melhora (medido); por isso o máximo gera de novo em vez de "
        "gerar mais devagar.",
    ),
}
NIVEL_PADRAO = "padrao"


def nivel(nome: str | None) -> Nivel:
    chave = str(nome or NIVEL_PADRAO).strip().lower()
    if chave not in NIVEIS:
        raise ValueError(
            f"nível de qualidade '{nome}' não existe: use rascunho, padrao ou maximo"
        )
    return NIVEIS[chave]


@dataclass(frozen=True)
class Medida:
    valor: float
    marca: str
    fonte: str


# Segundos de placa por segundo de vídeo, a 24 qps, 480×832, 4 passos, SEM SageAttention.
VELOCIDADE_24QPS: dict[str, Medida] = {
    "NVIDIA GeForce RTX 5090": Medida(166 / 5, MEDIDO, "prova 19: 166 s por 5 s (quente, sem acelerador)"),
    "NVIDIA RTX A6000": Medida(386 / 5, MEDIDO, "rodada 3: 386 s por 5 s"),
    "NVIDIA A40": Medida(420 / 5, MEDIDO, "prova 21: 420 s por 5 s"),
}  # fmt: skip
FATOR_SAGE = Medida(138 / 166, MEDIDO, "prova 19: 138 s com SageAttention quente contra 166 s")
FATOR_16QPS = Medida(1 / 1.9, CALCULADO, "R15: 24 qps custa 1,9 vez o tempo de 16 qps")
FIXO_MIN = Medida(4.35, MEDIDO, "prova 19 (5090 SECURE): criar, subir, saúde, instalar, ComfyUI")
VOZ_S_POR_S = Medida(78 / 35, MEDIDO, "prova 19: 78 s de placa para 35 s de fala")
BAIXAR_MIN_POR_TOMADA = Medida(0.4, ESTIMADO, "envio e download pelo exec do RunPod")
PRIMEIRA_GERACAO_EXTRA_S = Medida(12.0, MEDIDO, "prova 19: 178 s frio contra 166 s quente")
PRECO_REFERENCIA_H = Medida(1.39, MEDIDO, "RunPod SECURE, RTX 5090, preço visto em 2026-12-10")
PLACA_REFERENCIA = "NVIDIA GeForce RTX 5090"
# Camadas (fundo com vida), R15 seção 9.2 e item 6 do ESTADO:
FUNDO_MIN = Medida(318 / 60, MEDIDO, "prova 19 (A40): placa de fundo de 5 s, Wan 2.2 I2V 720×1280")
FUNDO_BAIXAR_MIN = Medida(3.0, ESTIMADO, "baixar o Wan 2.2 I2V (2 × 14 GB) em paralelo à geração")
RECORTE_S_POR_S = Medida(1.39 / 5.70 / 0.59 * 3600 / 60, CALCULADO,
                         "R15: SAM 3.1 + BiRefNet 1024 = R$ 1,39/min a US$ 0,59/h (A40)")
COMPOR_S_POR_S = Medida(148 / 5, MEDIDO, "prova 19: 148 s de CPU local por 5 s (custo ≈ 0, só tempo)")
# A partir de quantos minutos de geração vale compilar o SageAttention (~7 min em segundo plano,
# medido na prova 19) e reiniciar o ComfyUI com ele.
SAGE_VALE_A_PARTIR_MIN = 12.0


def quadros_para(duracao_s: float, qps: int) -> int:
    """Quadros pedidos ao modelo: 4k+1 (exigência do Wan), cobrindo a duração toda."""
    n = max(1, math.ceil(round(duracao_s * qps, 3)))
    return 4 * math.ceil((n - 1) / 4) + 1


def segundos_de_geracao(duracao_s: float, qps: int, placa: str = PLACA_REFERENCIA,
                        sage: bool = False) -> float:  # fmt: skip
    vel = VELOCIDADE_24QPS.get(placa, VELOCIDADE_24QPS[PLACA_REFERENCIA]).valor
    if qps != 24:
        vel *= FATOR_16QPS.valor if qps <= 16 else qps / 24
    if sage:
        vel *= FATOR_SAGE.valor
    # o modelo gera os quadros 4k+1 (um pouco mais que a duração)
    return vel * quadros_para(duracao_s, qps) / qps


@dataclass
class Estimativa:
    nivel: str
    segundos_video: float
    tomadas: int
    placa: str
    usd_por_hora: float
    itens: list[dict[str, Any]] = field(default_factory=list)
    minutos_placa: float = 0.0
    usd: float = 0.0
    teto_usd: float = 0.0
    usd_brl: float = 5.70

    @property
    def brl(self) -> float:
        return round(self.usd * self.usd_brl, 2)

    @property
    def brl_por_minuto(self) -> float | None:
        if self.segundos_video <= 0:
            return None
        return round(self.brl / (self.segundos_video / 60), 2)

    def como_dict(self) -> dict[str, Any]:
        return {
            "nivel": self.nivel,
            "segundos_video": round(self.segundos_video, 2),
            "tomadas": self.tomadas,
            "placa": self.placa,
            "usd_por_hora": self.usd_por_hora,
            "minutos_placa": round(self.minutos_placa, 2),
            "previsto_usd": round(self.usd, 4),
            "previsto_brl": self.brl,
            "brl_por_minuto": self.brl_por_minuto,
            "teto_usd": round(self.teto_usd, 2),
            "marca": CALCULADO,
            "como_ler": (
                f"{CALCULADO} = minutos de placa previstos × US$ {self.usd_por_hora:.2f}/h. "
                "Cada parcela diz se o tempo foi medido (📊) ou é palpite (💭). Só a placa: a "
                "imagem-base de cada tomada é cobrada à parte, uma vez."
            ),
            "itens": self.itens,
        }

    def texto(self) -> str:
        """Uma linha para o dono, em reais por minuto (vírgula decimal)."""
        def br(v: float) -> str:
            return f"{v:.2f}".replace(".", ",")

        por_min = self.brl_por_minuto
        por_min_txt = f"R$ {br(por_min)} por minuto de vídeo" if por_min is not None else "-"
        return (
            f"{NIVEIS[self.nivel].nome}: {CALCULADO} cerca de R$ {br(self.brl)} de placa para "
            f"{self.segundos_video:.0f} s de vídeo ({por_min_txt}; {self.minutos_placa:.0f} min "
            f"de {self.placa.replace('NVIDIA ', '')} a US$ {br(self.usd_por_hora)}/h). Teto da "
            f"sessão: US$ {br(self.teto_usd)}; a placa é apagada antes de passar dele."
        )


def teto_sugerido(previsto_usd: float) -> float:
    """Teto da sessão quando ninguém pediu outro: 1,5 × o previsto + US$ 0,10, para cima."""
    return math.ceil((previsto_usd * 1.5 + 0.10) * 100) / 100


def estimar(
    duracoes_s: list[float],
    qualidade: str | None = None,
    *,
    placa: str = PLACA_REFERENCIA,
    usd_por_hora: float | None = None,
    usd_brl: float = 5.70,
    teto_usd: float | None = None,
    voz: bool | None = None,
    camadas: bool = False,
    fundo_pronto: bool = False,
) -> Estimativa:
    """Custo previsto da sessão de placa para estas tomadas, ANTES de gerar."""
    niv = nivel(qualidade)
    preco = float(usd_por_hora if usd_por_hora is not None else PRECO_REFERENCIA_H.valor)
    com_voz = niv.voz if voz is None else voz
    total_video = float(sum(duracoes_s))
    geracao_s = sum(segundos_de_geracao(d, niv.qps, placa) for d in duracoes_s) * niv.tentativas
    sage = geracao_s / 60 >= SAGE_VALE_A_PARTIR_MIN
    if sage:
        geracao_s *= FATOR_SAGE.valor
    geracao_s += PRIMEIRA_GERACAO_EXTRA_S.valor
    itens: list[dict[str, Any]] = [
        {"o_que": "ligar, testar e instalar a placa", "minutos": FIXO_MIN.valor,
         "marca": FIXO_MIN.marca, "fonte": FIXO_MIN.fonte},
        {"o_que": f"gerar {len(duracoes_s)} tomada(s) a {niv.qps} qps"
         + (f", {niv.tentativas} tentativas cada" if niv.tentativas > 1 else "")
         + (" (com SageAttention)" if sage else ""),
         "minutos": round(geracao_s / 60, 2), "marca": CALCULADO,
         "fonte": VELOCIDADE_24QPS.get(placa, VELOCIDADE_24QPS[PLACA_REFERENCIA]).fonte},
        {"o_que": "baixar cada saída", "minutos": BAIXAR_MIN_POR_TOMADA.valor * len(duracoes_s),
         "marca": BAIXAR_MIN_POR_TOMADA.marca, "fonte": BAIXAR_MIN_POR_TOMADA.fonte},
    ]  # fmt: skip
    if com_voz:
        itens.append({"o_que": "trocar a voz (Seed-VC)",
                      "minutos": round(VOZ_S_POR_S.valor * total_video / 60, 2),
                      "marca": CALCULADO, "fonte": VOZ_S_POR_S.fonte})  # fmt: skip
    if camadas:
        if not fundo_pronto:
            itens.append({"o_que": "placa de fundo com vida (uma vez por cenário; depois fica guardada)",
                          "minutos": round(FUNDO_MIN.valor + FUNDO_BAIXAR_MIN.valor, 2),
                          "marca": MEDIDO, "fonte": FUNDO_MIN.fonte + "; " + FUNDO_BAIXAR_MIN.fonte})  # fmt: skip
        itens.append({"o_que": "recortar o personagem (SAM 3.1 + BiRefNet)",
                      "minutos": round(RECORTE_S_POR_S.valor * total_video / 60, 2),
                      "marca": CALCULADO, "fonte": RECORTE_S_POR_S.fonte})  # fmt: skip
    minutos = sum(i["minutos"] for i in itens)
    usd = minutos / 60 * preco
    est = Estimativa(
        nivel=niv.id, segundos_video=total_video, tomadas=len(duracoes_s), placa=placa,
        usd_por_hora=preco, itens=itens, minutos_placa=minutos, usd=usd, usd_brl=usd_brl,
    )  # fmt: skip
    est.teto_usd = float(teto_usd) if teto_usd else teto_sugerido(usd)
    if camadas:
        est.itens.append({"o_que": "compor as camadas nesta máquina (CPU, grátis; só tempo)",
                          "minutos": 0.0, "minutos_cpu_local": round(COMPOR_S_POR_S.valor * total_video / 60, 1),
                          "marca": MEDIDO, "fonte": COMPOR_S_POR_S.fonte})  # fmt: skip
    return est


def todos_os_niveis(duracoes_s: list[float], **kw: Any) -> dict[str, dict[str, Any]]:
    """Os três níveis lado a lado (para a tela mostrar antes de gerar)."""
    return {n: estimar(duracoes_s, n, **kw).como_dict() for n in NIVEIS}


# ---------------------------------------------------------------- imagem-base (laço de qualidade)

USD_NANOBANANA = Medida(0.14, MEDIDO, "R12: Nano Banana Pro Edit no RunPod, output.cost = 0,14")
USD_JUIZ_QUADRO = Medida(0.03, CALCULADO, "ESTADO onda 4: juiz do quadro ~US$ 0,03 (uso × tabela)")
BRL_IMAGEM_MAXIMA = Medida(1.63, MEDIDO, "prova real do laço máximo: R$ 1,63 por imagem final (gerador médio)")


def imagem_base(tomadas: int, nivel_video: str | None, *, usd_brl: float = 5.70,
                qualidade_imagem: str | None = None) -> dict[str, Any]:  # fmt: skip
    """Custo das imagens-base (uma por tomada, paga uma vez) no laço de qualidade, antes de gerar.

    Usa `fabrica.qualidade_imagem.estimar` (mínimo e pior caso por imagem final, limitado ao
    teto do nível) com o preço medido do Nano Banana Pro e o juiz calculado.
    """
    from fabrica import qualidade_imagem as qi

    nome = qualidade_imagem or ("rascunho" if str(nivel_video or "") == "rascunho" else "maximo")
    conta = qi.estimar(qi.nivel(nome), USD_NANOBANANA.valor, USD_JUIZ_QUADRO.valor, None, usd_brl)
    return {
        "nivel_imagem": nome,
        "tomadas": tomadas,
        "por_imagem": conta,
        "minimo_brl": round(conta["minimo_brl"] * tomadas, 2),
        "pior_caso_brl": round(conta["pior_caso_brl"] * tomadas, 2),
        "medido_na_prova_brl_por_imagem": BRL_IMAGEM_MAXIMA.valor if nome == "maximo" else None,
        "marca": CALCULADO,
        "fonte": f"{USD_NANOBANANA.fonte}; {USD_JUIZ_QUADRO.fonte}; {BRL_IMAGEM_MAXIMA.fonte}",
    }

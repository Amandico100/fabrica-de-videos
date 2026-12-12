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

# Resolução da geração na placa (parâmetro `resolucao_placa` do trabalho). 480 é a provada
# (provas 18 a 21); 720 serve para letras pequenas (rótulo de produto) que embaralham a 480.
RESOLUCAO_PADRAO = "480"
TAMANHOS_PLACA: dict[int, tuple[int, int]] = {480: (480, 832), 720: (720, 1280)}  # retrato


def lado_curto_da_placa(valor: Any = None) -> int:
    """`resolucao_placa` do pedido → lado curto (480 ou 720). Vazio = 480 (o de sempre)."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        valor = RESOLUCAO_PADRAO
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    chave = str(valor).strip().lower().removesuffix("p")
    if not chave.isdigit() or int(chave) not in TAMANHOS_PLACA:
        raise ValueError(
            f"resolução da placa '{valor}' não existe: use 480 (padrão, 480×832) ou 720 "
            "(720×1280, para letras pequenas como o rótulo do produto; gera mais devagar)"
        )
    return int(chave)


def tamanho_da_placa(lado_curto: int = LARGURA, retrato: bool = True) -> tuple[int, int]:
    """(largura, altura) da geração: retrato 480×832 / 720×1280; paisagem inverte."""
    w, h = TAMANHOS_PLACA[lado_curto_da_placa(lado_curto)]
    return (w, h) if retrato else (h, w)


def texto_da_resolucao(lado_curto: int = LARGURA) -> str:
    w, h = tamanho_da_placa(lado_curto)
    return f"{w}×{h}"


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
VOZ_S_POR_S = Medida(78.3 / 30, MEDIDO, "prova 22 (A40): Seed-VC 44 kHz, tom automático, 50 passos: 78 s de placa para 30 s de fala na 1ª chamada (baixa o modelo); 28 a 34 s nas seguintes")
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
# 720×1280, medido na primeira prova real (12/12/2026, A40, UGC de skincare, tomadas de 2,2 a 3 s):
# 170 s de placa por segundo de vídeo, contra 64,5 s a 480×832 nas mesmas tomadas (2,64 vezes).
# Pico de memória 36,3 GB: NÃO cabe na RTX 5090 (32 GB); a sessão 720 só usa placas de 48 GB.
# Tomada de 3,8 s (93 quadros) levou 440 s por segundo: sem folga de memória fica 2,6 vezes pior.
FATOR_720 = Medida(2.64, MEDIDO,
                   "prova de 12/12/2026 (A40): 170 s de placa por segundo de vídeo a 720×1280 contra "
                   "64,5 s a 480×832, em tomadas de até 3 s")  # fmt: skip
# Em 720, acima deste tamanho de tomada a geração fica muito mais lenta (medido uma vez).
TOMADA_LONGA_720_S = 3.2
FATOR_TOMADA_LONGA_720 = Medida(2.6, MEDIDO,
                                "prova de 12/12/2026 (A40): tomada de 3,8 s a 720×1280 levou 440 s "
                                "por segundo de vídeo, contra 170 s nas de até 3 s")  # fmt: skip


def fator_da_resolucao(lado_curto: int = LARGURA) -> Medida | None:
    """Quanto a geração demora a mais que a 480 medida (None em 480: é o medido)."""
    return FATOR_720 if lado_curto_da_placa(lado_curto) == 720 else None


def quadros_para(duracao_s: float, qps: int) -> int:
    """Quadros pedidos ao modelo: 4k+1 (exigência do Wan), cobrindo a duração toda."""
    n = max(1, math.ceil(round(duracao_s * qps, 3)))
    return 4 * math.ceil((n - 1) / 4) + 1


def segundos_de_geracao(duracao_s: float, qps: int, placa: str = PLACA_REFERENCIA,
                        sage: bool = False, lado_curto: int = LARGURA) -> float:  # fmt: skip
    vel = VELOCIDADE_24QPS.get(placa, VELOCIDADE_24QPS[PLACA_REFERENCIA]).valor
    if qps != 24:
        vel *= FATOR_16QPS.valor if qps <= 16 else qps / 24
    if sage:
        vel *= FATOR_SAGE.valor
    if (fator := fator_da_resolucao(lado_curto)) is not None:
        vel *= fator.valor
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
    resolucao: str = "480×832"  # tamanho da geração na placa (retrato)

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
            "resolucao_placa": self.resolucao,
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
        marca = CALCULADO  # 480 e 720 têm tempo medido em placa (720: prova de 12/12/2026)
        return (
            f"{NIVEIS[self.nivel].nome}, gerado em {self.resolucao}: {marca} cerca de R$ "
            f"{br(self.brl)} de placa para "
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
    lado_curto: int = LARGURA,
) -> Estimativa:
    """Custo previsto da sessão de placa para estas tomadas, ANTES de gerar.

    `lado_curto`: 480 (medido) ou 720 (o tempo de geração × a proporção de pixels, 💭 estimado).
    """
    niv = nivel(qualidade)
    lado = lado_curto_da_placa(lado_curto)
    fator = fator_da_resolucao(lado)
    resolucao = texto_da_resolucao(lado)
    preco = float(usd_por_hora if usd_por_hora is not None else PRECO_REFERENCIA_H.valor)
    com_voz = niv.voz if voz is None else voz
    total_video = float(sum(duracoes_s))
    longas = [d for d in duracoes_s if d > TOMADA_LONGA_720_S] if fator is not None else []
    geracao_s = sum(segundos_de_geracao(d, niv.qps, placa, lado_curto=lado)
                    * (FATOR_TOMADA_LONGA_720.valor if d in longas else 1.0)
                    for d in duracoes_s) * niv.tentativas  # fmt: skip
    sage = geracao_s / 60 >= SAGE_VALE_A_PARTIR_MIN
    if sage:
        geracao_s *= FATOR_SAGE.valor
    geracao_s += PRIMEIRA_GERACAO_EXTRA_S.valor
    itens: list[dict[str, Any]] = [
        {"o_que": "ligar, testar e instalar a placa", "minutos": FIXO_MIN.valor,
         "marca": FIXO_MIN.marca, "fonte": FIXO_MIN.fonte},
        {"o_que": f"gerar {len(duracoes_s)} tomada(s) a {niv.qps} qps em {resolucao}"
         + (f", {niv.tentativas} tentativas cada" if niv.tentativas > 1 else "")
         + (" (com SageAttention)" if sage else ""),
         "minutos": round(geracao_s / 60, 2), "marca": CALCULADO if fator is None else fator.marca,
         "fonte": VELOCIDADE_24QPS.get(placa, VELOCIDADE_24QPS[PLACA_REFERENCIA]).fonte
         + ("" if fator is None else f"; × {fator.fonte}")},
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
        resolucao=resolucao,
    )  # fmt: skip
    est.teto_usd = float(teto_usd) if teto_usd else teto_sugerido(usd)
    if fator is not None:
        aviso = (f"aviso: {resolucao} precisa de placa de 48 GB (medido: pico de 36 GB) e gera "
                 "cerca de 2,6 vezes mais devagar que 480×832")
        if longas:
            aviso += (f"; {len(longas)} tomada(s) com mais de {TOMADA_LONGA_720_S:.1f} s ficam ainda "
                      "mais lentas (medido: 2,6 vezes): se der, corte a tomada ou use 480 nela")
        est.itens.append({"o_que": aviso, "minutos": 0.0, "marca": fator.marca, "fonte": fator.fonte})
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


# ---------------------------------------------------------------- fala nova e apresentador (InfiniteTalk)
#
# Prova 23 (P4, 11/12/2026, A40 SECURE a US$ 0,59/h; dados/insumos/prova23/): InfiniteTalk sobre o
# Wan 2.1 I2V 14B 480p fp8 + lightx2v, pelo ComfyUI-WanVideoWrapper (commit fixo), 125 quadros a 25 qps.
# - vídeo→vídeo (fala nova): 4 passos começando no 2, força do áudio 1,5 → boca 6,91 ± 0,11 (meta 5,98),
#   identidade 0,846 (entrada 0,858); começando no 1 NÃO passa (5,58). Refaz também mãos e cabeça.
# - imagem→vídeo (apresentador do zero): 6 passos do começo, força do áudio 1,0 → boca 8,56 ± 0,04,
#   identidade 0,891.
# Só 5 s foram provados: acima disso o motor divide em trechos e emenda (não provado em placa real).

FALA_QPS = 25  # o InfiniteTalk trabalha a 25 qps (o áudio manda no tempo)
FALA_LARGURA, FALA_ALTURA = 480, 832  # retrato; paisagem inverte
V2V_PASSOS, V2V_INICIO, V2V_FORCA_AUDIO = 4, 2, 1.5  # 📊 prova 23 (o exemplo oficial do wrapper)
I2V_FORCA_AUDIO = 1.0
FALA_SEMENTE = 2  # a da prova 23
PLACA_FALA = "NVIDIA A40"
# Placas de 48 GB (o InfiniteTalk foi provado na A40 de 46 GB; a 5090 de 32 GB não foi provada).
PLACAS_FALA = ("NVIDIA A40", "NVIDIA RTX A6000", "NVIDIA L40S", "NVIDIA L40",
               "NVIDIA RTX 6000 Ada Generation")  # fmt: skip
PRECO_FALA_H = Medida(0.59, MEDIDO, "RunPod SECURE, A40, preço visto na prova 23 (11/12/2026)")
V2V_S_POR_S = Medida(150.5 / 5, MEDIDO, "prova 23 (A40): 150 s de placa por 5 s, vídeo→vídeo 4 passos começando no 2")
I2V_S_POR_S = Medida(295.3 / 5, MEDIDO, "prova 23 (A40): 295 s de placa por 5 s, imagem→vídeo 6 passos")
FIXO_FALA_MIN = Medida(2.75, MEDIDO, "prova 23 (A40): criar, subir, saúde, enviar, instalar e subir o ComfyUI em 2,7 min")
FALA_NO_MODELAR_EXTRA_MIN = Medida(1.5, ESTIMADO, "reiniciar o ComfyUI com o InfiniteTalk e carregar os pesos (a instalação corre junto com as gerações)")
FALA_PROVADA_ATE_S = 5.0  # 📊 a prova 23 cobriu 5 s (125 quadros, duas janelas de 81 quadros)
TRECHO_FALA_MAX_S = Medida(20.0, ESTIMADO, "trecho máximo por geração: acima de 5 s não foi provado em placa real")


@dataclass(frozen=True)
class NivelFala:
    id: str
    nome: str
    passos_i2v: int  # o vídeo→vídeo usa sempre 4 passos começando no 2 (provado)
    tentativas: int  # gerações (sementes) por trecho; com mais de uma, o medidor de boca escolhe
    ampliar: bool  # nitidez na ampliação (CPU, sem IA)
    descricao: str = ""


NIVEIS_FALA: dict[str, NivelFala] = {
    "rascunho": NivelFala(
        "rascunho", "Rascunho", passos_i2v=4, tentativas=1, ampliar=False,
        descricao="Uma geração; no apresentador, 4 passos em vez de 6 (💭 não medido: a boca pode "
        "sair menos fiel). Para ver se vale.",
    ),
    "padrao": NivelFala(
        "padrao", "Padrão", passos_i2v=6, tentativas=1, ampliar=False,
        descricao="Os valores que passaram na prova 23 (boca 8,56 no apresentador; 6,91 na fala nova).",
    ),
    "maximo": NivelFala(
        "maximo", "Máximo", passos_i2v=6, tentativas=2, ampliar=True,
        descricao="Padrão + duas gerações com sementes diferentes, a melhor boca escolhida pelo "
        "medidor, e ampliação com nitidez.",
    ),
}  # fmt: skip


def nivel_fala(nome: str | None) -> NivelFala:
    chave = str(nome or NIVEL_PADRAO).strip().lower()
    if chave not in NIVEIS_FALA:
        raise ValueError(f"nível de qualidade '{nome}' não existe: use rascunho, padrao ou maximo")
    return NIVEIS_FALA[chave]


def trechos_da_fala(duracao_s: float, trecho_max_s: float | None = None) -> int:
    limite = float(trecho_max_s or TRECHO_FALA_MAX_S.valor)
    return max(1, math.ceil(round(duracao_s / limite, 6)))


def segundos_de_fala(duracao_s: float, modo: str, nivel_id: str | None = None) -> float:
    """Segundos de placa (A40) para UMA geração de `duracao_s` de fala."""
    if modo == "v2v":
        return V2V_S_POR_S.valor * duracao_s
    passos = nivel_fala(nivel_id).passos_i2v
    return I2V_S_POR_S.valor * duracao_s * passos / 6


def _itens_fala(duracao_s: float, modo: str, niv: NivelFala) -> list[dict[str, Any]]:
    trechos = trechos_da_fala(duracao_s)
    gen_min = segundos_de_fala(duracao_s, modo, niv.id) * niv.tentativas / 60
    medida = V2V_S_POR_S if modo == "v2v" else I2V_S_POR_S
    o_que = ("fala nova: dublar o vídeo com o áudio novo (InfiniteTalk vídeo→vídeo)" if modo == "v2v"
             else "apresentador: a imagem fala o áudio (InfiniteTalk imagem→vídeo)")
    if niv.tentativas > 1:
        o_que += f", {niv.tentativas} gerações (a melhor boca fica)"
    if trechos > 1:
        o_que += f", em {trechos} trechos"
    marca = CALCULADO if (modo == "v2v" or niv.passos_i2v == 6) else ESTIMADO
    return [
        {"o_que": o_que, "minutos": round(gen_min, 2), "marca": marca, "fonte": medida.fonte
         + ("" if marca == CALCULADO else "; 4 passos = 4/6 do tempo (💭 não medido)")},
        {"o_que": "baixar cada saída", "minutos": round(BAIXAR_MIN_POR_TOMADA.valor * trechos * niv.tentativas, 2),
         "marca": BAIXAR_MIN_POR_TOMADA.marca, "fonte": BAIXAR_MIN_POR_TOMADA.fonte},
    ]  # fmt: skip


def estimar_fala(
    duracao_s: float,
    modo: str,
    qualidade: str | None = None,
    *,
    usd_por_hora: float | None = None,
    usd_brl: float = 5.70,
    teto_usd: float | None = None,
) -> Estimativa:
    """Custo previsto de uma sessão SÓ de fala (apresentador ou fala nova avulsa), antes de gerar."""
    niv = nivel_fala(qualidade)
    preco = float(usd_por_hora if usd_por_hora is not None else PRECO_FALA_H.valor)
    itens = [{"o_que": "ligar, testar e instalar a placa (InfiniteTalk)", "minutos": FIXO_FALA_MIN.valor,
              "marca": FIXO_FALA_MIN.marca, "fonte": FIXO_FALA_MIN.fonte},
             *_itens_fala(duracao_s, modo, niv)]  # fmt: skip
    minutos = sum(i["minutos"] for i in itens)
    usd = minutos / 60 * preco
    est = Estimativa(nivel=niv.id, segundos_video=float(duracao_s), tomadas=trechos_da_fala(duracao_s),
                     placa=PLACA_FALA, usd_por_hora=preco, itens=itens, minutos_placa=minutos,
                     usd=usd, usd_brl=usd_brl)  # fmt: skip
    est.teto_usd = float(teto_usd) if teto_usd else teto_sugerido(usd)
    if duracao_s > FALA_PROVADA_ATE_S + 0.5:
        est.itens.append({"o_que": f"aviso: só {FALA_PROVADA_ATE_S:.0f} s foram provados em placa real; "
                          "acima disso o tempo é proporcional ao medido", "minutos": 0.0,
                          "marca": ESTIMADO, "fonte": TRECHO_FALA_MAX_S.fonte})  # fmt: skip
    return est


def todos_os_niveis_fala(duracao_s: float, modo: str, **kw: Any) -> dict[str, dict[str, Any]]:
    return {n: estimar_fala(duracao_s, modo, n, **kw).como_dict() for n in NIVEIS_FALA}


def acrescentar_fala(est: Estimativa, duracao_s: float, *, teto_usd: float | None = None) -> Estimativa:
    """Fala nova DENTRO da modelar (mesma sessão): soma a instalação extra e o vídeo→vídeo."""
    niv = nivel_fala(est.nivel)
    est.itens.append({"o_que": "instalar o InfiniteTalk e reiniciar o ComfyUI (mesma placa)",
                      "minutos": FALA_NO_MODELAR_EXTRA_MIN.valor, "marca": FALA_NO_MODELAR_EXTRA_MIN.marca,
                      "fonte": FALA_NO_MODELAR_EXTRA_MIN.fonte})  # fmt: skip
    est.itens += _itens_fala(duracao_s, "v2v", niv)
    est.minutos_placa = sum(i["minutos"] for i in est.itens)
    est.usd = est.minutos_placa / 60 * est.usd_por_hora
    est.teto_usd = float(teto_usd) if teto_usd else teto_sugerido(est.usd)
    return est

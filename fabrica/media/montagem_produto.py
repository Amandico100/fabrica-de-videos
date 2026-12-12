"""Montagem dos formatos de loja: vídeo vertical a partir do material REAL do produto.

Nenhuma IA aqui e nenhum pixel do produto é redesenhado (plano, seção 5.2): os clipes e as
fotos que o dono mandou são cortados, enquadrados em 9:16 e colados em ritmo de rede social.
Por cima entram o gancho (texto grande desde o 1º quadro), os textos de tela, a legenda da
narração e a chamada final com uma seta. O som é a narração (se houver), a trilha (se houver)
e efeitos nos cortes, no volume das redes (−14 LUFS, `som.masterizar`).

Regras do R23 aplicadas (manual de variação, V1 a V4):
- gancho com até 8 palavras visível de 0 s até pelo menos 2,5 s; produto no 1º quadro;
- troca de plano a cada 1 a 2 s, nada parado mais de ~2,5 s;
- pelo menos 3 s de filmagem em movimento (regra do TikTok Shop): fica medido no registro;
- a mensagem funciona sem som (textos de tela) e com som (narração + legenda).

Dois jeitos de distribuir os planos:
- `corrido` (produto_narrado): o material inteiro em ordem embaralhada pela variação, com o
  1º plano mudando de variação para variação;
- `por_produto` (achadinhos): cada produto ocupa o trecho da sua fala, com o seu material; a
  abertura e a chamada mostram flashes rápidos de todos.
"""

from __future__ import annotations

import json
import math
import random
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from fabrica.media import cenas, ffmpeg, legendas

EXT_FOTO = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp"})
LARGURA, ALTURA, FPS = 1080, 1920, 30
RITMO_PADRAO = (1.1, 2.0)  # duração de cada plano, em segundos (sorteada nesta faixa)
FLASH = (0.45, 0.7)  # planos rápidos da abertura e da chamada dos achadinhos
FOTO_MAX_S = 2.4  # foto parada (com movimento de câmera) nunca passa disto
PLANO_MIN_S = 0.3
GANCHO_MIN_S = 2.5
MOVIMENTO_MINIMO_S = 3.0  # TikTok Shop: pelo menos 3 s de imagem em movimento real
ZOOMS = (1.0, 1.12, 1.0, 1.2)  # "plano fechado" alternado quando o mesmo clipe se repete
FOLGA_FINAL_S = 0.3
PAPEIS = ("gancho", "corpo", "item", "chamada")


# ------------------------------------------------------------------ material


@dataclass
class Material:
    arquivo: Path
    tipo: str  # "video" | "foto"
    inicio: float = 0.0
    fim: float = 0.0
    produto: int = 0  # achadinhos: número do produto (1..N); produto_narrado: 0

    @property
    def duracao(self) -> float:
        return max(0.0, self.fim - self.inicio) if self.tipo == "video" else FOTO_MAX_S


def eh_foto(arquivo: Path) -> bool:
    return Path(arquivo).suffix.lower() in EXT_FOTO


def material(arquivo: Path, inicio: float | None = None, fim: float | None = None,
             produto: int = 0, tipo: str | None = None) -> Material:  # fmt: skip
    """Material de um arquivo: foto, ou trecho [inicio, fim] de um vídeo (vazio = inteiro).
    `tipo` ("foto" | "video") vale mais que a extensão (artefato do depósito)."""
    arquivo = Path(arquivo)
    if not arquivo.is_file():
        raise ValueError(f"o material '{arquivo.name}' não foi encontrado; envie de novo")
    if tipo == "foto" or (tipo is None and eh_foto(arquivo)):
        return Material(arquivo, "foto", produto=produto)
    duracao = ffmpeg.probe(arquivo).duration
    a = max(0.0, float(inicio or 0.0))
    b = min(duracao, float(fim)) if fim not in (None, 0) else duracao
    if b - a < PLANO_MIN_S:
        raise ValueError(
            f"o trecho {a:.1f}–{b:.1f} s de '{arquivo.name}' é curto demais (mínimo "
            f"{PLANO_MIN_S} s); escolha outro trecho"
        )
    return Material(arquivo, "video", round(a, 3), round(b, 3), produto)


# ------------------------------------------------------------------ blocos de texto


@dataclass
class Bloco:
    inicio: float
    fim: float
    texto: str
    papel: str  # gancho | corpo | item | chamada
    numero: int = 0  # achadinhos: número do produto no bloco "item"


def papeis_dos_blocos(n: int, formato: str) -> list[str]:
    if n < 2:
        raise ValueError("a copy precisa de pelo menos gancho e chamada")
    meio = "item" if formato == "achadinhos" else "corpo"
    return ["gancho", *([meio] * (n - 2)), "chamada"]


def blocos_pela_fala(
    falas: list[str], textos: list[str], papeis: list[str], transcricao: dict[str, Any] | None,
    duracao_audio: float,
) -> tuple[list[Bloco], float, dict[str, str]]:  # fmt: skip
    """Cada bloco dura o tempo em que a narração fala dele (mesma conta da receita `criar`)."""
    total = round(duracao_audio + FOLGA_FINAL_S, 3)
    tempos = cenas.tempos_das_cenas(falas, transcricao, duracao_audio)
    bordas = cenas.bordas_das_cenas(tempos["falas"], total)
    if bordas[1] < GANCHO_MIN_S and len(bordas) > 2 and bordas[2] > GANCHO_MIN_S + 0.5:
        bordas[1] = GANCHO_MIN_S  # o gancho fica na tela pelo menos 2,5 s
    blocos = _blocos(bordas, textos, papeis)
    return blocos, total, {"caminho": tempos["caminho"], "motivo": tempos["motivo"]}


def _segundos_de_leitura(texto: str, papel: str) -> float:
    n = max(1, len(texto.split()))
    if papel == "gancho":
        return max(GANCHO_MIN_S + 0.3, 1.0 + 0.3 * n)
    if papel == "item":
        return min(4.0, max(2.6, 1.2 + 0.35 * n))
    if papel == "chamada":
        return 2.6
    return min(3.2, max(1.8, 0.9 + 0.32 * n))


def blocos_pela_leitura(
    textos: list[str], papeis: list[str], faixa_total: tuple[float, float] | None = None
) -> tuple[list[Bloco], float]:
    """Sem narração: cada texto fica o tempo de ser lido; o total cabe na faixa pedida."""
    duracoes = [_segundos_de_leitura(t, p) for t, p in zip(textos, papeis, strict=True)]
    total = sum(duracoes)
    if faixa_total is not None:
        alvo = min(max(total, faixa_total[0]), faixa_total[1])
        if abs(alvo - total) > 1e-6:
            fator = alvo / total
            duracoes = [d * fator for d in duracoes]
            total = alvo
    bordas = [0.0]
    for d in duracoes:
        bordas.append(round(bordas[-1] + d, 3))
    return _blocos(bordas, textos, papeis), round(bordas[-1], 3)


def _blocos(bordas: list[float], textos: list[str], papeis: list[str]) -> list[Bloco]:
    blocos, numero = [], 0
    for i, (texto, papel) in enumerate(zip(textos, papeis, strict=True)):
        if papel == "item":
            numero += 1
        blocos.append(Bloco(round(bordas[i], 3), round(bordas[i + 1], 3), texto, papel,
                            numero if papel == "item" else 0))  # fmt: skip
    return blocos


# ------------------------------------------------------------------ planos


@dataclass
class Plano:
    material: int  # índice na lista de materiais
    inicio: float  # no vídeo final
    fim: float
    de: float = 0.0  # vídeo: de onde o trecho começa dentro do arquivo
    zoom: float = 1.0
    movimento: str = ""  # foto: movimento de câmera

    @property
    def duracao(self) -> float:
        return self.fim - self.inicio


def _grade(t: float, fps: float) -> float:
    return round(round(t * fps) / fps, 4)


class _Distribuidor:
    """Corta janelas dos materiais sem repetir trecho enquanto houver trecho novo."""

    def __init__(self, materiais: list[Material], rng: random.Random, variacao: int):
        self.materiais = materiais
        self.rng = rng
        self.variacao = variacao
        # Cada variação começa os clipes num ponto diferente (o 1º plano muda de verdade).
        self.cursor = {}
        for i, m in enumerate(materiais):
            if m.tipo == "video":
                # Nunca tão perto do fim que o 1º trecho precise voltar ao começo.
                passo = min(m.duracao * ((variacao - 1) * 0.37 % 1.0), max(0.0, m.duracao - 1.0))
                self.cursor[i] = m.inicio + passo
        self.usos = dict.fromkeys(range(len(materiais)), 0)

    def plano(self, idx: int, inicio: float, quer: float) -> Plano:
        m = self.materiais[idx]
        uso = self.usos[idx]
        self.usos[idx] += 1
        if m.tipo == "foto":
            d = min(quer, FOTO_MAX_S)
            movimento = cenas.MOVIMENTOS[(uso + idx + self.variacao) % len(cenas.MOVIMENTOS)]
            return Plano(idx, inicio, inicio + d, movimento=movimento)
        d = min(quer, m.duracao)
        de = self.cursor[idx]
        if de + d > m.fim + 1e-6:
            if uso == 0 and m.fim - de >= PLANO_MIN_S + 0.3:
                d = m.fim - de  # 1º uso: encurta o plano para a abertura da variação não mudar
            else:
                de = m.inicio  # acabou o clipe: volta ao começo (com outro enquadramento)
        self.cursor[idx] = de + d
        zoom = ZOOMS[(uso + self.variacao - 1) % len(ZOOMS)]
        return Plano(idx, inicio, inicio + d, de=round(de, 3), zoom=zoom)


def _na_batida(t: float, quer: float, fim: float, batidas: list[float] | None,
               minimo: float) -> float:  # fmt: skip
    """Duração do plano ajustada para ele terminar na batida mais perto do pedido."""
    if not batidas:
        return quer
    alvo = t + quer
    perto = [b for b in batidas if t + minimo <= b <= fim - minimo]
    if not perto:
        return quer
    melhor = min(perto, key=lambda b: abs(b - alvo))
    return melhor - t if abs(melhor - alvo) <= quer * 0.6 else quer


def _preencher(
    dist: _Distribuidor, candidatos: list[int], inicio: float, fim: float,
    ritmo: tuple[float, float], fps: float, *, comeca_em: int = 0,
    batidas: list[float] | None = None,
) -> list[Plano]:  # fmt: skip
    """Enche [inicio, fim] de planos, alternando os candidatos (cortes na batida, se houver)."""
    if not candidatos:
        raise ValueError("não há material para este trecho do vídeo")
    planos: list[Plano] = []
    t, k = inicio, comeca_em
    while fim - t > 1e-3:
        minimo = max(PLANO_MIN_S, ritmo[0] * 0.5)
        quer = _na_batida(t, dist.rng.uniform(*ritmo), fim, batidas, minimo)
        resto = fim - t
        if resto - quer < max(PLANO_MIN_S, ritmo[0] * 0.6):
            quer = resto  # o último plano absorve a sobra (nada de plano minúsculo)
        plano = dist.plano(candidatos[k % len(candidatos)], t, quer)
        plano.fim = min(fim, _grade(plano.fim, fps)) if fim - plano.fim > 1e-3 else fim
        if plano.duracao < 1e-3:
            plano.fim = min(fim, t + PLANO_MIN_S)
        planos.append(plano)
        t = plano.fim
        k += 1
    return planos


def planos_corrido(
    materiais: list[Material], total: float, *, semente: int, variacao: int = 1,
    ritmo: tuple[float, float] = RITMO_PADRAO, fps: float = FPS,
    batidas: list[float] | None = None,
) -> list[Plano]:  # fmt: skip
    """produto_narrado: todo o material em ordem embaralhada; a variação k abre com o
    material k (o 1º quadro muda de variação para variação)."""
    if not materiais:
        raise ValueError("mande pelo menos um vídeo ou uma foto do produto")
    rng = random.Random(semente * 7919 + variacao)
    n = len(materiais)
    primeiro = (variacao - 1) % n
    resto = [i for i in range(n) if i != primeiro]
    rng.shuffle(resto)
    # Vídeo primeiro: o 1º quadro mostra o produto em movimento sempre que houver vídeo.
    if materiais[primeiro].tipo == "foto":
        videos = [i for i in resto if materiais[i].tipo == "video"]
        if videos:
            resto.remove(videos[0])
            resto.insert(0, primeiro)
            primeiro = videos[0]
    ordem = [primeiro, *resto]
    dist = _Distribuidor(materiais, rng, variacao)
    return _preencher(dist, ordem, 0.0, total, ritmo, fps, batidas=batidas)


def planos_por_produto(
    materiais: list[Material], blocos: list[Bloco], *, semente: int, variacao: int = 1,
    ritmo: tuple[float, float] = RITMO_PADRAO, fps: float = FPS,
    batidas: list[float] | None = None,
) -> list[Plano]:  # fmt: skip
    """achadinhos: cada produto no trecho da sua fala; abertura e chamada com flashes."""
    rng = random.Random(semente * 7919 + variacao)
    dist = _Distribuidor(materiais, rng, variacao)
    produtos = sorted({m.produto for m in materiais})
    por_produto = {p: [i for i, m in enumerate(materiais) if m.produto == p] for p in produtos}
    itens = [b for b in blocos if b.papel == "item"]
    faltam = [b.numero for b in itens if not por_produto.get(b.numero)]
    if faltam:
        raise ValueError(f"falta material do(s) produto(s) {faltam}: cada produto precisa de "
                         "pelo menos um trecho de vídeo ou uma foto")  # fmt: skip
    # Flashes: um trecho de cada produto, na ordem da lista (a variação muda por onde começa).
    flash = [por_produto[b.numero][0] for b in itens]
    deslocar = (variacao - 1) % len(flash)
    flash = flash[deslocar:] + flash[:deslocar]
    planos: list[Plano] = []
    for bloco in blocos:
        if bloco.papel == "item":
            planos += _preencher(dist, por_produto[bloco.numero], bloco.inicio, bloco.fim,
                                 ritmo, fps, batidas=batidas)  # fmt: skip
        else:
            planos += _preencher(dist, flash, bloco.inicio, bloco.fim, FLASH, fps,
                                 comeca_em=0 if bloco.papel == "gancho" else 1)  # fmt: skip
    return planos


def segundos_em_movimento(materiais: list[Material], planos: list[Plano]) -> float:
    return round(sum(p.duracao for p in planos if materiais[p.material].tipo == "video"), 3)


# ------------------------------------------------------------------ textos por cima (ASS)

BRANCO, VERMELHO = "&H00FFFFFF", "&H002A2AE8"


def _ajuste(texto: str, limite: int = 22) -> str:
    """Texto longo encolhe um pouco (a caixa nunca sai da faixa segura)."""
    n = len(texto)
    return "" if n <= limite else f"{{\\fs{max(70, round(100 * limite / n))}}}"


def _seta(x: float, y: float, escala: float) -> str:
    """Seta para baixo desenhada em vetor (não depende de fonte com emoji)."""
    pontos = [(0, 0), (60, 0), (60, 90), (105, 90), (30, 165), (-45, 90), (0, 90)]
    coords = [f"{round(px * escala)} {round(py * escala)}" for px, py in pontos]
    desenho = f"m {coords[0]} l {' '.join(coords[1:])}"
    return (f"{{\\an7\\pos({x:.0f},{y:.0f})\\bord4\\3c{BRANCO}&\\1c{VERMELHO}&\\shad0\\p1}}"
            f"{desenho}{{\\p0}}")  # fmt: skip


# Tamanho da letra (fração do menor lado do quadro) antes da escala do estilo.
TAMANHOS = {"gancho": 0.085, "corpo": 0.072, "item": 0.078, "chamada": 0.078}
TOPO_GANCHO, TOPO_TEXTO, CENTRO_CHAMADA = 0.16, 0.14, 0.42


def ass_por_cima(
    blocos: list[Bloco], *, largura: int, altura: int, estilo: Any = None,
    fontes_completas: bool = True,
) -> str:  # fmt: skip
    """Gancho, textos de tela, número e nome dos achadinhos e chamada final com seta, no
    estilo pedido (`estilos_loja`).

    Tudo dentro da faixa segura do vídeo vertical: de 14% a 80% da altura; margem direita de
    15% da largura (botões do aplicativo). A legenda da fala fica a ~73% da altura.
    """
    from fabrica.media import estilos_loja

    estilo = estilo or estilos_loja.obter(None)
    fonte = estilo.fonte if fontes_completas or not estilo.arquivos else legendas.fonte()[0]
    base = min(largura, altura)
    ml, mr = round(largura * 0.07), round(largura * 0.15)
    tam = {p: round(base * f * estilo.escala) for p, f in TAMANHOS.items()}
    x = (ml + largura - mr) / 2
    y_gancho, y_texto = round(altura * TOPO_GANCHO), round(altura * TOPO_TEXTO)
    linha = estilos_loja.linha_de_estilo
    estilos = [
        linha("Gancho", estilo, fonte, tam["gancho"], estilo.cor_texto, estilo.cor_fundo, 8,
              ml, mr, y_gancho),
        linha("Tela", estilo, fonte, tam["corpo"], estilo.cor_texto, estilo.cor_fundo, 8, ml,
              mr, y_texto),
        linha("Item", estilo, fonte, tam["item"], estilo.cor_texto_item, estilo.cor_item, 8,
              ml, mr, y_texto),
        # Com caixa: letra na caixa da chamada. Sem caixa: letra na cor da chamada com o
        # contorno ESCURO da legenda (o contorno claro do neon sumia em cima de produto
        # colorido: a chamada é o texto que mais precisa ser lido).
        linha("Chamada", estilo, fonte, tam["chamada"],
              estilo.cor_texto_item if estilo.caixa else estilo.cor_chamada,
              estilo.cor_chamada if estilo.caixa else estilo.contorno_legenda, 5, ml, mr, 0),
    ]  # fmt: skip
    eventos: list[str] = []
    brilho = f"{{\\blur{estilo.desfoque}}}" if estilo.desfoque else ""

    def evento(inicio: float, fim: float, nome: str, texto: str) -> None:
        if fim - inicio > 0.02:
            eventos.append(f"Dialogue: 1,{legendas._tempo(inicio)},{legendas._tempo(fim)},"
                           f"{nome},,0,0,0,,{texto}")  # fmt: skip

    def preparar(texto: str, limite: int = 22) -> str:
        texto = texto.upper() if estilo.maiusculas else texto
        return _ajuste(texto, limite) + legendas.escapar_ass(texto)

    escala_px = base / 1080
    for bloco in blocos:
        if not legendas.escapar_ass(bloco.texto):
            continue
        if bloco.papel == "gancho":
            texto = estilos_loja.com_emoji(preparar(bloco.texto, 26), estilo.emoji_gancho,
                                           fonte, fontes_completas)  # fmt: skip
            evento(0.0, bloco.fim, "Gancho",
                   estilos_loja.entrada(estilo, x, y_gancho, escala_px) + brilho + texto)
        elif bloco.papel in ("item", "corpo"):
            nome = "Item" if bloco.papel == "item" else "Tela"
            evento(bloco.inicio, bloco.fim, nome,
                   estilos_loja.entrada(estilo, x, y_texto, escala_px) + brilho
                   + preparar(bloco.texto))  # fmt: skip
        else:
            cy = altura * CENTRO_CHAMADA
            texto = estilos_loja.com_emoji(preparar(bloco.texto), estilo.emoji_chamada, fonte,
                                           fontes_completas)  # fmt: skip
            pop = "\\fscx85\\fscy85\\t(0,140,\\fscx100\\fscy100)"
            evento(bloco.inicio, bloco.fim, "Chamada",
                   f"{{\\an5\\pos({x:.0f},{cy:.0f}){pop}}}" + brilho + texto)
            # Seta pulando para baixo (aponta para o link do produto, embaixo à esquerda).
            passo, t0, k = 0.35, bloco.inicio + 0.2, 0
            while t0 < bloco.fim - 0.05:
                y = altura * 0.51 + (18 * escala_px if k % 2 else 0)
                seta = _seta(x - 30 * escala_px, y, escala_px)
                evento(t0, min(bloco.fim, t0 + passo), "Chamada", seta)
                t0 += passo
                k += 1
    cabecalho = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {largura}", f"PlayResY: {altura}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        *estilos, "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]  # fmt: skip
    return "\n".join([*cabecalho, *eventos]) + "\n"


# ------------------------------------------------------------------ batida da música


def batidas(arquivo: Path, *, taxa: int = 11025) -> tuple[list[float], float]:
    """Instantes das batidas de uma música (s) e o andamento (BPM), nesta máquina.

    Conta simples e determinística: envelope de ataques (subida da energia em janelas de
    ~23 ms), andamento pela autocorrelação entre 70 e 180 BPM (com preferência leve por
    ~120) e a fase que soma mais ataques. Música sem batida clara: lista vazia.
    """
    import subprocess

    import numpy as np

    from fabrica.config import get_settings

    arquivo = Path(arquivo)
    if not arquivo.is_file():
        raise ValueError(f"não achei a música '{arquivo.name}'; confira o arquivo")
    try:
        cru = subprocess.run(
            [get_settings().tool("ffmpeg"), "-v", "error", "-i", str(arquivo), "-ac", "1", "-ar",
             str(taxa), "-f", "s16le", "-"], capture_output=True, check=True,
        ).stdout  # fmt: skip
    except subprocess.CalledProcessError:
        # Achado E6: erro técnico do ffmpeg vira frase que diz o que fazer.
        raise ValueError(f"não consegui ler a música '{arquivo.name}'; confira o arquivo "
                         "(precisa ser um áudio: mp3, wav, m4a...)") from None
    sinal = np.frombuffer(cru, dtype=np.int16).astype(float) / 32768.0
    salto, janela = 256, 1024
    n = (len(sinal) - janela) // salto
    if n < 64:
        return [], 0.0
    quadros = np.lib.stride_tricks.sliding_window_view(sinal, janela)[::salto][:n]
    energia = np.log1p(100 * np.sqrt((quadros**2).mean(axis=1)))
    ataque = np.maximum(0.0, np.diff(energia, prepend=energia[0]))
    ataque -= np.convolve(ataque, np.ones(16) / 16, mode="same")
    ataque = np.maximum(0.0, ataque)
    if ataque.max() <= 0:
        return [], 0.0
    por_segundo = taxa / salto
    menor, maior = int(por_segundo * 60 / 180), int(por_segundo * 60 / 70)
    auto = np.correlate(ataque, ataque, mode="full")[len(ataque) - 1:]
    lags = np.arange(menor, min(maior, len(auto) - 1) + 1)
    if len(lags) == 0:
        return [], 0.0
    bpm_lag = 60 * por_segundo / lags
    peso = np.exp(-0.5 * (np.log2(bpm_lag / 120.0) / 0.9) ** 2)
    pontuacao = auto[lags] * peso
    lag = int(lags[int(np.argmax(pontuacao))])
    if auto[lag] < 0.1 * auto[0]:
        return [], 0.0
    # Período fracionário (interpolação parabólica): o erro de 1 quadro não se acumula.
    y0, y1, y2 = auto[lag - 1], auto[lag], auto[lag + 1]
    curva = y0 - 2 * y1 + y2
    periodo = lag + (0.5 * (y0 - y2) / curva if curva < 0 else 0.0)
    batidas_no_trecho = np.arange(0, n - 1, periodo)

    def soma(fase: float) -> float:
        indices = np.clip(np.round(fase + batidas_no_trecho).astype(int), 0, n - 1)
        return float(ataque[indices].sum())

    fases = np.arange(0.0, periodo, 0.25)
    fase = float(fases[int(np.argmax([soma(f) for f in fases]))])
    # O ataque aparece quando a janela de ~93 ms começa a pegar a batida: + meia janela.
    atraso = janela / 2 / taxa
    tempos = [round(float(i) / por_segundo + atraso, 3)
              for i in np.arange(fase, n, periodo)]  # fmt: skip
    return tempos, float(round(60 * por_segundo / periodo, 1))


def bordas_na_batida(blocos: list[Bloco], tempos: list[float], folga: float = 0.45) -> None:
    """Troca de texto na batida mais perto (sem narração), sem encolher bloco abaixo de 1 s."""
    for i in range(1, len(blocos)):
        borda = blocos[i].inicio
        perto = [b for b in tempos if abs(b - borda) <= folga
                 and b - blocos[i - 1].inicio >= 1.0 and blocos[i].fim - b >= 1.0]  # fmt: skip
        if perto:
            nova = round(min(perto, key=lambda b: abs(b - borda)), 3)
            blocos[i - 1].fim = blocos[i].inicio = nova


# ------------------------------------------------------------------ vídeo


def renderizar(
    materiais: list[Material], planos: list[Plano], audio: Path | None, total: float,
    dst: Path, *, largura: int = LARGURA, altura: int = ALTURA, fps: float = FPS,
    camadas_ass: list[Path] | None = None, pasta_fontes: Path | None = None,
) -> Path:  # fmt: skip
    """Um comando ffmpeg: cada plano é um trecho (ou foto com movimento) preenchendo o 9:16,
    colados em sequência, com os textos por cima e a narração (ou silêncio) embaixo."""
    if largura % 2 or altura % 2:
        raise ValueError("largura e altura do vídeo precisam ser números pares")
    if not planos:
        raise ValueError("nenhum plano para montar")
    args: list[str] = []
    filtros: list[str] = []
    cobrir = (f"scale={largura}:{altura}:force_original_aspect_ratio=increase:flags=lanczos,"
              f"crop={largura}:{altura},setsar=1")  # fmt: skip
    for i, plano in enumerate(planos):
        m = materiais[plano.material]
        d = plano.duracao
        if m.tipo == "foto":
            quadros = max(1, math.ceil(d * fps))
            args += ["-loop", "1", "-framerate", f"{fps:g}", "-t", f"{d + 0.2:.3f}",
                     "-i", str(m.arquivo)]  # fmt: skip
            filtros.append(
                f"[{i}:v]{cobrir},format=yuv444p,"
                f"{cenas.filtro_movimento(plano.movimento or 'aproximar', quadros, 0.08)},"
                f"fps={fps:g},trim=duration={d:.4f},setpts=PTS-STARTPTS,format=yuv420p,setsar=1[c{i}]"
            )
            continue
        args += ["-ss", f"{plano.de:.3f}", "-t", f"{d + 0.5:.3f}", "-i", str(m.arquivo)]
        zoom = ""
        if plano.zoom > 1.001:
            lz, az = (2 * round(largura * plano.zoom / 2), 2 * round(altura * plano.zoom / 2))
            zoom = f",scale={lz}:{az}:flags=lanczos,crop={largura}:{altura}"
        filtros.append(
            f"[{i}:v]{cobrir}{zoom},fps={fps:g},tpad=stop_mode=clone:stop_duration={d:.3f},"
            f"trim=duration={d:.4f},setpts=PTS-STARTPTS,format=yuv420p,setsar=1[c{i}]"
        )
    n = len(planos)
    filtros.append("".join(f"[c{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[x0]")
    atual = "x0"
    pasta_fonte = pasta_fontes or legendas.fonte()[1]
    for k, ass in enumerate(camadas_ass or []):
        filtro = f"subtitles=filename={ffmpeg.filter_path(ass)}"
        if pasta_fonte is not None and pasta_fonte.is_dir():
            filtro += f":fontsdir={ffmpeg.filter_path(pasta_fonte)}"
        filtros.append(f"[{atual}]{filtro}[x{k + 1}]")
        atual = f"x{k + 1}"
    if audio is not None:
        args += ["-i", str(audio)]
    else:
        args += ["-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    filtros.append(f"[{n}:a]aresample=48000,apad,atrim=0:{total:.3f}[a]")
    dst.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg._ffmpeg(
        *args, "-filter_complex", ";".join(filtros), "-map", f"[{atual}]", "-map", "[a]",
        *ffmpeg._VIDEO_ARGS, *ffmpeg._AUDIO_ARGS, "-r", f"{fps:g}", "-t", f"{total:.3f}",
        "-movflags", "+faststart", str(dst),
    )  # fmt: skip
    return dst


# ------------------------------------------------------------------ etapa completa


def _numero(params: dict[str, Any], nome: str, padrao: float, minimo: float, maximo: float):
    try:
        valor = float(params.get(nome, padrao) if params.get(nome) not in (None, "") else padrao)
    except (TypeError, ValueError):
        raise ValueError(f"'{nome}' precisa ser um número") from None
    if not minimo <= valor <= maximo:
        raise ValueError(f"'{nome}' precisa estar entre {minimo:g} e {maximo:g} (veio {valor:g})")
    return valor


def montar_etapa(
    materiais: list[Material],
    variacao: dict[str, Any],
    *,
    formato: str,
    workdir: Path,
    params: dict[str, Any],
    audio: Path | None = None,
    transcricao: dict[str, Any] | None = None,
    trilha: Path | None = None,
    pasta_efeitos: Path | None = None,
) -> tuple[dict[str, Path], dict[str, Any]]:
    """A etapa inteira: tempos dos blocos → planos → vídeo com textos → legenda → som.

    `variacao`: uma variação da copy (gancho_tela, falas, textos_de_tela, chamada_final,
    legenda_post, hashtags). Devolve as saídas e a base para o registro da tentativa.
    """
    from fabrica.media import audio as audio_mod
    from fabrica.media import estilos_loja, som

    estilo = estilos_loja.obter(params.get("estilo_visual"))
    fontes_ok, motivo_fontes = estilos_loja.garantir_fontes(estilo)

    largura = int(_numero(params, "largura", LARGURA, 64, 2160))
    altura = int(_numero(params, "altura", ALTURA, 64, 3840))
    fps = _numero(params, "fps", FPS, 10, 60)
    semente = int(params.get("semente") or 0)
    numero_variacao = int(params.get("variacao") or 1)
    ritmo = (_numero(params, "plano_min_s", RITMO_PADRAO[0], 0.5, 3.0),
             _numero(params, "plano_max_s", RITMO_PADRAO[1], 0.8, 4.0))  # fmt: skip
    if ritmo[1] < ritmo[0]:
        raise ValueError("'plano_max_s' precisa ser maior que 'plano_min_s'")
    textos = [str(t) for t in variacao.get("textos_de_tela") or []]
    falas = [str(f) for f in variacao.get("falas") or []]
    if not textos:
        raise ValueError("a copy não tem textos de tela; refaça a etapa da copy")
    textos[-1] = str(variacao.get("chamada_final") or textos[-1])
    papeis = papeis_dos_blocos(len(textos), formato)
    if audio is not None:
        if len(falas) != len(textos):
            raise ValueError("a copy tem número de falas diferente do de textos de tela")
        duracao_audio = audio_mod.duracao(audio)
        blocos, total, tempos = blocos_pela_fala(falas, textos, papeis, transcricao,
                                                 duracao_audio)  # fmt: skip
    else:
        faixa = None if formato == "achadinhos" else (12.0, 30.0)
        blocos, total = blocos_pela_leitura(textos, papeis, faixa)
        tempos = {"caminho": "leitura", "motivo": "sem narração: cada texto fica o tempo de "
                  "ser lido"}  # fmt: skip
    # Só música (sem narração): cortes e trocas de texto na batida (detectada aqui, grátis).
    tempos_batida: list[float] = []
    bpm = 0.0
    if trilha is not None and audio is None and params.get("cortes_na_batida", True):
        tempos_batida, bpm = batidas(trilha)
        tempos_batida = [b for b in tempos_batida if b <= total]
        if tempos_batida:
            bordas_na_batida(blocos, tempos_batida)
    if formato == "achadinhos":
        planos = planos_por_produto(materiais, blocos, semente=semente, variacao=numero_variacao,
                                    ritmo=ritmo, fps=fps, batidas=tempos_batida)  # fmt: skip
    else:
        planos = planos_corrido(materiais, total, semente=semente, variacao=numero_variacao,
                                ritmo=ritmo, fps=fps, batidas=tempos_batida)  # fmt: skip
    workdir.mkdir(parents=True, exist_ok=True)
    camadas: list[Path] = []
    por_cima = workdir / "textos.ass"
    por_cima.write_text(ass_por_cima(blocos, largura=largura, altura=altura, estilo=estilo,
                                     fontes_completas=fontes_ok), encoding="utf-8")  # fmt: skip
    camadas.append(por_cima)
    blocos_legenda = 0
    com_legenda = audio is not None and transcricao and params.get("legendas", True)
    if com_legenda and not legendas.transcricao_vazia(transcricao or {}):
        lista = legendas.dividir_em_blocos(transcricao or {})
        texto_ass = legendas.montar_ass(
            lista, largura=largura, altura=altura,
            estilo=str(params.get("estilo_legenda") or "destaque"),
            cor_destaque=str(params.get("cor_destaque") or estilo.cor_destaque),
        )  # fmt: skip
        fonte_legenda = estilo.fonte_legenda if fontes_ok else legendas.fonte()[0]
        texto_ass = estilos_loja.ajustar_legenda(texto_ass, estilo, fonte_legenda, largura,
                                                 altura)  # fmt: skip
        arquivo_legenda = workdir / "legenda.ass"
        arquivo_legenda.write_text(texto_ass, encoding="utf-8")
        camadas.append(arquivo_legenda)
        blocos_legenda = len(lista)
    montado = renderizar(materiais, planos, audio, total, workdir / "montado.mp4",
                         largura=largura, altura=altura, fps=fps, camadas_ass=camadas,
                         pasta_fontes=estilos_loja.pasta_para(estilo, fontes_ok))  # fmt: skip
    # Som: efeito em cada troca de bloco (pop nos produtos, whoosh no resto). Sem narração e
    # sem trilha o padrão é silêncio: a música entra no aplicativo na hora de postar (7.3).
    efeitos = str(params.get("efeitos") or ("sutil" if audio is not None or trilha else "nenhum"))
    cortes = [(b.inicio, "pop" if b.papel == "item" else "whoosh") for b in blocos[1:]]
    dst = workdir / "loja.mp4"
    medidas_som = som.masterizar(
        montado, dst, cortes=cortes, efeitos=efeitos,
        pasta_efeitos=pasta_efeitos or workdir / "efeitos", trilha=trilha,
        volume_trilha=_numero(params, "volume_trilha", som.VOLUME_TRILHA_PADRAO, 0, 1),
    )  # fmt: skip
    # Capa (o quadro com o gancho) e o texto da postagem: a pasta sai pronta para postar.
    capa = ffmpeg.frame_at(dst, workdir / "capa.jpg", t=min(0.6, total / 2))
    post = workdir / "postagem.txt"
    hashtags = " ".join(variacao.get("hashtags") or [])
    link = str(params.get("link") or "").strip()
    linha_link = f"\n\nLink: {link}" if link else ""
    post.write_text(f"{variacao.get('legenda_post', '')}{linha_link}\n\n{hashtags}\n",
                    encoding="utf-8")  # fmt: skip
    lista_planos = [
        asdict(p) | {"arquivo": materiais[p.material].arquivo.name,
                     "tipo": materiais[p.material].tipo,
                     "produto": materiais[p.material].produto}
        for p in planos
    ]  # fmt: skip
    arquivo_planos = workdir / "planos.json"
    arquivo_planos.write_text(json.dumps(
        {"blocos": [asdict(b) for b in blocos], "planos": lista_planos},
        ensure_ascii=False, indent=1, default=str), encoding="utf-8")  # fmt: skip
    movimento = segundos_em_movimento(materiais, planos)
    avisos = []
    if movimento < MOVIMENTO_MINIMO_S:
        avisos.append(f"só {movimento:g} s de filmagem em movimento: o TikTok Shop pede pelo "
                      f"menos {MOVIMENTO_MINIMO_S:g} s; mande mais vídeo do produto")  # fmt: skip
    if formato != "achadinhos" and not 12 <= total <= 30.5:
        avisos.append(f"o vídeo ficou com {total:.1f} s (o alvo é de 12 a 30 s); ajuste o "
                      "tamanho da narração")  # fmt: skip
    gancho = blocos[0]
    basis = {
        "tipo": "cpu-local",
        "o_que_e": "montagem do material real do produto (nenhum pixel do produto foi gerado "
        "ou redesenhado); textos, legenda e som postos por cima",
        "formato": formato,
        "variacao": numero_variacao,
        "tipo_gancho": variacao.get("tipo_gancho"),
        "gancho": gancho.texto,
        "gancho_na_tela_s": [0.0, gancho.fim],
        "primeira_fala": falas[0] if falas else "",
        "narracao": "sim" if audio is not None else "não (só textos; som: trilha/efeitos)",
        "tempos_dos_blocos": tempos["caminho"],
        "motivo_dos_tempos": tempos["motivo"],
        "blocos": [asdict(b) for b in blocos],
        "planos": len(planos),
        "primeiro_plano": lista_planos[0],
        "ordem_dos_materiais": [p["arquivo"] + f"@{p['de']:.1f}" for p in lista_planos],
        "segundos_em_movimento": movimento,
        "resolucao": f"{largura}x{altura}",
        "fps": fps,
        "duracao_final_s": total,
        "legenda_blocos": blocos_legenda,
        "estilo_visual": estilo.id,
        "fontes": motivo_fontes,
        "cortes_na_batida": {"bpm": bpm, "batidas": len(tempos_batida)} if trilha else None,
        "som": medidas_som,
        "avisos": avisos,
    }
    saidas = {"video": dst, "planos": arquivo_planos, "capa": capa, "postagem": post}
    return saidas, basis

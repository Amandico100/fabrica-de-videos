"""Medidor de sincronia labial de bancada: compara a boca do vídeo ORIGINAL com a do GERADO.

Uso (os dois vídeos precisam ter a mesma linha do tempo: mesmo começo e mesma duração):

    python -m uv run --extra bancada --with mediapipe python bancada/medir_boca.py \
        --original <video> --gerado <video> --saida <pasta>

Como mede
- 1ª passada: em cada quadro o YuNet (OpenCV, modelo já baixado em dados/modelos/opencv_zoo)
  acha o maior rosto. A janela do rosto é suavizada no tempo (centro: média de 9 quadros; lado:
  mediana do vídeo), porque recorte tremendo vira ruído na boca.
- Nivelamento: os dois vídeos são reduzidos até o rosto ter no máximo 80 px de largura. Sem isso,
  um vídeo mais nítido parece "abrir mais a boca" só por ter mais definição (o gerado costuma
  vir de 720p ampliado).
- 2ª passada: o recorte é AMPLIADO para 384x384 e vai ao MediaPipe FaceLandmarker em modo vídeo.
  Dele saem dois sinais:
  * RITMO = "jawOpen" (abertura da mandíbula estimada pelo próprio MediaPipe). É o sinal mais
    estável com rosto pequeno: decide se a boca segue o mesmo desenho e o mesmo tempo.
  * ABERTURA = média das distâncias lábio interno de cima x de baixo (pares 82-87, 13-14,
    312-317) / distância entre os cantos dos olhos (33-263). Com rosto de ~80 px ela é ruidosa
    demais para correlação, mas a AMPLITUDE dela pega a boca parada.
- Sem MediaPipe, cai num indicador por imagem (escuridão da região da boca pelos 5 pontos do
  YuNet). É bem mais fraco e o resultado sai marcado como "indicador_imagem".
- As séries vão para 30 qps, suaviza-se com média móvel de 5 quadros e calcula-se: Pearson,
  melhor defasagem por correlação cruzada em +-0,5 s (positiva = gerado atrasado) e a correlação
  nela, razão de amplitude (desvio-padrão gerado / original) e fração de quadros com rosto.

Calibração (2026-12-10, dados/insumos/prova13; original = dono_praia_4s.mp4, rosto ~135 px):
  caso                                   ritmo r (defasagem)   amp. ritmo   amp. lábios
  A1) original reduzido a 720x1280, crf 28   0,88 (-0,03 s)        1,04         0,64
  A2) original reduzido a 480x854,  crf 30   0,73 (-0,50 s!)       0,74         0,75
  B)  gerado ruim (praia, boca quase parada) 0,55 (+0,30 s)        0,74         0,33
  C)  original atrasado 0,3 s                0,97 (+0,33 s)        1,12         0,77
  A2 tem rosto de 60 px: aí a medida já falha (defasagem cai na borda) e o script avisa.

Veredito "boca acompanha" só se TODOS valerem:
- ritmo: correlação na melhor defasagem >= 0,70 (ruim 0,55; bons 0,88 e 0,97);
- |defasagem| <= 0,12 s (cerca de 3 quadros; acima disso o olho percebe);
- amplitude do ritmo entre 0,60 e 1,60;
- amplitude da abertura dos lábios >= 0,50 (ruim 0,33; bons 0,64 a 0,77);
- rosto achado em >= 80% dos quadros dos dois vídeos (senão "inconclusivo").
Aviso extra se algum rosto tiver menos de 70 px de largura (medida pouco confiável).
Senão: "boca parada ou fora de sincronia", com o motivo.
💭 Calibrado com UM falante e UM vídeo ruim: os limiares são um ponto de partida, não verdade.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
YUNET = RAIZ / "dados" / "modelos" / "opencv_zoo" / "face_detection_yunet_2023mar.onnx"
URL_LANDMARKER = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/"
    "float16/1/face_landmarker.task"
)
LANDMARKER_PADRAO = Path.home() / ".cache" / "medir_boca" / "face_landmarker.task"

QPS = 30.0  # linha do tempo comum
SUAVIZAR = 5  # quadros da média móvel (~0,17 s)
DEFASAGEM_MAX_S = 0.5
LADO_DETECCAO = 640  # o YuNet roda num quadro reduzido a este lado maior
LADO_RECORTE = 384  # o rosto recortado é ampliado para isto antes dos pontos faciais
# Nivelamento: a abertura medida encolhe quando o rosto tem pouca definição. Para comparar de
# igual para igual, os dois vídeos são reduzidos até o rosto ter no máximo esta largura (px).
ROSTO_PADRAO = 80

# Limiares do veredito (ver topo do arquivo)
MIN_CORRELACAO = 0.70  # jawOpen, na melhor defasagem
MAX_DEFASAGEM_S = 0.12
JAW_AMPLITUDE_MIN, JAW_AMPLITUDE_MAX = 0.60, 1.60
MIN_AMPLITUDE_LABIOS = 0.50  # desvio-padrão da abertura dos lábios internos, gerado / original
MIN_FRACAO_ROSTO = 0.80
ROSTO_MINIMO_CONFIAVEL = 70  # px de largura; abaixo disso só aviso

LABIOS_INTERNOS = [(82, 87), (13, 14), (312, 317)]
LABIO_EXTERNO = (0, 17)  # topo do lábio de cima x base do lábio de baixo
OLHOS = (33, 263)
BOCA_CONTORNO = [61, 291, 0, 17, 13, 14, 78, 308]


# ---------------------------------------------------------------- detecção


class Medidor:
    """YuNet para achar o rosto + MediaPipe (se houver) para os lábios."""

    def __init__(self, caminho_landmarker: Path | None) -> None:
        if not YUNET.is_file():
            sys.exit(
                f"Não achei o modelo de rosto {YUNET}. Rode antes o comando da fábrica que baixa "
                "os modelos locais (python -m uv run --extra bancada fabrica --help)."
            )
        # Lido como bytes: o OpenCV não abre caminho com acento ("VÍDEOS") no Windows.
        self.yunet = cv2.FaceDetectorYN.create(
            "onnx", np.frombuffer(YUNET.read_bytes(), np.uint8), np.zeros(0, np.uint8),
            (320, 320), 0.6, 0.3, 5000,
        )
        self.modelo_pontos: bytes | None = None
        self.metodo = "indicador_imagem"
        try:
            import mediapipe as mp
            from mediapipe.tasks.python import vision
            from mediapipe.tasks.python.core.base_options import BaseOptions
        except ImportError:
            print("Aviso: MediaPipe não está instalado; uso o indicador por imagem (mais fraco).")
            print("       Para a medida boa, rode com: --with mediapipe")
            return
        caminho = caminho_landmarker or LANDMARKER_PADRAO
        if not caminho.is_file():
            caminho.parent.mkdir(parents=True, exist_ok=True)
            print(f"Baixando o modelo de pontos faciais (3,7 MB, grátis) para {caminho} ...")
            urllib.request.urlretrieve(URL_LANDMARKER, caminho)
        self._mp, self._vision, self._base = mp, vision, BaseOptions
        self.modelo_pontos = caminho.read_bytes()
        self.metodo = "mediapipe_face_landmarker"

    def novo_rastreador(self):
        """Um FaceLandmarker em modo VÍDEO por vídeo (ele usa os quadros vizinhos e treme menos)."""
        if self.modelo_pontos is None:
            return None
        v = self._vision
        opcoes = v.FaceLandmarkerOptions(
            base_options=self._base(model_asset_buffer=self.modelo_pontos),
            running_mode=v.RunningMode.VIDEO,
            num_faces=1,
            min_face_detection_confidence=0.3,
            min_face_presence_confidence=0.3,
            min_tracking_confidence=0.3,
            output_face_blendshapes=True,
        )
        return v.FaceLandmarker.create_from_options(opcoes)

    def maior_rosto(self, quadro: np.ndarray) -> np.ndarray | None:
        """Linha do YuNet (x, y, l, a, 5 pontos, confiança) do maior rosto, em pixels do quadro."""
        h, w = quadro.shape[:2]
        escala = LADO_DETECCAO / max(h, w)
        pequeno = cv2.resize(quadro, (round(w * escala), round(h * escala)))
        self.yunet.setInputSize((pequeno.shape[1], pequeno.shape[0]))
        _, rostos = self.yunet.detect(pequeno)
        if rostos is None or len(rostos) == 0:
            return None
        r = max(rostos, key=lambda f: f[2] * f[3]).copy()
        r[:14] /= escala
        return r

    def medir(
        self, rastreador, quadro: np.ndarray, janela: tuple, t_ms: int, nivel: float = 1.0
    ) -> dict | None:
        """Abertura da boca num quadro, dada a janela estável do rosto (cx, cy, lado)."""
        cx, cy, lado = janela
        x0, y0 = int(round(cx - lado / 2)), int(round(cy - lado / 2))
        x1, y1 = x0 + int(round(lado)), y0 + int(round(lado))
        h, w = quadro.shape[:2]
        recorte = cv2.copyMakeBorder(
            quadro[max(y0, 0):min(y1, h), max(x0, 0):min(x1, w)],
            max(-y0, 0), max(y1 - h, 0), max(-x0, 0), max(x1 - w, 0), cv2.BORDER_CONSTANT,
        )
        if recorte.size == 0:
            return None
        if nivel < 1:  # tira a definição a mais (ver ROSTO_PADRAO)
            menor = max(8, round(recorte.shape[0] * nivel))
            recorte = cv2.resize(recorte, (menor, menor), interpolation=cv2.INTER_AREA)
        fator = LADO_RECORTE / lado
        grande = cv2.resize(recorte, (LADO_RECORTE, LADO_RECORTE), interpolation=cv2.INTER_CUBIC)
        rgb = cv2.cvtColor(grande, cv2.COLOR_BGR2RGB)
        img = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
        res = rastreador.detect_for_video(img, t_ms)
        if not res.face_landmarks:
            return None
        p = np.array([(q.x * LADO_RECORTE, q.y * LADO_RECORTE) for q in res.face_landmarks[0]])
        olhos = np.linalg.norm(p[OLHOS[0]] - p[OLHOS[1]])
        if olhos < 1:
            return None
        abertura = np.mean([np.linalg.norm(p[a] - p[b]) for a, b in LABIOS_INTERNOS]) / olhos
        labios = np.linalg.norm(p[LABIO_EXTERNO[0]] - p[LABIO_EXTERNO[1]]) / olhos
        jaw = np.nan
        if res.face_blendshapes:
            formas = res.face_blendshapes[0]
            jaw = next((b.score for b in formas if b.category_name == "jawOpen"), np.nan)
        boca = p[BOCA_CONTORNO] / fator + np.array([x0, y0])
        return {
            "abertura": float(abertura),
            "labios": float(labios),
            "jaw": float(jaw),
            "boca": _caixa_boca(boca, olhos / fator),
        }

    @staticmethod
    def indicador_imagem(quadro: np.ndarray, caixa: np.ndarray) -> dict | None:
        """Plano C: fração de pixels escuros entre os cantos da boca (pontos 4 e 5 do YuNet)."""
        cantos = caixa[4:14].reshape(5, 2)
        cx, cy = cantos[3:5].mean(axis=0)
        larg = max(np.linalg.norm(cantos[3] - cantos[4]), 4)
        x0, x1 = int(cx - larg * 0.6), int(cx + larg * 0.6)
        y0, y1 = int(cy - larg * 0.5), int(cy + larg * 0.6)
        regiao = quadro[max(y0, 0):y1, max(x0, 0):x1]
        if regiao.size == 0:
            return None
        cinza = cv2.cvtColor(regiao, cv2.COLOR_BGR2GRAY).astype(float)
        escuro = float((cinza < np.percentile(cinza, 50) * 0.55).mean())
        return {"abertura": escuro, "labios": np.nan, "jaw": np.nan, "boca": [x0, y0, x1, y1]}


def _caixa_boca(pontos: np.ndarray, olhos_px: float) -> list[int]:
    cx, cy = pontos.mean(axis=0)
    meia_l = olhos_px * 0.75
    meia_a = olhos_px * 0.5
    return [int(cx - meia_l), int(cy - meia_a), int(cx + meia_l), int(cy + meia_a)]


def _media_movel(v: np.ndarray, n: int) -> np.ndarray:
    pad = n // 2
    return np.convolve(np.pad(v, pad, mode="edge"), np.ones(n) / n, mode="valid")[: len(v)]


def _janelas_estaveis(caixas: list) -> list[tuple] | None:
    """Janela do rosto suavizada no tempo: o recorte tremendo de quadro para quadro vira ruído
    na medida da boca. Centro: média móvel de 9 quadros; lado: mediana do vídeo inteiro."""
    ok = np.array([c is not None for c in caixas])
    if ok.sum() == 0:
        return None
    idx = np.arange(len(caixas))
    arr = np.array([c[:4] if c is not None else [np.nan] * 4 for c in caixas], float)
    cx = np.interp(idx, idx[ok], arr[ok, 0] + arr[ok, 2] / 2)
    cy = np.interp(idx, idx[ok], arr[ok, 1] + arr[ok, 3] / 2)
    lado = float(np.median(np.maximum(arr[ok, 2], arr[ok, 3]))) * 1.8
    n = min(9, len(caixas) | 1)
    return [(x, y, lado) for x, y in zip(_media_movel(cx, n), _media_movel(cy, n), strict=True)]


def _ler_quadros(caminho: Path):
    cap = cv2.VideoCapture(str(caminho))
    if not cap.isOpened():
        sys.exit(f"Não consegui abrir o vídeo {caminho}. Confira o caminho.")
    try:
        while True:
            ok, quadro = cap.read()
            if not ok:
                return
            yield quadro
    finally:
        cap.release()


def analisar_video(medidor: Medidor, caminho: Path) -> dict:
    cap = cv2.VideoCapture(str(caminho))
    qps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    cap.release()
    # 1ª passada: onde está o rosto em cada quadro (o vídeo é lido duas vezes para poupar memória)
    caixas = [medidor.maior_rosto(q) for q in _ler_quadros(caminho)]
    if not caixas:
        sys.exit(f"O vídeo {caminho} não tem quadros legíveis.")
    janelas = _janelas_estaveis(caixas)
    larguras = [c[2] for c in caixas if c is not None]
    largura_rosto = float(np.median(larguras)) if larguras else 0.0
    nivel = min(1.0, ROSTO_PADRAO / largura_rosto) if largura_rosto else 1.0
    sinais = {"abertura": [], "labios": [], "jaw": []}
    bocas = []
    rastreador = medidor.novo_rastreador()
    # 2ª passada: pontos dos lábios dentro da janela estável
    for i, quadro in enumerate(_ler_quadros(caminho)):
        medida = None
        if janelas is not None and i < len(janelas):
            if rastreador is not None:
                t_ms = int(round(i * 1000 / qps))
                medida = medidor.medir(rastreador, quadro, janelas[i], t_ms, nivel)
            elif caixas[i] is not None:
                medida = medidor.indicador_imagem(quadro, caixas[i])
        for k, lista in sinais.items():
            lista.append(medida[k] if medida else np.nan)
        bocas.append(medida["boca"] if medida else None)
    if rastreador is not None:
        rastreador.close()
    n = len(bocas)
    saida = {k: np.array(v, float) for k, v in sinais.items()}
    return {
        "caminho": str(caminho),
        "qps": qps,
        "quadros": n,
        "t": np.arange(n) / qps,
        **saida,
        "bocas": bocas,
        "fracao_rosto": float(np.isfinite(saida["abertura"]).mean()),
        "largura_rosto_px": round(largura_rosto, 1),
    }


# ---------------------------------------------------------------- números


def _para_grade(t: np.ndarray, v: np.ndarray, grade: np.ndarray) -> np.ndarray:
    ok = np.isfinite(v)
    if ok.sum() < 2:
        return np.full_like(grade, np.nan)
    return np.interp(grade, t[ok], v[ok])


def _suavizar(v: np.ndarray) -> np.ndarray:
    if SUAVIZAR <= 1 or len(v) < SUAVIZAR:
        return v
    pad = SUAVIZAR // 2
    return np.convolve(np.pad(v, pad, mode="edge"), np.ones(SUAVIZAR) / SUAVIZAR, mode="valid")


def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 5 or np.std(a) < 1e-9 or np.std(b) < 1e-9:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def comparar(orig: dict, ger: dict, chave: str = "abertura") -> dict:
    fim = min(orig["t"][-1], ger["t"][-1])
    grade = np.arange(0, fim + 1e-9, 1 / QPS)
    o = _suavizar(_para_grade(orig["t"], orig[chave], grade))
    g = _suavizar(_para_grade(ger["t"], ger[chave], grade))
    if not (np.isfinite(o).all() and np.isfinite(g).all()):
        return {"grade": grade, "o": o, "g": g, "pearson": None}
    max_lag = int(round(DEFASAGEM_MAX_S * QPS))
    melhor_lag, melhor_r = 0, -2.0
    for lag in range(-max_lag, max_lag + 1):
        # lag > 0: o gerado está ATRASADO (g[t + lag] corresponde a o[t])
        if lag >= 0:
            r = _pearson(o[: len(o) - lag], g[lag:])
        else:
            r = _pearson(o[-lag:], g[: len(g) + lag])
        if np.isfinite(r) and r > melhor_r:
            melhor_lag, melhor_r = lag, r
    so = float(np.std(o))
    return {
        "grade": grade,
        "o": o,
        "g": g,
        "pearson": _pearson(o, g),
        "melhor_defasagem_s": melhor_lag / QPS,
        "correlacao_na_defasagem": melhor_r if melhor_r > -2 else None,
        "razao_amplitude": float(np.std(g)) / so if so > 1e-9 else None,
        "media_original": float(np.mean(o)),
        "media_gerado": float(np.mean(g)),
    }


def veredito(
    ritmo: dict, abertura: dict, orig: dict, ger: dict
) -> tuple[str, list[str], list[str]]:
    """ritmo = comparação do jawOpen (desenho e tempo); abertura = lábios internos (quanto abre).
    Devolve (veredito, motivos, avisos)."""
    f_o, f_g = orig["fracao_rosto"], ger["fracao_rosto"]
    if min(f_o, f_g) < MIN_FRACAO_ROSTO or ritmo.get("pearson") is None:
        return "inconclusivo (rosto achado em poucos quadros)", [
            f"rosto achado em {f_o:.0%} do original e {f_g:.0%} do gerado "
            f"(mínimo {MIN_FRACAO_ROSTO:.0%}); confira se o rosto está visível e de frente"
        ], []
    avisos = []
    menor = min(orig["largura_rosto_px"], ger["largura_rosto_px"])
    if menor < ROSTO_MINIMO_CONFIAVEL:
        avisos.append(
            f"rosto pequeno ({menor:.0f} px de largura): a medida fica pouco confiável abaixo de "
            f"{ROSTO_MINIMO_CONFIAVEL} px; use um vídeo de resolução maior se puder"
        )
    motivos = []
    r, lag = ritmo["correlacao_na_defasagem"], ritmo["melhor_defasagem_s"]
    if r is None or r < MIN_CORRELACAO:
        motivos.append(
            f"a boca não segue o mesmo desenho do original (correlação {r:.2f}; "
            f"mínimo {MIN_CORRELACAO:.2f})"
        )
    if abs(lag) > MAX_DEFASAGEM_S:
        lado = "atrasada" if lag > 0 else "adiantada"
        motivos.append(f"a boca parece {lado} {abs(lag):.2f} s em relação ao original")
    amp_jaw = ritmo["razao_amplitude"]
    if amp_jaw is not None and not (JAW_AMPLITUDE_MIN <= amp_jaw <= JAW_AMPLITUDE_MAX):
        motivos.append(f"o queixo mexe {amp_jaw:.0%} do que mexe no original")
    amp = abertura.get("razao_amplitude")
    if amp is not None and amp < MIN_AMPLITUDE_LABIOS:
        motivos.append(f"a boca abre pouco: {amp:.0%} da abertura dos lábios do original")
    texto = "boca acompanha" if not motivos else "boca parada ou fora de sincronia"
    return texto, motivos, avisos


# ---------------------------------------------------------------- saídas


def grafico(pares: list[tuple[dict, str]], destino: Path, titulo: str) -> None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("Aviso: sem matplotlib, pulei o gráfico.")
        return
    pares = [(r, rotulo) for r, rotulo in pares if r and r.get("pearson") is not None]
    if not pares:
        return
    fig, eixos = plt.subplots(len(pares), 1, figsize=(11, 3.2 * len(pares)), squeeze=False)
    for eixo, (r, rotulo) in zip(eixos[:, 0], pares, strict=True):
        eixo.plot(r["grade"], r["o"], color="#1f5fbf", lw=2, label="original")
        eixo.plot(r["grade"], r["g"], color="#d9480f", lw=2, label="gerado")
        eixo.set_ylabel(rotulo, fontsize=8)
        eixo.set_xlabel("tempo (s)")
        eixo.grid(alpha=0.3)
        eixo.legend(loc="upper right", frameon=False)
        eixo.set_title(
            f"Pearson {r['pearson']:.2f} · melhor defasagem {r['melhor_defasagem_s']:+.2f} s "
            f"(r={r['correlacao_na_defasagem']:.2f}) · amplitude {r['razao_amplitude']:.2f}",
            fontsize=9,
        )
    fig.suptitle(titulo, fontsize=10)
    fig.tight_layout()
    fig.savefig(destino, dpi=110)
    plt.close(fig)


def _quadro(caminho: str, indice: int) -> np.ndarray | None:
    cap = cv2.VideoCapture(caminho)
    cap.set(cv2.CAP_PROP_POS_FRAMES, indice)
    ok, q = cap.read()
    cap.release()
    return q if ok else None


def _recorte_boca(video: dict, t: float, w: int, h: int) -> tuple[np.ndarray, str]:
    i = min(int(round(t * video["qps"])), video["quadros"] - 1)
    tela = np.full((h, w, 3), 40, np.uint8)
    caixa = video["bocas"][i]
    q = _quadro(video["caminho"], i)
    if q is None or caixa is None:
        return tela, "sem rosto"
    x0, y0, x1, y1 = caixa
    H, W = q.shape[:2]
    r = q[max(y0, 0):min(y1, H), max(x0, 0):min(x1, W)]
    if r.size:
        tela = cv2.resize(r, (w, h), interpolation=cv2.INTER_CUBIC)
    return tela, f"{video['abertura'][i]:.3f}"


def folha_bocas(orig: dict, ger: dict, destino: Path, n: int = 12) -> None:
    fim = min(orig["t"][-1], ger["t"][-1])
    instantes = np.linspace(0.05 * fim, 0.95 * fim, n)
    w, h = 220, 146
    colunas = []
    for t in instantes:
        a, ra = _recorte_boca(orig, t, w, h)
        b, rb = _recorte_boca(ger, t, w, h)
        rotulo = np.full((26, w, 3), 255, np.uint8)
        cv2.putText(rotulo, f"t={t:.2f}s", (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1)
        for img, txt in ((a, ra), (b, rb)):
            cv2.putText(img, txt, (5, h - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3)
            cv2.putText(img, txt, (5, h - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        colunas.append(np.vstack([rotulo, a, b]))
    metade = (n + 1) // 2
    blocos = [np.hstack(colunas[:metade]), np.hstack(colunas[metade:] or colunas[:1])]
    if blocos[1].shape[1] < blocos[0].shape[1]:
        falta = blocos[0].shape[1] - blocos[1].shape[1]
        blocos[1] = cv2.copyMakeBorder(blocos[1], 0, 0, 0, falta, cv2.BORDER_CONSTANT, value=255)
    legenda = np.full((30, blocos[0].shape[1], 3), 255, np.uint8)
    cv2.putText(
        legenda, "em cada coluna: em cima ORIGINAL, embaixo GERADO (numero = abertura medida)",
        (6, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1,
    )
    folha = np.vstack([legenda, blocos[0], blocos[1]])
    # imencode + write_bytes: o imwrite do OpenCV falha em caminho com acento no Windows
    destino.write_bytes(cv2.imencode(".jpg", folha, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes())


# ---------------------------------------------------------------- principal


def _limpo(res: dict) -> dict:
    return {k: v for k, v in res.items() if k not in ("grade", "o", "g")}


def main() -> None:
    ap = argparse.ArgumentParser(description="Mede se a boca do gerado acompanha a do original.")
    ap.add_argument("--original", required=True, type=Path)
    ap.add_argument("--gerado", required=True, type=Path)
    ap.add_argument("--saida", required=True, type=Path)
    ap.add_argument("--modelo-pontos", type=Path, default=None, help="face_landmarker.task")
    args = ap.parse_args()
    args.saida.mkdir(parents=True, exist_ok=True)

    medidor = Medidor(args.modelo_pontos)
    print(f"Medindo com: {medidor.metodo}")
    orig = analisar_video(medidor, args.original)
    ger = analisar_video(medidor, args.gerado)
    abertura = comparar(orig, ger, "abertura")
    # Plano C (sem MediaPipe): sem jawOpen, o ritmo sai do próprio indicador por imagem
    ritmo = comparar(orig, ger, "jaw") if medidor.modelo_pontos is not None else abertura
    texto, motivos, avisos = veredito(ritmo, abertura, orig, ger)

    campos = ("caminho", "qps", "quadros", "fracao_rosto", "largura_rosto_px")
    saida = {
        "veredito": texto,
        "motivos": motivos,
        "avisos": avisos,
        "metodo": medidor.metodo,
        "evidencia": "medida local por pontos faciais (não é julgamento por IA nem por pessoa)",
        "original": {k: orig[k] for k in campos},
        "gerado": {k: ger[k] for k in campos},
        "ritmo_jaw_open": _limpo(ritmo),
        "abertura_labios_internos": _limpo(abertura),
        "limiares": {
            "min_correlacao_na_defasagem_jaw": MIN_CORRELACAO,
            "max_defasagem_s": MAX_DEFASAGEM_S,
            "razao_amplitude_jaw": [JAW_AMPLITUDE_MIN, JAW_AMPLITUDE_MAX],
            "min_razao_amplitude_labios": MIN_AMPLITUDE_LABIOS,
            "min_fracao_rosto": MIN_FRACAO_ROSTO,
            "rosto_padrao_px": ROSTO_PADRAO,
        },
        "series_30qps": {
            nome: {
                "original": [round(float(v), 4) for v in r["o"]],
                "gerado": [round(float(v), 4) for v in r["g"]],
            }
            for nome, r in (("jaw_open", ritmo), ("abertura", abertura))
        },
    }
    (args.saida / "resultado.json").write_text(
        json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    grafico(
        [
            (ritmo, "jawOpen do MediaPipe (ritmo da fala)"),
            (abertura, "abertura dos lábios internos / distância dos olhos"),
        ],
        args.saida / "curvas.png",
        f"{args.original.name} x {args.gerado.name}",
    )
    folha_bocas(orig, ger, args.saida / "folha_bocas.jpg")

    print(
        f"Rosto achado: original {orig['fracao_rosto']:.0%} ({orig['largura_rosto_px']:.0f} px), "
        f"gerado {ger['fracao_rosto']:.0%} ({ger['largura_rosto_px']:.0f} px)"
    )
    for nome, r in (("Ritmo (jawOpen)", ritmo), ("Abertura dos lábios", abertura)):
        if r.get("pearson") is not None:
            print(
                f"{nome}: Pearson {r['pearson']:.2f} | melhor defasagem "
                f"{r['melhor_defasagem_s']:+.2f} s (correlação {r['correlacao_na_defasagem']:.2f})"
                f" | amplitude {r['razao_amplitude']:.2f}"
            )
    print(f"VEREDITO: {texto}")
    for m in motivos:
        print(f"  - {m}")
    for m in avisos:
        print(f"  aviso: {m}")
    print(f"Arquivos em {args.saida}")


if __name__ == "__main__":
    main()

"""Detector local de legenda já queimada no vídeo (defeito "legenda dupla", SPEC-006).

Pergunta: este vídeo já tem texto fixo numa mesma faixa horizontal (legenda queimada, nome
do perfil, título)? Se tiver, a nossa legenda não pode ir em cima nem encostar.

- Modelo: detector de texto PP-OCRv3 (inglês) do OpenCV Zoo, `text_detection_en_ppocrv3_
  2023may.onnx`, 2.423.490 bytes, sha256 03f550c6…6587, licença Apache-2.0 (arquivo LICENSE
  da pasta models/text_detection_ppocr, conferido em 2026-12-10). Acha CAIXAS de texto (não
  lê o texto), em qualquer alfabeto latino. Roda com `cv2.dnn`, em CPU, de graça.
- Baixado uma vez para `dados/modelos/opencv_zoo/` (fora do git), com tamanho e sha256
  conferidos, como os modelos de rosto. Primeiro uso precisa de internet.
- Sem o modelo (sem internet) o detector diz "não sei" (`achada: None`) e NUNCA inventa:
  a legenda fica onde o fundador pediu (ou na posição de sempre).
- O OpenCV no Windows não abre caminho com acento: modelo e quadros vão pela memória.

Regra (constantes com nome abaixo): amostra ~10 quadros espalhados (os que têm fala, quando
há transcrição); em cada um, marca as faixas de altura cobertas por caixas de texto; uma
faixa que aparece em pelo menos 25% dos quadros (mínimo 3) é "texto fixo"; a legenda existe
quando os quadros com texto nessas faixas são a maioria (≥ 50%).
"""

from __future__ import annotations

import math
import subprocess
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from fabrica.config import get_settings
from fabrica.media import ffmpeg, rosto

AMOSTRAS = 10
FAIXAS = 40  # a altura do quadro é dividida em 40 faixas de 2,5%
MINIMO_QUADROS_FAIXA = 0.25  # fração dos quadros em que a faixa precisa ter texto
MINIMO_QUADROS_ABSOLUTO = 3
MAIORIA = 0.5  # fração dos quadros (com fala) com texto nas faixas fixas → "já tem legenda"
ALTURA_MIN, ALTURA_MAX = 0.012, 0.16  # altura de uma caixa de texto, fração do quadro
LARGURA_MIN = 0.04  # caixa mais estreita que isso (fração da largura) é ruído
LADO_REDE = 640  # o maior lado do quadro entregue à rede (múltiplo de 32)
LARGURA_LINHA_MIN = 0.15  # linha de legenda: pelo menos 15% da largura do quadro
DESVIO_CENTRO_MAX = 0.12  # e centralizada: o meio da linha a até 12% do meio do quadro
VAO_MAX = 0.06  # palavras da mesma linha de legenda ficam coladas (até 6% da largura)

MODELO = rosto.Modelo(
    "text_detection_en_ppocrv3_2023may.onnx",
    f"{rosto._ZOO}/text_detection_ppocr/text_detection_en_ppocrv3_2023may.onnx",
    "03f550c6b406fda8bf54bd8327815f6c7e2edd98cea02348c93d879254366587",
    2_423_490,
    "Apache-2.0",
)
METODO = "PP-OCRv3 detector de texto (OpenCV Zoo, Apache-2.0) em CPU"


class TextoError(RuntimeError):
    pass


def caminho_modelo() -> Path:
    return rosto.pasta_modelos() / MODELO.arquivo


def modelo_presente() -> bool:
    return rosto._confere(caminho_modelo(), MODELO)


def garantir_modelo(*, baixar: bool = True) -> Path:
    """Caminho do modelo, baixando (uma vez) se faltar. Download público, sem chave."""
    destino = caminho_modelo()
    if rosto._confere(destino, MODELO):
        return destino
    if not baixar:
        raise TextoError(
            f"o detector de legenda ({MODELO.arquivo}) não está nesta máquina. Rode: "
            "fabrica personagem baixar-modelos (precisa de internet só na primeira vez)"
        )
    try:
        rosto._baixar(MODELO, destino)
    except rosto.RostoError:
        raise TextoError(
            f"não consegui baixar o detector de legenda {MODELO.arquivo} (o primeiro uso "
            "precisa de internet). Confira a conexão e tente de novo, ou baixe à mão de "
            f"{MODELO.url} e coloque em {destino.parent}. Sem ele, a fábrica não sabe se o "
            "vídeo já tem legenda e põe a sua na posição de sempre."
        ) from None
    return destino


@dataclass(frozen=True)
class Caixa:
    y0: float  # frações da altura do quadro
    y1: float
    x0: float  # frações da largura
    x1: float


class Detector:
    """Rede de detecção carregada uma vez (pela memória: caminho com acento)."""

    def __init__(self, modelo: Path) -> None:
        import cv2
        import numpy as np

        rede = cv2.dnn.readNetFromONNX(np.frombuffer(modelo.read_bytes(), np.uint8))
        self._modelo = cv2.dnn_TextDetectionModel_DB(rede)
        self._modelo.setBinaryThreshold(0.3)
        self._modelo.setPolygonThreshold(0.5)
        self._modelo.setUnclipRatio(2.0)
        self._modelo.setMaxCandidates(200)
        self._modelo.setInputMean((123.675, 116.28, 103.53))
        self._modelo.setInputScale(1.0 / 255.0 / np.array([0.229, 0.224, 0.225]))
        self._tamanho: tuple[int, int] | None = None
        self.versao = f"opencv {cv2.__version__} · {MODELO.arquivo}"

    def caixas(self, quadro: Any) -> list[Caixa]:
        """Caixas de texto do quadro (BGR), em frações da largura/altura."""
        h, w = quadro.shape[:2]
        tamanho = _tamanho_rede(w, h)
        if self._tamanho != tamanho:
            self._modelo.setInputSize(tamanho)
            self._tamanho = tamanho
        import cv2

        poligonos, _ = self._modelo.detect(cv2.resize(quadro, tamanho))
        rw, rh = tamanho
        achadas = []
        for p in poligonos:
            xs, ys = [pt[0] / rw for pt in p], [pt[1] / rh for pt in p]
            caixa = Caixa(
                max(0.0, min(ys)), min(1.0, max(ys)), max(0.0, min(xs)), min(1.0, max(xs))
            )
            altura, largura = caixa.y1 - caixa.y0, caixa.x1 - caixa.x0
            if ALTURA_MIN <= altura <= ALTURA_MAX and largura >= LARGURA_MIN and largura > altura:
                achadas.append(caixa)  # deitada (texto de legenda), nem pingo nem coluna
        return achadas


def linhas_de_legenda(caixas: list[Caixa]) -> list[Caixa]:
    """Junta as caixas da mesma linha e fica só com as linhas com cara de legenda.

    Legenda de rede social é uma linha CENTRALIZADA e larga (várias palavras, ou uma palavra
    grande). Texto do cenário (embalagem, quadro na parede, placa) fica num canto e é
    estreito: não conta. Medido nos vídeos do banco (ver relatório do defeito 1).
    """
    linhas: list[list[float]] = []  # [y0, y1, x0, x1]
    for c in sorted(caixas, key=lambda c: (c.y0 + c.y1) / 2):
        for linha in linhas:
            sobra = min(linha[1], c.y1) - max(linha[0], c.y0)
            vao = max(c.x0 - linha[3], linha[2] - c.x1)  # distância na horizontal
            if sobra >= 0.5 * min(linha[1] - linha[0], c.y1 - c.y0) and vao <= VAO_MAX:
                linha[:] = [min(linha[0], c.y0), max(linha[1], c.y1),
                            min(linha[2], c.x0), max(linha[3], c.x1)]  # fmt: skip
                break
        else:
            linhas.append([c.y0, c.y1, c.x0, c.x1])
    return [
        Caixa(y0, y1, x0, x1)
        for y0, y1, x0, x1 in linhas
        if x1 - x0 >= LARGURA_LINHA_MIN and abs((x0 + x1) / 2 - 0.5) <= DESVIO_CENTRO_MAX
    ]


def _tamanho_rede(w: int, h: int) -> tuple[int, int]:
    escala = LADO_REDE / max(w, h)
    return (max(32, round(w * escala / 32) * 32), max(32, round(h * escala / 32) * 32))


@lru_cache(maxsize=1)
def _detector(caminho: str) -> Detector:
    return Detector(Path(caminho))


def _instantes_com_fala(transcricao: dict[str, Any] | None) -> list[tuple[float, float]]:
    trechos = []
    for seg in (transcricao or {}).get("segmentos") or []:
        if str(seg.get("texto", "")).strip() or seg.get("palavras"):
            trechos.append((float(seg["inicio"]), float(seg["fim"])))
    return trechos


def instantes(duracao: float, transcricao: dict[str, Any] | None, amostras: int) -> list[float]:
    """Instantes espalhados; com transcrição, só dentro dos trechos com fala."""
    trechos = [(a, b) for a, b in _instantes_com_fala(transcricao) if b > a and a < duracao]
    if not trechos:
        return [duracao * (i + 0.5) / amostras for i in range(amostras)]
    total = sum(min(b, duracao) - a for a, b in trechos)
    alvos = [total * (i + 0.5) / amostras for i in range(amostras)]
    saida: list[float] = []
    for alvo in alvos:
        for a, b in trechos:
            pedaco = min(b, duracao) - a
            if alvo <= pedaco:
                saida.append(round(a + alvo, 3))
                break
            alvo -= pedaco
    return saida


def _quadro(video: Path, t: float, largura: int, altura: int) -> Any | None:
    import numpy as np

    cru = subprocess.run(
        [get_settings().tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", str(video),
         "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
        capture_output=True, check=False,
    ).stdout  # fmt: skip
    if len(cru) != largura * altura * 3:
        return None
    return np.frombuffer(cru, dtype=np.uint8).reshape(altura, largura, 3)


def agregar(caixas_por_quadro: list[list[Caixa]]) -> dict[str, Any]:
    """Decide, a partir das caixas de cada quadro, se há texto fixo e em que faixas.

    Função pura (sem rede nem vídeo): a regra inteira cabe aqui e é testada à parte.
    """
    n = len(caixas_por_quadro)
    if n == 0:
        return {"achada": None, "faixa": None, "faixas": [], "quadros_com_texto": 0,
                "quadros": 0, "motivo": "nenhum quadro lido"}  # fmt: skip
    contagem = [0] * FAIXAS
    marcas: list[set[int]] = []
    for caixas in caixas_por_quadro:
        faixas: set[int] = set()
        for c in caixas:
            faixas |= set(range(int(c.y0 * FAIXAS), min(FAIXAS, math.ceil(c.y1 * FAIXAS))))
        marcas.append(faixas)
        for f in faixas:
            contagem[f] += 1
    minimo = max(MINIMO_QUADROS_ABSOLUTO, math.ceil(MINIMO_QUADROS_FAIXA * n))
    fixas = [f for f in range(FAIXAS) if contagem[f] >= minimo]
    grupos: list[list[int]] = []
    for f in fixas:
        if grupos and f - grupos[-1][-1] <= 1:
            grupos[-1].append(f)
        else:
            grupos.append([f])
    faixas_fixas = [
        {"y0": round(g[0] / FAIXAS, 3), "y1": round((g[-1] + 1) / FAIXAS, 3),
         "quadros": max(contagem[f] for f in g)}
        for g in grupos
    ]  # fmt: skip
    conjunto = set(fixas)
    com_texto = sum(1 for m in marcas if m & conjunto)
    achada = bool(faixas_fixas) and com_texto >= MAIORIA * n
    principal = max(faixas_fixas, key=lambda f: (f["quadros"], f["y0"]), default=None)
    return {
        "achada": achada,
        "faixa": {"y0": principal["y0"], "y1": principal["y1"]} if achada and principal else None,
        "faixas": [{"y0": f["y0"], "y1": f["y1"]} for f in faixas_fixas] if achada else [],
        "quadros_com_texto": com_texto,
        "quadros": n,
    }


BAIXAR_NA_ETAPA = True  # primeiro uso baixa o modelo (os testes desligam: teste não usa a rede)


def medir(
    video: Path,
    transcricao: dict[str, Any] | None = None,
    *,
    amostras: int = AMOSTRAS,
    baixar: bool | None = None,
) -> dict[str, Any]:
    """Mede se o vídeo já tem legenda/texto fixo. Nunca levanta erro: na dúvida, "não sei".

    Devolve `{achada: True|False|None, faixa, faixas, quadros_com_texto, quadros, metodo,
    segundos, motivo?}`. `achada: None` = não deu para saber (o motivo diz por quê).
    """
    inicio = time.monotonic()
    base: dict[str, Any] = {"metodo": METODO, "com_fala": bool(_instantes_com_fala(transcricao))}
    try:
        caminho = garantir_modelo(baixar=BAIXAR_NA_ETAPA if baixar is None else baixar)
        detector = _detector(str(caminho))
    except TextoError as exc:
        return base | {"achada": None, "faixa": None, "faixas": [], "quadros_com_texto": 0,
                       "quadros": 0, "motivo": str(exc)}  # fmt: skip
    except Exception as exc:  # noqa: BLE001 — opencv sem dnn ou modelo que não carrega
        return base | {"achada": None, "faixa": None, "faixas": [], "quadros_com_texto": 0,
                       "quadros": 0, "motivo": f"detector de legenda não carregou ({exc})"}
    info = ffmpeg.probe(video)
    caixas: list[list[Caixa]] = []
    for t in instantes(info.duration, transcricao, amostras):
        quadro = _quadro(video, t, info.width, info.height)
        if quadro is not None:
            caixas.append(linhas_de_legenda(detector.caixas(quadro)))
    resultado = agregar(caixas)
    return base | resultado | {"versao": detector.versao,
                               "segundos": round(time.monotonic() - inicio, 2)}  # fmt: skip


def medir_pelo_catalogo(video: Path, transcricao: dict[str, Any] | None = None) -> dict[str, Any]:
    """Mede com o medidor que o catálogo escolher para `video.burned_text` (nunca falha)."""
    from fabrica import catalog
    from fabrica.providers import get_provider
    from fabrica.providers.base import Cap, ProviderError

    try:
        entry = catalog.choose(Cap.BURNED_TEXT)
        medidor = getattr(get_provider(entry.provider), "medir_legenda_existente", None)
        if medidor is None:
            raise ProviderError(f"{entry.provider} não sabe medir legenda existente")
    except (catalog.CatalogError, ProviderError) as exc:
        return {"achada": None, "faixa": None, "faixas": [], "quadros_com_texto": 0,
                "quadros": 0, "motivo": f"sem medidor de legenda existente: {exc}"}  # fmt: skip
    return medidor(Path(video), transcricao, medido_por=entry.id)


def medida_da_fonte(session: Any, source: Any) -> dict[str, Any] | None:
    """Medida guardada na fonte (`meta.legenda_existente`); mede UMA vez se faltar.

    Como o enquadramento: a estimativa chama a cada tecla, mas só a primeira mede. Sem o
    modelo nesta máquina não baixa nada aqui (a estimativa não usa a internet) e não guarda,
    para medir quando o modelo chegar.
    """
    meta = dict(source.meta or {})
    if "legenda_existente" in meta:
        return meta["legenda_existente"]
    if not modelo_presente():
        return None
    from fabrica import artifacts

    medida = medir_pelo_catalogo(artifacts.local_path(source.artifact))
    if medida.get("achada") is None:
        return medida
    meta["legenda_existente"] = medida
    source.meta = meta  # dicionário novo: o SQLAlchemy só grava JSON reatribuído
    return medida


def aviso_da_fonte(medida: dict[str, Any] | None, posicao: str = "auto") -> str | None:
    """Frase para a estimativa quando a fonte já tem legenda queimada (medida guardada)."""
    if not medida or not medida.get("achada"):
        return None
    faixa = medida.get("faixa") or {}
    onde = _onde(float(faixa.get("y0", 0)), float(faixa.get("y1", 0)))
    if posicao == "auto":
        return (
            f"Este vídeo já tem legenda (ou texto fixo) {onde}. A legenda nova vai para uma "
            "faixa livre, sem encostar na antiga."
        )
    return (
        f"Este vídeo já tem legenda (ou texto fixo) {onde}, e a posição da legenda nova está "
        f"fixa em '{posicao}': confira se uma não fica em cima da outra."
    )


def _onde(y0: float, y1: float) -> str:
    meio = (y0 + y1) / 2
    if meio >= 0.62:
        return "na parte de baixo"
    if meio <= 0.38:
        return "na parte de cima"
    return "no meio da tela"

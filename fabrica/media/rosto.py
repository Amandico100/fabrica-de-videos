"""Semelhança de rosto (SPEC-004): detector YuNet + reconhecedor SFace, do OpenCV Zoo, em CPU.

- Licenças conferidas no repositório oficial (opencv/opencv_zoo, arquivos LICENSE de cada
  pasta, em 2026-12-09): YuNet = MIT; SFace = Apache-2.0. O InsightFace NÃO entra (só
  pesquisa não comercial).
- Os pesos não vêm no pacote do OpenCV: são baixados uma vez para `dados/modelos/opencv_zoo/`
  (fora do git), com tamanho e sha256 conferidos. Sem internet, a mensagem diz o que fazer.
- O OpenCV no Windows não abre caminho com acento ("VÍDEOS"): os modelos e as imagens são
  lidos como bytes e entregues ao OpenCV pela memória.
- Rosto com menos de 112 px de largura não é medido (o SFace trabalha em 112×112): sai
  "não medido", nunca nota baixa.
"""

from __future__ import annotations

import hashlib
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from fabrica.config import get_settings

LIMIAR_PADRAO = 0.363  # cosseno publicado do SFace (💭 até o gabarito do D3)
LARGURA_MINIMA = 112  # px; abaixo disso o rosto não é medido
LADO_DETECCAO = 640  # a imagem é reduzida para o detector (YuNet acha rostos de até ~300 px)


class RostoError(RuntimeError):
    pass


@dataclass(frozen=True)
class Modelo:
    arquivo: str
    url: str
    sha256: str
    bytes: int
    licenca: str


_ZOO = "https://github.com/opencv/opencv_zoo/raw/main/models"
MODELOS = {
    "yunet": Modelo(
        "face_detection_yunet_2023mar.onnx",
        f"{_ZOO}/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
        232_589,
        "MIT",
    ),
    "sface": Modelo(
        "face_recognition_sface_2021dec.onnx",
        f"{_ZOO}/face_recognition_sface/face_recognition_sface_2021dec.onnx",
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
        38_696_353,
        "Apache-2.0",
    ),
}


def pasta_modelos() -> Path:
    return get_settings().data_dir / "modelos" / "opencv_zoo"


def _confere(path: Path, modelo: Modelo) -> bool:
    if not path.is_file() or path.stat().st_size != modelo.bytes:
        return False
    return hashlib.sha256(path.read_bytes()).hexdigest() == modelo.sha256


def modelos_presentes() -> bool:
    return all(_confere(pasta_modelos() / m.arquivo, m) for m in MODELOS.values())


def garantir_modelos(*, baixar: bool = True) -> dict[str, Path]:
    """Caminho de cada modelo, baixando (uma vez) o que faltar. Download público, sem chave."""
    pasta = pasta_modelos()
    caminhos: dict[str, Path] = {}
    for nome, modelo in MODELOS.items():
        destino = pasta / modelo.arquivo
        if not _confere(destino, modelo):
            if not baixar:
                raise RostoError(
                    f"o modelo de rosto {modelo.arquivo} não está nesta máquina. "
                    "Rode: fabrica personagem baixar-modelos"
                )
            _baixar(modelo, destino)
        caminhos[nome] = destino
    return caminhos


def _contexto_tls() -> ssl.SSLContext:
    """Confere o certificado pelo próprio Windows quando dá (pacote truststore): nesta máquina
    a lista de certificados do Python sozinha recusa o GitHub. A conferência nunca é desligada;
    o sha256 do arquivo é conferido de novo depois."""
    try:
        import truststore

        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:
        return ssl.create_default_context()


def _baixar(modelo: Modelo, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_suffix(".parcial")
    try:
        with urllib.request.urlopen(  # noqa: S310
            modelo.url, timeout=120, context=_contexto_tls()
        ) as resposta, parcial.open("wb") as saida:
            total = 0
            while bloco := resposta.read(1024 * 1024):
                total += len(bloco)
                if total > modelo.bytes:
                    break  # maior que o esperado: a conferência abaixo recusa
                saida.write(bloco)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        parcial.unlink(missing_ok=True)
        raise RostoError(
            f"não consegui baixar o modelo de rosto {modelo.arquivo} ({exc}). Confira a "
            "internet e tente de novo; ou baixe à mão de "
            f"{modelo.url} e coloque em {destino.parent}"
        ) from None
    if not _confere(parcial, modelo):
        parcial.unlink(missing_ok=True)
        raise RostoError(
            f"o arquivo baixado de {modelo.arquivo} não confere (tamanho ou sha256 diferentes); "
            "nada foi instalado. Tente de novo mais tarde."
        )
    parcial.replace(destino)


def _ler_imagem(path: Path) -> Any:
    import cv2
    import numpy as np

    imagem = cv2.imdecode(np.frombuffer(Path(path).read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    if imagem is None:
        raise RostoError(f"não consegui ler a imagem {Path(path).name}")
    return imagem


class Comparador:
    """Carrega YuNet e SFace uma vez; compara duas imagens pelo maior rosto de cada uma."""

    def __init__(self, caminhos: dict[str, Path]) -> None:
        import cv2
        import numpy as np

        def buffer(nome: str) -> Any:
            return np.frombuffer(caminhos[nome].read_bytes(), np.uint8)

        vazio = np.zeros(0, np.uint8)
        self._detector = cv2.FaceDetectorYN.create("onnx", buffer("yunet"), vazio, (320, 320))
        self._reconhecedor = cv2.FaceRecognizerSF.create("onnx", buffer("sface"), vazio)
        self.versao = (
            f"opencv {cv2.__version__} · {MODELOS['yunet'].arquivo} + {MODELOS['sface'].arquivo}"
        )

    def rosto(self, imagem: Any) -> Any | None:
        """Linha do YuNet (caixa, 5 pontos, confiança) do maior rosto, em pixels da imagem."""
        import cv2

        h, w = imagem.shape[:2]
        escala = min(1.0, LADO_DETECCAO / max(h, w))
        pequena = imagem
        if escala < 1:
            pequena = cv2.resize(imagem, (round(w * escala), round(h * escala)))
        self._detector.setInputSize((pequena.shape[1], pequena.shape[0]))
        _, rostos = self._detector.detect(pequena)
        if rostos is None or len(rostos) == 0:
            return None
        maior = max(rostos, key=lambda r: r[2] * r[3]).copy()
        maior[:14] /= escala
        return maior

    def assinatura(self, imagem: Any) -> tuple[Any | None, str, int]:
        """(vetor do rosto, motivo se não deu, largura do rosto em px)."""
        rosto = self.rosto(imagem)
        if rosto is None:
            return None, "nenhum rosto achado", 0
        largura = int(rosto[2])
        if largura < LARGURA_MINIMA:
            return None, f"rosto pequeno demais ({largura} px; mínimo {LARGURA_MINIMA})", largura
        recorte = self._reconhecedor.alignCrop(imagem, rosto)
        return self._reconhecedor.feature(recorte), "", largura

    def comparar(self, referencia: Path, outra: Path) -> dict[str, Any]:
        """Nota de semelhança (cosseno do SFace, de −1 a 1) entre o maior rosto de cada imagem."""
        import cv2

        inicio = time.monotonic()
        ref_vetor, ref_motivo, ref_largura = self.assinatura(_ler_imagem(referencia))
        vetor, motivo, largura = self.assinatura(_ler_imagem(outra))
        base = {"largura_rosto": largura, "largura_rosto_referencia": ref_largura}
        if ref_vetor is None:
            medida = {"medido": False, "nota": None, "motivo": f"referência: {ref_motivo}",
                      "referencia_ok": False}  # fmt: skip
        elif vetor is None:
            medida = {"medido": False, "nota": None, "motivo": motivo, "referencia_ok": True}
        else:
            nota = float(
                self._reconhecedor.match(ref_vetor, vetor, cv2.FaceRecognizerSF_FR_COSINE)
            )
            medida = {"medido": True, "nota": round(nota, 4), "motivo": "", "referencia_ok": True}
        return base | medida | {"segundos": round(time.monotonic() - inicio, 3)}


@lru_cache(maxsize=1)
def comparador() -> Comparador:
    return Comparador(garantir_modelos())


# ---------------------------------------------------------------- recorte de expressão

# Caixa do YuNet vai mais ou menos da testa ao queixo. Para caber a cabeça inteira (cabelo em
# cima, queixo e boca aberta embaixo), o recorte é quadrado, com lado = 2 x o maior lado do
# rosto, e o centro sobe 15% da altura do rosto: sobra 0,65 h acima e 0,35 h abaixo.
RECORTE_FATOR = 2.0
RECORTE_SUBIR = 0.15
RECORTE_ROSTO_MINIMO = 40  # px; rosto menor que isso não dá referência útil de expressão
RECORTE_LADO_MINIMO = 512  # px; recorte menor é ampliado para o modelo enxergar a boca


def caixa_do_recorte(
    caixa: tuple[float, float, float, float], largura: int, altura: int
) -> tuple[int, int, int, int]:
    """(x, y, lado, lado) do recorte quadrado da cabeça, sempre dentro da imagem.

    `caixa` = (x, y, w, h) do rosto em pixels. Se a janela passa da borda, ela desliza para
    dentro (não encolhe); só encolhe se for maior que a própria imagem.
    """
    x, y, w, h = caixa
    lado = round(max(w, h) * RECORTE_FATOR)
    lado = max(1, min(lado, largura, altura))
    cx, cy = x + w / 2, y + h / 2 - RECORTE_SUBIR * h
    x0 = round(cx - lado / 2)
    y0 = round(cy - lado / 2)
    x0 = min(max(0, x0), largura - lado)
    y0 = min(max(0, y0), altura - lado)
    return x0, y0, lado, lado


class Detector:
    """Só o YuNet (sem o SFace): acha o maior rosto de uma imagem."""

    def __init__(self, caminho_yunet: Path) -> None:
        import cv2
        import numpy as np

        self._detector = cv2.FaceDetectorYN.create(
            "onnx", np.frombuffer(caminho_yunet.read_bytes(), np.uint8), np.zeros(0, np.uint8),
            (320, 320),
        )
        self.versao = f"opencv {cv2.__version__} · {MODELOS['yunet'].arquivo}"

    rosto = Comparador.rosto


@lru_cache(maxsize=1)
def detector() -> Detector:
    """Detector local. Nunca baixa nada aqui: sem o modelo, avisa o que fazer."""
    modelo = MODELOS["yunet"]
    caminho = pasta_modelos() / modelo.arquivo
    if not _confere(caminho, modelo):
        raise RostoError(
            f"o detector de rosto {modelo.arquivo} não está nesta máquina. "
            "Rode: fabrica personagem baixar-modelos"
        )
    return Detector(caminho)


def recortar_expressao(imagem_path: Path, destino: Path) -> dict[str, Any]:
    """Recorta a cabeça do maior rosto de `imagem_path` em `destino` (PNG).

    Devolve a medida: {"rosto": True, caixa, recorte, ...} ou {"rosto": False, "motivo"}.
    Erro de modelo ausente sobe como RostoError (quem chama decide).
    """
    import cv2

    inicio = time.monotonic()
    imagem = _ler_imagem(imagem_path)
    det = detector()
    altura, largura = imagem.shape[:2]
    achado = det.rosto(imagem)
    base: dict[str, Any] = {"detector": det.versao}
    if achado is None:
        return base | {"rosto": False, "motivo": "nenhum rosto achado no quadro original",
                       "segundos": round(time.monotonic() - inicio, 3)}  # fmt: skip
    caixa = tuple(float(v) for v in achado[:4])
    if min(caixa[2], caixa[3]) < RECORTE_ROSTO_MINIMO:
        return base | {
            "rosto": False,
            "motivo": f"rosto pequeno demais ({int(caixa[2])} px; mínimo {RECORTE_ROSTO_MINIMO})",
            "segundos": round(time.monotonic() - inicio, 3),
        }
    x0, y0, lado, _ = caixa_do_recorte(caixa, largura, altura)  # type: ignore[arg-type]
    recorte = imagem[y0 : y0 + lado, x0 : x0 + lado]
    if lado < RECORTE_LADO_MINIMO:
        recorte = cv2.resize(recorte, (RECORTE_LADO_MINIMO, RECORTE_LADO_MINIMO),
                             interpolation=cv2.INTER_CUBIC)  # fmt: skip
    ok, dados = cv2.imencode(".png", recorte)
    if not ok:
        raise RostoError("não consegui gravar o recorte do rosto")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(dados.tobytes())
    return base | {
        "rosto": True,
        "caixa_rosto": [round(v) for v in caixa],
        "recorte": [x0, y0, lado, lado],
        "lado_salvo": max(lado, RECORTE_LADO_MINIMO),
        "confianca": round(float(achado[14]), 3),
        "segundos": round(time.monotonic() - inicio, 3),
    }

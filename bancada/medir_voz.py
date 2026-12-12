# ruff: noqa: E501
"""Bancada: mede vozes (limpeza, banda e acerto de palavras), local e grátis.

Para cada arquivo de áudio:
- duração e taxa de amostragem;
- HNR (relação harmônico-ruído, Praat "cc", só quadros com voz): maior = voz mais limpa; voz rouca ou soprosa cai;
- CPPS (proeminência do pico cepstral suavizada, Praat): a medida clássica de rouquidão/soprosidade; maior = mais limpa;
- jitter e shimmer locais (Praat): irregularidade de tom e de volume; maiores = voz mais "falhada";
- banda útil: frequência abaixo da qual estão 99,5% da energia (arquivo todo), e fração de energia acima de 8 kHz;
- (opcional) transcrição pelo Whisper local (faster-whisper) e taxa de palavras erradas (WER) contra o texto.

Uso (Git Bash):
    python -m uv run --extra bancada --with praat-parselmouth --with soundfile --with numpy \
        python bancada/medir_voz.py nome1=arq1.wav[@texto.txt] nome2=arq2.mp3 ... --saida medidas.json [--whisper large-v3]

Normalização do WER: minúsculas, sem acento, sem pontuação, hífen vira espaço, números por extenso
(0 a 100 e centenas redondas), "pra"/"pro" = "para"/"para o", "tá" = "esta", "tô" = "estou".
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path

import numpy as np
import soundfile as sf

UNID = "zero um dois tres quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove".split()
DEZ = {2: "vinte", 3: "trinta", 4: "quarenta", 5: "cinquenta", 6: "sessenta", 7: "setenta", 8: "oitenta", 9: "noventa"}
CENT = {100: "cem", 200: "duzentos", 300: "trezentos", 400: "quatrocentos", 500: "quinhentos", 1000: "mil"}
TROCAS = {"pra": "para", "pro": "para o", "ta": "esta", "to": "estou", "catorze": "quatorze", "ok": "ok"}


def por_extenso(n: int) -> str:
    if n < 20:
        return UNID[n]
    if n < 100:
        d, u = divmod(n, 10)
        return DEZ[d] + ("" if u == 0 else " e " + UNID[u])
    return CENT.get(n, str(n))


def normalizar(t: str) -> list[str]:
    t = t.lower().replace("-", " ")
    t = re.sub(r"\d+", lambda m: " " + por_extenso(int(m.group())) + " ", t)
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    t = re.sub(r"[^a-z ]", " ", t)
    out: list[str] = []
    for w in t.split():
        out.extend(TROCAS.get(w, w).split())
    return out


def wer(ref: list[str], hip: list[str]) -> float:
    d = list(range(len(hip) + 1))
    for i in range(1, len(ref) + 1):
        ant, d[0] = d[0], i
        for j in range(1, len(hip) + 1):
            atual = d[j]
            d[j] = min(d[j] + 1, d[j - 1] + 1, ant + (ref[i - 1] != hip[j - 1]))
            ant = atual
    return d[len(hip)] / max(1, len(ref))


def carregar(caminho: Path) -> tuple[np.ndarray, int]:
    try:
        x, sr = sf.read(str(caminho), dtype="float32", always_2d=True)
    except Exception:  # noqa: BLE001  (mp3 etc.: converte com ffmpeg para wav temporário)
        tmp = Path(tempfile.gettempdir()) / "fabrica_medir_voz.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(caminho), "-c:a", "pcm_f32le", str(tmp)], check=True)
        x, sr = sf.read(str(tmp), dtype="float32", always_2d=True)
    return x.mean(axis=1), sr


def medir_praat(x: np.ndarray, sr: int) -> dict:
    import parselmouth
    from parselmouth.praat import call

    s = parselmouth.Sound(x.astype(np.float64), sampling_frequency=sr)
    h = s.to_harmonicity_cc(time_step=0.01, minimum_pitch=75, silence_threshold=0.1, periods_per_window=1.0)
    v = h.values[h.values > -200]
    pp = call(s, "To PointProcess (periodic, cc)", 75, 500)
    jitter = call(pp, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3)
    shimmer = call([s, pp], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6)
    s16 = s.resample(16000) if sr != 16000 else s  # CPPS em 16 kHz: mesma régua para todos os arquivos
    pc = call(s16, "To PowerCepstrogram", 60, 0.002, 5000, 50)
    cpps = call(pc, "Get CPPS", "yes", 0.02, 0.0005, 60, 330, 0.05, "Parabolic", 0.001, 0.05, "Exponential decay", "Robust")
    f0 = s.to_pitch_cc(time_step=0.01, pitch_floor=75, pitch_ceiling=500)
    f0v = f0.selected_array["frequency"]
    f0v = f0v[f0v > 0]
    return {"hnr_db": round(float(v.mean()), 2) if v.size else None, "cpps_db": round(float(cpps), 2),
            "jitter_pct": round(float(jitter) * 100, 2), "shimmer_pct": round(float(shimmer) * 100, 2),
            "f0_mediana_hz": round(float(np.median(f0v)), 1) if f0v.size else None,
            "quadros_com_voz_pct": round(100 * v.size / max(1, h.values.size), 1)}


def medir_banda(x: np.ndarray, sr: int) -> dict:
    n = 2048
    if x.size < n:
        return {}
    quadros = np.lib.stride_tricks.sliding_window_view(x, n)[::512] * np.hanning(n)
    esp = (np.abs(np.fft.rfft(quadros, axis=1)) ** 2).sum(axis=0)
    f = np.fft.rfftfreq(n, 1 / sr)
    acum = np.cumsum(esp) / esp.sum()
    return {"banda_995_hz": int(f[np.searchsorted(acum, 0.995)]),
            "energia_acima_8k_pct": round(float(100 * esp[f >= 8000].sum() / esp.sum()), 3)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("itens", nargs="+", help="nome=arquivo[@texto.txt]")
    ap.add_argument("--saida", type=Path, required=True)
    ap.add_argument("--whisper", default="", help="modelo do faster-whisper (ex.: large-v3); vazio = sem transcrição")
    a = ap.parse_args()
    modelo = None
    if a.whisper:
        from faster_whisper import WhisperModel
        modelo = WhisperModel(a.whisper, device="cpu", compute_type="int8")
    res: dict = {}
    for item in a.itens:
        nome, _, resto = item.partition("=")
        arq, _, txt = resto.partition("@")
        x, sr = carregar(Path(arq))
        r: dict = {"arquivo": arq, "sr": sr, "duracao_s": round(x.size / sr, 3)}
        r.update(medir_praat(x, sr))
        r.update(medir_banda(x, sr))
        if modelo is not None:
            segs, _ = modelo.transcribe(arq, language="pt", beam_size=5, vad_filter=False)
            r["transcricao"] = " ".join(s.text.strip() for s in segs)
            if txt:
                ref = Path(txt).read_text(encoding="utf-8")
                r["wer"] = round(wer(normalizar(ref), normalizar(r["transcricao"])), 4)
        res[nome] = r
        print(nome, json.dumps(r, ensure_ascii=False), flush=True)
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    a.saida.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()

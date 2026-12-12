# ruff: noqa: E501
"""Medidas locais e grátis de uma gravação de voz (nesta máquina, sem rede, sem IA).

Porte de `bancada/medir_voz.py` (prova 22, P3) para o motor, sem depender da bancada:

- **banda útil**: frequência abaixo da qual estão 99,5% da energia, e a fração de energia acima
  de 4 kHz e de 8 kHz. Gravação "abafada" (áudio de telefone, celular longe da boca) quase não
  tem energia acima de ~4 kHz. Na prova 22 a fala do dono gravada no celular tinha banda de
  1.701 Hz e a troca de voz saiu abafada também; as vozes limpas ficaram entre 7.000 e 11.000 Hz.
- **CPPS** (proeminência do pico cepstral suavizada): a medida clássica de rouquidão e
  soprosidade; maior = voz mais limpa. Com o `parselmouth` instalado sai a conta do Praat (a
  mesma da prova). Sem ele, uma conta própria em numpy que segue o mesmo caminho do Praat
  (cepstro de potência em 16 kHz, pico entre 60 e 330 Hz, reta de tendência, suavização no tempo
  e na quefrência): os números não batem com o Praat (diferença de -1,1 a +2 dB nos arquivos da
  prova 22), mas a ORDEM entre tomadas da mesma voz é o que interessa para escolher a mais limpa.
  O campo `cpps_metodo` diz qual das duas mediu.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from fabrica.config import get_settings

# Gravação abafada: menos de 0,3% da energia acima de 4 kHz ou banda útil abaixo de 3 kHz.
# Calibrado nos arquivos da prova 22 (medidos aqui): fala do dono no celular 0,08% e 1.744 Hz;
# troca de voz com ela como alvo 0,16% e 1.701 Hz; vozes limpas (George, VoxCPM2, Seed-VC 44 kHz)
# de 1,0% a 7,2% e de 4.900 a 10.900 Hz.
ABAFADA_ACIMA_4K_PCT = 0.3
ABAFADA_BANDA_HZ = 3000
BANDA_BOA_HZ = 7000  # piso de banda do critério da prova 22 (voz de 22 kHz abafada fica abaixo)
# Curta: a troca de voz e a clonagem pegam a cor da voz da amostra; abaixo disto ela fica pobre.
CURTA_S = 8.0
IDEAL_S = (10.0, 30.0)

AVISO_ABAFADA = (
    "esta gravação está abafada, como áudio de telefone; a voz vai sair abafada também. Grave "
    "num lugar silencioso, perto do microfone, ou use uma voz criada pela fábrica"
)
AVISO_CURTA = (
    "esta gravação é curta ({:.0f} s): a voz copiada fica pobre. O ideal é 10 a 30 s de fala "
    "limpa, sem música"
)


def _carregar(caminho: Path, taxa: int):
    """Áudio mono em float32 na taxa pedida (o ffmpeg converte qualquer formato)."""
    import numpy as np

    cru = subprocess.run(
        [get_settings().tool("ffmpeg"), "-v", "error", "-i", str(caminho), "-vn", "-ac", "1",
         "-ar", str(taxa), "-f", "f32le", "-"],
        capture_output=True, check=True, timeout=300,
    ).stdout  # fmt: skip
    return np.frombuffer(cru[: len(cru) // 4 * 4], dtype=np.float32).astype(np.float64)


def medir_banda(x, taxa: int) -> dict[str, Any]:
    """Banda útil (99,5% da energia) e fração de energia acima de 4 kHz e de 8 kHz."""
    import numpy as np

    n = 2048
    if x.size < n:
        return {}
    quadros = np.lib.stride_tricks.sliding_window_view(x, n)[::512] * np.hanning(n)
    esp = (np.abs(np.fft.rfft(quadros, axis=1)) ** 2).sum(axis=0)
    total = float(esp.sum())
    if total <= 0:
        return {"banda_995_hz": 0, "energia_acima_4k_pct": 0.0, "energia_acima_8k_pct": 0.0}
    f = np.fft.rfftfreq(n, 1 / taxa)
    acum = np.cumsum(esp) / total
    return {
        "banda_995_hz": int(f[min(int(np.searchsorted(acum, 0.995)), f.size - 1)]),
        "energia_acima_4k_pct": round(float(100 * esp[f >= 4000].sum() / total), 3),
        "energia_acima_8k_pct": round(float(100 * esp[f >= 8000].sum() / total), 3),
    }


def _cpps_praat(caminho: Path) -> float | None:
    """CPPS pelo Praat (mesmos parâmetros da prova 22), se o parselmouth estiver instalado."""
    try:
        import parselmouth
        from parselmouth.praat import call
    except ImportError:
        return None
    x = _carregar(caminho, 16000)
    s = parselmouth.Sound(x, sampling_frequency=16000)
    pc = call(s, "To PowerCepstrogram", 60, 0.002, 5000, 50)
    return float(call(pc, "Get CPPS", "yes", 0.02, 0.0005, 60, 330, 0.05, "Parabolic", 0.001,
                      0.05, "Exponential decay", "Robust"))  # fmt: skip


def cpps_aproximado(x, taxa: int = 16000) -> float | None:
    """CPPS em numpy (aproximação do Praat): média do pico cepstral sobre a reta de tendência,
    só nos quadros com voz (até 30 dB abaixo do quadro mais forte)."""
    import numpy as np

    janela = int(0.04 * taxa)  # 40 ms (pega 2 períodos a 60 Hz)
    passo = int(0.01 * taxa)
    if x.size < janela * 3:
        return None
    nfft = 1 << (janela * 2 - 1).bit_length()
    quadros = np.lib.stride_tricks.sliding_window_view(x, janela)[::passo]
    energia = 10 * np.log10((quadros**2).mean(axis=1) + 1e-12)
    com_voz = energia > energia.max() - 30
    if com_voz.sum() < 3:
        return None
    quadros = quadros[com_voz] * np.hanning(janela)
    espectro_db = 10 * np.log10(np.abs(np.fft.rfft(quadros, n=nfft, axis=1)) ** 2 + 1e-12)
    cep = np.abs(np.fft.irfft(espectro_db, axis=1)) ** 2
    cep_db = 10 * np.log10(cep + 1e-12)
    # suavização: 3 quadros no tempo (~0,02 s) e ~0,5 ms na quefrência (como o Praat)
    k = max(1, int(0.0005 * taxa))
    nucleo = np.ones(k) / k
    cep_db = np.apply_along_axis(lambda v: np.convolve(v, nucleo, mode="same"), 1, cep_db)
    if cep_db.shape[0] >= 3:
        cep_db = (cep_db[:-2] + cep_db[1:-1] + cep_db[2:]) / 3
    q = np.arange(cep_db.shape[1]) / taxa
    faixa = (q >= 1 / 330) & (q <= 1 / 60)
    tendencia = (q >= 0.001) & (q <= 0.05)
    a, b = np.polyfit(q[tendencia], cep_db[:, tendencia].T, 1)  # uma reta por quadro
    idx = np.flatnonzero(faixa)
    pico = idx[np.argmax(cep_db[:, faixa], axis=1)]
    linhas = np.arange(cep_db.shape[0])
    proeminencia = cep_db[linhas, pico] - (a * q[pico] + b)
    return float(np.mean(proeminencia))


def medir(caminho: Path) -> dict[str, Any]:
    """Duração, banda e CPPS de um arquivo de áudio. Nunca levanta: sem conseguir, `medido` False."""
    try:
        x = _carregar(caminho, 44100)
        r: dict[str, Any] = {"medido": True, "duracao_s": round(x.size / 44100, 3)}
        r.update(medir_banda(x, 44100))
        praat = _cpps_praat(caminho)
        if praat is not None:
            r |= {"cpps_db": round(praat, 2), "cpps_metodo": "Praat (parselmouth), como na prova 22"}
        else:
            aprox = cpps_aproximado(_carregar(caminho, 16000))
            r |= {"cpps_db": round(aprox, 2) if aprox is not None else None,
                  "cpps_metodo": "aproximado (numpy): serve para comparar tomadas, não com o Praat"}  # fmt: skip
        return r
    except Exception as exc:  # noqa: BLE001 - medida é alerta, nunca trava
        return {"medido": False, "motivo": f"não consegui medir o áudio: {exc}"}


def conferir_alvo(caminho: Path, medidas: dict[str, Any] | None = None) -> dict[str, Any]:
    """Conferência grátis da amostra de voz ANTES de gastar placa: abafada? curta?

    Não bloqueia nada: devolve `avisos` (português claro) e `aviso` (todos numa frase, ou None).
    """
    m = medidas if medidas is not None else medir(caminho)
    r: dict[str, Any] = {"medidas": m, "abafada": False, "curta": False, "avisos": []}
    if not m.get("medido"):
        r["aviso"] = None
        return r
    acima = m.get("energia_acima_4k_pct")
    banda = m.get("banda_995_hz")
    if (acima is not None and acima < ABAFADA_ACIMA_4K_PCT) or (
        banda is not None and banda < ABAFADA_BANDA_HZ
    ):
        r["abafada"] = True
        r["avisos"].append(AVISO_ABAFADA)
    if m.get("duracao_s", 0) < CURTA_S:
        r["curta"] = True
        r["avisos"].append(AVISO_CURTA.format(m.get("duracao_s", 0)))
    r["aviso"] = ("Atenção: " + "; ".join(r["avisos"]) + ".") if r["avisos"] else None
    return r


def escolher_mais_limpa(medidas: dict[str, dict[str, Any]]) -> str | None:
    """A tomada de maior CPPS (empate: maior banda), entre as de banda útil >= 7 kHz (o piso
    do critério da prova 22) quando houver alguma; senão entre todas as medidas. Nada medido:
    a primeira."""
    validas = {k: v for k, v in medidas.items() if v.get("medido") and v.get("cpps_db") is not None}
    if not validas:
        return next(iter(medidas), None)
    largas = {k: v for k, v in validas.items() if v.get("banda_995_hz", 0) >= BANDA_BOA_HZ}
    pool = largas or validas
    return max(pool, key=lambda k: (pool[k]["cpps_db"], pool[k].get("banda_995_hz", 0)))


# ---------------------------------------------------------------- gravação de origem (fala para fala)
#
# Na narração a partir de uma gravação, a fábrica troca só o timbre (Seed-VC 44 kHz); ritmo,
# emoção e respiração vêm da gravação. Então a gravação precisa ser limpa: abafada sai abafada,
# ruído de fundo vira ruído convertido (o modelo "canta" o ruído na voz do personagem).

GRAVACAO_CURTA_S = 1.5
GRAVACAO_LONGA_S = 600.0
RUIDOSA_DB = 20.0  # distância entre a fala (quadros fortes) e o fundo (quadros fracos)

AVISO_RUIDOSA = (
    "esta gravação tem ruído de fundo ({:.0f} dB entre a fala e o fundo; o bom é mais de 20): o "
    "ruído entra na voz convertida. Grave de novo num lugar silencioso, sem ventilador, TV ou rua"
)
AVISO_GRAVACAO_CURTA = "esta gravação tem só {:.1f} s: grave a frase inteira (de 2 s a 10 min)"
AVISO_GRAVACAO_LONGA = "esta gravação tem {:.0f} min: divida em partes de até 10 min"
AVISO_GRAVACAO_ABAFADA = (
    "esta gravação está abafada, como áudio de telefone; a voz convertida vai sair abafada também. "
    "Grave num lugar silencioso, com o celular perto da boca (um palmo)"
)


def medir_ruido(x, taxa: int = 16000) -> float | None:
    """Fala menos fundo, em dB: quadros fortes (percentil 90) contra fracos (percentil 10)."""
    import numpy as np

    janela = int(0.03 * taxa)
    if x.size < janela * 10:
        return None
    quadros = np.lib.stride_tricks.sliding_window_view(x, janela)[:: janela // 2]
    rms_db = 10 * np.log10((quadros**2).mean(axis=1) + 1e-12)
    return float(np.percentile(rms_db, 90) - np.percentile(rms_db, 10))


def conferir_gravacao(caminho: Path) -> dict[str, Any]:
    """Conferência grátis da GRAVAÇÃO de origem antes de gastar: abafada, ruidosa, curta, longa.
    Não bloqueia: devolve `avisos` e `aviso` (todos numa frase, ou None)."""
    m = medir(caminho)
    r: dict[str, Any] = {"medidas": m, "abafada": False, "ruidosa": False, "curta": False,
                         "longa": False, "avisos": []}  # fmt: skip
    if not m.get("medido"):
        r["aviso"] = None
        return r
    try:
        snr = medir_ruido(_carregar(caminho, 16000))
    except Exception:  # noqa: BLE001
        snr = None
    if snr is not None:
        m["fala_menos_fundo_db"] = round(snr, 1)
    acima, banda = m.get("energia_acima_4k_pct"), m.get("banda_995_hz")
    if (acima is not None and acima < ABAFADA_ACIMA_4K_PCT) or (banda is not None and banda < ABAFADA_BANDA_HZ):
        r["abafada"] = True
        r["avisos"].append(AVISO_GRAVACAO_ABAFADA)
    if snr is not None and snr < RUIDOSA_DB:
        r["ruidosa"] = True
        r["avisos"].append(AVISO_RUIDOSA.format(snr))
    dur = float(m.get("duracao_s") or 0)
    if dur < GRAVACAO_CURTA_S:
        r["curta"] = True
        r["avisos"].append(AVISO_GRAVACAO_CURTA.format(dur))
    if dur > GRAVACAO_LONGA_S:
        r["longa"] = True
        r["avisos"].append(AVISO_GRAVACAO_LONGA.format(dur / 60))
    r["aviso"] = ("Atenção: " + "; ".join(r["avisos"]) + ".") if r["avisos"] else None
    return r

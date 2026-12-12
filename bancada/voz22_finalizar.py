# ruff: noqa: E501
"""Prova 22 (P3), parte local e grátis: mede as vozes que voltaram da placa, escolhe a melhor tomada de cada voz,
aplica o critério escrito antes (criterio.md) e monta o teste cego para o dono ouvir no celular.

Entradas: dados/insumos/prova22/bruto/*.wav (+ *_tempos.json, semelhanca.json, sessao.json), regua/eleven_t*.mp3.
Saídas em dados/insumos/prova22/:
  medidas_p3a.json, medidas_p3b.json        números de cada arquivo e de cada voz
  teste_cego/voz_A.mp3 ...                  t1 + t2 de cada voz, volume igualado (-16 LUFS)
  teste_cego/teste_cego_vozes.mp4           tela preta com a letra grande, uma voz depois da outra
  teste_cego/gabarito.md                    qual letra é qual (separado: não abrir antes de ouvir)
  teste_cego_p3b/...                        o mesmo para "antes / depois" da troca de voz
Uso (Git Bash, ffmpeg no PATH):
    python -m uv run --extra bancada --with praat-parselmouth --with soundfile --with numpy --with pillow \
        python bancada/voz22_finalizar.py [--whisper large-v3]
"""

from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "bancada"))
import medir_voz as mv  # noqa: E402

P = RAIZ / "dados" / "insumos" / "prova22"
BR = P / "bruto"
FAMILIAS = {  # nome no gabarito -> prefixo dos arquivos
    "VoxCPM2 (clonagem completa da voz desenhada)": "vox_clone",
    "VoxCPM2 (só descrição, sem referência)": "vox_design",
    "Qwen3-TTS VoiceDesign (descrição)": "qwen_design",
    "Qwen3-TTS Base (clonagem da voz desenhada)": "qwen_clone",
    "MOSS-TTS 8B (clonagem da voz desenhada)": "moss_clone",
    "ZONOS3-Mini (clonagem da voz desenhada)": "zonos_clone",
    "ZONOS3-Mini (voz pronta Thiago)": "zonos_thiago",
}
LICENCAS = {"vox": "Apache-2.0 (cartão openbmb/VoxCPM2: 'free for commercial use')",
            "qwen": "Apache-2.0 (cartões Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign e -Base)",
            "moss": "Apache-2.0 (cartão OpenMOSS-Team/MOSS-TTS)",
            "zonos": "Apache-2.0 nos pesos (cartão Zyphra/ZONOS3-Mini); código MIT"}
REGUA = "ElevenLabs multilíngue v2, voz George (régua paga)"


def ff(*a: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)


PRAAT = json.loads((P / "medidas_praat.json").read_text(encoding="utf-8")) if (P / "medidas_praat.json").exists() else {}
TRANSC = json.loads((P / "whisper.json").read_text(encoding="utf-8")) if (P / "whisper.json").exists() else {}


def medir(nome: str, arq: Path, texto: str | None, modelo) -> dict:
    if arq.stem in PRAAT:  # medida já feita (medir_voz.py, mesma função)
        r = dict(PRAAT[arq.stem])
    else:
        x, sr = mv.carregar(arq)
        r = {"arquivo": str(arq), "sr": sr, "duracao_s": round(x.size / sr, 3)}
        r.update(mv.medir_praat(x, sr))
        r.update(mv.medir_banda(x, sr))
    if texto is not None and arq.stem in TRANSC:  # Whisper large-v3 rodado no processador da placa (whisper22.py)
        r["transcricao"] = TRANSC[arq.stem]["transcricao"]
        r["wer"] = round(mv.wer(mv.normalizar(texto), mv.normalizar(r["transcricao"])), 4)
    elif modelo is not None and texto is not None:
        segs, _ = modelo.transcribe(str(arq), language="pt", beam_size=5)
        r["transcricao"] = " ".join(s.text.strip() for s in segs)
        r["wer"] = round(mv.wer(mv.normalizar(texto), mv.normalizar(r["transcricao"])), 4)
    print(nome, json.dumps({k: v for k, v in r.items() if k != "arquivo"}, ensure_ascii=False), flush=True)
    return r


def letreiro(letra: str, destino: Path, sub: str = "") -> None:
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1080, 1920), "black")
    d = ImageDraw.Draw(img)
    f1 = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 520)
    f2 = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 70)
    d.text((540, 900), letra, font=f1, fill="white", anchor="mm")
    d.text((540, 1300), sub or f"Voz {letra}", font=f2, fill=(180, 180, 180), anchor="mm")
    img.save(destino)


def montar_teste(itens: list[tuple[str, list[Path]]], pasta: Path, titulo: str, semente: int, rotulo: str) -> list[tuple[str, str]]:
    """itens = [(nome real, [arquivos de áudio na ordem])]. Embaralha, grava voz_<L>.mp3, o mp4 e devolve [(letra, nome)]."""
    pasta.mkdir(parents=True, exist_ok=True)
    ordem = itens[:]
    random.Random(semente).shuffle(ordem)
    letras = []
    partes_mp4 = []
    for i, (nome, arqs) in enumerate(ordem):
        L = "ABCDEFGHIJKLMNOP"[i]
        entradas: list[str] = []
        for a in arqs:
            entradas += ["-i", str(a)]
        n = len(arqs)
        filtro = "".join(f"[{k}:a]aresample=44100,aformat=channel_layouts=mono,apad=pad_dur=0.7[a{k}];" for k in range(n))
        filtro += "".join(f"[a{k}]" for k in range(n)) + f"concat=n={n}:v=0:a=1,loudnorm=I=-16:TP=-1.5:LRA=11[s]"
        wav = pasta / f"{rotulo}_{L}.wav"
        ff(*entradas, "-filter_complex", filtro, "-map", "[s]", "-ar", "44100", "-ac", "1", str(wav))
        ff("-i", str(wav), "-c:a", "libmp3lame", "-b:a", "160k", str(pasta / f"{rotulo}_{L}.mp3"))
        png = pasta / f"_letra_{L}.png"
        letreiro(L, png, f"{titulo} {L}")
        seg = pasta / f"_seg_{L}.mp4"
        ff("-loop", "1", "-framerate", "25", "-i", str(png), "-i", str(wav), "-af", "apad=pad_dur=1.0", "-shortest",
           "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", str(seg))
        partes_mp4.append(seg)
        letras.append((L, nome))
    lista = pasta / "_lista.txt"
    lista.write_text("".join(f"file '{p.as_posix()}'\n" for p in partes_mp4), encoding="utf-8")
    ff("-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(pasta / f"teste_cego_{rotulo}s.mp4"))
    for p in pasta.glob("_*"):
        p.unlink()
    for w in pasta.glob(f"{rotulo}_*.wav"):
        w.unlink()
    return letras


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--whisper", default="")
    ap.add_argument("--so-montar", action="store_true", help="reaproveita medidas_p3a.json/medidas_p3b.json")
    a = ap.parse_args()
    tx = json.loads((P / "textos.json").read_text(encoding="utf-8"))
    crit = json.loads((P / "criterio_numeros.json").read_text(encoding="utf-8"))
    sess = json.loads((P / "sessao.json").read_text(encoding="utf-8")) if (P / "sessao.json").exists() else {}
    preco_h = sess.get("preco_h") or 0.0
    sem = json.loads((BR / "semelhanca.json").read_text(encoding="utf-8")) if (BR / "semelhanca.json").exists() else {}
    modelo = None
    if not a.so_montar and a.whisper:
        from faster_whisper import WhisperModel
        modelo = WhisperModel(a.whisper, device="cpu", compute_type="int8")

    # ---------------------------------------------------------------- P3a
    if a.so_montar:
        m3a = json.loads((P / "medidas_p3a.json").read_text(encoding="utf-8"))
    else:
        m3a = {"arquivos": {}, "vozes": {}}
        for t in ("t1", "t2"):
            m3a["arquivos"][f"eleven_{t}"] = medir(f"eleven_{t}", P / "regua" / f"eleven_{t}.mp3", tx[t], modelo)
        for pref in FAMILIAS.values():
            for t in ("t1", "t2"):
                for k in (1, 2):
                    f = BR / f"{pref}_{t}_{k}.wav"
                    if f.exists():
                        m3a["arquivos"][f.stem] = medir(f.stem, f, tx[t], modelo)
        (P / "medidas_p3a.json").write_text(json.dumps(m3a, indent=1, ensure_ascii=False), encoding="utf-8")
    arqs = m3a["arquivos"]
    regua = {k: sum(arqs[f"eleven_{t}"][k] for t in ("t1", "t2")) / 2 for k in ("hnr_db", "cpps_db", "banda_995_hz")}
    m3a["regua"] = regua
    vozes: dict = {}
    for nome, pref in FAMILIAS.items():
        escolha = {}
        for t in ("t1", "t2"):
            cands = [arqs[f"{pref}_{t}_{k}"] | {"id": f"{pref}_{t}_{k}"} for k in (1, 2) if f"{pref}_{t}_{k}" in arqs]
            if cands:
                escolha[t] = min(cands, key=lambda c: (c.get("wer", 1), -c["cpps_db"]))
        if len(escolha) < 2:
            continue
        ftempos = BR / f"{'zonos' if pref.startswith('zonos') else pref}_tempos.json"
        tempos = json.loads(ftempos.read_text()) if ftempos.exists() else {}
        gen = [v for k, v in tempos.items() if k.startswith(pref) and isinstance(v, dict)]
        rtf = sum(g["segundos_geracao"] for g in gen) / max(1e-6, sum(g["duracao_audio_s"] for g in gen)) if gen else None
        v = {"prefixo": pref, "tomadas": {t: escolha[t]["id"] for t in escolha},
             "wer_medio": round((escolha["t1"]["wer"] + escolha["t2"]["wer"]) / 2, 4), "wer_max": max(escolha["t1"]["wer"], escolha["t2"]["wer"]),
             "hnr_db": round((escolha["t1"]["hnr_db"] + escolha["t2"]["hnr_db"]) / 2, 2),
             "cpps_db": round((escolha["t1"]["cpps_db"] + escolha["t2"]["cpps_db"]) / 2, 2),
             "banda_995_hz": int((escolha["t1"]["banda_995_hz"] + escolha["t2"]["banda_995_hz"]) / 2),
             "jitter_pct": round((escolha["t1"]["jitter_pct"] + escolha["t2"]["jitter_pct"]) / 2, 2),
             "shimmer_pct": round((escolha["t1"]["shimmer_pct"] + escolha["t2"]["shimmer_pct"]) / 2, 2),
             "tempo_de_calculo_por_s_de_audio": round(rtf, 3) if rtf else None,
             "licenca": LICENCAS[pref.split("_")[0]]}
        if rtf and preco_h:
            v["custo_usd_por_min_audio"] = round(rtf * preco_h / 60, 5)  # rtf = min de placa por min de áudio; × US$/h ÷ 60
            v["custo_usd_por_min_audio_com_2_tomadas"] = round(2 * rtf * preco_h / 60, 5)
            v["custo_brl_por_min_audio"] = round(rtf * preco_h / 60 * crit["cambio"], 4)
        clones = sem.get("clones", {})
        sims = [clones[escolha[t]["id"]] for t in escolha if escolha[t]["id"] in clones]
        if sims:
            v["semelhanca_com_a_referencia"] = round(sum(sims) / len(sims), 3)
        ok1 = v["wer_max"] <= crit["wer_max"]
        ok2 = v["hnr_db"] >= regua["hnr_db"] - crit["hnr_margem_db"] and v["cpps_db"] >= regua["cpps_db"] - crit["cpps_margem_db"] and v["banda_995_hz"] >= crit["banda_min_hz"]
        v["passa"] = {"1_palavras": ok1, "2_limpeza": ok2, "3_licenca": True, "4_custo_calculado": "custo_usd_por_min_audio" in v}
        v["aprovada"] = all(v["passa"].values())
        vozes[nome] = v
    m3a["vozes"] = vozes
    (P / "medidas_p3a.json").write_text(json.dumps(m3a, indent=1, ensure_ascii=False), encoding="utf-8")
    itens = [(REGUA, [P / "regua" / "eleven_t1.mp3", P / "regua" / "eleven_t2.mp3"])]
    for nome, v in vozes.items():
        itens.append((nome, [BR / f"{v['tomadas']['t1']}.wav", BR / f"{v['tomadas']['t2']}.wav"]))
    letras = montar_teste(itens, P / "teste_cego", "Voz", 22, "voz")
    (P / "teste_cego" / "teste_cego_vozs.mp4").replace(P / "teste_cego" / "teste_cego_vozes.mp4")
    gab = ["# Gabarito do teste cego de vozes (P3a) — só abrir DEPOIS de ouvir", "",
           "Mesmo texto em todas (fala de vendedor + fala de especialista), volume igualado.", "",
           "| Letra | Voz | Palavras erradas (Whisper) | Limpeza HNR / CPPS (dB) | Passa no critério? |", "|---|---|---|---|---|"]
    for L, nome in letras:
        if nome == REGUA:
            e = arqs
            gab.append(f"| {L} | {nome} | {round(100 * (e['eleven_t1']['wer'] + e['eleven_t2']['wer']) / 2, 1)}% | {regua['hnr_db']:.1f} / {regua['cpps_db']:.1f} | régua |")
        else:
            v = vozes[nome]
            gab.append(f"| {L} | {nome} | {round(100 * v['wer_medio'], 1)}% | {v['hnr_db']:.1f} / {v['cpps_db']:.1f} | {'sim' if v['aprovada'] else 'não'} |")
    (P / "teste_cego" / "gabarito.md").write_text("\n".join(gab) + "\n", encoding="utf-8")

    # ---------------------------------------------------------------- P3b
    antes = RAIZ / "dados" / "insumos" / "prova19" / "voz" / "renan30_voz_ia.wav"
    variantes = {"antes (rodada 4: 22 kHz, 30 passos, cfg 0,7, alvo George)": antes}
    for f, rot in (("vc44_george", "depois: 44 kHz + tom automático + 50 passos + cfg 0,5, alvo George"),
                   ("vc44_vox", "depois: 44 kHz + tom automático + 50 passos, alvo voz VoxCPM2"),
                   ("vc44_dono", "depois: 44 kHz + tom automático + 50 passos, alvo fala real (voz do dono)"),
                   ("vc22_george", "controle: 22 kHz com 50 passos + cfg 0,5, alvo George")):
        if (BR / f"{f}.wav").exists():
            variantes[rot] = BR / f"{f}.wav"
    if a.so_montar:
        m3b = json.loads((P / "medidas_p3b.json").read_text(encoding="utf-8"))
    else:
        m3b = {"arquivos": {rot: medir(rot[:20], arq, None, None) for rot, arq in variantes.items()}}
    conv = sem.get("conversoes", {})
    a0 = m3b["arquivos"][next(iter(variantes))]
    for rot, arq in variantes.items():
        r = m3b["arquivos"][rot]
        if arq.stem in conv:
            r["semelhanca_alvo"] = round(conv[arq.stem]["cos_alvo"], 3)
            r["duracao_fonte_s"] = conv[arq.stem]["duracao_fonte_s"]
            r["passa"] = {"semelhanca_>=_0,80": r["semelhanca_alvo"] >= 0.80,
                          "duracao_identica_(<=_20_ms)": abs(r["duracao_s"] - r["duracao_fonte_s"]) <= 0.02,
                          "menos_rouca_que_antes": r["cpps_db"] >= a0["cpps_db"] + crit["p3b_cpps_ganho_db"] and r["hnr_db"] >= a0["hnr_db"]}
            r["aprovada"] = all(r["passa"].values())
    (P / "medidas_p3b.json").write_text(json.dumps(m3b, indent=1, ensure_ascii=False), encoding="utf-8")
    trechos = []
    for rot, arq in variantes.items():
        cut = P / "teste_cego_p3b" / f"_{arq.stem}_15s.wav"
        cut.parent.mkdir(parents=True, exist_ok=True)
        ff("-i", str(arq), "-t", "15", "-ac", "1", "-ar", "44100", str(cut))
        trechos.append((rot, [cut]))
    letras_b = montar_teste(trechos, P / "teste_cego_p3b", "Versão", 23, "versao")
    (P / "teste_cego_p3b" / "teste_cego_versaos.mp4").replace(P / "teste_cego_p3b" / "teste_cego_versoes.mp4")
    for p in (P / "teste_cego_p3b").glob("_*"):
        p.unlink()
    gb = ["# Gabarito do teste cego da troca de voz (P3b) — só abrir DEPOIS de ouvir", "",
          "Mesma fala (15 s do Dr. Renan convertidos para outra voz). Pergunta: qual soa menos rouca?", "",
          "| Letra | Versão | HNR / CPPS (dB) | Semelhança com a voz-alvo | Passa? |", "|---|---|---|---|---|"]
    for L, rot in letras_b:
        r = m3b["arquivos"][rot]
        gb.append(f"| {L} | {rot} | {r['hnr_db']:.1f} / {r['cpps_db']:.1f} | {r.get('semelhanca_alvo', '0.953 (rodada 4)')} | {('sim' if r.get('aprovada') else 'não') if 'passa' in r else 'referência (antes)'} |")
    (P / "teste_cego_p3b" / "gabarito.md").write_text("\n".join(gb) + "\n", encoding="utf-8")
    print(json.dumps({"vozes": {k: (v["aprovada"], v["wer_medio"], v["hnr_db"], v["cpps_db"]) for k, v in vozes.items()}, "regua": regua}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

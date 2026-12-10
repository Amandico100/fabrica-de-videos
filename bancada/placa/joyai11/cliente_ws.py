"""Cliente de arquivo para o servidor de streaming do JoyAI-Video-Edit (roda DENTRO da máquina).

Envia os quadros de um mp4 pelo WebSocket em modo "file" (sem descarte de quadros),
recebe os quadros editados (JPEG), grava em pasta e monta um mp4 com o ffmpeg.
Mede: tempo de abertura da sessão (inclui codificar referência e prompt), tempo do
primeiro quadro, tempo total de geração e quadros por segundo.

Uso:
  python cliente_ws.py --video in.mp4 --prompt-file p.txt --out saida_dir [--ref ref.png]
                       [--seed 42] [--steps 2] [--repetir 1] [--porta 8080]
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import subprocess
import time
from pathlib import Path

import cv2
import websockets


def ler_quadros(video: str, repetir: int) -> tuple[list[bytes], float, tuple[int, int]]:
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    quadros = []
    tam = (0, 0)
    while True:
        ok, q = cap.read()
        if not ok:
            break
        tam = (q.shape[1], q.shape[0])
        ok, buf = cv2.imencode(".jpg", q, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        quadros.append(buf.tobytes())
    cap.release()
    return quadros * max(1, repetir), fps, tam


async def rodar(a) -> dict:
    quadros, fps, (w, h) = ler_quadros(a.video, a.repetir)
    retrato = h > w
    largura, altura = (480, 840) if retrato else (840, 480)
    ref_b64 = None
    if a.ref:
        ref_b64 = "data:image/png;base64," + base64.b64encode(Path(a.ref).read_bytes()).decode()
    prompt = Path(a.prompt_file).read_text(encoding="utf-8").strip()
    out = Path(a.out)
    (out / "quadros").mkdir(parents=True, exist_ok=True)

    m: dict = {"quadros_entrada": len(quadros), "fps_entrada": fps, "entrada": f"{w}x{h}",
               "seed": a.seed, "passos": a.steps, "prompt": prompt, "ref": bool(a.ref)}
    recebidos = 0
    eventos = []
    t0 = time.time()
    async with websockets.connect(f"ws://127.0.0.1:{a.porta}/ws", max_size=None,
                                  ping_interval=None, open_timeout=60) as ws:
        start = {
            "type": "start", "prompt": prompt, "width": largura, "height": altura,
            "num_inference_steps": a.steps, "seed": a.seed, "use_pe": False,
            "detection_mode": "off", "source": "file", "fps": round(fps),
            "output_codec": "mjpeg", "input_codec": "mjpeg", "output_quality": 95,
            "profile_timings": True,
        }
        if ref_b64:
            start["ref_image"] = ref_b64
        # espera a vez (fila) e manda o start
        await ws.send(json.dumps(start))
        session_id = None
        while True:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=1200))
            eventos.append({k: msg.get(k) for k in ("type", "height", "width", "message", "position")})
            if msg.get("type") == "started":
                session_id = msg.get("session_id")
                m["resolucao_saida"] = f"{msg.get('width')}x{msg.get('height')}"
                m["quadros_por_pedaco"] = msg.get("frames_per_next_chunk")
                break
            if msg.get("type") == "error":
                raise RuntimeError(f"servidor recusou: {msg}")
        t_start = time.time()
        m["abrir_sessao_s"] = round(t_start - t0, 2)

        esperando_bytes = None
        primeiro = None
        fim = asyncio.Event()

        async def enviar():
            for i, q in enumerate(quadros):
                await ws.send(json.dumps({"session_id": session_id, "type": "frame_meta", "seq": i + 1,
                                          "t_capture_ms": round(i * 1000.0 / fps, 3)}))
                await ws.send(q)
            m["envio_s"] = round(time.time() - t_start, 2)
            await ws.send(json.dumps({"session_id": session_id, "type": "finalize_recording"}))

        tarefa = asyncio.create_task(enviar())
        while not fim.is_set():
            raw = await asyncio.wait_for(ws.recv(), timeout=900)
            if isinstance(raw, (bytes, bytearray)):
                if esperando_bytes is not None:
                    recebidos += 1
                    if primeiro is None:
                        primeiro = time.time()
                    (out / "quadros" / f"{recebidos:05d}.jpg").write_bytes(raw)
                    esperando_bytes = None
                continue
            msg = json.loads(raw)
            t = msg.get("type")
            if t == "output_frame":
                esperando_bytes = msg
            elif t == "chunk_start":
                if primeiro is None:
                    primeiro = time.time()
            elif t == "chunk_done":
                saida_srv = int(msg.get("frames_out") or 0)
                m["quadros_saida_servidor"] = saida_srv
            elif t == "recording_finalized":
                m["gravacao"] = {"ok": msg.get("ok"), "rec": msg.get("rec"), "msg": msg.get("message")}
                fim.set()
            elif t == "error":
                m.setdefault("erros", []).append(msg.get("message"))
                if "timeout" in str(msg.get("message", "")).lower():
                    fim.set()
            elif t not in ("chunk_start", "chunk_done", "pong", "queue_position", "session_granted"):
                eventos.append({"type": t, "msg": str(msg)[:300]})
        await tarefa
        t_fim = time.time()
        await ws.send(json.dumps({"session_id": session_id, "type": "stop"}))

    # no modo "file" o servidor não manda os quadros pelo WebSocket: grava em rec/<id>/output_*.mp4
    rec = (m.get("gravacao") or {}).get("rec")
    if rec:
        segs = sorted((Path(a.rec_dir) / rec).glob("output_*.mp4"))
        m["segmentos"] = [str(x) for x in segs]
        if len(segs) == 1:
            subprocess.run(["cp", str(segs[0]), str(out / "saida.mp4")], check=False)
        elif segs:
            lista = out / "lista.txt"
            lista.write_text("".join(f"file '{x}'\n" for x in segs))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista),
                            "-c", "copy", str(out / "saida.mp4")], check=False)
    if not recebidos:
        recebidos = int(m.get("quadros_saida_servidor") or 0)
    m["quadros_saida"] = recebidos
    m["primeiro_quadro_s"] = round((primeiro or t_fim) - t_start, 2)
    m["geracao_s"] = round(t_fim - t_start, 2)
    m["total_s"] = round(t_fim - t0, 2)
    seg_video = recebidos / fps if fps else 0
    m["segundos_de_video"] = round(seg_video, 3)
    m["placa_s_por_s_video_geracao"] = round(m["geracao_s"] / seg_video, 3) if seg_video else None
    m["placa_s_por_s_video_com_sessao"] = round(m["total_s"] / seg_video, 3) if seg_video else None
    m["eventos"] = eventos[-20:]
    if not (out / "saida.mp4").exists() and any((out / "quadros").glob("*.jpg")):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", f"{fps:.5f}",
                        "-i", str(out / "quadros" / "%05d.jpg"), "-c:v", "libx264", "-crf", "16",
                        "-pix_fmt", "yuv420p", str(out / "saida.mp4")], check=False)
    (out / "metricas.json").write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    return m


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--video", required=True)
    p.add_argument("--prompt-file", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--ref")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--steps", type=int, default=2)
    p.add_argument("--repetir", type=int, default=1)
    p.add_argument("--porta", type=int, default=8080)
    p.add_argument("--rec-dir", default="/root/prova/rec")
    a = p.parse_args()
    try:
        m = asyncio.run(rodar(a))
    except Exception as e:  # registra a falha para o orquestrador ler
        Path(a.out).mkdir(parents=True, exist_ok=True)
        m = {"falha": repr(e)}
        (Path(a.out) / "metricas.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(m, ensure_ascii=False))


if __name__ == "__main__":
    main()

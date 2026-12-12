# ruff: noqa: E501  (chamadas e textos ao fundador ficam numa linha só; fmt: skip nos blocos)
"""Fala nova e apresentador do zero na placa: InfiniteTalk (prova 23, 11/12/2026).

Dois modos, mesmos pesos (Wan 2.1 I2V 14B 480p fp8 + lightx2v + InfiniteTalk, ComfyUI-WanVideoWrapper):
- `v2v` (fala nova): um vídeo pronto + um áudio novo → o mesmo vídeo com a boca no áudio novo.
  4 passos começando no 2 (boca 6,91; começar no 1 não passa). Refaz também mãos e cabeça.
- `i2v` (apresentador): uma imagem do personagem + um áudio → vídeo falando (boca 8,56).

Regras (as mesmas da `modelar` na placa, `fluxo.py`):
- uma sessão para o trabalho; cada saída é baixada assim que fica pronta e guardada num cache local
  (tentar de novo não paga o que já foi gerado);
- antes de cada geração confere se o tempo que sobra no prazo e no teto paga a geração;
- só 5 s foram provados: acima de `custo.TRECHO_FALA_MAX_S` o áudio é dividido em trechos, cortados
  no ponto mais silencioso perto de cada divisa, e os vídeos são emendados (não provado em placa real);
- todo resultado sai com a medida de boca (quando o medidor existe) e o aviso honesto se ficou
  abaixo do piso.

Usado sozinho (`Fala.rodar_sozinho`, provedores `runpod_placa_fala.py`) ou dentro da sessão da
`modelar` (`Fluxo`, mesma máquina: `instalar` + `enviar_entradas` + `gerar_na_sessao`).
"""

from __future__ import annotations

import hashlib
import json
import shutil
import wave
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fabrica.media import ffmpeg
from fabrica.placa import PASTA_MAQUINA, custo
from fabrica.placa.sessao import ErroPlaca, Maquina, Sessao, W
from fabrica.providers.base import NotCharged

VERSAO_FALA = ("infinitetalk single fp16 · wan2.1 i2v 14b 480p fp8 + lightx2v · wanvideowrapper "
               "a7439db · transformers 5.27.1 + remendo w2v · cliente_fala v1")  # fmt: skip
MODELO_FALA = "InfiniteTalk (Wan 2.1 I2V 14B 480p fp8 + lightx2v, ComfyUI-WanVideoWrapper), placa alugada no RunPod"
SCRIPTS_FALA = ("setup_fala.sh", "patch_w2v.py", "fabrica_nodes_fala.py", "cliente_fala.py")
SCRIPTS_SOZINHO = ("servidor.sh", "fabrica_nodes.py")  # sessão só de fala: o ComfyUI e os nós da fábrica
NOS_FALA = ("MultiTalkModelLoader", "WanVideoSampler", "WanVideoImageToVideoMultiTalk",
            "MultiTalkWav2VecEmbeds", "FabricaCarregarAudio", "FabricaSalvarVideo")  # fmt: skip
TEXTO_FALA_PADRAO = ("a person talks to the camera, natural facial expressions, precise lip movements, "
                     "static camera, photorealistic")  # fmt: skip
AVISO_V2V = ("a fala nova refaz também as mãos e a cabeça: o gesto fica parecido com o do vídeo, "
             "não idêntico (prova 23)")  # fmt: skip
CAUDA_S = 0.3  # silêncio depois da última palavra (a boca fecha antes do corte)
MODOS = ("v2v", "i2v")


def texto_da_fala(params: dict[str, Any]) -> str:
    """Descrição da cena para o InfiniteTalk (inglês rende melhor)."""
    if str(params.get("texto_cena") or "").strip():
        return str(params["texto_cena"]).strip()
    quem = str(params.get("descricao_personagem") or "").strip() or "a person"
    roupa = str(params.get("roupa") or "").strip()
    cenario = str(params.get("cenario") or "").strip()
    return (f"{quem}{f', wearing {roupa}' if roupa else ''}{f', in {cenario}' if cenario else ''} "
            "talks to the camera, natural facial expressions, precise lip movements, static camera, "
            "photorealistic")  # fmt: skip


def _sha(*partes: bytes | str) -> str:
    h = hashlib.sha256()
    for p in partes:
        h.update(p if isinstance(p, bytes) else p.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:32]


def instalar_fala(m: Maquina, *, sozinho: bool) -> None:
    """Manda os scripts e começa a instalação em segundo plano (FALA_OK / FALA_FALHOU).
    `sozinho`: sessão só de fala (instala também o ComfyUI); senão espera o setup.sh da modelar."""
    for nome in SCRIPTS_FALA + (SCRIPTS_SOZINHO if sozinho else ()):
        m.enviar(PASTA_MAQUINA / nome, f"{W}/{nome}")
    m.rodar(f"cd {W} && sed -i 's/\\r$//' {W}/*.sh {W}/*.py && "
            f"(SOZINHO={int(sozinho)} nohup bash {W}/setup_fala.sh > {W}/setup_fala.out 2>&1 &)")  # fmt: skip


# ---------------------------------------------------------------- áudio: trechos (CPU, sem IA)


def _amostras(wav_mono: Path) -> tuple[list[int], int]:
    import array

    with wave.open(str(wav_mono), "rb") as w:
        taxa, n = w.getframerate(), w.getnframes()
        dados = array.array("h")
        dados.frombytes(w.readframes(n))
    return list(dados), taxa


def cortes_do_audio(wav_mono: Path, duracao_s: float, trecho_max_s: float) -> list[tuple[float, float]]:
    """Divide em trechos de até `trecho_max_s`, cortando no ponto mais silencioso (janela de 50 ms)
    a até 2 s antes de cada divisa ideal. Um trecho só quando cabe inteiro."""
    n = custo.trechos_da_fala(duracao_s, trecho_max_s)
    if n <= 1:
        return [(0.0, duracao_s)]
    amostras, taxa = _amostras(wav_mono)
    janela = max(1, int(taxa * 0.05))
    cortes = [0.0]
    for i in range(1, n):
        ideal = cortes[-1] + (duracao_s - cortes[-1]) / (n - i + 1)
        melhor, menor = ideal, None
        t = max(cortes[-1] + 1.0, ideal - 2.0)
        while t <= ideal + 1e-9:
            a = int(t * taxa)
            bloco = amostras[a:a + janela]
            if bloco:
                energia = sum(abs(x) for x in bloco) / len(bloco)
                if menor is None or energia < menor:
                    melhor, menor = t, energia
            t += 0.05
        cortes.append(round(melhor, 3))
    cortes.append(duracao_s)
    return [(a, b) for a, b in zip(cortes, cortes[1:], strict=False) if b - a > 0.2]


# ---------------------------------------------------------------- pedido e resultado


@dataclass
class PedidoFala:
    modo: str  # "v2v" (fala nova) ou "i2v" (apresentador)
    audio: Path
    nivel: custo.NivelFala
    video: Path | None = None
    imagem: Path | None = None
    texto: str = TEXTO_FALA_PADRAO
    semente: int = custo.FALA_SEMENTE
    rotulo_cache: str = "real"  # o simulado nunca reaproveita (nem é reaproveitado por) o real
    fps_saida: float = 30.0
    largura_saida: int = 1080
    altura_saida: int = 1920
    trecho_max_s: float = custo.TRECHO_FALA_MAX_S.valor
    nome: str = "fala"  # prefixo dos arquivos na placa
    # Chave do vídeo para o cache quando ele é montado aqui (dentro da modelar: as gerações
    # escolhidas). Sem ela, a chave é o conteúdo do vídeo.
    chave_video: str = ""


@dataclass
class ResultadoFala:
    video: Path  # o vídeo escolhido, com o áudio novo
    variantes: list[Path]  # todas as gerações montadas (no máximo, mais de uma)
    relatorio: dict[str, Any] = field(default_factory=dict)


MedidorBoca = Callable[..., dict[str, dict[str, Any]]]
Medidor = Callable[[Path, Path], dict[str, Any]]


class Fala:
    def __init__(self, pedido: PedidoFala, *, pasta: Path, cache: Path,
                 avisar: Callable[[str], None] | None = None) -> None:  # fmt: skip
        if pedido.modo not in MODOS:
            raise ValueError(f"modo de fala '{pedido.modo}' não existe: use v2v ou i2v")
        if pedido.modo == "v2v" and pedido.video is None:
            raise NotCharged("a fala nova precisa do vídeo que vai ser dublado")
        if pedido.modo == "i2v" and pedido.imagem is None:
            raise NotCharged("o apresentador precisa da imagem do personagem")
        self.p = pedido
        self.pasta = pasta / f"prep_{pedido.nome}"
        self.cache = cache
        self.avisar = avisar or (lambda _t: None)
        self.relatorio: dict[str, Any] = {"modo": pedido.modo, "nivel": pedido.nivel.id, "eventos": []}
        self.trechos: list[dict[str, Any]] = []
        self.sessao: Sessao | None = None
        self.preparado = False

    # ---------------------------------------------------------------- preparo local (CPU)

    def _evento(self, texto: str) -> None:
        self.relatorio["eventos"].append(texto)
        self.avisar(texto)

    def preparar(self) -> None:
        if self.preparado:
            return
        p, prep = self.p, self.pasta
        prep.mkdir(parents=True, exist_ok=True)
        self.audio_wav = prep / "audio.wav"
        ffmpeg._ffmpeg("-i", str(p.audio), "-vn", "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le",
                       str(self.audio_wav))  # fmt: skip
        from fabrica.media import audio as m_audio

        self.dur_audio = m_audio.duracao(self.audio_wav)
        if self.dur_audio < 0.5:
            raise NotCharged("o áudio novo tem menos de meio segundo: mande uma fala de verdade. Nada foi cobrado.")
        if p.modo == "v2v":
            assert p.video is not None
            info = ffmpeg.probe(p.video)
            retrato = info.height >= info.width
            self.dur_video = info.duration
        else:
            assert p.imagem is not None
            from fabrica.providers._imagem_por_referencia import tamanho_da_imagem

            iw, ih = tamanho_da_imagem(p.imagem)
            retrato = ih >= iw
            self.dur_video = None
        self.w, self.h = (custo.FALA_LARGURA, custo.FALA_ALTURA) if retrato else (custo.FALA_ALTURA, custo.FALA_LARGURA)
        # duração final: a fala + uma cauda curta (a boca fecha antes do corte)
        self.dur_final = round(self.dur_audio + CAUDA_S, 3)
        (prep / "texto.txt").write_text(p.texto or TEXTO_FALA_PADRAO, encoding="utf-8")
        escala = (f"scale={self.w}:{self.h}:force_original_aspect_ratio=increase,"
                  f"crop={self.w}:{self.h},setsar=1")  # fmt: skip
        if p.modo == "v2v":
            assert p.video is not None and self.dur_video is not None
            base = prep / "video_25.mp4"
            ffmpeg._ffmpeg("-i", str(p.video), "-vf", f"fps={custo.FALA_QPS},{escala}", "-an",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p",
                           str(base))  # fmt: skip
            if self.dur_video + 0.05 < self.dur_final:
                # fala maior que o vídeo: o vídeo vai e volta até cobrir a fala
                pp = prep / "video_vai_volta.mp4"
                ffmpeg._ffmpeg("-i", str(base), "-filter_complex",
                               "[0:v]split[a][b];[b]reverse[r];[a][r]concat=n=2:v=1:a=0[v]", "-map", "[v]",
                               "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p",
                               str(pp))  # fmt: skip
                base = pp
                self.relatorio["video_estendido"] = (
                    f"a fala nova ({self.dur_audio:.1f} s) é maior que o vídeo ({self.dur_video:.1f} s): o "
                    "vídeo foi estendido indo e voltando. Prefira um texto do tamanho do vídeo.")
            self.video_base = base
        else:
            assert p.imagem is not None
            self.imagem_prep = prep / "imagem.png"
            ffmpeg._ffmpeg("-i", str(p.imagem), "-vf", escala, "-frames:v", "1", str(self.imagem_prep))
        cortes = cortes_do_audio(self.audio_wav, self.dur_final, p.trecho_max_s)
        if len(cortes) > 1:
            self._evento(f"fala de {self.dur_audio:.1f} s dividida em {len(cortes)} trechos (emendados no ponto mais silencioso)")
        origem = (p.chave_video or p.video.read_bytes()) if p.modo == "v2v" and p.video else (
            p.imagem.read_bytes() if p.imagem else b"")  # fmt: skip
        passos, inicio, forca = self._parametros()
        audio_bytes = p.audio.read_bytes()
        self.trechos = []
        for i, (a, b) in enumerate(cortes):
            dur = b - a
            quadros = custo.quadros_para(dur, custo.FALA_QPS)
            aud = prep / f"{p.nome}{i:02d}.wav"
            ffmpeg._ffmpeg("-i", str(self.audio_wav), "-af",
                           f"atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={quadros / custo.FALA_QPS:.3f}",
                           "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le", str(aud))  # fmt: skip
            vid = None
            if p.modo == "v2v":
                vid = prep / f"{p.nome}{i:02d}.mp4"
                ffmpeg._ffmpeg("-stream_loop", "-1", "-i", str(self.video_base), "-ss", f"{a:.3f}",
                               "-frames:v", str(quadros), "-an", "-c:v", "libx264", "-preset", "veryfast",
                               "-crf", "14", "-pix_fmt", "yuv420p", str(vid))  # fmt: skip
            chave = _sha(p.rotulo_cache, VERSAO_FALA, p.modo, origem, audio_bytes, f"{a:.3f}-{b:.3f}",
                         p.texto, f"{passos}/{inicio}/{forca}", f"{self.w}x{self.h}", str(quadros))  # fmt: skip
            geracoes = [{"nome": f"{p.nome}{i:02d}_{k + 1}", "semente": p.semente + k,
                         "cache": self.cache / f"{chave}_s{p.semente + k}.mp4"}
                        for k in range(p.nivel.tentativas)]  # fmt: skip
            self.trechos.append({"i": i, "inicio": a, "fim": b, "duracao": dur, "quadros": quadros,
                                 "audio": aud, "video": vid, "geracoes": geracoes})  # fmt: skip
        self.relatorio["trechos"] = [{"inicio_s": round(t["inicio"], 3), "fim_s": round(t["fim"], 3),
                                      "quadros": t["quadros"]} for t in self.trechos]  # fmt: skip
        self.relatorio["parametros"] = {"passos": passos, "comeca_no_passo": inicio, "forca_do_audio": forca,
                                        "qps": custo.FALA_QPS, "resolucao": f"{self.w}x{self.h}",
                                        "texto_da_cena": p.texto}  # fmt: skip
        self.preparado = True

    def _parametros(self) -> tuple[int, int, float]:
        if self.p.modo == "v2v":
            return custo.V2V_PASSOS, custo.V2V_INICIO, custo.V2V_FORCA_AUDIO
        return self.p.nivel.passos_i2v, 0, custo.I2V_FORCA_AUDIO

    # ---------------------------------------------------------------- o que falta gerar

    def pendentes(self) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        self.preparar()
        return [(t, g) for t in self.trechos for g in t["geracoes"] if not g["cache"].is_file()]

    def minutos_de_geracao(self) -> float:
        """Minutos de placa (A40) das gerações que faltam + baixar cada uma."""
        pend = self.pendentes()
        seg = sum(custo.segundos_de_fala(t["duracao"], self.p.modo, self.p.nivel.id) for t, _g in pend)
        return seg / 60 + custo.BAIXAR_MIN_POR_TOMADA.valor * len(pend)

    # ---------------------------------------------------------------- na placa

    def instalar(self, m: Maquina, *, sozinho: bool) -> None:
        instalar_fala(m, sozinho=sozinho)

    def enviar_entradas(self, m: Maquina) -> None:
        self.preparar()
        m.enviar(self.pasta / "texto.txt", f"{W}/in/{self.p.nome}_texto.txt")
        if self.p.modo == "i2v":
            m.enviar(self.imagem_prep, f"{W}/in/{self.p.nome}_imagem.png")
        enviados: set[int] = set()
        for t, _g in self.pendentes():
            if t["i"] in enviados:
                continue
            enviados.add(t["i"])
            m.enviar(t["audio"], f"{W}/in/{t['audio'].name}")
            if t["video"] is not None:
                m.enviar(t["video"], f"{W}/in/{t['video'].name}")

    def _esperar(self, s: Sessao, m: Maquina, arquivo: str, limite_min: float, *, passo: float = 15) -> str:
        t0 = s.relogio()
        while True:
            txt = m.ler(arquivo)
            if txt:
                return txt
            if (s.relogio() - t0) / 60 > limite_min or s.restante_min() < 1.5:
                return ""
            s.dormir(passo)

    def _tem(self, m: Maquina, arquivo: str) -> bool:
        return "sim" in m.rodar(f"test -f {W}/{arquivo} && echo sim")

    def _ligar_comfy(self, s: Sessao, m: Maquina) -> None:
        m.rodar(f"bash {W}/servidor.sh")  # derruba o ComfyUI que estiver no ar e sobe com o InfiniteTalk
        t0 = s.relogio()
        teste = ("curl -s -m 5 127.0.0.1:8188/object_info | python3 -c \"import sys,json;"
                 f"d=json.load(sys.stdin);print('NOS', all(k in d for k in {list(NOS_FALA)!r}))\" "
                 f"2>/dev/null; kill -0 $(cat {W}/comfy.pid) 2>/dev/null && echo VIVO || echo MORTO")  # fmt: skip
        while True:
            s.dormir(10)
            h = m.rodar(teste)
            if "NOS True" in h:
                return
            if "NOS False" in h or "MORTO" in h or s.relogio() - t0 > 300:
                raise ErroPlaca("o ComfyUI não subiu na placa com os nós do InfiniteTalk:\n"
                                + h[-300:] + m.rodar(f"tail -n 20 {W}/comfy.log")[-1500:])  # fmt: skip

    def gerar_na_sessao(self, s: Sessao, m: Maquina) -> None:
        """Espera a instalação, sobe o ComfyUI com o InfiniteTalk e gera o que falta, baixando cada
        saída assim que fica pronta."""
        pend = self.pendentes()
        if not pend:
            return
        t0 = s.relogio()
        while not self._tem(m, "FALA_OK"):
            if self._tem(m, "FALA_FALHOU"):
                raise ErroPlaca("a instalação do InfiniteTalk falhou na placa: "
                                + m.ler(f"{W}/FALA_FALHOU")[-500:])  # fmt: skip
            if (s.relogio() - t0) / 60 > 20 or s.restante_min() < 3:
                raise ErroPlaca("a instalação do InfiniteTalk passou de 20 minutos (ou do prazo)")
            s.dormir(20)
        self._ligar_comfy(s, m)
        self._evento("InfiniteTalk pronto na placa")
        passos, inicio, forca = self._parametros()
        for t, g in pend:
            prev_min = custo.segundos_de_fala(t["duracao"], self.p.modo, self.p.nivel.id) / 60
            if s.restante_min() < prev_min * 1.3 + 2:
                self._evento(f"{g['nome']}: pulada, sem tempo no prazo/teto ({s.restante_min():.1f} min sobrando)")
                continue
            entrada = (f"--video in/{t['video'].name}" if self.p.modo == "v2v"
                       else f"--imagem in/{self.p.nome}_imagem.png")  # fmt: skip
            args = (f"--modo {self.p.modo} --nome {g['nome']} {entrada} --audio in/{t['audio'].name} "
                    f"--quadros {t['quadros']} --w {self.w} --h {self.h} --passos {passos} --inicio {inicio} "
                    f"--audio-scale {forca} --seed {g['semente']} --texto in/{self.p.nome}_texto.txt")  # fmt: skip
            m.rodar(f"cd {W} && mkdir -p out && nohup python3 cliente_fala.py {args} > out/{g['nome']}.cliente.log 2>&1 &")
            t1 = s.relogio()
            feito = self._esperar(s, m, f"{W}/out/{g['nome']}.done", prev_min * 2 + 4)
            info: dict[str, Any] = {"segundos_parede": round(s.relogio() - t1, 1)}
            if not feito:
                m.rodar("curl -s -X POST 127.0.0.1:8188/interrupt; curl -s -X POST -H "
                        "'Content-Type: application/json' -d '{\"clear\":true}' 127.0.0.1:8188/queue")  # fmt: skip
                info["status"] = "tempo esgotado"
            else:
                try:
                    info |= json.loads(m.ler(f"{W}/out/{g['nome']}.json") or "{}")
                except ValueError:
                    info["status"] = "relatório ilegível"
                if info.get("status") == "success":
                    self.cache.mkdir(parents=True, exist_ok=True)
                    tmp = g["cache"].with_suffix(".parcial")
                    if m.baixar(f"{W}/out/{g['nome']}.mp4", tmp):
                        tmp.replace(g["cache"])  # baixado inteiro: só agora vale como cache
                    else:
                        info["status"] = "vídeo não apareceu na placa"
            resumo = {c: info.get(c) for c in ("status", "execucao_s", "segundos_parede", "erro")
                      if info.get(c) is not None}  # fmt: skip
            self.relatorio.setdefault("geracoes", {})[g["nome"]] = resumo
            self._evento(f"{g['nome']}: {info.get('status')} em {info.get('execucao_s') or '?'} s")

    # ---------------------------------------------------------------- sozinho (uma sessão só de fala)

    def minutos_previstos(self, _placa: str) -> float:
        return custo.FIXO_FALA_MIN.valor + self.minutos_de_geracao()

    def rodar_sozinho(self, abrir_sessao: Callable[[float], Sessao], *, medidor_boca: MedidorBoca,
                      medidor: Medidor) -> ResultadoFala:  # fmt: skip
        self.preparar()
        erro: Exception | None = None
        if self.pendentes():
            try:
                s = abrir_sessao(self.minutos_previstos(custo.PLACA_FALA))
                s.lim.placas = custo.PLACAS_FALA
                s.lim.ram_min_gb = max(s.lim.ram_min_gb, 40)
                s.lim.disco_gb = max(s.lim.disco_gb, 100)  # ~31 GB de pesos + ComfyUI + pip
                s.lim.minutos_previstos = self.minutos_previstos
                self.sessao = s
                with s:
                    m = s.abrir()
                    self.relatorio["placa"] = s.atual.placa if s.atual else custo.PLACA_FALA
                    self.instalar(m, sozinho=True)
                    self.enviar_entradas(m)
                    self.gerar_na_sessao(s, m)
            except Exception as exc:  # noqa: BLE001 - a sessão já foi fechada pelo `with`
                erro = exc
        if isinstance(erro, NotCharged) and not (self.sessao and self.sessao.tentativas):
            raise erro
        return self.montar(medidor_boca=medidor_boca, medidor=medidor, erro=erro)

    # ---------------------------------------------------------------- montagem local (CPU)

    def faltando(self) -> list[int]:
        self.preparar()
        return [t["i"] for t in self.trechos if not any(g["cache"].is_file() for g in t["geracoes"])]

    def montar(self, *, medidor_boca: MedidorBoca, medidor: Medidor, erro: Exception | None = None) -> ResultadoFala:
        """Emenda os trechos de cada geração, põe o áudio novo, mede a boca e escolhe."""
        faltam = self.faltando()
        if erro is not None or faltam:
            motivo = str(erro) if erro is not None else (
                f"faltam os trechos {', '.join(str(i + 1) for i in faltam)} da fala")  # fmt: skip
            raise ErroPlaca(f"a sessão de placa não terminou a fala: {motivo}. O que já foi gerado ficou "
                            "guardado: tentar de novo não paga essas partes outra vez.") from erro
        saida = self.pasta.parent / f"saida_{self.p.nome}"
        saida.mkdir(parents=True, exist_ok=True)
        audio_final = saida / "audio_final.wav"
        ffmpeg._ffmpeg("-i", str(self.audio_wav), "-af", f"apad=whole_dur={self.dur_final:.3f}",
                       "-t", f"{self.dur_final:.3f}", "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le",
                       str(audio_final))  # fmt: skip
        candidatos: dict[str, Path] = {}
        vistas: list[list[Path]] = []
        for k in range(self.p.nivel.tentativas):
            partes = []
            for t in self.trechos:
                prontas = [g for g in t["geracoes"] if g["cache"].is_file()]
                g = t["geracoes"][k] if t["geracoes"][k]["cache"].is_file() else prontas[0]
                partes.append(g["cache"])
            if partes in vistas:  # geração que não chegou: a mesma emenda não é montada duas vezes
                continue
            vistas.append(partes)
            nome = f"{self.p.nome}_g{k + 1}"
            candidatos[nome] = self._montar_candidato(partes, audio_final, saida / f"{nome}.mp4")
        boca: dict[str, dict[str, Any]]
        try:
            boca = medidor_boca(candidatos)
        except Exception as exc:  # noqa: BLE001 - alerta nunca trava a entrega
            boca = {n: {"medido": False, "motivo": f"medidor falhou: {exc}"} for n in candidatos}
        ref = self.p.imagem if self.p.modo == "i2v" else self._quadro_de_referencia(saida)
        identidade = {n: (medidor(v, ref) if ref is not None else {"medido": False, "motivo": "sem referência"})
                      for n, v in candidatos.items()}  # fmt: skip
        notas = {n: float(b["lse_c_media"]) for n, b in boca.items() if b.get("medido")}
        escolhido = max(notas, key=lambda n: notas[n]) if notas else next(iter(candidatos))
        self.relatorio["medidas"] = {n: {"boca": boca.get(n, {}), "identidade": identidade[n]} for n in candidatos}
        self.relatorio["escolha"] = (
            f"{escolhido}: maior nota de boca ({notas[escolhido]:.2f})" if notas and len(candidatos) > 1
            else f"{escolhido}: única geração" if len(candidatos) == 1
            else f"{escolhido}: nenhum medidor mediu; as outras ficam guardadas como variantes")  # fmt: skip
        self.relatorio["boca"] = boca.get(escolhido) or {"medido": False, "motivo": "não medido"}
        self.relatorio["identidade"] = identidade[escolhido]
        avisos = []
        if (b := self.relatorio["boca"]).get("aviso"):
            avisos.append(b["aviso"])
        elif not b.get("medido"):
            avisos.append(f"a boca não foi medida ({b.get('motivo', 'sem motivo')}): olhe antes de postar")
        if self.p.modo == "v2v":
            avisos.append(AVISO_V2V)
        if self.dur_audio > custo.FALA_PROVADA_ATE_S + 0.5:
            avisos.append(f"fala de {self.dur_audio:.0f} s: a prova paga cobriu {custo.FALA_PROVADA_ATE_S:.0f} s; "
                          "acima disso ainda não foi provada em placa real (olhe as emendas e a boca)")
        if self.relatorio.get("video_estendido"):
            avisos.append(self.relatorio["video_estendido"])
        self.relatorio["avisos"] = avisos
        self.relatorio["duracao_s"] = self.dur_final
        self.relatorio["montagem"] = {"qps_saida": self.p.fps_saida,
                                      "tamanho_saida": f"{self.p.largura_saida}x{self.p.altura_saida}",
                                      "ampliacao": "lanczos na CPU (sem IA)" + (" + nitidez" if self.p.nivel.ampliar else ""),
                                      "som": "o áudio novo (nunca o som do vídeo de entrada)"}  # fmt: skip
        final = saida / f"{self.p.nome}.mp4"
        shutil.copy2(candidatos[escolhido], final)
        return ResultadoFala(video=final, variantes=list(candidatos.values()), relatorio=self.relatorio)

    def _quadro_de_referencia(self, saida: Path) -> Path | None:
        if self.p.video is None:
            return None
        quadro = saida / "referencia_meio.png"
        try:
            dur = self.dur_video or ffmpeg.probe(self.p.video).duration
            ffmpeg.frame_at(self.p.video, quadro, t=max(0.0, dur / 2))
            return quadro
        except Exception:  # noqa: BLE001 - identidade é alerta
            return None

    def _montar_candidato(self, partes: list[Path], audio_final: Path, destino: Path) -> Path:
        lista = destino.with_suffix(".txt")
        lista.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in partes), encoding="utf-8")
        cadeia = (f"fps={self.p.fps_saida:g},scale={self.p.largura_saida}:{self.p.altura_saida}:flags=lanczos:"
                  f"force_original_aspect_ratio=increase,crop={self.p.largura_saida}:{self.p.altura_saida},setsar=1")  # fmt: skip
        if self.p.nivel.ampliar:
            cadeia += ",unsharp=5:5:0.6:5:5:0.0"
        cadeia += f",tpad=stop_mode=clone:stop_duration={CAUDA_S + 1:.3f}"
        ffmpeg._ffmpeg(
            "-f", "concat", "-safe", "0", "-i", str(lista), "-i", str(audio_final),
            "-filter_complex", f"[0:v]{cadeia}[v];[1:a]aresample=48000,apad[a]",
            "-map", "[v]", "-map", "[a]", "-t", f"{self.dur_final:.3f}",
            *ffmpeg._VIDEO_ARGS, *ffmpeg._AUDIO_ARGS, "-movflags", "+faststart", str(destino),
        )  # fmt: skip
        lista.unlink(missing_ok=True)
        return destino

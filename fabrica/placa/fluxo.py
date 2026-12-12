# ruff: noqa: E501  (chamadas e textos ao fundador ficam numa linha só; fmt: skip nos blocos)
"""O que roda numa sessão de placa da `modelar`: Wan-Animate-2 anima a imagem-base de cada tomada
com a atuação do vídeo original; Seed-VC troca a voz; a CPU local monta cada tomada.

Regras (provas 18 a 21, R15):
- UMA sessão para todas as tomadas do trabalho (ligar a placa custa minutos de espera);
- cada saída é baixada assim que fica pronta e guardada num cache local: se a sessão cair no meio
  (prazo, teto, placa ruim), tentar de novo NÃO paga outra vez o que já foi gerado;
- antes de cada tomada, confere se o tempo que sobra no prazo e no teto paga a tomada inteira;
- o vídeo de cada tomada sai com a duração e a cadência do original e SEM nenhum som gravado do
  original: o áudio é a voz convertida ou silêncio (regra do vídeo modelado, plano 5.6).
"""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fabrica.media import ffmpeg
from fabrica.placa import PASTA_MAQUINA, custo
from fabrica.placa.sessao import ErroPlaca, Maquina, Sessao, W
from fabrica.providers.base import NotCharged

VERSAO_FLUXO = "wan-animate-2-distill-int8 · comfyui v0.48.1 · cliente_wan v1"
# Troca de voz que passou na prova 22 (P3b): modelo de 44 kHz com tom automático, 50 passos,
# cfg 0,5 (os argumentos estão em maquina/voz.sh). Mudar aqui muda a chave do cache: a voz
# antiga (22 kHz, rouca) nunca é reaproveitada.
VERSAO_VOZ = "seed-vc v1 · 44 kHz · tom automático · 50 passos · cfg 0.5"
VERSAO_FUNDO = "wan2.2-i2v-14b-fp8 + lightx2v 4 passos · 81 quadros a 16 qps"
VERSAO_RECORTE = "sam3.1 + birefnet_hr_matting 1024"
SCRIPTS = ("setup.sh", "servidor.sh", "cliente_wan.py", "fabrica_nodes.py", "cliente_camadas.py")
SCRIPTS_VOZ = ("voz.sh", "vc_run.py")
NOS_NECESSARIOS = ("WanAnimate2ToVideo", "WanAnimate2Cache", "ContextWindowsManual",
                   "FabricaSalvarVideo")  # fmt: skip
TEXTO_FUNDO_PADRAO = (
    "The same place, empty of the main person, with gentle natural life in the background: people "
    "and objects move slightly, leaves and lights sway; static camera, no camera movement, "
    "photorealistic."
)
TEXTO_POSE_PADRAO = (
    "Reference video of a person talking to the camera with natural facial expressions and "
    "gesturing with the hands."
)


@dataclass
class Tomada:
    chave: str  # "t000"
    guia: Path  # recorte da atuação (já espelhado se pedido), com o som original
    imagem: Path  # imagem-base aprovada
    duracao: float


@dataclass
class Pedido:
    tomadas: list[Tomada]
    nivel: custo.Nivel
    texto: str  # personagem + cenário (o "positivo" do Wan)
    texto_pose: str = TEXTO_POSE_PADRAO
    semente: int = 42
    voz_alvo: Path | None = None
    fps_saida: float = 30.0
    largura_saida: int = 1080
    altura_saida: int = 1920
    rotulo_cache: str = "real"  # o simulado nunca reaproveita (nem é reaproveitado por) o real
    # Camadas (fundo com vida): imagem do cenário SEM pessoa e o texto do movimento do fundo
    camadas: bool = False
    cenario_limpo: Path | None = None
    texto_fundo: str = TEXTO_FUNDO_PADRAO
    recorte_extra: str = ""  # segundo objeto recortado junto (ex.: "table")
    # Fala nova (fabrica/placa/fala.py): áudio novo dublado no vídeo animado, NA MESMA sessão
    # (InfiniteTalk vídeo→vídeo). Com ela, a voz do original não é convertida (a fala nova a
    # substitui) e as placas ficam as de 48 GB.
    audio_novo: Path | None = None
    texto_fala: str = ""  # descrição da cena para o InfiniteTalk (vazio: a padrão)
    # Resolução da geração (`resolucao_placa`): 480 → 480×832 (provada); 720 → 720×1280 (letras
    # pequenas, ex. rótulo do produto; 💭 tempo estimado). Paisagem inverte.
    lado_curto: int = custo.LARGURA


@dataclass
class Resultado:
    clipes: dict[str, Path]  # chave da tomada -> vídeo montado (duração do original, voz ou mudo)
    variantes: dict[str, list[Path]]  # todas as gerações de cada tomada (máximo: mais de uma)
    relatorio: dict[str, Any] = field(default_factory=dict)
    sessao_aberta: bool = False
    fala: Path | None = None  # o vídeo inteiro com a fala nova (só com `audio_novo`)
    variantes_fala: list[Path] = field(default_factory=list)


Medidor = Callable[[Path, Path], dict[str, Any]]
MedidorBoca = Callable[..., dict[str, dict[str, Any]]]


def medir_identidade(video: Path, imagem_base: Path) -> dict[str, Any]:
    """Alerta de identidade (grátis, local): rosto do quadro do meio contra a imagem-base.

    Usa o mesmo YuNet + SFace do juiz "rosto". Sem os modelos baixados, não mede (e diz).
    """
    from fabrica.media import rosto

    if not rosto.modelos_presentes():
        return {"medido": False, "motivo": "modelos de rosto não baixados (fabrica personagem "
                "baixar-modelos)"}  # fmt: skip
    meio = video.with_suffix(".meio.png")
    try:
        ffmpeg.frame_at(video, meio, t=max(0.0, ffmpeg.probe(video).duration / 2))
        return rosto.comparador().comparar(imagem_base, meio) | {"medidor": "identidade"}
    except Exception as exc:  # noqa: BLE001 - medidor é alerta: nunca derruba a geração
        return {"medido": False, "motivo": f"não consegui medir: {exc}"}
    finally:
        meio.unlink(missing_ok=True)


_SINAIS_SEM_MEMORIA = ("out of memory", "outofmemory", "allocation on device", "cuda oom")


def _sem_memoria(info: dict[str, Any]) -> bool:
    """A geração caiu por falta de memória da placa (texto do erro do ComfyUI/PyTorch)?"""
    texto = (json.dumps(info.get("erro"), ensure_ascii=False, default=str) + " "
             + str(info.get("erro_trace") or "")).lower()  # fmt: skip
    return any(s in texto for s in _SINAIS_SEM_MEMORIA)


def _sha(*partes: bytes | str) -> str:
    h = hashlib.sha256()
    for p in partes:
        h.update(p if isinstance(p, bytes) else p.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:32]


class Fluxo:
    def __init__(
        self,
        pedido: Pedido,
        *,
        pasta: Path,
        cache: Path,
        abrir_sessao: Callable[[float], Sessao],
        medidor: Medidor = medir_identidade,
        medidor_boca: MedidorBoca | None = None,
        fundos: Path | None = None,
        avisar: Callable[[str], None] | None = None,
    ) -> None:
        from fabrica.media import boca

        self.medidor_boca = medidor_boca or boca.medir
        self.fundos = fundos or cache.parent / f"fundos_{pedido.rotulo_cache}"
        self.fundo_cache: Path | None = None
        self.p = pedido
        self.pasta = pasta
        self.cache = cache
        self.abrir_sessao = abrir_sessao
        self.medidor = medidor
        self.avisar = avisar or (lambda _t: None)
        self.relatorio: dict[str, Any] = {"tomadas": {}, "eventos": []}
        self.sessao: Sessao | None = None
        retrato = True
        if pedido.tomadas:
            info = ffmpeg.probe(pedido.tomadas[0].guia)
            retrato = info.height >= info.width
        try:
            self.lado = custo.lado_curto_da_placa(pedido.lado_curto)
        except ValueError as exc:
            raise ErroPlaca(str(exc)) from exc
        # A chave do cache leva "{w}x{h}": um pedido 720 nunca reaproveita um clipe 480 (e o 480
        # continua batendo com o cache antigo, que já tinha "480x832").
        self.w, self.h = custo.tamanho_da_placa(self.lado, retrato)
        self.relatorio["resolucao_placa"] = f"{self.w}×{self.h}"
        self.fala: Any = None  # fabrica.placa.fala.Fala, montada depois das gerações (fala nova)

    # ---------------------------------------------------------------- preparo local (CPU)

    def _preparar(self) -> dict[str, dict[str, Any]]:
        prep = self.pasta / "prep"
        prep.mkdir(parents=True, exist_ok=True)
        (prep / "texto.txt").write_text(self.p.texto, encoding="utf-8")
        (prep / "texto_pose.txt").write_text(self.p.texto_pose, encoding="utf-8")
        alvo_wav = None
        if self.p.nivel.voz and self.p.voz_alvo is not None:
            alvo_wav = prep / "alvo.wav"
            ffmpeg._ffmpeg("-i", str(self.p.voz_alvo), "-vn", "-ac", "1", "-ar", "44100",
                           str(alvo_wav))  # fmt: skip
            # Conferência grátis do alvo (abafado? curto?): avisa, não bloqueia.
            from fabrica.media import limpeza_voz

            conf = limpeza_voz.conferir_alvo(alvo_wav)
            self.relatorio["voz_alvo"] = conf
            if conf.get("aviso"):
                self.relatorio["avisos_voz"] = [f"voz do personagem: {conf['aviso']}"]
                self._evento(f"voz do personagem: {conf['aviso']}")
        self.alvo_wav = alvo_wav
        qps = self.p.nivel.qps
        itens: dict[str, dict[str, Any]] = {}
        for t in self.p.tomadas:
            quadros = custo.quadros_para(t.duracao, qps)
            guia = prep / f"guia_{t.chave}.mp4"
            # cadência da geração, quadros 4k+1 (o último repetido se faltar), lado maior <= 1280
            ffmpeg._ffmpeg(
                "-i", str(t.guia),
                "-vf", f"fps={qps},scale='if(gt(iw,ih),min(1280,iw),-2)':'if(gt(iw,ih),-2,min(1280,ih))',"
                "tpad=stop_mode=clone:stop_duration=2",
                "-frames:v", str(quadros), "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
                str(guia),
            )  # fmt: skip
            ref = prep / f"ref_{t.chave}.jpg"
            ffmpeg._ffmpeg("-i", str(t.imagem), "-frames:v", "1", "-q:v", "2", str(ref))
            fala = None
            if alvo_wav is not None and ffmpeg.probe(t.guia).has_audio:
                fala = prep / f"{t.chave}_fala.wav"
                ffmpeg._ffmpeg("-i", str(t.guia), "-vn", "-ac", "1", "-ar", "44100", str(fala))
            # chave do cache: os arquivos de entrada (endereçados por conteúdo no depósito), não
            # os reencodados aqui (que podem variar de bytes entre versões do ffmpeg)
            base = _sha(self.p.rotulo_cache, VERSAO_FLUXO, t.guia.read_bytes(), t.imagem.read_bytes(),
                        self.p.texto, self.p.texto_pose, str(qps), str(custo.PASSOS),
                        f"{self.w}x{self.h}", str(quadros))  # fmt: skip
            geracoes = [
                {"nome": f"{t.chave}_{i + 1}", "semente": self.p.semente + i,
                 "cache": self.cache / f"{base}_s{self.p.semente + i}.mp4"}
                for i in range(self.p.nivel.tentativas)
            ]  # fmt: skip
            voz_cache = None
            if fala is not None and alvo_wav is not None:
                voz_cache = self.cache / (
                    _sha(self.p.rotulo_cache, VERSAO_VOZ, t.guia.read_bytes(), self.p.voz_alvo.read_bytes())
                    + ".wav"
                )
            itens[t.chave] = {"tomada": t, "guia": guia, "ref": ref, "fala": fala,
                              "quadros": quadros, "geracoes": geracoes, "voz_cache": voz_cache}  # fmt: skip
            self.relatorio["tomadas"][t.chave] = {
                "duracao_s": round(t.duracao, 3), "quadros": quadros, "qps": qps,
                "voz": "trocada pela voz do personagem" if fala is not None else (
                    "sem voz (nível sem troca de voz)" if not self.p.nivel.voz
                    else "sem voz (a tomada original não tem som)"),
            }  # fmt: skip
        if self.p.audio_novo is not None:  # a fala nova substitui a voz do original
            for rel in self.relatorio["tomadas"].values():
                rel["voz"] = "fala nova (o áudio novo é dublado no vídeo inteiro, na mesma sessão)"
        elif self.p.nivel.voz and alvo_wav is None:
            raise ErroPlaca("este nível troca a voz e falta a amostra da voz do personagem")
        if self.p.camadas:
            if self.p.cenario_limpo is None:
                raise ErroPlaca("as camadas precisam da imagem do cenário sem pessoa (referência de cenário)")
            ffmpeg._ffmpeg("-i", str(self.p.cenario_limpo), "-frames:v", "1", "-q:v", "2", str(prep / "cenario.jpg"))
            (prep / "texto_fundo.txt").write_text(self.p.texto_fundo, encoding="utf-8")
            fw, fh = (720, 1280) if self.h >= self.w else (1280, 720)
            self.fundo_wh = (fw, fh)
            chave = _sha(self.p.rotulo_cache, VERSAO_FUNDO, self.p.cenario_limpo.read_bytes(), self.p.texto_fundo, f"{fw}x{fh}")
            self.fundo_cache = self.fundos / f"{chave}.mp4"
            # recorte na geometria final, até 1080×1920
            escala = min(1.0, 1920 / max(self.p.largura_saida, self.p.altura_saida))
            self.rec_wh = (int(self.p.largura_saida * escala) // 2 * 2, int(self.p.altura_saida * escala) // 2 * 2)
        return itens

    # ---------------------------------------------------------------- camadas: caches

    def _rec(self, g: dict[str, Any]) -> dict[str, Path]:
        """Arquivos de recorte de UMA geração (cache local, pelo conteúdo da geração)."""
        base = g["cache"].with_name(g["cache"].stem + "_rec")
        nomes = {"sam": base.with_name(base.name + "_sam.npz"), "biref": base.with_name(base.name + "_biref.npz")}
        if self.p.recorte_extra:
            nomes["extra"] = base.with_name(base.name + "_extra.npz")
        return nomes

    def _recortada(self, it: dict[str, Any]) -> dict[str, Any] | None:
        for g in it["geracoes"]:
            if g["cache"].is_file() and all(p.is_file() for p in self._rec(g).values()):
                return g
        return None

    # ---------------------------------------------------------------- a sessão

    def _pendentes(self, itens: dict[str, dict[str, Any]]) -> tuple[list, list]:
        gens = [(k, g) for k, it in itens.items() for g in it["geracoes"] if not g["cache"].is_file()]
        vozes = [k for k, it in itens.items() if it["voz_cache"] and not it["voz_cache"].is_file()]
        return gens, vozes

    def _camadas_pendentes(self, itens: dict[str, dict[str, Any]]) -> tuple[bool, list[str]]:
        if not self.p.camadas:
            return False, []
        fundo = self.fundo_cache is not None and not self.fundo_cache.is_file()
        return fundo, [k for k, it in itens.items() if self._recortada(it) is None]

    # ---------------------------------------------------------------- fala nova (mesma sessão)

    def _preparar_fala(self, itens: dict[str, dict[str, Any]]) -> Any:
        """A fala nova precisa do vídeo animado inteiro: a melhor geração de cada tomada (pela
        identidade), emendadas na ordem. Sem todas as tomadas animadas ainda, None."""
        if self.p.audio_novo is None:
            return None
        if self.fala is not None:
            return self.fala
        escolhidas = []
        for it in itens.values():
            prontas = [g for g in it["geracoes"] if g["cache"].is_file()]
            if not prontas:
                return None
            escolhidas.append(self._escolher_por_identidade(it, prontas))
        from fabrica.placa.fala import Fala, PedidoFala, texto_da_fala

        prep = self.pasta / "prep"
        prep.mkdir(parents=True, exist_ok=True)
        emenda = prep / "animado_inteiro.mp4"
        ffmpeg.concat([g["cache"] for g in escolhidas], emenda, width=self.w, height=self.h,
                      fps=custo.FALA_QPS)  # fmt: skip
        self.relatorio["fala_nova_sobre"] = [g["nome"] for g in escolhidas]
        self.fala = Fala(
            PedidoFala(modo="v2v", audio=self.p.audio_novo, nivel=custo.nivel_fala(self.p.nivel.id),
                       video=emenda, texto=self.p.texto_fala or texto_da_fala({}),
                       rotulo_cache=self.p.rotulo_cache, fps_saida=self.p.fps_saida,
                       largura_saida=self.p.largura_saida, altura_saida=self.p.altura_saida,
                       nome="fala", chave_video=_sha(*(g["cache"].name for g in escolhidas))),
            pasta=self.pasta, cache=self.cache, avisar=self._evento,
        )  # fmt: skip
        self.fala.preparar()
        return self.fala

    def _minutos_fala(self, itens: dict[str, dict[str, Any]]) -> float:
        """Minutos de placa da fala nova que ainda falta (0 sem fala nova ou já guardada)."""
        if self.p.audio_novo is None:
            return 0.0
        fala = self._preparar_fala(itens)
        if fala is None:
            from fabrica.media import audio as m_audio

            dur = m_audio.duracao(self.p.audio_novo)
            niv = custo.nivel_fala(self.p.nivel.id)
            gen = custo.segundos_de_fala(dur, "v2v") * niv.tentativas / 60
            return custo.FALA_NO_MODELAR_EXTRA_MIN.valor + gen + custo.BAIXAR_MIN_POR_TOMADA.valor * niv.tentativas
        if not fala.pendentes():
            return 0.0
        return custo.FALA_NO_MODELAR_EXTRA_MIN.valor + fala.minutos_de_geracao()

    def _fala_nova(self, s: Sessao, m: Maquina, itens: dict[str, dict[str, Any]]) -> None:
        fala = self._preparar_fala(itens)
        if fala is None:
            self._evento("fala nova: pulada, faltam tomadas animadas")
            return
        if not fala.pendentes():
            return
        fala.enviar_entradas(m)
        fala.gerar_na_sessao(s, m)

    def _minutos_previstos(self, itens: dict[str, dict[str, Any]]) -> Callable[[str], float]:
        gens, vozes = self._pendentes(itens)
        fala_min = self._minutos_fala(itens)

        def previstos(placa: str) -> float:
            seg = sum(custo.segundos_de_geracao(itens[k]["tomada"].duracao, self.p.nivel.qps, placa,
                                                lado_curto=self.lado)
                      for k, _g in gens)  # fmt: skip
            seg += sum(custo.VOZ_S_POR_S.valor * itens[k]["tomada"].duracao for k in vozes)
            fundo, recortes = self._camadas_pendentes(itens)
            seg += sum(custo.RECORTE_S_POR_S.valor * itens[k]["tomada"].duracao for k in recortes)
            if fundo:
                seg += (custo.FUNDO_MIN.valor + custo.FUNDO_BAIXAR_MIN.valor) * 60
            return custo.FIXO_MIN.valor + seg / 60 + custo.BAIXAR_MIN_POR_TOMADA.valor * len(gens) + fala_min

        return previstos

    def _esperar(self, s: Sessao, m: Maquina, arquivo: str, limite_min: float, *,
                 passo: float = 15) -> str:  # fmt: skip
        t0 = s.relogio()
        while True:
            txt = m.ler(arquivo)
            if txt:
                return txt
            if (s.relogio() - t0) / 60 > limite_min or s.restante_min() < 1.5:
                return ""
            s.dormir(passo)

    def _ligar_comfy(self, s: Sessao, m: Maquina, sage: bool) -> None:
        m.rodar(f"bash {W}/servidor.sh{' sage' if sage else ''}")
        t0 = s.relogio()
        teste = ("curl -s -m 5 127.0.0.1:8188/object_info | python3 -c \"import sys,json;"
                 f"d=json.load(sys.stdin);print('NOS', all(k in d for k in {list(NOS_NECESSARIOS)!r}))\" "
                 f"2>/dev/null; kill -0 $(cat {W}/comfy.pid) 2>/dev/null && echo VIVO || echo MORTO")  # fmt: skip
        while True:
            s.dormir(10)
            h = m.rodar(teste)
            if "NOS True" in h:
                return
            if "NOS False" in h or "MORTO" in h or s.relogio() - t0 > 240:
                raise ErroPlaca("o ComfyUI não subiu na placa com os nós do Wan-Animate-2:\n"
                                + h[-300:] + m.rodar(f"tail -n 20 {W}/comfy.log")[-1500:])  # fmt: skip

    def _sessao(self, itens: dict[str, dict[str, Any]]) -> None:
        gens, vozes = self._pendentes(itens)
        fundo_falta, recortes = self._camadas_pendentes(itens)
        previstos = self._minutos_previstos(itens)
        com_fala = self.p.audio_novo is not None and self._minutos_fala(itens) > 0
        s = self.abrir_sessao(previstos(custo.PLACA_FALA if com_fala else custo.PLACA_REFERENCIA))
        if self.p.camadas:
            s.lim.disco_gb = max(s.lim.disco_gb, 110)  # + Wan 2.2 I2V (2 × 14 GB), SAM e BiRefNet
        if com_fala:  # InfiniteTalk: provado na A40 (48 GB); + ~31 GB de pesos
            s.lim.placas = custo.PLACAS_FALA
            s.lim.ram_min_gb = max(s.lim.ram_min_gb, 40)
            s.lim.disco_gb = max(s.lim.disco_gb, 140)
        if self.w * self.h > custo.LARGURA * custo.ALTURA:
            # 720×1280: pico de 36 GB medido na prova de 12/12/2026; não cabe na 5090 (32 GB)
            s.lim.placas = custo.PLACAS_FALA
        s.lim.minutos_previstos = previstos
        self.sessao = s
        with s:
            m = s.abrir()
            placa = s.atual.placa if s.atual else custo.PLACA_REFERENCIA
            self.relatorio["placa"] = placa
            usa_voz = bool(vozes)
            gen_min = sum(custo.segundos_de_geracao(itens[k]["tomada"].duracao, self.p.nivel.qps,
                                                    placa, lado_curto=self.lado)
                          for k, _g in gens) / 60  # fmt: skip
            sage = gen_min >= custo.SAGE_VALE_A_PARTIR_MIN
            for nome in SCRIPTS + (SCRIPTS_VOZ if usa_voz else ()):
                m.enviar(PASTA_MAQUINA / nome, f"{W}/{nome}")
            so_fala = com_fala and not (gens or vozes or recortes or fundo_falta)
            if not so_fala:  # só a fala faltando (tentativa anterior caiu nela): sem o Wan-Animate
                m.rodar(f"cd {W} && sed -i 's/\\r$//' {W}/*.sh {W}/*.py && "
                        f"(SAGE={int(sage)} VOZ={int(usa_voz)} CAMADAS={int(bool(recortes or fundo_falta))} "
                        f"FUNDO={int(fundo_falta)} WAN={int(bool(gens or recortes or fundo_falta))} "
                        f"nohup bash {W}/setup.sh > {W}/setup.out 2>&1 &)")  # fmt: skip
            if com_fala:  # instala o InfiniteTalk junto (espera o setup.sh; sozinho se só falta a fala)
                from fabrica.placa.fala import instalar_fala

                instalar_fala(m, sozinho=so_fala)
            prep = self.pasta / "prep"
            for nome in ("texto.txt", "texto_pose.txt"):
                m.enviar(prep / nome, f"{W}/in/{nome}")
            for k in dict.fromkeys(k for k, _g in gens):
                m.enviar(itens[k]["guia"], f"{W}/in/guia_{k}.mp4")
                m.enviar(itens[k]["ref"], f"{W}/in/ref_{k}.jpg")
            if usa_voz and self.alvo_wav is not None:
                m.enviar(self.alvo_wav, f"{W}/in/alvo.wav")
                for k in vozes:
                    m.enviar(itens[k]["fala"], f"{W}/in/{k}_fala.wav")
            if fundo_falta:
                m.enviar(prep / "cenario.jpg", f"{W}/in/cenario.jpg")
                m.enviar(prep / "texto_fundo.txt", f"{W}/in/texto_fundo.txt")
            if gens or recortes or fundo_falta:
                if not self._esperar(s, m, f"{W}/SETUP_OK", 15, passo=20):
                    raise ErroPlaca("a instalação na placa passou de 15 minutos (ou do prazo)")
                info = m.ler(f"{W}/imports.txt") + m.ler(f"{W}/pip.log")
                if "imports_rc=0" not in info or "pip_rc=0" not in info:
                    raise ErroPlaca("a instalação na placa ficou incompleta:\n" + info[-800:])
                self._ligar_comfy(s, m, sage=False)
                com_sage = False
                for i, (k, g) in enumerate(gens):
                    duracao = itens[k]["tomada"].duracao
                    prev_min = custo.segundos_de_geracao(duracao, self.p.nivel.qps, placa,
                                                         lado_curto=self.lado) / 60  # fmt: skip
                    if s.restante_min() < prev_min * 1.3 + 3:
                        self._evento(f"{g['nome']}: pulada, sem tempo no prazo/teto "
                                     f"({s.restante_min():.1f} min sobrando)")  # fmt: skip
                        continue
                    if sage and not com_sage and len(gens) - i >= 2 and "sim" in m.rodar(f"test -f {W}/SAGE_OK && echo sim"):
                        self._ligar_comfy(s, m, sage=True)
                        com_sage = True
                        self._evento("SageAttention pronto: ComfyUI reiniciado com ele")
                    self._gerar(s, m, itens[k], g, prev_min)
            if vozes:
                self._voz(s, m, itens, vozes)
            if recortes or fundo_falta:
                self._camadas(s, m, itens, fundo_falta, recortes)
            if com_fala:
                self._fala_nova(s, m, itens)

    def _evento(self, texto: str) -> None:
        self.relatorio["eventos"].append(texto)
        self.avisar(texto)

    def _gerar(self, s: Sessao, m: Maquina, it: dict[str, Any], g: dict[str, Any],
               prev_min: float) -> None:  # fmt: skip
        k, nome = it["tomada"].chave, g["nome"]
        args = (f"--nome {nome} --ref in/ref_{k}.jpg --guia in/guia_{k}.mp4 --texto in/texto.txt "
                f"--texto-pose in/texto_pose.txt --w {self.w} --h {self.h} --quadros {it['quadros']} "
                f"--passos {custo.PASSOS} --seed {g['semente']} --fps {self.p.nivel.qps}")  # fmt: skip
        m.rodar(f"cd {W} && mkdir -p out && nohup python3 cliente_wan.py {args} "
                f"> out/{nome}.cliente.log 2>&1 &")  # fmt: skip
        t0 = s.relogio()
        feito = self._esperar(s, m, f"{W}/out/{nome}.done", prev_min * 2 + 4)
        info: dict[str, Any] = {"segundos_parede": round(s.relogio() - t0, 1)}
        if not feito:
            m.rodar("curl -s -X POST 127.0.0.1:8188/interrupt; curl -s -X POST -H "
                    "'Content-Type: application/json' -d '{\"clear\":true}' 127.0.0.1:8188/queue")  # fmt: skip
            info["status"] = "tempo esgotado"
        else:
            try:
                info |= json.loads(m.ler(f"{W}/out/{nome}.json") or "{}")
            except ValueError:
                info["status"] = "relatório ilegível"
            if info.get("status") == "success":
                tmp = g["cache"].with_suffix(".parcial")
                if m.baixar(f"{W}/out/{nome}.mp4", tmp):
                    tmp.replace(g["cache"])  # baixado inteiro: só agora vale como cache
                else:
                    info["status"] = "vídeo não apareceu na placa"
        resumo = {c: info.get(c) for c in ("status", "execucao_s", "amostragem_s", "velocidade",
                                           "vram_pico_mib", "segundos_parede", "erro")
                  if info.get(c) is not None}  # fmt: skip
        self.relatorio["tomadas"][k].setdefault("geracoes", {})[nome] = resumo
        self._evento(f"{nome}: {info.get('status')} em {info.get('execucao_s') or '?'} s")
        if info.get("status") != "success" and _sem_memoria(info):
            resumo["sem_memoria"] = True
            dica = (" Peça resolucao_placa 480 (a provada, 480×832) e tente de novo: o que já foi "
                    "gerado fica guardado.") if self.lado > custo.LARGURA else ""  # fmt: skip
            self._evento(f"{nome}: falhou por falta de memória na placa ({self.relatorio.get('placa', '?')}) "
                         f"gerando em {self.w}×{self.h}.{dica}")  # fmt: skip

    def _voz(self, s: Sessao, m: Maquina, itens: dict[str, dict[str, Any]], vozes: list[str]) -> None:
        # O ComfyUI segura o modelo de vídeo na memória da placa depois da geração; a voz roda em
        # outro processo e precisa de espaço. Pedir para soltar não custa nada (sem ComfyUI, não faz nada).
        m.rodar("curl -s -m 20 -X POST -H 'Content-Type: application/json' "
                "-d '{\"unload_models\":true,\"free_memory\":true}' 127.0.0.1:8188/free "
                ">/dev/null 2>&1; true")  # fmt: skip
        m.rodar(f"cd {W} && mkdir -p out log && nohup bash {W}/voz.sh in/alvo.wav "
                f"{' '.join(vozes)} > out/voz.out 2>&1 &")  # fmt: skip
        fim = self._esperar(s, m, f"{W}/out/VOZ_FIM", 20)
        if not fim:
            self._evento("troca de voz: não terminou no prazo" + self._rabo(m, "out/voz.out"))
            return
        if "ambiente_da_voz_falhou" in fim:
            self._evento("troca de voz: o ambiente do Seed-VC não instalou na placa"
                         + self._rabo(m, "VOZ_FALHOU") + self._rabo(m, "log/voz.log"))  # fmt: skip
            return
        for linha in fim.splitlines():
            partes = linha.split()
            if len(partes) != 2:
                continue
            k, rc = partes
            if rc == "0" and k in itens and itens[k]["voz_cache"] is not None:
                tmp = itens[k]["voz_cache"].with_suffix(".parcial")
                if m.baixar(f"{W}/out/{k}_voz.wav", tmp):
                    tmp.replace(itens[k]["voz_cache"])
            else:
                self._evento(f"troca de voz de {k}: falhou (rc={rc})" + self._rabo(m, f"log/voz_{k}.log"))

    def _rabo(self, m: Maquina, arquivo: str, linhas: int = 12) -> str:
        """Fim de um registro da máquina, para a falha dizer o PORQUÊ (a máquina é apagada logo
        depois e o registro se perde). Nunca levanta."""
        try:
            texto = m.rodar(f"tail -n {linhas} {W}/{arquivo} 2>/dev/null").strip()
        except Exception:  # noqa: BLE001
            return ""
        return f" | {arquivo}: {texto[-900:]}" if texto else ""

    # ---------------------------------------------------------------- montagem local (CPU)

    def _tem(self, m: Maquina, arquivo: str) -> bool:
        return "sim" in m.rodar(f"test -f {W}/{arquivo} && echo sim")

    def _esperar_flag(self, s: Sessao, m: Maquina, ok: str, falhou: str, limite_min: float) -> bool:
        t0 = s.relogio()
        while True:
            if self._tem(m, ok):
                return True
            if self._tem(m, falhou) or (s.relogio() - t0) / 60 > limite_min or s.restante_min() < 2:
                return False
            s.dormir(20)

    def _camadas(self, s: Sessao, m: Maquina, itens: dict[str, dict[str, Any]], fundo_falta: bool,
                 recortes: list[str]) -> None:  # fmt: skip
        """Na mesma sessão, depois das gerações: placa de fundo (se o cenário ainda não tem) e o
        recorte do personagem de cada tomada. Cada saída é baixada assim que fica pronta."""
        if not self._esperar_flag(s, m, "CAM_OK", "CAM_FALHOU", 15):
            self._evento("camadas: SAM/BiRefNet não instalaram na placa")
            return
        if fundo_falta and self.fundo_cache is not None:
            if not self._esperar_flag(s, m, "FUNDO_OK", "FUNDO_FALHOU", 15):
                self._evento("camadas: o modelo da placa de fundo não baixou")
                return
            prev = custo.FUNDO_MIN.valor
            if s.restante_min() < prev * 1.3 + 3:
                self._evento("camadas: sem tempo para a placa de fundo")
                return
            fw, fh = self.fundo_wh
            m.rodar(f"cd {W} && nohup python3 cliente_camadas.py fundo --nome fundo --imagem in/cenario.jpg "
                    f"--texto in/texto_fundo.txt --w {fw} --h {fh} --quadros 81 --seed {self.p.semente} "
                    "> out/fundo.cliente.log 2>&1 &")  # fmt: skip
            feito = self._esperar(s, m, f"{W}/out/fundo.done", prev * 2 + 4)
            if "success" in feito:
                self.fundos.mkdir(parents=True, exist_ok=True)
                tmp = self.fundo_cache.with_suffix(".parcial")
                if m.baixar(f"{W}/out/fundo.mp4", tmp):
                    tmp.replace(self.fundo_cache)
            self._evento(f"placa de fundo: {'pronta' if self.fundo_cache.is_file() else 'falhou'}")
        rw, rh = self.rec_wh
        for k in recortes:
            it = itens[k]
            prontas = [g for g in it["geracoes"] if g["cache"].is_file()]
            if not prontas:
                continue
            g = self._escolher_por_identidade(it, prontas)
            dur = it["tomada"].duracao
            prev = custo.RECORTE_S_POR_S.valor * dur / 60
            if s.restante_min() < prev * 1.5 + 2:
                self._evento(f"recorte de {k}: pulado, sem tempo")
                continue
            if "sim" not in m.rodar(f"test -f {W}/out/{g['nome']}.mp4 && echo sim"):
                m.enviar(g["cache"], f"{W}/out/{g['nome']}.mp4")  # geração de uma sessão anterior
            nome = f"rec_{k}"
            extra = f" --extra {self.p.recorte_extra}" if self.p.recorte_extra else ""
            m.rodar(f"cd {W} && nohup python3 cliente_camadas.py recorte --nome {nome} --video out/{g['nome']}.mp4 "
                    f"--w {rw} --h {rh} --fps {self.p.nivel.qps} --res 1024{extra} > out/{nome}.cliente.log 2>&1 &")  # fmt: skip
            feito = self._esperar(s, m, f"{W}/out/{nome}.done", prev * 3 + 4)
            ok = "success" in feito
            if ok:
                for parte, destino in self._rec(g).items():
                    tmp = destino.with_suffix(".parcial")
                    if m.baixar(f"{W}/out/{nome}_{parte}.npz", tmp):
                        tmp.replace(destino)
                    else:
                        ok = False
            self.relatorio["tomadas"][k]["recorte"] = {"geracao": g["nome"], "status": "ok" if ok else "falhou"}
            self._evento(f"recorte de {k}: {'ok' if ok else 'falhou'}")

    # ---------------------------------------------------------------- escolha (medidores)

    def _escolher_por_identidade(self, it: dict[str, Any], gens: list[dict[str, Any]]) -> dict[str, Any]:
        if len(gens) == 1:
            return gens[0]
        notas = {}
        for g in gens:
            med = self.medidor(g["cache"], it["tomada"].imagem)
            if med.get("medido"):
                notas[g["nome"]] = med.get("nota") or 0.0
        if not notas:
            return gens[0]
        melhor = max(notas, key=lambda n: notas[n])
        return next(g for g in gens if g["nome"] == melhor)

    def _escolher(self, k: str, candidatos: dict[str, dict[str, Any]],
                  boca: dict[str, dict[str, Any]]) -> str:  # fmt: skip
        """Melhor geração por boca + identidade (cada uma relativa à sua referência).

        nota = LSE-C / 6,45 (original medido) + identidade / 0,83 (médico a 24 qps), só com o que
        foi medido. Nada medido: a primeira, e as outras ficam como variantes para o dono.
        """
        from fabrica.media import boca as m_boca

        rel = self.relatorio["tomadas"][k]
        notas: dict[str, float] = {}
        medidas: dict[str, Any] = {}
        for nome, c in candidatos.items():
            ident = c.get("identidade") or {}
            b = boca.get(nome) or {}
            medidas[nome] = {"identidade": ident, "boca": b}
            partes = []
            if b.get("medido"):
                partes.append(float(b["lse_c_media"]) / m_boca.REFERENCIA_LSE_C)
            if ident.get("medido"):
                partes.append(float(ident.get("nota") or 0) / 0.83)
            if partes:
                notas[nome] = sum(partes)
        rel["medidas"] = medidas
        primeira = next(iter(candidatos))
        if len(candidatos) == 1:
            return primeira
        if not notas:
            rel["escolha"] = ("primeira geração: nenhum medidor mediu; as outras ficam guardadas como "
                              "variantes para você escolher")  # fmt: skip
            return primeira
        melhor = max(notas, key=lambda n: notas[n])
        rel["escolha"] = f"{melhor}: maior nota somada de boca e identidade ({notas[melhor]:.3f})"
        return melhor

    def _montar(self, it: dict[str, Any], video: Path, destino: Path) -> dict[str, Any]:
        """Duração e cadência do original; áudio = voz convertida ou silêncio. Nunca o original."""
        t: Tomada = it["tomada"]
        gerado = ffmpeg.probe(video)
        falta = max(0.0, t.duracao - gerado.duration)
        cadeia = f"fps={self.p.fps_saida:g}"
        if falta > 0.001:
            cadeia += f",tpad=stop_mode=clone:stop_duration={falta:.3f}"
        if self.p.nivel.ampliar:
            cadeia += (f",scale={self.p.largura_saida}:{self.p.altura_saida}:flags=lanczos:"
                       "force_original_aspect_ratio=decrease,unsharp=5:5:0.6:5:5:0.0")  # fmt: skip
        voz = it["voz_cache"] if it["voz_cache"] is not None and it["voz_cache"].is_file() else None
        if voz is not None:
            audio_in = ["-i", str(voz)]
            som = "voz convertida (Seed-VC)"
        else:
            audio_in = ["-f", "lavfi", "-t", f"{t.duracao:.3f}",
                        "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]  # fmt: skip
            som = "silêncio (o som gravado do original não entra)"
        ffmpeg._ffmpeg(
            "-i", str(video), *audio_in,
            "-filter_complex", f"[0:v]{cadeia}[v];[1:a]aresample=48000,apad,atrim=0:{t.duracao:.3f}[a]",
            "-map", "[v]", "-map", "[a]", "-t", f"{t.duracao:.3f}",
            *ffmpeg._VIDEO_ARGS, *ffmpeg._AUDIO_ARGS, "-movflags", "+faststart", str(destino),
        )  # fmt: skip
        return {"duracao_original_s": round(t.duracao, 3), "duracao_gerada_s": round(gerado.duration, 3),
                "qps_saida": self.p.fps_saida, "som": som,
                "ampliacao": "lanczos + nitidez na CPU (sem IA)" if self.p.nivel.ampliar else "não"}  # fmt: skip

    # ---------------------------------------------------------------- tudo

    # ---------------------------------------------------------------- tudo

    def _compor(self, it: dict[str, Any], g: dict[str, Any], fundo_qps: Path, destino: Path) -> dict[str, Any]:
        from fabrica.media import camadas

        rec = self._rec(g)
        rw, rh = self.rec_wh
        return camadas.compor(g["cache"], fundo_qps, destino, largura=rw, altura=rh, qps=self.p.nivel.qps,
                              sam=rec["sam"], biref=rec["biref"], extra=rec.get("extra"))  # fmt: skip

    def rodar(self) -> Resultado:
        itens = self._preparar()
        gens, vozes = self._pendentes(itens)
        fundo_falta, recortes = self._camadas_pendentes(itens)
        self.relatorio["reaproveitado_do_cache"] = {
            "geracoes": sum(len(it["geracoes"]) for it in itens.values()) - len(gens),
            "vozes": sum(1 for it in itens.values() if it["voz_cache"]) - len(vozes),
            **({"placa_de_fundo": not fundo_falta} if self.p.camadas else {}),
        }
        self.cache.mkdir(parents=True, exist_ok=True)
        aberta = False
        erro: Exception | None = None
        if gens or vozes or fundo_falta or recortes or self._minutos_fala(itens) > 0:
            aberta = True
            try:
                self._sessao(itens)
            except Exception as exc:  # noqa: BLE001 - a sessão já foi fechada pelo `with`
                erro = exc
        if isinstance(erro, NotCharged) and not (self.sessao and self.sessao.tentativas):
            raise erro  # não ligou máquina nenhuma: nada cobrado, mensagem original
        faltando = [k for k, it in itens.items() if not any(g["cache"].is_file() for g in it["geracoes"])]
        sem_voz = [k for k, it in itens.items() if it["voz_cache"] is not None and not it["voz_cache"].is_file()]
        sem_camadas: list[str] = []
        if self.p.camadas:
            if self.fundo_cache is None or not self.fundo_cache.is_file():
                sem_camadas = list(itens)
            else:
                sem_camadas = [k for k, it in itens.items() if self._recortada(it) is None]
        sem_fala = False
        if self.p.audio_novo is not None and not faltando:
            fala = self._preparar_fala(itens)
            sem_fala = fala is None or bool(fala.faltando())
        if erro is not None or faltando or sem_voz or sem_camadas or sem_fala:
            partes = ["falta a fala nova (o vídeo dublado com o áudio novo)"] if sem_fala else []
            if faltando:
                partes.append(f"faltam as tomadas {', '.join(faltando)}")
            if sem_voz:
                partes.append(f"falta a voz das tomadas {', '.join(sem_voz)}")
            if sem_camadas:
                partes.append(f"faltam as camadas (fundo ou recorte) das tomadas {', '.join(sem_camadas)}")
            motivo = str(erro) if erro is not None else "; ".join(partes)
            porques = [e for e in self.relatorio.get("eventos", []) if "falhou" in e or "não " in e]
            if porques:
                motivo += " [o que a placa registrou: " + " // ".join(porques[-4:]) + "]"
            raise ErroPlaca(
                f"a sessão de placa não terminou tudo: {motivo}. O que já foi gerado ficou "
                "guardado: tentar de novo não paga essas partes outra vez."
            ) from erro
        saida = self.pasta / "saida"
        saida.mkdir(parents=True, exist_ok=True)
        fundo_qps = None
        if self.p.camadas and self.fundo_cache is not None:
            from fabrica.media import camadas

            fundo_qps = camadas.interpolar_placa(self.fundo_cache, saida / "fundo_qps.mp4", self.p.nivel.qps)
            self.relatorio["fundo_vivo"] = {"cache": self.fundo_cache.name, "interpolado_para_qps": self.p.nivel.qps}
        # 1) monta cada candidato (com a voz) — no máximo há mais de um por tomada
        candidatos: dict[str, dict[str, dict[str, Any]]] = {}
        variantes: dict[str, list[Path]] = {}
        for k, it in itens.items():
            prontas = [g for g in it["geracoes"] if g["cache"].is_file()]
            variantes[k] = [g["cache"] for g in prontas]
            if fundo_qps is not None:
                g = self._recortada(it)
                assert g is not None
                composto = saida / f"{k}_camadas.mp4"
                self.relatorio["tomadas"][k]["camadas"] = self._compor(it, g, fundo_qps, composto)
                prontas, fontes = [g], {g["nome"]: composto}
            else:
                fontes = {g["nome"]: g["cache"] for g in prontas}
            candidatos[k] = {}
            for g in prontas:
                destino = saida / f"{g['nome']}_montado.mp4"
                montagem = self._montar(it, fontes[g["nome"]], destino)
                candidatos[k][g["nome"]] = {"clipe": destino, "montagem": montagem,
                                           "identidade": self.medidor(g["cache"], it["tomada"].imagem)}  # fmt: skip
        # 2) boca (SyncNet, média de 5 cópias), uma chamada para tudo; só com voz (padrão/máximo)
        boca: dict[str, dict[str, Any]] = {}
        if self.p.nivel.voz and self.p.audio_novo is None:  # com fala nova, mede o vídeo dublado
            todos = {nome: c["clipe"] for cs in candidatos.values() for nome, c in cs.items()}
            # o original de cada tomada vai junto: a nota só se lê ao lado da do original no
            # mesmo enquadramento (rosto pequeno dá nota baixa até em vídeo gravado de verdade)
            todos |= {f"original_{k}": itens[k]["tomada"].guia for k in candidatos}
            try:
                boca = self.medidor_boca(todos)
            except Exception as exc:  # noqa: BLE001 - alerta nunca trava a entrega
                boca = {n: {"medido": False, "motivo": f"medidor falhou: {exc}"} for n in todos}
        # 3) escolhe e entrega
        clipes: dict[str, Path] = {}
        avisos: list[str] = list(self.relatorio.get("avisos_voz") or [])
        for k, cs in candidatos.items():
            nome = self._escolher(k, cs, boca)
            destino = saida / f"{k}.mp4"
            shutil.copy2(cs[nome]["clipe"], destino)
            clipes[k] = destino
            rel = self.relatorio["tomadas"][k]
            rel["montagem"] = cs[nome]["montagem"]
            rel["identidade"] = cs[nome]["identidade"]
            if nome in boca:
                from fabrica.media import boca as m_boca

                rel["boca"] = m_boca.comparar(boca[nome], boca.get(f"original_{k}"))
                if rel["boca"].get("aviso"):
                    avisos.append(f"{k}: {rel['boca']['aviso']}")
            if self.p.audio_novo is not None:
                rel["boca"] = {"medido": False, "motivo": "fala nova: a boca é medida no vídeo dublado inteiro"}
            elif not self.p.nivel.voz:
                rel["boca"] = {"medido": False, "motivo": "rascunho: sem voz, a boca não é medida"}
        # 4) fala nova: o vídeo inteiro dublado com o áudio novo (gerado na mesma sessão)
        fala_final, fala_variantes = None, []
        if self.p.audio_novo is not None and self.fala is not None:
            r = self.fala.montar(medidor_boca=self.medidor_boca, medidor=self.medidor)
            fala_final, fala_variantes = r.video, r.variantes
            self.relatorio["fala_nova"] = r.relatorio
            avisos += [f"fala nova: {a}" for a in r.relatorio.get("avisos") or []]
        self.relatorio["avisos"] = avisos
        return Resultado(clipes=clipes, variantes=variantes, relatorio=self.relatorio,
                         sessao_aberta=aberta, fala=fala_final, variantes_fala=fala_variantes)  # fmt: skip

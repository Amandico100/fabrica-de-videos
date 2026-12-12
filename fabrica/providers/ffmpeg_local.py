"""Provedor determinístico: corte, quadro, colagem e comparação em CPU local. Custo zero."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.media import cameras, ffmpeg, legendas, som
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult

FOLGA_FINAL_S = 0.3  # respiro depois da última palavra quando a fala passa do vídeo

_LABEL = {
    Evidence.DETERMINISTIC: "MONTAGEM",
    Evidence.SIMULATED: "SIMULADO sem IA",
    Evidence.EXTERNAL: "ARQUIVO EXTERNO",
    Evidence.GENERATIVE: "IA",
}


def _ler_json(path: Path, o_que: str, etapa: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ProviderError(f"não consegui ler {o_que} ({exc}); refaça a etapa de {etapa}") from exc


def _foco_param(valor: Any) -> tuple[float, float]:
    """Foco padrão do plano fechado: {"x": .5, "y": .38}, [x, y] ou "x,y" (frações 0–1)."""
    if valor in (None, ""):
        return cameras.FOCO_PADRAO
    try:
        if isinstance(valor, dict):
            x, y = float(valor["x"]), float(valor["y"])
        else:
            partes = valor.split(",") if isinstance(valor, str) else list(valor)
            x, y = (float(p) for p in partes)
    except (KeyError, TypeError, ValueError):
        raise ValueError("foco deve ter x e y entre 0 e 1, por exemplo 0.5,0.38") from None
    if not (0 <= x <= 1 and 0 <= y <= 1):
        raise ValueError("foco deve ter x e y entre 0 e 1, por exemplo 0.5,0.38")
    return x, y


class FfmpegLocal:
    id = "ffmpeg"

    def run(self, ctx: RunContext) -> RunResult:
        handler = {
            Cap.CUT: self._cut,
            Cap.FRAME: self._frame,
            Cap.CONCAT: self._concat,
            Cap.COMPARE: self._compare,
            Cap.CONFORM: self._conform,
            Cap.CAPTIONS: self._captions,
            Cap.MULTICAM: self._multicam,
            Cap.AUDIO_MASTER: self._audio_master,
            Cap.VOICE_APPLY: self._voice_apply,
            Cap.DUB: self._dub,
            Cap.COMPOSE_STILLS: self._stills,
            Cap.COMPOSE_BLOCKS: self._blocks,
        }.get(ctx.capability)
        if handler is None:
            raise ProviderError(f"ffmpeg local não atende a capacidade {ctx.capability}")
        basis: dict[str, Any] = {}
        with_basis = (self._conform, self._captions, self._multicam, self._audio_master,
                      self._voice_apply, self._dub)  # fmt: skip
        with_basis += (self._stills, self._blocks)
        outputs = handler(ctx, basis) if handler in with_basis else handler(ctx)
        return RunResult(
            outputs=outputs, evidence=Evidence.DETERMINISTIC, model="ffmpeg", cost_basis=basis
        )

    def _captions(self, ctx: RunContext, basis: dict[str, Any]) -> dict[str, Path]:
        """Queima a legenda a partir da transcrição. Sem fala: devolve o vídeo como veio."""
        video = ctx.one("video")
        dst = ctx.workdir / "legendado.mp4"
        try:
            transcricao = json.loads(ctx.one("transcricao").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ProviderError(
                f"não consegui ler a transcrição ({exc}); refaça a etapa de transcrição"
            ) from exc
        estilo = str(ctx.params.get("estilo_legenda", "destaque"))
        cor = str(ctx.params.get("cor_destaque", "amarelo"))
        pedido = str(ctx.params.get("legenda_posicao") or "auto")
        sobre = str(ctx.params.get("legenda_existente") or "manter")
        if pedido not in legendas.POSICOES:
            raise ProviderError(
                f"legenda_posicao '{pedido}' não existe: use {', '.join(legendas.POSICOES)}"
            )
        if sobre not in legendas.SOBRE_EXISTENTE:
            raise ProviderError("legenda_existente deve ser 'manter' (padrão) ou 'cobrir'")
        basis.update({"tipo": "cpu-local", "estilo_legenda": estilo})
        if legendas.transcricao_vazia(transcricao):
            shutil.copy2(video, dst)
            basis.update(blocos=0, motivo="transcrição vazia (sem fala): vídeo copiado sem legenda")
            return {"video": dst}
        info = ffmpeg.probe(video)
        posicao, medida = self._posicao_da_legenda(video, transcricao, info, pedido, sobre)
        blocos = legendas.dividir_em_blocos(transcricao)
        nome_fonte, pasta_fonte = legendas.fonte()
        try:
            texto = legendas.montar_ass(
                blocos,
                largura=info.width,
                altura=info.height,
                estilo=estilo,
                cor_destaque=cor,
                nome_fonte=nome_fonte,
                base=posicao.base,
            )
        except ValueError as exc:
            raise ProviderError(str(exc)) from exc
        ass = ctx.workdir / "legenda.ass"
        ass.write_text(texto, encoding="utf-8")
        antes = legendas.filtro_tarja(posicao.cobrir) if posicao.cobrir else None
        ffmpeg.burn_captions(video, ass, dst, fonts_dir=pasta_fonte, antes=antes)
        bloco = legendas.altura_do_bloco(info.width, info.height)
        basis.update(
            blocos=len(blocos), fonte=nome_fonte, cor_destaque=cor,
            legenda_posicao=pedido,
            posicao={"nome": posicao.nome, "faixa": posicao.faixa(bloco),
                     "motivo": posicao.motivo},
            legenda_existente={
                "achada": medida.get("achada"), "faixa": medida.get("faixa"),
                "faixas": medida.get("faixas") or [],
                "quadros_com_texto": medida.get("quadros_com_texto", 0),
                "quadros": medida.get("quadros", 0),
                "tratamento": "coberta com tarja" if posicao.cobrir else "mantida",
                **({"motivo": medida["motivo"]} if medida.get("motivo") else {}),
                **({"medido_por": medida["medido_por"]} if medida.get("medido_por") else {}),
            },
        )  # fmt: skip
        return {"video": dst}

    @staticmethod
    def _posicao_da_legenda(
        video: Path, transcricao: dict[str, Any], info: Any, pedido: str, sobre: str
    ) -> tuple[legendas.Posicao, dict[str, Any]]:
        """Mede a legenda que já existe (se precisa) e escolhe onde a nova vai."""
        from fabrica.media import texto_queimado

        if pedido != "auto":  # posição fixa: obedece (e `cobrir` só vale com `auto`)
            medida: dict[str, Any] = {"achada": None, "motivo": "não medida: posição fixa pedida"}
        else:
            medida = texto_queimado.medir_pelo_catalogo(video, transcricao)
        rosto_y = None
        if medida.get("achada"):
            foco = cameras.foco_do_rosto(video)
            if str(foco.get("origem", "")).startswith("rosto achado"):
                rosto_y = float(foco["y"])
        posicao = legendas.escolher_posicao(
            pedido, largura=info.width, altura=info.height,
            existentes=medida.get("faixas") if medida.get("achada") else [],
            rosto_y=rosto_y, sobre_existente=sobre, faixa_principal=medida.get("faixa"),
        )  # fmt: skip
        return posicao, medida

    def _multicam(self, ctx: RunContext, basis: dict[str, Any]) -> dict[str, Path]:
        """Jogo de câmeras: alterna plano aberto e fechado (no rosto) nos fins de frase."""
        video = ctx.one("video")
        transcricao = None
        if "transcricao" in ctx.inputs:
            transcricao = _ler_json(ctx.one("transcricao"), "a transcrição", "transcrição")
        try:
            zoom = cameras.validar_zoom(ctx.params.get("zoom", cameras.ZOOM_PADRAO))
            movimento = str(ctx.params.get("movimento", "corte"))
            if movimento not in cameras.MOVIMENTOS:
                raise ValueError(f"movimento '{movimento}' não existe; use 'corte' ou 'suave'")
            padrao = _foco_param(ctx.params.get("foco"))
        except ValueError as exc:
            raise ProviderError(str(exc)) from exc
        info = ffmpeg.probe(video)
        planos = cameras.planejar_planos(
            info.duration, transcricao, zoom=zoom, semente=int(ctx.params.get("semente") or 0)
        )
        foco = cameras.foco_do_rosto(video, padrao=padrao)
        cameras.aplicar_planos(
            video, ctx.workdir / "cameras.mp4", planos, (foco["x"], foco["y"]), movimento
        )
        lista = [p.as_dict() for p in planos]
        arquivo_planos = ctx.workdir / "planos.json"
        arquivo_planos.write_text(json.dumps(lista, ensure_ascii=False, indent=1), "utf-8")
        cortes = "pela fala" if cameras.pontos_de_corte(transcricao) else "intervalos regulares"
        basis.update(
            tipo="cpu-local", planos=lista, foco=foco, zoom=zoom, movimento=movimento,
            cortes=cortes,
        )  # fmt: skip
        return {"video": ctx.workdir / "cameras.mp4", "planos": arquivo_planos}

    def _audio_master(self, ctx: RunContext, basis: dict[str, Any]) -> dict[str, Path]:
        """Volume de rede social (−14 LUFS), efeitos nos cortes e trilha opcional."""
        planos = []
        if "planos" in ctx.inputs:
            planos = _ler_json(ctx.one("planos"), "a lista de planos", "jogo de câmeras")
        trilha = ctx.params.get("trilha")
        if "trilha" in ctx.inputs:  # trilha gerada (etapa final/trilha) entra como arquivo
            trilha = str(ctx.one("trilha"))
        sons_ia = {
            nome: ctx.one(f"efeito_{nome}")
            for nome in ("whoosh", "pop")
            if f"efeito_{nome}" in ctx.inputs
        }
        try:
            medidas = som.masterizar(
                ctx.one("video"),
                ctx.workdir / "som.mp4",
                cortes=som.cortes_dos_planos(planos),
                efeitos=str(ctx.params.get("efeitos", "sutil")),
                pasta_efeitos=get_settings().work_dir / "_cache" / "efeitos-sonoros",
                trilha=Path(trilha) if trilha else None,
                volume_trilha=float(ctx.params.get("volume_trilha", som.VOLUME_TRILHA_PADRAO)),
                sons_prontos=sons_ia or None,
            )
        except ValueError as exc:
            raise ProviderError(str(exc)) from exc
        basis.update(tipo="cpu-local", **medidas)
        return {"video": ctx.workdir / "som.mp4"}

    def _voice_apply(self, ctx: RunContext, basis: dict[str, Any]) -> dict[str, Path]:
        """Troca o áudio do vídeo pela narração.

        Fala mais longa que o vídeo: congela o último quadro até caber (a voz fica natural e
        os tempos da transcrição continuam valendo para a legenda). Fala mais curta: o resto
        fica em silêncio. O áudio original do vídeo é descartado.
        """
        from fabrica.media import audio

        video, fala = ctx.one("video"), ctx.one("audio")
        info = ffmpeg.probe(video)
        dur_fala = audio.duracao(fala)
        alvo = max(info.duration, dur_fala + FOLGA_FINAL_S)
        congelar = max(0.0, alvo - info.duration)
        filtro_video = f"tpad=stop_mode=clone:stop_duration={congelar:.3f}" if congelar else "null"
        dst = ctx.workdir / "narrado.mp4"
        ffmpeg._ffmpeg(
            "-i", str(video), "-i", str(fala),
            "-filter_complex",
            f"[0:v]{filtro_video}[v];[1:a]aresample=48000,apad,atrim=0:{alvo:.3f}[a]",
            "-map", "[v]", "-map", "[a]", *ffmpeg._VIDEO_ARGS, *ffmpeg._AUDIO_ARGS,
            "-t", f"{alvo:.3f}", "-movflags", "+faststart", str(dst),
        )  # fmt: skip
        basis.update(
            tipo="cpu-local",
            duracao_video_s=round(info.duration, 3),
            duracao_fala_s=round(dur_fala, 3),
            duracao_final_s=round(alvo, 3),
            ultimo_quadro_congelado_s=round(congelar, 3),
            silencio_no_fim_s=round(max(0.0, alvo - dur_fala), 3),
            audio_original="descartado (trocado pela narração)",
        )
        return {"video": dst}

    def _dub(self, ctx: RunContext, basis: dict[str, Any]) -> dict[str, Path]:
        """Encaixa a fala traduzida no tempo do vídeo original, segmento a segmento.

        Entradas: video (o original), audio + transcricao (a fala nova, com tempo por
        palavra) e traducao (a transcrição traduzida, com os tempos do original). Regra de
        encaixe em `media/dublagem.py`. Devolve o áudio encaixado e a transcrição com os
        tempos FINAIS (a legenda usa esta).
        """
        from fabrica.media import audio, dublagem

        video, fala = ctx.one("video"), ctx.one("audio")
        falada = _ler_json(ctx.one("transcricao"), "a transcrição da fala nova", "voz")
        traducao = _ler_json(ctx.one("traducao"), "a tradução", "tradução")
        try:
            volume = float(ctx.params.get("volume_original", 0.15))
        except (TypeError, ValueError):
            volume = -1.0
        if not 0 <= volume <= 1:
            raise ProviderError("volume_original precisa ser um número de 0 a 1 (padrão 0.15)")
        segs = [s for s in traducao.get("segmentos") or [] if str(s.get("texto", "")).strip()]
        frases = dublagem.juntar_frases(segs)  # a unidade do encaixe é a frase inteira
        textos = [t for _, _, t in frases]
        originais = [(a, b) for a, b, _ in frases]
        info = ffmpeg.probe(video)
        dur_fala = audio.duracao(fala)
        palavras = [p for s in falada.get("segmentos") or [] for p in s.get("palavras") or []]
        tempos = str(falada.get("tempos") or "estimados")
        if not palavras and textos:  # o serviço não devolveu tempos: estima pela fala inteira
            palavras = audio.palavras_estimadas(" ".join(textos), 0.0, dur_fala)
        if tempos != "medidos":
            tempos = "estimados"
        grupos, exato = dublagem.agrupar_palavras(palavras, textos)
        cortes = dublagem.cortes_dos_grupos(grupos, dur_fala)
        encaixes = dublagem.planejar_encaixe(
            originais, cortes, info.duration, folga_final=FOLGA_FINAL_S
        )
        fim_fala = max((e.fim for e in encaixes if e.regra != "vazio"), default=0.0)
        manter = bool(ctx.params.get("manter_som_original")) and info.has_audio
        # O compose.voice estica o vídeo até (duração do áudio + folga): o áudio só passa
        # do vídeo quando a fala não coube; com o som original, vai até perto do fim.
        dur_audio = max(fim_fala, 0.1)
        if manter:
            dur_audio = max(fim_fala, info.duration - FOLGA_FINAL_S - 0.01)
        dst = dublagem.montar_audio(
            fala, encaixes, ctx.workdir / "dublagem.wav", duracao=dur_audio,
            original=video if manter else None, volume_original=volume,
        )  # fmt: skip
        duracao_total = max(info.duration, fim_fala + FOLGA_FINAL_S)
        transcricao = dublagem.transcricao_final(
            encaixes, grupos, textos, exato=exato,
            idioma=str(traducao.get("idioma") or falada.get("idioma") or ""),
            tempos=tempos, duracao_total=duracao_total,
            fonte=f"{falada.get('fonte_dos_tempos') or 'voz gerada'}, reposicionados no encaixe",
        )  # fmt: skip
        arquivo = ctx.workdir / "transcricao.json"
        arquivo.write_text(json.dumps(transcricao, ensure_ascii=False, indent=1), "utf-8")
        if manter:
            original = (f"misturado baixo (volume {volume:g}) por baixo da dublagem: a voz "
                        "original vaza junto (não há separação de voz e fundo)")  # fmt: skip
        elif ctx.params.get("manter_som_original"):
            original = "o vídeo original não tem som: nada para misturar"
        else:
            original = "descartado (trocado pela dublagem)"
        basis.update(
            tipo="cpu-local",
            aviso="dublagem SEM sincronia de boca: a boca no vídeo continua no idioma original",
            segmentos=[e.relatorio() for e in encaixes],
            segmentos_da_traducao=len(segs),
            frases_encaixadas=len(frases),
            mapeamento="exato (palavra a palavra)" if exato else "proporcional (aproximado)",
            tempos=tempos,
            duracao_video_s=round(info.duration, 3),
            duracao_fala_gerada_s=round(dur_fala, 3),
            fim_da_fala_s=round(fim_fala, 3),
            vai_congelar_s=round(max(0.0, duracao_total - info.duration), 3),
            maior_fator=round(max((e.fator for e in encaixes), default=1.0), 3),
            audio_original=original,
        )
        return {"audio": dst, "transcricao": arquivo}

    def _stills(self, ctx: RunContext, basis: dict[str, Any]) -> dict[str, Path]:
        """Vídeo a partir das imagens das cenas + narração (receita `criar`, SPEC-007).

        Entradas: imagens (uma por cena, na ordem), audio + transcricao (a narração, com
        tempo por palavra) e roteiro (as falas e os textos de tela). Regras em `media/cenas`.
        """
        from fabrica.media import cenas

        transcricao = None
        if "transcricao" in ctx.inputs:
            transcricao = _ler_json(ctx.one("transcricao"), "a transcrição da narração", "voz")
        roteiro = _ler_json(ctx.one("roteiro"), "o roteiro", "roteiro")
        try:
            outputs, medidas = cenas.montar_etapa(
                ctx.many("imagens"), ctx.one("audio"), transcricao, roteiro, ctx.workdir,
                ctx.params,
            )  # fmt: skip
        except ValueError as exc:
            raise ProviderError(str(exc)) from exc
        basis.update(medidas)
        return outputs

    def _blocks(self, ctx: RunContext, basis: dict[str, Any]) -> dict[str, Path]:
        """Vídeo por blocos (fabrica/blocos): o vídeo de um bloco grátis ou a montagem final."""
        from fabrica.blocos import executar

        try:
            outputs, medidas = executar.rodar(ctx)
        except ValueError as exc:
            raise ProviderError(str(exc)) from exc
        basis.update(medidas)
        return outputs

    def _conform(self, ctx: RunContext, basis: dict[str, Any]) -> dict[str, Path]:
        out, measures = ffmpeg.conform(
            ctx.one("video"), ctx.one("original"), ctx.workdir / "ajustado.mp4"
        )
        basis.update(measures)
        return {"video": out}

    def _cut(self, ctx: RunContext) -> dict[str, Path]:
        out = ffmpeg.cut(
            ctx.one("video"),
            ctx.workdir / "recorte.mp4",
            start=float(ctx.params["start"]),
            end=float(ctx.params["end"]),
        )
        return {"video": out}

    def _frame(self, ctx: RunContext) -> dict[str, Path]:
        out = ffmpeg.frame_at(
            ctx.one("video"), ctx.workdir / "quadro.png", t=float(ctx.params.get("t", 0.0))
        )
        return {"imagem": out}

    def _concat(self, ctx: RunContext) -> dict[str, Path]:
        out = ffmpeg.concat(
            ctx.many("partes"),
            ctx.workdir / "montagem.mp4",
            width=int(ctx.params["width"]),
            height=int(ctx.params["height"]),
            fps=float(ctx.params["fps"]),
        )
        return {"video": out}

    def _compare(self, ctx: RunContext) -> dict[str, Path]:
        out = ffmpeg.side_by_side(
            ctx.one("esquerda"),
            ctx.one("direita"),
            ctx.workdir / "comparacao.mp4",
            left_label=ctx.params.get("left_label", "ORIGINAL"),
            # O rótulo do lado novo diz de onde ele veio: simulação nunca passa por IA.
            right_label=f"{ctx.params.get('right_label', 'FABRICA')} - "
            f"{_LABEL.get(ctx.upstream_evidence, 'SIMULADO')}",
        )
        return {"video": out}

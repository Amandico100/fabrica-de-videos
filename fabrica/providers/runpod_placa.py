# ruff: noqa: E501  (chamadas e textos ao fundador ficam numa linha só; fmt: skip nos blocos)
"""Provedores da capacidade `video.animate_base`: anima a imagem-base de CADA tomada com a atuação
do vídeo original, numa sessão de placa alugada por tempo (uma máquina para o trabalho inteiro).

- `runpod-placa-wan-animate2` (de verdade, PAGO): RunPod, Wan-Animate-2 destilado + Seed-VC.
  Reserva no teto o teto da sessão (pior caso); grava o custo real = minutos ligada × US$/h.
  Manda a atuação, a imagem-base e a fala para a placa: é `externo` (vídeo de terceiros só sai
  quando a SPEC-017 trouxer a chave por projeto; até lá o motor recusa).
- `simulado-placa` (de mentira, grátis): o mesmo encanamento contra o RunPod de mentira
  (`fabrica.placa.falso`). Tudo sai "simulado", com a faixa SIMULADO queimada na imagem.

Saídas: `video_tNNN` (cada tomada montada: duração e cadência do original, áudio = voz convertida
ou silêncio, nunca o som gravado do original), `variante_tNNN_K` (no máximo, as outras gerações) e
`relatorio` (tempos, medidas, escolha, procedência e a conta da sessão).
"""

from __future__ import annotations

import json
import logging
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.placa import custo
from fabrica.providers.base import NotCharged, RunContext, RunResult

if TYPE_CHECKING:  # importados na hora do uso: fabrica.placa.sessao importa providers.base
    from fabrica.placa.falso import ApiFalsa
    from fabrica.placa.fluxo import Fluxo, Pedido
    from fabrica.placa.sessao import ApiRunPod, ErroPlaca, Sessao

log = logging.getLogger("fabrica.placa")

MODELO = "Wan-Animate-2 destilado int8 (ComfyUI) + Seed-VC v1, placa alugada no RunPod"


def texto_do_personagem(params: dict[str, Any]) -> str:
    """O "positivo" do Wan-Animate-2: quem é o personagem e onde ele está (inglês rende melhor)."""
    if str(params.get("texto_wan") or "").strip():
        return str(params["texto_wan"]).strip()
    quem = str(params.get("descricao_personagem") or "").strip() or "the person in the reference image"
    roupa = str(params.get("roupa") or "").strip()
    cenario = str(params.get("cenario") or "").strip() or "the same place as in the reference image"
    return (
        f"Character description: {quem}{f', wearing {roupa}' if roupa else ''}, talking to the "
        "camera with natural facial expressions, precise lip movements and hand gestures.\n"
        f"Background description: {cenario}, static camera, photorealistic."
    )


def _duracoes(params: dict[str, Any]) -> list[float]:
    tomadas = params.get("tomadas") or []
    if not tomadas:
        raise NotCharged("a etapa de placa não recebeu a lista de tomadas")
    return [float(t["duracao"]) for t in tomadas]


def _lado_curto(params: dict[str, Any]) -> int:
    """`resolucao_placa` do trabalho: 480 (padrão) ou 720. Inválido: recusa antes de cobrar."""
    try:
        return custo.lado_curto_da_placa(params.get("resolucao_placa"))
    except ValueError as exc:
        raise NotCharged(f"{exc}. Nada foi cobrado.") from exc


class _PlacaBase:
    """O encanamento comum ao provedor de verdade e ao simulado."""

    id = ""
    evidencia = Evidence.GENERATIVE
    rotulo_cache = "real"

    def __init__(self, *, medidor: Callable[[Path, Path], dict[str, Any]] | None = None,
                 medidor_boca: Callable[..., dict[str, Any]] | None = None):  # fmt: skip
        self.medidor = medidor
        self.medidor_boca = medidor_boca

    # --- a ser trocado pelo de verdade / simulado
    def _api(self, ctx: RunContext) -> tuple[ApiRunPod, Callable[[], float], Callable[[float], None]]:
        raise NotImplementedError

    def _preco_referencia(self, ctx: RunContext) -> float:
        return float((ctx.entry.get("custo") or {}).get("usd_por_hora_referencia")
                     or custo.PRECO_REFERENCIA_H.valor)  # fmt: skip

    def estimativa(self, ctx: RunContext) -> custo.Estimativa:
        p = ctx.params
        lado = _lado_curto(p)
        if p.get("fala_nova"):  # fala nova na mesma sessão: placa de 48 GB (A40) + InfiniteTalk
            est = custo.estimar(
                _duracoes(p), p.get("qualidade"), placa=custo.PLACA_FALA,
                usd_por_hora=custo.PRECO_FALA_H.valor, usd_brl=get_settings().usd_brl, voz=False,
                lado_curto=lado,
            )  # fmt: skip
            audio = ctx.inputs.get("audio_novo")
            audio = audio[0] if isinstance(audio, list) and audio else audio
            if isinstance(audio, Path) and audio.is_file():
                from fabrica.media import audio as m_audio

                dur = m_audio.duracao(audio)
            else:
                dur = float(p.get("fala_duracao_s") or sum(_duracoes(p)))
            return custo.acrescentar_fala(est, dur, teto_usd=p.get("teto_placa_usd") or None)
        return custo.estimar(
            _duracoes(p), p.get("qualidade"), usd_por_hora=self._preco_referencia(ctx),
            usd_brl=get_settings().usd_brl, teto_usd=p.get("teto_placa_usd") or None,
            camadas=bool(p.get("camadas")), lado_curto=lado,
        )  # fmt: skip

    def _pedido(self, ctx: RunContext) -> Pedido:
        from fabrica.placa.fluxo import TEXTO_FUNDO_PADRAO, TEXTO_POSE_PADRAO, Pedido, Tomada

        p = ctx.params
        nivel = custo.nivel(p.get("qualidade"))
        lado = _lado_curto(p)
        guias, imagens = ctx.many("guias"), ctx.many("imagens")
        tomadas_p = p.get("tomadas") or []
        if not (len(guias) == len(imagens) == len(tomadas_p)):
            raise NotCharged(
                f"a etapa de placa recebeu {len(guias)} vídeos, {len(imagens)} imagens-base e "
                f"{len(tomadas_p)} tomadas: precisam ser iguais"
            )
        voz_alvo = ctx.inputs.get("voz_alvo")
        if isinstance(voz_alvo, list):
            voz_alvo = voz_alvo[0] if voz_alvo else None
        audio_novo = ctx.inputs.get("audio_novo")  # fala nova: substitui a troca de voz
        if isinstance(audio_novo, list):
            audio_novo = audio_novo[0] if audio_novo else None
        if p.get("fala_nova") and audio_novo is None:
            raise NotCharged("a fala nova não chegou à etapa de placa (falta o áudio novo). Nada foi cobrado.")
        if audio_novo is not None:
            voz_alvo = None
        elif nivel.voz and voz_alvo is None:
            raise NotCharged(
                f"o nível {nivel.nome} troca a voz pela do personagem e falta a amostra da voz "
                "(voz_alvo). Mande uma amostra de 10 a 30 s ou use o nível rascunho. Nada foi "
                "cobrado."
            )
        cenario = ctx.inputs.get("cenario_limpo")
        if isinstance(cenario, list):
            cenario = cenario[0] if cenario else None
        if p.get("camadas") and cenario is None:
            raise NotCharged("as camadas precisam da imagem do cenário sem pessoa (referência de "
                             "cenário da biblioteca). Nada foi cobrado.")  # fmt: skip
        tomadas = [
            Tomada(chave=str(t["chave"]), guia=g, imagem=i, duracao=float(t["duracao"]))
            for t, g, i in zip(tomadas_p, guias, imagens, strict=True)
        ]
        return Pedido(
            tomadas=tomadas, nivel=nivel, texto=texto_do_personagem(p),
            texto_pose=str(p.get("texto_pose") or TEXTO_POSE_PADRAO),
            semente=int(p.get("semente") or 42), voz_alvo=voz_alvo if nivel.voz else None,
            fps_saida=float(p.get("fps_saida") or 30), largura_saida=int(p.get("largura_saida") or 1080),
            altura_saida=int(p.get("altura_saida") or 1920), rotulo_cache=self.rotulo_cache,
            camadas=bool(p.get("camadas")), cenario_limpo=cenario,
            texto_fundo=str(p.get("texto_fundo") or "").strip() or TEXTO_FUNDO_PADRAO,
            recorte_extra=str(p.get("recorte_extra") or "").strip(),
            audio_novo=audio_novo, texto_fala=str(p.get("texto_fala") or "").strip(),
            lado_curto=lado,
        )  # fmt: skip

    def _procedencia(self, ctx: RunContext) -> dict[str, Any]:
        fonte = ctx.params.get("fonte") or {}
        return {
            "fonte": fonte,
            "o_que_veio_da_fonte": [
                "movimento, gestos e expressão (o recorte de cada tomada guiou o modelo)",
                "o primeiro quadro de cada tomada (pose da imagem-base, refeita por IA)",
                *(["a fala de cada tomada, convertida para a voz do personagem (o som gravado "
                   "não entra)"] if custo.nivel(ctx.params.get("qualidade")).voz else []),
            ],
            "o_que_nao_entra_no_video_final": [
                "nenhuma imagem do original (a imagem é gerada a partir da imagem-base)",
                "nenhum som gravado do original (áudio = voz convertida ou silêncio)",
            ],
            "espelhado": bool(ctx.params.get("espelhar")),
            "para_parar_de_usar_esta_fonte": "procure os trabalhos com esta fonte_id e apague os "
            "vídeos entregues; a fonte pode ser apagada sem perder o resto do projeto",
        }  # fmt: skip

    def run(self, ctx: RunContext) -> RunResult:
        from fabrica.placa.fluxo import Fluxo, medir_identidade
        from fabrica.placa.sessao import ErroPlaca, Limites, Sessao

        settings = get_settings()
        est = self.estimativa(ctx)
        pedido = self._pedido(ctx)
        api, relogio, dormir = self._api(ctx)
        p = ctx.params

        def abrir(_previsto_min: float) -> Sessao:
            limites = Limites(
                teto_usd=est.teto_usd,
                prazo_max_min=float(p.get("prazo_max_min") or 60),
                espera_placa_min=float(p.get("espera_placa_min") or 15),
                nome=f"fabrica-motor-{ctx.workdir.name[-8:].lower()}",
            )  # fmt: skip
            return Sessao(api, limites, relogio=relogio, dormir=dormir, avisar=log.info)

        fluxo = Fluxo(pedido, pasta=ctx.workdir / "placa",
                      cache=settings.data_dir / "placa" / "cache" / self.rotulo_cache,
                      abrir_sessao=abrir, medidor=self.medidor or medir_identidade,
                      medidor_boca=self._medidor_boca(),
                      fundos=settings.data_dir / "placa" / "fundos" / self.rotulo_cache,
                      avisar=log.info)  # fmt: skip
        try:
            resultado = fluxo.rodar()
        except NotCharged:
            raise
        except Exception as exc:  # noqa: BLE001 - toda falha sai com o gasto e o que fazer
            if fluxo.sessao is None or not fluxo.sessao.tentativas:
                sobra = fluxo.sessao.aviso_de_sobra() if fluxo.sessao is not None else None
                raise NotCharged(
                    f"a etapa de placa falhou antes de ligar qualquer placa (nada foi cobrado): "
                    f"{exc}" + (f" {sobra}" if sobra else "")
                ) from exc
            motivo = str(exc) if isinstance(exc, ErroPlaca) else f"falha na montagem local: {exc}"
            raise self._erro(fluxo, est, motivo) from exc
        sessao = fluxo.sessao
        if sessao is not None and (sobra := sessao.aviso_de_sobra()):
            raise self._erro(fluxo, est, sobra + " O vídeo ficou guardado: tentar de novo não "
                             "liga placa nenhuma.")  # fmt: skip
        outputs: dict[str, Path] = {f"video_{k}": v for k, v in resultado.clipes.items()}
        extras = ctx.workdir / "variantes"
        for k, lista in resultado.variantes.items():
            if len(lista) > 1:
                for n, v in enumerate(lista, start=1):
                    copia = extras / f"{k}_{n}.mp4"
                    copia.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(v, copia)  # o cache fica; o depósito leva a cópia
                    outputs[f"variante_{k}_{n}"] = copia
        if fluxo.fundo_cache is not None and fluxo.fundo_cache.is_file():
            copia = ctx.workdir / "fundo_vivo.mp4"
            shutil.copy2(fluxo.fundo_cache, copia)  # o cache fica (próximos vídeos do cenário)
            outputs["fundo_vivo"] = copia
        if resultado.fala is not None:  # fala nova: o vídeo inteiro dublado (mesma sessão)
            outputs["video_fala"] = resultado.fala
            if len(resultado.variantes_fala) > 1:
                for n, v in enumerate(resultado.variantes_fala, start=1):
                    copia = extras / f"fala_{n}.mp4"
                    copia.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(v, copia)
                    outputs[f"variante_fala_{n}"] = copia
        relatorio = resultado.relatorio | {
            "nivel": pedido.nivel.id, "modelo": MODELO, "estimativa_antes": est.como_dict(),
            "procedencia": self._procedencia(ctx),
            **({"conta_da_sessao": sessao.base_custo()} if sessao else {}),
        }  # fmt: skip
        rel = ctx.workdir / "relatorio_placa.json"
        rel.write_text(json.dumps(relatorio, indent=1, ensure_ascii=False, default=str),
                       encoding="utf-8")  # fmt: skip
        outputs["relatorio"] = rel
        return self._resultado(outputs, sessao, est, relatorio)

    def _medidor_boca(self) -> Callable[..., dict[str, Any]]:
        from fabrica.media import boca

        return self.medidor_boca or boca.medir

    def _erro(self, fluxo: Fluxo, est: custo.Estimativa, motivo: str) -> ErroPlaca:
        from fabrica.placa.sessao import ErroPlaca

        sessao = fluxo.sessao
        gasto = 0.0
        base: dict[str, Any] = {"estimativa_antes": est.como_dict(), "relatorio": fluxo.relatorio}
        if sessao is not None:
            base |= sessao.base_custo()
            # Medido para as apagadas; pior caso (até a hora marcada) para as que não sumiram.
            gasto = sessao.custo_pior_caso_usd()
            if any(not t.apagada for t in sessao.tentativas):
                base["aviso"] = "máquina não confirmada como apagada: contado o pior caso"
            elif sessao.conferencia and not sessao.conferencia.get("zero", True):
                base["aviso"] = "a conferência final da conta não deu zero: " + (
                    sessao.aviso_de_sobra() or "")
        texto = f"{motivo} Gasto desta sessão: US$ {gasto:.2f} (teto US$ {est.teto_usd:.2f})."
        return ErroPlaca(texto, custo_parcial_usd=gasto if gasto > 0 else None,
                         base_custo_parcial=base,
                         custo_exato=sessao is not None and sessao.custo_e_exato())  # fmt: skip

    def _resultado(self, outputs: dict[str, Path], sessao: Sessao | None, est: custo.Estimativa,
                   relatorio: dict[str, Any]) -> RunResult:  # fmt: skip
        raise NotImplementedError


class RunPodPlacaWan(_PlacaBase):
    """De verdade: liga placa no RunPod (PAGO). Precisa de RUNPOD_API_KEY e teto no .env."""

    id = "runpod-placa-wan-animate2"
    metered = True
    externo = True  # atuação, imagem-base e fala saem desta máquina para a placa alugada
    rotulo_cache = "real"

    def __init__(self, *, api: ApiRunPod | None = None, relogio: Callable[[], float] | None = None,
                 dormir: Callable[[float], None] | None = None, **kw: Any) -> None:  # fmt: skip
        super().__init__(**kw)
        self._api_fixa, self._relogio, self._dormir = api, relogio, dormir

    def _api(self, ctx: RunContext) -> tuple[ApiRunPod, Callable[[], float], Callable[[float], None]]:
        import time

        from fabrica.placa.sessao import ApiRunPodHttp

        api = self._api_fixa or ApiRunPodHttp(get_settings().secret("runpod_api_key"))
        return api, self._relogio or time.monotonic, self._dormir or time.sleep

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        """Reserva = teto da sessão (pior caso). O previsto vai na base, em R$ por minuto."""
        est = self.estimativa(ctx)
        return round(est.teto_usd, 4), {
            "reserva": "teto da sessão de placa (pior caso): a máquina é apagada antes de passar "
            "dele",
            "previsto": est.como_dict(),
            "texto": est.texto(),
            "niveis": custo.todos_os_niveis(_duracoes(ctx.params),
                                            usd_por_hora=self._preco_referencia(ctx),
                                            usd_brl=get_settings().usd_brl,
                                            lado_curto=_lado_curto(ctx.params)),  # fmt: skip
        }

    def _resultado(self, outputs: dict[str, Path], sessao: Sessao | None, est: custo.Estimativa,
                   relatorio: dict[str, Any]) -> RunResult:  # fmt: skip
        if sessao is None:
            # Tudo veio do cache (uma tentativa anterior já pagou): nenhuma placa ligada agora.
            # Custo simbólico > 0 para o motor trocar a reserva pelo real (ele mantém a
            # reserva quando o custo informado é zero).
            return RunResult(outputs=outputs, evidence=self.evidencia, model=MODELO,
                             model_version=f"nivel {est.nivel}", cost_usd=0.0001,
                             cost_basis={"tipo": "placa por tempo", "custo_medido": True,
                                         "motivo": "nenhuma placa ligada nesta tentativa: tudo "
                                         "veio do que uma tentativa anterior já pagou",
                                         "estimativa_antes": est.como_dict(),
                                         **({"avisos": relatorio["avisos"]} if relatorio.get("avisos") else {})})  # fmt: skip
        gasto = sessao.custo_usd()
        base = sessao.base_custo() | {"estimativa_antes": est.como_dict(),
                                      "reaproveitado": relatorio.get("reaproveitado_do_cache")}  # fmt: skip
        if relatorio.get("avisos"):
            base["avisos"] = relatorio["avisos"]  # ex.: boca abaixo do piso (alerta, não trava)
        segundos = sum(t.get("duracao_s", 0) for t in relatorio.get("tomadas", {}).values())
        if segundos:
            base["brl_por_minuto_real"] = round(gasto * get_settings().usd_brl / (segundos / 60), 2)
        return RunResult(outputs=outputs, evidence=self.evidencia, model=MODELO,
                         model_version=f"nivel {est.nivel}", cost_usd=round(max(gasto, 0.0001), 6),
                         cost_basis=base)  # fmt: skip


class SimuladoPlaca(_PlacaBase):
    """De mentira: o mesmo encanamento contra o RunPod falso. Grátis, sempre "simulado"."""

    id = "simulado-placa"
    evidencia = Evidence.SIMULATED
    rotulo_cache = "simulado"

    def __init__(self, *, falhar: set[str] | None = None, **kw: Any) -> None:
        from fabrica.media import boca

        kw.setdefault("medidor_boca", boca.nao_mede("simulado: não há boca de verdade para medir"))
        super().__init__(**kw)
        self.falhar = set(falhar or ())
        self.ultima_api: ApiFalsa | None = None

    def _api(self, ctx: RunContext) -> tuple[ApiRunPod, Callable[[], float], Callable[[float], None]]:
        from fabrica.placa.falso import ApiFalsa, RelogioFalso

        relogio = RelogioFalso()
        api = ApiFalsa(ctx.workdir / "runpod_falso", relogio=relogio, falhar=self.falhar)
        self.ultima_api = api
        return api, relogio, relogio.dormir

    def _resultado(self, outputs: dict[str, Path], sessao: Sessao | None, est: custo.Estimativa,
                   relatorio: dict[str, Any]) -> RunResult:  # fmt: skip
        base: dict[str, Any] = {"ficticio": True, "estimativa_antes": est.como_dict(),
                                "aviso": "simulado: nenhuma placa foi ligada e nenhuma IA rodou"}  # fmt: skip
        if sessao is not None:
            base["sessao_de_mentira"] = sessao.base_custo()
        return RunResult(outputs=outputs, evidence=self.evidencia, model="simulado",
                         cost_basis=base)  # fmt: skip

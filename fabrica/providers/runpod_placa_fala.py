# ruff: noqa: E501  (chamadas e textos ao fundador ficam numa linha só; fmt: skip nos blocos)
"""Provedores da fala nova (`video.redub`) e do apresentador do zero (`video.talking_head`):
InfiniteTalk numa sessão de placa alugada por tempo (prova 23, 11/12/2026).

- `runpod-placa-infinitetalk-v2v` (de verdade, PAGO): vídeo + áudio novo → o mesmo vídeo com a boca
  no áudio novo (boca 6,91 na prova; refaz também mãos e cabeça).
- `runpod-placa-infinitetalk-i2v` (de verdade, PAGO): imagem do personagem + áudio → vídeo falando
  (boca 8,56 na prova).
- `simulado-placa-fala` (de mentira, grátis): o mesmo encanamento contra o RunPod de mentira; atende
  as duas capacidades. Tudo sai "simulado", com a faixa SIMULADO queimada na imagem.

Reserva no teto o teto da sessão (pior caso); grava o custo real = minutos ligada × US$/h. Manda o
vídeo (ou a imagem) e o áudio para a placa: é `externo` (vídeo de terceiros fica travado pelo motor).

Saídas: `video` (o escolhido, com o áudio novo, no tamanho e cadência pedidos), `variante_N` (no
máximo, todas as gerações montadas) e `relatorio` (trechos, tempos, boca, identidade, escolha,
avisos e a conta da sessão).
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
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult

if TYPE_CHECKING:  # importados na hora do uso: fabrica.placa.sessao importa providers.base
    from fabrica.placa.fala import Fala, PedidoFala
    from fabrica.placa.falso import ApiFalsa
    from fabrica.placa.sessao import ApiRunPod, ErroPlaca, Sessao

log = logging.getLogger("fabrica.placa")

MODOS = {Cap.REDUB: "v2v", Cap.TALKING_HEAD: "i2v"}


def _um(ctx: RunContext, nome: str) -> Path | None:
    valor = ctx.inputs.get(nome)
    if isinstance(valor, list):
        valor = valor[0] if valor else None
    return valor


class _FalaBase:
    """O encanamento comum aos provedores de verdade e ao simulado."""

    id = ""
    evidencia = Evidence.GENERATIVE
    rotulo_cache = "real"
    capacidades: tuple[str, ...] = (Cap.REDUB, Cap.TALKING_HEAD)

    def __init__(self, *, medidor: Callable[[Path, Path], dict[str, Any]] | None = None,
                 medidor_boca: Callable[..., dict[str, Any]] | None = None):  # fmt: skip
        self.medidor = medidor
        self.medidor_boca = medidor_boca

    def _api(self, ctx: RunContext) -> tuple[ApiRunPod, Callable[[], float], Callable[[float], None]]:
        raise NotImplementedError

    def _modo(self, ctx: RunContext) -> str:
        if ctx.capability not in self.capacidades or ctx.capability not in MODOS:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        return MODOS[ctx.capability]

    def _preco_referencia(self, ctx: RunContext) -> float:
        return float((ctx.entry.get("custo") or {}).get("usd_por_hora_referencia")
                     or custo.PRECO_FALA_H.valor)  # fmt: skip

    def _duracao(self, ctx: RunContext) -> float:
        """Duração da fala: o áudio, se já existe; senão a pedida (o painel estima antes)."""
        audio = _um(ctx, "audio")
        if audio is not None and Path(audio).is_file():
            from fabrica.media import audio as m_audio

            return m_audio.duracao(Path(audio))
        for nome in ("duracao_s", "duracao_alvo_s"):
            if ctx.params.get(nome) not in (None, ""):
                return float(ctx.params[nome])
        raise NotCharged("para estimar a placa da fala falta o áudio (ou a duração em segundos). Nada foi cobrado.")

    def estimativa(self, ctx: RunContext) -> custo.Estimativa:
        p = ctx.params
        return custo.estimar_fala(self._duracao(ctx), self._modo(ctx), p.get("qualidade"),
                                  usd_por_hora=self._preco_referencia(ctx), usd_brl=get_settings().usd_brl,
                                  teto_usd=p.get("teto_placa_usd") or None)  # fmt: skip

    def _pedido(self, ctx: RunContext) -> PedidoFala:
        from fabrica.placa.fala import PedidoFala, texto_da_fala

        p, modo = ctx.params, self._modo(ctx)
        audio = _um(ctx, "audio")
        if audio is None:
            raise NotCharged("falta o áudio da fala. Nada foi cobrado.")
        video = _um(ctx, "video") if modo == "v2v" else None
        imagem = _um(ctx, "imagem") if modo == "i2v" else None
        if modo == "v2v" and video is None:
            raise NotCharged("a fala nova precisa do vídeo que vai ser dublado. Nada foi cobrado.")
        if modo == "i2v" and imagem is None:
            raise NotCharged("o apresentador precisa da imagem do personagem. Nada foi cobrado.")
        fps, largura, altura = 30.0, 1080, 1920
        if video is not None:  # fala nova avulsa: mesmo tamanho e cadência do vídeo de entrada
            from fabrica.media import ffmpeg

            info = ffmpeg.probe(video)
            fps, largura, altura = info.fps or 30.0, info.width, info.height
        return PedidoFala(
            modo=modo, audio=audio, nivel=custo.nivel_fala(p.get("qualidade")), video=video, imagem=imagem,
            texto=texto_da_fala(p), semente=int(p.get("semente") or custo.FALA_SEMENTE),
            rotulo_cache=self.rotulo_cache, fps_saida=float(p.get("fps_saida") or fps),
            largura_saida=int(p.get("largura_saida") or largura) // 2 * 2,
            altura_saida=int(p.get("altura_saida") or altura) // 2 * 2, nome=modo,
        )  # fmt: skip

    def _medidor_boca(self) -> Callable[..., dict[str, Any]]:
        from fabrica.media import boca

        return self.medidor_boca or boca.medir

    def run(self, ctx: RunContext) -> RunResult:
        from fabrica.placa.fala import Fala
        from fabrica.placa.fluxo import medir_identidade
        from fabrica.placa.sessao import ErroPlaca, Limites, Sessao

        settings = get_settings()
        est = self.estimativa(ctx)
        pedido = self._pedido(ctx)
        api, relogio, dormir = self._api(ctx)
        p = ctx.params

        def abrir(_previsto_min: float) -> Sessao:
            limites = Limites(
                teto_usd=est.teto_usd,
                prazo_max_min=float(p.get("prazo_max_min") or 45),
                espera_placa_min=float(p.get("espera_placa_min") or 15),
                placas=custo.PLACAS_FALA, ram_min_gb=40, disco_gb=100,
                nome=f"fabrica-fala-{ctx.workdir.name[-8:].lower()}",
            )  # fmt: skip
            return Sessao(api, limites, relogio=relogio, dormir=dormir, avisar=log.info)

        fala = Fala(pedido, pasta=ctx.workdir / "placa",
                    cache=settings.data_dir / "placa" / "cache_fala" / self.rotulo_cache, avisar=log.info)  # fmt: skip
        try:
            resultado = fala.rodar_sozinho(abrir, medidor_boca=self._medidor_boca(),
                                           medidor=self.medidor or medir_identidade)  # fmt: skip
        except NotCharged:
            raise
        except Exception as exc:  # noqa: BLE001 - toda falha sai com o gasto e o que fazer
            if fala.sessao is None or not fala.sessao.tentativas:
                sobra = fala.sessao.aviso_de_sobra() if fala.sessao is not None else None
                raise NotCharged(f"a fala falhou antes de ligar qualquer placa (nada foi cobrado): {exc}"
                                 + (f" {sobra}" if sobra else "")) from exc
            motivo = str(exc) if isinstance(exc, ErroPlaca) else f"falha na montagem local: {exc}"
            raise self._erro(fala, est, motivo) from exc
        sessao = fala.sessao
        if sessao is not None and (sobra := sessao.aviso_de_sobra()):
            raise self._erro(fala, est, sobra + " O vídeo ficou guardado: tentar de novo não liga placa nenhuma.")
        outputs: dict[str, Path] = {"video": resultado.video}
        if len(resultado.variantes) > 1:
            for n, v in enumerate(resultado.variantes, start=1):
                copia = ctx.workdir / "variantes" / f"{n}.mp4"
                copia.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(v, copia)
                outputs[f"variante_{n}"] = copia
        relatorio = resultado.relatorio | {
            "modelo": self._modelo(), "estimativa_antes": est.como_dict(),
            "procedencia": self._procedencia(pedido.modo),
            **({"conta_da_sessao": sessao.base_custo()} if sessao else {}),
        }  # fmt: skip
        rel = ctx.workdir / "relatorio_fala.json"
        rel.write_text(json.dumps(relatorio, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        outputs["relatorio"] = rel
        return self._resultado(outputs, sessao, est, relatorio)

    def _modelo(self) -> str:
        from fabrica.placa.fala import MODELO_FALA

        return MODELO_FALA

    @staticmethod
    def _procedencia(modo: str) -> dict[str, Any]:
        if modo == "v2v":
            return {"o_que_veio_da_entrada": ["o vídeo de entrada (pessoa, cenário, gesto: refeitos por IA, "
                                              "parecidos, não idênticos)", "o áudio novo (a boca segue ele)"],
                    "o_que_nao_entra": ["o som do vídeo de entrada"]}  # fmt: skip
        return {"o_que_veio_da_entrada": ["a imagem do personagem (o vídeo todo é gerado por IA a partir dela)",
                                          "o áudio (a boca segue ele)"]}  # fmt: skip

    def _erro(self, fala: Fala, est: custo.Estimativa, motivo: str) -> ErroPlaca:
        from fabrica.placa.sessao import ErroPlaca

        sessao = fala.sessao
        gasto = 0.0
        base: dict[str, Any] = {"estimativa_antes": est.como_dict(), "relatorio": fala.relatorio}
        if sessao is not None:
            base |= sessao.base_custo()
            # Medido para as apagadas; pior caso (até a hora marcada) para as que não sumiram.
            gasto = sessao.custo_pior_caso_usd()
            if any(not t.apagada for t in sessao.tentativas):
                base["aviso"] = "máquina não confirmada como apagada: contado o pior caso"
            elif sessao.conferencia and not sessao.conferencia.get("zero", True):
                base["aviso"] = "a conferência final da conta não deu zero: " + (sessao.aviso_de_sobra() or "")
        texto = f"{motivo} Gasto desta sessão: US$ {gasto:.2f} (teto US$ {est.teto_usd:.2f})."
        return ErroPlaca(texto, custo_parcial_usd=gasto if gasto > 0 else None, base_custo_parcial=base,
                         custo_exato=sessao is not None and sessao.custo_e_exato())  # fmt: skip

    def _resultado(self, outputs: dict[str, Path], sessao: Sessao | None, est: custo.Estimativa,
                   relatorio: dict[str, Any]) -> RunResult:  # fmt: skip
        raise NotImplementedError


class _RunPodFala(_FalaBase):
    """De verdade: liga placa no RunPod (PAGO). Precisa de RUNPOD_API_KEY e teto no .env."""

    metered = True
    externo = True  # vídeo/imagem e áudio saem desta máquina para a placa alugada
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
            "reserva": "teto da sessão de placa (pior caso): a máquina é apagada antes de passar dele",
            "previsto": est.como_dict(),
            "texto": est.texto(),
            "niveis": custo.todos_os_niveis_fala(self._duracao(ctx), self._modo(ctx),
                                                 usd_por_hora=self._preco_referencia(ctx),
                                                 usd_brl=get_settings().usd_brl),  # fmt: skip
        }

    def _resultado(self, outputs: dict[str, Path], sessao: Sessao | None, est: custo.Estimativa,
                   relatorio: dict[str, Any]) -> RunResult:  # fmt: skip
        avisos = relatorio.get("avisos") or []
        if sessao is None:
            # Tudo veio do cache: nenhuma placa ligada agora. Custo simbólico > 0 para o motor
            # trocar a reserva pelo real (ele mantém a reserva quando o custo informado é zero).
            return RunResult(outputs=outputs, evidence=self.evidencia, model=self._modelo(),
                             model_version=f"nivel {est.nivel}", cost_usd=0.0001,
                             cost_basis={"tipo": "placa por tempo", "custo_medido": True,
                                         "motivo": "nenhuma placa ligada nesta tentativa: tudo veio do que "
                                         "uma tentativa anterior já pagou", "estimativa_antes": est.como_dict(),
                                         "boca": relatorio.get("boca"), "avisos": avisos})  # fmt: skip
        gasto = sessao.custo_usd()
        base = sessao.base_custo() | {"estimativa_antes": est.como_dict(), "boca": relatorio.get("boca"),
                                      "avisos": avisos}  # fmt: skip
        segundos = float(relatorio.get("duracao_s") or 0)
        if segundos:
            base["brl_por_minuto_real"] = round(gasto * get_settings().usd_brl / (segundos / 60), 2)
        return RunResult(outputs=outputs, evidence=self.evidencia, model=self._modelo(),
                         model_version=f"nivel {est.nivel}", cost_usd=round(max(gasto, 0.0001), 6),
                         cost_basis=base)  # fmt: skip


class RunPodPlacaFalaV2V(_RunPodFala):
    id = "runpod-placa-infinitetalk-v2v"
    capacidades = (Cap.REDUB,)


class RunPodPlacaFalaI2V(_RunPodFala):
    id = "runpod-placa-infinitetalk-i2v"
    capacidades = (Cap.TALKING_HEAD,)


class SimuladoPlacaFala(_FalaBase):
    """De mentira: o mesmo encanamento contra o RunPod falso. Grátis, sempre "simulado"."""

    id = "simulado-placa-fala"
    evidencia = Evidence.SIMULATED
    rotulo_cache = "simulado"

    def __init__(self, *, falhar: set[str] | None = None, **kw: Any) -> None:
        from fabrica.media import boca

        kw.setdefault("medidor_boca", boca.nao_mede("simulado: não há boca de verdade para medir"))
        kw.setdefault("medidor", lambda _v, _i: {"medido": False, "motivo": "simulado: não há rosto de verdade"})
        super().__init__(**kw)
        self.falhar = set(falhar or ())
        self.ultima_api: ApiFalsa | None = None

    def _api(self, ctx: RunContext) -> tuple[ApiRunPod, Callable[[], float], Callable[[float], None]]:
        from fabrica.placa.falso import ApiFalsa, RelogioFalso

        relogio = RelogioFalso()
        api = ApiFalsa(ctx.workdir / "runpod_falso", relogio=relogio, falhar=self.falhar,
                       opcoes=None)  # fmt: skip
        self.ultima_api = api
        return api, relogio, relogio.dormir

    def _resultado(self, outputs: dict[str, Path], sessao: Sessao | None, est: custo.Estimativa,
                   relatorio: dict[str, Any]) -> RunResult:  # fmt: skip
        base: dict[str, Any] = {"ficticio": True, "estimativa_antes": est.como_dict(),
                                "aviso": "simulado: nenhuma placa foi ligada e nenhuma IA rodou",
                                "boca": relatorio.get("boca"), "avisos": relatorio.get("avisos") or []}  # fmt: skip
        if sessao is not None:
            base["sessao_de_mentira"] = sessao.base_custo()
        return RunResult(outputs=outputs, evidence=self.evidencia, model="simulado", cost_basis=base)

# ruff: noqa: E501  (chamadas e textos ao fundador ficam numa linha só; fmt: skip nos blocos)
"""Voz ABERTA na placa alugada (VoxCPM2), pelas capacidades `audio.speech` e `audio.voice_design`.

- `runpod-placa-voxcpm2` (de verdade, PAGO): liga uma placa no RunPod, fala e apaga. Reserva no
  teto o teto da sessão (pior caso); grava o custo real = minutos ligada × US$/h. Manda o texto e a
  amostra de voz para a placa: é `externo`.
  - `audio.speech`: texto (ou a transcrição de entrada) → `audio` (WAV 44,1 kHz mono) +
    `transcricao` (formato do whisper-local, tempos "estimados" dentro de cada frase medida).
    A voz: `voz_referencia` (entrada de áudio; a amostra fixa do personagem, clonada) com
    `voz_referencia_texto` opcional, OU o parâmetro `descricao_voz` (voz desenhada pela descrição).
    Lote numa tarefa: `textos` (lista) fala todos numa sessão só → `audio_1`, `transcricao_1`, ...
  - `audio.voice_design`: `descricao` → `tomada_1..N` (N = `tomadas`, 3 por padrão), `melhor`
    (cópia da mais limpa pela medida local e grátis) e `medidas` (JSON com a medida de cada uma).
- `simulado-placa-voz` (de mentira, grátis): o mesmo encanamento contra o RunPod de mentira; a
  "voz" é um tom. Tudo sai "simulado".

Só compensa em lote: ligar a placa custa ~8 min fixos (≈ US$ 0,08 numa A40); uma narração
sozinha de 30 s sai mais cara que o ElevenLabs. `narracao.narrar_varios` fala uma fila numa
sessão só.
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
from fabrica.media import audio
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult, seed_for

if TYPE_CHECKING:  # importados na hora do uso: fabrica.placa.sessao importa providers.base
    from fabrica.placa.falso import ApiFalsa
    from fabrica.placa.narracao import Fala
    from fabrica.placa.sessao import ApiRunPod, ErroPlaca, Sessao

log = logging.getLogger("fabrica.placa.voz")


def _caminho(valor: Any) -> Path | None:
    if isinstance(valor, list):
        valor = valor[0] if valor else None
    return valor if isinstance(valor, Path) else None


class _PlacaVozBase:
    id = ""
    evidencia = Evidence.GENERATIVE
    rotulo_cache = "real"

    def _api(self, ctx: RunContext) -> tuple[ApiRunPod, Callable[[], float], Callable[[float], None]]:
        raise NotImplementedError

    def _preco(self, ctx: RunContext) -> float:
        from fabrica.placa import narracao

        return float((ctx.entry.get("custo") or {}).get("usd_por_hora_referencia") or narracao.PRECO_REFERENCIA_H.valor)

    # ---------------------------------------------------------------- o pedido
    def _falas(self, ctx: RunContext) -> list[Fala]:
        from fabrica.placa import narracao

        p = ctx.params
        if ctx.capability == Cap.VOICE_DESIGN:
            try:
                return narracao.falas_do_desenho(
                    str(p.get("descricao") or p.get("descricao_voz") or ""),
                    tomadas=int(p.get("tomadas") or narracao.TOMADAS_PADRAO),
                    texto=" ".join(str(p.get("texto_referencia") or "").split()) or narracao.TEXTO_REFERENCIA,
                    semente=seed_for(ctx, narracao.SEMENTE_DESENHO),
                )  # fmt: skip
            except ValueError as exc:
                raise NotCharged(f"{exc}. Nada foi cobrado.") from None
        if ctx.capability != Cap.SPEECH:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        textos = [" ".join(str(t).split()) for t in p.get("textos") or [] if str(t).strip()]
        texto = "" if textos else audio.texto_para_falar(p, ctx.inputs)
        if not texto and not textos:
            raise NotCharged("não há texto para falar: escreva o texto da narração ou use um vídeo com fala. Nada foi cobrado.")
        voz = narracao.Voz(referencia=_caminho(ctx.inputs.get("voz_referencia")),
                           referencia_texto=str(p.get("voz_referencia_texto") or ""),
                           descricao=str(p.get("descricao_voz") or ""))  # fmt: skip
        try:
            voz.conferir()
        except ValueError:
            raise NotCharged(
                "diga qual voz: a amostra fixa do personagem (crie uma com `fabrica placa voz-criar` ou "
                "envie uma) ou uma descrição da voz em `descricao_voz`. Nada foi cobrado."
            ) from None
        semente = seed_for(ctx, 42)
        if textos:  # lote: vários textos numa sessão só (saídas audio_1, transcricao_1, ...)
            return [narracao.Fala(nome=f"fala_{k}", texto=t, voz=voz, semente=semente) for k, t in enumerate(textos, start=1)]
        return [narracao.Fala(nome="fala", texto=texto, voz=voz, semente=semente)]

    def estimativa(self, ctx: RunContext) -> dict[str, Any]:
        from fabrica.placa import narracao

        return narracao.estimar_falas(self._falas(ctx), usd_por_hora=self._preco(ctx), usd_brl=get_settings().usd_brl,
                                      teto_usd=ctx.params.get("teto_placa_usd") or None)  # fmt: skip

    # ---------------------------------------------------------------- custo antes (para o painel)
    def entradas_do_custo(self, ctx: RunContext) -> tuple[str, ...]:
        return audio.entradas_do_custo_da_fala(ctx.params) if ctx.capability == Cap.SPEECH else ()

    def faixa_por_duracao(self, ctx: RunContext, segundos: float) -> dict[str, Any]:
        """💭 Sem o texto ainda: a sessão para `segundos` de fala (o fixo de ligar a placa pesa mais)."""
        from fabrica.placa import narracao

        est = narracao.estimar(segundos, usd_por_hora=self._preco(ctx), usd_brl=get_settings().usd_brl)
        return {"usd_min": est["previsto_usd"], "usd_max": est["teto_usd"],
                "base": f"sessão de placa para ~{segundos:.0f} s de fala: previsto até o teto sugerido"}  # fmt: skip

    # ---------------------------------------------------------------- execução
    def run(self, ctx: RunContext) -> RunResult:
        from fabrica.placa import narracao
        from fabrica.placa.sessao import Sessao

        settings = get_settings()
        falas = self._falas(ctx)
        est = narracao.estimar_falas(falas, usd_por_hora=self._preco(ctx), usd_brl=settings.usd_brl,
                                     teto_usd=ctx.params.get("teto_placa_usd") or None)  # fmt: skip
        api, relogio, dormir = self._api(ctx)
        p = ctx.params

        def abrir(_previsto_min: float) -> Sessao:
            lim = narracao.limites(est["teto_usd"], f"fabrica-voz-{ctx.workdir.name[-8:].lower()}",
                                   prazo_max_min=float(p.get("prazo_max_min") or 45),
                                   espera_placa_min=float(p.get("espera_placa_min") or 15))  # fmt: skip
            return Sessao(api, lim, relogio=relogio, dormir=dormir, avisar=log.info)

        cache = settings.data_dir / "placa" / "cache_voz" / self.rotulo_cache
        execucao: list[Any] = []
        try:
            if ctx.capability == Cap.VOICE_DESIGN:
                f0 = falas[0]
                r = narracao.desenhar_voz(f0.voz.descricao, pasta=ctx.workdir / "placa", cache=cache, abrir_sessao=abrir,
                                          tomadas=len(falas), texto=f0.texto, semente=f0.semente - 1,
                                          avisar=log.info, rotulo_cache=self.rotulo_cache, narrador=execucao)  # fmt: skip
            else:
                r = narracao.narrar_varios(falas, pasta=ctx.workdir / "placa", cache=cache, abrir_sessao=abrir,
                                           avisar=log.info, rotulo_cache=self.rotulo_cache, narrador=execucao)  # fmt: skip
        except NotCharged:
            raise
        except ValueError as exc:
            raise NotCharged(f"{exc}. Nada foi cobrado.") from None
        except Exception as exc:  # noqa: BLE001 - toda falha sai com o gasto e o que fazer
            sessao = execucao[0].sessao if execucao else None
            if sessao is None or not sessao.tentativas:
                sobra = sessao.aviso_de_sobra() if sessao is not None else None
                raise NotCharged(f"a voz na placa falhou antes de ligar qualquer placa (nada foi cobrado): {exc}" + (f" {sobra}" if sobra else "")) from exc
            raise self._erro(sessao, est, str(exc), execucao[0].relatorio) from exc
        sessao = r.sessao
        if sessao is not None and (sobra := sessao.aviso_de_sobra()):
            raise self._erro(sessao, est, sobra + " O áudio ficou guardado: tentar de novo não liga placa nenhuma.", r.relatorio)
        idioma = audio.idioma_curto(p.get("idioma")) or "pt"
        outputs: dict[str, Path] = {}
        if ctx.capability == Cap.VOICE_DESIGN:
            for nome, caminho in r.tomadas.items():
                outputs[nome] = caminho
            melhor = ctx.workdir / "melhor.wav"
            shutil.copy2(r.tomadas[r.melhor], melhor)
            outputs["melhor"] = melhor
            medidas = ctx.workdir / "medidas.json"
            medidas.write_text(json.dumps({"medidas": r.medidas, "melhor": r.melhor, "descricao": r.descricao,
                                           "referencia_texto": r.referencia_texto,
                                           "escolha": r.relatorio.get("escolha")}, ensure_ascii=False, indent=1),
                               encoding="utf-8")  # fmt: skip
            outputs["medidas"] = medidas
            segundos = sum(float(v.get("duracao_s") or 0) for v in r.medidas.values())
        else:
            segundos = 0.0
            for f in falas:
                sufixo = f.nome.removeprefix("fala")  # "" (um texto) ou "_1", "_2"... (lote)
                fala = r.audios[f.nome]
                duracao = audio.duracao(fala)
                transcricao = narracao.transcricao_estimada(r.pedacos[f.nome], duracao_total=duracao, idioma=idioma)
                arquivo = ctx.workdir / f"transcricao{sufixo}.json"
                arquivo.write_text(json.dumps(transcricao, ensure_ascii=False, indent=1), "utf-8")
                outputs[f"audio{sufixo}"] = fala
                outputs[f"transcricao{sufixo}"] = arquivo
                segundos += duracao
        return self._resultado(outputs, sessao, est, r.relatorio, segundos)

    def _erro(self, sessao: Sessao, est: dict[str, Any], motivo: str, relatorio: dict[str, Any]) -> ErroPlaca:
        from fabrica.placa.sessao import ErroPlaca

        # Medido para as máquinas que sumiram; pior caso para as que não confirmaram (sessao.py).
        gasto = sessao.custo_pior_caso_usd()
        base: dict[str, Any] = {"estimativa_antes": est, "relatorio": relatorio} | sessao.base_custo()
        if any(not t.apagada for t in sessao.tentativas):
            base["aviso"] = "máquina não confirmada como apagada: contado o pior caso"
        elif sessao.conferencia and not sessao.conferencia.get("zero", True):
            base["aviso"] = "a conferência final da conta não deu zero: " + (sessao.aviso_de_sobra() or "")
        texto = f"{motivo} Gasto desta sessão: US$ {gasto:.2f} (teto US$ {est['teto_usd']:.2f})."
        return ErroPlaca(texto, custo_parcial_usd=gasto if gasto > 0 else None, base_custo_parcial=base,
                         custo_exato=sessao.custo_e_exato())  # fmt: skip

    def _resultado(self, outputs: dict[str, Path], sessao: Sessao | None, est: dict[str, Any],
                   relatorio: dict[str, Any], segundos: float) -> RunResult:  # fmt: skip
        raise NotImplementedError


class RunPodPlacaVoxCPM2(_PlacaVozBase):
    """De verdade: liga placa no RunPod (PAGO). Precisa de RUNPOD_API_KEY e teto no .env."""

    id = "runpod-placa-voxcpm2"
    metered = True
    externo = True  # texto e amostra de voz saem desta máquina para a placa alugada
    rotulo_cache = "real"

    def __init__(self, *, api: ApiRunPod | None = None, relogio: Callable[[], float] | None = None,
                 dormir: Callable[[float], None] | None = None) -> None:  # fmt: skip
        self._api_fixa, self._relogio, self._dormir = api, relogio, dormir

    def _api(self, ctx: RunContext) -> tuple[ApiRunPod, Callable[[], float], Callable[[float], None]]:
        import time

        from fabrica.placa.sessao import ApiRunPodHttp

        api = self._api_fixa or ApiRunPodHttp(get_settings().secret("runpod_api_key"))
        return api, self._relogio or time.monotonic, self._dormir or time.sleep

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        """Reserva = teto da sessão (pior caso). O previsto vai na base."""
        est = self.estimativa(ctx)
        return round(est["teto_usd"], 4), {
            "reserva": "teto da sessão de placa (pior caso): a máquina é apagada antes de passar dele",
            "previsto": est, "texto": est["texto"],
        }  # fmt: skip

    def _resultado(self, outputs: dict[str, Path], sessao: Sessao | None, est: dict[str, Any],
                   relatorio: dict[str, Any], segundos: float) -> RunResult:  # fmt: skip
        from fabrica.placa import narracao

        if sessao is None:
            # Tudo veio do cache: nenhuma placa ligada agora. Custo simbólico > 0 para o motor
            # trocar a reserva pelo real (ele mantém a reserva quando o custo informado é zero).
            return RunResult(outputs=outputs, evidence=self.evidencia, model=narracao.MODELO,
                             model_version=narracao.VERSAO, cost_usd=0.0001,
                             cost_basis={"tipo": "placa por tempo", "custo_medido": True,
                                         "motivo": "nenhuma placa ligada nesta tentativa: tudo veio do que uma tentativa anterior já pagou",
                                         "estimativa_antes": est, "tempos": "estimados"})  # fmt: skip
        gasto = sessao.custo_usd()
        base = sessao.base_custo() | {"estimativa_antes": est, "reaproveitado": relatorio.get("reaproveitado_do_cache"),
                                      "tempos": "estimados", "relatorio": relatorio}  # fmt: skip
        if segundos:
            base["brl_por_minuto_de_fala_real"] = round(gasto * get_settings().usd_brl / (segundos / 60), 2)
        return RunResult(outputs=outputs, evidence=self.evidencia, model=narracao.MODELO,
                         model_version=narracao.VERSAO, cost_usd=round(max(gasto, 0.0001), 6), cost_basis=base)  # fmt: skip


class SimuladoPlacaVoz(_PlacaVozBase):
    """De mentira: o mesmo encanamento contra o RunPod falso. Grátis, sempre "simulado"."""

    id = "simulado-placa-voz"
    evidencia = Evidence.SIMULATED
    rotulo_cache = "simulado"

    def __init__(self, *, falhar: set[str] | None = None) -> None:
        self.falhar = set(falhar or ())
        self.ultima_api: ApiFalsa | None = None

    def _api(self, ctx: RunContext) -> tuple[ApiRunPod, Callable[[], float], Callable[[float], None]]:
        from fabrica.placa.falso import ApiFalsa, RelogioFalso

        relogio = RelogioFalso()
        api = ApiFalsa(ctx.workdir / "runpod_falso", relogio=relogio, falhar=set(self.falhar))
        self.ultima_api = api
        return api, relogio, relogio.dormir

    def _resultado(self, outputs: dict[str, Path], sessao: Sessao | None, est: dict[str, Any],
                   relatorio: dict[str, Any], segundos: float) -> RunResult:  # fmt: skip
        base: dict[str, Any] = {"ficticio": True, "estimativa_antes": est, "tempos": "estimados",
                                "aviso": "simulado: nenhuma placa foi ligada e nenhuma IA rodou (a voz é um tom)"}  # fmt: skip
        if sessao is not None:
            base["sessao_de_mentira"] = sessao.base_custo()
        return RunResult(outputs=outputs, evidence=self.evidencia, model="simulado", cost_basis=base)


# ---------------------------------------------------------------- fala para fala (o caminho aprovado)


class _PlacaFalaBase:
    """`audio.voice_convert`: gravação (`gravacao`) + voz-alvo do personagem (`voz_alvo`) → a mesma
    fala no timbre do personagem (Seed-VC 44 kHz). Saídas iguais às de `audio.speech`: `audio` e
    `transcricao` (a da gravação, que entra como `transcricao`: a duração não muda, então os tempos
    de palavra MEDIDOS pelo Whisper valem para o áudio convertido). Lote numa tarefa: `gravacoes`
    (lista) → `audio_1`, `transcricao_1`... (com `transcricoes` na mesma ordem)."""

    id = ""
    evidencia = Evidence.GENERATIVE
    rotulo_cache = "real"

    def _api(self, ctx: RunContext) -> tuple[ApiRunPod, Callable[[], float], Callable[[float], None]]:
        raise NotImplementedError

    def _preco(self, ctx: RunContext) -> float:
        from fabrica.placa import narracao

        return float((ctx.entry.get("custo") or {}).get("usd_por_hora_referencia") or narracao.PRECO_REFERENCIA_H.valor)

    def _entradas(self, ctx: RunContext) -> tuple[list[Path], Path, list[Path | None]]:
        if ctx.capability != Cap.VOICE_CONVERT:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        gravacoes = [g for g in (ctx.many("gravacoes") if "gravacoes" in ctx.inputs else
                                 ctx.many("gravacao") if "gravacao" in ctx.inputs else []) if isinstance(g, Path)]  # fmt: skip
        if not gravacoes:
            raise NotCharged("falta a gravação da fala (grave no celular, num lugar silencioso, e envie). Nada foi cobrado.")
        alvo = _caminho(ctx.inputs.get("voz_alvo"))
        if alvo is None:
            raise NotCharged("falta a voz do personagem (voz-alvo): envie uma amostra limpa ou crie a voz pela descrição. Nada foi cobrado.")
        chave = "transcricoes" if "transcricoes" in ctx.inputs else "transcricao"
        transcricoes: list[Path | None] = list(ctx.many(chave)) if chave in ctx.inputs else []
        transcricoes += [None] * (len(gravacoes) - len(transcricoes))
        return gravacoes, alvo, transcricoes

    def conferencia(self, ctx: RunContext) -> dict[str, Any]:
        """Grátis, nesta máquina, antes de gastar: a gravação e a voz-alvo (avisa, não bloqueia)."""
        from fabrica.media import limpeza_voz

        gravacoes, alvo, _ = self._entradas(ctx)
        avisos: list[str] = []
        gravs = {}
        for i, g in enumerate(gravacoes, start=1):
            c = limpeza_voz.conferir_gravacao(g)
            gravs[str(i)] = {k: c[k] for k in ("abafada", "ruidosa", "curta", "longa", "aviso")} | {"medidas": c["medidas"]}
            if c["aviso"]:
                avisos.append(f"gravação {i}: {c['aviso']}")
        a = limpeza_voz.conferir_alvo(alvo)
        if a["aviso"]:
            avisos.append(f"voz do personagem: {a['aviso']}")
        return {"gravacoes": gravs, "voz_alvo": {k: a[k] for k in ("abafada", "curta", "aviso")}, "avisos": avisos}

    def estimativa(self, ctx: RunContext) -> dict[str, Any]:
        from fabrica.placa import fala_para_fala as fpf

        gravacoes, alvo, _ = self._entradas(ctx)
        itens = [fpf.Conversao(f"fala_{i}", g, alvo) for i, g in enumerate(gravacoes, start=1)]
        return fpf.estimar_conversoes(itens, usd_por_hora=self._preco(ctx), usd_brl=get_settings().usd_brl,
                                      teto_usd=ctx.params.get("teto_placa_usd") or None)  # fmt: skip

    def run(self, ctx: RunContext) -> RunResult:
        from fabrica.placa import fala_para_fala as fpf
        from fabrica.placa import narracao
        from fabrica.placa.sessao import Sessao

        settings = get_settings()
        gravacoes, alvo, transcricoes = self._entradas(ctx)
        conf = self.conferencia(ctx)
        itens = [fpf.Conversao("fala" if len(gravacoes) == 1 else f"fala_{i}", g, alvo) for i, g in enumerate(gravacoes, start=1)]
        est = fpf.estimar_conversoes(itens, usd_por_hora=self._preco(ctx), usd_brl=settings.usd_brl,
                                     teto_usd=ctx.params.get("teto_placa_usd") or None)  # fmt: skip
        api, relogio, dormir = self._api(ctx)
        p = ctx.params

        def abrir(_previsto_min: float) -> Sessao:
            lim = narracao.limites(est["teto_usd"], f"fabrica-vc-{ctx.workdir.name[-8:].lower()}",
                                   prazo_max_min=float(p.get("prazo_max_min") or 45),
                                   espera_placa_min=float(p.get("espera_placa_min") or 15))  # fmt: skip
            return Sessao(api, lim, relogio=relogio, dormir=dormir, avisar=log.info)

        execucao: list[Any] = []
        try:
            r = fpf.converter_varios(itens, pasta=ctx.workdir / "placa", cache=settings.data_dir / "placa" / "cache_vc" / self.rotulo_cache,
                                     abrir_sessao=abrir, avisar=log.info, rotulo_cache=self.rotulo_cache, execucao=execucao)  # fmt: skip
        except NotCharged:
            raise
        except ValueError as exc:
            raise NotCharged(f"{exc}. Nada foi cobrado.") from None
        except Exception as exc:  # noqa: BLE001 - toda falha sai com o gasto e o que fazer
            sessao = execucao[0].sessao if execucao else None
            if sessao is None or not sessao.tentativas:
                sobra = sessao.aviso_de_sobra() if sessao is not None else None
                raise NotCharged(f"a troca de voz falhou antes de ligar qualquer placa (nada foi cobrado): {exc}" + (f" {sobra}" if sobra else "")) from exc
            raise _PlacaVozBase._erro(self, sessao, est, str(exc), execucao[0].relatorio) from exc  # type: ignore[arg-type]
        sessao = r.sessao
        if sessao is not None and (sobra := sessao.aviso_de_sobra()):
            raise _PlacaVozBase._erro(self, sessao, est, sobra + " O áudio ficou guardado: tentar de novo não liga placa nenhuma.", r.relatorio)  # type: ignore[arg-type]
        outputs: dict[str, Path] = {}
        segundos = 0.0
        for item, transc in zip(itens, transcricoes, strict=True):
            sufixo = item.nome.removeprefix("fala")
            convertido = r.audios[item.nome]
            duracao = audio.duracao(convertido)
            outputs[f"audio{sufixo}"] = convertido
            segundos += duracao
            if transc is not None and transc.is_file():
                dados = json.loads(transc.read_text(encoding="utf-8"))
                dados |= {"duracao": round(duracao, 3), "tempos": "medidos",
                          "fonte_dos_tempos": "transcrição da gravação original (Whisper local); a troca de voz mantém a duração, então os tempos valem para a voz convertida"}  # fmt: skip
                arquivo = ctx.workdir / f"transcricao{sufixo}.json"
                arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=1), "utf-8")
                outputs[f"transcricao{sufixo}"] = arquivo
        relatorio = r.relatorio | {"conferencia": conf}
        res = self._resultado(outputs, sessao, est, relatorio, segundos)
        if conf["avisos"]:
            res.cost_basis = res.cost_basis | {"avisos": conf["avisos"]}
        return res

    def _resultado(self, outputs: dict[str, Path], sessao: Sessao | None, est: dict[str, Any],
                   relatorio: dict[str, Any], segundos: float) -> RunResult:  # fmt: skip
        raise NotImplementedError


class RunPodPlacaSeedVCFala(_PlacaFalaBase):
    """De verdade: liga placa no RunPod (PAGO). Precisa de RUNPOD_API_KEY e teto no .env."""

    id = "runpod-placa-seedvc-fala"
    metered = True
    externo = True  # a gravação e a voz-alvo saem desta máquina para a placa alugada
    rotulo_cache = "real"

    def __init__(self, *, api: ApiRunPod | None = None, relogio: Callable[[], float] | None = None,
                 dormir: Callable[[float], None] | None = None) -> None:  # fmt: skip
        self._api_fixa, self._relogio, self._dormir = api, relogio, dormir

    _api = RunPodPlacaVoxCPM2._api

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        """Reserva = teto da sessão (pior caso). O previsto e os avisos da conferência vão na base."""
        est = self.estimativa(ctx)
        conf = self.conferencia(ctx)
        return round(est["teto_usd"], 4), {
            "reserva": "teto da sessão de placa (pior caso): a máquina é apagada antes de passar dele",
            "previsto": est, "texto": est["texto"], **({"avisos": conf["avisos"]} if conf["avisos"] else {}),
        }  # fmt: skip

    def _resultado(self, outputs: dict[str, Path], sessao: Sessao | None, est: dict[str, Any],
                   relatorio: dict[str, Any], segundos: float) -> RunResult:  # fmt: skip
        from fabrica.placa import fala_para_fala as fpf

        if sessao is None:
            return RunResult(outputs=outputs, evidence=self.evidencia, model=fpf.MODELO, model_version=fpf.VERSAO,
                             cost_usd=0.0001, cost_basis={"tipo": "placa por tempo", "custo_medido": True,
                                                          "motivo": "nenhuma placa ligada nesta tentativa: tudo veio do que uma tentativa anterior já pagou",
                                                          "estimativa_antes": est, "relatorio": relatorio})  # fmt: skip
        gasto = sessao.custo_usd()
        base = sessao.base_custo() | {"estimativa_antes": est, "relatorio": relatorio}
        if segundos:
            base["brl_por_minuto_de_fala_real"] = round(gasto * get_settings().usd_brl / (segundos / 60), 2)
        return RunResult(outputs=outputs, evidence=self.evidencia, model=fpf.MODELO, model_version=fpf.VERSAO,
                         cost_usd=round(max(gasto, 0.0001), 6), cost_basis=base)  # fmt: skip


class SimuladoPlacaSeedVCFala(_PlacaFalaBase):
    """De mentira: o mesmo encanamento contra o RunPod falso; a voz "convertida" é um tom com a
    duração da gravação (nunca a gravação original). Grátis, sempre "simulado"."""

    id = "simulado-placa-seedvc-fala"
    evidencia = Evidence.SIMULATED
    rotulo_cache = "simulado"

    def __init__(self, *, falhar: set[str] | None = None) -> None:
        self.falhar = set(falhar or ())
        self.ultima_api: ApiFalsa | None = None

    _api = SimuladoPlacaVoz._api

    def _resultado(self, outputs: dict[str, Path], sessao: Sessao | None, est: dict[str, Any],
                   relatorio: dict[str, Any], segundos: float) -> RunResult:  # fmt: skip
        base: dict[str, Any] = {"ficticio": True, "estimativa_antes": est, "relatorio": relatorio,
                                "aviso": "simulado: nenhuma placa foi ligada e nenhuma IA rodou (a voz é um tom)"}  # fmt: skip
        if sessao is not None:
            base["sessao_de_mentira"] = sessao.base_custo()
        return RunResult(outputs=outputs, evidence=self.evidencia, model="simulado", cost_basis=base)

"""ElevenLabs: voz (texto -> fala, com tempo por caractere) e efeitos sonoros. PAGO.

Conferido na documentação oficial em 2026-12-09 (ver docs/pesquisa/R6):

- cabeçalho `xi-api-key`; erros sempre em `{"detail": {"code", "message", ...}}`;
- falta de permissão da chave restrita volta como 401 `missing_permissions` ou
  403 `insufficient_permissions` (as duas fontes oficiais divergem: tratamos as duas);
- fala: `POST /v1/text-to-speech/{voice_id}/with-timestamps` devolve JSON com o áudio em
  base64 e o alinhamento por caractere; `eleven_v4` custa US$ 0,08 por 1.000 caracteres;
- efeitos: `POST /v1/sound-generation` (0,5 a 30 s), modelo `eleven_text_to_sound_v3`,
  US$ 0,12 por minuto (US$ 0,002 por segundo) na API.

A chave vem de ELEVENLABS_API_KEY no .env e nunca aparece em mensagem nem registro.
"""

from __future__ import annotations

import base64
import json
import time
from pathlib import Path
from typing import Any

import httpx

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.media import audio
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult

BASE = "https://api.elevenlabs.io"
PRECOS_EM = "2026-12-09"
PERMISSAO_NEGADA = {"missing_permissions", "insufficient_permissions"}
SEM_CREDITO = {"insufficient_credits", "quota_exceeded", "credits_exhausted"}
PAINEL = (
    "Isso se resolve criando outra chave no painel do ElevenLabs (Developers > API Keys) "
    "com essa permissão marcada e trocando ELEVENLABS_API_KEY no arquivo .env."
)


def _texto(valor: object) -> str:
    return get_settings().scrub(str(valor))[:300]


def _cliente() -> httpx.Client:
    settings = get_settings()
    if settings.spend_cap_usd <= 0:  # segunda tranca: o motor já barra antes
        raise NotCharged("gasto pago está desligado (FABRICA_SPEND_CAP_USD=0)")
    key = settings.secret("elevenlabs_api_key")
    if not key:
        raise NotCharged(
            "falta a chave do ElevenLabs: preencha ELEVENLABS_API_KEY no arquivo .env"
        )
    return httpx.Client(base_url=BASE, headers={"xi-api-key": key}, timeout=180)


def _detalhe(response: httpx.Response) -> tuple[str, str]:
    """(código, mensagem) do corpo de erro do ElevenLabs, em qualquer das formas vistas."""
    try:
        corpo = response.json()
    except ValueError:
        return "", response.text
    detalhe = corpo.get("detail") if isinstance(corpo, dict) else None
    if isinstance(detalhe, dict):
        codigo = str(detalhe.get("code") or detalhe.get("status") or "")
        return codigo, str(detalhe.get("message") or detalhe)
    if isinstance(detalhe, list):  # 422: lista de erros de validação
        return "validation_error", "; ".join(str(d.get("msg", d)) for d in detalhe[:3])
    return "", str(detalhe or corpo)


def _falha(response: httpx.Response, permissao: str, o_que: str) -> ProviderError:
    """Traduz uma resposta de erro. Recusa clara (4xx) é `NotCharged`; 5xx deixa a dúvida."""
    codigo, mensagem = _detalhe(response)
    status = response.status_code
    resposta = f"(resposta do serviço: erro {status} {codigo or ''} {_texto(mensagem)})".replace(
        "  ", " "
    )
    if codigo in PERMISSAO_NEGADA or (
        status in (401, 403) and "permission" in mensagem.lower()
    ):
        return NotCharged(
            f"a chave do ElevenLabs não tem a permissão '{permissao}', necessária para "
            f"{o_que}. {PAINEL} {resposta}"
        )
    if codigo == "invalid_api_key" or status == 401:
        return NotCharged(
            "o ElevenLabs não aceitou a chave ELEVENLABS_API_KEY: confira se ela foi copiada "
            f"inteira no arquivo .env. {resposta}"
        )
    if codigo in SEM_CREDITO or status == 402:
        return NotCharged(
            f"a conta do ElevenLabs está sem crédito para {o_que}: recarregue ou mude de plano "
            f"no painel do ElevenLabs. {resposta}"
        )
    if codigo == "feature_not_available":
        return NotCharged(
            f"o plano da conta do ElevenLabs não inclui {o_que}: confira o plano no painel. "
            f"{resposta}"
        )
    if 400 <= status < 500:
        return NotCharged(f"o ElevenLabs recusou o pedido de {o_que}. {resposta}")
    return ProviderError(f"o ElevenLabs falhou ao fazer {o_que}; pode ter cobrado. {resposta}")


def _post(client: httpx.Client, caminho: str, **kwargs: Any) -> httpx.Response:
    """POST que distingue "nem saiu daqui" (não cobra) de "caiu no meio" (pode ter cobrado)."""
    try:
        return client.post(caminho, **kwargs)
    except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
        raise NotCharged(f"não consegui falar com o ElevenLabs: {_texto(exc)}") from None
    except httpx.HTTPError as exc:
        raise ProviderError(
            f"a conexão com o ElevenLabs caiu no meio do pedido; pode ter cobrado: {_texto(exc)}"
        ) from None


class ElevenLabsVoz:
    """Texto -> fala com tempos medidos por caractere (dispensa transcrever de novo)."""

    id = "elevenlabs-voz"
    metered = True
    externo = True
    # Melhor qualidade para narração segundo o R6. Trocar de modelo = trocar esta linha.
    modelo = "eleven_v4"
    # US$ por 1.000 caracteres na API e caracteres por pedido, por modelo (R6, 2026-12-09).
    usd_por_mil = {
        "eleven_v4": 0.08, "eleven_v4_turbo": 0.04, "eleven_v3": 0.08,
        "eleven_multilingual_v2": 0.08, "eleven_flash_v2_5": 0.04,
    }  # fmt: skip
    limite_do_modelo = {
        "eleven_v4": 100_000, "eleven_v3": 5_000, "eleven_multilingual_v2": 10_000,
        "eleven_flash_v2_5": 40_000,
    }  # fmt: skip
    # Pedaço menor que o limite do modelo: pedido curto falha menos e refaz mais barato.
    pedaco_max = 2_500
    # "George": a voz dos exemplos oficiais (quickstart) do ElevenLabs com o eleven_v4.
    # Aviso da documentação: as vozes "Default" expiram em 31/12/2026 (viram "Infinity").
    voz_padrao = "JBFqnCBsd6RMkjVDRZzb"
    formato = "mp3_44100_128"  # o padrão do serviço; PCM 44,1 kHz exige plano Pro

    def _limite(self) -> int:
        return min(self.pedaco_max, self.limite_do_modelo.get(self.modelo, 5_000))

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        texto = audio.texto_para_falar(ctx.params, ctx.inputs)
        return self.estimate(len(texto))

    def entradas_do_custo(self, ctx: RunContext) -> tuple[str, ...]:
        return audio.entradas_do_custo_da_fala(ctx.params)

    def faixa_por_duracao(self, ctx: RunContext, segundos: float) -> dict[str, Any]:
        """💭 Faixa aproximada quando o texto ainda não existe: ~10 a 18 letras por segundo."""
        baixo, alto = audio.caracteres_aproximados(segundos)
        return {
            "usd_min": round(self.estimate(baixo)[0], 4),
            "usd_max": round(self.estimate(alto)[0], 4),
            "base": f"{baixo} a {alto} caracteres (10 a 18 por segundo de fala) × "
            f"US$ {self.usd_por_mil[self.modelo]} por 1.000",
        }

    def estimate(self, caracteres: int) -> tuple[float, dict[str, Any]]:
        preco = self.usd_por_mil[self.modelo]
        return caracteres * preco / 1000, {
            "caracteres": caracteres,
            "usd_por_mil_caracteres": preco,
            "modelo": self.modelo,
            "tabela_de": PRECOS_EM,
        }

    def _corpo(self, ctx: RunContext, pedaco: str, antes: str, depois: str) -> dict[str, Any]:
        corpo: dict[str, Any] = {"text": pedaco, "model_id": self.modelo}
        idioma = audio.idioma_curto(ctx.params.get("idioma"))
        if idioma and not self.modelo.startswith("eleven_multilingual"):
            corpo["language_code"] = idioma  # não aceito no multilingual_v2
        ajustes: dict[str, float] = {}
        for nome, campo in (("estabilidade", "stability"), ("estilo", "style")):
            valor = ctx.params.get(nome)
            if valor in (None, ""):
                continue
            try:
                numero = float(valor)
            except (TypeError, ValueError):
                continue  # estilo em texto livre é coisa do Gemini; aqui só número de 0 a 1
            if not 0 <= numero <= 1:
                raise NotCharged(f"{nome} precisa estar entre 0 e 1 (recebi {valor})")
            ajustes[campo] = numero
        if ajustes:
            corpo["voice_settings"] = ajustes
        if antes:
            corpo["previous_text"] = antes[-500:]
        if depois:
            corpo["next_text"] = depois[:500]
        return corpo

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.SPEECH:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        texto = audio.texto_para_falar(ctx.params, ctx.inputs)
        if not texto:
            raise NotCharged(
                "não há texto para falar: escreva o texto da narração ou use um vídeo com fala"
            )
        voz = str(ctx.params.get("voz") or self.voz_padrao)
        pedacos = audio.dividir_texto(texto, self._limite())
        custo, base = self.estimate(len(texto))
        inicio = time.monotonic()
        partes: list[Path] = []
        palavras: list[dict] = []
        deslocamento, cobrados = 0.0, []
        client = _cliente()
        try:
            for i, pedaco in enumerate(pedacos):
                antes = " ".join(pedacos[:i])
                depois = " ".join(pedacos[i + 1 :])
                try:
                    resposta = _post(
                        client,
                        f"/v1/text-to-speech/{voz}/with-timestamps",
                        params={"output_format": self.formato},
                        json=self._corpo(ctx, pedaco, antes, depois),
                    )
                    if resposta.status_code >= 400:
                        raise _falha(resposta, "text_to_speech", "gerar a fala")
                except NotCharged as exc:
                    if i == 0:
                        raise
                    # Os pedaços anteriores já foram cobrados: a reserva tem que ficar.
                    raise ProviderError(
                        f"pedaço {i + 1} de {len(pedacos)} falhou depois de {i} já gerado(s) "
                        f"e cobrado(s): {exc}"
                    ) from None
                try:
                    dados = resposta.json()
                    bruto = base64.b64decode(dados["audio_base64"])
                except (ValueError, KeyError, TypeError):
                    raise ProviderError(
                        "o ElevenLabs respondeu a fala num formato inesperado; pode ter cobrado"
                    ) from None
                cobrados.append(resposta.headers.get("character-cost") or len(pedaco))
                parte = ctx.workdir / f"fala-{i:03d}.mp3"
                parte.write_bytes(bruto)
                partes.append(parte)
                alinhamento = dados.get("alignment") or dados.get("normalized_alignment") or {}
                palavras += audio.transcricao_de_caracteres(
                    alinhamento.get("characters") or [],
                    alinhamento.get("character_start_times_seconds") or [],
                    alinhamento.get("character_end_times_seconds") or [],
                    deslocamento,
                )
                deslocamento += audio.duracao(parte)
        finally:
            client.close()
        fala = audio.concatenar(partes, ctx.workdir / "fala.wav")
        duracao = audio.duracao(fala)
        idioma = audio.idioma_curto(ctx.params.get("idioma")) or "pt"
        tempos = "medidos" if palavras else "ausentes"
        transcricao = audio.montar_transcricao(
            palavras, duracao_total=duracao, idioma=idioma, tempos=tempos,
            fonte=f"ElevenLabs {self.modelo} (alinhamento por caractere)",
        )  # fmt: skip
        arquivo = ctx.workdir / "transcricao.json"
        arquivo.write_text(json.dumps(transcricao, ensure_ascii=False, indent=1), "utf-8")
        return RunResult(
            outputs={"audio": fala, "transcricao": arquivo},
            evidence=Evidence.GENERATIVE,
            model=self.modelo,
            model_version=f"elevenlabs:{self.modelo} · voz {voz}",
            cost_usd=round(custo, 5),
            cost_basis={
                "plano": "ElevenLabs pago por uso (API)",
                "tipo": "estimado pela tabela de preço; conferir no extrato",
                "entrada": base,
                "pedacos": len(pedacos),
                "caracteres_cobrados_informados": cobrados,
                "duracao_audio_s": round(duracao, 3),
                "tempos": tempos,
                "espera_total_s": round(time.monotonic() - inicio, 1),
            },
        )


class ElevenLabsEfeito:
    """Descrição -> efeito sonoro curto (0,5 a 30 s)."""

    id = "elevenlabs-efeito"
    metered = True
    externo = True
    modelo = "eleven_text_to_sound_v3"  # o v2 sai em 01/03/2027: usar o v3 explícito
    usd_por_segundo = 0.12 / 60
    min_s, max_s, padrao_s = 0.5, 30.0, 2.0

    def _duracao(self, ctx: RunContext) -> float:
        try:
            segundos = float(ctx.params.get("duracao_s") or self.padrao_s)
        except (TypeError, ValueError):
            raise NotCharged("duracao_s do efeito precisa ser um número de segundos") from None
        if not self.min_s <= segundos <= self.max_s:
            raise NotCharged(
                f"o efeito sonoro precisa ter de {self.min_s:g} a {self.max_s:g} s "
                f"(pedido: {segundos:g} s)"
            )
        return segundos

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        segundos = self._duracao(ctx)
        return segundos * self.usd_por_segundo, {
            "segundos": segundos,
            "usd_por_minuto": 0.12,
            "modelo": self.modelo,
            "tabela_de": PRECOS_EM,
        }

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.SFX:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        descricao = " ".join(str(ctx.params.get("descricao") or "").split())
        if not descricao:
            raise NotCharged("descreva o efeito sonoro (ex.: 'whoosh rápido de transição')")
        custo, base = self.estimate_cost(ctx)
        corpo = {
            "text": descricao[:1000],
            "duration_seconds": base["segundos"],
            "prompt_influence": float(ctx.params.get("influencia", 0.3)),
            "loop": False,
            "model_id": self.modelo,
        }
        inicio = time.monotonic()
        client = _cliente()
        try:
            resposta = _post(
                client, "/v1/sound-generation", params={"output_format": "mp3_44100_128"},
                json=corpo,
            )  # fmt: skip
        finally:
            client.close()
        if resposta.status_code >= 400:
            raise _falha(resposta, "sound_generation", "gerar o efeito sonoro")
        if not resposta.content:
            raise ProviderError("o ElevenLabs não devolveu o efeito sonoro; pode ter cobrado")
        bruto = ctx.workdir / "efeito.mp3"
        bruto.write_bytes(resposta.content)
        efeito = audio.para_wav(bruto, ctx.workdir / "efeito.wav", taxa=48000, canais=2)
        return RunResult(
            outputs={"audio": efeito},
            evidence=Evidence.GENERATIVE,
            model=self.modelo,
            model_version=f"elevenlabs:{self.modelo}",
            cost_usd=round(custo, 5),
            cost_basis={
                "plano": "ElevenLabs pago por uso (API)",
                "tipo": "estimado pela tabela de preço; conferir no extrato",
                "entrada": base,
                "descricao": descricao[:200],
                "duracao_audio_s": round(audio.duracao(efeito), 3),
                "espera_total_s": round(time.monotonic() - inicio, 1),
            },
        )

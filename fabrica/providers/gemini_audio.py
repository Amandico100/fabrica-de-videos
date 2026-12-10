"""Gemini (Google): voz `gemini-3.8-flash-tts` e música `lyria-3.5`. PAGO.

Conferido na documentação oficial em 2026-12-09 (ver docs/pesquisa/R6):

- `POST .../v1beta/models/{modelo}:generateContent`, cabeçalho `x-goog-api-key`;
- voz: uma voz por `speechConfig.voiceConfig.voice`, estilo em texto livre em
  `speech_metadata.style`; o áudio vem em base64 (WAV 24 kHz mono 16 bits, ou PCM cru);
  português é detectado sozinho (não há campo de idioma); NÃO devolve tempo por palavra;
- preço da voz por 1M de tokens: texto US$ 0,50 e áudio US$ 9,00 (25 tokens por segundo)
  até 31/12/2026; **a partir de 01/01/2027 dobra** (US$ 1,00 e US$ 18,00);
- música: sem parâmetro de duração nem de "instrumental" (vão escritos no pedido);
  US$ 0,08 por música; marca d'água SynthID; 44,1 kHz estéreo.

A chave vem de GEMINI_API_KEY no .env e nunca aparece em mensagem nem registro.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import time
from pathlib import Path
from typing import Any

import httpx

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.media import audio
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult

BASE = "https://generativelanguage.googleapis.com/v1beta/models"
PRECOS_EM = "2026-12-09"
VIRADA_DE_PRECO = dt.date(2027, 1, 1)
TOKENS_POR_SEGUNDO = 25
CARACTERES_POR_SEGUNDO = 14  # fala em português, conta nossa para estimar antes da chamada


def _texto(valor: object) -> str:
    return get_settings().scrub(str(valor))[:300]


def _cliente() -> httpx.Client:
    settings = get_settings()
    if settings.spend_cap_usd <= 0:
        raise NotCharged("gasto pago está desligado (FABRICA_SPEND_CAP_USD=0)")
    key = settings.secret("gemini_api_key")
    if not key:
        raise NotCharged("falta a chave do Gemini: preencha GEMINI_API_KEY no arquivo .env")
    return httpx.Client(headers={"x-goog-api-key": key}, timeout=300)


def _falha(response: httpx.Response, o_que: str) -> ProviderError:
    try:
        erro = response.json().get("error") or {}
    except (ValueError, AttributeError):
        erro = {}
    estado = str(erro.get("status") or "")
    resposta = f"(resposta do serviço: erro {response.status_code} {estado} " + (
        f"{_texto(erro.get('message') or response.text)})"
    )
    status = response.status_code
    if status in (401, 403):
        return NotCharged(
            f"o Gemini recusou a chave GEMINI_API_KEY para {o_que}: confira se ela foi copiada "
            "inteira no .env e se a API Generative Language está liberada nesse projeto do "
            f"Google AI Studio. {resposta}"
        )
    if status == 402:
        return NotCharged(
            f"a conta do Gemini está sem crédito pré-pago para {o_que}: recarregue em "
            f"Google AI Studio > projeto > cobrança (Billing) e rode de novo. {resposta}"
        )
    if status == 429:
        return NotCharged(
            f"o Gemini recusou {o_que} por limite de uso (cota ou pedidos demais): espere alguns "
            f"minutos ou confira a cobrança no Google AI Studio. {resposta}"
        )
    if 400 <= status < 500:
        return NotCharged(f"o Gemini recusou o pedido de {o_que}. {resposta}")
    return ProviderError(f"o Gemini falhou ao fazer {o_que}; pode ter cobrado. {resposta}")


def _gerar(modelo: str, corpo: dict[str, Any], o_que: str) -> dict[str, Any]:
    client = _cliente()
    try:
        try:
            resposta = client.post(f"{BASE}/{modelo}:generateContent", json=corpo)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise NotCharged(f"não consegui falar com o Gemini: {_texto(exc)}") from None
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"a conexão com o Gemini caiu no meio do pedido; pode ter cobrado: {_texto(exc)}"
            ) from None
    finally:
        client.close()
    if resposta.status_code >= 400:
        raise _falha(resposta, o_que)
    try:
        return resposta.json()
    except ValueError:
        raise ProviderError(f"o Gemini respondeu {o_que} num formato inesperado") from None


def _partes_de_audio(dados: dict[str, Any]) -> tuple[list[tuple[str, bytes]], list[str]]:
    """(mimeType, bytes) de cada parte de áudio e os textos que vieram junto, em qualquer ordem."""
    audios: list[tuple[str, bytes]] = []
    textos: list[str] = []
    for candidato in dados.get("candidates") or []:
        for parte in (candidato.get("content") or {}).get("parts") or []:
            inline = parte.get("inlineData") or parte.get("inline_data")
            if inline and inline.get("data"):
                tipo = str(inline.get("mimeType") or inline.get("mime_type") or "")
                audios.append((tipo, base64.b64decode(inline["data"])))
            elif parte.get("text"):
                textos.append(str(parte["text"]))
    return audios, textos


def _motivo_sem_audio(dados: dict[str, Any]) -> str:
    candidatos = dados.get("candidates") or [{}]
    motivo = candidatos[0].get("finishReason") or (dados.get("promptFeedback") or {}).get(
        "blockReason"
    )
    return str(motivo or "sem motivo informado")


def _salvar_audio(tipo: str, bruto: bytes, destino_sem_extensao: Path) -> Path:
    """Grava o áudio devolvido com a extensão certa (olha os bytes, não só o mimeType)."""
    if bruto[:4] == b"RIFF":
        ext = ".wav"
    elif bruto[:3] == b"ID3" or bruto[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        ext = ".mp3"
    elif "l16" in tipo.lower() or "pcm" in tipo.lower():
        taxa = 24000
        for pedaco in tipo.split(";"):
            if pedaco.strip().startswith("rate="):
                taxa = int(pedaco.split("=", 1)[1])
        return audio.pcm_para_wav(bruto, destino_sem_extensao.with_suffix(".wav"), taxa_origem=taxa)
    else:
        ext = ".mp3" if "mp3" in tipo or "mpeg" in tipo else ".bin"
    caminho = destino_sem_extensao.with_suffix(ext)
    caminho.write_bytes(bruto)
    return caminho


def precos_tts(hoje: dt.date | None = None) -> dict[str, Any]:
    """Preço por 1M de tokens do gemini-3.8-flash-tts na data (dobra em 01/01/2027)."""
    hoje = hoje or dt.date.today()
    if hoje >= VIRADA_DE_PRECO:
        return {"texto": 1.00, "audio": 18.00, "vigencia": "desde 2027-01-01"}
    return {"texto": 0.50, "audio": 9.00, "vigencia": "até 2026-12-31"}


class GeminiVoz:
    """Texto -> fala. Mesmas entradas e saídas do elevenlabs-voz (trocáveis)."""

    id = "gemini-voz"
    metered = True
    externo = True
    modelo = "gemini-3.8-flash-tts"
    voz_padrao = "Kore"
    pedaco_max = 3_000  # o modelo aceita 8.192 tokens de entrada; folga para o estilo

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        return self.estimate(audio.texto_para_falar(ctx.params, ctx.inputs))

    def entradas_do_custo(self, ctx: RunContext) -> tuple[str, ...]:
        return audio.entradas_do_custo_da_fala(ctx.params)

    def faixa_por_duracao(self, ctx: RunContext, segundos: float) -> dict[str, Any]:
        """💭 Faixa aproximada quando o texto ainda não existe: ~10 a 18 letras por segundo."""
        baixo, alto = audio.caracteres_aproximados(segundos)
        return {
            "usd_min": round(self.estimate("x" * baixo)[0], 6),
            "usd_max": round(self.estimate("x" * alto)[0], 6),
            "base": f"{baixo} a {alto} caracteres (10 a 18 por segundo de fala), "
            "25 tokens de áudio por segundo, tabela do gemini-3.8-flash-tts",
        }

    def estimate(self, texto: str, hoje: dt.date | None = None) -> tuple[float, dict[str, Any]]:
        precos = precos_tts(hoje)
        segundos = max(1.0, len(texto) / CARACTERES_POR_SEGUNDO)
        tokens_audio = segundos * TOKENS_POR_SEGUNDO
        tokens_texto = len(texto) / 4 + 20
        custo = (tokens_texto * precos["texto"] + tokens_audio * precos["audio"]) / 1e6
        return custo, {
            "caracteres": len(texto),
            "segundos_estimados": round(segundos, 1),
            "tokens_audio_estimados": round(tokens_audio),
            "usd_por_milhao": precos,
            "modelo": self.modelo,
            "tabela_de": PRECOS_EM,
        }

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.SPEECH:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        texto = audio.texto_para_falar(ctx.params, ctx.inputs)
        if not texto:
            raise NotCharged(
                "não há texto para falar: escreva o texto da narração ou use um vídeo com fala"
            )
        voz = str(ctx.params.get("voz") or self.voz_padrao)
        estilo = str(ctx.params.get("estilo") or "").strip()
        try:
            float(estilo)
            estilo = ""  # número é ajuste do ElevenLabs; aqui o estilo é texto livre
        except ValueError:
            pass
        pedacos = audio.dividir_texto(texto, self.pedaco_max)
        estimativa, base = self.estimate(texto)
        precos = precos_tts()
        inicio = time.monotonic()
        partes: list[Path] = []
        palavras: list[dict] = []
        deslocamento, tokens_texto, tokens_audio, medidos = 0.0, 0, 0, True
        for i, pedaco in enumerate(pedacos):
            parte_texto: dict[str, Any] = {"text": pedaco}
            if estilo:
                parte_texto["speech_metadata"] = {"style": estilo[:300]}
            corpo = {
                "contents": [{"role": "user", "parts": [parte_texto]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"voice": voz}},
                },
            }
            try:
                dados = _gerar(self.modelo, corpo, "gerar a fala")
            except NotCharged as exc:
                if i == 0:
                    raise
                raise ProviderError(
                    f"pedaço {i + 1} de {len(pedacos)} falhou depois de {i} já gerado(s) e "
                    f"cobrado(s): {exc}"
                ) from None
            audios, _ = _partes_de_audio(dados)
            if not audios:
                raise ProviderError(
                    f"o Gemini não devolveu áudio ({_texto(_motivo_sem_audio(dados))}); "
                    "pode ter cobrado o texto"
                )
            bruto = _salvar_audio(*audios[0], ctx.workdir / f"fala-{i:03d}")
            parte = audio.para_wav(bruto, ctx.workdir / f"fala-{i:03d}-44k.wav")
            partes.append(parte)
            duracao_parte = audio.duracao(parte)
            palavras += audio.palavras_estimadas(
                pedaco, deslocamento, deslocamento + duracao_parte
            )
            deslocamento += duracao_parte
            uso = dados.get("usageMetadata") or {}
            if "candidatesTokenCount" in uso:
                tokens_audio += int(uso.get("candidatesTokenCount") or 0)
                tokens_texto += int(uso.get("promptTokenCount") or 0)
            else:
                medidos = False
                tokens_audio += round(duracao_parte * TOKENS_POR_SEGUNDO)
                tokens_texto += round(len(pedaco) / 4)
        fala = audio.concatenar(partes, ctx.workdir / "fala.wav")
        duracao = audio.duracao(fala)
        custo = (tokens_texto * precos["texto"] + tokens_audio * precos["audio"]) / 1e6
        idioma = audio.idioma_curto(ctx.params.get("idioma")) or "pt"
        transcricao = audio.montar_transcricao(
            palavras, duracao_total=duracao, idioma=idioma, tempos="estimados",
            fonte="estimados pela fábrica: tempo de cada pedaço dividido pelo tamanho das palavras",
        )  # fmt: skip
        arquivo = ctx.workdir / "transcricao.json"
        arquivo.write_text(json.dumps(transcricao, ensure_ascii=False, indent=1), "utf-8")
        return RunResult(
            outputs={"audio": fala, "transcricao": arquivo},
            evidence=Evidence.GENERATIVE,
            model=self.modelo,
            model_version=f"gemini:{self.modelo} · voz {voz}",
            cost_usd=round(custo, 6),
            cost_basis={
                "plano": "Gemini API pago por uso",
                "tipo": (
                    "calculado pelos tokens informados pelo serviço"
                    if medidos
                    else "estimado pela duração (25 tokens/s); conferir no extrato"
                ),
                "tokens_texto": tokens_texto,
                "tokens_audio": tokens_audio,
                "usd_por_milhao": precos,
                "estimativa_antes": {"usd": round(estimativa, 6), **base},
                "pedacos": len(pedacos),
                "duracao_audio_s": round(duracao, 3),
                "tempos": "estimados",
                "espera_total_s": round(time.monotonic() - inicio, 1),
            },
        )


class GeminiMusica:
    """Descrição + duração -> trilha instrumental, cortada na duração pedida."""

    id = "gemini-musica"
    metered = True
    externo = True
    modelo = "lyria-3.5"
    usd_por_musica = 0.08
    max_s = 300.0  # "alguns minutos" segundo o Google; acima disso, recusamos antes

    def _duracao(self, ctx: RunContext) -> float:
        if ctx.params.get("duracao_s"):
            segundos = float(ctx.params["duracao_s"])
        elif isinstance(ctx.inputs.get("video"), Path):
            segundos = audio.duracao(ctx.one("video"))
        else:
            raise NotCharged("diga a duração da trilha (duracao_s) ou mande o vídeo")
        if not 1 <= segundos <= self.max_s:
            raise NotCharged(
                f"a trilha precisa ter de 1 a {self.max_s:.0f} s (pedido: {segundos:.1f} s)"
            )
        return segundos

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        return self.usd_por_musica, {
            "musicas": 1,
            "usd_por_musica": self.usd_por_musica,
            "segundos_pedidos": round(self._duracao(ctx), 2),
            "modelo": self.modelo,
            "tabela_de": PRECOS_EM,
        }

    @staticmethod
    def pedido(descricao: str, segundos: float) -> str:
        alvo = max(1, round(segundos))
        mmss = f"{alvo // 60}:{alvo % 60:02d}"
        return (
            f"{descricao.strip().rstrip('.')}. Instrumental only, no vocals. "
            f"Total length: exactly {alvo} seconds ({mmss}). [0:00 - {mmss}] full track, "
            "ending naturally."
        )

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.MUSIC:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        descricao = " ".join(str(ctx.params.get("descricao") or "").split())
        if not descricao:
            raise NotCharged("descreva a trilha (ex.: 'lo-fi calmo, sem vocal')")
        segundos = self._duracao(ctx)
        corpo = {
            "contents": [{"parts": [{"text": self.pedido(descricao[:1000], segundos)}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO", "TEXT"],
                "responseFormat": {"audio": {"mimeType": "AUDIO_WAV"}},
            },
        }
        inicio = time.monotonic()
        dados = _gerar(self.modelo, corpo, "gerar a música")
        audios, textos = _partes_de_audio(dados)
        if not audios:
            raise ProviderError(
                f"o Gemini não devolveu a música ({_texto(_motivo_sem_audio(dados))}); "
                "pode ter cobrado"
            )
        tipo, bruto = audios[0]
        original = _salvar_audio(tipo, bruto, ctx.workdir / "musica-original")
        devolvida = audio.duracao(original)
        trilha = audio.ajustar_duracao(original, ctx.workdir / "trilha.wav", segundos)
        return RunResult(
            outputs={"audio": trilha},
            evidence=Evidence.GENERATIVE,
            model=self.modelo,
            model_version=f"gemini:{self.modelo}",
            cost_usd=self.usd_por_musica,
            cost_basis={
                "plano": "Gemini API pago por uso",
                "tipo": "preço fixo por música (tabela); conferir no extrato",
                "usd_por_musica": self.usd_por_musica,
                "tabela_de": PRECOS_EM,
                "descricao": descricao[:200],
                "segundos_pedidos": round(segundos, 2),
                "segundos_devolvidos_pelo_modelo": round(devolvida, 2),
                "ajuste": (
                    "cortada com saída suave"
                    if devolvida > segundos + 0.05
                    else "repetida desde o início até a duração pedida"
                    if devolvida < segundos - 0.05
                    else "sem ajuste"
                ),
                "mime_devolvido": tipo,
                "texto_devolvido": " ".join(textos)[:300],
                "marca_dagua": "SynthID (segundo o Google)",
                "espera_total_s": round(time.monotonic() - inicio, 1),
            },
        )

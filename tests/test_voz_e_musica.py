"""Voz, música e efeitos por IA (ElevenLabs + Gemini) e a receita `narrar`.

Nenhum teste toca a rede: as respostas dos serviços são montadas aqui (httpx.MockTransport),
com áudio de verdade gerado pelo ffmpeg (tons puros), para o resto da cadeia rodar igual.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import re
import subprocess
from pathlib import Path

import httpx
import pytest

from fabrica import artifacts, engine, services
from fabrica.config import get_settings
from fabrica.db import Artifact, Evidence, Job, Rights, Status, session_scope
from fabrica.media import audio, ffmpeg
from fabrica.providers import elevenlabs, gemini_audio, get_provider
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext
from fabrica.providers.ffmpeg_local import FfmpegLocal

CHAVE_EL = "sk_el_chave_secreta_123"
CHAVE_GM = "AIza-chave-gemini-secreta"


def _ligar(monkeypatch: pytest.MonkeyPatch, teto: float = 2) -> None:
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", str(teto))
    monkeypatch.setenv("ELEVENLABS_API_KEY", CHAVE_EL)
    monkeypatch.setenv("GEMINI_API_KEY", CHAVE_GM)
    get_settings.cache_clear()


def _tom(path: Path, segundos: float, freq: int, *, taxa: int = 44100) -> Path:
    """Áudio de verdade (tom puro) no formato pela extensão: .mp3, .wav ou .pcm (s16le)."""
    saida = ["-f", "s16le", "-ac", "1"] if path.suffix == ".pcm" else []
    ffmpeg._ffmpeg(
        "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate={taxa}:duration={segundos}",
        *saida, str(path),
    )  # fmt: skip
    return path


def _ctx(tmp_path: Path, cap: str, params: dict | None = None, **inputs: Path) -> RunContext:
    workdir = tmp_path / f"trabalho-{cap}-{len(list(tmp_path.iterdir()))}"
    workdir.mkdir()
    return RunContext(capability=cap, params=params or {}, inputs=dict(inputs), workdir=workdir)


def _alinhamento(texto: str, segundos: float) -> dict:
    passo = segundos / max(len(texto), 1)
    return {
        "characters": list(texto),
        "character_start_times_seconds": [round(i * passo, 3) for i in range(len(texto))],
        "character_end_times_seconds": [round((i + 1) * passo, 3) for i in range(len(texto))],
    }


# ---------------------------------------------------------------- serviços falsos


class ElevenLabsFalso:
    """Responde como a API do ElevenLabs (documentação de 2026-12-09)."""

    def __init__(self, pasta: Path, segundos_por_pedido: float = 2.0) -> None:
        self.mp3 = _tom(pasta / "el-fala.mp3", segundos_por_pedido, 1000)
        self.segundos = segundos_por_pedido
        self.sfx = _tom(pasta / "el-sfx.mp3", 1.0, 3000)
        self.pedidos: list[dict] = []
        self.erro: tuple[int, dict] | None = None
        self.falhar_no_pedido: int | None = None

    def cliente(self) -> httpx.Client:
        return httpx.Client(
            base_url=elevenlabs.BASE,
            transport=httpx.MockTransport(self._responder),
            headers={"xi-api-key": CHAVE_EL},
        )

    def _responder(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["xi-api-key"] == CHAVE_EL
        corpo = json.loads(request.content)
        self.pedidos.append({"path": request.url.path, "query": dict(request.url.params),
                             "corpo": corpo})  # fmt: skip
        if self.erro and (self.falhar_no_pedido in (None, len(self.pedidos))):
            return httpx.Response(self.erro[0], json=self.erro[1])
        if request.url.path == "/v1/sound-generation":
            return httpx.Response(200, content=self.sfx.read_bytes())
        if request.url.path.endswith("/with-timestamps"):
            return httpx.Response(
                200,
                json={
                    "audio_base64": base64.b64encode(self.mp3.read_bytes()).decode(),
                    "alignment": _alinhamento(corpo["text"], self.segundos),
                    "normalized_alignment": None,
                },
            )
        return httpx.Response(404)


class GeminiFalso:
    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta
        self.fala = _tom(pasta / "gm-fala.wav", 2.0, 1000, taxa=24000)
        self.musica = _tom(pasta / "gm-musica.wav", 3.0, 300)
        self.pcm = False
        self.pedidos: list[dict] = []
        self.status = 200

    def cliente(self) -> httpx.Client:
        return httpx.Client(
            transport=httpx.MockTransport(self._responder), headers={"x-goog-api-key": CHAVE_GM}
        )

    def _responder(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["x-goog-api-key"] == CHAVE_GM
        corpo = json.loads(request.content)
        self.pedidos.append({"path": request.url.path, "corpo": corpo})
        if self.status != 200:
            erro = {"code": self.status, "status": "PERMISSION_DENIED",
                    "message": f"key {CHAVE_GM} denied"}  # fmt: skip
            return httpx.Response(self.status, json={"error": erro})
        if "lyria" in request.url.path:
            partes = [
                {"text": '{"estrutura": "intro, batida"}'},
                {"inlineData": {"mimeType": "audio/wav",
                                "data": base64.b64encode(self.musica.read_bytes()).decode()}},
            ]  # fmt: skip
            return httpx.Response(200, json={"candidates": [{"content": {"parts": partes}}]})
        if self.pcm:
            bruto = _tom(self.pasta / "gm.pcm", 2.0, 1000, taxa=24000).read_bytes()
            inline = {"mimeType": "audio/L16;codec=pcm;rate=24000"}
        else:
            bruto, inline = self.fala.read_bytes(), {"mimeType": "audio/wav"}
        inline["data"] = base64.b64encode(bruto).decode()
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"inlineData": inline}]}}],
                "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 50},
            },
        )


@pytest.fixture
def el(monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory):
    falso = ElevenLabsFalso(tmp_path_factory.mktemp("el"))
    _ligar(monkeypatch)
    monkeypatch.setattr(elevenlabs, "_cliente", falso.cliente)
    return falso


@pytest.fixture
def gm(monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory):
    falso = GeminiFalso(tmp_path_factory.mktemp("gm"))
    _ligar(monkeypatch)
    monkeypatch.setattr(gemini_audio, "_cliente", falso.cliente)
    return falso


# ---------------------------------------------------------------- custo e recusas


def test_estimativa_de_custo_pela_tabela_do_r6(tmp_path: Path):
    voz = get_provider("elevenlabs-voz")
    assert voz.metered and voz.externo and voz.modelo == "eleven_v4"
    assert voz.estimate(1000)[0] == pytest.approx(0.08)
    ctx = _ctx(tmp_path, Cap.SPEECH, {"texto": "a" * 250})
    assert voz.estimate_cost(ctx)[0] == pytest.approx(0.02)
    efeito = get_provider("elevenlabs-efeito")
    custo, base = efeito.estimate_cost(_ctx(tmp_path, Cap.SFX, {"duracao_s": 3}))
    assert custo == pytest.approx(0.006) and base["usd_por_minuto"] == 0.12
    with pytest.raises(NotCharged, match="de 0.5 a 30 s"):
        efeito.estimate_cost(_ctx(tmp_path, Cap.SFX, {"duracao_s": 45}))
    gemini = get_provider("gemini-voz")
    texto = "x" * 140  # ~10 s de fala
    em_2026, base = gemini.estimate(texto, dt.date(2026, 12, 9))
    em_2027, _ = gemini.estimate(texto, dt.date(2027, 1, 1))
    assert em_2026 == pytest.approx((55 * 0.5 + 250 * 9.0) / 1e6)
    assert em_2027 == pytest.approx(2 * em_2026)  # o preço dobra em 01/01/2027
    assert base["usd_por_milhao"]["vigencia"] == "até 2026-12-31"
    musica = get_provider("gemini-musica")
    assert musica.estimate_cost(_ctx(tmp_path, Cap.MUSIC, {"duracao_s": 30}))[0] == 0.08


def test_sem_chave_ou_sem_teto_recusa_sem_cobrar(monkeypatch):
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "2")
    monkeypatch.setenv("ELEVENLABS_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    with pytest.raises(NotCharged, match="ELEVENLABS_API_KEY"):
        elevenlabs._cliente()
    with pytest.raises(NotCharged, match="GEMINI_API_KEY"):
        gemini_audio._cliente()
    _ligar(monkeypatch, teto=0)
    for modulo in (elevenlabs, gemini_audio):
        with pytest.raises(NotCharged, match="gasto pago está desligado"):
            modulo._cliente()


@pytest.mark.parametrize(
    ("status", "codigo"),
    # o 3º caso é a resposta REAL vista em 2026-12-09 (código genérico, permissão na mensagem)
    [(401, "missing_permissions"), (403, "insufficient_permissions"), (401, "unauthorized")],
)
def test_chave_restrita_sem_permissao_explica_e_nao_cobra(el, tmp_path, status, codigo):
    detalhe = {"type": "auth", "code": codigo, "request_id": "r1",
               "message": f"The API key {CHAVE_EL} is missing the permission"}  # fmt: skip
    el.erro = (status, {"detail": detalhe})
    with pytest.raises(NotCharged) as erro:
        get_provider("elevenlabs-voz").run(_ctx(tmp_path, Cap.SPEECH, {"texto": "Olá."}))
    texto = str(erro.value)
    assert "permissão 'text_to_speech'" in texto and "criando outra chave" in texto
    assert CHAVE_EL not in texto  # a chave nunca aparece
    with pytest.raises(NotCharged, match="permissão 'sound_generation'") as erro:
        get_provider("elevenlabs-efeito").run(
            _ctx(tmp_path, Cap.SFX, {"descricao": "whoosh", "duracao_s": 1})
        )
    assert CHAVE_EL not in str(erro.value)


def test_outros_erros_do_elevenlabs(el, tmp_path):
    voz = get_provider("elevenlabs-voz")
    el.erro = (401, {"detail": {"code": "invalid_api_key", "message": "invalid"}})
    with pytest.raises(NotCharged, match="não aceitou a chave"):
        voz.run(_ctx(tmp_path, Cap.SPEECH, {"texto": "Olá."}))
    el.erro = (402, {"detail": {"code": "insufficient_credits", "message": "no credits"}})
    with pytest.raises(NotCharged, match="sem crédito"):
        voz.run(_ctx(tmp_path, Cap.SPEECH, {"texto": "Olá."}))
    el.erro = (500, {"detail": {"code": "internal", "message": "boom"}})
    with pytest.raises(ProviderError) as erro:  # 5xx: na dúvida, a cobrança fica
        voz.run(_ctx(tmp_path, Cap.SPEECH, {"texto": "Olá."}))
    assert not isinstance(erro.value, NotCharged)


def test_gemini_recusa_de_chave_nao_cobra_e_nao_vaza(gm, tmp_path):
    gm.status = 403
    with pytest.raises(NotCharged, match="recusou a chave GEMINI_API_KEY") as erro:
        get_provider("gemini-voz").run(_ctx(tmp_path, Cap.SPEECH, {"texto": "Olá."}))
    assert CHAVE_GM not in str(erro.value)
    gm.status = 402  # resposta real vista em 2026-12-09: crédito pré-pago esgotado
    with pytest.raises(NotCharged, match="sem crédito pré-pago"):
        get_provider("gemini-musica").run(
            _ctx(tmp_path, Cap.MUSIC, {"descricao": "lo-fi", "duracao_s": 5})
        )


# ---------------------------------------------------------------- texto longo e transcrição


def test_divisao_de_texto_longo_nao_corta_frase():
    frases = [f"Esta é a frase número {i}, com algumas palavras." for i in range(60)]
    texto = " ".join(frases)
    pedacos = audio.dividir_texto(texto, 300)
    assert len(pedacos) > 5 and all(len(p) <= 300 for p in pedacos)
    assert " ".join(pedacos) == texto
    assert all(p.endswith(".") for p in pedacos)  # cada pedaço termina em fim de frase
    # frase maior que o limite é quebrada entre palavras
    longa = audio.dividir_texto("palavra " * 100, 50)
    assert all(len(p) <= 50 for p in longa) and " ".join(longa).split() == ["palavra"] * 100
    assert audio.dividir_texto("   ", 10) == []


def _confere_formato_whisper(transcricao: dict, tempos: str, duracao: float) -> None:
    assert set(transcricao) >= {"idioma", "duracao", "texto", "segmentos", "tempos"}
    assert transcricao["tempos"] == tempos
    assert transcricao["duracao"] == pytest.approx(duracao, abs=0.1)
    anterior = 0.0
    for seg in transcricao["segmentos"]:
        assert set(seg) == {"inicio", "fim", "texto", "palavras"}
        for p in seg["palavras"]:
            assert set(p) == {"inicio", "fim", "palavra"}
            assert anterior - 1e-6 <= p["inicio"] <= p["fim"] <= duracao + 0.05
            anterior = p["inicio"]


def test_elevenlabs_divide_concatena_e_devolve_tempos_medidos(el, tmp_path, monkeypatch):
    voz = get_provider("elevenlabs-voz")
    monkeypatch.setattr(voz, "pedaco_max", 40)
    texto = "Primeira frase curta aqui. Segunda frase também curta. Terceira e última."
    params = {"texto": texto, "idioma": "pt-BR", "estabilidade": 0.4}
    resultado = voz.run(_ctx(tmp_path, Cap.SPEECH, params))
    assert resultado.evidence == Evidence.GENERATIVE and len(el.pedidos) == 3
    pedido = el.pedidos[0]
    assert pedido["path"] == f"/v1/text-to-speech/{voz.voz_padrao}/with-timestamps"
    assert pedido["corpo"]["model_id"] == "eleven_v4" and pedido["corpo"]["language_code"] == "pt"
    assert pedido["corpo"]["voice_settings"] == {"stability": 0.4}
    assert pedido["query"]["output_format"] == "mp3_44100_128"
    assert "previous_text" in el.pedidos[1]["corpo"]  # continuidade entre pedaços
    fala = resultado.outputs["audio"]
    assert fala.suffix == ".wav" and audio.duracao(fala) == pytest.approx(6.0, abs=0.2)
    assert resultado.cost_usd == pytest.approx(len(texto) * 0.08 / 1000, abs=1e-5)
    transcricao = json.loads(resultado.outputs["transcricao"].read_text(encoding="utf-8"))
    _confere_formato_whisper(transcricao, "medidos", 6.0)
    assert transcricao["texto"] == texto and len(transcricao["segmentos"]) == 3
    # o 2º pedaço começa depois do 1º (tempos deslocados pela duração real do áudio)
    assert transcricao["segmentos"][1]["inicio"] >= 1.9


@pytest.mark.parametrize("pcm", [False, True])
def test_gemini_voz_converte_e_marca_tempos_estimados(gm, tmp_path, pcm):
    gm.pcm = pcm
    texto = "Olha só o que eu descobri hoje. Você não vai acreditar!"
    resultado = get_provider("gemini-voz").run(
        _ctx(tmp_path, Cap.SPEECH, {"texto": texto, "estilo": "animada", "voz": "Puck"})
    )
    corpo = gm.pedidos[0]["corpo"]
    assert corpo["generationConfig"]["speechConfig"] == {"voiceConfig": {"voice": "Puck"}}
    assert corpo["contents"][0]["parts"][0]["speech_metadata"] == {"style": "animada"}
    assert gm.pedidos[0]["path"].endswith("/gemini-3.8-flash-tts:generateContent")
    fala = resultado.outputs["audio"]
    sonda = subprocess.run(
        [get_settings().tool("ffprobe"), "-v", "error", "-show_entries",
         "stream=sample_rate,channels,codec_name", "-of", "json", str(fala)],
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    stream = json.loads(sonda)["streams"][0]
    assert (stream["codec_name"], stream["sample_rate"], stream["channels"]) == (
        "pcm_s16le", "44100", 1,
    )  # mesmo formato de saída do elevenlabs-voz
    transcricao = json.loads(resultado.outputs["transcricao"].read_text(encoding="utf-8"))
    _confere_formato_whisper(transcricao, "estimados", 2.0)
    assert [s["texto"] for s in transcricao["segmentos"]] == [
        "Olha só o que eu descobri hoje.", "Você não vai acreditar!"
    ]
    assert resultado.cost_usd == pytest.approx((12 * 0.5 + 50 * 9.0) / 1e6)


def test_segundo_pedaco_falhando_mantem_a_cobranca(el, tmp_path, monkeypatch):
    voz = get_provider("elevenlabs-voz")
    monkeypatch.setattr(voz, "pedaco_max", 20)
    el.erro, el.falhar_no_pedido = (422, {"detail": [{"msg": "texto inválido"}]}), 2
    with pytest.raises(ProviderError, match="já gerado") as erro:
        voz.run(_ctx(tmp_path, Cap.SPEECH, {"texto": "Frase um aqui. Frase dois aqui."}))
    assert not isinstance(erro.value, NotCharged)


def test_lyria_pede_instrumental_e_ajusta_a_duracao(gm, tmp_path):
    resultado = get_provider("gemini-musica").run(
        _ctx(tmp_path, Cap.MUSIC, {"descricao": "lo-fi calmo", "duracao_s": 5})
    )
    pedido = gm.pedidos[0]["corpo"]["contents"][0]["parts"][0]["text"]
    assert "Instrumental only, no vocals" in pedido and "5 seconds" in pedido
    assert audio.duracao(resultado.outputs["audio"]) == pytest.approx(5.0, abs=0.05)
    base = resultado.cost_basis
    assert base["segundos_devolvidos_pelo_modelo"] == pytest.approx(3.0, abs=0.1)
    assert "repetida" in base["ajuste"] and resultado.cost_usd == 0.08


def test_efeito_sonoro_do_elevenlabs(el, tmp_path):
    resultado = get_provider("elevenlabs-efeito").run(
        _ctx(tmp_path, Cap.SFX, {"descricao": "whoosh rápido", "duracao_s": 1})
    )
    corpo = el.pedidos[0]["corpo"]
    assert corpo["model_id"] == "eleven_text_to_sound_v3" and corpo["duration_seconds"] == 1
    assert audio.duracao(resultado.outputs["audio"]) == pytest.approx(1.0, abs=0.1)


# ---------------------------------------------------------------- aplicar a voz no vídeo


def test_fala_curta_completa_com_silencio(clipe_sintetico, tmp_path):
    fala = _tom(tmp_path / "curta.wav", 2.0, 1000)
    r = FfmpegLocal().run(_ctx(tmp_path, Cap.VOICE_APPLY, video=clipe_sintetico, audio=fala))
    base = r.cost_basis
    assert base["ultimo_quadro_congelado_s"] == 0 and base["silencio_no_fim_s"] > 3.5
    assert ffmpeg.probe(r.outputs["video"]).duration == pytest.approx(6.0, abs=0.1)


def test_fala_longa_congela_o_ultimo_quadro(clipe_sintetico, tmp_path):
    fala = _tom(tmp_path / "longa.wav", 8.0, 1000)
    r = FfmpegLocal().run(_ctx(tmp_path, Cap.VOICE_APPLY, video=clipe_sintetico, audio=fala))
    assert r.cost_basis["ultimo_quadro_congelado_s"] == pytest.approx(2.3, abs=0.1)
    info = ffmpeg.probe(r.outputs["video"])
    assert info.duration == pytest.approx(8.3, abs=0.15) and info.has_audio


# ---------------------------------------------------------------- receitas pelo motor


def _importar(clipe: Path) -> str:
    with session_scope() as session:
        project = services.create_project(session, "Projeto Voz")
        return services.import_source(session, project, clipe, rights=Rights.OWN).id


def _criar(source_id: str, receita: str, overrides: dict | None = None, **params) -> str:
    with session_scope() as session:
        source = services.get_source(session, source_id)
        return engine.create_job(
            session,
            project_id=source.project_id,
            source_id=source.id,
            recipe_id=receita,
            params=params,
            provider_overrides=overrides or {},
        ).id


def _nivel_db(video: Path, freq: int) -> float:
    """Volume médio (dB) do áudio numa faixa estreita em volta de `freq`."""
    saida = ffmpeg._ffmpeg(
        "-i", str(video), "-vn", "-af",
        f"bandpass=f={freq}:width_type=q:w=8,volumedetect", "-f", "null", "-",
    ).stderr  # fmt: skip
    return float(re.findall(r"mean_volume: (-?[\d.]+) dB", saida)[-1])


def test_narrar_de_ponta_a_ponta_usa_a_voz_e_os_tempos_dela(el, clipe_sintetico, monkeypatch):
    el.segundos = 8.0  # fala mais longa que o vídeo (6 s)
    el.mp3 = _tom(el.mp3.with_name("longa.mp3"), 8.0, 1000)
    job_id = _criar(
        _importar(clipe_sintetico), "narrar", {Cap.SPEECH: "elevenlabs-voz"},
        texto="Bom dia. Hoje vamos testar a narração. Tudo certo por aqui.", efeitos="nenhum",
    )  # fmt: skip
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        job = session.get(Job, job_id)
        keys = [t.key for t in job.tasks]
        assert keys == ["voz/falar", "final/voz", "final/cameras", "final/legendar", "final/som"]
        tarefas = {t.key: t for t in job.tasks}
        voz_ref = {"task": "voz/falar", "output": "transcricao"}
        assert tarefas["final/legendar"].inputs["transcricao"] == voz_ref
        assert tarefas["final/cameras"].inputs["transcricao"] == voz_ref
        assert "voz/falar" in tarefas["final/legendar"].depends_on
        falar = tarefas["voz/falar"].last_good_attempt
        assert falar.provider == "elevenlabs-voz" and falar.evidence == Evidence.GENERATIVE
        assert falar.cost_usd > 0
        assert tarefas["final/legendar"].last_good_attempt.cost_basis["blocos"] >= 3
        summary = engine.summarize(session, job_id)
        assert summary.delivered == "final/som"
        assert summary.output_seconds == pytest.approx(8.3, abs=0.2)
        final = artifacts.local_path(session.get(Artifact, summary.outputs["final/som"]))
    # o áudio final é a narração (tom de 1 kHz), não o som original do vídeo (440 Hz)
    assert _nivel_db(final, 1000) > _nivel_db(final, 440) + 15


def test_narrar_sem_texto_transcreve_o_video_e_revoza(clipe_sintetico):
    job_id = _criar(_importar(clipe_sintetico), "narrar", legendas=True, cameras=False, som=False)
    with session_scope() as session:
        tarefas = {t.key: t for t in session.get(Job, job_id).tasks}
    assert list(tarefas) == ["voz/transcrever", "voz/falar", "final/voz", "final/legendar"]
    assert tarefas["voz/falar"].inputs == {
        "transcricao": {"task": "voz/transcrever", "output": "transcricao"}
    }
    assert "final/transcrever" not in tarefas


def test_narrar_sem_escolher_a_voz_explica_as_opcoes(clipe_sintetico):
    job_id = _criar(_importar(clipe_sintetico), "narrar", texto="Olá.", som=False,
                    legendas=False, cameras=False)  # fmt: skip
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        tarefa = next(t for t in session.get(Job, job_id).tasks if t.key == "voz/falar")
        erro = tarefa.last_attempt.error
    assert "elevenlabs-voz" in erro and "gemini-voz" in erro and "escolha" in erro


def test_narrar_sem_acabamento_entrega_o_video_narrado(el, clipe_sintetico):
    job_id = _criar(
        _importar(clipe_sintetico), "narrar", {Cap.SPEECH: "elevenlabs-voz"},
        texto="Olá.", som=False, legendas=False, cameras=False,
    )  # fmt: skip
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        assert engine.summarize(session, job_id).delivered == "final/voz"


def test_trilha_descricao_cria_final_trilha_e_alimenta_o_som(gm, clipe_sintetico):
    job_id = _criar(
        _importar(clipe_sintetico), "acabar", {Cap.MUSIC: "gemini-musica"},
        legendas=False, cameras=False, trilha_descricao="lo-fi calmo, sem vocal",
    )  # fmt: skip
    with session_scope() as session:
        tarefas = {t.key: t for t in session.get(Job, job_id).tasks}
        assert list(tarefas) == ["final/trilha", "final/som"]
        assert tarefas["final/som"].inputs["trilha"] == {"task": "final/trilha", "output": "audio"}
        assert tarefas["final/som"].depends_on == ["final/trilha"]
        assert tarefas["final/trilha"].params == {"descricao": "lo-fi calmo, sem vocal"}
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        tarefas = {t.key: t for t in session.get(Job, job_id).tasks}
        trilha = tarefas["final/trilha"].last_good_attempt
        assert trilha.provider == "gemini-musica" and trilha.cost_usd == pytest.approx(0.08)
        assert trilha.cost_basis["segundos_pedidos"] == pytest.approx(6.0, abs=0.1)
        # o depósito guarda pelo conteúdo: o nome é o sha256 do arquivo da trilha gerada
        trilha_usada = tarefas["final/som"].last_good_attempt.cost_basis["trilha"]
        artefato = session.get(Artifact, trilha.outputs["audio"])
        assert trilha_usada == artifacts.local_path(artefato).name


def test_trilha_e_trilha_descricao_juntas_da_erro(clipe_sintetico, tmp_path):
    with pytest.raises(ValueError, match="escolha só um"):
        _criar(_importar(clipe_sintetico), "acabar", trilha=str(clipe_sintetico),
               trilha_descricao="lo-fi")  # fmt: skip


_PLANO_ACABAR_DE_ANTES = [
    ("final/transcrever", Cap.TRANSCRIBE, {"video": "SRC"}, {}, []),
    ("final/cameras", Cap.MULTICAM,
     {"video": "SRC", "transcricao": {"task": "final/transcrever", "output": "transcricao"}},
     {}, ["final/transcrever"]),
    ("final/legendar", Cap.CAPTIONS,
     {"video": {"task": "final/cameras", "output": "video"},
      "transcricao": {"task": "final/transcrever", "output": "transcricao"}},
     {}, ["final/cameras", "final/transcrever"]),
    ("final/som", Cap.AUDIO_MASTER,
     {"video": {"task": "final/legendar", "output": "video"},
      "planos": {"task": "final/cameras", "output": "planos"}},
     {"efeitos": "sutil"}, ["final/legendar", "final/cameras"]),
]  # fmt: skip


def test_plano_sem_os_parametros_novos_fica_identico(clipe_sintetico):
    source_id = _importar(clipe_sintetico)
    job_id = _criar(source_id, "acabar", efeitos="sutil")
    with session_scope() as session:
        artefato = services.get_source(session, source_id).artifact_id
        plano = [
            (t.key, t.capability, t.inputs, t.params, t.depends_on)
            for t in session.get(Job, job_id).tasks
        ]
    esperado = json.loads(
        json.dumps(_PLANO_ACABAR_DE_ANTES).replace('"SRC"', json.dumps({"artifact": artefato}))
    )
    assert [list(p) for p in plano] == [list(e) for e in esperado]


def test_efeitos_ia_gera_dois_sons_uma_vez_e_exige_cortes(clipe_sintetico):
    source_id = _importar(clipe_sintetico)
    job_id = _criar(source_id, "acabar", efeitos_ia=True, legendas=False)
    with session_scope() as session:
        tarefas = {t.key: t for t in session.get(Job, job_id).tasks}
    assert [k for k in tarefas if "efeito" in k] == ["final/efeito-whoosh", "final/efeito-pop"]
    assert all(tarefas[k].capability == Cap.SFX for k in tarefas if "efeito" in k)
    assert tarefas["final/som"].inputs["efeito_pop"] == {
        "task": "final/efeito-pop", "output": "audio"
    }
    with pytest.raises(ValueError, match="som e câmeras"):
        _criar(source_id, "acabar", efeitos_ia=True, cameras=False)
    with pytest.raises(ValueError, match="nenhum"):
        _criar(source_id, "acabar", efeitos_ia=True, efeitos="nenhum")


def test_som_usa_os_efeitos_de_ia_no_lugar_dos_sintetizados(clipe_sintetico, tmp_path):
    planos = tmp_path / "planos.json"
    planos.write_text(json.dumps([{"inicio": 0, "tipo": "aberto"},
                                  {"inicio": 3.0, "tipo": "fechado"}]))  # fmt: skip
    whoosh = _tom(tmp_path / "w.wav", 1.0, 2500)
    ctx = _ctx(tmp_path, Cap.AUDIO_MASTER, {"efeitos": "marcado"}, video=clipe_sintetico,
               planos=planos, efeito_whoosh=whoosh)  # fmt: skip
    base = FfmpegLocal().run(ctx).cost_basis
    assert base["efeitos_colocados"] == 1
    assert base["efeitos_origem"] == {"whoosh": "IA", "pop": "ffmpeg"}

"""Terceiro parecer do juiz independente (2026-12-10): o que faltava provar com teste.

Tudo sem rede: tradutor, voz, roteirista, desenhista e juiz são falsos (ou têm a chamada de
rede trocada por uma falsa); o ffmpeg é o de verdade, em resolução pequena.

- V7 (SPEC-005): na `dublar`, o encaixe falha uma vez; "tentar de novo" não paga tradução nem voz.
- Z10 (SPEC-007): na `criar`, a montagem falha uma vez; roteiro, imagens e voz não são pagos
  de novo.
- E10 (SPEC-006): sem internet no primeiro uso do Whisper, erro em português dizendo o que fazer.
- F9 (SPEC-014): o rosto fica a 40% da altura do recorte do plano fechado.
- J7 (SPEC-008): juiz simulado deixa o RESUMO do trabalho "simulado" (`worst_evidence`).
- SPEC-008: a ajuda de "seguir sem me esperar" avisa que a nota mínima não foi calibrada.
"""

from __future__ import annotations

import base64
import json
import sys
import types
import uuid
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from fabrica import catalog, engine, recipes, services
from fabrica.api import app
from fabrica.catalog import Entry
from fabrica.config import get_settings
from fabrica.db import Evidence, Job, Rights, Status, session_scope
from fabrica.media import audio, cameras, ffmpeg
from fabrica.providers import elevenlabs, openai_texto, register, whisper_local
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult
from fabrica.providers.ffmpeg_local import FfmpegLocal

PEQUENO = {"largura": 216, "altura": 384, "fps": 15}


def _tom(path: Path, segundos: float, freq: int = 1000) -> Path:
    tom = f"sine=frequency={freq}:sample_rate=44100:duration={segundos}"
    ffmpeg._ffmpeg("-f", "lavfi", "-i", tom, str(path))
    return path


def _falhar_uma_vez(monkeypatch: pytest.MonkeyPatch, metodo: str) -> dict[str, int]:
    """Troca um passo do ffmpeg local por um que falha na 1ª chamada e depois funciona."""
    original = getattr(FfmpegLocal, metodo)
    contagem = {"chamadas": 0}

    def falha(self, ctx, basis):
        contagem["chamadas"] += 1
        if contagem["chamadas"] == 1:
            raise ProviderError("falha de teste: disco cheio por um instante")
        return original(self, ctx, basis)

    monkeypatch.setattr(FfmpegLocal, metodo, falha)
    return contagem


def _tentativas(job_id: str) -> dict[str, int]:
    with session_scope() as session:
        return {t.key: len(t.attempts) for t in session.get(Job, job_id).tasks}


def _custo(job_id: str) -> float:
    with session_scope() as session:
        return engine.summarize(session, job_id).cost_usd


# ---------------------------------------------------------------- V7 · dublar (SPEC-005)

FALA_PT = [
    {"inicio": 0.3, "fim": 2.0, "texto": "Olá, pessoal."},
    {"inicio": 2.6, "fim": 5.0, "texto": "Hoje vamos fazer um bolo."},
]
TRADUCAO_EN = ["Hi there, everyone.", "Today we bake a cake."]


@pytest.fixture
def dublagem_falsa(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict:
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "2")
    monkeypatch.setenv("ELEVENLABS_API_KEY", "sk_el_chave_falsa_parecer3")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-falsa")
    get_settings.cache_clear()
    chamadas = {"whisper": 0, "traduzir": 0, "voz": 0}

    def whisper(path: Path, modelo: str, idioma: str | None) -> dict:
        chamadas["whisper"] += 1
        segs = [{**s, "palavras": [{"inicio": s["inicio"], "fim": s["fim"], "palavra": p}
                                   for p in s["texto"].split()]} for s in FALA_PT]  # fmt: skip
        return {"idioma": "pt", "segmentos": segs}

    def pedir_json(*, validar, **kw):
        chamadas["traduzir"] += 1
        dados = {"segmentos": [{"indice": i, "texto": t} for i, t in enumerate(TRADUCAO_EN)]}
        return validar(dados), [{"usd": 0.0004, "modelo_servido": "gpt-teste"}]

    mp3 = _tom(tmp_path / "fala.mp3", 3.0)

    def responder(request: httpx.Request) -> httpx.Response:
        chamadas["voz"] += 1
        texto = json.loads(request.content)["text"]
        passo = 3.0 / len(texto)
        alinhamento = {
            "characters": list(texto),
            "character_start_times_seconds": [round(i * passo, 3) for i in range(len(texto))],
            "character_end_times_seconds": [round((i + 1) * passo, 3) for i in range(len(texto))],
        }
        return httpx.Response(200, json={
            "audio_base64": base64.b64encode(mp3.read_bytes()).decode(), "alignment": alinhamento,
        })  # fmt: skip

    monkeypatch.setattr(whisper_local, "_transcrever", whisper)
    monkeypatch.setattr(openai_texto, "_pedir_json", pedir_json)
    monkeypatch.setattr(elevenlabs, "_cliente", lambda: httpx.Client(
        base_url=elevenlabs.BASE, transport=httpx.MockTransport(responder)))  # fmt: skip
    return chamadas


def test_v7_dublar_encaixe_falha_e_tentar_de_novo_nao_paga_traducao_nem_voz(
    dublagem_falsa, clipe_sintetico, monkeypatch
):
    encaixe = _falhar_uma_vez(monkeypatch, "_dub")
    with session_scope() as session:
        p = services.create_project(session, f"V7 {uuid.uuid4().hex[:6]}")
        fonte = services.import_source(session, p, clipe_sintetico, rights=Rights.OWN)
        job_id = engine.create_job(
            session, project_id=p.id, source_id=fonte.id, recipe_id="dublar",
            params={"idioma_destino": "en", "legendas": False, "som": False},
            provider_overrides={Cap.TRANSLATE: "openai-traducao", Cap.SPEECH: "elevenlabs-voz"},
        ).id  # fmt: skip
    assert engine.run_job(job_id) == Status.FAILED
    antes = _custo(job_id)
    assert antes > 0  # tradução e voz foram cobradas uma vez
    assert dublagem_falsa == {"whisper": 1, "traduzir": 1, "voz": 1}

    with session_scope() as session:
        assert engine.retry_failed(session, job_id) == ["voz/encaixar"]
    assert engine.run_job(job_id) == Status.DONE
    assert encaixe["chamadas"] == 2
    # nada que já tinha concluído rodou de novo: nenhuma chamada nova, custo igual
    assert dublagem_falsa == {"whisper": 1, "traduzir": 1, "voz": 1}
    assert _custo(job_id) == pytest.approx(antes)
    tentativas = _tentativas(job_id)
    assert tentativas["idioma/traduzir"] == 1 and tentativas["voz/falar"] == 1
    assert tentativas["voz/encaixar"] == 2


# ---------------------------------------------------------------- Z10 · criar (SPEC-007)

FALAS = ["Primeira dica para gravar melhor.", "Coloque a luz na frente do rosto."]


class _Pago:
    """Provedor pago falso: reserva e cobra um valor fixo, conta as chamadas."""

    metered = True
    externo = True  # todo provedor pago manda dado para fora (regra do nucleo)
    preco = 0.01
    chamadas = 0

    def estimate_cost(self, ctx: RunContext):
        return self.preco, {"regra": "fixo (teste)"}

    def _resultado(self, outputs: dict) -> RunResult:
        type(self).chamadas += 1
        base = {"custo_medido": True, "tipo": "teste"}
        return RunResult(outputs=outputs, evidence=Evidence.GENERATIVE, model="falso",
                         cost_usd=self.preco, cost_basis=base)  # fmt: skip


class RoteiristaPago(_Pago):
    id = "p3-roteirista"
    preco = 0.01

    def run(self, ctx: RunContext) -> RunResult:
        cenas_ = [{"numero": i + 1, "fala": FALAS[i], "duracao_s": 2.0,
                   "descricao_visual": f"cena {i + 1}: pessoa com celular",
                   "texto_de_tela": f"Dica {i + 1}"}
                  for i in range(int(ctx.params["cenas"]))]  # fmt: skip
        roteiro = {"idioma": "pt-BR", "oferta": "x", "base": "do zero", "duracao_alvo_s": 8,
                   "duracao_total_s": 4.0, "cenas": cenas_,
                   "texto": " ".join(c["fala"] for c in cenas_),
                   "chamada_final": "siga"}  # fmt: skip
        out = ctx.workdir / "roteiro.json"
        out.write_text(json.dumps(roteiro, ensure_ascii=False), encoding="utf-8")
        return self._resultado({"roteiro": out})


class DesenhistaPago(_Pago):
    id = "p3-desenhista"
    preco = 0.02

    def run(self, ctx: RunContext) -> RunResult:
        cena = int(ctx.params.get("cena", 0))
        out = ctx.workdir / "imagem.png"
        ffmpeg._ffmpeg("-f", "lavfi", "-i", "testsrc2=size=432x768:rate=1", "-vf",
                       f"hue=h={cena * 90}", "-frames:v", "1", str(out))  # fmt: skip
        return self._resultado({"imagem": out})


class VozPaga(_Pago):
    id = "p3-voz"
    preco = 0.03

    def run(self, ctx: RunContext) -> RunResult:
        texto = audio.texto_para_falar(ctx.params, ctx.inputs)
        palavras, t = [], 0.1
        for palavra in texto.split():
            palavras.append({"inicio": round(t, 3), "fim": round(t + 0.25, 3), "palavra": palavra})
            t += 0.3 + (0.5 if palavra.endswith(".") else 0.0)
        duracao = round(t + 0.2, 3)
        fala = _tom(ctx.workdir / "fala.wav", duracao)
        transcricao = audio.montar_transcricao(
            palavras, duracao_total=duracao, idioma="pt", tempos="medidos", fonte="falsa"
        )
        arquivo = ctx.workdir / "transcricao.json"
        arquivo.write_text(json.dumps(transcricao, ensure_ascii=False), encoding="utf-8")
        return self._resultado({"audio": fala, "transcricao": arquivo})


class QuadroFalso:
    """Quadro-chave "de verdade" falso (rótulo generativo), para a J7."""

    id = "p3-quadro"

    def run(self, ctx: RunContext) -> RunResult:
        out = ctx.workdir / "quadro.png"
        ffmpeg.filter_image(ctx.one("quadro"), out, "hue=h=60")
        return RunResult(outputs={"imagem": out}, evidence=Evidence.GENERATIVE, model="falso")


class TrocaFalsa:
    """Etapa de vídeo "de verdade" falsa (rótulo generativo): devolve o recorte com outra cor."""

    id = "p3-troca"

    def run(self, ctx: RunContext) -> RunResult:
        out = ctx.workdir / "troca.mp4"
        ffmpeg._ffmpeg("-i", str(ctx.one("video")), "-vf", "hue=h=120", "-c:a", "copy", str(out))
        return RunResult(outputs={"video": out}, evidence=Evidence.GENERATIVE, model="falso")


class JuizAprova:
    id = "p3-juiz"
    evidencia = Evidence.GENERATIVE

    def run(self, ctx: RunContext) -> RunResult:
        veredito = {"aprovado": True, "nota": 8.5, "limiar": float(ctx.params.get("limiar", 7)),
                    "motivo": "ok", "defeitos": []}  # fmt: skip
        return RunResult(outputs={}, evidence=type(self).evidencia, model="falso",
                         veredito=veredito)  # fmt: skip


for _p in (RoteiristaPago(), DesenhistaPago(), VozPaga(), QuadroFalso(), TrocaFalsa(),
           JuizAprova()):  # fmt: skip
    register(_p)

_EXTRAS = (
    Entry("p3-roteirista", Cap.SCRIPT, "p3-roteirista", "bancada"),
    Entry("p3-desenhista", Cap.IMAGE_GENERATE, "p3-desenhista", "bancada"),
    Entry("p3-voz", Cap.SPEECH, "p3-voz", "bancada"),
    Entry("p3-quadro", Cap.KEYFRAME, "p3-quadro", "bancada"),
    Entry("p3-troca", Cap.REPLACE_CHARACTER, "p3-troca", "bancada"),
    Entry("p3-juiz", Cap.JUDGE, "p3-juiz", "bancada"),
)


@pytest.fixture(autouse=True)
def catalogo_com_falsos(monkeypatch: pytest.MonkeyPatch):
    original = catalog.load
    monkeypatch.setattr(catalog, "load", lambda path=catalog.CATALOG_PATH: original(path) + _EXTRAS)
    for cls in (RoteiristaPago, DesenhistaPago, VozPaga):
        cls.chamadas = 0
    JuizAprova.evidencia = Evidence.GENERATIVE


def test_z10_criar_montagem_falha_e_tentar_de_novo_nao_paga_roteiro_imagens_nem_voz(monkeypatch):
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    get_settings.cache_clear()
    montagem = _falhar_uma_vez(monkeypatch, "_stills")
    with session_scope() as session:
        p = services.create_project(session, f"Z10 {uuid.uuid4().hex[:6]}")
        job_id = engine.create_job(
            session, project_id=p.id, source_id=None, recipe_id="criar",
            params={"tema": "2 dicas", "cenas": 2, "aprovar_roteiro": False,
                    "aprovar_imagens": False, "legendas": False, "som": False, **PEQUENO},
            provider_overrides={Cap.SCRIPT: "p3-roteirista", Cap.IMAGE_GENERATE: "p3-desenhista",
                                Cap.SPEECH: "p3-voz"},
        ).id  # fmt: skip
    assert engine.run_job(job_id) == Status.FAILED
    antes = _custo(job_id)
    assert antes == pytest.approx(0.01 + 2 * 0.02 + 0.03)
    chamadas = (RoteiristaPago.chamadas, DesenhistaPago.chamadas, VozPaga.chamadas)
    assert chamadas == (1, 2, 1)

    with session_scope() as session:
        assert engine.retry_failed(session, job_id) == ["final/montar-cenas"]
    assert engine.run_job(job_id) == Status.DONE
    assert montagem["chamadas"] == 2
    assert (RoteiristaPago.chamadas, DesenhistaPago.chamadas, VozPaga.chamadas) == chamadas
    assert _custo(job_id) == pytest.approx(antes)
    tentativas = _tentativas(job_id)
    assert tentativas["roteiro/escrever"] == 1 and tentativas["voz/falar"] == 1
    assert tentativas["cena1/imagem"] == 1 and tentativas["cena2/imagem"] == 1
    assert tentativas["final/montar-cenas"] == 2


# ---------------------------------------------------------------- E10 · Whisper sem internet (006)


def test_e10_sem_internet_no_primeiro_uso_vira_erro_em_portugues(
    monkeypatch: pytest.MonkeyPatch, clipe_sintetico: Path, tmp_path: Path
):
    class SemInternet:
        def __init__(self, *a, **k):
            raise OSError("We couldn't connect to 'https://huggingface.co' to load this model")

    falso = types.ModuleType("faster_whisper")
    falso.WhisperModel = SemInternet  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "faster_whisper", falso)
    monkeypatch.setattr(whisper_local, "_CACHE", {})
    ctx = RunContext(capability=Cap.TRANSCRIBE, params={"modelo_whisper": "small"},
                     inputs={"video": clipe_sintetico}, workdir=tmp_path)  # fmt: skip
    with pytest.raises(ProviderError) as erro:
        whisper_local.WhisperLocal().run(ctx)
    texto = str(erro.value)
    assert "precisa de internet" in texto and "conecte" in texto
    assert "modelo_whisper=tiny" in texto and "Tentar de novo" in texto
    assert "OSError" in texto  # o detalhe técnico fica no fim, para quem for investigar
    assert whisper_local._CACHE == {}  # nada quebrado fica guardado: a próxima vez tenta baixar


# ---------------------------------------------------------------- F9 · rosto a 40% (SPEC-014)


@pytest.mark.parametrize("zoom", [1.1, 1.25, 1.6])
@pytest.mark.parametrize(("largura", "altura"), [(1080, 1920), (480, 854), (720, 1280)])
def test_f9_rosto_fica_a_40_por_cento_da_altura_do_recorte(largura, altura, zoom):
    foco_y = 0.45  # longe das bordas: o recorte não encosta em cima nem embaixo
    w, h, x, y = cameras.recorte(largura, altura, zoom, (0.5, foco_y))
    assert y > 0 and y + h < altura
    rosto_no_recorte = foco_y * altura - y
    assert rosto_no_recorte == pytest.approx(cameras.ROSTO_NO_RECORTE * h, abs=1.0)
    assert cameras.ROSTO_NO_RECORTE == 0.40


def test_f9_rosto_perto_da_borda_o_recorte_nao_sai_do_quadro():
    w, h, x, y = cameras.recorte(1080, 1920, 1.25, (0.5, 0.05))
    assert y == 0  # o rosto fica mais alto que 40%, mas a imagem não sai do quadro
    w, h, x, y = cameras.recorte(1080, 1920, 1.25, (0.5, 0.98))
    assert y + h == 1920


# ---------------------------------------------------------------- J7 · rótulo no resumo (008)


@pytest.fixture(scope="module")
def foto(clipe_sintetico: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ffmpeg.frame_at(clipe_sintetico, tmp_path_factory.mktemp("ref") / "lia.png", t=1.0)


def test_j7_juiz_simulado_deixa_o_resumo_do_trabalho_simulado(clipe_sintetico, foto):
    api = TestClient(app)
    slug = api.post("/api/projetos", json={"nome": "J7"}).json()["slug"]
    with clipe_sintetico.open("rb") as handle:
        fonte = api.post(f"/api/projetos/{slug}/fontes",
                         files={"arquivo": ("clipe.mp4", handle, "video/mp4")},
                         data={"direitos": "licenciado", "titulo": "Clipe"})  # fmt: skip
    fonte = fonte.json()["id"]
    with foto.open("rb") as handle:
        personagem = api.post(f"/api/projetos/{slug}/personagens",
                              files={"imagem": ("lia.png", handle, "image/png")},
                              data={"nome": "Lia"}).json()["id"]  # fmt: skip
    provedores = {Cap.KEYFRAME: "p3-quadro", Cap.JUDGE: "p3-juiz",
                  Cap.REPLACE_CHARACTER: "p3-troca"}  # fmt: skip
    rotulos = {}
    for evidencia in (Evidence.GENERATIVE, Evidence.SIMULATED):
        JuizAprova.evidencia = evidencia
        r = api.post("/api/trabalhos", json={
            "fonte_id": fonte, "personagem_id": personagem, "iniciar": False,
            "params": {"tomadas": [0], "juiz": "ia", "aprovar_sozinho": True},
            "provedores": provedores,
        })  # fmt: skip
        assert r.status_code == 201, r.text
        job_id = r.json()["id"]
        estado = engine.run_job(job_id)
        if estado == Status.WAITING:  # juiz simulado: o motor pode pedir o olho do fundador
            with session_scope() as session:
                for t in engine.waiting_approval(session.get(Job, job_id)):
                    engine.approve_task(session, job_id, t.key)
            estado = engine.run_job(job_id)
        assert estado == Status.DONE
        with session_scope() as session:
            rotulos[evidencia] = engine.worst_evidence(engine.summarize(session, job_id))
    assert rotulos[Evidence.GENERATIVE] == Evidence.GENERATIVE
    assert rotulos[Evidence.SIMULATED] == Evidence.SIMULATED


# ---------------------------------------------------------------- 008 · ajuda de "aprovar sozinho"


def test_ajuda_de_aprovar_sozinho_avisa_que_a_nota_nao_foi_calibrada():
    modelar = recipes.get_recipe("modelar")
    campo = next(c for c in modelar.campos if c.nome == "aprovar_sozinho")
    assert "não foi calibrada" in campo.ajuda and "só para teste" in campo.ajuda
    assert "não foi calibrada" in modelar.params_help["aprovar_sozinho"]

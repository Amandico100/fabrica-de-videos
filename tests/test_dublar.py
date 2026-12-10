"""Receita `dublar` (SPEC-005): encaixe da fala traduzida no tempo do vídeo original.

Sem rede: transcritor, tradutor e voz são falsos; o áudio é de verdade (tons do ffmpeg),
para o encaixe, o `final/voz`, a legenda e o som rodarem igual à prova real.
"""

from __future__ import annotations

import base64
import contextlib
import json
import re
import uuid
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from fabrica import artifacts, engine, services
from fabrica.cli import app
from fabrica.config import get_settings
from fabrica.db import Artifact, Evidence, Job, Rights, Status, session_scope
from fabrica.media import audio, dublagem, ffmpeg, legendas
from fabrica.providers import elevenlabs, openai_texto, whisper_local
from fabrica.providers.base import Cap, RunContext
from fabrica.providers.ffmpeg_local import FfmpegLocal

CHAVE_EL = "sk_el_chave_secreta_dublar"

# ---------------------------------------------------------------- encaixe (conta pura)


def _seco(originais, duracoes, video=10.0):
    cortes, t = [], 0.0
    for d in duracoes:
        cortes.append((t, t + d))
        t += d + 0.2
    return dublagem.planejar_encaixe(originais, cortes, video, folga_final=0.3)


def _coerente(encaixes, video: float) -> None:
    anterior = 0.0
    for e in encaixes:
        assert 1.0 <= e.fator <= dublagem.ACELERACAO_MAX + 1e-9  # nunca desacelera
        assert e.inicio >= e.original_inicio - 1e-9  # nunca começa antes do original
        assert e.inicio >= anterior - 1e-9 and e.fim >= e.inicio  # crescente, sem sobrepor
        assert e.fim - e.inicio == pytest.approx(e.duracao_nova / e.fator)
        anterior = e.fim


def test_fala_que_cabe_vai_sem_mexer_e_fala_curta_deixa_silencio():
    encaixes = _seco([(0.5, 2.5), (3.0, 5.0)], [1.5, 0.6])
    assert [e.regra for e in encaixes] == ["cabe", "cabe"]
    assert [e.fator for e in encaixes] == [1.0, 1.0]  # curta: não desacelera
    assert [e.inicio for e in encaixes] == [0.5, 3.0]
    assert encaixes[1].fim == pytest.approx(3.6)  # o resto do segmento fica em silêncio
    _coerente(encaixes, 10.0)


def test_fala_um_pouco_longa_acelera_ate_15_por_cento():
    encaixes = _seco([(0.0, 2.0), (3.0, 5.0)], [2.2, 1.0])
    assert encaixes[0].regra == "acelerou"
    assert encaixes[0].fator == pytest.approx(1.1)
    assert encaixes[0].fim == pytest.approx(2.0)  # termina junto com o original
    _coerente(encaixes, 10.0)


def test_mais_longa_ainda_invade_a_pausa_a_1_15():
    encaixes = _seco([(0.0, 2.0), (3.0, 5.0)], [2.5, 1.0])
    assert encaixes[0].regra == "invadiu a pausa"
    assert encaixes[0].fator == pytest.approx(1.15)
    assert 2.0 < encaixes[0].fim <= 3.0
    assert encaixes[1].inicio == 3.0 and encaixes[1].deslocamento == 0  # ninguém empurrado
    _coerente(encaixes, 10.0)


def test_sem_espaco_empurra_os_seguintes():
    encaixes = _seco([(0.0, 2.0), (3.0, 5.0), (6.0, 7.0)], [4.0, 2.0, 0.5])
    # o empurrado tem menos espaço (começa em 3,53 s): também precisa invadir a pausa
    assert [e.regra for e in encaixes] == ["empurrou", "invadiu a pausa", "cabe"]
    fim0 = 4.0 / 1.15
    assert encaixes[1].inicio == pytest.approx(fim0 + dublagem.FOLGA_ENTRE_S)
    assert encaixes[1].deslocamento == pytest.approx(fim0 + dublagem.FOLGA_ENTRE_S - 3.0)
    _coerente(encaixes, 10.0)


def test_ultimo_segmento_que_nao_cabe_passa_do_fim_do_video():
    encaixes = _seco([(0.0, 2.0), (2.5, 5.5)], [1.0, 5.0], video=6.0)
    assert encaixes[-1].regra == "passou do fim" and encaixes[-1].fator == pytest.approx(1.15)
    assert encaixes[-1].fim > 6.0 - 0.3
    # o último segmento usa o fim do vídeo (menos a folga) como limite antes de passar
    quase = _seco([(0.0, 2.0), (2.5, 5.0)], [1.0, 3.1], video=6.0)
    assert quase[-1].regra == "invadiu a pausa" and quase[-1].fim <= 5.7 + 1e-9


def test_segmentos_cortados_no_meio_da_frase_viram_uma_frase_so():
    """Caso da prova real: o transcritor cortou 'with chocolate | frosting.'."""
    segs = [
        {"inicio": 0.0, "fim": 7.84, "texto": "Hey! Today a cake with chocolate"},
        {"inicio": 7.84, "fim": 13.8, "texto": "frosting. It's easy."},
        {"inicio": 14.96, "fim": 17.68, "texto": "Save this video"},
    ]
    assert dublagem.juntar_frases(segs) == [
        (0.0, 13.8, "Hey! Today a cake with chocolate frosting. It's easy."),
        (14.96, 17.68, "Save this video"),  # sem ponto no fim: fecha sozinha
    ]


def test_numero_de_segmentos_diferente_e_erro_claro():
    with pytest.raises(ValueError, match="segmento"):
        dublagem.planejar_encaixe([(0, 1)], [(0, 1), (1, 2)], 5.0)


def _palavras(texto: str, inicio: float, passo: float) -> list[dict]:
    saida = []
    for i, p in enumerate(texto.split()):
        saida.append({"inicio": inicio + i * passo, "fim": inicio + (i + 0.8) * passo,
                      "palavra": p})  # fmt: skip
    return saida


def test_palavras_vao_para_o_segmento_certo_e_tempos_finais_coerentes():
    textos = ["Hi, everyone.", "Today we make a cake."]
    palavras = _palavras(" ".join(textos), 0.1, 0.4)  # 7 palavras, 0,1 a 2,82 s
    grupos, exato = dublagem.agrupar_palavras(palavras, textos)
    assert exato and [len(g) for g in grupos] == [2, 5]
    # serviço que normalizou o texto (uma palavra a mais): reparte proporcional
    grupos2, exato2 = dublagem.agrupar_palavras(palavras + [palavras[-1]], textos)
    assert not exato2 and sum(len(g) for g in grupos2) == 8
    cortes = dublagem.cortes_dos_grupos(grupos, 3.0)
    assert cortes[0][0] == pytest.approx(0.07) and cortes[0][1] <= cortes[1][0]
    encaixes = dublagem.planejar_encaixe([(1.0, 1.5), (2.0, 3.0)], cortes, 6.0)
    t = dublagem.transcricao_final(
        encaixes, grupos, textos, exato=True, idioma="en", tempos="medidos",
        duracao_total=6.0, fonte="teste",
    )  # fmt: skip
    assert [s["texto"] for s in t["segmentos"]] == textos and t["tempos"] == "medidos"
    anterior = 0.0
    for seg, enc in zip(t["segmentos"], encaixes, strict=True):
        assert enc.inicio - 1e-6 <= seg["inicio"] <= seg["fim"] <= enc.fim + 1e-6
        for p in seg["palavras"]:
            assert anterior - 1e-6 <= p["inicio"] <= p["fim"]
            anterior = p["inicio"]
    assert t["segmentos"][0]["inicio"] >= 1.0  # foi para o lugar do original


# ---------------------------------------------------------------- áudio de verdade


def _tom(path: Path, segundos: float, freq: int) -> Path:
    ffmpeg._ffmpeg(
        "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=44100:duration={segundos}",
        str(path),
    )  # fmt: skip
    return path


def _nivel_db(arquivo: Path, freq: int) -> float:
    saida = ffmpeg._ffmpeg(
        "-i", str(arquivo), "-vn", "-af",
        f"bandpass=f={freq}:width_type=q:w=8,volumedetect", "-f", "null", "-",
    ).stderr  # fmt: skip
    return float(re.findall(r"mean_volume: (-?[\d.]+) dB", saida)[-1])


def _json(path: Path, dados: dict) -> Path:
    path.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return path


def test_cada_trecho_soa_no_lugar_planejado(tmp_path):
    """Regressão: o amix sozinho jogava fora o silêncio inicial e adiantava tudo."""
    fala = _tom(tmp_path / "fala.mp3", 7.0, 1000)
    encaixes = dublagem.planejar_encaixe([(0.3, 2.0), (2.6, 5.0)], [(0.0, 2.6), (2.65, 7.0)], 6.0)
    dub = dublagem.montar_audio(fala, encaixes, tmp_path / "o.wav", duracao=encaixes[-1].fim)
    assert audio.duracao(dub) == pytest.approx(encaixes[-1].fim, abs=0.01)
    saida = ffmpeg._ffmpeg(
        "-i", str(dub), "-af", "silencedetect=n=-40dB:d=0.02", "-f", "null", "-"
    ).stderr  # fmt: skip
    fins = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", saida)]
    inicios = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", saida)]
    assert fins[0] == pytest.approx(0.3, abs=0.02)  # a fala começa no 1º segmento original
    assert inicios[1] == pytest.approx(encaixes[0].fim, abs=0.02)  # e o 1º trecho acaba onde
    assert fins[1] == pytest.approx(encaixes[1].inicio, abs=0.02)  # o plano disse


def test_encaixe_real_mantem_a_duracao_e_mistura_o_original_baixinho(clipe_sintetico, tmp_path):
    fala = _tom(tmp_path / "fala.wav", 3.0, 1000)
    textos = ["Hi, everyone.", "Today we make a cake."]
    palavras = _palavras(" ".join(textos), 0.1, 0.4)
    falada = {"idioma": "en", "tempos": "medidos", "fonte_dos_tempos": "teste",
              "segmentos": [{"inicio": 0.1, "fim": 2.8, "texto": " ".join(textos),
                             "palavras": palavras}]}  # fmt: skip
    traducao = {"idioma": "en", "segmentos": [
        {"inicio": 0.5, "fim": 1.5, "texto": textos[0]},
        {"inicio": 2.0, "fim": 4.5, "texto": textos[1]},
    ]}  # fmt: skip
    workdir = tmp_path / "w"
    workdir.mkdir()
    ctx = RunContext(
        capability=Cap.DUB, params={"manter_som_original": True}, workdir=workdir,
        inputs={"video": clipe_sintetico, "audio": fala,
                "transcricao": _json(tmp_path / "f.json", falada),
                "traducao": _json(tmp_path / "t.json", traducao)},
    )  # fmt: skip
    r = FfmpegLocal().run(ctx)
    assert r.evidence == Evidence.DETERMINISTIC
    base = r.cost_basis
    assert "SEM sincronia de boca" in base["aviso"] and "vaza" in base["audio_original"]
    assert base["vai_congelar_s"] == 0 and len(base["segmentos"]) == 2
    assert {"duracao_original_s", "duracao_nova_s", "fator", "deslocamento"} <= set(
        base["segmentos"][0]
    )
    dub = r.outputs["audio"]
    # com o som original: vai até perto do fim do vídeo (6 s), sem passar dele
    assert audio.duracao(dub) == pytest.approx(6.0 - 0.31, abs=0.05)
    assert _nivel_db(dub, 1000) > _nivel_db(dub, 440) + 6  # a dublagem por cima
    assert _nivel_db(dub, 440) > -60  # o original está lá, baixinho
    t = json.loads(r.outputs["transcricao"].read_text(encoding="utf-8"))
    assert [s["texto"] for s in t["segmentos"]] == textos
    assert t["segmentos"][0]["inicio"] >= 0.5 and t["segmentos"][1]["inicio"] >= 2.0


# ---------------------------------------------------------------- receita de ponta a ponta

FALA_PT = [
    {"inicio": 0.3, "fim": 2.0, "texto": "Olá, pessoal."},
    {"inicio": 2.6, "fim": 5.0, "texto": "Hoje vamos fazer um bolo."},
]
TRADUCAO_EN = ["Hi there, everyone.", "Today we are making a carrot cake."]


@pytest.fixture
def falsos(monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory):
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "2")
    monkeypatch.setenv("ELEVENLABS_API_KEY", CHAVE_EL)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-falsa")
    get_settings.cache_clear()
    chamadas = {"whisper": 0, "traduzir": 0, "voz": []}

    def whisper(path: Path, modelo: str, idioma: str | None) -> dict:
        chamadas["whisper"] += 1
        segs = [{**s, "palavras": [{"inicio": s["inicio"], "fim": s["fim"], "palavra": p}
                                   for p in s["texto"].split()]} for s in FALA_PT]  # fmt: skip
        return {"idioma": "pt", "segmentos": segs}

    def pedir_json(*, validar, **kw):
        chamadas["traduzir"] += 1
        dados = {"segmentos": [{"indice": i, "texto": t} for i, t in enumerate(TRADUCAO_EN)]}
        return validar(dados), [{"usd": 0.0004, "modelo_servido": "gpt-5.6-terra"}]

    pasta = tmp_path_factory.mktemp("dub")
    segundos = 7.0  # fala nova mais longa que o vídeo (6 s): testa acelerar, invadir e congelar
    mp3 = _tom(pasta / "fala.mp3", segundos, 1000)

    def responder(request: httpx.Request) -> httpx.Response:
        corpo = json.loads(request.content)
        chamadas["voz"].append(corpo)
        texto = corpo["text"]
        passo = segundos / len(texto)
        alinhamento = {
            "characters": list(texto),
            "character_start_times_seconds": [round(i * passo, 3) for i in range(len(texto))],
            "character_end_times_seconds": [round((i + 1) * passo, 3) for i in range(len(texto))],
        }
        return httpx.Response(200, json={
            "audio_base64": base64.b64encode(mp3.read_bytes()).decode(), "alignment": alinhamento,
        })  # fmt: skip

    def cliente() -> httpx.Client:
        return httpx.Client(base_url=elevenlabs.BASE, transport=httpx.MockTransport(responder))

    monkeypatch.setattr(whisper_local, "_transcrever", whisper)
    monkeypatch.setattr(openai_texto, "_pedir_json", pedir_json)
    monkeypatch.setattr(elevenlabs, "_cliente", cliente)
    return chamadas


def _criar(clipe: Path, receita: str, overrides: dict | None = None, **params) -> str:
    with session_scope() as session:
        project = services.create_project(session, f"Projeto {receita} {uuid.uuid4().hex[:8]}")
        source = services.import_source(session, project, clipe, rights=Rights.OWN)
        return engine.create_job(
            session, project_id=project.id, source_id=source.id, recipe_id=receita,
            params=params, provider_overrides=overrides or {},
        ).id  # fmt: skip


ESCOLHA = {Cap.TRANSLATE: "openai-traducao", Cap.SPEECH: "elevenlabs-voz"}


def test_dublar_de_ponta_a_ponta(falsos, clipe_sintetico, monkeypatch):
    queimadas: list[str] = []
    dividir = legendas.dividir_em_blocos

    def espiar(transcricao: dict, **kw):
        blocos = dividir(transcricao, **kw)
        queimadas.extend(b.texto for b in blocos)
        return blocos

    monkeypatch.setattr(legendas, "dividir_em_blocos", espiar)
    job_id = _criar(clipe_sintetico, "dublar", ESCOLHA, idioma_destino="en", estilo="bloco",
                    efeitos="nenhum", voz="voz-teste")  # fmt: skip
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        job = session.get(Job, job_id)
        tarefas = {t.key: t for t in job.tasks}
        assert list(tarefas) == ["final/transcrever", "idioma/traduzir", "voz/falar",
                                 "voz/encaixar", "final/voz", "final/legendar", "final/som"]
        encaixe_ref = {"task": "voz/encaixar", "output": "transcricao"}
        assert tarefas["final/legendar"].inputs["transcricao"] == encaixe_ref
        assert tarefas["final/legendar"].params == {"estilo_legenda": "bloco"}
        assert tarefas["final/voz"].inputs["audio"] == {"task": "voz/encaixar", "output": "audio"}
        assert tarefas["voz/falar"].params == {"idioma": "en", "voz": "voz-teste"}
        base = tarefas["voz/encaixar"].last_good_attempt.cost_basis
        regras = [s["regra"] for s in base["segmentos"]]
        assert regras == ["invadiu a pausa", "passou do fim"]
        assert base["mapeamento"].startswith("exato") and base["tempos"] == "medidos"
        assert base["vai_congelar_s"] > 0
        summary = engine.summarize(session, job_id)
        assert summary.delivered == "final/som"
        final = artifacts.local_path(session.get(Artifact, summary.outputs["final/som"]))
        transcricao_final = artifacts.local_path(
            session.get(Artifact, tarefas["voz/encaixar"].last_good_attempt.outputs["transcricao"])
        )
    # uma transcrição só (a do original), uma tradução, uma chamada de voz para o texto todo
    assert falsos["whisper"] == 1 and falsos["traduzir"] == 1 and len(falsos["voz"]) == 1
    assert falsos["voz"][0]["text"] == " ".join(TRADUCAO_EN)
    assert falsos["voz"][0]["language_code"] == "en"
    # a legenda queimada está no idioma novo
    assert " ".join(queimadas).split() == " ".join(TRADUCAO_EN).split()
    t = json.loads(transcricao_final.read_text(encoding="utf-8"))
    assert [s["texto"] for s in t["segmentos"]] == TRADUCAO_EN and t["idioma"] == "en"
    assert t["segmentos"][0]["inicio"] >= 0.3 and t["segmentos"][1]["inicio"] >= 2.6
    # o vídeo só cresceu porque a fala não coube (congelou o último quadro)
    info = ffmpeg.probe(final)
    assert info.duration == pytest.approx(t["duracao"], abs=0.15) and info.duration > 6.0
    assert _nivel_db(final, 1000) > _nivel_db(final, 440) + 15  # o som é a dublagem


def test_dublar_de_ponta_a_ponta_com_fala_que_cabe_nao_aumenta_o_video(
    falsos, clipe_sintetico, monkeypatch, tmp_path
):
    """Fala nova mais curta que os trechos originais: nada acelera, nada congela e o vídeo
    entregue tem a MESMA duração do original (6 s)."""
    mp3 = _tom(tmp_path / "fala-curta.mp3", 3.0, 1000)

    def responder(request: httpx.Request) -> httpx.Response:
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

    monkeypatch.setattr(elevenlabs, "_cliente", lambda: httpx.Client(
        base_url=elevenlabs.BASE, transport=httpx.MockTransport(responder)))  # fmt: skip
    job_id = _criar(clipe_sintetico, "dublar", ESCOLHA, idioma_destino="en", efeitos="nenhum")
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        tarefas = {t.key: t for t in session.get(Job, job_id).tasks}
        base = tarefas["voz/encaixar"].last_good_attempt.cost_basis
        assert base["vai_congelar_s"] == 0
        assert all(s["fator"] == pytest.approx(1.0) for s in base["segmentos"])
        summary = engine.summarize(session, job_id)
        final = artifacts.local_path(session.get(Artifact, summary.outputs["final/som"]))
    original = ffmpeg.probe(clipe_sintetico).duration
    assert ffmpeg.probe(final).duration == pytest.approx(original, abs=0.1)
    assert _nivel_db(final, 1000) > _nivel_db(final, 440) + 15  # o som é a dublagem


def test_dublar_exige_idioma_e_escolha_de_provedor(falsos, clipe_sintetico):
    with pytest.raises(ValueError, match="idioma_destino"):
        _criar(clipe_sintetico, "dublar", ESCOLHA)
    job_id = _criar(clipe_sintetico, "dublar", idioma_destino="en")
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        tarefa = next(t for t in session.get(Job, job_id).tasks if t.key == "idioma/traduzir")
        erro = tarefa.last_attempt.error
    assert "openai-traducao" in erro and "claude-traducao" in erro
    assert falsos["traduzir"] == 0 and falsos["voz"] == []


def test_linha_de_comando_sem_provedor_explica_as_opcoes():
    resultado = CliRunner().invoke(app, ["dublar", "src_qualquer", "--para", "en"])
    assert resultado.exit_code == 1
    texto = resultado.output
    with contextlib.suppress(ValueError):  # versões do click separam ou não o stderr
        texto += resultado.stderr or ""
    assert "--traduzir-por" in texto and "--voz-por" in texto
    assert "openai-traducao" in texto and "elevenlabs-voz" in texto


def test_campos_do_formulario_e_planos_vizinhos_inalterados(clipe_sintetico):
    from fabrica.recipes import get_recipe

    campos = {c.nome: c for c in get_recipe("dublar").campos}
    assert campos["idioma_destino"].tipo == "idioma" and campos["idioma_destino"].obrigatorio
    provedores = {c.capacidade for c in campos.values() if c.tipo == "provedor"}
    assert provedores == {Cap.TRANSLATE, Cap.SPEECH}
    assert campos["manter_som_original"].padrao is False and campos["legendas"].padrao is True
    assert {c.grupo for c in campos.values()} == {"Idioma", "Voz", "Acabamento"}

    def chaves(receita: str, **params) -> list[str]:
        with session_scope() as session:
            job_id = _criar(clipe_sintetico, receita, **params)
            return [t.key for t in session.get(Job, job_id).tasks]

    assert chaves("narrar", texto="Olá.") == [
        "voz/falar", "final/voz", "final/cameras", "final/legendar", "final/som"
    ]  # fmt: skip
    assert chaves("traduzir", idioma_destino="en") == [
        "final/transcrever", "idioma/traduzir", "final/legendar"
    ]  # fmt: skip
    assert chaves("acabar") == [
        "final/transcrever", "final/cameras", "final/legendar", "final/som"
    ]  # fmt: skip

"""SPEC-007 · Receita `criar`: roteiro → imagens por cena → voz → montagem com movimento.

Nada aqui usa rede: roteirista, desenhista e voz são falsos (rótulo "simulado"); a montagem
e o acabamento são o ffmpeg de verdade, em resolução pequena para rodar rápido.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from fabrica import artifacts, catalog, cli, engine, services
from fabrica.catalog import Entry
from fabrica.config import get_settings
from fabrica.db import Artifact, Evidence, Job, Rights, Status, session_scope
from fabrica.media import audio, cenas, ffmpeg
from fabrica.providers import get_provider, register
from fabrica.providers._imagem_por_referencia import Gerar
from fabrica.providers._texto_comum import validar_roteiro
from fabrica.providers.base import Cap, NotCharged, RunContext, RunResult
from fabrica.providers.ffmpeg_local import FfmpegLocal

PEQUENO = {"largura": 216, "altura": 384, "fps": 15}
FALAS = [
    "Primeira dica rápida para você gravar melhor.",
    "Coloque a luz sempre na frente do rosto.",
    "Deixe o celular na altura dos olhos.",
    "Fale olhando para a lente e siga para mais.",
]


# ------------------------------------------------------------------ provedores falsos


def _roteiro(n: int) -> dict:
    cenas_ = [
        {"numero": i + 1, "fala": FALAS[i % len(FALAS)], "duracao_s": 2.0,
         "descricao_visual": f"cena numero {i + 1}: pessoa segurando um celular, plano {i + 1}",
         "texto_de_tela": f"Dica {i + 1}"}
        for i in range(n)
    ]  # fmt: skip
    return {"idioma": "pt-BR", "oferta": "x", "base": "do zero", "duracao_alvo_s": 8,
            "duracao_total_s": 2.0 * n, "cenas": cenas_,
            "texto": " ".join(c["fala"] for c in cenas_), "chamada_final": "siga"}  # fmt: skip


class RoteiristaFalso:
    id = "roteirista-falso"
    externo = True  # como os de verdade: o texto sai da máquina
    devolver: int | None = None  # número de cenas devolvido (None = o pedido)
    chamadas: list[dict] = []

    def run(self, ctx: RunContext) -> RunResult:
        n = type(self).devolver or int(ctx.params["cenas"])
        transcricao = None
        if "transcricao" in ctx.inputs:
            transcricao = json.loads(ctx.one("transcricao").read_text(encoding="utf-8"))
        type(self).chamadas.append({"params": dict(ctx.params), "transcricao": transcricao})
        out = ctx.workdir / "roteiro.json"
        out.write_text(json.dumps(_roteiro(n), ensure_ascii=False), encoding="utf-8")
        return RunResult(outputs={"roteiro": out}, evidence=Evidence.SIMULATED, model="falso")


class DesenhistaFalso(Gerar):
    """Monta o pedido pelo MESMO código dos provedores de imagem de verdade e pinta um PNG
    com textura (o movimento só aparece em imagem com detalhe) e cor diferente por cena."""

    id = "desenhista-falso"
    pedidos: list[dict] = []

    def _proporcao(self, ctx, base):
        return None

    def run(self, ctx: RunContext) -> RunResult:
        ctx.workdir.mkdir(parents=True, exist_ok=True)
        pedido, _ = self._montar(ctx)
        prompt = self._prompt(ctx, pedido)
        cena = int(ctx.params.get("cena", 0))
        refs = [r["arquivo"] for r in pedido.rotulos]
        type(self).pedidos.append({"cena": cena, "prompt": prompt, "personagem": refs})
        out = ctx.workdir / "imagem.png"
        fonte = ("testsrc2", "smptebars", "testsrc", "rgbtestsrc")[cena % 4]
        ffmpeg._ffmpeg("-f", "lavfi", "-i", f"{fonte}=size=432x768:rate=1", "-vf",
                       f"hue=h={cena * 90}", "-frames:v", "1", str(out))  # fmt: skip
        return RunResult(outputs={"imagem": out}, evidence=Evidence.SIMULATED, model="falso")


class VozFalsa:
    """Tom de 1 kHz com tempo por palavra: 0,3 s por palavra e 0,5 s de pausa depois de ponto."""

    id = "voz-falsa"
    embaralhar = False  # True: a transcrição não bate com o roteiro (caminho proporcional)
    textos: list[str] = []

    def run(self, ctx: RunContext) -> RunResult:
        texto = audio.texto_para_falar(ctx.params, ctx.inputs)
        type(self).textos.append(texto)
        palavras, t = [], 0.1
        for i, palavra in enumerate(texto.split()):
            nome = f"zz{i}" if type(self).embaralhar else palavra
            palavras.append({"inicio": round(t, 3), "fim": round(t + 0.25, 3), "palavra": nome})
            t += 0.3 + (0.5 if palavra.endswith(".") else 0.0)
        duracao = round(t + 0.2, 3)
        fala = ctx.workdir / "fala.wav"
        tom = f"sine=frequency=1000:sample_rate=44100:duration={duracao}"
        ffmpeg._ffmpeg("-f", "lavfi", "-i", tom, str(fala))
        transcricao = audio.montar_transcricao(
            palavras, duracao_total=duracao, idioma="pt", tempos="medidos", fonte="falsa"
        )
        arquivo = ctx.workdir / "transcricao.json"
        arquivo.write_text(json.dumps(transcricao, ensure_ascii=False), encoding="utf-8")
        return RunResult(outputs={"audio": fala, "transcricao": arquivo},
                         evidence=Evidence.SIMULATED, model="falso")  # fmt: skip


class TranscritorFalso:
    id = "transcritor-falso"

    def run(self, ctx: RunContext) -> RunResult:
        out = ctx.workdir / "transcricao.json"
        dados = {"idioma": "pt", "duracao": 6.0, "texto": "olha isso. compre agora.",
                 "segmentos": [{"inicio": 0.0, "fim": 2.0, "texto": "olha isso.", "palavras": []},
                               {"inicio": 3.0, "fim": 5.0, "texto": "compre agora.",
                                "palavras": []}]}  # fmt: skip
        out.write_text(json.dumps(dados), encoding="utf-8")
        return RunResult(outputs={"transcricao": out}, evidence=Evidence.DETERMINISTIC)


for _p in (RoteiristaFalso(), DesenhistaFalso(), VozFalsa(), TranscritorFalso()):
    register(_p)

_EXTRAS = (
    Entry("roteirista-falso", Cap.SCRIPT, "roteirista-falso", "bancada"),
    Entry("desenhista-falso", Cap.IMAGE_GENERATE, "desenhista-falso", "bancada"),
    Entry("voz-falsa", Cap.SPEECH, "voz-falsa", "bancada"),
    Entry("transcritor-falso", Cap.TRANSCRIBE, "transcritor-falso", "bancada"),
)
FALSOS = {Cap.SCRIPT: "roteirista-falso", Cap.IMAGE_GENERATE: "desenhista-falso",
          Cap.SPEECH: "voz-falsa"}  # fmt: skip


@pytest.fixture(autouse=True)
def catalogo_com_falsos(monkeypatch: pytest.MonkeyPatch):
    original = catalog.load
    monkeypatch.setattr(catalog, "load", lambda path=catalog.CATALOG_PATH: original(path) + _EXTRAS)
    RoteiristaFalso.devolver = None
    RoteiristaFalso.chamadas = []
    DesenhistaFalso.pedidos = []
    VozFalsa.embaralhar = False
    VozFalsa.textos = []


# ------------------------------------------------------------------ ajudantes


def _projeto() -> str:
    with session_scope() as session:
        from fabrica.db import new_id

        return services.create_project(session, f"Criar {new_id('p')}").id


def _personagem_png(tmp_path: Path) -> Path:
    path = tmp_path / "personagem.png"
    ffmpeg._ffmpeg("-f", "lavfi", "-i", "color=c=0xaa6633:s=64x96:d=1", "-frames:v", "1",
                   str(path))  # fmt: skip
    return path


def _criar(overrides: dict | None = None, *, source_id: str | None = None,
           project_id: str | None = None, **params) -> str:  # fmt: skip
    project_id = project_id or _projeto()
    with session_scope() as session:
        return engine.create_job(
            session, project_id=project_id, source_id=source_id, recipe_id="criar",
            params=params, provider_overrides=FALSOS if overrides is None else overrides,
        ).id  # fmt: skip


def _tarefas(session, job_id: str) -> dict:
    return {t.key: t for t in session.get(Job, job_id).tasks}


def _caminho(session, artifact_id: str) -> Path:
    return artifacts.local_path(session.get(Artifact, artifact_id))


def _quadro_cinza(video: Path, t: float, largura: int, altura: int):
    import numpy as np

    cru = subprocess.run(
        [get_settings().tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", str(video),
         "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    return np.frombuffer(cru, dtype=np.uint8).reshape(altura, largura).astype(float)


def _diferenca(a, b) -> float:
    return float(abs(a - b).mean())


def _nivel_db(video: Path, freq: int) -> float:
    saida = ffmpeg._ffmpeg(
        "-i", str(video), "-vn", "-af",
        f"bandpass=f={freq}:width_type=q:w=8,volumedetect", "-f", "null", "-",
    ).stderr  # fmt: skip
    return float(re.findall(r"mean_volume: (-?[\d.]+) dB", saida)[-1])


# ------------------------------------------------------------------ plano


def test_plano_do_zero_tem_uma_imagem_por_cena_e_portoes():
    job_id = _criar(tema="3 dicas para gravar", cenas=5, publico="iniciantes",
                    referencia_artifact="art_x")  # fmt: skip
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        assert list(tarefas) == [
            "roteiro/escrever", *[f"cena{n}/imagem" for n in range(1, 6)], "voz/falar",
            "final/montar-cenas", "final/legendar", "final/som",
        ]  # fmt: skip
        escrever = tarefas["roteiro/escrever"]
        assert escrever.gate and escrever.params["cenas"] == 5
        assert escrever.params["oferta"] == "3 dicas para gravar"
        assert escrever.params["duracao_alvo_s"] == 20 and escrever.params["personagem_fixo"]
        assert escrever.provider_override == "roteirista-falso"
        roteiro = {"task": "roteiro/escrever", "output": "roteiro"}
        for n in range(1, 6):
            imagem = tarefas[f"cena{n}/imagem"]
            assert imagem.gate and imagem.params["cena"] == n
            assert imagem.inputs == {"roteiro": roteiro, "personagem": [{"artifact": "art_x"}]}
        assert tarefas["voz/falar"].inputs == {"transcricao": roteiro}
        montar = tarefas["final/montar-cenas"]
        assert montar.capability == Cap.COMPOSE_STILLS
        assert [r["task"] for r in montar.inputs["imagens"]] == [
            f"cena{n}/imagem" for n in range(1, 6)
        ]
        voz_ref = {"task": "voz/falar", "output": "transcricao"}
        assert tarefas["final/legendar"].inputs["transcricao"] == voz_ref
        assert "final/cameras" not in tarefas and "final/transcrever" not in tarefas


def test_plano_sem_portoes_sem_personagem_e_limites():
    job_id = _criar(tema="x", aprovar_roteiro=False, aprovar_imagens=False, legendas=False,
                    som=False)  # fmt: skip
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        assert not any(t.gate for t in tarefas.values())
        assert tarefas["cena1/imagem"].inputs == {
            "roteiro": {"task": "roteiro/escrever", "output": "roteiro"}
        }
        assert len([k for k in tarefas if k.endswith("/imagem")]) == 4  # padrão
        assert list(tarefas)[-1] == "final/montar-cenas"
    # SPEC-016: vídeo longo aceita até 60 cenas (antes: 8).
    for errado, msg in (({"cenas": 1}, "entre 2 e 60"), ({"cenas": 61}, "entre 2 e 60"),
                        ({}, "tema")):  # fmt: skip
        params = {"tema": "x"} | errado if errado else {}
        with pytest.raises(ValueError, match=msg):
            _criar(**params)
    with pytest.raises(ValueError, match="não foi resolvido"):
        _criar(tema="x", personagem_id="chr_1")


def test_com_fonte_transcreve_e_modela_o_roteiro(clipe_sintetico, tmp_path):
    project_id = _projeto()
    # O vídeo de terceiros é OUTRO arquivo: o mesmo conteúdo importado como "referência"
    # contamina todas as cópias (procedência: qualquer origem "referência" vale).
    alheio = ffmpeg.synth_test_clip(tmp_path / "alheio.mp4", seconds=4.0, cuts=1)
    with session_scope() as session:
        project = services.get_project(session, project_id)
        propria = services.import_source(session, project, clipe_sintetico, rights=Rights.OWN).id
        terceiro = services.import_source(session, project, alheio, rights=Rights.REFERENCE).id
    overrides = FALSOS | {Cap.TRANSCRIBE: "transcritor-falso"}
    job_id = _criar(overrides, source_id=propria, project_id=project_id, tema="curso novo",
                    cenas=2, aprovar_roteiro=False, aprovar_imagens=False, legendas=False,
                    som=False, **PEQUENO)  # fmt: skip
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        assert list(tarefas)[:2] == ["roteiro/transcrever", "roteiro/escrever"]
        assert tarefas["roteiro/escrever"].inputs == {
            "transcricao": {"task": "roteiro/transcrever", "output": "transcricao"}
        }
    assert engine.run_job(job_id) == Status.DONE
    assert RoteiristaFalso.chamadas[0]["transcricao"]["texto"] == "olha isso. compre agora."
    # Fonte de terceiros: o motor não deixa o texto sair da máquina (não contornamos).
    job_id = _criar(overrides, source_id=terceiro, project_id=project_id, tema="curso", cenas=2)
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        erro = _tarefas(session, job_id)["roteiro/escrever"].last_attempt.error
    assert "referência" in erro


# ------------------------------------------------------------------ ponta a ponta


def test_ponta_a_ponta_tempos_da_fala_movimento_e_legenda(tmp_path):
    project_id = _projeto()
    with session_scope() as session:
        personagem = artifacts.put_file(session, _personagem_png(tmp_path)).id
    job_id = _criar(project_id=project_id, tema="3 dicas", cenas=3, referencia_artifact=personagem,
                    aprovar_roteiro=False, aprovar_imagens=False, som=False,
                    estilo_visual="cinematic photo", **PEQUENO)  # fmt: skip
    assert engine.run_job(job_id) == Status.DONE

    # cada imagem recebeu a descrição da SUA cena, o estilo e a referência do personagem
    assert sorted(p["cena"] for p in DesenhistaFalso.pedidos) == [1, 2, 3]
    for pedido in DesenhistaFalso.pedidos:
        n = pedido["cena"]
        assert f"cena numero {n}:" in pedido["prompt"]
        assert all(f"cena numero {m}:" not in pedido["prompt"] for m in (1, 2, 3) if m != n)
        assert "cinematic photo" in pedido["prompt"]
        assert "exactly the one shown in Image 1" in pedido["prompt"]
        assert len(pedido["personagem"]) == 1
    # a voz leu o texto inteiro do roteiro numa chamada só
    assert VozFalsa.textos == [" ".join(FALAS[:3])]

    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        montar = tarefas["final/montar-cenas"].last_good_attempt
        assert montar.evidence == Evidence.DETERMINISTIC
        assert "não é vídeo com movimento gerado por IA" in montar.cost_basis["o_que_e"]
        assert montar.cost_basis["tempos_das_cenas"] == "pela fala"
        transcricao = json.loads(_caminho(
            session, tarefas["voz/falar"].last_good_attempt.outputs["transcricao"]
        ).read_text(encoding="utf-8"))  # fmt: skip
        legendar = tarefas["final/legendar"].last_good_attempt
        assert legendar.cost_basis["blocos"] >= 3
        resumo = engine.summarize(session, job_id)
        assert resumo.delivered == "final/legendar"
        montado = _caminho(session, montar.outputs["video"])
        final = _caminho(session, resumo.outputs["final/legendar"])

    # duração de cada cena segue os tempos da fala: troca no meio da pausa entre as falas
    palavras = [p for s in transcricao["segmentos"] for p in s["palavras"]]
    contagem = [len(f.split()) for f in FALAS[:3]]
    fins = [palavras[sum(contagem[: i + 1]) - 1]["fim"] for i in range(3)]
    inicios = [palavras[sum(contagem[:i])]["inicio"] for i in range(3)]
    relatorio = montar.cost_basis["cenas"]
    assert relatorio[0]["inicio"] == 0
    for i in (1, 2):
        assert relatorio[i]["inicio"] == pytest.approx((fins[i - 1] + inicios[i]) / 2, abs=0.01)
    total = transcricao["duracao"] + cenas.FOLGA_FINAL_S
    assert relatorio[-1]["fim"] == pytest.approx(total, abs=0.01)
    assert len({r["movimento"] for r in relatorio}) == 3  # movimentos variados

    info = ffmpeg.probe(final)
    assert (info.width, info.height, info.fps) == (216, 384, 15)
    assert info.duration == pytest.approx(total, abs=0.1)
    assert _nivel_db(final, 1000) > _nivel_db(final, 300) + 15  # o áudio é a narração

    # cenas diferentes têm quadros diferentes; dentro da cena há movimento
    meios = [(r["inicio"] + r["fim"]) / 2 for r in relatorio]
    quadros = [_quadro_cinza(montado, t, 216, 384) for t in meios]
    assert _diferenca(quadros[0], quadros[1]) > 5 and _diferenca(quadros[1], quadros[2]) > 5
    r = relatorio[0]
    comeco = _quadro_cinza(montado, r["inicio"] + 0.1, 216, 384)
    fim = _quadro_cinza(montado, r["fim"] - 0.3, 216, 384)
    assert _diferenca(comeco, fim) > 1.0


def test_tempos_proporcionais_quando_a_fala_nao_bate(tmp_path):
    falas = ["um dois", "tres quatro cinco seis"]
    pela_fala = cenas.tempos_das_cenas(
        falas,
        {"segmentos": [{"palavras": [
            {"inicio": 0.0, "fim": 0.4, "palavra": "Um"}, {"inicio": 0.5, "fim": 0.9,
                                                          "palavra": "dois."},
            {"inicio": 2.0, "fim": 2.4, "palavra": "três"}, {"inicio": 2.5, "fim": 2.9,
                                                            "palavra": "quatro"},
            {"inicio": 3.0, "fim": 3.4, "palavra": "cinco"}, {"inicio": 3.5, "fim": 3.9,
                                                             "palavra": "seis"}]}]},
        4.0,
    )  # fmt: skip
    assert pela_fala["caminho"] == "pela fala"  # "três" ≠ "tres", mas 5 de 6 batem
    assert pela_fala["falas"] == [(0.0, 0.9), (2.5, 3.9)]
    assert cenas.bordas_das_cenas(pela_fala["falas"], 4.2) == [0.0, 1.7, 4.2]
    errada = cenas.tempos_das_cenas(falas, {"segmentos": [{"palavras": [
        {"inicio": 0.0, "fim": 3.0, "palavra": "nada"}]}]}, 3.0)  # fmt: skip
    assert errada["caminho"] == "proporcional" and "%" in errada["motivo"]
    (a0, a1), (b0, b1) = errada["falas"]
    assert (a1 - a0) / (b1 - b0) == pytest.approx(len(falas[0]) / len(falas[1]), abs=0.01)
    sem_tempo = cenas.tempos_das_cenas(falas, None, 6.0)
    assert sem_tempo["caminho"] == "proporcional" and sem_tempo["falas"][-1][1] == 6.0

    # pela etapa de montagem: voz que não bate com o roteiro cai no proporcional e registra
    VozFalsa.embaralhar = True
    roteiro = tmp_path / "roteiro.json"
    roteiro.write_text(json.dumps(_roteiro(2)), encoding="utf-8")
    voz_dir = tmp_path / "voz"
    voz_dir.mkdir()
    voz = VozFalsa().run(RunContext(Cap.SPEECH, {}, {"transcricao": roteiro}, voz_dir))
    imagens = []
    for i in (1, 2):
        img = tmp_path / f"i{i}.png"
        ffmpeg._ffmpeg("-f", "lavfi", "-i", "testsrc2=size=216x384:rate=1", "-frames:v", "1",
                       str(img))  # fmt: skip
        imagens.append(img)
    work = tmp_path / "montar"
    work.mkdir()
    ctx = RunContext(
        Cap.COMPOSE_STILLS, PEQUENO | {"transicao": "corte", "textos_de_tela": False},
        {"imagens": imagens, "audio": voz.outputs["audio"],
         "transcricao": voz.outputs["transcricao"], "roteiro": roteiro}, work,
    )  # fmt: skip
    base = FfmpegLocal().run(ctx).cost_basis
    assert base["tempos_das_cenas"] == "proporcional" and base["transicao"] == "corte"


def test_portoes_de_roteiro_e_de_imagens_param_e_continuam():
    job_id = _criar(tema="x", cenas=2, legendas=False, som=False, textos_de_tela=False,
                    **PEQUENO)  # fmt: skip
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        assert tarefas["roteiro/escrever"].status == Status.DONE
        assert all(tarefas[k].status == Status.PENDING for k in tarefas if k != "roteiro/escrever")
        # o roteiro é de leitura obrigatória: "aprovar todos" não o aprova
        assert engine.approve_task(session, job_id) == []
        assert engine.approve_task(session, job_id, "roteiro/escrever") == ["roteiro/escrever"]
    assert DesenhistaFalso.pedidos == []  # nada gasto com imagem antes de aprovar o roteiro
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        assert tarefas["final/montar-cenas"].status == Status.PENDING
        # a voz (paga) espera a aprovação das imagens
        assert tarefas["voz/falar"].status == Status.PENDING
        esperando = [t.key for t in engine.waiting_approval(session.get(Job, job_id))]
        assert esperando == ["cena1/imagem", "cena2/imagem"]
        assert engine.approve_task(session, job_id) == ["cena1/imagem", "cena2/imagem"]
    assert engine.run_job(job_id) == Status.DONE


def test_sem_escolher_provedor_da_erro_claro():
    job_id = _criar({}, tema="x", aprovar_roteiro=False)
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        erro = _tarefas(session, job_id)["roteiro/escrever"].last_attempt.error
    assert "openai-roteiro" in erro and "claude-roteiro" in erro and "escolha" in erro
    with session_scope() as session:
        slug = services.create_project(session, "Linha").slug
    saida = CliRunner().invoke(
        cli.app, ["criar", "--projeto", slug, "--tema", "x", "--roteiro-por", "openai-roteiro"]
    )
    assert saida.exit_code == 1
    texto = " ".join(saida.output.split())  # o terminal pode quebrar a linha
    assert "--imagem-por (opções:" in texto and "openai-imagem" in texto
    assert "--voz-por (opções:" in texto and "elevenlabs-voz" in texto
    assert "--roteiro-por (opções:" not in texto
    with session_scope() as session:
        assert session.query(Job).count() == 1  # a linha de comando não criou trabalho


def test_roteiro_com_numero_errado_de_cenas_da_erro_claro():
    RoteiristaFalso.devolver = 2
    job_id = _criar(tema="x", cenas=3, aprovar_roteiro=False, aprovar_imagens=False, **PEQUENO)
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        assert tarefas["cena1/imagem"].status == Status.DONE
        erro = tarefas["cena3/imagem"].last_attempt.error
    assert "não tem a cena 3" in erro and "refaça o roteiro" in erro
    # o roteirista de verdade valida o número e pede de novo (depois, erro claro)
    validar = validar_roteiro("", 3)
    with pytest.raises(ValueError, match="exatamente 3 cenas"):
        validar(_roteiro(2))
    assert len(validar(_roteiro(3))["cenas"]) == 3
    # e a montagem confere roteiro × imagens
    with pytest.raises(ValueError, match="tem 2 cenas"):
        cenas.cenas_do_roteiro(_roteiro(2), 3)


# ------------------------------------------------------------------ provedores reais, sem rede


def test_roteirista_de_verdade_recebe_o_numero_de_cenas(tmp_path):
    ctx = RunContext(Cap.SCRIPT, {"oferta": "dicas", "cenas": 3, "personagem_fixo": True,
                                  "estilo_visual": "foto"}, {}, tmp_path)  # fmt: skip
    for pid in ("openai-roteiro", "claude-roteiro"):
        corpo = get_provider(pid)._pedido(ctx)["corpo"]
        assert corpo["numero_de_cenas"] == 3 and "exatamente 3 cenas" in corpo["regra_das_cenas"]
        assert "não o rosto" in corpo["personagem"] and corpo["estilo_visual"] == "foto"
    sem = get_provider("openai-roteiro")._pedido(RunContext(Cap.SCRIPT, {"oferta": "x"}, {},
                                                            tmp_path))["corpo"]  # fmt: skip
    assert "numero_de_cenas" not in sem and "personagem" not in sem
    with pytest.raises(NotCharged, match="entre 1 e 12"):
        get_provider("openai-roteiro")._pedido(
            RunContext(Cap.SCRIPT, {"oferta": "x", "cenas": 40}, {}, tmp_path)
        )


def test_openai_imagem_pega_a_cena_do_roteiro_e_a_referencia(tmp_path):
    roteiro = tmp_path / "roteiro.json"
    roteiro.write_text(json.dumps(_roteiro(3)), encoding="utf-8")
    personagem = _personagem_png(tmp_path)
    work = tmp_path / "w"
    work.mkdir()
    provedor = get_provider("openai-imagem")
    ctx = RunContext(Cap.IMAGE_GENERATE, {"cena": 2},
                     {"roteiro": roteiro, "personagem": [personagem]}, work)  # fmt: skip
    envio = provedor.pedido(ctx)
    prompt = envio["campos"]["prompt"]
    assert "cena numero 2:" in prompt and "cena numero 1:" not in prompt
    assert "photorealistic smartphone photo" in prompt and "no text" in prompt
    assert "exactly the one shown in Image 1" in prompt
    assert len(envio["arquivos"]) == 1 and envio["campos"]["size"] == "864x1536"
    assert provedor.estimate_cost(ctx)[1]["imagens_de_entrada"] == 1  # o roteiro não conta
    for params, msg in (({"cena": 7}, "não tem a cena 7"), ({}, "qual cena")):
        with pytest.raises(NotCharged, match=msg):
            provedor.pedido(RunContext(Cap.IMAGE_GENERATE, params, {"roteiro": roteiro}, work))
    # sem roteiro, tudo como antes: vale o prompt
    simples = RunContext(Cap.IMAGE_GENERATE, {"prompt": "um gato"}, {}, work)
    assert provedor.pedido(simples)["campos"]["prompt"].startswith("um gato")

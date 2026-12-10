"""SPEC-004 · Ficha de personagem: bíblia, trabalho sem fonte, laço conferir-e-refazer,
receitas rostos/ficha com simulado, regra do mestre e escolha da referência por enquadramento.

Nada aqui usa rede, chave ou modelo baixado: o conferente é falso ou simulado.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from fabrica import artifacts, catalog, db, engine, ficha, personagens, recipes, services
from fabrica.catalog import Entry
from fabrica.db import Evidence, Job, Rights, Shot, Status, session_scope
from fabrica.media import ffmpeg
from fabrica.providers import register
from fabrica.providers.base import Cap, RunContext, RunResult, note_offset

BIBLIA = {
    "aparencia": "mulher de 30 anos, cabelo castanho ondulado na altura do ombro, olhos verdes",
    "idade_aparente": 30,
    "nunca_muda": ["olhos verdes", "pinta acima do lábio"],
    "pode_mudar": ["cabelo preso ou solto"],
}
DECLARACOES = {
    "nao_e_pessoa_real": {"declarado": True, "data": "2026-12-09"},
    "busca_reversa": {"feita": True, "data": "2026-12-09"},
}
SIMULADOS = {"gerador": "simulado-rosto", "identidade": "simulado-identidade"}


# ------------------------------------------------------------------ provedores falsos (só teste)


class ConferenteFalso:
    """Reprova ou aprova conforme a fila de respostas; depois da fila, repete a última."""

    id = "conferente-falso"
    respostas: list[bool | None] = []
    chamadas = 0

    def run(self, ctx: RunContext) -> RunResult:
        fila = type(self).respostas
        resposta = fila[min(type(self).chamadas, len(fila) - 1)]
        type(self).chamadas += 1
        if resposta is None:  # rosto não medido
            veredito = {"aprovado": False, "nota": None, "limiar": 0.5, "medido": False,
                        "motivo": "não medido (rosto pequeno)"}  # fmt: skip
        else:
            nota = 0.9 if resposta else round(0.1 + 0.01 * type(self).chamadas, 3)
            veredito = {"aprovado": resposta, "nota": nota, "limiar": 0.5,
                        "motivo": "ok" if resposta else "reprovada pelo conferente"}  # fmt: skip
        return RunResult(outputs={}, evidence=Evidence.SIMULATED, model="falso", veredito=veredito)


class ConferenteMudo:
    id = "conferente-mudo"

    def run(self, ctx: RunContext) -> RunResult:
        return RunResult(outputs={}, evidence=Evidence.SIMULATED)


class Espiao:
    """Etapa depois da conferência: guarda qual arquivo recebeu."""

    id = "espiao"
    recebidos: list[Path] = []

    def run(self, ctx: RunContext) -> RunResult:
        type(self).recebidos.append(ctx.one("quadro"))
        out = ctx.workdir / "copia.png"
        ffmpeg.filter_image(ctx.one("quadro"), out, "negate")
        return RunResult(outputs={"imagem": out}, evidence=Evidence.SIMULATED)


class GeradorDeVerdadeFalso:
    """Faz de conta que é um modelo de IA (rótulo generativo). Só para testar a regra do D8."""

    id = "gerador-generativo-falso"

    def run(self, ctx: RunContext) -> RunResult:
        out = ctx.workdir / "rosto.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg._ffmpeg("-f", "lavfi", "-i", "color=c=0x336699:s=64x64:d=1",
                       "-frames:v", "1", str(out))  # fmt: skip
        return RunResult(outputs={"imagem": out}, evidence=Evidence.GENERATIVE, model="falso",
                         cost_basis={"semente": 1})  # fmt: skip


for _p in (ConferenteFalso(), ConferenteMudo(), Espiao(), GeradorDeVerdadeFalso()):
    register(_p)

_EXTRAS = (
    Entry("conferente-falso", Cap.FACE_SIMILARITY, "conferente-falso", "bancada"),
    Entry("conferente-mudo", Cap.FACE_SIMILARITY, "conferente-mudo", "bancada"),
    Entry("espiao", Cap.KEYFRAME, "espiao", "bancada"),
    Entry("gerador-generativo-falso", Cap.IMAGE_GENERATE, "gerador-generativo-falso", "bancada"),
    Entry("arquivo-rosto", Cap.IMAGE_GENERATE, "arquivo", "bancada"),
)


@pytest.fixture(autouse=True)
def catalogo_com_falsos(monkeypatch: pytest.MonkeyPatch):
    original = catalog.load
    monkeypatch.setattr(catalog, "load", lambda path=catalog.CATALOG_PATH: original(path) + _EXTRAS)
    ConferenteFalso.respostas = [True]
    ConferenteFalso.chamadas = 0
    Espiao.recebidos = []


def _teste_conferencia(job, source, shots):
    return [
        recipes.TaskSpec(key="gerar", capability=Cap.IMAGE_GENERATE,
                         params={"prompt": "x", "semente": 100}),
        recipes.TaskSpec(key="conferir", capability=Cap.FACE_SIMILARITY,
                         inputs={"imagem": recipes.ref("gerar", "imagem")},
                         depends_on=["gerar"], confere="gerar", max_tentativas=3),
        recipes.TaskSpec(key="usar", capability=Cap.KEYFRAME,
                         inputs={"quadro": recipes.ref("gerar", "imagem")},
                         depends_on=["gerar", "conferir"]),
    ]  # fmt: skip


recipes.register(
    recipes.Recipe("teste-conferencia", "teste", "teste", _teste_conferencia,
                   precisa_de_fonte=False)  # fmt: skip
)


def _projeto(nome: str = "Ficha") -> str:
    with session_scope() as session:
        return services.create_project(session, nome).id


def _job_conferencia(conferente: str = "conferente-falso") -> str:
    project_id = _projeto()
    with session_scope() as session:
        return engine.create_job(
            session,
            project_id=project_id,
            source_id=None,
            recipe_id="teste-conferencia",
            provider_overrides={Cap.IMAGE_GENERATE: "simulado-rosto",
                                Cap.FACE_SIMILARITY: conferente, Cap.KEYFRAME: "espiao"},
        ).id  # fmt: skip


def _tarefas(job_id: str) -> dict[str, dict]:
    with session_scope() as session:
        job = session.get(Job, job_id)
        return {
            t.key: {
                "estado": t.status,
                "portao": t.gate,
                "aprovada": t.approved,
                "nota": t.note,
                "tentativas": [
                    {"numero": a.number, "estado": a.status, "veredito": a.veredito,
                     "semente": a.cost_basis.get("semente"), "saida": a.outputs.get("imagem")}
                    for a in t.attempts
                ],  # fmt: skip
            }
            for t in job.tasks
        }


# ------------------------------------------------------------------ D10 · bíblia


def test_biblia_recusa_menor_de_21_e_titulo_regulamentado():
    assert ficha.validar_biblia(BIBLIA) == []
    erros = ficha.validar_biblia(BIBLIA | {"idade_aparente": 19})
    assert any("21 ou mais" in e for e in erros)
    for titulo in ("Dra. Ana, dermatologista", "nutricionista CRN 1234", "advogada OAB/SP"):
        erros = ficha.validar_biblia(BIBLIA | {"profissao_declarada": titulo})
        assert any("regulamentada" in e for e in erros), titulo
    assert ficha.validar_biblia(BIBLIA | {"profissao_declarada": "confeiteira"}) == []
    faltando = ficha.validar_biblia({})
    assert len(faltando) == 3  # aparência, idade, traços que nunca mudam
    # para aprovar a ficha, as duas declarações com data são obrigatórias
    para_aprovar = ficha.validar_biblia(BIBLIA, para_aprovar=True)
    assert any("pessoa real" in e for e in para_aprovar)
    assert any("busca reversa" in e for e in para_aprovar)
    assert ficha.validar_biblia(BIBLIA | DECLARACOES, para_aprovar=True) == []
    sem_data = DECLARACOES | {"busca_reversa": {"feita": True}}
    assert ficha.validar_biblia(BIBLIA | sem_data, para_aprovar=True)


def test_papeis_lista_fechada():
    for papel in ("mestre", "perfil", "corpo_inteiro", "expressao:sorriso", "roupa:assinatura"):
        assert ficha.papel_valido(papel)
    for papel in ("frente", "extra", "expressao:", "roupa:../x", "tres_quartos"):
        assert not ficha.papel_valido(papel)
    assert len(ficha.FICHA_MINIMA) + 1 == 6 and len(ficha.FICHA_PADRAO) + 1 == 20


# ------------------------------------------------------------------ trabalho sem fonte + semente


def test_trabalho_sem_fonte_e_semente_muda_por_tentativa():
    project_id = _projeto()
    with session_scope() as session:
        job_id = engine.create_job(
            session, project_id=project_id, source_id=None, recipe_id="rostos",
            params={"aparencia": "homem de 40 anos", "quantidade": 3, "semente": 10},
            provider_overrides={Cap.IMAGE_GENERATE: "simulado"},
        ).id  # fmt: skip
        # receita que precisa de fonte continua recusando trabalho sem fonte
        with pytest.raises(engine.EngineError, match="precisa de um vídeo"):
            engine.create_job(session, project_id=project_id, source_id=None, recipe_id="modelar")
    assert engine.run_job(job_id) == Status.DONE
    tarefas = _tarefas(job_id)
    assert list(tarefas) == ["rosto01", "rosto02", "rosto03"]
    assert [t["tentativas"][0]["semente"] for t in tarefas.values()] == [10, 1010, 2010]
    with session_scope() as session:
        assert session.get(Job, job_id).source_id is None
        engine.redo_task(session, job_id, "rosto02", note="mais sorriso")
    engine.run_job(job_id)
    segunda = _tarefas(job_id)["rosto02"]["tentativas"][1]
    # base + (tentativa − 1) + deslocamento do pedido de correção
    assert segunda["semente"] == 1010 + 1 + note_offset("mais sorriso")


# ------------------------------------------------------------------ D4 · conferir e refazer


def test_reprova_duas_vezes_e_aprova_na_terceira():
    ConferenteFalso.respostas = [False, False, True]
    job_id = _job_conferencia()
    assert engine.run_job(job_id) == Status.DONE
    t = _tarefas(job_id)
    gerar = t["gerar"]["tentativas"]
    assert len(gerar) == 3 and len({g["semente"] for g in gerar}) == 3
    assert [g["semente"] for g in gerar] == [100, 101, 102]
    assert [g["veredito"]["aprovado"] for g in gerar] == [False, False, True]
    assert len(t["conferir"]["tentativas"]) == 3
    assert t["conferir"]["portao"] is False
    # a etapa depois da conferência só rodou uma vez, com a imagem aprovada
    assert len(t["usar"]["tentativas"]) == 1
    with session_scope() as session:
        aprovada = session.get(db.Artifact, gerar[2]["saida"])
        assert Espiao.recebidos == [artifacts.local_path(aprovada)]


def test_reprova_sempre_para_no_portao_da_conferencia_e_aprovar_a_melhor():
    ConferenteFalso.respostas = [False]
    job_id = _job_conferencia()
    assert engine.run_job(job_id) == Status.WAITING  # sem laço infinito
    t = _tarefas(job_id)
    assert len(t["gerar"]["tentativas"]) == 3
    assert t["gerar"]["portao"] is False  # o portão liga na CONFERÊNCIA, não na conferida
    assert (t["conferir"]["estado"], t["conferir"]["portao"], t["conferir"]["aprovada"]) == (
        Status.DONE, True, False,
    )  # fmt: skip
    assert t["usar"]["tentativas"] == []  # nada depois da conferência rodou
    for tentativa in t["gerar"]["tentativas"]:
        v = tentativa["veredito"]
        assert v["aprovado"] is False and v["nota"] is not None
        assert v["motivo"] == "reprovada pelo conferente"
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert [x.key for x in engine.waiting_approval(job)] == ["conferir"]
        assert job.status == Status.WAITING
        resultado = engine.approve_best(session, job_id, "conferir", attempt_number=1)
    assert resultado == {"conferencia": "conferir", "etapa": "gerar", "tentativa": 1}
    assert engine.run_job(job_id) == Status.DONE
    primeira = _tarefas(job_id)["gerar"]["tentativas"][0]["saida"]
    with session_scope() as session:
        # a etapa seguinte recebeu o arquivo da 1ª tentativa, não o da última
        assert Espiao.recebidos == [artifacts.local_path(session.get(db.Artifact, primeira))]
        gerar = next(x for x in session.get(Job, job_id).tasks if x.key == "gerar")
        assert gerar.last_good_attempt.number == 1
        resumo = engine.summarize(session, job_id)
        assert resumo.status == Status.DONE


def test_aprovar_sem_dizer_qual_escolhe_a_de_maior_nota():
    ConferenteFalso.respostas = [False]
    job_id = _job_conferencia()
    engine.run_job(job_id)
    with session_scope() as session:
        # "aprovar todos" nunca aprova conferência reprovada (revisão: achado 4)
        assert engine.approve_task(session, job_id) == []
        # pela chave (ação explícita naquela etapa): vale a de maior nota
        assert engine.approve_task(session, job_id, "conferir") == ["conferir"]
        gerar = next(x for x in session.get(Job, job_id).tasks if x.key == "gerar")
        # notas falsas: 0.11, 0.12, 0.13 → a 3ª é a melhor
        assert gerar.last_good_attempt.number == 3


def test_pedido_de_correcao_zera_o_contador_e_desliga_o_portao():
    ConferenteFalso.respostas = [False]
    job_id = _job_conferencia()
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        afetadas = engine.redo_task(session, job_id, "gerar", note="olhos mais verdes")
        assert afetadas == ["gerar", "conferir", "usar"]
        conferir = next(x for x in session.get(Job, job_id).tasks if x.key == "conferir")
        assert conferir.gate is False
    assert engine.run_job(job_id) == Status.WAITING
    t = _tarefas(job_id)
    assert len(t["gerar"]["tentativas"]) == 6  # mais 3 tentativas automáticas
    assert t["gerar"]["nota"] == "olhos mais verdes"  # a refação automática preserva o pedido
    sementes = [g["semente"] for g in t["gerar"]["tentativas"]]
    deslocamento = note_offset("olhos mais verdes")
    assert sementes == [100, 101, 102] + [100 + n + deslocamento for n in (3, 4, 5)]


def test_correcao_e_depois_aprovacao_do_conferente_segue_sem_parar():
    ConferenteFalso.respostas = [False, False, False, True]
    job_id = _job_conferencia()
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        engine.redo_task(session, job_id, "gerar", note="refaça")
    assert engine.run_job(job_id) == Status.DONE


def test_desistir_deixa_a_etapa_e_o_trabalho_como_falhou():
    ConferenteFalso.respostas = [False]
    job_id = _job_conferencia()
    engine.run_job(job_id)
    with session_scope() as session:
        assert engine.give_up(session, job_id, "conferir") == "gerar"
        job = session.get(Job, job_id)
        assert job.status == Status.FAILED and "desistiu" in job.error
        estados = {x.key: x.status for x in job.tasks}
        assert estados["gerar"] == Status.FAILED
        assert engine._final_status(job) == Status.FAILED
    with session_scope() as session, pytest.raises(engine.EngineError, match="não é uma"):
        engine.give_up(session, job_id, "conferir")


def test_nao_medido_vai_direto_para_o_fundador():
    ConferenteFalso.respostas = [None]
    job_id = _job_conferencia()
    assert engine.run_job(job_id) == Status.WAITING
    t = _tarefas(job_id)
    assert len(t["gerar"]["tentativas"]) == 1  # refazer sozinho não resolve medir
    assert t["conferir"]["portao"] is True


def test_conferente_sem_veredito_falha_com_motivo():
    job_id = _job_conferencia("conferente-mudo")
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        conferir = next(x for x in session.get(Job, job_id).tasks if x.key == "conferir")
        assert "sem dar veredito" in conferir.last_attempt.error


def test_banco_antigo_ganha_as_colunas_novas(tmp_path: Path, monkeypatch):
    antigo = tmp_path / "antigo.db"
    with sqlite3.connect(antigo) as conn:
        conn.execute("CREATE TABLE tasks (id VARCHAR PRIMARY KEY, job_id VARCHAR, key VARCHAR)")
        conn.execute("CREATE TABLE attempts (id VARCHAR PRIMARY KEY, task_id VARCHAR)")
    monkeypatch.setenv("FABRICA_DATABASE_URL", f"sqlite:///{antigo.as_posix()}")
    from fabrica.config import get_settings

    get_settings.cache_clear()
    db.reset_engine()
    db.get_engine()
    with sqlite3.connect(antigo) as conn:
        tarefas = {r[1] for r in conn.execute("PRAGMA table_info(tasks)")}
        tentativas = {r[1] for r in conn.execute("PRAGMA table_info(attempts)")}
    assert {"confere", "max_tentativas", "rodadas_auto", "escolhida"} <= tarefas
    assert "veredito" in tentativas


# ------------------------------------------------------------------ rostos → mestre → ficha


def _personagem(project_id: str, biblia: dict | None = None) -> str:
    with session_scope() as session:
        project = services.get_project(session, project_id)
        character = services.create_character(session, project, "Lia")
        personagens.salvar_biblia(session, character, biblia or BIBLIA)
        return character.id


def test_rostos_mestre_e_ficha_minima_com_simulado():
    project_id = _projeto()
    character_id = _personagem(project_id)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        # sem mestre, a ficha não roda
        with pytest.raises(services.ServiceError, match="rosto-mestre"):
            personagens.criar_ficha(session, character, provedor=SIMULADOS["identidade"])
        rostos_id = personagens.criar_rostos(
            session, character, quantidade=2, provedor=SIMULADOS["gerador"]
        ).id
    assert engine.run_job(rostos_id) == Status.DONE  # D1: termina sem escolher nada

    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        # D8: simulado nunca vira mestre sem pedido explícito
        with pytest.raises(services.ServiceError, match="SIMULADO"):
            personagens.escolher_mestre(session, character, rostos_id, "rosto02")
        mestre = personagens.escolher_mestre(
            session, character, rostos_id, "rosto02", aceitar_simulado=True
        )
        assert mestre.meta["evidencia"] == Evidence.SIMULATED
        assert mestre.meta["nota_semelhanca"] is None and mestre.meta["data"]
        with pytest.raises(services.ServiceError, match="não muda"):
            personagens.escolher_mestre(session, character, rostos_id, "rosto01",
                                        aceitar_simulado=True)  # fmt: skip
        ficha_id = personagens.criar_ficha(
            session, character, provedor=SIMULADOS["identidade"],
            conferente="simulado-semelhanca", limiar=0.0,
        ).id  # fmt: skip
        job = session.get(Job, ficha_id)
        assert job.source_id is None
        conferencias = [t for t in job.tasks if t.confere]
        assert len(conferencias) == 5 and all(t.max_tentativas == 3 for t in conferencias)
    assert engine.run_job(ficha_id) == Status.DONE

    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        # D10: sem as declarações, a ficha não é aprovada
        with pytest.raises(services.ServiceError, match="pessoa real"):
            personagens.aprovar_ficha(session, character, ficha_id)
        personagens.salvar_biblia(session, character, BIBLIA | DECLARACOES)
        criadas = personagens.aprovar_ficha(session, character, ficha_id)
        assert sorted(a.role for a in criadas) == sorted(ficha.FICHA_MINIMA)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        assets = {a.role: a for a in character.assets}
        assert len(assets) == 6
        campos = ("tentativa", "modelo", "versao", "pedido", "semente", "data",
                  "nota_semelhanca", "estado")  # fmt: skip
        for role, asset in assets.items():
            faltam = [c for c in campos if c not in asset.meta]
            assert not faltam, f"{role} sem {faltam}"  # D2: proveniência completa
            if role != ficha.MESTRE:
                assert asset.meta["nota_semelhanca"] is not None
                assert asset.meta["estado"] == "aprovada"
                # mestre simulado → a ficha inteira é simulada
                assert asset.meta["evidencia"] == Evidence.SIMULATED
        assert set(personagens.ficha_do_personagem(character)) == {ficha.MESTRE,
                                                                   *ficha.FICHA_MINIMA}  # fmt: skip


def test_ficha_com_simulado_mostra_reprovacao_e_refacao():
    """Nota simulada vem do conteúdo da imagem: com limiar alto, reprova e refaz sozinha."""
    project_id = _projeto()
    character_id = _personagem(project_id)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        rostos_id = personagens.criar_rostos(session, character, quantidade=1,
                                             provedor="simulado").id  # fmt: skip
    engine.run_job(rostos_id)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        personagens.escolher_mestre(session, character, rostos_id, "rosto01",
                                    aceitar_simulado=True)  # fmt: skip
        ficha_id = personagens.criar_ficha(session, character, provedor="simulado",
                                           conferente="simulado", limiar=1.01,
                                           papeis=["perfil"]).id  # fmt: skip
    assert engine.run_job(ficha_id) == Status.WAITING
    t = _tarefas(ficha_id)
    assert len(t["perfil/gerar"]["tentativas"]) == 3
    assert t["perfil/conferir"]["portao"] is True


# ------------------------------------------------------------------ D8 · regra do mestre


def test_mestre_so_aceita_imagem_gerada_por_ia_sem_entrada(clipe_sintetico: Path, tmp_path):
    project_id = _projeto()
    character_id = _personagem(project_id)
    imagem = ffmpeg.frame_at(clipe_sintetico, tmp_path / "foto.png", t=1.0)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        with pytest.raises(services.ServiceError, match="rosto-mestre não aceita imagem enviada"):
            services.add_character_asset(session, character, "mestre", imagem)
        with pytest.raises(services.ServiceError, match="não é uma pessoa real"):
            services.add_character_asset(session, character, "perfil", imagem)
        with pytest.raises(services.ServiceError, match="não existe"):
            services.add_character_asset(session, character, "extra", imagem)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        personagens.salvar_biblia(session, character, BIBLIA | DECLARACOES)
        enviada = services.add_character_asset(session, character, "perfil", imagem)
        assert enviada.meta["evidencia"] == Evidence.EXTERNAL

        # quadro-chave da modelar nunca vira mestre
        source = services.import_source(session, services.get_project(session, project_id),
                                        clipe_sintetico, rights=Rights.SYNTHETIC)  # fmt: skip
        ref = artifacts.put_file(session, imagem).id
        modelar = engine.create_job(
            session, project_id=project_id, source_id=source.id, recipe_id="modelar",
            params={"tomadas": [0], "referencia_artifact": ref},
        )  # fmt: skip
        with pytest.raises(services.ServiceError, match="trabalho 'rostos'"):
            personagens.escolher_mestre(session, character, modelar.id, "t000/quadro-chave")

        # arquivo entregue (externo) num trabalho rostos também é recusado
        rostos = personagens.criar_rostos(session, character, quantidade=1,
                                          provedor="arquivo-rosto")  # fmt: skip
        rostos.tasks[0].params = {**rostos.tasks[0].params, "arquivo": str(imagem)}
        rostos_id = rostos.id
    engine.run_job(rostos_id)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        with pytest.raises(services.ServiceError, match="'externo'"):
            personagens.escolher_mestre(session, character, rostos_id, "rosto01")
        gerado = personagens.criar_rostos(session, character, quantidade=1,
                                          provedor="gerador-generativo-falso").id  # fmt: skip
    engine.run_job(gerado)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        mestre = personagens.escolher_mestre(session, character, gerado, "rosto01")
        assert mestre.meta["evidencia"] == Evidence.GENERATIVE


# ------------------------------------------------------------------ D5 · enquadramento


def test_escolha_da_referencia_pelo_enquadramento():
    completa = {p: f"art_{p}" for p in (ficha.MESTRE, *ficha.FICHA_MINIMA)}
    casos = [
        ({"tipo": "close", "lado": "frente"}, ["mestre", "tres_quartos_esq"]),
        ({"tipo": "close", "lado": "esq"}, ["tres_quartos_esq", "perfil", "mestre"]),
        ({"tipo": "close", "lado": "dir"}, ["tres_quartos_dir", "perfil", "mestre"]),
        ({"tipo": "meio", "lado": "frente"}, ["meio_corpo", "mestre"]),
        ({"tipo": "corpo", "lado": "esq"}, ["corpo_inteiro", "mestre"]),
        ({"tipo": "sem_rosto", "lado": "frente"}, ["mestre"]),
    ]
    for medida, esperado in casos:
        assert ficha.escolher_referencias(completa, medida) == (esperado, ""), medida
    so_mestre = {ficha.MESTRE: "art_m"}
    papeis, motivo = ficha.escolher_referencias(so_mestre, {"tipo": "corpo"})
    assert papeis == ["mestre"] and "corpo_inteiro" in motivo
    papeis, motivo = ficha.escolher_referencias(so_mestre, None)
    assert papeis == ["mestre"] and "sem enquadramento" in motivo
    # limiares 💭 da SPEC: 35% / 12% / 30% de perfil
    assert ficha.classificar(0.40, 0.0, "esq") == ("close", "frente")
    assert ficha.classificar(0.40, 0.5, "esq") == ("close", "esq")
    assert ficha.classificar(0.20, 0.0, "esq") == ("meio", "frente")
    assert ficha.classificar(0.05, 0.0, "esq") == ("corpo", "frente")
    assert ficha.classificar(None, 0.0, "esq") == ("sem_rosto", "frente")


def test_receita_modelar_escolhe_por_tomada_sem_abrir_banco():
    """A receita é pura: recebe objetos simples (sem sessão) e lê o enquadramento gravado."""
    roles = {"mestre": "art_m", "tres_quartos_esq": "art_e", "perfil": "art_p",
             "meio_corpo": "art_meio"}  # fmt: skip
    medidas = [{"tipo": "close", "lado": "esq"}, {"tipo": "meio", "lado": "frente"},
               {"tipo": "corpo", "lado": "frente"}]  # fmt: skip
    shots = [SimpleNamespace(index=i, start=2.0 * i, end=2.0 * i + 2, id=f"sht_{i}",
                             meta={"enquadramento": m}) for i, m in enumerate(medidas)]  # fmt: skip
    job = SimpleNamespace(params={"ficha": roles, "aprovar_quadro": False})
    probe = {"width": 360, "height": 640, "fps": 30}
    source = SimpleNamespace(artifact_id="art_fonte", probe=probe)
    specs = {s.key: s for s in recipes.get_recipe("modelar").plan(job, source, shots)}
    chave0 = specs["t000/quadro-chave"]
    assert chave0.inputs["personagem"] == {"artifact": "art_e"}
    assert chave0.inputs["personagens"] == [{"artifact": a} for a in ("art_e", "art_p", "art_m")]
    assert chave0.params["referencias"] == ["tres_quartos_esq", "perfil", "mestre"]
    assert specs["t000/transformar"].inputs["personagem"] == {"artifact": "art_e"}
    assert specs["t001/quadro-chave"].inputs["personagem"] == {"artifact": "art_meio"}
    chave2 = specs["t002/quadro-chave"]
    assert chave2.inputs["personagem"] == {"artifact": "art_m"}
    assert "corpo_inteiro" in chave2.params["motivo_referencia"]  # caiu no mestre, com motivo


def test_importar_mede_enquadramento_e_fonte_antiga_e_medida_antes_do_trabalho(
    clipe_sintetico: Path, tmp_path: Path
):
    project_id = _projeto()
    with session_scope() as session:
        source = services.import_source(session, services.get_project(session, project_id),
                                        clipe_sintetico, rights=Rights.SYNTHETIC)  # fmt: skip
        for shot in source.shots:
            medida = shot.meta["enquadramento"]
            assert medida["medido_por"] == "opencv-haar-enquadramento"
            assert "opencv" in medida["versao"] and medida["segundos_total"] >= 0
            assert medida["tipo"] in ("close", "meio", "corpo", "sem_rosto")
        source_id = source.id
        # fonte antiga: sem o campo
        for shot in source.shots:
            shot.meta = {}
    imagem = ffmpeg.frame_at(clipe_sintetico, tmp_path / "frente.png", t=1.0)
    with session_scope() as session:
        project = services.get_project(session, project_id)
        character = services.create_character(session, project, "Pablo",
                                              images={"frente": imagem})  # fmt: skip
        source = session.get(db.Source, source_id)
        params = personagens.params_para_modelar(session, character, source)
        # personagem antigo: "frente" vale como mestre
        assert set(params["ficha"]) == {"mestre"}
    with session_scope() as session:
        shots = session.query(Shot).filter(Shot.source_id == source_id).all()
        assert all("enquadramento" in s.meta for s in shots)


def test_api_passa_a_ficha_para_a_receita(clipe_sintetico: Path, tmp_path: Path):
    from fastapi.testclient import TestClient

    from fabrica.api import app

    api = TestClient(app)
    api.post("/api/projetos", json={"nome": "Lia"})
    with clipe_sintetico.open("rb") as handle:
        fonte = api.post("/api/projetos/lia/fontes",
                         files={"arquivo": ("c.mp4", handle, "video/mp4")},
                         data={"direitos": "sintetico"}).json()  # fmt: skip
    assert "enquadramento" in fonte["tomadas"][0]
    imagem = ffmpeg.frame_at(clipe_sintetico, tmp_path / "p.png", t=1.0)
    with imagem.open("rb") as handle:
        pessoa = api.post("/api/projetos/lia/personagens", data={"nome": "Lia"},
                          files={"imagem": ("p.png", handle, "image/png")}).json()  # fmt: skip
    criado = api.post("/api/trabalhos", json={
        "fonte_id": fonte["id"], "personagem_id": pessoa["id"], "iniciar": False,
        "params": {"tomadas": [0]}, "provedores": {"image.keyframe": "simulado"},
    })  # fmt: skip
    assert criado.status_code == 201, criado.text
    params = criado.json()["params"]
    assert params["ficha"] == {"mestre": pessoa["imagens"][0]["artefato_id"]}
    assert "referencia_artifact" not in params

    # bíblia, rostos, mestre e ficha pela API
    assert api.put(f"/api/personagens/{pessoa['id']}/biblia",
                   json=BIBLIA | {"idade_aparente": 18}).status_code == 400  # fmt: skip
    assert api.put(f"/api/personagens/{pessoa['id']}/biblia", json=BIBLIA).status_code == 200
    rostos = api.post(f"/api/personagens/{pessoa['id']}/rostos",
                      json={"quantidade": 1, "provedor": "simulado", "iniciar": False})  # fmt: skip
    assert rostos.status_code == 201, rostos.text
    assert rostos.json()["receita"] == "rostos" and rostos.json()["fonte_id"] is None
    assert engine.run_job(rostos.json()["id"]) == Status.DONE
    recusado = api.post(f"/api/personagens/{pessoa['id']}/mestre",
                        json={"trabalho_id": rostos.json()["id"], "tarefa": "rosto01"})  # fmt: skip
    assert recusado.status_code == 400 and "SIMULADO" in recusado.json()["detail"]
    escolhido = api.post(f"/api/personagens/{pessoa['id']}/mestre",
                         json={"trabalho_id": rostos.json()["id"], "tarefa": "rosto01",
                               "aceitar_simulado": True})  # fmt: skip
    assert escolhido.status_code == 200, escolhido.text
    mestre = next(i for i in escolhido.json()["imagens"] if i["papel"] == "mestre")
    assert mestre["nota_semelhanca"] is None and mestre["evidencia"] == "simulado"
    feita = api.post(f"/api/personagens/{pessoa['id']}/ficha",
                     json={"provedor": "simulado", "conferente": "simulado", "limiar": 1.01,
                           "papeis": ["perfil"], "iniciar": False})  # fmt: skip
    assert feita.status_code == 201, feita.text
    job_id = feita.json()["id"]
    assert engine.run_job(job_id) == Status.WAITING
    job = api.get(f"/api/trabalhos/{job_id}").json()
    conferir = next(t for t in job["tarefas"] if t["chave"] == "perfil/conferir")
    assert conferir["reprovada_pelo_conferente"] is True
    gerar = next(t for t in job["tarefas"] if t["chave"] == "perfil/gerar")
    assert [a["veredito"]["aprovado"] for a in gerar["tentativas"]] == [False] * 3
    melhor = api.post(f"/api/trabalhos/{job_id}/aprovar-melhor",
                      json={"tarefa": "perfil/conferir", "tentativa": 2})  # fmt: skip
    assert melhor.status_code == 200, melhor.text
    gerar = next(t for t in melhor.json()["tarefas"] if t["chave"] == "perfil/gerar")
    assert gerar["escolhida"] == 2
    import time

    from fabrica.api import runner

    fim = time.monotonic() + 120
    while runner.is_active(job_id) and time.monotonic() < fim:
        time.sleep(0.3)
    assert api.get(f"/api/trabalhos/{job_id}").json()["estado"] == "concluido"


def test_api_da_tela_de_personagem_biblia_por_campo_trabalhos_e_custo(monkeypatch):
    """Rotas que a tela "Personagem" do painel usa: criar com bíblia (erro por campo, nada
    criado), trabalhos da personagem e custo antes de gerar rostos e ficha."""
    import json

    from fastapi.testclient import TestClient

    from fabrica.api import app
    from fabrica.config import get_settings

    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "2")
    get_settings.cache_clear()
    api = TestClient(app)
    api.post("/api/projetos", json={"nome": "Tela"})
    ruim = api.post("/api/projetos/tela/personagens", data={
        "nome": "Bia", "biblia": json.dumps(BIBLIA | {"idade_aparente": 19,
                                                     "profissao_declarada": "Dra. Bia"}),
    })  # fmt: skip
    assert ruim.status_code == 400
    campos = {e["loc"][-1] for e in ruim.json()["detail"]}
    assert campos == {"idade_aparente", "profissao_declarada"}
    assert api.get("/api/projetos/tela").json()["personagens_total"] == 0  # nada criado
    pessoa = api.post("/api/projetos/tela/personagens",
                      data={"nome": "Bia", "biblia": json.dumps(BIBLIA)}).json()  # fmt: skip
    assert pessoa["ficha"]["idade_aparente"] == 30 and pessoa["imagens"] == []
    sem_traco = api.put(f"/api/personagens/{pessoa['id']}/biblia", json=BIBLIA | {"nunca_muda": []})
    assert sem_traco.status_code == 400
    assert sem_traco.json()["detail"][0]["loc"] == ["body", "nunca_muda"]

    # custo antes de gerar: simulado não custa e aparece como simulação; nada fica gravado
    custo = api.post(f"/api/personagens/{pessoa['id']}/rostos/estimar",
                     json={"quantidade": 3, "provedor": "simulado"}).json()  # fmt: skip
    assert custo["total_usd"] == 0 and custo["simulado"] == [Cap.IMAGE_GENERATE]
    pago = api.post(f"/api/personagens/{pessoa['id']}/rostos/estimar",
                    json={"quantidade": 3, "provedor": "openai-imagem"}).json()  # fmt: skip
    assert pago["etapas"][0]["quantidade"] == 3 and pago["total_usd"] > 0
    assert api.get(f"/api/personagens/{pessoa['id']}").json()["trabalhos"] == []
    # a ficha só se estima com mestre; sem ele, o erro diz o que fazer
    sem_mestre = api.post(f"/api/personagens/{pessoa['id']}/ficha/estimar", json={})
    assert sem_mestre.status_code == 400 and "rosto-mestre" in sem_mestre.json()["detail"]

    rostos = api.post(f"/api/personagens/{pessoa['id']}/rostos",
                      json={"quantidade": 1, "provedor": "simulado",
                            "iniciar": False}).json()  # fmt: skip
    assert engine.run_job(rostos["id"]) == Status.DONE
    api.post(f"/api/personagens/{pessoa['id']}/mestre", json={
        "trabalho_id": rostos["id"], "tarefa": "rosto01", "aceitar_simulado": True})  # fmt: skip
    ficha_custo = api.post(f"/api/personagens/{pessoa['id']}/ficha/estimar",
                           json={"provedor": "openai-identidade"}).json()  # fmt: skip
    # mestre de teste (simulado) não serve de régua para o medidor real: conferente simulado
    conferencia = next(e for e in ficha_custo["etapas"] if e["capacidade"] == Cap.FACE_SIMILARITY)
    assert conferencia["modelo_id"] == "simulado-semelhanca"
    assert Cap.FACE_SIMILARITY in ficha_custo["simulado"]
    gerar = next(e for e in ficha_custo["etapas"] if e["capacidade"] == Cap.IMAGE_EDIT_IDENTITY)
    assert gerar["quantidade"] == len(ficha.FICHA_MINIMA) and gerar["pago"]
    # "até" = todas refeitas 3 vezes; o mínimo é uma tentativa cada
    assert ficha_custo["total_usd"] == pytest.approx(3 * ficha_custo["minimo_usd"], abs=1e-3)
    vista = api.get(f"/api/personagens/{pessoa['id']}").json()
    assert [t["receita"] for t in vista["trabalhos"]] == ["rostos"]  # a estimativa não gravou
    # pedido de outro site é recusado (proteção de origem)
    fora = api.post(f"/api/personagens/{pessoa['id']}/ficha/estimar", json={},
                    headers={"Origin": "https://site-estranho.example"})  # fmt: skip
    assert fora.status_code == 403


# ------------------------------------------------------------------ medidor real (opcional)


def test_semelhanca_real_com_modelos_baixados(tmp_path: Path):
    from fabrica.media import rosto

    if not rosto.modelos_presentes():
        pytest.skip("modelos YuNet/SFace não baixados (fabrica personagem baixar-modelos)")
    ffmpeg._ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=200x200:d=1", "-frames:v", "1",
                   str(tmp_path / "cinza.png"))  # fmt: skip
    medida = rosto.comparador().comparar(tmp_path / "cinza.png", tmp_path / "cinza.png")
    assert medida["medido"] is False and medida["nota"] is None  # sem rosto: não medido

"""Segunda revisão independente do núcleo (2026-12-10, sobre o commit 39a52cb).

Cada teste é um furo que o revisor provou por script e que foi fechado depois. Tudo com
provedores falsos, sem rede.
"""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fabrica import catalog, db, engine, personagens, services
from fabrica.api import app
from fabrica.catalog import Entry
from fabrica.db import Evidence, Job, Rights, Status, session_scope
from fabrica.providers import register
from fabrica.providers.base import Cap, RunContext, RunResult


def _png(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + uuid.uuid4().bytes)
    return path


class GeradorLocalFalso:
    """Gerador "de verdade" (rótulo generativo) que roda nesta máquina."""

    id = "rv2-local-gen"

    def run(self, ctx: RunContext) -> RunResult:
        out = _png(ctx.workdir / "s.png")
        return RunResult(outputs={"imagem": out}, evidence=Evidence.GENERATIVE, model="falso")


class IdentidadePagaFalsa:
    id = "rv2-pago-id"
    metered = True
    externo = True

    def estimate_cost(self, ctx: RunContext):
        return 0.10, {"regra": "fixo"}

    def run(self, ctx: RunContext) -> RunResult:  # só entra em estimativa
        raise AssertionError("não deveria rodar")


class PagoQueDevolveAEntrada:
    """Cobra US$ 0,30 (acima da reserva de 0,10) e devolve o MESMO arquivo que recebeu: o
    motor recusa guardar ("nada foi transformado") depois de o serviço já ter cobrado."""

    id = "rv2-pago-eco"
    metered = True
    externo = True

    def estimate_cost(self, ctx: RunContext):
        return 0.10, {"regra": "fixo"}

    def run(self, ctx: RunContext) -> RunResult:
        entrada = next(iter(ctx.inputs.values()))
        copia = ctx.workdir / "eco.png"
        copia.write_bytes(Path(entrada).read_bytes())
        base = {"custo_medido": True, "tipo": "teste"}
        return RunResult(outputs={"imagem": copia}, evidence=Evidence.GENERATIVE, model="falso",
                         cost_usd=0.30, cost_basis=base)  # fmt: skip


class MedidorDeFora:
    """Medidor de enquadramento que mandaria quadros para um serviço externo."""

    id = "rv2-medidor-de-fora"
    externo = True
    chamadas: list[str] = []

    def medir_enquadramento(self, path, shots, *, medido_por):
        type(self).chamadas.append(str(path))
        return [{"plano": "meio", "medido_por": medido_por} for _ in shots]


for _p in (GeradorLocalFalso(), IdentidadePagaFalsa(), PagoQueDevolveAEntrada(), MedidorDeFora()):
    register(_p)

_EXTRAS = (
    Entry("rv2-local-gerar", Cap.IMAGE_GENERATE, "rv2-local-gen", "bancada"),
    Entry("rv2-local-identidade", Cap.IMAGE_EDIT_IDENTITY, "rv2-local-gen", "bancada"),
    Entry("rv2-pago-identidade", Cap.IMAGE_EDIT_IDENTITY, "rv2-pago-id", "bancada"),
    Entry("rv2-pago-eco", Cap.IMAGE_EDIT, "rv2-pago-eco", "bancada"),
)

BIBLIA = {
    "aparencia": "mulher de 30 anos, cabelo castanho",
    "idade_aparente": 30,
    "nunca_muda": ["olhos"],
    "nao_e_pessoa_real": {"declarado": True, "data": "2026-12-10"},
    "busca_reversa": {"feita": True, "data": "2026-12-10"},
}


@pytest.fixture(autouse=True)
def catalogo_com_falsos(monkeypatch: pytest.MonkeyPatch):
    original = catalog.load
    monkeypatch.setattr(catalog, "load", lambda path=catalog.CATALOG_PATH: original(path) + _EXTRAS)
    MedidorDeFora.chamadas = []


def _personagem_com_mestre(gerador: str, aceitar_simulado: bool = False) -> tuple[str, str]:
    with session_scope() as s:
        p = services.create_project(s, f"P {uuid.uuid4().hex[:6]}")
        c = services.create_character(s, p, "Ana")
        personagens.salvar_biblia(s, c, BIBLIA)
        job = personagens.criar_rostos(s, c, quantidade=1, provedor=gerador)
        ids = (p.slug, c.id, job.id)
    assert engine.run_job(ids[2]) == Status.DONE
    with session_scope() as s:
        c = s.get(db.Character, ids[1])
        personagens.escolher_mestre(s, c, ids[2], "rosto01", aceitar_simulado=aceitar_simulado)
    return ids[0], ids[1]


# ---------------------------------------------------------------- achado 1: nota simulada


def test_ficha_com_rosto_de_verdade_recusa_conferente_simulado():
    """Conferente de teste inventa a nota: com rosto-mestre de verdade ele mandaria refazer
    imagem paga por um número falso."""
    _, cid = _personagem_com_mestre("rv2-local-gerar")
    with session_scope() as s:
        c = s.get(db.Character, cid)
        with pytest.raises(services.ServiceError, match="conferente de teste"):
            personagens.criar_ficha(
                s, c, provedor="rv2-local-identidade", conferente="simulado-semelhanca",
                papeis=["perfil"],
            )  # fmt: skip


def test_imagem_da_ficha_com_nota_simulada_fica_simulada_mesmo_com_gerador_de_verdade():
    """Se a nota veio de conferente simulado (por qualquer caminho), a imagem gravada no
    personagem nunca fica "generativo": quem deu a nota também conta para o rótulo."""
    _, cid = _personagem_com_mestre("rv2-local-gerar")
    with session_scope() as s:
        c = s.get(db.Character, cid)
        mestre = personagens._mestre(c)
        # Pelo motor direto (sem passar pela recusa do serviço): gerador real + conferente simulado.
        job_id = engine.create_job(
            s, project_id=c.project_id, source_id=None, recipe_id="ficha",
            params={"personagem_id": c.id, "ficha": {"mestre": mestre.artifact_id},
                    "tamanho": "minima", "aparencia": "x", "papeis": ["perfil"]},
            provider_overrides={Cap.IMAGE_EDIT_IDENTITY: "rv2-local-identidade",
                                Cap.FACE_SIMILARITY: "simulado-semelhanca"},
        ).id  # fmt: skip
    estado = engine.run_job(job_id)
    if estado == Status.WAITING:  # o simulado reprovou até esgotar: "aprovar a melhor"
        with session_scope() as s:
            engine.approve_best(s, job_id, "perfil/conferir")
        estado = engine.run_job(job_id)
    assert estado == Status.DONE
    with session_scope() as s:
        c = s.get(db.Character, cid)
        meta = dict(personagens.aprovar_ficha(s, c, job_id)[0].meta)
    assert meta["evidencia"] == Evidence.SIMULATED
    assert meta["nota_simulada"] is True


# ---------------------------------------------------------------- achado 2: estimativa da ficha


def test_estimativa_generica_da_ficha_conta_as_refacoes():
    slug, cid = _personagem_com_mestre("simulado", aceitar_simulado=True)
    api = TestClient(app)
    corpo = {"projeto": slug, "receita": "ficha", "personagem_id": cid, "iniciar": False,
             "params": {"papeis": ["perfil"], "max_tentativas": 5},
             "provedores": {Cap.IMAGE_EDIT_IDENTITY: "rv2-pago-identidade",
                            Cap.FACE_SIMILARITY: "simulado-semelhanca"}}  # fmt: skip
    resposta = api.post("/api/trabalhos/estimar", json=corpo)
    assert resposta.status_code == 200, resposta.text
    dados = resposta.json()
    # 1 imagem paga de US$ 0,10 que pode ser refeita até 5 vezes: o "até" é 0,50, não 0,10.
    assert dados["total_usd"] == pytest.approx(0.50)
    assert dados["minimo_usd"] == pytest.approx(0.10)


# ---------------------------------------------------------------- achado 3: refazer imagem × voz


def test_refazer_uma_imagem_da_criar_nao_paga_a_voz_de_novo():
    """A voz espera a aprovação das imagens, mas lê só o roteiro: refazer uma imagem refaz
    a montagem (que usa a imagem), não a voz."""
    with session_scope() as s:
        p = services.create_project(s, f"P {uuid.uuid4().hex[:6]}")
        job = engine.create_job(s, project_id=p.id, source_id=None, recipe_id="criar",
                                params={"tema": "x", "cenas": 2})  # fmt: skip
        voz = next(t for t in job.tasks if t.key == "voz/falar")
        assert "cena1/imagem" in voz.depends_on  # continua esperando a aprovação
        afetadas = engine.redo_task(s, job.id, "cena1/imagem", note="mais luz")
    assert "voz/falar" not in afetadas
    assert "final/montar-cenas" in afetadas


def test_refazer_o_roteiro_da_criar_refaz_a_voz_e_as_imagens():
    with session_scope() as s:
        p = services.create_project(s, f"P {uuid.uuid4().hex[:6]}")
        job = engine.create_job(s, project_id=p.id, source_id=None, recipe_id="criar",
                                params={"tema": "x", "cenas": 2})  # fmt: skip
        afetadas = engine.redo_task(s, job.id, "roteiro/escrever", note="mais curto")
    assert {"voz/falar", "cena1/imagem", "cena2/imagem", "final/montar-cenas"} <= set(afetadas)


def test_na_modelar_toda_dependencia_e_de_dados_e_refazer_invalida_quem_usa(
    clipe_sintetico: Path,
):
    """A regra nova não pode soltar quem USA o resultado. Na `modelar` não há etapa que só
    espera: toda dependência declarada aparece nas entradas (ou é conferência), então refazer
    a primeira etapa invalida exatamente o mesmo que a regra antiga invalidava."""
    with session_scope() as s:
        p = services.create_project(s, f"P {uuid.uuid4().hex[:6]}")
        fonte = services.import_source(s, p, clipe_sintetico, rights=Rights.OWN)
        job = engine.create_job(s, project_id=p.id, source_id=fonte.id, recipe_id="modelar",
                                params={"tomadas": [0]})  # fmt: skip
        tarefas = list(job.tasks)
        for t in tarefas:
            assert engine._uses_result_of(t) == set(t.depends_on), t.key
        raiz = next(t for t in tarefas if any(t.key in o.depends_on for o in tarefas))
        esperado: set[str] = {raiz.key}
        for _ in tarefas:  # fecho pela regra antiga (qualquer dependência)
            esperado |= {t.key for t in tarefas if esperado & set(t.depends_on)}
        afetadas = set(engine.redo_task(s, job.id, raiz.key, note="de novo"))
    assert afetadas == esperado  # a lista traz a própria etapa refeita
    assert len(afetadas) > 1


# ---------------------------------------------------------------- achado 5: roteiro antigo


def test_aprovar_todos_nao_aprova_roteiro_de_trabalho_antigo_sem_tipo_de_portao():
    with session_scope() as s:
        p = services.create_project(s, f"P {uuid.uuid4().hex[:6]}")
        job = engine.create_job(s, project_id=p.id, source_id=None, recipe_id="criar",
                                params={"tema": "x", "cenas": 2})  # fmt: skip
        for t in job.tasks:
            if t.key == "roteiro/escrever":
                t.gate_tipo = ""  # banco antigo: a coluna nova nasce vazia na migração
                t.status = Status.DONE
        s.flush()
        resultado = engine.approve_all(s, job.id)
    assert "roteiro/escrever" not in resultado["aprovadas"]
    assert [d["tarefa"] for d in resultado["de_fora"]] == ["roteiro/escrever"]


# ---------------------------------------------------------------- achado 6: custo ao falhar


def test_falha_ao_guardar_o_resultado_registra_o_custo_que_o_servico_informou(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    from fabrica.config import get_settings

    get_settings.cache_clear()
    from fabrica import recipes, referencias

    def _plano(job, source, shots):
        entrada = {"imagem": {"artifact": job.params["imagem"]}}
        return [recipes.TaskSpec(key="editar", capability=Cap.IMAGE_EDIT, inputs=entrada,
                                 params={"instrucao": "x"})]  # fmt: skip

    recipes.register(recipes.Recipe("rv2-uma-edicao", "teste", "teste", _plano,
                                    precisa_de_fonte=False))  # fmt: skip
    with session_scope() as s:
        p = services.create_project(s, f"P {uuid.uuid4().hex[:6]}")
        ref = referencias.adicionar(s, p, "objeto", _png(tmp_path / "ref.png"), nome="x")
        job_id = engine.create_job(
            s, project_id=p.id, source_id=None, recipe_id="rv2-uma-edicao",
            params={"imagem": ref.artifact_id},
            provider_overrides={Cap.IMAGE_EDIT: "rv2-pago-eco"},
        ).id  # fmt: skip
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as s:
        tentativa = s.get(Job, job_id).tasks[0].last_attempt
        assert "idêntico à entrada" in tentativa.error
        # reserva 0,10; o serviço informou 0,30 antes de o motor recusar o arquivo
        assert tentativa.cost_usd == pytest.approx(0.30)


# ---------------------------------------------------------------- achado 8: enquadramento


def test_medidor_de_enquadramento_de_fora_nao_recebe_video_de_terceiros(
    clipe_sintetico: Path, monkeypatch: pytest.MonkeyPatch
):
    de_fora = Entry("rv2-enquadramento-de-fora", Cap.FRAMING, "rv2-medidor-de-fora", "campeao")
    monkeypatch.setattr(catalog, "choose", lambda cap, *a, **k: de_fora)
    with session_scope() as s:
        p = services.create_project(s, f"P {uuid.uuid4().hex[:6]}")
        terceiros = services.import_source(s, p, clipe_sintetico, rights=Rights.REFERENCE)
        medidas = [(sh.meta or {}).get("enquadramento", {}) for sh in terceiros.shots]
    assert MedidorDeFora.chamadas == []
    assert all("referência" in m.get("erro", "") for m in medidas)

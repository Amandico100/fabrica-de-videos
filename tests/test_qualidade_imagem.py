"""Laço de qualidade de imagem (ficha e imagem-base "triplo A"): níveis, teto, juiz só depois da
medida grátis, correção na rodada seguinte, provedor no motor e conferência do conjunto.

Nada aqui usa rede, chave ou modelo baixado: gerador, juiz e medidor são dublês.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from fabrica import catalog, engine, personagens, qualidade_imagem, recipes, services
from fabrica.db import Evidence, Job, Status, session_scope
from fabrica.providers import _REGISTRY, get_provider
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult
from fabrica.qualidade_imagem import (
    NIVEIS,
    Gerado,
    Julgado,
    coerencia_do_conjunto,
    correcao,
    estimar,
    reprovacao_local,
    rodar_laco,
)

# ---------------------------------------------------------------- dublês do laço puro


class Fabrica:
    """Gerador e juiz de mentira: notas programadas, cada chamada com custo fixo."""

    def __init__(self, tmp: Path, notas: list[float], custo_g=0.10, custo_j=0.02, medidas=None):
        self.tmp = tmp
        self.notas = list(notas)
        self.custo_g, self.custo_j = custo_g, custo_j
        self.medidas = medidas or {}
        self.limiar = 8.5
        self.notas_pedidas: list[str] = []
        self.julgadas: list[str] = []

    def gerar(self, nota: str, rodada: int, indice: int) -> Gerado:
        self.notas_pedidas.append(nota)
        caminho = self.tmp / f"r{rodada}c{indice}.png"
        caminho.write_bytes(b"png")
        return Gerado(caminho, self.custo_g, {"provedor": "falso", "custo_usd": self.custo_g})

    def medir(self, caminho: Path) -> dict:
        return self.medidas.get(caminho.stem, {"medido": True, "rosto": True,
                                               "identidade": {"maxima": 0.7}})  # fmt: skip

    def julgar(self, caminho: Path, aviso: str) -> Julgado:
        self.julgadas.append(caminho.stem)
        nota = self.notas.pop(0)
        aprovado = nota >= self.limiar
        parecer = {"defeitos": [f"defeito de {caminho.stem}"],
                   "por_criterio": [{"criterio": "pele", "nota": nota, "observacao": "lisa"}]}
        return Julgado(aprovado, nota, "motivo", parecer, self.custo_j, {"provedor": "juiz"})


def _laco(f: Fabrica, nivel="maximo", teto=5.0, **kw):
    return rodar_laco(nv=NIVEIS[nivel], teto_usd=teto, gerar=f.gerar, medir=f.medir,
                      julgar=f.julgar, est_gerar_usd=f.custo_g, est_julgar_usd=f.custo_j,
                      **kw)  # fmt: skip


def test_maximo_corrige_e_para_na_primeira_aprovada(tmp_path: Path):
    f = Fabrica(tmp_path, [6.0, 7.0, 9.0])
    r = _laco(f)
    assert r.atingiu and r.vencedora.nome == "r2c1" and r.parada == "aprovada"
    assert f.julgadas == ["r1c1", "r1c2", "r2c1"]  # parou ao aprovar: r2c2 não foi julgada
    # A correção da 2ª rodada leva o que o juiz apontou na melhor da 1ª.
    assert f.notas_pedidas[:2] == ["", ""]
    assert "defeito de r1c2" in f.notas_pedidas[2] and "pele" in f.notas_pedidas[2]
    assert r.gasto_usd == pytest.approx(4 * 0.10 + 3 * 0.02)
    assert [c.nome for c in r.finalistas()][0] == "r2c1"


def test_teto_nunca_e_ultrapassado(tmp_path: Path):
    f = Fabrica(tmp_path, [5.0] * 20)
    r = _laco(f, teto=0.35)
    assert r.parada == "teto" and r.gasto_usd <= 0.35
    assert not r.atingiu and r.vencedora is not None  # a melhor vai para o dono decidir


def test_medida_local_reprova_antes_de_pagar_o_juiz(tmp_path: Path):
    medidas = {"r1c1": {"medido": True, "rosto": True, "identidade": {"maxima": 0.1}},
               "r1c2": {"medido": True, "rosto": False}}  # fmt: skip
    f = Fabrica(tmp_path, [9.0], medidas=medidas)
    r = _laco(f)
    assert f.julgadas == ["r2c1"]  # as duas da 1ª rodada não foram ao juiz
    assert "EXACTLY the person" in r.correcoes[0] and "clearly visible" in r.correcoes[0]
    assert r.candidatas[0].motivos_locais and "não parece a mesma pessoa" in (
        r.candidatas[0].motivos_locais[0]
    )


def test_rascunho_uma_imagem_sem_juiz(tmp_path: Path):
    f = Fabrica(tmp_path, [])
    r = rodar_laco(nv=NIVEIS["rascunho"], teto_usd=1, gerar=f.gerar, medir=f.medir, julgar=None,
                   est_gerar_usd=0.1, est_julgar_usd=0.0)  # fmt: skip
    assert len(r.candidatas) == 1 and r.parada == "sem_juiz" and f.julgadas == []
    assert r.vencedora.situacao.startswith("escolhida sem juiz")


def test_padrao_julga_uma_vez_sem_nova_rodada(tmp_path: Path):
    f = Fabrica(tmp_path, [6.0, 7.5])
    f.limiar = 7.0  # o juiz de verdade decide pelo limiar do nível
    r = _laco(f, nivel="padrao")
    assert len(r.candidatas) == 2 and r.rodadas_feitas == 1 and not r.correcoes
    assert r.vencedora.nome == "r1c2" and r.atingiu  # limiar do padrão é 7


def test_erro_do_gerador_para_e_conta_o_custo_parcial(tmp_path: Path):
    f = Fabrica(tmp_path, [5.0, 5.0])
    chamadas = {"n": 0}

    def gerar(nota, rodada, indice):
        chamadas["n"] += 1
        if chamadas["n"] == 3:
            raise ProviderError("caiu", custo_parcial_usd=0.07)
        return f.gerar(nota, rodada, indice)

    r = rodar_laco(nv=NIVEIS["maximo"], teto_usd=5, gerar=gerar, medir=f.medir, julgar=f.julgar,
                   est_gerar_usd=0.1, est_julgar_usd=0.02)  # fmt: skip
    assert r.parada == "erro" and "caiu" in r.erros[0]
    assert r.gasto_usd == pytest.approx(0.2 + 0.04 + 0.07)


def test_sem_teto_ou_sem_juiz_recusa_antes_de_gastar(tmp_path: Path):
    f = Fabrica(tmp_path, [])
    with pytest.raises(NotCharged):
        _laco(f, teto=0)
    with pytest.raises(NotCharged, match="juiz"):
        rodar_laco(nv=NIVEIS["maximo"], teto_usd=1, gerar=f.gerar, medir=f.medir, julgar=None,
                   est_gerar_usd=0.1, est_julgar_usd=0.0)  # fmt: skip


def test_regra_da_luz_so_para_rosto_de_frente():
    nv = NIVEIS["maximo"]
    escuro = {"medido": True, "rosto": True, "de_frente": True, "luz": 0.4}
    assert any("luz desigual" in m for m in reprovacao_local(escuro, nv, espera_rosto=True,
                                                            exige_luz=True))  # fmt: skip
    de_lado = escuro | {"de_frente": False}
    assert reprovacao_local(de_lado, nv, espera_rosto=True, exige_luz=True) == []
    assert reprovacao_local(escuro, NIVEIS["padrao"], espera_rosto=True, exige_luz=True) == []
    # O que não foi medido nunca reprova.
    assert reprovacao_local({"medido": False}, nv, espera_rosto=True, exige_luz=True) == []


def test_estimativa_dos_niveis_em_reais():
    maximo = estimar(NIVEIS["maximo"], 0.14, 0.03, usd_brl=5.7)
    assert maximo["minimo_usd"] == pytest.approx(2 * 0.14 + 0.03)
    assert maximo["pior_caso_usd"] == pytest.approx(min(6 * 0.14 + 6 * 0.03, 1.5))
    assert maximo["minimo_brl"] == pytest.approx(round((0.28 + 0.03) * 5.7, 2))
    rascunho = estimar(NIVEIS["rascunho"], 0.14, 0.03)
    assert rascunho["minimo_usd"] == rascunho["pior_caso_usd"] == pytest.approx(0.14)
    assert "🧮" in maximo["rotulo"]


def test_correcao_sem_parecer_ainda_pede_foto_real():
    assert "smartphone photo" in correcao([])


def test_nivel_dos_parametros():
    assert qualidade_imagem.nivel_dos_params({}).id == "maximo"
    assert qualidade_imagem.nivel_dos_params({"qualidade": "rascunho"}).id == "rascunho"
    assert qualidade_imagem.nivel_dos_params({"qualidade": "high"}).id == "maximo"  # da OpenAI
    with pytest.raises(ValueError, match="rascunho, padrao ou maximo"):
        qualidade_imagem.nivel_dos_params({"qualidade_imagem": "ultra"})


# ---------------------------------------------------------------- conjunto da ficha


class ComparadorFalso:
    """Assinatura = número escrito no arquivo; semelhança = 1 − distância."""

    def assinatura(self, imagem):
        valor = float(imagem)
        return (None, "nenhum rosto achado", 0) if valor < 0 else (valor, "", 200)

    def semelhanca(self, a, b):
        return 1 - abs(a - b)


def test_conjunto_aponta_a_que_destoa(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("fabrica.media.rosto._ler_imagem", lambda p: Path(p).read_text())
    valores = {"mestre": 0.5, "a": 0.52, "b": 0.48, "c": 0.5, "estranha": 1.2, "maos": -1}
    imagens = {}
    for papel, v in valores.items():
        imagens[papel] = tmp_path / f"{papel}.txt"
        imagens[papel].write_text(str(v))
    r = coerencia_do_conjunto(imagens, comparador=ComparadorFalso())
    assert [d["papel"] for d in r["destoam"]] == ["estranha"]
    assert "maos" in r["nao_medidas"] and r["calibrado"] is False


def test_ficha_maximo_planeja_conjunto_no_fim():
    job = Job(id="job_x", project_id="p", recipe="ficha", params={
        "ficha": {"mestre": "art_m"}, "tamanho": "minima", "aparencia": "x"})  # fmt: skip
    specs = recipes.get_recipe("ficha").plan(job, None, [])
    ultimo = specs[-1]
    assert ultimo.key == "conjunto/conferir" and ultimo.capability == Cap.SET_IDENTITY
    assert ultimo.params["papeis"] == ["tres_quartos_esq", "tres_quartos_dir", "perfil",
                                       "meio_corpo", "corpo_inteiro"]  # fmt: skip
    assert all(s.params.get("qualidade_imagem") == "maximo" for s in specs[:-1]
               if s.capability == Cap.IMAGE_EDIT_IDENTITY)  # fmt: skip
    job.params["qualidade_imagem"] = "padrao"
    specs = recipes.get_recipe("ficha").plan(job, None, [])
    assert all(s.key != "conjunto/conferir" for s in specs)


# ---------------------------------------------------------------- provedor no motor


class GeradorFalso:
    id = "openai-identidade"
    metered = True
    externo = True

    def __init__(self):
        self.ctxs: list[RunContext] = []

    def estimate_cost(self, ctx):
        return 0.06, {"base": "falsa"}

    def run(self, ctx: RunContext) -> RunResult:
        self.ctxs.append(ctx)
        ctx.workdir.mkdir(parents=True, exist_ok=True)
        out = ctx.workdir / "imagem.png"
        out.write_bytes(f"img {len(self.ctxs)}".encode())
        return RunResult(outputs={"imagem": out}, evidence=Evidence.GENERATIVE, model="falso",
                         model_version="falso 1", cost_usd=0.05,
                         cost_basis={"custo_medido": True, "tipo": "medido"})  # fmt: skip


class JuizFalso:
    id = "openai-juiz"
    metered = True
    externo = True

    def __init__(self, notas):
        self.notas = list(notas)
        self.ctxs: list[RunContext] = []

    def estimate_cost(self, ctx):
        return 0.03, {"base": "falsa"}

    def run(self, ctx: RunContext) -> RunResult:
        self.ctxs.append(ctx)
        nota = self.notas.pop(0) if self.notas else 9.0
        return RunResult(outputs={}, evidence=Evidence.GENERATIVE, model="juiz falso",
                         cost_usd=0.01, cost_basis={"custo_medido": True},
                         veredito={"aprovado": nota >= 8.5, "nota": nota, "motivo": "m",
                                   "defeitos": ["dedo a mais na mão esquerda"],
                                   "por_criterio": []})  # fmt: skip


@pytest.fixture
def dubles(monkeypatch):
    gerador, juiz = GeradorFalso(), JuizFalso([7.0, 6.0, 9.0])
    monkeypatch.setitem(_REGISTRY, "openai-identidade", gerador)
    monkeypatch.setitem(_REGISTRY, "openai-juiz", juiz)
    monkeypatch.setattr(qualidade_imagem, "medir_local",
                        lambda img, refs, **kw: {"medido": False, "motivo": "teste"})  # fmt: skip
    monkeypatch.setattr(qualidade_imagem, "_folha", lambda caminhos, destino: None)
    return gerador, juiz


def _ctx(tmp_path: Path, **params) -> RunContext:
    mestre = tmp_path / "mestre.png"
    mestre.write_bytes(b"mestre")
    entry = next(e for e in catalog.load() if e.id == "maximo-identidade")
    return RunContext(capability=Cap.IMAGE_EDIT_IDENTITY,
                      params={"prompt": "pose", "papel": "tres_quartos_esq",
                              "conferencia": "rosto", **params},
                      inputs={"referencia": mestre}, workdir=tmp_path / "w",
                      entry=dict(entry.raw))  # fmt: skip


def test_provedor_roda_o_laco_e_registra_cada_chamada(tmp_path: Path, dubles):
    gerador, juiz = dubles
    provedor = get_provider("qualidade-imagem")
    assert provedor.metered and provedor.externo
    res = provedor.run(_ctx(tmp_path))
    # 2 + 2 candidatas (a 2ª rodada aprovou na 1ª); qualidade do gerador = high no máximo.
    assert len(gerador.ctxs) == 4 and {c.params.get("qualidade") for c in gerador.ctxs} == {"high"}
    assert all("qualidade_imagem" not in c.params for c in gerador.ctxs)
    assert "dedo a mais" in gerador.ctxs[2].note  # correção da 2ª rodada
    # O juiz recebe o mestre como PERSONAGEM, a régua escrita e o limiar do máximo.
    j = juiz.ctxs[0]
    assert j.inputs["personagem"] == [tmp_path / "mestre.png"]
    assert j.params["limiar"] == 8.5 and j.params["criterios"][0].startswith("mesma pessoa")
    assert "Régua de nível máximo" in j.note
    assert res.cost_usd == pytest.approx(4 * 0.05 + 3 * 0.01)
    assert res.cost_basis["custo_medido"] is True and len(res.cost_basis["rodadas"]) == 4
    primeira = res.cost_basis["rodadas"][0]
    for campo in ("provedor", "modelo", "tempo_s", "custo_usd", "base_do_custo", "evidencia"):
        assert campo in primeira["geracao"]
    assert {"imagem", "finalista_2", "finalista_3", "relatorio"} <= set(res.outputs)
    relatorio = json.loads(res.outputs["relatorio"].read_text(encoding="utf-8"))
    assert relatorio["atingiu"] and relatorio["vencedora"] == "r2c1"


def test_estimativa_do_provedor_e_o_pior_caso_limitado_ao_teto(tmp_path: Path, dubles):
    provedor = get_provider("qualidade-imagem")
    usd, base = provedor.estimate_cost(_ctx(tmp_path))
    assert usd == pytest.approx(min(6 * 0.06 + 6 * 0.03, 1.5))
    usd, _ = provedor.estimate_cost(_ctx(tmp_path, teto_imagem_usd=0.2))
    assert usd == pytest.approx(0.2)
    assert base["estimativa_do_nivel"]["minimo_usd"] == pytest.approx(2 * 0.06 + 0.03)


class JuizQueRepete(JuizFalso):
    """Juiz que estima o pior caso (3 tentativas de formato) e cobra o pior caso de verdade."""

    def estimate_cost(self, ctx):
        return 0.09, {"base": "falsa", "usd_uma_chamada": 0.03, "chamadas_no_pior_caso": 3}

    def run(self, ctx: RunContext) -> RunResult:
        res = super().run(ctx)
        return dataclasses.replace(res, cost_usd=0.09)


def test_p7_laco_confere_o_teto_com_o_pior_caso_do_juiz(tmp_path: Path, dubles, monkeypatch):
    """Revisão P7: o laço conferia o teto com UMA chamada do juiz (US$ 0,03), mas ele pode
    repetir e cobrar 0,09. Com teto 0,17: duas imagens (0,10) + juiz de 0,09 passaria do teto."""
    juiz = JuizQueRepete([7.0])
    monkeypatch.setitem(_REGISTRY, "openai-juiz", juiz)
    provedor = get_provider("qualidade-imagem")
    res = provedor.run(_ctx(tmp_path, teto_imagem_usd=0.17))
    assert res.cost_usd <= 0.17 + 1e-9
    assert juiz.ctxs == []  # o juiz no pior caso não cabia: não foi chamado
    _, base = provedor.estimate_cost(_ctx(tmp_path))
    assert base["usd_por_juiz"] == pytest.approx(0.03)  # o preço típico, para exibir
    assert base["usd_por_juiz_pior_caso"] == pytest.approx(0.09)


def test_nivel_rascunho_nao_chama_juiz(tmp_path: Path, dubles):
    gerador, juiz = dubles
    res = get_provider("qualidade-imagem").run(_ctx(tmp_path, qualidade_imagem="rascunho"))
    assert len(gerador.ctxs) == 1 and juiz.ctxs == []
    assert gerador.ctxs[0].params["qualidade"] == "medium"
    assert res.cost_usd == pytest.approx(0.05)


def test_ficha_no_motor_com_o_laco(tmp_path: Path, dubles, monkeypatch):
    """Trabalho `ficha` com o laço como gerador: reserva, saídas guardadas e conjunto no fim."""
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    from fabrica.config import get_settings

    get_settings.cache_clear()
    with session_scope() as session:
        project = services.create_project(session, "Laço")
        character = services.create_character(session, project, "Nina")
        personagens.salvar_biblia(session, character, {
            "aparencia": "mulher de 30 anos, cabelo castanho", "idade_aparente": 30,
            "nunca_muda": ["olhos castanhos"]})  # fmt: skip
        rostos = personagens.criar_rostos(session, character, quantidade=1, provedor="simulado")
        ids = (character.id, rostos.id)
    assert engine.run_job(ids[1]) == Status.DONE
    with session_scope() as session:
        character = personagens.get_character(session, ids[0])
        personagens.escolher_mestre(session, character, ids[1], "rosto01", aceitar_simulado=True)
        job = personagens.criar_ficha(session, character, provedor="maximo-identidade",
                                      papeis=["tres_quartos_esq"])  # fmt: skip
        job_id = job.id
    engine.run_job(job_id)
    with session_scope() as session:
        job = session.get(Job, job_id)
        tarefas = {t.key: t for t in job.tasks}
        gerar = tarefas["tres_quartos_esq/gerar"].last_good_attempt
        assert gerar is not None and gerar.provider == "qualidade-imagem"
        assert {"imagem", "finalista_2", "relatorio"} <= set(gerar.outputs)
        rodadas = gerar.cost_basis["rodadas"]
        soma = sum(r["custo_usd"] + ((r["juiz"] or {}).get("chamada") or {}).get("custo_usd", 0)
                   for r in rodadas)  # fmt: skip
        assert gerar.cost_usd == pytest.approx(soma) and soma > 0
        assert gerar.cost_basis["laco"]["atingiu"] is True
        conjunto = tarefas["conjunto/conferir"].last_attempt
        assert conjunto is not None and conjunto.evidence == Evidence.SIMULATED

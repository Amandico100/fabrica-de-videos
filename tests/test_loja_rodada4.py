"""Rodada 4: achados da revisão da estrutura e dos formatos de loja (E1–E9) e o que o painel
pediu ao motor (B2–B8). B1 (finalistas) fica em test_finalista.py; E8, P4 e B7 em
test_maquina_lotes.py.

Nada de rede nem de gasto: copy por modelos (grátis, nesta máquina), montagem com o ffmpeg de
verdade em resolução pequena, sem voz (ou com voz falsa).
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import fabrica.api as api_mod
from fabrica import (
    campanhas,
    catalog,
    copy_loja,
    engine,
    formatos,
    ofertas,
    recipes,
    services,
)
from fabrica.config import get_settings
from fabrica.db import Evidence, Job, Rights, Status, session_scope
from fabrica.media import ffmpeg
from fabrica.media import montagem_produto as mp
from fabrica.providers.base import Cap

PEQUENO = {"largura": 216, "altura": 384, "fps": 15}
OFERTA_FORM = {"produto": "Mop giratório", "preco": "R$ 49,90",
               "beneficios": "Limpa sem abaixar\nBalde com centrífuga\nSeca rápido"}  # fmt: skip


@pytest.fixture
def api() -> TestClient:
    return TestClient(api_mod.app)


@pytest.fixture
def fila(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    enviados: list[str] = []
    monkeypatch.setattr(api_mod.runner, "submit", lambda job_id: enviados.append(job_id) or True)
    return enviados


def _projeto(nome: str = "Loja rodada 4") -> tuple[str, str]:
    with session_scope() as session:
        p = services.create_project(session, nome)
        return p.id, p.slug


def _oferta(project_id: str, nome: str, arquivos: list[Path] = (), **extra) -> str:
    with session_scope() as session:
        projeto = services.get_project(session, project_id)
        oferta = ofertas.criar(session, projeto, {"nome": nome, "tipo": "produto_fisico",
                                                  **extra})  # fmt: skip
        for arquivo in arquivos:
            ofertas.adicionar_material(session, oferta.id, arquivo, origem="proprio")
        return oferta.id


def _clipe(tmp_path: Path, nome: str = "mop.mp4", segundos: float = 4.0) -> Path:
    return ffmpeg.synth_test_clip(tmp_path / nome, seconds=segundos, cuts=1)


def _criar_job(project_id: str, receita: str, oferta_id: str | None = None,
               source_id: str | None = None, **params) -> str:  # fmt: skip
    with session_scope() as session:
        if oferta_id:
            params["oferta_id"] = oferta_id
            params["oferta"] = ofertas.snapshot(session, oferta_id, project_id)
        return engine.create_job(session, project_id=project_id, source_id=source_id,
                                 recipe_id=receita, params=params).id  # fmt: skip


def _tarefas(session, job_id: str) -> dict:
    return {t.key: t for t in session.get(Job, job_id).tasks}


def _variacoes_modelo(**oferta) -> list[dict]:
    dados = copy_loja.oferta_dos_params({"formato": "produto_narrado", **oferta})
    return copy_loja.validar_copy({"variacoes": copy_loja.copy_por_modelo(dados)}, dados,
                                  faixa_s=None, conferir_numeros=False)  # fmt: skip


# ---------------------------------------------------------------- E1: lote com itens diferentes


def test_e1_itens_do_lote_saem_com_semente_variacao_e_cortes_diferentes(api, fila, tmp_path):
    project_id, slug = _projeto()
    oferta = _oferta(project_id, "Mop giratório", [_clipe(tmp_path)], preco_brl=49.9,
                     pode_dizer=["Limpa sem abaixar", "Seca rápido"])  # fmt: skip
    campanha = api.post(f"/api/projetos/{slug}/campanhas", json={
        "oferta_id": oferta, "formato": "produto_narrado",
        "params": {"narracao": "sem", "aprovar_copy": False, **PEQUENO}}).json()  # fmt: skip
    lote = api.post(f"/api/campanhas/{campanha['id']}/lotes", json={
        "quantidade": 4, "confirmar": True, "teto_usd": 1, "iniciar": False})
    assert lote.status_code == 201, lote.text
    jobs = [i["job_id"] for i in lote.json()["itens"]]
    with session_scope() as session:
        finais = [_tarefas(session, j)["final/loja"].params for j in jobs]
    assert [f["semente"] for f in finais] == [1000, 2000, 3000, 4000]
    assert [f["variacao"] for f in finais] == [1, 2, 3, 1]
    # Mesma conta da montagem: a ordem dos cortes muda de item para item (mesmo o 4º, que
    # repete a variação 1, muda pela semente).
    materiais = [mp.Material(Path(f"m{i}.mp4"), "video", 0.0, 3.0) for i in range(5)]
    ordens = [tuple((p.material, p.de) for p in mp.planos_corrido(
        materiais, 15.0, semente=f["semente"], variacao=f["variacao"])) for f in finais]
    assert len(set(ordens)) == 4
    # Ganchos: as variações 1, 2 e 3 da copy-modelo têm ganchos diferentes.
    ganchos = [v["gancho_tela"] for v in _variacoes_modelo(**OFERTA_FORM)]
    assert len(set(ganchos)) == 3


def test_e1_item_com_semente_propria_e_copy_do_dono_nao_giram(api, fila, tmp_path):
    project_id, slug = _projeto()
    oferta = _oferta(project_id, "Mop", [_clipe(tmp_path)])
    campanha = api.post(f"/api/projetos/{slug}/campanhas", json={
        "oferta_id": oferta, "formato": "produto_narrado",
        "params": {"narracao": "sem", "copy_pronta": "Olha esse mop\nLimpa tudo\nToca no "
                   "carrinho"}}).json()  # fmt: skip
    lote = api.post(f"/api/campanhas/{campanha['id']}/lotes", json={
        "itens": [{"params": {"semente": 7}}, {}], "confirmar": True, "teto_usd": 1,
        "iniciar": False}).json()  # fmt: skip
    with session_scope() as session:
        params = [session.get(Job, i["job_id"]).params for i in lote["itens"]]
    assert params[0]["semente"] == 7 and params[1]["semente"] == 2000
    assert "variacao" not in params[0] and "variacao" not in params[1]


# ---------------------------------------------------------------- E2, E5, B4, B5, B8: ponta a ponta


def test_lote_com_copy_editada_2_variacoes_pasta_e_miniatura(api, fila, tmp_path):
    """B4: a copy editada na prévia chega ao vídeo (rótulo externo = texto do dono). E5: as
    2 variações do trabalho vão para a pasta. B8: montagem + texto do dono = sem selo de IA.
    B5: o item do lote traz miniatura real (material antes, vídeo depois)."""
    project_id, slug = _projeto()
    oferta = _oferta(project_id, "Mop giratório", [_clipe(tmp_path)], preco_brl=49.9,
                     pode_dizer=["Limpa sem abaixar", "Seca rápido"])  # fmt: skip
    conta = api.post(f"/api/projetos/{slug}/contas", json={"rede": "tiktok", "arroba": "@casa"})
    variacoes = _variacoes_modelo(**OFERTA_FORM)[:2]
    variacoes[0]["gancho_tela"] = "Meu gancho editado"
    variacoes[1]["gancho_tela"] = "Outro gancho meu"
    campanha = api.post(f"/api/projetos/{slug}/campanhas", json={
        "oferta_id": oferta, "formato": "produto_narrado", "contas": [conta.json()["id"]],
        "params": {"narracao": "sem", "variacoes": 2, **PEQUENO,
                   "copy_editada": {"variacoes": variacoes}}}).json()  # fmt: skip
    lote = api.post(f"/api/campanhas/{campanha['id']}/lotes", json={
        "quantidade": 1, "confirmar": True, "teto_usd": 1}).json()  # fmt: skip
    job_id = lote["itens"][0]["job_id"]
    assert fila == [job_id]
    # Antes de rodar (parado no portão da copy): a miniatura é o material real do produto.
    item = api.get(f"/api/lotes/{lote['id']}").json()["itens"][0]
    assert item["miniatura"] == f"/api/trabalhos/{job_id}/miniatura"
    antes = api.get(item["miniatura"])
    assert antes.status_code == 200 and antes.headers["x-miniatura"] == "origem"
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        copy = _tarefas(session, job_id)["copy/escrever"].last_good_attempt
        assert copy.evidence == Evidence.EXTERNAL and copy.model == "copy do dono"
        engine.approve_task(session, job_id, "copy/escrever")
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        ganchos = [tarefas[k].last_good_attempt.cost_basis["gancho"]
                   for k in ("final/loja", "final/loja-v2")]  # fmt: skip
        assert ganchos == ["Meu gancho editado", "Outro gancho meu"]
        assert engine.summarize(session, job_id).entregues == ["final/loja", "final/loja-v2"]
        assert campanhas.selo_ia(session, session.get(Job, job_id)) is False
    item = api.get(f"/api/lotes/{lote['id']}").json()["itens"][0]
    assert [v["tarefa"] for v in item["videos"]] == ["final/loja", "final/loja-v2"]
    assert item["selo_ia"] is False
    depois = api.get(item["miniatura"])
    assert depois.status_code == 200 and depois.headers["x-miniatura"] == "video"

    resultado = api.post(f"/api/lotes/{lote['id']}/pasta").json()
    assert [v["tarefa"] for v in resultado["videos"]] == ["final/loja", "final/loja-v2"]
    assert all(v["aviso_ia"] is False for v in resultado["videos"])
    pasta = Path(resultado["pasta"])
    assert (pasta / f"001-v1_{job_id}.mp4").is_file() and (pasta / f"001-v2_{job_id}.mp4").is_file()
    assert "feito com IA" not in (pasta / "001-v1_tiktok.txt").read_text(encoding="utf-8")
    with (pasta / "agenda.csv").open(encoding="utf-8") as handle:
        linhas = list(csv.reader(handle))[1:]
    assert [row[0] for row in linhas] == [f"001-v1_{job_id}.mp4", f"001-v2_{job_id}.mp4"]
    assert {row[5] for row in linhas} == {"não"}


def test_e2_video_feito_com_material_de_terceiros_nao_vai_para_a_pasta(api, fila, tmp_path):
    project_id, slug = _projeto()
    with session_scope() as session:
        projeto = services.get_project(session, project_id)
        fonte = services.import_source(session, projeto, _clipe(tmp_path, "ref.mp4", 6.0),
                                       rights=Rights.REFERENCE).id  # fmt: skip
    oferta = _oferta(project_id, "Mop")
    campanha = api.post(f"/api/projetos/{slug}/campanhas", json={
        "oferta_id": oferta, "formato": "produto_narrado",
        "params": {"narracao": "sem", "aprovar_copy": False, "produto": "Mop", **PEQUENO}}).json()
    lote = api.post(f"/api/campanhas/{campanha['id']}/lotes", json={
        "itens": [{"fonte_id": fonte}], "confirmar": True, "teto_usd": 1}).json()
    job_id = lote["itens"][0]["job_id"]
    assert engine.run_job(job_id) == Status.DONE
    resultado = api.post(f"/api/lotes/{lote['id']}/pasta").json()
    assert resultado["videos"] == []
    assert "material de terceiros" in resultado["pulados"][0]["motivo"]
    assert not list(Path(resultado["pasta"]).glob("*.mp4"))


# ---------------------------------------------------------------- B8: selo de IA


def test_b8_selo_de_ia_pelo_que_o_video_tem(tmp_path):
    """Voz gerada (mesmo simulada) liga o selo; copy da IA também (na dúvida, sim); texto do
    dono, montagem e material real do produto não."""
    project_id, _ = _projeto()
    oferta = _oferta(project_id, "Mop", [_clipe(tmp_path)])
    job_id = _criar_job(project_id, "produto_narrado", oferta, narracao="sem",
                        aprovar_copy=False, **OFERTA_FORM)  # fmt: skip
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert campanhas.selo_ia(session, job) is False  # nada rodou ainda
        copy = _tarefas(session, job_id)["copy/escrever"]
        copy.attempts.append(_tentativa(Evidence.EXTERNAL))
        copy.status = Status.DONE
        assert campanhas.selo_ia(session, job) is False  # texto do dono
        copy.attempts.append(_tentativa(Evidence.GENERATIVE))
        assert campanhas.selo_ia(session, job) is True  # copy escrita pela IA: na dúvida, sim
    voz = _criar_job(project_id, "produto_narrado", oferta, aprovar_copy=False, **OFERTA_FORM)
    with session_scope() as session:
        fala = _tarefas(session, voz)["voz/falar"]
        fala.attempts.append(_tentativa(Evidence.DETERMINISTIC))
        fala.status = Status.DONE
        assert campanhas.selo_ia(session, session.get(Job, voz)) is True  # voz gerada é IA


def _tentativa(evidencia: str):
    from fabrica.db import Attempt

    return Attempt(number=1, job_version=1, provider="teste", status=Status.DONE,
                   evidence=evidencia, outputs={})  # fmt: skip


# ---------------------------------------------------------------- E3 e B3: não pode dizer de todas


def _tres_ofertas(project_id: str, tmp_path: Path) -> list[str]:
    ids = []
    for i, nome in enumerate(("Mini processador", "Espremedor", "Abridor"), start=1):
        clipe = ffmpeg.synth_test_clip(tmp_path / f"p{i}.mp4", seconds=3.0, cuts=0)
        ids.append(_oferta(project_id, nome, [clipe], preco_brl=10 * i,
                           pode_dizer=[f"benefício {i}"],
                           nao_pode_dizer=[f"frase proibida {i}"]))  # fmt: skip
    return ids


def test_e3_achadinhos_juntam_o_nao_pode_dizer_de_todas_as_ofertas(tmp_path):
    project_id, _ = _projeto()
    ids = _tres_ofertas(project_id, tmp_path)
    da_campanha = _oferta(project_id, "Campanha", nao_pode_dizer=["frase da campanha"])
    job_id = _criar_job(project_id, "achadinhos", da_campanha, narracao="sem",
                        ofertas_ids=ids)  # fmt: skip
    with session_scope() as session:
        proibidas = _tarefas(session, job_id)["copy/escrever"].params["nao_pode_dizer"]
    assert proibidas.splitlines() == ["frase da campanha", "frase proibida 1",
                                      "frase proibida 2", "frase proibida 3"]  # fmt: skip
    oferta = copy_loja.oferta_dos_params({"formato": "achadinhos", "produtos": "A\nB\nC",
                                          "nao_pode_dizer": proibidas})  # fmt: skip
    var = copy_loja.copy_por_modelo(oferta)[0]
    var["falas"][1] = "Número 1: A. Frase proibida 3."
    with pytest.raises(copy_loja.CopyInvalida, match="frase proibida 3"):
        copy_loja.validar_variacao(var, oferta, faixa_s=None, conferir_numeros=False)


def test_b3_previa_da_copy_aceita_varias_ofertas(api, tmp_path):
    project_id, slug = _projeto()
    ids = _tres_ofertas(project_id, tmp_path)
    criado = api.post("/api/loja/copy", json={"projeto": slug, "formato": "achadinhos",
                                              "ofertas_ids": ids, "iniciar": False})
    assert criado.status_code == 201, criado.text
    job_id = criado.json()["id"]
    with session_scope() as session:
        params = _tarefas(session, job_id)["copy/escrever"].params
    assert [i["nome"] for i in params["itens"]] == ["Mini processador", "Espremedor", "Abridor"]
    assert params["itens"][1]["preco"] == "R$ 20,00"
    assert "frase proibida 2" in params["nao_pode_dizer"]
    assert engine.run_job(job_id) == Status.DONE
    copy = api.get(f"/api/loja/trabalhos/{job_id}/copy").json()
    assert "Espremedor" in json.dumps(copy["variacoes"][0], ensure_ascii=False)
    ruim = api.post("/api/loja/copy", json={"projeto": slug, "formato": "produto_narrado",
                                            "ofertas_ids": ids})
    assert ruim.status_code == 400 and "achadinhos" in ruim.json()["detail"]
    poucas = api.post("/api/loja/copy", json={"projeto": slug, "formato": "achadinhos",
                                              "ofertas_ids": ids[:2], "iniciar": False})
    assert poucas.status_code == 400


# ---------------------------------------------------------------- E4 e B4: copy do dono


def test_e4_refazer_com_nota_volta_a_chamar_quem_escreve():
    project_id, _ = _projeto()
    variacoes = _variacoes_modelo(**OFERTA_FORM)
    variacoes[0]["gancho_tela"] = "Gancho que eu escrevi"
    job_id = _criar_job(project_id, "copy_loja", None, copy_editada={"variacoes": variacoes},
                        **OFERTA_FORM)  # fmt: skip
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        assert _tarefas(session, job_id)["copy/escrever"].last_good_attempt.evidence == \
            Evidence.EXTERNAL  # fmt: skip
        engine.redo_task(session, job_id, "copy/escrever", note="mais animada")
        assert _tarefas(session, job_id)["copy/escrever"].params["copy_editada"] is None
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        tentativa = _tarefas(session, job_id)["copy/escrever"].last_good_attempt
        assert tentativa.evidence == Evidence.DETERMINISTIC  # modelos de frase de novo
        # Editar de novo continua valendo (a edição manda o texto).
        copy_loja.editar_copy(session, job_id, variacoes[:1])
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        assert _tarefas(session, job_id)["copy/escrever"].last_good_attempt.evidence == \
            Evidence.EXTERNAL  # fmt: skip


def test_b4_copy_editada_na_criacao_passa_pelas_conferencias(api, fila, tmp_path):
    project_id, slug = _projeto()
    oferta = _oferta(project_id, "Mop giratório", [_clipe(tmp_path)], preco_brl=49.9)
    variacoes = _variacoes_modelo(**OFERTA_FORM)

    def criar(editadas: list[dict]):
        return api.post("/api/trabalhos", json={
            "projeto": slug, "receita": "produto_narrado", "iniciar": False,
            "params": {"oferta_id": oferta, "narracao": "sem", **OFERTA_FORM,
                       "copy_editada": {"variacoes": editadas}}})  # fmt: skip

    proibida = criar([dict(variacoes[0], gancho_tela="Resultado garantido")])
    assert proibida.status_code == 400 and "garantido" in proibida.json()["detail"]
    caro = dict(variacoes[0])
    caro["falas"] = [f.replace("R$ 49,90", "R$ 59,90") for f in caro["falas"]]
    assert any("59,90" in f for f in caro["falas"])
    preco = criar([caro])
    assert preco.status_code == 400
    assert "(R$ 59,90) é diferente do da oferta (R$ 49,90)" in preco.json()["detail"]
    certo = criar(variacoes[:1])
    assert certo.status_code == 201, certo.text
    tarefas = {t["chave"]: t for t in certo.json()["tarefas"]}
    assert tarefas["copy/escrever"]["estado"] == Status.PENDING


def test_b4_copy_editada_com_menos_variacoes_que_o_video_usa_e_recusada(tmp_path):
    project_id, _ = _projeto()
    oferta = _oferta(project_id, "Mop", [_clipe(tmp_path)], preco_brl=49.9)
    variacoes = _variacoes_modelo(**OFERTA_FORM)
    with pytest.raises(ValueError, match="pelo menos 3 variações"):
        _criar_job(project_id, "produto_narrado", oferta, narracao="sem", variacoes=3,
                   copy_editada={"variacoes": variacoes[:1]})  # fmt: skip
    job_id = _criar_job(project_id, "produto_narrado", oferta, narracao="sem", variacao=2,
                        copy_editada={"variacoes": variacoes[:2]})  # fmt: skip
    with session_scope() as session:
        assert _tarefas(session, job_id)["copy/escrever"].params["copy_editada"]


# ---------------------------------------------------------------- E9: preço


@pytest.mark.parametrize("texto, permitido", [
    ("Sai por R$ 49,90.", True), ("Só R$49,9!", True), ("Por R$ 49.90", True),
    ("Agora R$ 39,90", False), ("R$ 1.049,90 no total", False),
])  # fmt: skip
def test_e9_preco_da_copy_comparado_com_o_da_oferta(texto, permitido):
    oferta = {"formato": "produto_narrado", "preco": "R$ 49,90"}
    if permitido:
        copy_loja.conferir_precos(texto, oferta)
    else:
        with pytest.raises(copy_loja.CopyInvalida, match="é diferente do da oferta"):
            copy_loja.conferir_precos(texto, oferta)


def test_e9_preco_sem_preco_na_oferta_e_achadinhos():
    with pytest.raises(copy_loja.CopyInvalida, match="a oferta não tem preço"):
        copy_loja.conferir_precos("Custa R$ 10,00", {"formato": "produto_narrado"})
    achadinhos = {"formato": "achadinhos", "itens": [{"nome": "A", "preco": "R$ 9,90"},
                                                     {"nome": "B", "preco": "R$ 20,00"}]}
    copy_loja.conferir_precos("A por R$ 9,90 e B por R$ 20", achadinhos)
    assert copy_loja.centavos("R$ 1.299,90") == 129990 and copy_loja.centavos(19.9) == 1990


def test_e9_dono_editando_preco_errado_na_api(api, fila):
    _, slug = _projeto()
    criado = api.post("/api/loja/copy", json={"projeto": slug, "formato": "produto_narrado",
                                              "params": OFERTA_FORM, "iniciar": False}).json()
    assert engine.run_job(criado["id"]) == Status.DONE
    copy = api.get(f"/api/loja/trabalhos/{criado['id']}/copy").json()
    editada = copy["variacoes"][:1]
    editada[0]["falas"] = [*editada[0]["falas"][:-1], "Hoje por R$ 29,90."]
    ruim = api.put(f"/api/loja/trabalhos/{criado['id']}/copy", json={"variacoes": editada})
    assert ruim.status_code == 400
    assert "o preço da sua copy (R$ 29,90) é diferente do da oferta (R$ 49,90)" in \
        ruim.json()["detail"]  # fmt: skip


# ---------------------------------------------------------------- E6: música


def test_e6_musica_com_caminho_errado_e_recusada_na_criacao(tmp_path):
    project_id, _ = _projeto()
    oferta = _oferta(project_id, "Mop", [_clipe(tmp_path)])
    with pytest.raises(ValueError, match="não achei a música"):
        _criar_job(project_id, "produto_narrado", oferta, narracao="sem",
                   trilha=str(tmp_path / "nao_existe.mp3"))  # fmt: skip
    texto = tmp_path / "senha.txt"
    texto.write_text("x")
    with pytest.raises(ValueError, match="não é um arquivo de áudio"):
        _criar_job(project_id, "produto_narrado", oferta, narracao="sem", trilhas=str(texto))


def test_e6_batidas_de_arquivo_ilegivel_da_erro_em_portugues(tmp_path):
    falso = tmp_path / "musica.mp3"
    falso.write_bytes(b"isto nao e audio")
    with pytest.raises(ValueError, match="não consegui ler a música 'musica.mp3'"):
        mp.batidas(falso)
    with pytest.raises(ValueError, match="não achei a música"):
        mp.batidas(tmp_path / "sumiu.mp3")


# ---------------------------------------------------------------- E7: receita que não carrega


def test_e7_erro_de_carga_aparece_no_cartao_e_na_saude(api, monkeypatch):
    monkeypatch.setitem(recipes.ERROS_DE_CARGA, "fabrica.receitas_loja", "SyntaxError('x')")
    for receita in ("produto_narrado", "achadinhos", "copy_loja"):
        monkeypatch.delitem(recipes._RECIPES, receita, raising=False)
    cartao = api.get("/api/formatos/produto_narrado").json()
    assert cartao["situacao"] == "em_construcao"
    assert cartao["bloqueio"].startswith("erro ao carregar a receita: SyntaxError")
    assert "P2" in api.get("/api/formatos/carrossel").json()["bloqueio"]  # os outros não mudam
    assert api.get("/api/saude").json()["receitas_com_erro"] == {
        "fabrica.receitas_loja": "SyntaxError('x')"}


def test_e7_receitas_extras_nao_sao_importadas_a_cada_pedido(monkeypatch):
    import importlib

    formatos.carregar_receitas_extras()
    chamadas: list[str] = []
    real = importlib.import_module
    monkeypatch.setattr(importlib, "import_module", lambda n, *a: chamadas.append(n) or real(n, *a))
    formatos.cartoes()
    formatos.cartoes()
    assert chamadas == []


# ---------------------------------------------------------------- B2: estilos com cor e amostra


def test_b2_estilos_com_cores_jeito_de_entrar_e_amostra(api, monkeypatch):
    from fabrica.media import estilos_loja

    def sem_rede(*_a, **_k):
        raise OSError("teste não usa rede")

    monkeypatch.setattr(estilos_loja.urllib.request, "urlopen", sem_rede)
    dados = api.get("/api/loja/estilos").json()
    assert len(dados["estilos"]) == 6
    classico = next(e for e in dados["estilos"] if e["id"] == "classico")
    assert classico["cores"]["texto"] == "#000000" and classico["cores"]["fundo"] == "#FFFFFF"
    assert classico["cores"]["destaque"] == "#FFE600" and classico["cores"]["caixa"] is True
    assert classico["fonte"] == "Arial Black" and classico["jeito_de_entrar"]
    assert classico["amostra_url"] == "/api/loja/estilos/classico/amostra.png"
    for estilo in dados["estilos"]:
        resposta = api.get(estilo["amostra_url"])
        assert resposta.status_code == 200, estilo["id"]
        assert resposta.headers["content-type"] == "image/png"
        assert resposta.content.startswith(b"\x89PNG")
    guardada = estilos_loja.pasta_amostras() / f"classico_v{estilos_loja.AMOSTRA_VERSAO}_livre.png"
    assert guardada.is_file()
    antes = guardada.stat().st_mtime_ns
    api.get(classico["amostra_url"])
    assert guardada.stat().st_mtime_ns == antes  # reaproveitada, não redesenhada
    # sem as fontes livres (sem rede), a amostra sai com a fonte do sistema, como o vídeo
    assert (estilos_loja.pasta_amostras()
            / f"impacto_v{estilos_loja.AMOSTRA_VERSAO}_sistema.png").is_file()
    assert api.get("/api/loja/estilos/brilhante/amostra.png").status_code == 404


# ---------------------------------------------------------------- B6: erro sem jargão


def test_b6_falta_de_modelo_diz_o_que_fazer_sem_jargao():
    with pytest.raises(catalog.CatalogError) as erro:
        catalog.choose(Cap.SPEECH, path=_catalogo_sem_campeao(Cap.SPEECH))
    texto = str(erro.value)
    assert texto.startswith("Falta escolher quem faz a voz. Abra 'Quem fala' no formulário")
    assert ".env" in texto and "campeão" not in texto and "audio.speech" not in texto
    assert catalog.nome_amigavel("capacidade.nova") == ("esta etapa", "Quem faz cada parte")


def _catalogo_sem_campeao(capacidade: str) -> Path:
    import yaml

    dados = yaml.safe_load(catalog.CATALOG_PATH.read_text(encoding="utf-8"))
    for linha in dados["entradas"]:
        if linha["capacidade"] == capacidade and linha["estado"] == "campeao":
            linha["estado"] = "candidato"
    destino = get_settings().data_dir / "catalogo_teste.yaml"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")
    return destino


def test_b5_miniatura_de_loja_sem_resultado_mostra_o_material(api, fila, tmp_path):
    """B5: vídeo de loja só com o material da oferta, antes de qualquer resultado, mostra o
    material (não o nome da receita)."""
    project_id, _ = _projeto()
    oferta = _oferta(project_id, "Mop", [_clipe(tmp_path)])
    job_id = _criar_job(project_id, "produto_narrado", oferta, narracao="sem")
    resposta = api.get(f"/api/trabalhos/{job_id}/miniatura")
    assert resposta.status_code == 200 and resposta.headers["x-miniatura"] == "origem"
    assert resposta.headers["content-type"] == "image/jpeg"
    origem = api.get(f"/api/miniaturas?trabalhos={job_id}").json()[job_id]["origem"]
    assert origem == "origem"  # o painel rotula: material, não resultado


def test_apresentador_ia_pronto_e_erro_de_carga_da_fala(api, monkeypatch):
    cartao = api.get("/api/formatos/apresentador_ia").json()
    assert cartao["situacao"] == "pronto" and cartao["bloqueio"] is None
    assert cartao["custo"]["por"] == "9 s" and "não foi provado em placa" in cartao["descricao"]
    monkeypatch.setitem(recipes.ERROS_DE_CARGA, "fabrica.receitas_fala", "ImportError('y')")
    monkeypatch.delitem(recipes._RECIPES, "apresentador_ia", raising=False)
    cartao = api.get("/api/formatos/apresentador_ia").json()
    assert cartao["bloqueio"].startswith("erro ao carregar a receita: ImportError")
    assert catalog.nome_amigavel("video.redub")[0].startswith("a fala nova")
    assert catalog.nome_amigavel("audio.voice_convert") == ("a troca de voz", "Quem fala")

# ruff: noqa: E501  (tabelas de teste numa linha só)
"""Tabela de custos: típico pela mediana do já cobrado (≥ 3), calculado sem amostras, pior caso
(reserva) separado, rota com os grupos e nenhum número inventado.

Banco temporário (conftest); nada pago, nada de rede.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from fabrica import catalog, custos_tabela
from fabrica.custos_tabela import CALCULADO, ESTIMADO, MEDIDO, NAO_MEDIDO, Medicoes
from fabrica.db import Attempt, Evidence, Job, Project, Status, Task, session_scope


def _laco_base(nivel: str = "maximo") -> tuple[float, dict]:
    entry = next(e for e in catalog.load() if e.id == "maximo-imagem")
    return custos_tabela._estimar_linha(entry, {"qualidade_imagem": nivel})


def _gravar(tentativas: list[dict], receita: str = "rostos") -> None:
    with session_scope() as s:
        p = Project(slug=f"p-{receita}-{len(tentativas)}", name="teste")
        s.add(p)
        s.flush()
        job = Job(project_id=p.id, recipe=receita, status=Status.DONE)
        s.add(job)
        s.flush()
        for n, t in enumerate(tentativas):
            task = Task(job_id=job.id, key=f"t{n}", capability=t.get("cap", "image.generate"))
            s.add(task)
            s.flush()
            s.add(Attempt(task_id=task.id, number=1, provider=t["provider"], status=t.get("status", Status.DONE),
                          evidence=t.get("evidence", Evidence.GENERATIVE), cost_usd=t["custo"],
                          cost_basis=t.get("base", {})))  # fmt: skip


def _laco(custo: float, nivel: str = "maximo", gerador: str = "openai-imagem", **extra) -> dict:
    return {"provider": "qualidade-imagem", "custo": custo,
            "base": {"custo_medido": True, "gerador": gerador, "laco": {"nivel": nivel}, **extra}}  # fmt: skip


def test_tipico_e_a_mediana_com_pelo_menos_3_amostras():
    _gravar([_laco(0.10), _laco(0.14), _laco(0.12), _laco(0.90, nivel="padrao")])
    _, base = _laco_base("maximo")
    with session_scope() as s:
        tip = custos_tabela.tipico_do_laco(Medicoes(s), base)
    assert tip["base"] == MEDIDO and tip["amostras"] == 3
    assert tip["tipico_usd"] == pytest.approx(0.12)  # a do nível "padrao" não entra


def test_sem_amostras_e_calculado_por_uma_rodada_mais_um_juiz():
    reserva, base = _laco_base("maximo")
    with session_scope() as s:
        tip = custos_tabela.tipico_do_laco(Medicoes(s), base)
    conta = base["estimativa_do_nivel"]
    assert tip["base"] == CALCULADO and tip["amostras"] == 0
    assert tip["tipico_usd"] == pytest.approx(2 * base["usd_por_imagem_gerada"] + base["usd_por_juiz"], abs=1e-4)
    assert tip["tipico_usd"] == pytest.approx(conta["minimo_usd"], abs=1e-4)
    assert "tabela de preço" in tip["observacao"]
    # A reserva contra o teto continua sendo o pior caso (não mudou): bem acima do típico.
    assert reserva == pytest.approx(conta["teto_usd"]) and reserva > tip["tipico_usd"]


def test_duas_amostras_ainda_e_calculado_e_mostra_o_que_ja_foi_cobrado():
    _gravar([_laco(0.1362), _laco(0.1032)])
    _, base = _laco_base("maximo")
    with session_scope() as s:
        tip = custos_tabela.tipico_do_laco(Medicoes(s), base)
    assert tip["base"] == CALCULADO and tip["amostras"] == 2
    assert "US$ 0,14 e US$ 0,10" in tip["observacao"] and "2 imagens" in tip["observacao"]


def test_partes_medidas_dentro_do_laco_entram_na_conta():
    """Gerador e juiz medidos (≥ 3 chamadas cada, de dentro do laço) substituem a tabela."""
    _, base = _laco_base("maximo")
    qualidade = base["gerador"]["qualidade"]
    rodadas = [{"geracao": {"provedor": "openai-imagem", "custo_usd": 0.03, "evidencia": "generativo",
                            "base_do_custo": {"custo_medido": True, "qualidade": qualidade}},
                "juiz": {"chamada": {"provedor": "openai-juiz", "custo_usd": 0.02, "evidencia": "generativo",
                                     "base_do_custo": {"custo_medido": True}}}} for _ in range(3)]  # fmt: skip
    _gravar([_laco(0.15, rodadas=rodadas)])
    with session_scope() as s:
        tip = custos_tabela.tipico_do_laco(Medicoes(s), base)
    assert tip["base"] == CALCULADO
    assert tip["tipico_usd"] == pytest.approx(2 * 0.03 + 0.02)
    assert "gerador medido em 3 chamadas" in tip["observacao"] and "juiz medido em 3" in tip["observacao"]


def test_simulado_falho_e_custo_nao_medido_nao_contam():
    _gravar([
        _laco(0.5) | {"evidence": Evidence.SIMULATED},
        _laco(0.5) | {"status": Status.FAILED},
        {"provider": "openai-imagem", "custo": 0.04, "base": {"tipo": "estimado pela tabela"}},
        {"provider": "openai-imagem", "custo": 0.04, "base": {"custo_medido": True, "qualidade": "medium"}},
    ])  # fmt: skip
    with session_scope() as s:
        med = Medicoes(s)
    assert med.lacos == [] and med.de_chamadas("openai-imagem") == [0.04]


def test_texto_da_ficha_mostra_tipico_e_reserva_separados():
    tip = {"tipico_usd": 0.84, "imagens": 6,
           "por_imagem": {"tipico_usd": 0.14, "base": MEDIDO, "amostras": 5, "observacao": ""}}  # fmt: skip
    texto = custos_tabela.texto_da_ficha(tip, 9.0)
    assert texto == ("Custo típico: US$ 0,84 (6 imagens × US$ 0,14, medido em 5 imagens) · "
                     "reserva de segurança: até US$ 9,00")  # fmt: skip
    assert "Custo estimado" not in texto


def test_rota_devolve_os_grupos_e_nada_inventado():
    _gravar([{"provider": "copy-modelo", "custo": 0.0}], receita="produto_narrado")
    r = TestClient(__import__("fabrica.api", fromlist=["app"]).app).get("/api/custos")
    assert r.status_code == 200
    dados = r.json()
    assert [g["id"] for g in dados["grupos"]] == ["personagens", "imagens", "video", "voz", "loja"]
    assert "R$ 2 por minuto" in dados["referencia"] and dados["cambio_usd_brl"] > 0
    ids = {i["id"] for g in dados["grupos"] for i in g["itens"]}
    assert {"rosto_mestre", "video_15s", "video_30s", "video_60s", "troca_voz_30s", "fala_nova_15s",
            "apresentador_15s", "loja_produto_narrado"} <= ids  # fmt: skip
    assert any(i.startswith("ficha_minima_") for i in ids) and any(i.startswith("imagem_base_") for i in ids)
    for g in dados["grupos"]:
        for i in g["itens"]:
            assert i["base"] in (MEDIDO, CALCULADO, ESTIMADO, NAO_MEDIDO)
            if i["base"] == NAO_MEDIDO:
                assert i["tipico_usd"] is None and "ainda não medido" in i["observacao"]
            else:
                assert i["tipico_usd"] is not None and i["tipico_brl"] is not None
            if i["base"] == MEDIDO:
                assert i["amostras"] >= custos_tabela.MIN_AMOSTRAS
            if i["tipico_usd"] is not None and i["pior_caso_usd"] is not None:
                assert i["pior_caso_usd"] >= i["tipico_usd"] - 1e-9
    # Banco vazio: nada aparece como medido (só 1 vídeo de loja feito, abaixo de 3).
    assert not any(i["base"] == MEDIDO for g in dados["grupos"] for i in g["itens"])
    rosto = {i["nivel"]: i for g in dados["grupos"] for i in g["itens"] if i["id"] == "rosto_mestre"}
    assert set(rosto) == {"rascunho", "padrao", "maximo"}
    assert rosto["maximo"]["pior_caso_usd"] == pytest.approx(1.5)  # a reserva (teto do nível)
    assert rosto["maximo"]["tipico_usd"] < rosto["maximo"]["pior_caso_usd"]


def test_item_sem_numero_vira_nao_medido():
    item = custos_tabela._item("x", "coisa", None, None, None, CALCULADO, 0, "ainda não medido: sem dado", 5.7)
    assert item["base"] == NAO_MEDIDO and item["tipico_usd"] is None and item["tipico_brl"] is None


def test_tipico_da_ficha_soma_uma_tentativa_por_imagem_por_grupo():
    """A ficha pelo laço: o típico é 1 imagem final por pose (não a reserva de 1,50 × 3)."""
    from types import SimpleNamespace

    _gravar([_laco(0.10), _laco(0.14), _laco(0.12)])
    reserva, base = _laco_base("maximo")
    tasks = [SimpleNamespace(capability="image.edit_identity", params={"papel": f"p{n}", "grupo": "giro"})
             for n in range(4)]  # fmt: skip
    tasks.append(SimpleNamespace(capability="image.face_similarity", params={"papel": "p0"}))
    itens = [{"estimado": True, "pago": True, "provedor": "qualidade-imagem", "usd": reserva, "base": base}] * 4
    itens.append({"estimado": True, "pago": False, "provedor": "opencv-local", "usd": 0.0})
    with session_scope() as s:
        tip = custos_tabela.tipico_da_ficha(s, tasks, itens)
    assert tip["imagens"] == 4 and tip["tipico_usd"] == pytest.approx(4 * 0.12)
    assert tip["por_grupo"] == {"giro": pytest.approx(4 * 0.12)}
    texto = custos_tabela.texto_da_ficha(tip, reserva * 4 * 3)
    assert texto.startswith("Custo típico: US$ 0,48 (4 imagens × US$ 0,12, medido em 3 imagens)")
    assert texto.endswith(f"reserva de segurança: até US$ {custos_tabela.br(reserva * 12)}")

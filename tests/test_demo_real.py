"""Defeitos achados no passeio pelo painel nos dados REAIS (12/12/2026, projeto "Casa e
cozinha"): o que o dono faz clicando tem de funcionar do começo ao fim.

Nada de rede nem de gasto: só rotas da API, sem rodar trabalho.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import fabrica.api as api_mod
from fabrica import campanhas
from fabrica.db import session_scope


@pytest.fixture
def api() -> TestClient:
    return TestClient(api_mod.app)


@pytest.fixture
def fila(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    enviados: list[str] = []
    monkeypatch.setattr(api_mod.runner, "submit", lambda job_id: enviados.append(job_id) or True)
    return enviados


def _projeto_com_ofertas(api: TestClient, quantas: int = 4,
                         nome: str = "Casa demo") -> tuple[str, list[str]]:  # fmt: skip
    slug = api.post("/api/projetos", json={"nome": nome}).json()["slug"]
    ids = []
    for n in range(quantas):
        criada = api.post(f"/api/projetos/{slug}/ofertas", json={
            "nome": f"Produto {n + 1}", "tipo": "produto_fisico", "preco_brl": 19.9 + n,
            "pode_dizer": [f"Faz a coisa {n + 1}"]})  # fmt: skip
        assert criada.status_code == 201, criada.text
        ids.append(criada.json()["id"])
    return slug, ids


def _campanha(api: TestClient, slug: str, oferta_id: str, **params) -> dict:
    criada = api.post(f"/api/projetos/{slug}/campanhas", json={
        "oferta_id": oferta_id, "formato": "achadinhos",
        "params": {"narracao": "sem", **params}})  # fmt: skip
    assert criada.status_code == 201, criada.text
    return criada.json()


def _lotes(campanha_id: str) -> int:
    with session_scope() as session:
        return len(campanhas.listar_lotes(session, campanha_id=campanha_id))


def test_achadinhos_sem_as_ofertas_e_recusado_ao_pedir_o_lote_com_o_que_fazer(api, fila):
    """Antes: a campanha de achadinhos criada pelo painel (uma oferta só) virava lote em
    rascunho e só falhava ao confirmar, com "campo 'produtos'" (que o painel não tem)."""
    slug, ids = _projeto_com_ofertas(api)
    campanha = _campanha(api, slug, ids[0])
    resposta = api.post(f"/api/campanhas/{campanha['id']}/lotes",
                        json={"quantidade": 1, "qualidade": "rascunho"})  # fmt: skip
    assert resposta.status_code == 400
    detalhe = resposta.json()["detail"]
    assert "de 3 a 7 produtos" in detalhe and "tem 0" in detalhe
    assert "Produtos do vídeo" in detalhe and "'produtos'" not in detalhe
    assert _lotes(campanha["id"]) == 0 and fila == []


def test_achadinhos_aceita_as_ofertas_no_lote_ou_na_campanha(api, fila):
    slug, ids = _projeto_com_ofertas(api)
    campanha = _campanha(api, slug, ids[0])
    # No lote (o que o painel manda em "Produtos do vídeo"):
    lote = api.post(f"/api/campanhas/{campanha['id']}/lotes", json={
        "quantidade": 1, "qualidade": "rascunho", "params": {"ofertas_ids": ids[:3]}})
    assert lote.status_code == 201, lote.text
    assert lote.json()["params"]["ofertas_ids"] == ids[:3]
    # Na campanha (criada pelo painel com as ofertas escolhidas):
    com_ofertas = _campanha(api, slug, ids[1], ofertas_ids=ids[1:4])
    lote2 = api.post(f"/api/campanhas/{com_ofertas['id']}/lotes", json={"quantidade": 2})
    assert lote2.status_code == 201, lote2.text
    # A lista escrita à mão (campo produtos da receita) continua valendo:
    escrita = _campanha(api, slug, ids[0], produtos="A | x | R$ 1\nB\nC")
    assert api.post(f"/api/campanhas/{escrita['id']}/lotes", json={}).status_code == 201


@pytest.mark.parametrize("quais, trecho", [
    (lambda ids: ids[:2], "tem 2"),
    (lambda ids: ids[:1] * 3, "tem 1"),  # repetida não conta duas vezes
    (lambda ids: [*ids[:2], "ofr_nao_existe"], "outro projeto ou foi apagada"),
])  # fmt: skip
def test_achadinhos_confere_quantas_e_quais_ofertas(api, fila, quais, trecho):
    slug, ids = _projeto_com_ofertas(api)
    campanha = _campanha(api, slug, ids[0])
    resposta = api.post(f"/api/campanhas/{campanha['id']}/lotes",
                        json={"params": {"ofertas_ids": quais(ids)}})  # fmt: skip
    assert resposta.status_code == 400 and trecho in resposta.json()["detail"]
    assert _lotes(campanha["id"]) == 0


def test_achadinhos_nao_aceita_oferta_de_outro_projeto(api, fila):
    slug, ids = _projeto_com_ofertas(api)
    _, de_fora = _projeto_com_ofertas(api, quantas=1, nome="Outra loja")
    campanha = _campanha(api, slug, ids[0])
    resposta = api.post(f"/api/campanhas/{campanha['id']}/lotes",
                        json={"params": {"ofertas_ids": [*ids[:2], de_fora[0]]}})  # fmt: skip
    assert resposta.status_code == 400 and "outro projeto" in resposta.json()["detail"]


def test_texto_de_tela_do_beneficio_nao_corta_no_meio_da_ideia():
    """No vídeo do quebrador de ovos, "Quebra o ovo sem deixar casca" saía "Quebra o ovo sem
    deixar…": o corte era em 5 palavras, abaixo do limite da tela (7)."""
    from fabrica import copy_loja

    oferta = copy_loja.oferta_dos_params({
        "formato": "produto_narrado", "produto": "Quebrador de ovos", "preco": "R$ 24,90",
        "beneficios": "Quebra o ovo sem deixar casca\nNão suja a mão\n"
                      "Um benefício comprido demais que passa do limite da tela"})  # fmt: skip
    for v in copy_loja.copy_por_modelo(oferta):
        assert "Quebra o ovo sem deixar casca" in v["textos_de_tela"]
        assert all(len(copy_loja.palavras(t)) <= copy_loja.TEXTO_TELA_MAX_PALAVRAS
                   for t in v["textos_de_tela"][1:])  # fmt: skip
        assert any(t.endswith("…") and t.startswith("Um benefício") for t in v["textos_de_tela"])


def test_achadinhos_mostra_o_preco_de_cada_produto_na_tela():
    """O formato promete "nome, preço e uma frase"; no vídeo de 12/12 só o nome aparecia."""
    from fabrica import copy_loja

    oferta = copy_loja.oferta_dos_params({"formato": "achadinhos", "produtos":
        "Moedor elétrico de grãos e temperos | Moe em segundos | R$ 59,90\n"
        "Quebrador de ovos | Sem casca | R$ 24,90\nToalha quente"})  # fmt: skip
    for v in copy_loja.copy_por_modelo(oferta):
        itens = v["textos_de_tela"][1:4]
        assert itens[0] == "1. Moedor elétrico de grãos – R$ 59,90"
        assert itens[1] == "2. Quebrador de ovos – R$ 24,90"
        assert itens[2] == "3. Toalha quente"  # sem preço na oferta: sem preço na tela
        assert all(len(copy_loja.palavras(t)) <= copy_loja.TEXTO_TELA_MAX_PALAVRAS for t in itens)
        copy_loja.conferir_precos(" ".join(v["textos_de_tela"]), oferta)  # preço é o da oferta


def test_video_com_material_de_terceiros_vem_marcado_no_lote(api, fila, tmp_path):
    """O dono vê no cartão do vídeo que ele é só teste (material de terceiros) ANTES de
    tentar montar a pasta; o vídeo com material próprio não leva a marca."""
    from fabrica import engine, ofertas, services
    from fabrica.db import Status
    from fabrica.media import ffmpeg

    with session_scope() as session:
        projeto = services.create_project(session, "Casa terceiros")
        slug, ids = projeto.slug, []
        for origem in ("terceiros", "proprio"):
            oferta = ofertas.criar(session, projeto, {
                "nome": f"Mop {origem}", "tipo": "produto_fisico", "preco_brl": 49.9,
                "pode_dizer": ["Limpa sem abaixar", "Seca rápido"]})  # fmt: skip
            # Durações diferentes: arquivos iguais viram o mesmo artefato no depósito.
            segundos = 4.0 if origem == "terceiros" else 4.5
            clipe = ffmpeg.synth_test_clip(tmp_path / f"{origem}.mp4", seconds=segundos, cuts=1)
            ofertas.adicionar_material(session, oferta.id, clipe, origem=origem)
            ids.append(oferta.id)
    pequeno = {"largura": 216, "altura": 384, "fps": 15}
    marcas = {}
    for origem, oferta_id in zip(("terceiros", "proprio"), ids, strict=True):
        campanha = api.post(f"/api/projetos/{slug}/campanhas", json={
            "oferta_id": oferta_id, "formato": "produto_narrado",
            "params": {"narracao": "sem", "aprovar_copy": False, **pequeno}}).json()  # fmt: skip
        lote = api.post(f"/api/campanhas/{campanha['id']}/lotes", json={
            "quantidade": 1, "confirmar": True, "teto_usd": 1}).json()  # fmt: skip
        item = lote["itens"][0]
        assert item["material_terceiros"] is None  # ainda sem vídeo
        assert engine.run_job(item["job_id"]) == Status.DONE
        marcas[origem] = api.get(f"/api/lotes/{lote['id']}").json()["itens"][0]
        pasta = api.post(f"/api/lotes/{lote['id']}/pasta").json()
        if origem == "terceiros":
            assert pasta["videos"] == []
            assert "material de terceiros" in pasta["pulados"][0]["motivo"]
        else:
            assert len(pasta["videos"]) == 1, pasta
    assert marcas["terceiros"]["material_terceiros"] is True
    assert marcas["proprio"]["material_terceiros"] is False

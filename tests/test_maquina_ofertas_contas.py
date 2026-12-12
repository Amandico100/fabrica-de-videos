"""SPEC-020 — Ofertas (com material real e origem) e contas (só cadastro). Sem rede, sem gasto."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import fabrica.api as api_mod
from fabrica import procedencia
from fabrica.db import Artifact, session_scope


def _png(path: Path, cor: tuple[int, int, int] = (200, 30, 30)) -> Path:
    """PNG 8x8 de verdade (o envio regrava a imagem com o ffmpeg)."""
    largura = altura = 8
    linhas = b"".join(b"\x00" + bytes(cor) * largura for _ in range(altura))

    def bloco(tipo: bytes, dados: bytes) -> bytes:
        return (struct.pack(">I", len(dados)) + tipo + dados
                + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF))  # fmt: skip

    cabecalho = struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", cabecalho)
                     + bloco(b"IDAT", zlib.compress(linhas)) + bloco(b"IEND", b""))  # fmt: skip
    return path


@pytest.fixture
def api() -> TestClient:
    return TestClient(api_mod.app)


@pytest.fixture
def projeto(api: TestClient) -> str:
    criado = api.post("/api/projetos", json={"nome": "Casa e Cozinha"})
    assert criado.status_code == 201, criado.text
    return criado.json()["slug"]


OFERTA = {
    "nome": "Mop giratório",
    "tipo": "produto_fisico",
    "preco_brl": 49.9,
    "links": {"tiktok": "https://exemplo.com/mop", "padrao": "https://exemplo.com/p"},
    "chamada_final": "Toca no carrinho",
    "pode_dizer": ["limpa em 2 minutos"],
    "nao_pode_dizer": ["mata 99% das bactérias"],
    "musica": {"shopee": "sem música com direito autoral"},
}


def test_oferta_crud_e_validacao(api: TestClient, projeto: str):
    criada = api.post(f"/api/projetos/{projeto}/ofertas", json=OFERTA)
    assert criada.status_code == 201, criada.text
    oferta = criada.json()
    assert oferta["id"].startswith("ofr_") and oferta["preco_brl"] == 49.9
    assert oferta["links"]["tiktok"] == "https://exemplo.com/mop"
    assert any("sem material real" in a for a in oferta["avisos"])

    assert [o["id"] for o in api.get(f"/api/projetos/{projeto}/ofertas").json()] == [oferta["id"]]
    mudada = api.patch(f"/api/ofertas/{oferta['id']}", json={"preco_brl": 39.9,
                                                             "pode_dizer": "a\nb\n"})
    assert mudada.status_code == 200, mudada.text
    assert mudada.json()["preco_brl"] == 39.9 and mudada.json()["pode_dizer"] == ["a", "b"]

    ruins = [
        ({**OFERTA, "tipo": "carro"}, "tipo de oferta inválido"),
        ({**OFERTA, "links": {"tiktok": "exemplo.com"}}, "https://"),
        ({**OFERTA, "preco_brl": "caro"}, "preço"),
        ({"tipo": "roupa"}, "falta o campo 'nome'"),
        ({**OFERTA, "senha": "x"}, "campos que a oferta não tem"),
    ]
    for corpo, trecho in ruins:
        resposta = api.post(f"/api/projetos/{projeto}/ofertas", json=corpo)
        assert resposta.status_code == 400 and trecho in resposta.json()["detail"], corpo
    assert api.get("/api/ofertas/ofr_nada").status_code == 404
    assert api.post("/api/projetos/nada/ofertas", json=OFERTA).status_code == 404


def test_material_real_guarda_origem_e_terceiros_vira_referencia(
    api: TestClient, projeto: str, tmp_path: Path
):
    oferta = api.post(f"/api/projetos/{projeto}/ofertas", json=OFERTA).json()
    url = f"/api/ofertas/{oferta['id']}/materiais"
    with _png(tmp_path / "frente.png").open("rb") as handle:
        proprio = api.post(url, files={"arquivo": ("frente.png", handle, "image/png")},
                           data={"origem": "proprio", "prova_origem": "comprei e fotografei"})
    assert proprio.status_code == 201, proprio.text
    assert proprio.json()["tipo"] == "foto" and proprio.json()["origem"] == "proprio"
    assert api.get(proprio.json()["url"]).status_code == 200

    with _png(tmp_path / "loja.png", (10, 200, 10)).open("rb") as handle:
        terceiros = api.post(url, files={"arquivo": ("loja.png", handle, "image/png")},
                             data={"origem": "terceiros"})
    assert terceiros.status_code == 201, terceiros.text
    with session_scope() as s:
        art_proprio = s.get(Artifact, proprio.json()["artefato_id"])
        art_terceiros = s.get(Artifact, terceiros.json()["artefato_id"])
        assert [o["referencia"] for o in art_proprio.meta["origens"]] == [False]
        assert [o["referencia"] for o in art_terceiros.meta["origens"]] == [True]
        # Material de terceiros nunca vai para serviço de fora; o próprio vai.
        assert procedencia.motivo_para_nao_enviar(s, art_terceiros.id, oferta["projeto_id"])
        assert procedencia.motivo_para_nao_enviar(s, art_proprio.id, oferta["projeto_id"]) is None

    detalhe = api.get(f"/api/ofertas/{oferta['id']}").json()
    assert detalhe["materiais_por_origem"] == {"proprio": 1, "terceiros": 1}
    assert any("terceiros" in a for a in detalhe["avisos"])

    with _png(tmp_path / "x.png").open("rb") as handle:
        ruim = api.post(url, files={"arquivo": ("x.png", handle, "image/png")},
                        data={"origem": "achei"})
    assert ruim.status_code == 400 and "origem" in ruim.json()["detail"]
    falso = tmp_path / "falso.mp4"
    falso.write_bytes(b"isto nao e video")
    with falso.open("rb") as handle:
        ruim = api.post(url, files={"arquivo": ("falso.mp4", handle, "video/mp4")},
                        data={"origem": "proprio"})
    assert ruim.status_code == 400 and "vídeo válido" in ruim.json()["detail"]

    apagado = api.delete(f"{url}/{terceiros.json()['id']}")
    assert apagado.status_code == 200
    assert len(api.get(f"/api/ofertas/{oferta['id']}").json()["materiais"]) == 1


def test_oferta_em_uso_so_arquiva(api: TestClient, projeto: str):
    livre = api.post(f"/api/projetos/{projeto}/ofertas", json=OFERTA).json()
    assert api.delete(f"/api/ofertas/{livre['id']}").json() == {"removida": livre["id"],
                                                                "arquivada": False}
    usada = api.post(f"/api/projetos/{projeto}/ofertas", json=OFERTA).json()
    campanha = api.post(f"/api/projetos/{projeto}/campanhas",
                        json={"oferta_id": usada["id"], "formato": "especialista"})
    assert campanha.status_code == 201, campanha.text
    assert api.delete(f"/api/ofertas/{usada['id']}").json()["arquivada"] is True
    assert api.get(f"/api/projetos/{projeto}/ofertas").json() == []
    assert len(api.get(f"/api/projetos/{projeto}/ofertas?arquivadas=true").json()) == 1


def test_trabalho_nao_aceita_oferta_vinda_do_cliente(api: TestClient, projeto: str):
    oferta = api.post(f"/api/projetos/{projeto}/ofertas", json=OFERTA).json()
    resposta = api.post("/api/trabalhos", json={
        "projeto": projeto, "receita": "criar", "iniciar": False,
        "params": {"tema": "x", "oferta": {"material": [{"artifact": "art_qualquer"}]},
                   "oferta_id": oferta["id"]},
    })  # fmt: skip
    assert resposta.status_code == 400 and "oferta" in resposta.json()["detail"]


def test_conta_so_cadastro(api: TestClient, projeto: str):
    url = f"/api/projetos/{projeto}/contas"
    criada = api.post(url, json={"rede": "TikTok", "arroba": "achados da casa", "titular": "Ana"})
    assert criada.status_code == 201, criada.text
    conta = criada.json()
    assert conta["rede"] == "tiktok" and conta["arroba"] == "@achadosdacasa"
    assert conta["limite_dia"] == 2 and conta["saude"] == "ok" and conta["avisos"] == []

    repetida = api.post(url, json={"rede": "tiktok", "arroba": "@achadosdacasa"})
    assert repetida.status_code == 400 and "já está cadastrada" in repetida.json()["detail"]
    for corpo, trecho in [
        ({"rede": "tiktok", "arroba": "@x1", "senha": "123"}, "não guarda senha"),
        ({"rede": "tiktok", "arroba": "@x1", "access_token": "abc"}, "não guarda senha"),
        ({"rede": "orkut", "arroba": "@x1"}, "rede inválida"),
        ({"rede": "tiktok", "arroba": "@x1", "limite_dia": 40}, "de 1 a 15"),
        ({"rede": "tiktok", "arroba": "@x1", "saude": "otima"}, "saúde inválida"),
    ]:
        resposta = api.post(url, json=corpo)
        assert resposta.status_code == 400 and trecho in resposta.json()["detail"], corpo

    mudada = api.patch(f"/api/contas/{conta['id']}", json={"limite_dia": 4, "saude": "atencao"})
    assert mudada.status_code == 200, mudada.text
    assert len(mudada.json()["avisos"]) == 2
    assert api.patch(f"/api/contas/{conta['id']}", json={"senha": "x"}).status_code == 400
    assert [c["id"] for c in api.get(url).json()] == [conta["id"]]

    oferta = api.post(f"/api/projetos/{projeto}/ofertas", json=OFERTA).json()
    api.post(f"/api/projetos/{projeto}/campanhas", json={
        "oferta_id": oferta["id"], "formato": "especialista", "contas": [conta["id"]]})
    em_uso = api.delete(f"/api/contas/{conta['id']}")
    assert em_uso.status_code == 409 and "campanha" in em_uso.json()["detail"]
    outra = api.post(url, json={"rede": "shopee", "arroba": "@loja"}).json()
    assert api.delete(f"/api/contas/{outra['id']}").json() == {"removida": outra["id"]}


def test_opcoes_para_os_formularios(api: TestClient):
    opcoes = api.get("/api/maquina/opcoes").json()
    assert "tiktok" in opcoes["redes"] and opcoes["saude_conta"] == ["ok", "atencao", "parada"]
    assert opcoes["origens_material"] == ["proprio", "fornecedor", "terceiros"]
    assert [q["id"] for q in opcoes["qualidades"]] == ["rascunho", "padrao", "maximo"]

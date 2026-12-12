"""Envio de gravação de fala pelo painel (POST /api/projetos/{slug}/audios).

É a porta do caminho de voz que o dono aprovou em 11/12/2026: a pessoa grava a fala e a
fábrica usa a gravação (no apresentador e na fala nova do modelar).
"""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

import fabrica.api as api_mod
from fabrica import procedencia, services
from fabrica.db import Artifact, session_scope
from fabrica.media import ffmpeg


def _fala(destino: Path, segundos: float = 3.0, *extra: str) -> Path:
    ffmpeg._ffmpeg("-f", "lavfi", "-t", f"{segundos}", "-i", "sine=frequency=330:sample_rate=44100",
                   *extra, str(destino))  # fmt: skip
    return destino


def _enviar(cliente: TestClient, slug: str, caminho: Path, tipo: str):
    with caminho.open("rb") as f:
        arquivos = {"audio": (caminho.name, f, tipo)}
        return cliente.post(f"/api/projetos/{slug}/audios", files=arquivos)


def _projeto() -> str:
    with session_scope() as session:
        return services.create_project(session, "Loja dos áudios").slug


def test_envia_gravacao_wav_e_recebe_o_codigo_do_artefato(tmp_path):
    slug = _projeto()
    cliente = TestClient(api_mod.app)
    r = _enviar(cliente, slug, _fala(tmp_path / "fala.wav"), "audio/wav")
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["artefato_id"].startswith("art_")
    assert corpo["url"] == f"/api/artefatos/{corpo['artefato_id']}"
    assert 2.5 < corpo["duracao_s"] < 3.5
    assert "aviso" in corpo and isinstance(corpo["avisos"], list)
    with session_scope() as session:
        artefato = session.get(Artifact, corpo["artefato_id"])
        assert artefato.kind == "audio"
        # entra como envio do dono (externo), nunca como referência de terceiros
        assert not procedencia.descende_de_referencia(procedencia.origens(session, artefato.id))
    tocar = cliente.get(corpo["url"])
    assert tocar.status_code == 200
    assert "attachment" not in tocar.headers.get("content-disposition", "")


def test_gravacao_do_microfone_em_webm_vira_wav(tmp_path):
    slug = _projeto()
    cliente = TestClient(api_mod.app)
    webm = _fala(tmp_path / "microfone.webm", 2.0, "-c:a", "libopus")
    r = _enviar(cliente, slug, webm, "audio/webm")
    assert r.status_code == 201, r.text
    with session_scope() as session:
        artefato = session.get(Artifact, r.json()["artefato_id"])
        assert artefato.kind == "audio" and artefato.path.endswith(".wav")


def test_recusa_o_que_nao_e_audio_e_projeto_que_nao_existe(tmp_path):
    slug = _projeto()
    cliente = TestClient(api_mod.app)
    falso = tmp_path / "pagina.html"
    falso.write_text("<html></html>", encoding="utf-8")
    r = _enviar(cliente, slug, falso, "text/html")
    assert r.status_code == 400 and "áudio" in r.json()["detail"]
    quebrado = tmp_path / "quebrado.wav"
    quebrado.write_bytes(b"isto nao e um wav")
    r = _enviar(cliente, slug, quebrado, "audio/wav")
    assert r.status_code == 400
    r = _enviar(cliente, "nao-existe", _fala(tmp_path / "ok.wav"), "audio/wav")
    assert r.status_code == 404


def test_amostra_de_voz_do_personagem_gravada_no_microfone_do_navegador(tmp_path):
    """O painel grava em .webm; a rota da voz do personagem aceita e guarda como WAV."""
    from fabrica.db import Character

    with session_scope() as session:
        projeto = services.create_project(session, "Voz pelo microfone")
        personagem = Character(project_id=projeto.id, name="Lia", bible={})
        session.add(personagem)
        session.flush()
        chr_id = personagem.id
    cliente = TestClient(api_mod.app)
    webm = _fala(tmp_path / "microfone.webm", 12.0, "-c:a", "libopus")
    with webm.open("rb") as f:
        arquivos = {"audio": (webm.name, f, "audio/webm")}
        r = cliente.post(f"/api/personagens/{chr_id}/voz", files=arquivos)
    assert r.status_code == 200, r.text
    assert cliente.get(f"/api/personagens/{chr_id}/voz").json()["tem_amostra"]
    ruim = tmp_path / "pagina.html"
    ruim.write_text("<html></html>", encoding="utf-8")
    with ruim.open("rb") as f:
        arquivos = {"audio": (ruim.name, f, "text/html")}
        r2 = cliente.post(f"/api/personagens/{chr_id}/voz", files=arquivos)
    assert r2.status_code == 400 and "áudio" in r2.json()["detail"]

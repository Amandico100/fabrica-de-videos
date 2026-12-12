"""Nano Banana Pro Edit pelo endpoint público do RunPod, dentro do motor.

Nenhum teste toca a rede: a camada de rede é trocada por um dublê (`ApiFalsa`), no formato
que a bancada viu de verdade (`output.result` + `output.cost`, prova14 e prova16).
"""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from fabrica import catalog
from fabrica.providers import get_provider, metered_ids
from fabrica.providers import runpod_endpoint_imagem as rp
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext


def _png(path: Path, largura: int = 360, altura: int = 640) -> Path:
    cabecalho = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
    path.write_bytes(cabecalho + struct.pack(">II", largura, altura) + b"\x08\x02\x00\x00\x00")
    return path


class ApiFalsa:
    def __init__(self, saldo=5.0, estado="COMPLETED", custo=0.14):
        self._saldo = saldo
        self._estado = estado
        self._custo = custo
        self.enviados: list[str] = []
        self.criados: list[dict] = []
        self.consultas = 0

    def saldo(self) -> float:
        return self._saldo

    def enviar(self, path: Path) -> str:
        self.enviados.append(path.name)
        return f"https://arquivos.exemplo/{path.name}"

    def criar(self, endpoint: str, entrada: dict) -> str:
        self.criados.append({"endpoint": endpoint, **entrada})
        return "job-123"

    def estado(self, endpoint: str, job_id: str) -> dict:
        self.consultas += 1
        if self.consultas == 1:
            return {"status": "IN_PROGRESS"}
        saida = {"result": "https://saida.exemplo/base.png"}
        if self._custo is not None:
            saida["cost"] = self._custo
        return {"status": self._estado, "output": saida, "executionTime": 56865,
                "delayTime": 4422, "error": "deu ruim" if self._estado == "FAILED" else None}

    def baixar(self, url: str, destino: Path) -> Path:
        return _png(destino, 1080, 1920)


@pytest.fixture
def sem_espera(monkeypatch):
    monkeypatch.setattr(rp, "_esperar", lambda s: None)


@pytest.fixture
def imagens(tmp_path: Path):
    return {"quadro": _png(tmp_path / "quadro.png"), "personagem": _png(tmp_path / "rosto.png"),
            "cenario": _png(tmp_path / "sala.png")}  # fmt: skip


def _ctx(tmp_path: Path, imagens: dict, **params) -> RunContext:
    return RunContext(capability=Cap.KEYFRAME, params=params, inputs=dict(imagens),
                      workdir=tmp_path / "w")  # fmt: skip


def test_registrado_pago_externo_e_no_catalogo():
    ids = {e.id: e for e in catalog.load()}
    for pid, cap in (("runpod-nanobanana-pro-quadro", Cap.KEYFRAME),
                     ("runpod-nanobanana-pro-identidade", Cap.IMAGE_EDIT_IDENTITY),
                     ("runpod-nanobanana-pro-edicao", Cap.IMAGE_EDIT)):  # fmt: skip
        provedor = get_provider(pid)
        assert provedor.metered and provedor.externo and pid in metered_ids()
        assert ids[pid].capability == cap and ids[pid].state == "candidato"
        assert ids[pid].raw["custo"]["tipo"] == "pago"


def test_pedido_rotula_as_imagens_e_pede_2k_vertical(tmp_path, imagens):
    envio = rp.RunPodNanoBananaProQuadro(api=ApiFalsa()).pedido(_ctx(tmp_path, imagens))
    assert [p.name for p in envio["arquivos"]] == ["quadro.png", "rosto.png", "sala.png"]
    campos = envio["campos"]
    assert campos["aspect_ratio"] == "9:16" and campos["resolution"] == "2k"
    assert "Image 1 — ORIGINAL VIDEO FRAME" in campos["prompt"]
    assert "SETTING / BACKGROUND" in campos["prompt"]


def test_custo_registrado_e_o_cobrado_pelo_runpod(tmp_path, imagens, sem_espera):
    api = ApiFalsa(custo=0.14)
    res = rp.RunPodNanoBananaProQuadro(api=api).run(_ctx(tmp_path, imagens, instrucao="x"))
    assert len(api.criados) == 1 and api.criados[0]["endpoint"] == "nano-banana-pro-edit"
    assert api.criados[0]["images"] == [f"https://arquivos.exemplo/{n}"
                                        for n in ("quadro.png", "rosto.png", "sala.png")]
    assert res.cost_usd == pytest.approx(0.14)
    assert res.cost_basis["custo_medido"] is True and res.cost_basis["cobrado_usd"] == 0.14
    assert res.cost_basis["pedido_runpod"] == "job-123"
    assert res.outputs["imagem"].exists() and res.evidence == "generativo"
    assert "nano-banana-pro-edit" in res.model_version


def test_sem_custo_na_resposta_fica_a_tabela(tmp_path, imagens, sem_espera):
    res = rp.RunPodNanoBananaProQuadro(api=ApiFalsa(custo=None)).run(_ctx(tmp_path, imagens))
    assert res.cost_usd == pytest.approx(0.14) and "custo_medido" not in res.cost_basis


def test_saldo_curto_recusa_antes_de_enviar(tmp_path, imagens, sem_espera):
    api = ApiFalsa(saldo=0.05)
    with pytest.raises(NotCharged, match="saldo do RunPod"):
        rp.RunPodNanoBananaProQuadro(api=api).run(_ctx(tmp_path, imagens))
    assert api.enviados == [] and api.criados == []


def test_falha_do_servico_mantem_a_reserva(tmp_path, imagens, sem_espera):
    with pytest.raises(ProviderError, match="job-123") as erro:
        rp.RunPodNanoBananaProQuadro(api=ApiFalsa(estado="FAILED")).run(_ctx(tmp_path, imagens))
    assert not isinstance(erro.value, NotCharged)


def test_estimativa_pela_tabela_sem_rede(tmp_path, imagens):
    provedor = rp.RunPodNanoBananaProQuadro(api=ApiFalsa())
    assert provedor.estimate_cost(_ctx(tmp_path, imagens))[0] == pytest.approx(0.14)
    assert provedor.estimate_cost(_ctx(tmp_path, imagens, tamanho="4k"))[0] == pytest.approx(0.24)
    with pytest.raises(NotCharged, match="não existe"):
        provedor.estimate_cost(_ctx(tmp_path, imagens, tamanho="8k"))


def test_ficha_manda_o_mestre_como_personagem(tmp_path):
    mestre = _png(tmp_path / "mestre.png")
    ctx = RunContext(capability=Cap.IMAGE_EDIT_IDENTITY, params={"prompt": "perfil"},
                     inputs={"referencia": mestre}, workdir=tmp_path / "w")  # fmt: skip
    envio = rp.RunPodNanoBananaProIdentidade(api=ApiFalsa()).pedido(ctx)
    assert [p.name for p in envio["arquivos"]] == ["mestre.png"]
    assert "exactly the one shown in Image 1" in envio["campos"]["prompt"]


def test_sem_chave_ou_gasto_desligado_nao_chama(monkeypatch):
    from fabrica.config import get_settings

    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "0")
    get_settings.cache_clear()
    with pytest.raises(NotCharged, match="desligado"):
        rp.ApiEndpointHttp()
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "2")
    monkeypatch.delenv("RUNPOD_API_KEY", raising=False)
    get_settings.cache_clear()
    with pytest.raises(NotCharged, match="RUNPOD_API_KEY"):
        rp.ApiEndpointHttp()

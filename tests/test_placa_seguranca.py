"""Furos de dinheiro da placa alugada e dos tetos (revisão de 11/12, achados P1 a P7).

Tudo contra o RunPod de mentira (`fabrica.placa.falso`) ou com a rede trocada por dublê:
nenhuma chamada sai da máquina, nenhum centavo é gasto.
"""

from __future__ import annotations

import http.client
import io
import ssl
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

import fabrica.api as api_mod
from fabrica import api_placa, cli, gastos, padroes, services
from fabrica.config import get_settings
from fabrica.db import session_scope
from fabrica.placa import sessao as sessao_mod
from fabrica.placa.falso import ApiFalsa, RelogioFalso
from fabrica.placa.sessao import (
    ApiRunPodHttp,
    ErroPlaca,
    Limites,
    Opcao,
    Sessao,
    estado_da_conta,
    limpar_sobras,
)
from fabrica.providers.base import NotCharged

UMA_OPCAO = [Opcao("NVIDIA GeForce RTX 5090", "SECURE", 1.39)]


def _limites(**kw) -> Limites:
    return Limites(teto_usd=kw.pop("teto_usd", 1.0), espera_placa_min=kw.pop("espera", 5),
                   nome=kw.pop("nome", "fabrica-motor-teste01"), **kw)  # fmt: skip


def _sessao(api: ApiFalsa, **kw) -> Sessao:
    return Sessao(api, _limites(**kw), relogio=api.relogio, dormir=api.relogio.dormir)


def _api(tmp_path: Path, nome: str = "rp", **kw) -> ApiFalsa:
    return ApiFalsa(tmp_path / nome, relogio=RelogioFalso(), **kw)


# ---------------------------------------------------------------- P1: placa fantasma


def test_p1_criacao_que_estoura_mas_liga_e_adotada_e_apagada(tmp_path: Path):
    """O pedido de criação deu erro (prazo/500) mas o RunPod ligou: a fábrica acha pelo nome,
    apaga e conta o custo. Antes: a máquina ficava cobrando sem registro."""
    api = _api(tmp_path, falhar={"criar_estoura"})
    with _sessao(api) as s:
        s.abrir()
    fantasma, boa = api.pedidos[0]["id"], api.pedidos[1]["id"]
    assert api.pods == {}
    assert fantasma in api.apagados and boa in api.apagados
    ids = [t.pod_id for t in s.tentativas]
    assert fantasma in ids and boa in ids  # a fantasma entrou na conta da sessão
    t0 = next(t for t in s.tentativas if t.pod_id == fantasma)
    assert t0.apagada and "criação deu erro" in t0.erro
    assert t0.usd_por_hora > 0 and t0.fim is not None  # conta do pedido até sumir
    assert s.conferencia["zero"] and s.aviso_de_sobra() is None


def test_p1_criacao_sem_resposta_e_conta_fora_do_ar_para_e_conta_o_pior_caso(tmp_path: Path):
    """Criação sem resposta e conta impossível de conferir: NÃO liga outra; conta o pior caso
    da que pode ter ligado e avisa para limpar."""
    api = _api(tmp_path, opcoes=list(UMA_OPCAO) + [Opcao("NVIDIA A40", "SECURE", 0.59)],
               falhar={"criar_estoura", "listar_depois_de_criar"})  # fmt: skip
    s = _sessao(api)
    with pytest.raises(ErroPlaca) as erro:
        s.abrir()
    s.fechar()
    assert len(api.pedidos) == 1  # não ligou uma segunda
    pedido = api.pedidos[0]
    preco = next(o.usd_por_hora for o in api._opcoes
                 if o.placa == pedido["placa"])  # fmt: skip
    pior = preco * (pedido["prazo_min"] + 5) / 60
    assert erro.value.custo_parcial_usd == pytest.approx(pior)
    assert "fabrica placa limpar" in str(erro.value)
    assert s.conferencia["zero"] is False
    assert "fabrica placa limpar" in (s.aviso_de_sobra() or "")


def test_p1_fechar_apaga_maquina_com_o_nome_da_sessao_que_nao_foi_registrada(tmp_path: Path):
    api = _api(tmp_path)
    s = _sessao(api)
    with s:
        s.abrir()
        # a criação de antes "falhou", mas a máquina apareceu na conta só agora
        api.pods["tardia"] = {"id": "tardia", "name": s.lim.nome, "status": "RUNNING"}
    assert "tardia" in api.apagados and api.pods == {}
    assert any(t.pod_id == "tardia" and t.apagada for t in s.tentativas)
    assert s.conferencia["zero"]


def test_p1_sobra_de_outro_nome_fabrica_vira_aviso_mesmo_sem_tentativa(tmp_path: Path):
    """Conferência final com máquina `fabrica-` na conta: `zero` falso é sobra, com aviso."""
    api = _api(tmp_path)
    s = _sessao(api)
    with s:
        s.abrir()
        api.pods["velha"] = {"id": "velha", "name": "fabrica-motor-outra", "status": "RUNNING"}
    assert "velha" in api.pods  # nunca apaga a de outro trabalho por conta própria
    assert s.conferencia["zero"] is False
    aviso = s.aviso_de_sobra() or ""
    assert "velha" in aviso and "fabrica placa limpar" in aviso


# ---------------------------------------------------------------- P2: erro cru de rede ao apagar


class _Resposta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.mark.parametrize(
    "falha",
    [
        http.client.IncompleteRead(b"{", 10),
        ssl.SSLError("EOF occurred in violation of protocol"),
        http.client.RemoteDisconnected("caiu"),
        OSError("rede caiu"),
        "json",
    ],
    ids=["incompleto", "ssl", "desconectado", "oserror", "json"],
)
def test_p2_req_converte_todo_erro_de_rede_em_erro_placa(monkeypatch, falha):
    def urlopen(req, timeout=None):
        if falha == "json":
            return _Resposta(b"{resposta cortada")
        raise falha

    monkeypatch.setattr(sessao_mod.urllib.request, "urlopen", urlopen)
    api = ApiRunPodHttp("chave-de-teste", dormir=lambda s: None)
    with pytest.raises(ErroPlaca, match="RunPod DELETE"):
        api.apagar("pod1")
    with pytest.raises(ErroPlaca):
        api.maquinas()


def test_p2_req_404_no_apagar_continua_sendo_ja_apagada(monkeypatch):
    def urlopen(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 404, "não existe", {}, io.BytesIO(b"nada"))

    monkeypatch.setattr(sessao_mod.urllib.request, "urlopen", urlopen)
    ApiRunPodHttp("chave-de-teste", dormir=lambda s: None).apagar("pod1")  # não levanta


@pytest.mark.parametrize("modo", ["apagar_incompleto", "apagar_ssl", "apagar_json"])
def test_p2_fechar_nunca_levanta_e_avisa_quando_o_apagar_quebra(tmp_path: Path, modo):
    api = _api(tmp_path)
    s = _sessao(api)
    s.abrir()
    api.falhar.add(modo)
    conferencia = s.fechar()  # antes: o erro cru escapava e a máquina ficava ligada
    assert conferencia["zero"] is False and not conferencia["minhas_apagadas"]
    assert "fabrica placa limpar" in (s.aviso_de_sobra() or "")
    assert s.custo_pior_caso_usd() > s.custo_usd()  # a presa conta no pior caso
    # a trava foi solta mesmo assim
    outra = _sessao(_api(tmp_path, "rp2"), nome="fabrica-motor-teste02")
    outra.api.pods.update(api.pods)  # a sobra continua lá: a outra recusa por causa DELA
    with pytest.raises(NotCharged, match="já existe uma placa"):
        outra.abrir()


# ---------------------------------------------------------------- P3: segunda placa com a 1ª viva


def test_p3_nao_liga_segunda_placa_com_a_primeira_ainda_viva(tmp_path: Path):
    api = _api(tmp_path, falhar={"saude", "apagar"})
    s = _sessao(api, espera=30)
    with pytest.raises(ErroPlaca, match="não liga outra") as erro:
        s.abrir()
    s.fechar()
    assert len(api.pedidos) == 1  # antes: ligava a A40 com a 5090 ainda cobrando
    t = s.tentativas[0]
    assert not t.apagada
    assert erro.value.custo_parcial_usd >= t.usd_por_hora * (t.prazo_min + 5) / 60 - 1e-9


# ---------------------------------------------------------------- P5: uma placa por vez


def test_p5_segunda_sessao_recusa_com_mensagem_clara_e_nao_liga_nada(tmp_path: Path):
    a, b = _api(tmp_path, "a"), _api(tmp_path, "b")
    s1 = _sessao(a)
    s2 = _sessao(b, nome="fabrica-motor-teste02")
    s1.abrir()
    with pytest.raises(NotCharged, match="já há um vídeo usando a placa alugada") as erro:
        s2.abrir()
    assert "nada foi cobrado" in str(erro.value) and b.pedidos == []
    s1.fechar()
    with s2:
        s2.abrir()  # o primeiro terminou: agora liga
    assert len(b.pedidos) == 1 and b.pods == {}


def test_fila_da_placa_o_segundo_espera_a_vez_sem_ligar_nada(tmp_path: Path):
    a, b = _api(tmp_path, "a"), _api(tmp_path, "b")
    s1 = _sessao(a)
    s1.abrir()
    avisos: list[str] = []
    voltas = {"n": 0}

    def dormir(segundos: float) -> None:
        b.relogio.dormir(segundos)
        voltas["n"] += 1
        if voltas["n"] <= 3:
            assert b.pedidos == []  # na fila: nada ligado
        if voltas["n"] == 3:
            s1.fechar()  # o primeiro terminou

    lim = _limites(nome="fabrica-motor-teste02", espera_fila_min=30)
    s2 = Sessao(b, lim, relogio=b.relogio, dormir=dormir, avisar=avisos.append)
    with s2:
        s2.abrir()
    assert len(b.pedidos) == 1 and b.pods == {}
    assert sum("na fila da placa" in a for a in avisos) == 1  # avisa uma vez só


def test_fila_da_placa_tem_limite_e_desiste_sem_cobrar(tmp_path: Path):
    a, b = _api(tmp_path, "a"), _api(tmp_path, "b")
    s1 = _sessao(a)
    s1.abrir()
    s2 = _sessao(b, nome="fabrica-motor-teste02", espera_fila_min=5)
    with pytest.raises(NotCharged, match="Esperou 5 min na fila") as erro:
        s2.abrir()
    assert "nada foi cobrado" in str(erro.value) and b.pedidos == []
    s1.fechar()


def test_p5_trava_de_processo_morto_ou_arquivo_que_sobrou_nao_prende(tmp_path: Path):
    pasta = get_settings().work_dir
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "placa_simulada.lock").write_bytes(b"sobrou de antes")  # arquivo velho: não trava
    s1 = _sessao(_api(tmp_path, "a"))
    s1._pegar_trava()
    s1._trava.close()  # o processo "morreu": o sistema solta a trava sozinho
    s1._trava = None
    with _sessao(_api(tmp_path, "b"), nome="fabrica-motor-teste02") as s2:
        s2.abrir()


def test_p5_abertura_recusada_solta_a_trava(tmp_path: Path):
    s1 = _sessao(_api(tmp_path, "a", saldo=0.1))
    with pytest.raises(NotCharged, match="saldo"):
        s1.abrir()  # sem `fechar()`: quem não ligou nada não segura a trava
    with _sessao(_api(tmp_path, "b"), nome="fabrica-motor-teste02") as s2:
        s2.abrir()


# ---------------------------------------------------------------- P6: volumes sem consulta


def test_p6_volumes_que_nao_deu_para_consultar_nao_viram_zero(monkeypatch):
    def req(self, metodo, caminho, corpo=None, **kw):
        if caminho == "/global-volumes":
            raise ErroPlaca("RunPod GET /global-volumes -> HTTP 500: fora do ar")
        if caminho == "/external-volumes":
            raise ErroPlaca("RunPod GET /external-volumes -> HTTP 404: não existe")
        return {"networkVolumes": []}

    monkeypatch.setattr(ApiRunPodHttp, "_req", req)
    volumes = ApiRunPodHttp("chave-de-teste").volumes()
    assert volumes == [{"tipo": "global-volumes",
                        "erro": "RunPod GET /global-volumes -> HTTP 500: fora do ar"}]  # fmt: skip


def test_p6_conferencia_final_com_volumes_sem_resposta_nao_e_zero(tmp_path: Path):
    api = _api(tmp_path, falhar={"volumes"})
    with _sessao(api) as s:
        s.abrir()
    assert s.conferencia["zero"] is False and "volumes" in s.conferencia["erro"]
    assert s.conferencia["minhas_apagadas"]
    assert "fabrica placa estado" in (s.aviso_de_sobra() or "")


# ---------------------------------------------------------------- estado e limpar


def test_estado_da_conta_mostra_sobra_da_fabrica_com_aviso(tmp_path: Path):
    api = _api(tmp_path, sobras=[{"id": "x1", "name": "fabrica-motor-abc", "status": "RUNNING"},
                                 {"id": "y1", "name": "meu-pod", "status": "RUNNING"}])  # fmt: skip
    r = estado_da_conta(api)
    assert [m["id"] for m in r["sobras_da_fabrica"]] == ["x1"]
    assert "há máquina ligada cobrando" in r["aviso"] and "fabrica placa limpar" in r["aviso"]
    assert r["zero"] is False and r["saldo_usd"] == 10.0
    vazio = estado_da_conta(_api(tmp_path, "b"))
    assert vazio["zero"] and vazio["aviso"] is None


def test_rota_de_estado_e_de_limpar_da_placa(tmp_path: Path, monkeypatch):
    api = _api(tmp_path, sobras=[{"id": "x1", "name": "fabrica-motor-abc", "status": "EXITED"},
                                 {"id": "y1", "name": "meu-pod", "status": "RUNNING"}])  # fmt: skip
    monkeypatch.setattr(api_placa, "_api_da_conta", lambda: api)
    cliente = TestClient(api_mod.app)
    estado = cliente.get("/api/placa/estado").json()
    assert estado["sobras_da_fabrica"][0]["id"] == "x1"
    assert "fabrica placa limpar" in estado["aviso"]
    limpo = cliente.post("/api/placa/limpar").json()
    assert [m["id"] for m in limpo["apagadas"]] == ["x1"] and limpo["restam"] == []
    assert list(api.pods) == ["y1"]  # nunca toca em máquina de outro nome


def test_cli_placa_limpar_apaga_todas_da_fabrica_e_diz_quais(tmp_path: Path, monkeypatch):
    api = _api(tmp_path, sobras=[{"id": "a1", "name": "fabrica-motor-1", "status": "RUNNING"},
                                 {"id": "a2", "name": "fabrica-prova21", "status": "EXITED"},
                                 {"id": "z9", "name": "meu-pod", "status": "RUNNING"}])  # fmt: skip
    monkeypatch.setattr(cli, "_api_runpod", lambda: api)
    r = CliRunner().invoke(cli.app, ["placa", "limpar"])
    assert r.exit_code == 0, r.output
    assert "a1" in r.output and "a2" in r.output and "Conferido" in r.output
    assert list(api.pods) == ["z9"]


def test_cli_placa_limpar_que_nao_consegue_apagar_diz_o_que_fazer(tmp_path: Path, monkeypatch):
    api = _api(tmp_path, falhar={"apagar_ssl"},
               sobras=[{"id": "a1", "name": "fabrica-motor-1", "status": "RUNNING"}])  # fmt: skip
    monkeypatch.setattr(cli, "_api_runpod", lambda: api)
    r = limpar_sobras(api, dormir=lambda s: None)
    assert r["restam"] == [{"id": "a1", "nome": "fabrica-motor-1"}] and r["falhas"]
    saida = CliRunner().invoke(cli.app, ["placa", "limpar"])
    assert saida.exit_code != 0 and "site do RunPod" in saida.output


def test_cli_placa_estado_avisa_sobra(tmp_path: Path, monkeypatch):
    api = _api(tmp_path, sobras=[{"id": "a1", "name": "fabrica-motor-1", "status": "RUNNING"}])
    monkeypatch.setattr(cli, "_api_runpod", lambda: api)
    r = CliRunner().invoke(cli.app, ["placa", "estado"])
    assert r.exit_code == 0, r.output
    assert "a1" in r.output and "fabrica placa limpar" in r.output


# ---------------------------------------------------------------- P4: teto zero


def test_p4_teto_zero_do_pedido_nao_vira_sem_teto(monkeypatch):
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    get_settings.cache_clear()
    juncao = padroes.juntar("rostos", {"aparencia": "x", "teto_por_video_usd": 0}, {}, None, {}, 0)
    assert juncao.teto_video == 0.0  # antes: None ("sem teto")
    with session_scope() as s:
        projeto = services.create_project(s, "Teto zero")
        for valor in (0, -1):
            pedido = {"aparencia": "x", "teto_por_video_usd": valor}
            with pytest.raises(padroes.PadroesErro, match="maior que zero"):
                padroes.preparar(s, projeto, "rostos", pedido, {}, None)
        # deixar em branco continua sendo "sem teto próprio"
        juncao = padroes.preparar(s, projeto, "rostos", {"aparencia": "x"}, {}, None)
        assert juncao.teto_video is None


def test_p4_teto_dia_zero_nos_padroes_nao_vira_sem_teto():
    juncao = padroes.juntar("rostos", {"aparencia": "x"}, {}, None, {"teto_por_dia_usd": 0}, 1)
    assert juncao.teto_dia == 0.0


def test_p4_gastos_com_teto_zero_barram_tudo(monkeypatch):
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    get_settings.cache_clear()
    job = SimpleNamespace(id="job_x", project_id="prj_x", params={},
                          padroes={"tetos": {"por_video_usd": 0, "por_dia_usd": 0}})  # fmt: skip
    assert gastos.teto_do_video(job) == 0.0 and gastos.teto_do_dia(job) == 0.0
    with session_scope() as s:
        with pytest.raises(gastos.TetoAtingido, match="maior que zero") as erro:
            gastos.autorizar(s, "pago", 0.01, ["pago"], job=job)
        assert erro.value.tipo == "video"
        job.padroes = {"tetos": {"por_dia_usd": 0}}
        with pytest.raises(gastos.TetoAtingido, match="maior que zero") as erro:
            gastos.autorizar(s, "pago", 0.01, ["pago"], job=job)
        assert erro.value.tipo == "dia_projeto"
        job.padroes = {"tetos": {}}
        assert gastos.autorizar(s, "pago", 0.01, ["pago"], job=job)["teto_usd"] == 5.0


def test_roteiros_de_voz_desligam_o_download_rapido_que_o_ambiente_nao_tem():
    """A imagem do RunPod traz HF_HUB_ENABLE_HF_TRANSFER=1; os ambientes separados (voz, narração,
    fala) não têm o pacote hf_transfer. Sem desligar, o modelo não baixa e a etapa falha (foi o
    que derrubou a voz na primeira sessão real do modelar, em 12/12/2026)."""
    from fabrica.placa.fluxo import PASTA_MAQUINA

    for nome in ("voz.sh", "vc_setup.sh", "tts.sh", "tts_setup.sh", "setup_fala.sh"):
        texto = (PASTA_MAQUINA / nome).read_text(encoding="utf-8")
        assert "HF_HUB_ENABLE_HF_TRANSFER=0" in texto, nome

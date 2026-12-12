"""Rodada 4 (redes): correções da revisão independente (R1–R11) e pedidos do painel
(selo de IA com motivo, "pode publicar" por vídeo).

Nada aqui fala com a internet nem publica: o HTTP é dublê e o transporte de verdade continua
se recusando a rodar dentro do pytest.
"""

from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta
from itertools import count
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from fabrica import services
from fabrica.db import Artifact, Attempt, Evidence, Job, Rights, Source, Status, Task, session_scope
from fabrica.integracoes import agendador, base, metricas, servico, vendas
from fabrica.integracoes.base import ConexaoFalhou, IntegracaoErro, transporte_real
from fabrica.integracoes.modelos import Publicacao, VendaAfiliado
from tests.test_integracoes import (
    Dubles,
    Resposta,
    YdlFalso,
    _conta,
    _ligar_uploadpost,
    _projeto,
    _trabalho,
    _upload_dubles,
)

_seq = count(1)


@pytest.fixture
def video(monkeypatch, tmp_path, clipe_sintetico) -> dict[str, str]:
    """O vídeo entregue de qualquer trabalho é o clipe sintético; a evidência é ajustável."""
    import shutil

    estado = {"evidencia": Evidence.GENERATIVE}
    caminho = tmp_path / "entregue.mp4"
    shutil.copy2(clipe_sintetico, caminho)
    monkeypatch.setattr(servico, "_video_do_trabalho",
                        lambda session, job: (caminho, estado["evidencia"]))
    return estado


@pytest.fixture
def ydl(monkeypatch):
    from fabrica.integracoes import publica

    paginas: dict[str, dict] = {}
    log: list[str] = []
    monkeypatch.setattr(publica, "_youtube_dl", lambda opts: YdlFalso(paginas, log))
    monkeypatch.setattr(servico, "fabricar_leitor",
                        lambda conta, config: publica.LeitorPublico(
                            conta.rede, conta.arroba, config.get("endereco_perfil"), pausa_s=0))
    return paginas, log


@pytest.fixture
def chave_upload(monkeypatch):
    monkeypatch.setenv("UPLOAD_POST_API_KEY", "chave-up-123456")


def _api() -> TestClient:
    import fabrica.api as api_mod

    return TestClient(api_mod.app)


def _postagens(rede: Dubles) -> int:
    return sum(1 for m, url, _ in rede.chamadas if m == "POST" and url.endswith("/api/upload"))


def _pedido_aprovado(project_id: str, conta_id: str) -> str:
    with session_scope() as session:
        pub = servico.pedir(session, job_id=_trabalho(project_id), conta_id=conta_id)
        servico.aprovar(session, pub.id)
        return pub.id


def _rede_que_falha(erro: Exception) -> Dubles:
    def _upload(kwargs: dict) -> Resposta:
        raise erro

    rede = _upload_dubles()
    rede.regras = [("POST", "/api/upload", _upload), *rede.regras]
    return rede


# ---------------------------------------------------------------- trabalhos "de verdade"


def _artefato(session, *, meta: dict | None = None) -> str:
    n = next(_seq)
    art = Artifact(id=f"art_teste{n:06d}", sha256=f"sha{n:061d}", kind="video",
                   path=f"x{n}.mp4", bytes=1, meta={"duration": 6.0, **(meta or {})})  # fmt: skip
    session.add(art)
    session.flush()
    return art.id


def _trabalho_real(project_id: str, etapas: list[tuple[str, str, str]], *,
                   fonte: str | None = None, entrada_de_terceiros: bool = False) -> str:
    """Trabalho pronto com etapas e tentativas de verdade no banco (chave, capacidade, rótulo).
    A última etapa ``final/...`` entrega o vídeo."""
    with session_scope() as session:
        source_id = None
        if fonte:
            src = Source(project_id=project_id, title="vídeo", origin="https://x", rights=fonte,
                         artifact_id=_artefato(session))  # fmt: skip
            session.add(src)
            session.flush()
            source_id = src.id
        job = Job(project_id=project_id, recipe="produto_narrado", status=Status.DONE,
                  source_id=source_id)  # fmt: skip
        session.add(job)
        session.flush()
        for ordem, (chave, capacidade, rotulo) in enumerate(etapas):
            entradas: dict[str, Any] = {}
            if entrada_de_terceiros and ordem == 0:
                ref = _artefato(session, meta={"origens": [
                    {"projeto": project_id, "de": "fonte", "referencia": True,
                     "evidencia": Evidence.EXTERNAL}]})  # fmt: skip
                entradas = {"video": {"artifact": ref}}
            task = Task(job_id=job.id, key=chave, order=ordem, capability=capacidade,
                        inputs=entradas, status=Status.DONE)  # fmt: skip
            session.add(task)
            session.flush()
            session.add(Attempt(task_id=task.id, number=1, provider="teste", evidence=rotulo,
                                status=Status.DONE,
                                outputs={"video": _artefato(session)}))  # fmt: skip
        session.flush()
        return job.id


MONTAGEM = [("t1/cortar", "video.cut", Evidence.DETERMINISTIC),
            ("final/montar", "video.assemble", Evidence.DETERMINISTIC)]  # fmt: skip
COM_VOZ = [("t1/voz", "audio.tts", Evidence.GENERATIVE),
           ("final/montar", "video.assemble", Evidence.DETERMINISTIC)]  # fmt: skip


# ---------------------------------------------------------------- R1: publicação dupla


def test_r1_dois_cliques_seguidos_publicam_uma_vez_so(chave_upload, video):
    project_id = _projeto()
    conta_id = _conta(limite=5)
    _ligar_uploadpost(conta_id)
    rede = _upload_dubles()
    pub_id = _pedido_aprovado(project_id, conta_id)
    primeira = servico.enviar(pub_id, transporte=rede)
    assert primeira["estado"] == "enviada"
    with pytest.raises(servico.EstadoInvalido):
        servico.enviar(pub_id, transporte=rede)
    assert _postagens(rede) == 1


def test_r1_dois_cliques_pela_api_o_segundo_leva_409(chave_upload, video, monkeypatch):
    import fabrica.api_integracoes as rotas

    project_id = _projeto()
    conta_id = _conta(limite=5)
    _ligar_uploadpost(conta_id)
    rede = _upload_dubles()
    monkeypatch.setattr(rotas, "transporte", rede)
    pub_id = _pedido_aprovado(project_id, conta_id)
    api = _api()
    assert api.post(f"/api/publicacoes/{pub_id}/enviar").status_code == 200
    segundo = api.post(f"/api/publicacoes/{pub_id}/enviar")
    assert segundo.status_code == 409 and "enviada" in segundo.json()["detail"]
    assert _postagens(rede) == 1


def test_r1_dois_cliques_ao_mesmo_tempo_publicam_uma_vez_so(chave_upload, video):
    project_id = _projeto()
    conta_id = _conta(limite=5)
    _ligar_uploadpost(conta_id)
    entrou, liberar = threading.Event(), threading.Event()

    def _upload_lento(kwargs: dict) -> Resposta:
        entrou.set()
        assert liberar.wait(10)
        return Resposta(200, {"success": True, "request_id": "req-1"})

    rede = _upload_dubles()
    rede.regras = [("POST", "/api/upload", _upload_lento), *rede.regras]
    pub_id = _pedido_aprovado(project_id, conta_id)
    resultado: dict[str, Any] = {}

    def _primeiro_clique() -> None:
        resultado["primeiro"] = servico.enviar(pub_id, transporte=rede)

    fio = threading.Thread(target=_primeiro_clique)
    fio.start()
    assert entrou.wait(10)
    with pytest.raises(servico.EstadoInvalido, match="sendo enviada"):
        servico.enviar(pub_id, transporte=rede)  # segundo clique durante o envio
    liberar.set()
    fio.join(10)
    assert resultado["primeiro"]["estado"] == "enviada"
    assert _postagens(rede) == 1


@pytest.mark.parametrize("erro", [
    ConexaoFalhou("a conexão caiu", talvez_enviado=True),
    httpx.ReadTimeout("tempo esgotado"),  # dublê que não converte: também vira "incerta"
])  # fmt: skip
def test_r1_queda_de_conexao_depois_do_envio_vira_incerta_e_nao_reenvia(chave_upload, video,
                                                                       erro):  # fmt: skip
    project_id = _projeto()
    conta_id = _conta(limite=5)
    _ligar_uploadpost(conta_id)
    rede = _rede_que_falha(erro)
    pub_id = _pedido_aprovado(project_id, conta_id)
    with pytest.raises(servico.EnvioIncerto, match="confira"):
        servico.enviar(pub_id, transporte=rede)
    with session_scope() as session:
        pub = session.get(Publicacao, pub_id)
        assert pub.estado == "incerta" and "confira" in pub.erro
    with pytest.raises(servico.EstadoInvalido):  # clicar de novo não posta outra vez
        servico.enviar(pub_id, transporte=rede)
    assert _postagens(rede) == 1
    # aparece na lista do que precisa de atenção do dono
    with session_scope() as session:
        projeto = services.get_project(session, "casa")
        assert pub_id in [p["id"] for p in servico.publicacoes_pendentes(session, projeto)]


def test_r1_recusa_clara_do_servico_vira_falhou(chave_upload, video):
    project_id = _projeto()
    conta_id = _conta(limite=5)
    _ligar_uploadpost(conta_id)
    rede = _upload_dubles()
    rede.regras = [("POST", "/api/upload", Resposta(401, {"message": "chave errada"})),
                   *rede.regras]  # fmt: skip
    pub_id = _pedido_aprovado(project_id, conta_id)
    with pytest.raises(IntegracaoErro, match="autorização"):
        servico.enviar(pub_id, transporte=rede)
    with session_scope() as session:
        assert session.get(Publicacao, pub_id).estado == "falhou"


def test_r1_incerta_so_volta_a_enviar_com_confirmacao_do_dono(chave_upload, video, monkeypatch):
    import fabrica.api_integracoes as rotas

    project_id = _projeto()
    conta_id = _conta(limite=5)
    _ligar_uploadpost(conta_id)
    pub_id = _pedido_aprovado(project_id, conta_id)
    with pytest.raises(servico.EnvioIncerto):
        servico.enviar(pub_id, transporte=_rede_que_falha(ConexaoFalhou("caiu",
                                                                         talvez_enviado=True)))
    rede = _upload_dubles()
    monkeypatch.setattr(rotas, "transporte", rede)
    api = _api()
    sem_confirmar = api.post(f"/api/publicacoes/{pub_id}/resolver", json={"acao": "reenviar"})
    assert sem_confirmar.status_code == 400 and "confirm" in sem_confirmar.json()["detail"]
    assert _postagens(rede) == 0
    ok = api.post(f"/api/publicacoes/{pub_id}/resolver",
                  json={"acao": "reenviar", "confirmo_que_nao_saiu": True})  # fmt: skip
    assert ok.status_code == 200 and ok.json()["estado"] == "enviada"
    assert _postagens(rede) == 1


def test_r1_incerta_que_saiu_vira_publicada_com_o_link(chave_upload, video):
    project_id = _projeto()
    conta_id = _conta(limite=5)
    _ligar_uploadpost(conta_id)
    pub_id = _pedido_aprovado(project_id, conta_id)
    with pytest.raises(servico.EnvioIncerto):
        servico.enviar(pub_id, transporte=_rede_que_falha(httpx.ReadTimeout("x")))
    resposta = _api().post(f"/api/publicacoes/{pub_id}/resolver", json={
        "acao": "saiu", "endereco": "https://www.tiktok.com/@achados/video/4242"})
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["estado"] == "publicada" and corpo["id_externo"] == "4242"
    nao = _api().post(f"/api/publicacoes/{pub_id}/resolver", json={"acao": "nao_saiu"})
    assert nao.status_code == 409  # já resolvida


def test_r1_envio_preso_em_enviando_vira_incerta_e_nunca_reenvia_sozinho(chave_upload, video):
    project_id = _projeto()
    conta_id = _conta(limite=5)
    _ligar_uploadpost(conta_id)
    pub_id = _pedido_aprovado(project_id, conta_id)
    with session_scope() as session:
        pub = session.get(Publicacao, pub_id)
        pub.estado = "enviando"
        pub.enviando_desde = datetime.now(UTC) - timedelta(hours=2)
    rede = _upload_dubles()
    with pytest.raises(servico.EstadoInvalido):
        servico.enviar(pub_id, transporte=rede)
    assert servico.recuperar_envios_presos() == [pub_id]
    with session_scope() as session:
        assert session.get(Publicacao, pub_id).estado == "incerta"
    assert _postagens(rede) == 0


def test_r1_transporte_converte_erro_de_conexao_e_continua_recusando_no_teste():
    def _cai(*a, **k):
        raise httpx.ReadTimeout("lento")

    def _nao_conecta(*a, **k):
        raise httpx.ConnectError("sem rede")

    with pytest.raises(ConexaoFalhou) as caiu:
        base.chamar_convertendo(_cai, "POST", "https://api.upload-post.com/api/upload")
    assert caiu.value.talvez_enviado is True and "upload-post.com" in str(caiu.value)
    with pytest.raises(ConexaoFalhou) as nao:
        base.chamar_convertendo(_nao_conecta, "GET", "https://x.com/a")
    assert nao.value.talvez_enviado is False
    with pytest.raises(IntegracaoErro) as erro_500:
        base.resposta_json(Resposta(502, {"message": "gateway"}), "O serviço")
    assert erro_500.value.talvez_enviado is True
    with pytest.raises(IntegracaoErro, match="dublê"):
        transporte_real("POST", "https://api.upload-post.com/api/upload")


# ---------------------------------------------------------------- R2: agendador


def test_r2_religar_o_agendador_nao_deixa_dois_lacos(monkeypatch):
    entrou, liberar = threading.Event(), threading.Event()
    chamadas: list[str] = []

    def _sincronizar_lento() -> list:
        chamadas.append(threading.current_thread().name)
        entrou.set()
        liberar.wait(10)
        return []

    monkeypatch.setattr(servico, "sincronizar_tudo", _sincronizar_lento)
    monkeypatch.setattr(agendador, "ESPERA_AO_DESLIGAR_S", 0.1)
    monkeypatch.setattr(agendador, "PRIMEIRA_RODADA_S", 0.05)
    try:
        agendador.ligar(1)
        assert entrou.wait(10)
        antigo = agendador._fio
        agendador.ligar(1)  # o antigo ainda está preso na sincronização
        liberar.set()
        antigo.join(5)
        assert not antigo.is_alive()  # o laço antigo terminou a rodada e saiu
        vivos = [t for t in threading.enumerate()
                 if t.name == "redes-sincronizar" and t.is_alive()]  # fmt: skip
        assert len(vivos) == 1
    finally:
        liberar.set()
        agendador.desligar()


# ---------------------------------------------------------------- R3: falha numa conta


class _LeitorQueCai:
    porta = "publica"
    suporta = frozenset({"ler", "listar"})

    def situacao(self):
        raise httpx.ConnectError("sem rede")

    def listar_videos(self, limite: int = 30):
        raise httpx.ConnectError("sem rede")

    def ler_metricas(self, enderecos):
        raise httpx.ConnectError("sem rede")


def test_r3_falha_de_rede_numa_conta_nao_para_as_outras_nem_a_tela(monkeypatch):
    from fabrica.integracoes import publica

    _projeto()
    ruim = _conta(arroba="@ruim")
    boa = _conta(arroba="@boa")

    class _LeitorBom(publica.LeitorPublico):
        def listar_videos(self, limite: int = 30):
            return [base.VideoLido("1", "https://www.tiktok.com/@boa/video/1",
                                   visualizacoes=10)]

    def _fabricar(conta, config):
        return _LeitorQueCai() if conta.arroba == "@ruim" else _LeitorBom(conta.rede, conta.arroba)

    monkeypatch.setattr(servico, "fabricar_leitor", _fabricar)
    resultado = {r["conta_id"]: r for r in servico.sincronizar_tudo()}
    assert resultado[ruim]["ok"] is False and "sem rede" in resultado[ruim]["erro"]
    assert resultado[boa]["ok"] is True and resultado[boa]["lidos"] == 1
    with session_scope() as session:
        sit = servico.situacao(session, servico.obter_conta(session, ruim), consultar=True)
    assert sit["estado"] == "com_erro" and "sem rede" in sit["mensagem"]
    assert _api().get(f"/api/contas/{ruim}/integracao").status_code == 200


# ---------------------------------------------------------------- R4: comissão


def _venda(project_id: str, pub_id: str | None, chave: str, comissao: float, situacao: str,
           estimada: bool = False) -> None:  # fmt: skip
    with session_scope() as session:
        session.add(VendaAfiliado(project_id=project_id, plataforma="shopee", chave=chave,
                                  comissao_brl=comissao, valor_brl=comissao * 10,
                                  situacao=situacao, publicacao_id=pub_id,
                                  comissao_estimada=estimada))  # fmt: skip


def test_r4_comissao_cancelada_nao_conta_e_estimada_fica_separada():
    project_id = _projeto()
    conta_id = _conta()
    with session_scope() as session:
        pub_id = servico.registrar(session, conta_id,
                                   "https://www.tiktok.com/@achados/video/71").id
    _venda(project_id, pub_id, "a", 10.0, "Concluído")
    _venda(project_id, pub_id, "b", 50.0, "Cancelado")
    _venda(project_id, pub_id, "c", 5.0, "Pendente")
    _venda(project_id, pub_id, "d", 7.0, "COMPLETED", estimada=True)
    _venda(project_id, pub_id, "e", 3.0, "CANCELLED")
    with session_scope() as session:
        item = servico.numeros_da_conta(session, servico.obter_conta(session, conta_id))[
            "publicacoes"][0]  # fmt: skip
    assert item["comissao_brl"] == 10.0  # só a concluída e paga
    assert item["comissao_estimada_brl"] == 12.0  # pendente + estimada pela plataforma
    assert item["vendas"] == 3 and item["vendas_canceladas"] == 2
    assert vendas.tipo_da_comissao("Concluído") == "confirmada"
    assert vendas.tipo_da_comissao("cancelado pelo comprador") == "cancelada"
    assert vendas.tipo_da_comissao("") == "pendente"


def test_r4_coluna_de_comissao_estimada_nao_vira_dinheiro_confirmado():
    _projeto()
    with session_scope() as session:
        projeto = services.get_project(session, "casa")
        vendas.importar_csv(session, projeto, "shopee", (
            "ID do pedido;Status do pedido;Comissão estimada\n1;Concluído;9,90\n").encode(),
            "r.csv")  # fmt: skip
        venda = session.query(VendaAfiliado).one()
        assert venda.comissao_estimada is True


def test_r4_vencedor_precisa_de_tres_videos_com_venda_e_comissao_positiva():
    pub = datetime(2026, 12, 1, tzinfo=UTC)
    serie = [(pub + timedelta(hours=72), 4000), (pub + timedelta(hours=168), 9000)]

    def _selo(comissao, mediana):
        return metricas.avaliar(visualizacoes=9000, publicado_em=pub, serie=serie,
                                mediana_conta=1000, medianas_marco={}, comissao_brl=comissao,
                                mediana_comissao_por_mil=mediana,
                                agora=pub + timedelta(days=9)).selo_7d  # fmt: skip

    assert _selo(10.0, None) == "promissor_com_venda"  # sem régua: não é "vencedor"
    assert _selo(0.0, 0.0) != "vencedor"  # R$ 0 nunca é vencedor
    assert _selo(45.0, 3.0) == "vencedor"
    assert metricas.mediana_por_mil([5.0, 1.0]) is None  # menos de 3 vídeos com venda
    assert metricas.mediana_por_mil([5.0, 1.0, 3.0]) == 3.0


def test_r4_vendas_sem_video_separam_confirmada_de_estimada():
    project_id = _projeto()
    _venda(project_id, None, "a", 4.0, "Concluído")
    _venda(project_id, None, "b", 6.0, "Pendente")
    _venda(project_id, None, "c", 9.0, "Cancelado")
    soltas = _api().get("/api/projetos/casa/numeros").json()["vendas_sem_video"]
    assert soltas == {"quantidade": 2, "comissao_brl": 4.0, "comissao_estimada_brl": 6.0}


# ---------------------------------------------------------------- R6: dia no fuso da conta


def test_r6_limite_do_dia_conta_no_horario_de_brasilia():
    project_id = _projeto()
    conta_id = _conta()
    with session_scope() as session:
        session.add(Publicacao(project_id=project_id, conta_id=conta_id, rede="tiktok",
                               estado="publicada",
                               publicado_em=datetime(2026, 12, 12, 1, 30, tzinfo=UTC)))
    with session_scope() as session:
        conta = servico.obter_conta(session, conta_id)
        # 01:30 UTC do dia 12 = 22:30 do dia 11 em Brasília
        assert servico.publicacoes_do_dia(session, conta,
                                          datetime(2026, 12, 11, 15, 0, tzinfo=UTC)) == 1
        assert servico.publicacoes_do_dia(session, conta,
                                          datetime(2026, 12, 12, 12, 0, tzinfo=UTC)) == 0


# ---------------------------------------------------------------- R9: material de terceiros


def test_r9_video_feito_de_material_de_terceiros_nunca_e_publicado(chave_upload):
    project_id = _projeto()
    conta_id = _conta(limite=5)
    de_fonte = _trabalho_real(project_id, MONTAGEM, fonte=Rights.REFERENCE)
    de_entrada = _trabalho_real(project_id, COM_VOZ, entrada_de_terceiros=True)
    proprio = _trabalho_real(project_id, COM_VOZ, fonte=Rights.OWN)
    for job in (de_fonte, de_entrada):
        with session_scope() as session, pytest.raises(servico.EstadoInvalido,
                                                       match="terceiros"):  # fmt: skip
            servico.pedir(session, job_id=job, conta_id=conta_id)
    with session_scope() as session:
        assert servico.pedir(session, job_id=proprio, conta_id=conta_id).estado == \
            "aguardando_aprovacao"  # fmt: skip
    # pedido antigo (de antes da regra) já aprovado também não sai
    _ligar_uploadpost(conta_id)
    with session_scope() as session:
        velho = Publicacao(project_id=project_id, conta_id=conta_id, rede="tiktok",
                           origem="painel", estado="aprovada", job_id=de_entrada,
                           aprovado_em=datetime.now(UTC))  # fmt: skip
        session.add(velho)
        session.flush()
        velho_id = velho.id
    rede = _upload_dubles()
    with pytest.raises(servico.EstadoInvalido, match="terceiros"):
        servico.enviar(velho_id, transporte=rede)
    assert _postagens(rede) == 0


# ---------------------------------------------------------------- R10: CSV sujo


@pytest.mark.parametrize(("texto", "esperado"), [
    ("R$ 1.500", 1500.0), ("1.049,90", 1049.9), ("52,50", 52.5), ("99.9", 99.9),
    ("1,234.56", 1234.56), ("R$ 2.000.000", 2000000.0), ("-", None), ("0.5", 0.5),
])  # fmt: skip
def test_r10_numero_do_relatorio(texto, esperado):
    assert vendas._numero(texto) == esperado


def test_r10_csv_quebrado_responde_em_portugues_e_arquivo_grande_para_cedo(monkeypatch):
    import fabrica.api_integracoes as rotas

    _projeto()
    quebrado = ("Order ID,Commission\nA1," + "9" * 200_000 + "\n").encode()
    api = _api()
    r = api.post("/api/projetos/casa/vendas/importar", data={"plataforma": "shopee"},
                 files={"arquivo": ("r.csv", quebrado, "text/csv")})  # fmt: skip
    assert r.status_code == 400 and "linha" in r.json()["detail"]
    monkeypatch.setattr(rotas, "LIMITE_ARQUIVO_VENDAS", 1000)
    grande = api.post("/api/projetos/casa/vendas/importar", data={"plataforma": "shopee"},
                      files={"arquivo": ("r.csv", b"a,b\n" + b"1,2\n" * 2000, "text/csv")})
    assert grande.status_code == 400 and "grande demais" in grande.json()["detail"]


# ---------------------------------------------------------------- R11: sincronizar junto


def test_r11_sincronizacao_ao_mesmo_tempo_responde_409():
    _projeto()
    conta_id = _conta()
    api = _api()
    with servico._trava_sincronizar:
        r = api.post(f"/api/contas/{conta_id}/sincronizar")
        assert r.status_code == 409 and "sincroniz" in r.json()["detail"]
        assert api.post("/api/integracoes/sincronizar").status_code == 409
        with pytest.raises(servico.JaSincronizando):
            servico.sincronizar_tudo()


# ---------------------------------------------------------------- B2: selo de IA com motivo


def test_b2_montagem_sem_ia_vem_sem_selo_e_diz_o_motivo():
    project_id = _projeto()
    conta_id = _conta()
    job = _trabalho_real(project_id, MONTAGEM, fonte=Rights.OWN)
    api = _api()
    pub = api.post("/api/publicacoes/pedir", json={"job_id": job, "conta_id": conta_id})
    assert pub.status_code == 201, pub.text
    corpo = pub.json()
    assert corpo["selo_ia"] is False and "montagem sem IA" in corpo["selo_ia_motivo"]
    ligado = api.post("/api/publicacoes/pedir", json={"job_id": job, "conta_id": conta_id,
                                                      "selo_ia": True}).json()
    assert ligado["selo_ia"] is True and "você" in ligado["selo_ia_motivo"]


def test_b2_video_com_voz_gerada_tem_selo_e_nao_desliga():
    project_id = _projeto()
    conta_id = _conta()
    job = _trabalho_real(project_id, COM_VOZ, fonte=Rights.OWN)
    api = _api()
    corpo = api.post("/api/publicacoes/pedir", json={"job_id": job, "conta_id": conta_id}).json()
    assert corpo["selo_ia"] is True and "IA" in corpo["selo_ia_motivo"]
    desligar = api.post("/api/publicacoes/pedir", json={"job_id": job, "conta_id": conta_id,
                                                        "selo_ia": False})
    assert desligar.status_code == 400 and "selo" in desligar.json()["detail"]


def test_b2_link_colado_de_video_de_montagem_registra_sem_selo(ydl):
    paginas, _ = ydl
    project_id = _projeto()
    conta_id = _conta()
    job = _trabalho_real(project_id, MONTAGEM, fonte=Rights.OWN)
    link = "https://www.tiktok.com/@achados/video/8001"
    paginas[link] = {"id": "8001", "webpage_url": link, "view_count": 5}
    corpo = _api().post("/api/publicacoes", json={"conta_id": conta_id, "endereco": link,
                                                  "job_id": job}).json()  # fmt: skip
    assert corpo["selo_ia"] is False and "montagem sem IA" in corpo["selo_ia_motivo"]


# ---------------------------------------------------------------- B3: pode publicar?


def test_b3_lista_do_que_pode_ser_publicado_explica_cada_recusa():
    project_id = _projeto()
    ok = _trabalho_real(project_id, COM_VOZ, fonte=Rights.OWN)
    simulado = _trabalho_real(project_id, [("final/montar", "video.assemble",
                                            Evidence.SIMULATED)])  # fmt: skip
    terceiros = _trabalho_real(project_id, MONTAGEM, fonte=Rights.REFERENCE)
    api = _api()
    sem_conta = api.get("/api/projetos/casa/publicaveis").json()
    item = next(v for v in sem_conta["videos"] if v["job_id"] == ok)
    assert item["pode_publicar"] is False and "conta" in item["motivo"]
    conta_ok = _conta(arroba="@boa", limite=1)
    parada = _conta(arroba="@parada")
    with session_scope() as session:
        servico.obter_conta(session, parada).saude = "parada"
    corpo = api.get("/api/projetos/casa/publicaveis").json()
    por_job = {v["job_id"]: v for v in corpo["videos"]}
    assert por_job[ok]["pode_publicar"] is True and por_job[ok]["selo_ia"] is True
    contas_ok = {c["conta_id"]: c for c in por_job[ok]["contas"]}
    assert contas_ok[conta_ok]["pode_publicar"] is True
    assert contas_ok[parada]["pode_publicar"] is False and "parada" in contas_ok[parada]["motivo"]
    assert por_job[simulado]["pode_publicar"] is False
    assert "SIMULADO" in por_job[simulado]["motivo"]
    assert por_job[terceiros]["pode_publicar"] is False
    assert "terceiros" in por_job[terceiros]["motivo"]
    # limite do dia: a conta boa já postou hoje
    with session_scope() as session:
        session.add(Publicacao(project_id=project_id, conta_id=conta_ok, rede="tiktok",
                               estado="publicada", publicado_em=datetime.now(UTC)))
    filtrado = api.get("/api/projetos/casa/publicaveis", params={"conta_id": conta_ok}).json()
    item = next(v for v in filtrado["videos"] if v["job_id"] == ok)
    assert item["pode_publicar"] is False and "limite" in item["motivo"]
    assert item["contas"][0]["pode_agendar"] is True

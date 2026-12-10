"""Time vermelho 3 (2026-12-10): consertos dos achados V1 a V8 e do `limiar_rosto = 0`.

Relatório: docs/specs/pareceres/2026-12-10-time-vermelho-3.md. Cada teste descreve o
comportamento SEGURO. Nada aqui usa rede, chave ou serviço pago: provedores pagos e Spaces
são falsos.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fabrica import artifacts, catalog, engine, ficha, personagens, procedencia, services
from fabrica.api import app
from fabrica.catalog import Entry
from fabrica.config import get_settings
from fabrica.db import CharacterAsset, Evidence, Job, Project, Status, session_scope
from fabrica.media import ffmpeg
from fabrica.providers import get_provider, hf_spaces, register
from fabrica.providers.base import Cap, RunContext, RunResult, limiar_pedido
from fabrica.providers.openai_texto import OpenAIJuiz
from tests.test_ficha_completa import BIBLIA, DECLARACOES, V2, _personagem_com_mestre

# ------------------------------------------------------------------ provedores falsos


class VideoPagoFalso:
    """Etapa de vídeo paga (metered) de mentira: conta quantas vezes foi chamada."""

    id = "v3-video-pago"
    metered = True
    externo = True  # todo provedor pago manda dado para fora (regra do núcleo)
    chamadas = 0

    def estimate_cost(self, ctx: RunContext):
        return 0.40, {"base": "falso"}

    def run(self, ctx: RunContext) -> RunResult:
        type(self).chamadas += 1
        out = ctx.workdir / "video.mp4"
        ffmpeg.cut(ctx.one("video"), out, start=0.0, end=1.0)
        return RunResult(outputs={"video": out}, evidence=Evidence.GENERATIVE, model="falso",
                         cost_usd=0.40, cost_basis={"base": "falso"})  # fmt: skip


class JuizDeVerdadeFalso:
    """Juiz que se apresenta como de verdade (candidato, rótulo generativo): sempre aprova."""

    id = "v3-juiz-real"

    def run(self, ctx: RunContext) -> RunResult:
        veredito = {"aprovado": True, "nota": 9.0, "limiar": float(ctx.params.get("limiar", 7)),
                    "motivo": "ok"}  # fmt: skip
        return RunResult(outputs={}, evidence=Evidence.GENERATIVE, model="falso",
                         veredito=veredito)  # fmt: skip


register(VideoPagoFalso())
register(JuizDeVerdadeFalso())
_EXTRAS = (
    Entry("v3-video-pago", Cap.REPLACE_CHARACTER, "v3-video-pago", "bancada",
          {"custo": {"tipo": "pago"}}),
    Entry("v3-juiz-real", Cap.JUDGE, "v3-juiz-real", "candidato"),
)  # fmt: skip


@pytest.fixture(autouse=True)
def catalogo_com_falsos(monkeypatch: pytest.MonkeyPatch):
    original = catalog.load
    monkeypatch.setattr(catalog, "load", lambda path=catalog.CATALOG_PATH: original(path) + _EXTRAS)
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    get_settings.cache_clear()
    VideoPagoFalso.chamadas = 0


@pytest.fixture
def api() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="module")
def foto(clipe_sintetico: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ffmpeg.frame_at(clipe_sintetico, tmp_path_factory.mktemp("v3") / "lia.png", t=1.0)


def _projeto_api(api: TestClient, clipe: Path, foto: Path) -> tuple[str, str]:
    slug = api.post("/api/projetos", json={"nome": "Vermelho"}).json()["slug"]
    with clipe.open("rb") as handle:
        fonte = api.post(f"/api/projetos/{slug}/fontes",
                         files={"arquivo": ("clipe.mp4", handle, "video/mp4")},
                         data={"direitos": "licenciado", "titulo": "Clipe"}).json()  # fmt: skip
    with foto.open("rb") as handle:
        personagem = api.post(f"/api/projetos/{slug}/personagens",
                              files={"imagem": ("lia.png", handle, "image/png")},
                              data={"nome": "Lia"}).json()  # fmt: skip
    return fonte["id"], personagem["id"]


def _criar(api: TestClient, fonte: str, personagem: str, params: dict, provedores: dict):
    return api.post("/api/trabalhos", json={
        "fonte_id": fonte, "personagem_id": personagem, "iniciar": False,
        "params": {"tomadas": [0], **params}, "provedores": provedores,
    })  # fmt: skip


SIMULADOS = {Cap.KEYFRAME: "simulado-quadro", Cap.JUDGE: "simulado-juiz",
             Cap.REPLACE_CHARACTER: "simulado-troca"}  # fmt: skip
PAGO = Cap.REPLACE_CHARACTER, "v3-video-pago"

# ------------------------------------------------------------------ V1 (alto)


def test_v1_juiz_simulado_e_limiar_zero_nao_liberam_video_pago(api, clipe_sintetico, foto):
    """Ataque do relatório: juiz de bancada + limiar 0 + vídeo pago. Recusado ao criar."""
    fonte, personagem = _projeto_api(api, clipe_sintetico, foto)
    resp = _criar(api, fonte, personagem,
                  {"juiz": "ia", "aprovar_sozinho": True, "limiar_ia": 0},
                  SIMULADOS | dict([PAGO]))  # fmt: skip
    assert resp.status_code == 400, resp.text
    detalhe = resp.json()["detail"]
    assert "nota mínima" in detalhe and "Seguir sem me esperar" in detalhe
    assert VideoPagoFalso.chamadas == 0


@pytest.mark.parametrize(
    ("params", "provedores", "trecho"),
    [
        # juiz de teste (não olha a imagem) + vídeo pago
        ({"juiz": "ia", "aprovar_sozinho": True}, SIMULADOS | dict([PAGO]),
         "juiz escolhido é de teste"),
        # juiz "de verdade", nota padrão, vídeo pago: nota mínima ainda não calibrada
        ({"juiz": "ia", "aprovar_sozinho": True},
         SIMULADOS | dict([PAGO]) | {Cap.JUDGE: "v3-juiz-real"}, "falta calibrar a nota mínima"),
        # só o rosto (não olha a qualidade) + vídeo pago
        ({"juiz": "rosto", "aprovar_sozinho": True}, SIMULADOS | dict([PAGO]), "juiz 'rosto'"),
        # portão desligado por "aprovar o quadro = não" com juiz: mesma regra
        ({"juiz": "ia", "aprovar_quadro": False},
         SIMULADOS | dict([PAGO]) | {Cap.JUDGE: "v3-juiz-real"}, "falta calibrar a nota mínima"),
        # nota mínima abaixo do padrão, mesmo com tudo de teste
        ({"juiz": "ia", "aprovar_sozinho": True, "limiar_ia": 6.9}, SIMULADOS, "nota mínima"),
        # limiar_rosto = 0 explícito: vale como pedido e é recusado para seguir sozinho
        ({"juiz": "rosto", "aprovar_sozinho": True, "limiar_rosto": 0}, SIMULADOS,
         "juiz rosto com nota mínima 0 "),
        # juiz de teste liberando vídeo "de verdade" grátis
        ({"juiz": "ia", "aprovar_sozinho": True},
         SIMULADOS | {Cap.REPLACE_CHARACTER: "hf-joyai-video-edit"}, "juiz escolhido é de teste"),
    ],
)  # fmt: skip
def test_v1_seguir_sozinho_recusado(api, clipe_sintetico, foto, params, provedores, trecho):
    fonte, personagem = _projeto_api(api, clipe_sintetico, foto)
    resp = _criar(api, fonte, personagem, params, provedores)
    assert resp.status_code == 400, resp.text
    assert trecho in resp.json()["detail"]
    assert "Desmarque 'Seguir sem me esperar'" in resp.json()["detail"]


def test_v1_simulado_seguindo_para_simulado_continua_valendo(api, clipe_sintetico, foto):
    """Painel de demonstração e passeio pelo navegador: tudo de teste segue sozinho."""
    fonte, personagem = _projeto_api(api, clipe_sintetico, foto)
    resp = _criar(api, fonte, personagem, {"juiz": "ia", "aprovar_sozinho": True}, SIMULADOS)
    assert resp.status_code == 201, resp.text
    job_id = resp.json()["id"]
    estado = engine.run_job(job_id)
    with session_scope() as session:
        tarefas = {t.key: t for t in session.get(Job, job_id).tasks}
        assert not tarefas["t000/conferir-ia"].params.get("portao_humano")
        if estado == Status.DONE:
            assert tarefas["t000/transformar"].status == Status.DONE


def test_v1_com_portao_humano_o_video_pago_continua_permitido(api, clipe_sintetico, foto):
    fonte, personagem = _projeto_api(api, clipe_sintetico, foto)
    resp = _criar(api, fonte, personagem, {"juiz": "ia"},
                  SIMULADOS | dict([PAGO]) | {Cap.JUDGE: "v3-juiz-real"})  # fmt: skip
    assert resp.status_code == 201, resp.text


def test_v1_a_trava_e_a_constante_da_spec(monkeypatch, api, clipe_sintetico, foto):
    """Com a SPEC-008 aprovada (constante ligada), juiz de verdade na nota padrão libera."""
    monkeypatch.setattr(engine, "JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO", True)
    fonte, personagem = _projeto_api(api, clipe_sintetico, foto)
    resp = _criar(api, fonte, personagem, {"juiz": "ia", "aprovar_sozinho": True},
                  SIMULADOS | dict([PAGO]) | {Cap.JUDGE: "v3-juiz-real"})  # fmt: skip
    assert resp.status_code == 201, resp.text


def test_v1_trocar_o_video_para_pago_depois_de_criar_e_barrado_na_hora_de_chamar(
    api, clipe_sintetico, foto
):
    """Criado com vídeo de teste (permitido), trocado para pago por "refazer": a trava vale de
    novo antes de chamar o provedor."""
    fonte, personagem = _projeto_api(api, clipe_sintetico, foto)
    resp = _criar(api, fonte, personagem, {"juiz": "ia", "aprovar_sozinho": True},
                  SIMULADOS | {Cap.JUDGE: "v3-juiz-real"})  # fmt: skip
    assert resp.status_code == 201, resp.text
    job_id = resp.json()["id"]
    with session_scope() as session:
        engine.redo_task(session, job_id, "t000/transformar", provider="v3-video-pago")
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        video = next(t for t in session.get(Job, job_id).tasks if t.key == "t000/transformar")
        assert video.status == Status.FAILED
        assert "falta calibrar a nota mínima" in video.last_attempt.error
    assert VideoPagoFalso.chamadas == 0


def test_limiar_zero_explicito_nao_some(tmp_path):
    """Antes, `or` tratava 0 como vazio e o limiar pedido virava o padrão sem aviso."""
    ctx = RunContext(capability=Cap.FACE_SIMILARITY, params={"limiar": 0}, inputs={},
                     workdir=tmp_path, entry={"limiar": 0.5})  # fmt: skip
    assert limiar_pedido(ctx, 0.363) == 0.0
    ctx.params = {}
    assert limiar_pedido(ctx, 0.363) == 0.5
    ctx.entry = {}
    assert limiar_pedido(ctx, 0.363) == 0.363
    ctx.params = {"limiar": ""}
    assert limiar_pedido(ctx, 0.363) == 0.363


# ------------------------------------------------------------------ V2 (médio)


def _juiz_responde(monkeypatch, nota_modelo: float, notas: dict[str, float], padrao: float):
    def chamar(self, ctx, pedido, validar):
        dados = {"nota": nota_modelo, "motivo": "parecer do modelo",
                 "por_criterio": [
                     {"criterio": c, "nota": next((v for k, v in notas.items() if c.startswith(k)),
                                                  padrao), "observacao": "x"}
                     for c in pedido["criterios"]],
                 "defeitos": []}  # fmt: skip
        return validar(dados), {}

    monkeypatch.setattr(OpenAIJuiz, "_checar", lambda self, ctx: None)
    monkeypatch.setattr(OpenAIJuiz, "_chamar", chamar)
    monkeypatch.setattr(OpenAIJuiz, "_resultado", lambda self, outputs, custo, extra: RunResult(
        outputs=outputs, evidence=Evidence.GENERATIVE, model="falso"))


def _veredito(clipe: Path, tmp_path: Path) -> dict:
    imgs = [ffmpeg.frame_at(clipe, tmp_path / f"i{i}.png", t=0.5 + i) for i in range(3)]
    ctx = RunContext(capability=Cap.JUDGE, params={"tarefa": "quadro_chave", "limiar": 7},
                     inputs={"original": imgs[0], "personagem": [imgs[1]], "imagens": [imgs[2]]},
                     workdir=tmp_path / "w", entry={})  # fmt: skip
    return OpenAIJuiz().run(ctx).veredito


def test_v2_nota_geral_alta_com_criterios_zero_reprova(monkeypatch, clipe_sintetico, tmp_path):
    _juiz_responde(monkeypatch, 9.0, {}, padrao=0)
    v = _veredito(clipe_sintetico, tmp_path)
    assert v["aprovado"] is False and v["nota"] == 0 and v["nota_modelo"] == 9.0


def test_v2_dentes_abaixo_do_limiar_reprova_mesmo_com_media_alta(
    monkeypatch, clipe_sintetico, tmp_path
):
    _juiz_responde(monkeypatch, 9.0, {"dentes": 5}, padrao=9)
    v = _veredito(clipe_sintetico, tmp_path)
    assert v["aprovado"] is False and v["nota"] == 5
    assert "dentes" in v["motivo"] and v["criterios_reprovados"]


def test_v2_mesma_pessoa_abaixo_do_limiar_reprova(monkeypatch, clipe_sintetico, tmp_path):
    _juiz_responde(monkeypatch, 9.5, {"mesma pessoa": 6}, padrao=10)
    v = _veredito(clipe_sintetico, tmp_path)
    assert v["aprovado"] is False and "mesma pessoa" in v["motivo"]


def test_v2_a_nota_geral_do_modelo_so_pode_baixar(monkeypatch, clipe_sintetico, tmp_path):
    # geral baixa com critérios altos: vale a mais baixa (conservador)
    _juiz_responde(monkeypatch, 3.0, {}, padrao=8)
    v = _veredito(clipe_sintetico, tmp_path)
    assert v["aprovado"] is False and v["nota"] == 3 and v["nota_modelo"] == 3.0
    # geral alta com critérios no limite: vale a calculada, não a do modelo
    _juiz_responde(monkeypatch, 10.0, {}, padrao=7)
    v = _veredito(clipe_sintetico, tmp_path)
    assert v["aprovado"] is True and v["nota"] == 7 and v["nota_modelo"] == 10.0


def test_criterio_muito_abaixo_do_minimo_reprova_mesmo_com_media_boa(
    monkeypatch, clipe_sintetico, tmp_path
):
    # prova job_ced28a89fc61: boca 4,2 com média 7,2 não pode aprovar (piso = mínimo - 2)
    _juiz_responde(monkeypatch, 8.0, {"boca": 4.2}, padrao=8)
    v = _veredito(clipe_sintetico, tmp_path)
    assert v["aprovado"] is False and "piso 5" in v["motivo"] and "boca" in v["motivo"]
    _juiz_responde(monkeypatch, 8.0, {"boca": 5.5}, padrao=8)  # acima do piso: passa
    assert _veredito(clipe_sintetico, tmp_path)["aprovado"] is True


# ------------------------------------------------------------------ V3 (médio)


def _artefato_de_outro_projeto(clipe: Path, tmp_path: Path) -> str:
    imagem = ffmpeg.frame_at(clipe, tmp_path / "alheia.png", t=2.0)
    with session_scope() as session:
        outro = services.create_project(session, "Outro projeto")
        alheia = artifacts.put_file(session, imagem)
        procedencia.registrar_envio(session, alheia, outro.id)
        return alheia.id


def test_v3_ficha_pela_api_de_trabalhos_e_recusada(api, clipe_sintetico, tmp_path):
    project_id, character_id = _personagem_com_mestre()
    alheia = _artefato_de_outro_projeto(clipe_sintetico, tmp_path)
    with session_scope() as session:
        slug = session.get(Project, project_id).slug
    for receita in ("ficha", "rostos"):
        resp = api.post("/api/trabalhos", json={
            "projeto": slug, "personagem_id": character_id, "receita": receita,
            "iniciar": False,
            "params": {"tamanho": "completa", "papeis": ["corpo_costas"], "corpo_mestre": alheia,
                       "biblia_pedido": {"dentes": "d" * 5000}},
            "provedores": {Cap.IMAGE_EDIT_IDENTITY: "simulado"},
        })  # fmt: skip
        assert resp.status_code == 400 and "personagem" in resp.json()["detail"], resp.text


@pytest.mark.parametrize("campo", ["corpo_mestre", "biblia_pedido", "ficha_versao_base",
                                   "personagem_id"])  # fmt: skip
def test_v3_campos_internos_da_ficha_nunca_vem_do_cliente(api, clipe_sintetico, foto, campo):
    fonte, personagem = _projeto_api(api, clipe_sintetico, foto)
    resp = _criar(api, fonte, personagem, {campo: "qualquer"}, {Cap.KEYFRAME: "simulado"})
    assert resp.status_code == 400 and campo in resp.json()["detail"]


def test_v3_etapa_local_nao_lava_arquivo_de_outro_projeto(clipe_sintetico, tmp_path):
    """Pelo motor, sem a API: a imagem de outro projeto não entra nem em provedor local."""
    project_id, character_id = _personagem_com_mestre()
    alheia = _artefato_de_outro_projeto(clipe_sintetico, tmp_path)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        mestre = personagens.ficha_do_personagem(character)[ficha.MESTRE]
        job_id = engine.create_job(
            session, project_id=project_id, source_id=None, recipe_id="ficha",
            params={"personagem_id": character_id, "ficha": {ficha.MESTRE: mestre},
                    "tamanho": "completa", "papeis": ["corpo_costas"], "corpo_mestre": alheia},
            provider_overrides={Cap.IMAGE_EDIT_IDENTITY: "simulado"},
        ).id  # fmt: skip
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        gerar = next(t for t in session.get(Job, job_id).tasks if t.key.endswith("/gerar"))
        assert "outro projeto" in gerar.last_attempt.error
        assert gerar.last_good_attempt is None


def test_v3_aprovar_ficha_confere_que_o_corpo_e_deste_personagem(clipe_sintetico, tmp_path):
    project_id, character_id = _personagem_com_mestre()
    imagem = ffmpeg.frame_at(clipe_sintetico, tmp_path / "quadro.png", t=2.0)
    with session_scope() as session:
        do_projeto = artifacts.put_file(session, imagem)
        procedencia.registrar_envio(session, do_projeto, project_id)  # deste projeto, sem ser corpo
        character = personagens.get_character(session, character_id)
        mestre = personagens.ficha_do_personagem(character)[ficha.MESTRE]
        job_id = engine.create_job(
            session, project_id=project_id, source_id=None, recipe_id="ficha",
            params={"personagem_id": character_id, "ficha": {ficha.MESTRE: mestre},
                    "tamanho": "completa", "papeis": ["corpo_costas"],
                    "corpo_mestre": do_projeto.id, "ficha_versao_base": 0},
            provider_overrides={Cap.IMAGE_EDIT_IDENTITY: "simulado"},
        ).id  # fmt: skip
    engine.run_job(job_id)
    with session_scope() as session:
        engine.approve_task(session, job_id)
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        with pytest.raises(services.ServiceError, match="não é um corpo-mestre deste personagem"):
            personagens.aprovar_ficha(session, character, job_id)


# ------------------------------------------------------------------ V4 (médio)


def test_v4_joyai_recusa_tomada_acima_de_4s_pelo_motor(monkeypatch, tmp_path):
    """Tomada de 5,5 s: antes ia "parcial" (1,5 s congelados) sem aviso. Agora falha com o
    que fazer, e nada sai para o Space."""
    pedidos: list[dict] = []

    class Cliente:
        def submit(self, **kw):  # pragma: no cover - não pode ser chamado
            pedidos.append(kw)
            raise AssertionError("o Space não devia ser chamado")

    monkeypatch.setattr(hf_spaces, "_client", lambda space: Cliente())
    monkeypatch.setattr(hf_spaces, "_file", lambda path: str(path))
    clipe = ffmpeg.synth_test_clip(tmp_path / "longo.mp4", seconds=5.5, cuts=0)
    imagem = ffmpeg.frame_at(clipe, tmp_path / "personagem.png", t=3.0)
    with session_scope() as session:
        project = services.create_project(session, "JoyAI parcial")
        source = services.import_source(session, project, clipe, rights="licenciado")
        personagem = artifacts.put_file(session, imagem)
        procedencia.registrar_envio(session, personagem, project.id, de="teste")
        job_id = engine.create_job(
            session, project_id=project.id, source_id=source.id, recipe_id="modelar",
            params={"tomadas": [0], "referencia_artifact": personagem.id, "aprovar_quadro": False},
            provider_overrides={Cap.KEYFRAME: "simulado",
                                Cap.REPLACE_CHARACTER: "hf-joyai-video-edit"},
        ).id  # fmt: skip
    assert engine.run_job(job_id) == Status.FAILED
    assert pedidos == []
    with session_scope() as session:
        video = next(t for t in session.get(Job, job_id).tasks if t.key == "t000/transformar")
        assert "Reimporte" in video.last_attempt.error and "4 s" in video.last_attempt.error


# ------------------------------------------------------------------ V5 (médio)


class ClienteGradioFalso:
    criados: list[dict] = []

    def __init__(self, space, **kwargs):
        type(self).criados.append({"space": space, **kwargs})


@pytest.fixture
def com_token(monkeypatch: pytest.MonkeyPatch):
    import gradio_client

    monkeypatch.setenv("HF_TOKEN", "hf_teste_falso_v3")
    get_settings.cache_clear()
    ClienteGradioFalso.criados = []
    monkeypatch.setattr(gradio_client, "Client", ClienteGradioFalso)


@pytest.mark.parametrize("space", ["black-forest-labs/FLUX.2-klein-4B", "Tongyi-MAI/Z-Image-Turbo",
                                   "hugging-apps/jdopensource-joyai-video-edit"])  # fmt: skip
def test_v5_token_so_vai_para_spaces_oficiais(com_token, space):
    hf_spaces._client(space)
    assert ClienteGradioFalso.criados[-1].get("token") == "hf_teste_falso_v3"
    assert hf_spaces._conta(space) == {"space": space, "token_hf": "com token"}


@pytest.mark.parametrize("space", ["alexnasa/Wan2.2-Animate-ZEROGPU",
                                   "Spider-8251/jdopensource-joyai-video-edit"])  # fmt: skip
def test_v5_space_de_terceiro_vai_sem_token(com_token, space):
    hf_spaces._client(space)
    assert "token" not in ClienteGradioFalso.criados[-1]
    assert hf_spaces._conta(space)["token_hf"] == "sem token (anônimo)"
    erro = hf_spaces._explain(space, RuntimeError("You have exceeded your free GPU quota"))
    texto = str(erro)
    assert "Este Space é de terceiros" in texto and "token do tipo Read" in texto
    assert "FABRICA_HF_SPACES_COM_TOKEN" in texto and "hf_teste_falso_v3" not in texto


def test_v5_lista_configuravel_libera_o_token(com_token, monkeypatch):
    monkeypatch.setenv("FABRICA_HF_SPACES_COM_TOKEN", "Spider-8251/jdopensource-joyai-video-edit")
    get_settings.cache_clear()
    hf_spaces._client("spider-8251/JDOPENSOURCE-joyai-video-edit")  # maiúsculas não importam
    assert ClienteGradioFalso.criados[-1].get("token") == "hf_teste_falso_v3"
    hf_spaces._client("black-forest-labs/FLUX.2-klein-4B")  # fora da lista nova: sem token
    assert "token" not in ClienteGradioFalso.criados[-1]


def test_v5_mensagem_nao_sugere_mais_a_copia_de_terceiro():
    erro = hf_spaces._explain_joyai(
        "x/y", RuntimeError("The upstream Gradio app has raised an exception")
    )
    assert "Spider-8251" not in str(erro)
    entrada = next(e for e in catalog.load() if e.id == "hf-wan22-animate")
    assert "FABRICA_HF_SPACES_COM_TOKEN" in entrada.raw["observacao"]


def test_v5_space_e_token_ficam_gravados_no_custo(
    com_token, monkeypatch, clipe_sintetico, tmp_path
):
    class Cliente:
        def submit(self, **kw):
            class Pedido:
                def result(self, timeout=None):
                    origem = Path(kw["video_path"])
                    saida = origem.parent / "saida.mp4"
                    ffmpeg.cut(origem, saida, start=0.0, end=1.0)
                    return (str(origem), {"video": str(saida)}, "**done**")

            return Pedido()

    monkeypatch.setattr(hf_spaces, "_client", lambda space: Cliente())
    monkeypatch.setattr(hf_spaces, "_file", lambda path: str(path))
    video = ffmpeg.cut(clipe_sintetico, tmp_path / "curto.mp4", start=0.0, end=2.0)
    workdir = tmp_path / "w"
    workdir.mkdir()
    quadro = ffmpeg.frame_at(video, tmp_path / "q.png", t=0.5)
    ctx = RunContext(capability=Cap.REPLACE_CHARACTER, params={}, workdir=workdir,
                     inputs={"video": video, "quadro": quadro})  # fmt: skip
    basis = get_provider("hf-joyai-video-edit").run(ctx).cost_basis
    assert basis["space"] == "hugging-apps/jdopensource-joyai-video-edit"
    assert basis["token_hf"] == "com token"


# ------------------------------------------------------------------ V6 (baixo)


def _ficha_pronta(character_id: str, **kw) -> str:
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        job_id = personagens.criar_ficha(session, character, tamanho="completa",
                                         provedor="simulado", **kw).id  # fmt: skip
    engine.run_job(job_id)
    with session_scope() as session:
        engine.approve_task(session, job_id)
    assert engine.run_job(job_id) == Status.DONE
    return job_id


def test_v6_rascunho_antigo_nao_sobrescreve_versao_mais_nova():
    _, character_id = _personagem_com_mestre()
    a = _ficha_pronta(character_id, grupos=["dentes"])
    b = _ficha_pronta(character_id, grupos=["dentes"], semente=7777)
    with session_scope() as session:
        personagens.aprovar_ficha(session, personagens.get_character(session, character_id), a)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        with pytest.raises(services.ServiceError, match="feita sobre a versão 0.*versão 1"):
            personagens.aprovar_ficha(session, character, b)
        assert personagens.versao_da_ficha(character) == 1


def test_v6_refazer_no_mesmo_trabalho_e_aprovar_de_novo_continua_valendo():
    _, character_id = _personagem_com_mestre()
    a = _ficha_pronta(character_id, grupos=["dentes"])
    with session_scope() as session:
        personagens.aprovar_ficha(session, personagens.get_character(session, character_id), a)
        gerar = next(t for t in session.get(Job, a).tasks
                     if t.capability == Cap.IMAGE_EDIT_IDENTITY)  # fmt: skip
        engine.redo_task(session, a, gerar.key, note="dentes mais retos")
    engine.run_job(a)
    with session_scope() as session:
        engine.approve_task(session, a)
    assert engine.run_job(a) == Status.DONE
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        personagens.aprovar_ficha(session, character, a)
        assert personagens.versao_da_ficha(character) == 2


# ------------------------------------------------------------------ V7 (baixo)


def test_v7_nota_simulada_nao_conta_como_conferida_pelo_medidor():
    _, character_id = _personagem_com_mestre()
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        job_id = personagens.criar_ficha(session, character, papeis=["tres_quartos_esq"],
                                         provedor="simulado").id  # fmt: skip
    for _ in range(6):
        if engine.run_job(job_id) == Status.DONE:
            break
        with session_scope() as session:
            for t in engine.waiting_approval(session.get(Job, job_id)):
                engine.approve_task(session, job_id, t.key)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        criadas = personagens.aprovar_ficha(session, character, job_id)
        assert criadas[0].meta["nota_simulada"] is True
        resumo = personagens.resumo_da_ficha(character)
    assert resumo["conferencia"]["medidor"] == 0
    assert resumo["conferencia"]["simulada"] == 1


def test_v7_reprovada_aceita_fica_a_parte(clipe_sintetico, tmp_path):
    _, character_id = _personagem_com_mestre()
    imagem = ffmpeg.frame_at(clipe_sintetico, tmp_path / "perfil.png", t=1.0)
    casos = {
        "perfil_esq": {"conferido_por": "medidor", "estado": "aprovada", "nota_simulada": False},
        "perfil_dir": {"conferido_por": "medidor", "estado": "reprovada",
                       "aceita_pelo_fundador": True, "nota_simulada": False},
        "nuca": {"conferido_por": "juiz_ia", "estado": "reprovada",
                 "aceita_pelo_fundador": True, "nota_simulada": False},
    }  # fmt: skip
    with session_scope() as session:
        artefato = artifacts.put_file(session, imagem)
        for papel, meta in casos.items():
            session.add(CharacterAsset(character_id=character_id, role=papel,
                                       artifact_id=artefato.id, meta=meta))  # fmt: skip
        session.flush()
        character = personagens.get_character(session, character_id)
        session.refresh(character)
        conferencia = personagens.resumo_da_ficha(character)["conferencia"]
    assert conferencia["medidor"] == 1 and conferencia["juiz_ia"] == 0
    assert conferencia["reprovada_aceita"] == 2


# ------------------------------------------------------------------ V8 (baixo)


@pytest.mark.parametrize(
    ("extra", "trecho"),
    [
        ({"tracos_a_ignorar": [f"t{i}" for i in range(ficha.TRACOS_MAX_ITENS + 1)]}, "itens"),
        ({"tracos_a_ignorar": ["t" * (ficha.TRACO_MAX + 1)]}, "cada traço"),
        ({"tracos_a_ignorar": ["t" * 150] * 5}, "somados"),
        ({"guarda_roupa": [{"nome": "x", "descricao": "d" * (ficha.TEXTO_MAX + 1)}]},
         "descrição de cada roupa"),
        ({"guarda_roupa": [{"nome": "n" * (ficha.ROUPA_NOME_MAX + 1), "descricao": "d"}]},
         "nome de cada roupa"),
        ({"guarda_roupa": [{"nome": f"r{i}", "descricao": "d"}
                           for i in range(ficha.GUARDA_ROUPA_MAX_ITENS + 1)]}, "até 30 roupas"),
    ],
)  # fmt: skip
def test_v8_tracos_e_guarda_roupa_tem_teto(extra, trecho):
    erros = ficha.validar_biblia(BIBLIA | V2 | DECLARACOES | extra)
    assert any(trecho in e for e in erros), erros


def test_v8_biblia_normal_continua_valida():
    assert ficha.validar_biblia(BIBLIA | V2 | DECLARACOES) == []

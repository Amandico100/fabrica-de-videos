"""Formatos de loja: copy (3 variações, conferência), planos de montagem e receitas
`produto_narrado`, `achadinhos` e `copy_loja`.

Nada aqui usa rede: a IA da copy e a voz são falsas; a montagem é o ffmpeg de verdade, em
resolução pequena para rodar rápido.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from fabrica import artifacts, catalog, copy_loja, engine, services
from fabrica.catalog import Entry
from fabrica.db import Artifact, Evidence, Job, Rights, Status, session_scope
from fabrica.media import audio, ffmpeg
from fabrica.media import montagem_produto as mp
from fabrica.providers import get_provider, register
from fabrica.providers.base import Cap, NotCharged, RunContext, RunResult

PEQUENO = {"largura": 216, "altura": 384, "fps": 15}
OFERTA = {
    "produto": "Separador de ovos de silicone",
    "nome_curto": "separador de ovos",
    "beneficios": "Separa a gema sem sujeira\nCabe em qualquer gaveta\nVai na lava-louças",
    "preco": "R$ 19,90",
}
PRODUTOS = (
    "Mini processador | pica alho em segundos\nEspremedor de limão\n"
    "Abridor de potes | abre fácil | R$ 9,90"
)


class VozFalsa:
    """Tom com tempo por palavra (0,3 s por palavra) — como a do test_criar."""

    id = "voz-falsa-loja"
    textos: list[str] = []

    def run(self, ctx: RunContext) -> RunResult:
        texto = audio.texto_para_falar(ctx.params, ctx.inputs)
        type(self).textos.append(texto)
        palavras, t = [], 0.1
        for palavra in texto.split():
            palavras.append({"inicio": round(t, 3), "fim": round(t + 0.25, 3), "palavra": palavra})
            t += 0.3 + (0.3 if palavra.endswith(".") else 0.0)
        duracao = round(t + 0.2, 3)
        fala = ctx.workdir / "fala.wav"
        ffmpeg._ffmpeg("-f", "lavfi", "-i", f"sine=frequency=800:sample_rate=44100:duration="
                       f"{duracao}", str(fala))  # fmt: skip
        transcricao = audio.montar_transcricao(
            palavras, duracao_total=duracao, idioma="pt", tempos="medidos", fonte="falsa"
        )
        arquivo = ctx.workdir / "transcricao.json"
        arquivo.write_text(json.dumps(transcricao, ensure_ascii=False), encoding="utf-8")
        return RunResult(outputs={"audio": fala, "transcricao": arquivo},
                         evidence=Evidence.SIMULATED, model="falso")  # fmt: skip


register(VozFalsa())
_EXTRAS = (Entry("voz-falsa-loja", Cap.SPEECH, "voz-falsa-loja", "bancada"),)


@pytest.fixture(autouse=True)
def catalogo_com_voz_falsa(monkeypatch: pytest.MonkeyPatch):
    original = catalog.load
    monkeypatch.setattr(catalog, "load", lambda path=catalog.CATALOG_PATH: original(path) + _EXTRAS)
    VozFalsa.textos = []


def _oferta(**extra) -> dict:
    return copy_loja.oferta_dos_params({"formato": "produto_narrado", **OFERTA, **extra})


def _modelo(oferta: dict) -> list[dict]:
    return copy_loja.validar_copy({"variacoes": copy_loja.copy_por_modelo(oferta)}, oferta,
                                  faixa_s=None, conferir_numeros=False)  # fmt: skip


# ------------------------------------------------------------------ copy


def test_copy_por_modelo_da_3_variacoes_diferentes_e_com_publi():
    variacoes = _modelo(_oferta())
    assert len(variacoes) == 3
    assert len({v["tipo_gancho"] for v in variacoes}) == 3
    assert len({v["gancho_tela"] for v in variacoes}) == 3
    assert len({v["falas"][0] for v in variacoes}) == 3
    for v in variacoes:
        assert len(copy_loja.palavras(v["gancho_tela"])) <= copy_loja.GANCHO_MAX_PALAVRAS
        assert v["textos_de_tela"][0] == v["gancho_tela"]
        assert len(v["textos_de_tela"]) == len(v["falas"])
        assert "#publi" in v["hashtags"]
        assert v["narracao"] == " ".join(v["falas"])
    assert "19,90" in variacoes[0]["gancho_tela"]  # com preço, o 1º gancho é de preço


def test_copy_por_modelo_achadinhos_tem_uma_fala_por_produto():
    oferta = copy_loja.oferta_dos_params({"formato": "achadinhos", "produtos": PRODUTOS,
                                          "tema": "de cozinha"})  # fmt: skip
    assert [i["nome"] for i in oferta["itens"]] == [
        "Mini processador", "Espremedor de limão", "Abridor de potes"]  # fmt: skip
    assert oferta["itens"][2]["preco"] == "R$ 9,90"
    for v in _modelo(oferta):
        assert len(v["falas"]) == 5  # abertura + 3 produtos + chamada
        assert v["textos_de_tela"][1].startswith("1. ")
        assert v["falas"][3].startswith("Número 3")


def _var(**troca) -> dict:
    base = {"tipo_gancho": "preco", "gancho_tela": "SIM, custou só R$ 19,90",
            "falas": ["Sim, custou só 19,90.", "Separa a gema sem sujeira.", "Toque no carrinho."],
            "textos_de_tela": ["x", "Sem sujeira", "Toque no carrinho"],
            "chamada_final": "Toque no carrinho", "legenda_post": "Achado da cozinha.",
            "hashtags": ["#cozinha", "achadinhos", "#casa"]}  # fmt: skip
    return base | troca


@pytest.mark.parametrize(
    ("troca", "motivo"),
    [
        ({"falas": ["Resultado garantido.", "b.", "c."]}, "garantido"),
        ({"falas": ["Cura a dor nas costas.", "b.", "c."]}, "cura"),
        ({"falas": ["Minhas clientes amaram.", "b.", "c."]}, "inventado"),
        ({"falas": ["Esgotou 3000 vezes.", "b.", "c."]}, "número"),
        ({"gancho_tela": "um dois três quatro cinco seis sete oito nove"}, "palavras"),
        ({"textos_de_tela": ["x", "y"]}, "um texto de tela por fala"),
        ({"hashtags": ["#a"]}, "hashtags"),
        ({"chamada_final": ""}, "chamada"),
    ],
)
def test_conferencia_recusa_copy_fora_das_regras(troca, motivo):
    with pytest.raises(copy_loja.CopyInvalida, match=motivo):
        copy_loja.validar_variacao(_var(**troca), _oferta(), faixa_s=None)


def test_conferencia_normaliza_hashtags_e_aceita_numeros_da_oferta():
    v = copy_loja.validar_variacao(_var(), _oferta(), faixa_s=None)
    assert v["hashtags"] == ["#cozinha", "#achadinhos", "#casa", "#publi"]
    assert v["textos_de_tela"][0] == v["gancho_tela"]
    # contagens até 10 valem sem fonte ("3 motivos")
    assert copy_loja.numeros_sem_fonte("3 motivos por 19,90", "R$ 19,90") == []
    assert copy_loja.numeros_sem_fonte("por 29,90", "R$ 19,90") == ["29,90"]


def test_conferencia_exige_tipos_e_ganchos_diferentes_entre_variacoes():
    oferta = _oferta()
    iguais = {"variacoes": [_var(), _var(), _var()]}
    with pytest.raises(copy_loja.CopyInvalida, match="tipos de gancho diferentes"):
        copy_loja.validar_copy(iguais, oferta, faixa_s=None)
    with pytest.raises(copy_loja.CopyInvalida, match="exatamente 3"):
        copy_loja.validar_copy({"variacoes": [_var()]}, oferta, faixa_s=None)


def test_oferta_com_erros_claros():
    with pytest.raises(NotCharged, match="nome do produto"):
        copy_loja.oferta_dos_params({"formato": "produto_narrado"})
    with pytest.raises(NotCharged, match="3 a 7 produtos"):
        copy_loja.oferta_dos_params({"formato": "achadinhos", "produtos": "a\nb"})
    with pytest.raises(NotCharged, match="formato"):
        copy_loja.oferta_dos_params({"formato": "xx", "produto": "a"})


def _ctx(tmp_path: Path, provedor: str = "copy-modelo", **params) -> RunContext:
    return RunContext(capability=Cap.COPY, params={"formato": "produto_narrado", **OFERTA,
                                                     **params},
                      inputs={}, workdir=tmp_path / provedor)  # fmt: skip


def test_provedor_modelo_grava_roteiro_legivel_copy_e_falas(tmp_path):
    resultado = get_provider("copy-modelo").run(_ctx(tmp_path))
    assert resultado.evidence == Evidence.DETERMINISTIC and resultado.cost_usd == 0
    assert set(resultado.outputs) == {"roteiro", "copy", "fala1", "fala2", "fala3"}
    roteiro = json.loads(resultado.outputs["roteiro"].read_text(encoding="utf-8"))
    primeira = roteiro["cenas"][0]
    assert primeira["numero"] == "1.1" and primeira["descricao_visual"] == ""
    assert primeira["fala"].startswith("Variação 1 (gancho ")
    assert any(c["numero"] == "3.P" and "#publi" in c["fala"] for c in roteiro["cenas"])
    copy = json.loads(resultado.outputs["copy"].read_text(encoding="utf-8"))
    assert copy["origem"] == "modelo pronto (sem IA)" and len(copy["variacoes"]) == 3
    fala2 = json.loads(resultado.outputs["fala2"].read_text(encoding="utf-8"))
    assert fala2["texto"] == copy["variacoes"][1]["narracao"]


def test_copy_do_dono_nao_chama_ia_e_e_conferida(tmp_path):
    pronta = "Olha o que eu achei\nSepara a gema sem sujeira\nToque no carrinho"
    provedor = get_provider("openai-copy")
    ctx = _ctx(tmp_path, "openai-copy", copy_pronta=pronta)
    assert provedor.estimate_cost(ctx)[0] == 0.0  # nada é pedido à IA
    resultado = provedor.run(ctx)
    assert resultado.evidence == Evidence.EXTERNAL and resultado.cost_usd == 0
    copy = json.loads(resultado.outputs["copy"].read_text(encoding="utf-8"))
    assert copy["origem"] == "escrita pelo dono" and len(copy["variacoes"]) == 1
    assert copy["variacoes"][0]["gancho_tela"] == "Olha o que eu achei"
    with pytest.raises(NotCharged, match="garantido"):
        provedor.run(_ctx(tmp_path, "openai-copy", copy_pronta="Resultado garantido\nb\nc"))


def test_provedor_openai_pede_as_regras_e_confere_a_resposta(tmp_path, monkeypatch):
    from fabrica.providers import openai_texto

    pedidos = []
    longa = "Separa a gema da clara sem sujeira nenhuma e ainda cabe em qualquer gaveta."
    respostas = [
        {"variacoes": [_var(falas=["Resultado garantido.", "b.", "c."])] * 3},  # recusada
        {"variacoes": [
            _var(falas=["Sim, custou só 19,90.", longa, "Toque no carrinho e confira."]),
            _var(tipo_gancho="curiosidade", gancho_tela="Ninguém fala desse separador",
                 falas=["Ninguém fala desse separador.", longa, "Toque no carrinho e confira."]),
            _var(tipo_gancho="pov", gancho_tela="POV: você achou o separador",
                 falas=["Se você odeia sujeira, olha.", longa, "Toque no carrinho e confira."]),
        ]},
    ]  # fmt: skip

    def falso(**kw):
        pedidos.append(kw)
        motivos = []
        for dados in respostas:
            try:
                return kw["validar"](dados), [{"usd": 0.01, "uso_completo": True,
                                               "modelo_servido": "gpt-5.6-sol"}] * 2
            except ValueError as exc:
                motivos.append(str(exc))
        raise AssertionError(motivos)

    monkeypatch.setattr(openai_texto, "_pedir_json", falso)
    provedor = get_provider("openai-copy")
    ctx = _ctx(tmp_path, "openai-copy", duracao_alvo_s=12)
    usd, base = provedor.estimate_cost(ctx)
    assert 0 < usd < 0.6 and base["modelo"] == "gpt-5.6-sol"
    resultado = provedor.run(ctx)
    assert resultado.evidence == Evidence.GENERATIVE
    assert resultado.cost_usd == pytest.approx(0.02)
    assert resultado.cost_basis["tipos_de_gancho"] == ["preco", "curiosidade", "pov"]
    pedido = pedidos[0]
    assert pedido["nome_schema"] == "copy_loja" and pedido["esforco"] == "low"
    assert "EXATAMENTE 3 variações" in pedido["system"] and "cura" in pedido["system"]
    corpo = json.loads(pedido["conteudo"][0]["text"])
    assert corpo["oferta"]["preco"] == "R$ 19,90" and corpo["formato"] == "produto_narrado"


# ------------------------------------------------------------------ planos (sem vídeo)


def _materiais_falsos(n: int, produto_de=lambda i: 0) -> list[mp.Material]:
    return [mp.Material(Path(f"m{i}.mp4"), "video", 0.0, 4.0, produto_de(i)) for i in range(n)]


def test_blocos_pela_leitura_cabem_na_faixa_e_gancho_fica_2_5_s():
    textos = ["SIM, custou só R$ 19,90", "Sem sujeira", "Cabe na gaveta", "Toque no carrinho"]
    blocos, total = mp.blocos_pela_leitura(textos, mp.papeis_dos_blocos(4, "produto_narrado"),
                                           (12.0, 30.0))  # fmt: skip
    assert 12.0 <= total <= 30.0
    assert blocos[0].papel == "gancho" and blocos[0].fim >= 2.5 and blocos[0].inicio == 0
    assert blocos[-1].papel == "chamada" and blocos[-1].fim == pytest.approx(total)


def test_planos_corrido_cobrem_tudo_e_cada_variacao_abre_diferente():
    materiais = _materiais_falsos(3)
    primeiros = []
    for k in (1, 2, 3):
        planos = mp.planos_corrido(materiais, 14.0, semente=5, variacao=k)
        assert planos[0].inicio == 0 and planos[-1].fim == pytest.approx(14.0)
        for a, b in zip(planos, planos[1:], strict=False):
            assert a.fim == pytest.approx(b.inicio)
        assert all(p.duracao <= mp.RITMO_PADRAO[1] * 1.7 + 1e-6 for p in planos)
        assert all(p.duracao >= mp.PLANO_MIN_S - 1e-6 for p in planos)
        primeiros.append((planos[0].material, planos[0].de))
        ordem = [p.material for p in planos]
        assert ordem != [planos[0].material] * len(ordem)  # alterna o material
    assert len(set(primeiros)) == 3
    # menos materiais que variações: o 1º plano ainda muda (outro ponto do mesmo clipe)
    poucos = _materiais_falsos(2)
    aberturas = {(p.material, p.de) for p in (
        mp.planos_corrido(poucos, 14.0, semente=5, variacao=k)[0] for k in (1, 2, 3))}
    assert len(aberturas) == 3


def test_planos_por_produto_usam_so_o_material_do_produto():
    materiais = _materiais_falsos(3, produto_de=lambda i: i + 1)
    textos = ["3 achadinhos", "1. A", "2. B", "3. C", "Toque no carrinho"]
    blocos, _ = mp.blocos_pela_leitura(textos, mp.papeis_dos_blocos(5, "achadinhos"))
    planos = mp.planos_por_produto(materiais, blocos, semente=1)
    for bloco in blocos:
        dentro = [p for p in planos if bloco.inicio - 1e-6 <= p.inicio < bloco.fim - 1e-6]
        assert dentro
        if bloco.papel == "item":
            assert {materiais[p.material].produto for p in dentro} == {bloco.numero}
            assert 2.0 <= bloco.fim - bloco.inicio <= 4.0
        else:
            assert len(dentro) >= 3  # flashes rápidos de vários produtos
    with pytest.raises(ValueError, match="falta material"):
        mp.planos_por_produto(materiais[:2], blocos, semente=1)


def test_textos_por_cima_gancho_desde_zero_seta_e_faixa_segura():
    textos = ["SIM, custou só R$ 19,90", "Sem sujeira", "Toque no carrinho"]
    blocos, _ = mp.blocos_pela_leitura(textos, mp.papeis_dos_blocos(3, "produto_narrado"))
    ass = mp.ass_por_cima(blocos, largura=1080, altura=1920)
    eventos = [linha for linha in ass.splitlines() if linha.startswith("Dialogue")]
    assert eventos[0].startswith("Dialogue: 1,0:00:00.00,") and ",Gancho," in eventos[0]
    assert any("\\p1" in e for e in eventos)  # a seta é desenho, não emoji
    # margem de cima do gancho e do texto: dentro da faixa segura (abaixo de 10% da altura)
    for linha in ass.splitlines():
        if linha.startswith("Style: "):
            margem_v = int(linha.split(",")[-2])
            assert margem_v == 0 or 0.10 * 1920 <= margem_v <= 0.80 * 1920


# ------------------------------------------------------------------ receitas


def _projeto_e_fonte(tmp_path: Path, cortes: int = 2, segundos: float = 6.0,
                     rights: str = Rights.OWN) -> tuple[str, str]:  # fmt: skip
    clipe = ffmpeg.synth_test_clip(tmp_path / f"produto{cortes}.mp4", seconds=segundos, cuts=cortes)
    with session_scope() as session:
        projeto = services.create_project(session, f"Loja {tmp_path.name}")
        fonte = services.import_source(session, projeto, clipe, rights=rights)
        return projeto.id, fonte.id


def _criar(project_id: str, source_id: str, receita: str = "produto_narrado",
           overrides: dict | None = None, **params) -> str:  # fmt: skip
    with session_scope() as session:
        return engine.create_job(
            session, project_id=project_id, source_id=source_id, recipe_id=receita,
            params=params, provider_overrides=overrides or {},
        ).id  # fmt: skip


def _tarefas(session, job_id: str) -> dict:
    return {t.key: t for t in session.get(Job, job_id).tasks}


def _arquivo(session, artifact_id: str) -> Path:
    return artifacts.local_path(session.get(Artifact, artifact_id))


def test_plano_com_3_variacoes_e_voz(tmp_path):
    projeto, fonte = _projeto_e_fonte(tmp_path)
    job_id = _criar(projeto, fonte, variacoes=3, vozes="Kore, Puck", **OFERTA)
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        assert list(tarefas) == [
            "copy/escrever", "voz/falar", "final/loja", "voz/falar-v2", "final/loja-v2",
            "voz/falar-v3", "final/loja-v3",
        ]  # fmt: skip
        copy = tarefas["copy/escrever"]
        assert copy.capability == Cap.COPY and copy.gate and copy.gate_tipo == "texto"
        assert copy.params["formato"] == "produto_narrado"
        assert copy.params["chamada_final"] == "Toque no carrinho e confira"
        for k, chave in ((1, "voz/falar"), (2, "voz/falar-v2"), (3, "voz/falar-v3")):
            assert tarefas[chave].inputs == {"transcricao": {"task": "copy/escrever",
                                                             "output": f"fala{k}"}}
        assert [tarefas[c].params.get("voz") for c in ("voz/falar", "voz/falar-v2",
                                                       "voz/falar-v3")] == ["Kore", "Puck", "Kore"]
        final = tarefas["final/loja"]
        assert final.capability == Cap.COMPOSE_PRODUCT and final.params["variacao"] == 1
        assert tarefas["final/loja-v3"].params["variacao"] == 3
        assert len(final.params["materiais_info"]) == 3  # as 3 tomadas do vídeo
        assert len(final.inputs["materiais"]) == 3
        assert final.inputs["audio"] == {"task": "voz/falar", "output": "audio"}


def test_plano_recusa_combinacoes_sem_sentido(tmp_path):
    projeto, fonte = _projeto_e_fonte(tmp_path)
    erros = [
        ({"copy_pronta": "a\nb\nc", "variacoes": 2}, "própria copy"),
        ({"variacoes": 4}, "entre 1 e 3"),
        ({"narracao": "talvez"}, "narração"),
        ({"duracao_alvo_s": 90}, "entre 12 e 30"),
    ]
    for extra, msg in erros:
        with pytest.raises(ValueError, match=msg):
            _criar(projeto, fonte, **(OFERTA | extra))
    with pytest.raises(ValueError, match="3 a 7 produtos"):
        _criar(projeto, fonte, "achadinhos", produtos="a\nb")
    with pytest.raises(ValueError, match="nome do produto"):
        _criar(projeto, fonte)


def test_achadinhos_divide_as_tomadas_entre_os_produtos(tmp_path):
    projeto, fonte = _projeto_e_fonte(tmp_path)
    job_id = _criar(projeto, fonte, "achadinhos", produtos=PRODUTOS, narracao="sem")
    with session_scope() as session:
        final = _tarefas(session, job_id)["final/loja"]
        assert [m["produto"] for m in final.params["materiais_info"]] == [1, 2, 3]
        assert final.params["formato"] == "achadinhos"
    # trecho escrito na linha do produto vale mais que as tomadas
    linhas = "A | | | 0-2\nB | | | 2-4\nC | | | 4-5,5"
    job_id = _criar(projeto, fonte, "achadinhos", produtos=linhas, narracao="sem")
    with session_scope() as session:
        info = _tarefas(session, job_id)["final/loja"].params["materiais_info"]
        assert [(m["inicio"], m["fim"], m["produto"]) for m in info] == [
            (0.0, 2.0, 1), (2.0, 4.0, 2), (4.0, 5.5, 3)]  # fmt: skip


def test_ponta_a_ponta_sem_voz_portao_da_copy_e_video(tmp_path):
    projeto, fonte = _projeto_e_fonte(tmp_path)
    job_id = _criar(projeto, fonte, narracao="sem", **OFERTA, **PEQUENO)
    assert engine.run_job(job_id) == Status.WAITING  # para na copy
    with session_scope() as session:
        assert [t.key for t in engine.waiting_approval(session.get(Job, job_id))] == [
            "copy/escrever"]  # fmt: skip
        engine.approve_task(session, job_id, "copy/escrever")
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        tentativa = _tarefas(session, job_id)["final/loja"].last_good_attempt
        assert tentativa.evidence == Evidence.DETERMINISTIC and tentativa.cost_usd == 0
        basis = tentativa.cost_basis
        assert basis["narracao"].startswith("não") and basis["selo_ia"].startswith("não")
        assert 12 <= basis["duracao_final_s"] <= 30
        assert basis["segundos_em_movimento"] == pytest.approx(basis["duracao_final_s"])
        assert basis["avisos"] == []
        video = _arquivo(session, tentativa.outputs["video"])
        info = ffmpeg.probe(video)
        assert (info.width, info.height) == (216, 384)
        assert info.duration == pytest.approx(basis["duracao_final_s"], abs=0.15)
        assert set(tentativa.outputs) == {"video", "planos", "capa", "postagem"}
        post = _arquivo(session, tentativa.outputs["postagem"]).read_text(encoding="utf-8")
        assert "#publi" in post
        assert engine.summarize(session, job_id).delivered == "final/loja"


def test_ponta_a_ponta_com_voz_e_2_variacoes_diferentes(tmp_path):
    projeto, fonte = _projeto_e_fonte(tmp_path)
    job_id = _criar(projeto, fonte, overrides={Cap.SPEECH: "voz-falsa-loja"}, variacoes=2,
                    aprovar_copy=False, **OFERTA, **PEQUENO)  # fmt: skip
    assert engine.run_job(job_id) == Status.DONE
    assert len(VozFalsa.textos) == 2 and VozFalsa.textos[0] != VozFalsa.textos[1]
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        bases = [tarefas[k].last_good_attempt.cost_basis for k in ("final/loja",
                                                                   "final/loja-v2")]
        assert bases[0]["gancho"] != bases[1]["gancho"]
        assert bases[0]["primeira_fala"] != bases[1]["primeira_fala"]
        assert bases[0]["primeiro_plano"] != bases[1]["primeiro_plano"]
        assert bases[0]["ordem_dos_materiais"] != bases[1]["ordem_dos_materiais"]
        for basis in bases:
            assert basis["narracao"] == "sim" and basis["selo_ia"].startswith("sim")
            assert basis["tempos_dos_blocos"] == "pela fala"
            assert basis["legenda_blocos"] > 0
            assert basis["som"]["normalizacao"].startswith("loudnorm")
        # as duas variações saem como vídeos entregues do trabalho
        assert set(engine.summarize(session, job_id).outputs) == {"final/loja", "final/loja-v2"}


def test_achadinhos_ponta_a_ponta_com_voz(tmp_path):
    projeto, fonte = _projeto_e_fonte(tmp_path)
    job_id = _criar(projeto, fonte, "achadinhos", overrides={Cap.SPEECH: "voz-falsa-loja"},
                    produtos=PRODUTOS, tema="de cozinha", aprovar_copy=False, **PEQUENO)
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        tentativa = _tarefas(session, job_id)["final/loja"].last_good_attempt
        planos = json.loads(_arquivo(session, tentativa.outputs["planos"]).read_text("utf-8"))
        itens = [b for b in planos["blocos"] if b["papel"] == "item"]
        assert [b["numero"] for b in itens] == [1, 2, 3]
        for bloco in itens:
            dentro = [p for p in planos["planos"]
                      if bloco["inicio"] - 1e-6 <= p["inicio"] < bloco["fim"] - 1e-6]
            assert {p["produto"] for p in dentro} == {bloco["numero"]}


def test_copy_loja_so_texto_e_edicao_pelo_dono(tmp_path):
    with session_scope() as session:
        projeto = services.create_project(session, "Copy").id
    with session_scope() as session:
        job_id = engine.create_job(session, project_id=projeto, source_id=None,
                                   recipe_id="copy_loja",
                                   params={"formato": "achadinhos", "produtos": PRODUTOS}).id
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        copy = json.loads(_arquivo(session, _tarefas(session, job_id)["copy/escrever"]
                                   .last_good_attempt.outputs["copy"]).read_text("utf-8"))
        editada = copy["variacoes"][:1]
        editada[0]["gancho_tela"] = "Meu gancho escrito à mão"
        copy_loja.editar_copy(session, job_id, editada)
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        tentativa = _tarefas(session, job_id)["copy/escrever"].last_good_attempt
        assert tentativa.evidence == Evidence.EXTERNAL
        nova = json.loads(_arquivo(session, tentativa.outputs["copy"]).read_text("utf-8"))
        assert nova["variacoes"][0]["gancho_tela"] == "Meu gancho escrito à mão"


def test_fonte_de_terceiros_nao_sai_para_copy_paga(tmp_path):
    projeto, fonte = _projeto_e_fonte(tmp_path, rights=Rights.REFERENCE)
    job_id = _criar(projeto, fonte, overrides={Cap.COPY: "openai-copy"}, narracao="sem",
                    **OFERTA)  # fmt: skip
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        erro = _tarefas(session, job_id)["copy/escrever"].last_attempt.error
    assert "referência" in erro


# ------------------------------------------------------------------ fase 2: oferta e fontes


def _oferta_com_material(project_id: str, nome: str, arquivos: list[Path],
                         **extra) -> str:  # fmt: skip
    from fabrica import ofertas

    with session_scope() as session:
        projeto = services.get_project(session, project_id)
        oferta = ofertas.criar(session, projeto, {"nome": nome, "tipo": "produto_fisico",
                                                  **extra})  # fmt: skip
        for arquivo in arquivos:
            ofertas.adicionar_material(session, oferta.id, arquivo, origem="proprio")
        return oferta.id


def _foto(tmp_path: Path, nome: str = "foto.png") -> Path:
    destino = tmp_path / nome
    ffmpeg._ffmpeg("-f", "lavfi", "-i", "testsrc2=size=360x640:rate=1", "-frames:v", "1",
                   str(destino))  # fmt: skip
    return destino


def _criar_com_oferta(project_id: str, oferta_id: str | None, receita: str = "produto_narrado",
                      overrides: dict | None = None, **params) -> str:  # fmt: skip
    """Como o servidor faz (SPEC-020): a fotografia da oferta entra em params.oferta."""
    from fabrica import ofertas

    with session_scope() as session:
        if oferta_id:
            params["oferta_id"] = oferta_id
            params["oferta"] = ofertas.snapshot(session, oferta_id, project_id)
        return engine.create_job(session, project_id=project_id, source_id=None,
                                 recipe_id=receita, params=params,
                                 provider_overrides=overrides or {}).id  # fmt: skip


def test_produto_narrado_so_com_a_oferta_sem_video_de_origem(tmp_path):
    projeto, _ = _projeto_e_fonte(tmp_path)
    clipe = ffmpeg.synth_test_clip(tmp_path / "mop.mp4", seconds=4.0, cuts=1)
    oferta = _oferta_com_material(
        projeto, "Mop giratório", [_foto(tmp_path), clipe], preco_brl=49.9,
        pode_dizer=["Limpa o chão sem abaixar", "Balde com centrífuga"],
        nao_pode_dizer=["mata 99% das bactérias"], links={"padrao": "https://exemplo.com/mop"},
    )  # fmt: skip
    job_id = _criar_com_oferta(projeto, oferta, narracao="sem", aprovar_copy=False)
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        copy = tarefas["copy/escrever"].params
        assert copy["produto"] == "Mop giratório" and copy["preco"] == "R$ 49,90"
        assert copy["beneficios"] == "Limpa o chão sem abaixar\nBalde com centrífuga"
        assert copy["nao_pode_dizer"] == "mata 99% das bactérias"
        final = tarefas["final/loja"]
        assert [m["tipo"] for m in final.params["materiais_info"]] == ["video", "foto"]
        assert final.params["link"] == "https://exemplo.com/mop"
    # o trabalho pode trazer o próprio nome (vale mais que o da oferta)
    job2 = _criar_com_oferta(projeto, oferta, narracao="sem", produto="Mop novo")
    with session_scope() as session:
        assert _tarefas(session, job2)["copy/escrever"].params["produto"] == "Mop novo"
    with pytest.raises(ValueError, match="mande o material do produto"):
        _criar_com_oferta(projeto, None, produto="sem material")


def test_copy_respeita_o_que_a_oferta_nao_pode_dizer():
    oferta = _oferta(nao_pode_dizer="mata 99% das bactérias")
    with pytest.raises(copy_loja.CopyInvalida, match="a oferta proíbe"):
        copy_loja.validar_variacao(
            _var(falas=["Mata 99% das bactérias.", "b.", "c."]), oferta, faixa_s=None,
            conferir_numeros=False)  # fmt: skip


def test_achadinhos_uma_oferta_por_produto(tmp_path):
    projeto, _ = _projeto_e_fonte(tmp_path)
    ids = []
    for i, nome in enumerate(("Mini processador", "Espremedor", "Abridor"), start=1):
        clipe = ffmpeg.synth_test_clip(tmp_path / f"p{i}.mp4", seconds=3.0, cuts=0)
        ids.append(_oferta_com_material(projeto, nome, [clipe], preco_brl=10 * i,
                                        pode_dizer=[f"benefício {i}"]))  # fmt: skip
    job_id = _criar_com_oferta(projeto, None, "achadinhos", narracao="sem",
                               ofertas_ids=", ".join(ids))  # fmt: skip
    with session_scope() as session:
        tarefas = _tarefas(session, job_id)
        itens = tarefas["copy/escrever"].params["itens"]
        assert [i["nome"] for i in itens] == ["Mini processador", "Espremedor", "Abridor"]
        assert itens[1]["preco"] == "R$ 20,00" and itens[2]["beneficio"] == "benefício 3"
        info = tarefas["final/loja"].params["materiais_info"]
        assert [m["produto"] for m in info] == [1, 2, 3]
    # oferta de outro projeto não entra
    with session_scope() as session:
        outro = services.create_project(session, "Outro projeto").id
    with pytest.raises(ValueError, match="outro projeto"):
        _criar_com_oferta(outro, None, "achadinhos", narracao="sem", ofertas_ids=ids)


def test_achadinhos_um_video_do_projeto_por_produto(tmp_path):
    projeto, fonte = _projeto_e_fonte(tmp_path)
    fontes = []
    with session_scope() as session:
        p = services.get_project(session, projeto)
        for i in range(2):
            clipe = ffmpeg.synth_test_clip(tmp_path / f"v{i}.mp4", seconds=3.0 + i, cuts=0)
            fontes.append(services.import_source(session, p, clipe, rights=Rights.OWN).id)
    linhas = f"A | | | {fontes[0]}\nB | | | {fontes[1]} 0,5-2\nC | | | {fonte} 1-3"
    job_id = _criar_com_oferta(projeto, None, "achadinhos", narracao="sem", produtos=linhas)
    with session_scope() as session:
        final = _tarefas(session, job_id)["final/loja"]
        info = final.params["materiais_info"]
        assert [(m["inicio"], m["fim"], m["produto"]) for m in info] == [
            (0, 0, 1), (0.5, 2.0, 2), (1.0, 3.0, 3)]  # fmt: skip
        assert len({m["artifact"] for m in final.inputs["materiais"]}) == 3
    with pytest.raises(ValueError, match="não existe neste projeto"):
        _criar_com_oferta(projeto, None, "achadinhos", narracao="sem",
                          produtos="A | | | src_nao\nB | | | src_nao\nC | | | src_nao")


# ------------------------------------------------------------------ estilos e batida


def test_cada_estilo_tem_fonte_cores_animacao_e_respeita_a_faixa_segura():
    from fabrica.media import estilos_loja

    assert len(estilos_loja.ESTILOS) >= 4
    textos = ["SIM, custou só R$ 19,90", "Sem sujeira", "Toque no carrinho"]
    blocos, _ = mp.blocos_pela_leitura(textos, mp.papeis_dos_blocos(3, "produto_narrado"))
    for estilo in estilos_loja.ESTILOS.values():
        ass = mp.ass_por_cima(blocos, largura=1080, altura=1920, estilo=estilo)
        estilos = [linha for linha in ass.splitlines() if linha.startswith("Style: ")]
        assert all(f",{estilo.fonte}," in linha for linha in estilos), estilo.id
        for linha in estilos:
            campos = linha.split(",")
            margem_dir, margem_v = int(campos[-3]), int(campos[-2])
            assert margem_dir >= 0.15 * 1080  # botões do aplicativo à direita
            assert margem_v == 0 or 0.10 * 1920 <= margem_v <= 0.80 * 1920
        gancho = next(linha for linha in ass.splitlines() if ",Gancho," in linha
                      and linha.startswith("Dialogue"))  # fmt: skip
        assert ("\\move(" in gancho) == (estilo.animacao in ("deslize", "subir"))
        if estilo.maiusculas:
            assert "SIM, CUSTOU" in gancho
        if estilo.emoji_gancho:
            assert estilos_loja.FAMILIA_EMOJI in gancho
    sem_fonte = mp.ass_por_cima(blocos, largura=1080, altura=1920,
                                estilo=estilos_loja.obter("impacto"), fontes_completas=False)
    assert "Noto Emoji" not in sem_fonte and ",Anton," not in sem_fonte
    with pytest.raises(ValueError, match="não existe"):
        estilos_loja.obter("brilhante")


def _batida_sintetica(destino: Path, bpm: float = 120.0, segundos: float = 12.0) -> Path:
    """Pulsos exatos (avaliados amostra a amostra) de 60 Hz no andamento pedido."""
    periodo = 60.0 / bpm
    fonte = (rf"aevalsrc=sin(2*PI*60*t)*if(lt(mod(t\,{periodo:.4f})\,0.08)\,1\,0.03)"
             f":s=22050:d={segundos}")  # fmt: skip
    ffmpeg._ffmpeg("-f", "lavfi", "-i", fonte, str(destino))
    return destino


def test_batidas_acha_o_andamento_de_uma_batida_sintetica(tmp_path):
    tempos, bpm = mp.batidas(_batida_sintetica(tmp_path / "batida.wav"))
    assert abs(bpm - 120) <= 4
    intervalos = [b - a for a, b in zip(tempos, tempos[1:], strict=False)]
    assert all(abs(i - 0.5) < 0.05 for i in intervalos)
    assert min(abs(tempos[0] - k * 0.5) for k in range(3)) < 0.06  # na fase certa


def test_planos_cortam_na_batida():
    materiais = _materiais_falsos(3)
    batidas = [round(0.5 * k, 3) for k in range(1, 40)]
    planos = mp.planos_corrido(materiais, 15.0, semente=2, batidas=batidas)
    for p in planos[:-1]:
        assert min(abs(p.fim - b) for b in batidas) < 0.04


def test_ponta_a_ponta_roupa_so_musica_na_batida_e_estilo(tmp_path):
    """Formato 'roupa estilo produto com música': só material da oferta, sem narração,
    música de fundo e cortes na batida, estilo suave."""
    projeto, _ = _projeto_e_fonte(tmp_path)
    clipe = ffmpeg.synth_test_clip(tmp_path / "saia.mp4", seconds=6.0, cuts=2)
    oferta = _oferta_com_material(projeto, "Saia midi canelada", [clipe], preco_brl=24.99,
                                  pode_dizer=["Vai com qualquer look", "Tecido canelado"])
    trilha = _batida_sintetica(tmp_path / "musica.wav", segundos=30)
    job_id = _criar_com_oferta(projeto, oferta, narracao="sem", aprovar_copy=False,
                               trilha=str(trilha), estilo_visual="suave", **PEQUENO)
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        tentativa = _tarefas(session, job_id)["final/loja"].last_good_attempt
        basis = tentativa.cost_basis
        assert basis["estilo_visual"] == "suave"
        assert basis["cortes_na_batida"]["batidas"] > 10
        assert abs(basis["cortes_na_batida"]["bpm"] - 120) <= 4
        assert basis["som"]["trilha"] == "musica.wav" and basis["selo_ia"].startswith("não")
        planos = json.loads(_arquivo(session, tentativa.outputs["planos"]).read_text("utf-8"))
        cortes = [p["fim"] for p in planos["planos"][:-1]]
        na_batida = [c for c in cortes if abs(((c + 0.25) % 0.5) - 0.25) < 0.06]
        assert len(na_batida) >= 0.8 * len(cortes)
        assert _arquivo(session, tentativa.outputs["postagem"]).is_file()


# ------------------------------------------------------------------ rotas


def test_rotas_estilos_gerar_ver_e_editar_copy(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from fabrica import api

    cliente = TestClient(api.app)
    estilos = cliente.get("/api/loja/estilos").json()
    assert estilos["padrao"] == "classico" and len(estilos["estilos"]) >= 4
    with session_scope() as session:
        slug = services.create_project(session, "Rotas da loja").slug
    criado = cliente.post("/api/loja/copy", json={
        "projeto": slug, "formato": "produto_narrado", "params": OFERTA, "iniciar": False})
    assert criado.status_code == 201, criado.text
    job_id = criado.json()["id"]
    assert cliente.get(f"/api/loja/trabalhos/{job_id}/copy").status_code == 409
    assert engine.run_job(job_id) == Status.DONE
    copy = cliente.get(f"/api/loja/trabalhos/{job_id}/copy").json()
    assert len(copy["variacoes"]) == 3
    editada = copy["variacoes"][:1]
    editada[0]["gancho_tela"] = "Resultado garantido"
    ruim = cliente.put(f"/api/loja/trabalhos/{job_id}/copy", json={"variacoes": editada})
    assert ruim.status_code == 400 and "garantido" in ruim.json()["detail"]
    editada[0]["gancho_tela"] = "Gancho escrito por mim"
    monkeypatch.setattr(api.runner, "submit", lambda _job_id: None)  # o teste roda o motor
    certo = cliente.put(f"/api/loja/trabalhos/{job_id}/copy", json={"variacoes": editada})
    assert certo.status_code == 200, certo.text
    assert engine.run_job(job_id) == Status.DONE
    nova = cliente.get(f"/api/loja/trabalhos/{job_id}/copy").json()
    assert nova["origem"] == "escrita pelo dono"
    assert nova["variacoes"][0]["gancho_tela"] == "Gancho escrito por mim"
    ruim = cliente.post("/api/loja/copy", json={"projeto": slug, "formato": "xx"})
    assert ruim.status_code == 400


def test_receitas_de_loja_carregaram_sem_erro():
    from fabrica import recipes

    assert recipes.ERROS_DE_CARGA == {}
    assert {"produto_narrado", "achadinhos", "copy_loja"} <= {r.id for r in recipes.all_recipes()}


def test_chamada_sempre_legivel_letra_diferente_do_contorno():
    from fabrica.media import estilos_loja

    blocos, _ = mp.blocos_pela_leitura(["a", "b", "Toque no carrinho"],
                                       mp.papeis_dos_blocos(3, "produto_narrado"))
    for estilo in estilos_loja.ESTILOS.values():
        ass = mp.ass_por_cima(blocos, largura=1080, altura=1920, estilo=estilo)
        campos = next(x for x in ass.splitlines() if x.startswith("Style: Chamada,")).split(",")
        assert campos[3] != campos[5], estilo.id  # cor da letra ≠ cor da caixa/contorno

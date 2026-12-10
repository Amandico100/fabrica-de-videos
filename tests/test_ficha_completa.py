"""Ficha completa (versão 2): 32 imagens em grupos, âncoras, conferência honesta por tipo,
versão da ficha e uso da ficha (até 4 imagens + dentes) no quadro-chave da `modelar`.

Nada aqui usa rede, chave ou modelo baixado: geradores e conferentes são simulados ou falsos.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from fabrica import catalog, engine, ficha, personagens, recipes, services
from fabrica.catalog import Entry
from fabrica.db import Evidence, Job, Status, session_scope
from fabrica.providers import get_provider, register
from fabrica.providers._imagem_por_referencia import DENTES_PADRAO
from fabrica.providers.base import Cap, RunContext, RunResult

BIBLIA = {
    "aparencia": "mulher de 30 anos, cabelo castanho ondulado na altura do ombro, olhos verdes",
    "idade_aparente": 30,
    "nunca_muda": ["olhos verdes", "pinta acima do lábio"],
}
V2 = {
    "dentes": "retos, brancos naturais, sem espaço entre os da frente",
    "tracos_a_ignorar": ["tatuagem", "óculos"],
    "roupa_assinatura": "blazer verde-oliva sobre camiseta branca",
    "cenario_padrao": "home office claro com estante de livros e planta",
    "voz": {"provedor": "elevenlabs-voz", "modelo": "eleven_v4", "voz_id": "abc123",
            "ajustes": {"estabilidade": 0.5, "semelhanca": 0.8}, "amostra": "art_voz"},
}  # fmt: skip
DECLARACOES = {
    "nao_e_pessoa_real": {"declarado": True, "data": "2026-12-10"},
    "busca_reversa": {"feita": True, "data": "2026-12-10"},
}


class ConferenteSim:
    """Aprova sempre, com nota fixa (só teste)."""

    id = "conferente-sim"

    def run(self, ctx: RunContext) -> RunResult:
        return RunResult(outputs={}, evidence=Evidence.SIMULATED, model="falso",
                         veredito={"aprovado": True, "nota": 0.9, "limiar": 0.5,
                                   "motivo": "ok"})  # fmt: skip


register(ConferenteSim())


@pytest.fixture(autouse=True)
def catalogo_com_falso(monkeypatch: pytest.MonkeyPatch):
    original = catalog.load
    extra = (Entry("conferente-sim", Cap.FACE_SIMILARITY, "conferente-sim", "bancada"),)
    monkeypatch.setattr(catalog, "load", lambda path=catalog.CATALOG_PATH: original(path) + extra)


# ------------------------------------------------------------------ bíblia


def test_biblia_aceita_campos_novos_e_recusa_formato_errado():
    assert ficha.validar_biblia(BIBLIA) == []  # personagem antiga, sem os campos novos
    assert ficha.validar_biblia(BIBLIA | V2) == []
    assert ficha.validar_biblia(BIBLIA | {"voz": {"tom": "calmo"}}) == []  # formato antigo
    ruins = {
        "dentes": 12,
        "tracos_a_ignorar": "tatuagem",
        "roupa_assinatura": ["blazer"],
        "cenario_padrao": "x" * (ficha.TEXTO_MAX + 1),
        "voz": {"provedor": "elevenlabs-voz", "id_da_voz": "x", "ajustes": {"a": [1]}},
    }
    campos = {campo for campo, _ in ficha.erros_por_campo(BIBLIA | ruins)}
    assert campos == {"dentes", "tracos_a_ignorar", "roupa_assinatura", "cenario_padrao", "voz"}
    mensagens = " ".join(ficha.validar_biblia(BIBLIA | {"voz": "Kore"}))
    assert "voz precisa ter campos" in mensagens
    assert "id_da_voz" in " ".join(ficha.validar_biblia(BIBLIA | {"voz": {"id_da_voz": "x"}}))


def test_salvar_biblia_nao_apaga_a_versao_da_ficha():
    with session_scope() as session:
        project = services.create_project(session, "Biblia")
        character = services.create_character(session, project, "Lia")
        character.bible = BIBLIA | {"ficha_versao": 3, "ficha_aprovada": {"versao": 3}}
        # o painel manda a bíblia de volta sem (ou com outra) versão: a gravada continua
        personagens.salvar_biblia(session, character, BIBLIA | V2 | {"ficha_versao": 99})
        assert character.bible["ficha_versao"] == 3
        assert character.bible["ficha_aprovada"] == {"versao": 3}
        assert character.bible["dentes"] == V2["dentes"]


# ------------------------------------------------------------------ níveis e grupos


def test_ficha_completa_tem_32_imagens_em_7_grupos():
    assert len(ficha.POSES_COMPLETA) + 1 == ficha.TOTAL_COMPLETA == 32
    contagem = {g: len(ficha.papeis_do_nivel("completa", [g])) for g in ficha.GRUPOS}
    assert contagem == {"giro": 7, "expressoes": 9, "dentes": 1, "corpo": 6, "maos": 3,
                        "roupa": 2, "cenario": 3}  # fmt: skip
    assert len(set(ficha.papeis_do_nivel("completa"))) == 31
    assert all(ficha.papel_valido(p.papel) for p in ficha.POSES_COMPLETA)
    # a mínima continua a mesma de antes
    assert ficha.papeis_do_nivel("minima") == ficha.FICHA_MINIMA
    assert ficha.papeis_do_nivel("completa", ["corpo"])[0] == ficha.CORPO_MESTRE
    with pytest.raises(ValueError, match="não existe"):
        ficha.papeis_do_nivel("completa", ["sapatos"])
    with pytest.raises(ValueError, match="só existem na ficha completa"):
        ficha.papeis_do_nivel("minima", ["giro"])
    progresso = ficha.progresso({"mestre", "nuca", "dentes"})
    assert (progresso["feitas"], progresso["total"]) == (3, 32)
    giro = next(g for g in progresso["grupos"] if g["grupo"] == "giro")
    assert (giro["feitas"], giro["total"]) == (1, 7)


def _plano(params: dict) -> dict[str, recipes.TaskSpec]:
    job = SimpleNamespace(params={"ficha": {"mestre": "art_mestre"}, "aparencia": "mulher"}
                          | params)  # fmt: skip
    return {s.key: s for s in recipes.get_recipe("ficha").plan(job, None, [])}


def test_toda_imagem_parte_do_mestre_congelado_e_so_o_corpo_ancora_no_corpo_mestre():
    """Regra das âncoras: nenhuma imagem é gerada a partir de outro resultado, com uma
    única exceção declarada (poses de corpo depois da 1ª usam também o corpo-mestre)."""
    specs = _plano({"tamanho": "completa", "biblia_pedido": V2})
    geradas = [s for s in specs.values() if s.capability == Cap.IMAGE_EDIT_IDENTITY]
    assert len(geradas) == 31
    corpo_key = f"{ficha.CORPO_MESTRE}/gerar"
    for spec in geradas:
        assert spec.inputs["referencia"] == {"artifact": "art_mestre"}, spec.key
        pose = ficha.POSES[spec.params["papel"]]
        extras = {k: v for k, v in spec.inputs.items() if k != "referencia"}
        if pose.ancora_corpo:
            assert extras == {"corpo": {"task": corpo_key, "output": "imagem"}}, spec.key
            # só depois de o corpo-mestre passar pela conferência
            assert spec.depends_on == [corpo_key, f"{ficha.CORPO_MESTRE}/conferir"]
            assert "Image 2 is the approved full-body photo" in spec.params["prompt"]
        else:
            assert extras == {} and spec.depends_on == [], spec.key
    ancoradas = {s.params["papel"] for s in geradas if "corpo" in s.inputs}
    assert ancoradas == {"corpo_tres_quartos", "corpo_perfil", "corpo_costas", "meio_corpo",
                         "sentado"}  # fmt: skip
    # grupo corpo sem o corpo inteiro neste trabalho: usa o corpo-mestre já aprovado
    so_costas = _plano({"tamanho": "completa", "papeis": ["corpo_costas"],
                        "corpo_mestre": "art_corpo"})  # fmt: skip
    assert so_costas["corpo_costas/gerar"].inputs["corpo"] == {"artifact": "art_corpo"}
    # sem nenhum corpo-mestre: só o mestre, com o motivo escrito
    sem = _plano({"tamanho": "completa", "papeis": ["corpo_costas"]})["corpo_costas/gerar"]
    assert "corpo" not in sem.inputs and "só o rosto-mestre" in sem.params["motivo_ancora"]


def test_conferencia_honesta_por_tipo_de_pose():
    specs = _plano({"tamanho": "completa", "biblia_pedido": V2})
    # rosto de frente / 3-4: medidor local com o limiar do conferente (nenhum forçado)
    rosto = specs["tres_quartos_esq/conferir"]
    assert rosto.capability == Cap.FACE_SIMILARITY and "limiar" not in rosto.params
    # perfil, de cima, de baixo: limiar próprio, marcado como não calibrado
    for papel in ("perfil_esq", "perfil_dir", "de_cima", "de_baixo", "corpo_perfil"):
        conf = specs[f"{papel}/conferir"]
        assert conf.params["limiar"] == ficha.LIMIAR_ANGULO_PADRAO
        assert conf.params["limiar_calibrado"] is False and conf.params["conferencia"] == "angulo"
    # sem medidor local: nenhuma conferência inventada; portão para o fundador olhar
    for papel in ("nuca", "corpo_costas", "maos_dorso", "maos_palma", "maos_objeto", "dentes",
                  "cenario:frente", "cenario:esquerda", "cenario:direita"):  # fmt: skip
        chave = ficha.chave(papel)
        assert specs[f"{chave}/gerar"].gate is True
        assert specs[f"{chave}/gerar"].params["conferencia"] == "olho"
        assert f"{chave}/conferir" not in specs and f"{chave}/conferir-ia" not in specs
    assert not any(s.capability == Cap.JUDGE for s in specs.values())  # juiz IA desligado
    # limiar de ângulo configurável; o geral vale para o ângulo só se for o único informado
    giro = {"tamanho": "completa", "grupos": ["giro"]}
    assert _plano(giro | {"limiar_angulo": 0.2})["de_cima/conferir"].params["limiar"] == 0.2
    assert _plano(giro | {"limiar": 0.5})["de_cima/conferir"].params["limiar"] == 0.5


def test_gancho_do_juiz_ia_nas_imagens_sem_medidor():
    specs = _plano({"tamanho": "completa", "grupos": ["dentes", "maos"], "juiz_olho": "ia"})
    juiz = specs["dentes/conferir-ia"]
    assert juiz.capability == Cap.JUDGE and juiz.confere == "dentes/gerar" and juiz.gate
    assert juiz.inputs["personagem"] == [{"artifact": "art_mestre"}]
    assert any("espaço entre os da frente" in c for c in juiz.params["criterios"])
    assert specs["dentes/gerar"].gate is False  # o portão passou para o juiz
    assert "cinco dedos" in specs["maos_palma/conferir-ia"].params["criterios"][0]
    with pytest.raises(ValueError, match="juiz das imagens"):
        _plano({"tamanho": "completa", "grupos": ["dentes"], "juiz_olho": "talvez"})


def test_pedido_leva_os_dentes_so_com_boca_aberta_e_usa_a_biblia():
    specs = _plano({"tamanho": "completa", "biblia_pedido": V2})
    com_dentes = specs["expressao-sorriso_dentes/gerar"].params["prompt"]
    assert f"Teeth: {V2['dentes']}" in com_dentes
    assert "Never add these traits: tatuagem; óculos" in com_dentes
    assert "Teeth:" not in specs["expressao-seria/gerar"].params["prompt"]
    giro = specs["perfil_esq/gerar"].params["prompt"]
    assert ficha.ROUPA_NEUTRA in giro and "light-gray background" in giro
    assert V2["roupa_assinatura"] in specs["roupa-assinatura_meio_corpo/gerar"].params["prompt"]
    cenario = specs["cenario-frente/gerar"].params["prompt"]
    assert V2["cenario_padrao"] in cenario and "No person" in cenario
    # bíblia sem descrição dos dentes: vale o padrão de dentes bonitos e naturais
    padrao = _plano({"tamanho": "completa", "grupos": ["dentes"]})["dentes/gerar"]
    assert DENTES_PADRAO in padrao.params["prompt"]
    # roupa e cenário sem texto na bíblia: erro que diz o que fazer
    with pytest.raises(ValueError, match="roupa assinatura"):
        _plano({"tamanho": "completa", "grupos": ["roupa"]})
    with pytest.raises(ValueError, match="cenário padrão"):
        _plano({"tamanho": "completa", "grupos": ["cenario"]})


# ------------------------------------------------------------------ uso na modelar


COMPLETA = {p: f"art_{p}" for p in (ficha.MESTRE, *ficha.papeis_do_nivel("completa"))}


def test_quadro_chave_recebe_ate_4_imagens_com_mestre_e_dentes():
    close_esq = {"tipo": "close", "lado": "esq"}
    papeis, motivo = ficha.referencias_do_quadro(COMPLETA, close_esq)
    assert papeis == ["tres_quartos_esq", "mestre", "expressao:sorriso_dentes", "dentes"]
    assert motivo == ""
    corpo, _ = ficha.referencias_do_quadro(COMPLETA, {"tipo": "corpo"})
    assert corpo[0] == "corpo_inteiro" and "mestre" in corpo and len(corpo) == 4
    dois, _ = ficha.referencias_do_quadro(COMPLETA, close_esq, maximo=2)
    assert dois == ["tres_quartos_esq", "mestre"]
    # ficha completa: perfil do lado certo
    assert ficha.escolher_referencias(COMPLETA, {"tipo": "close", "lado": "dir"})[0] == [
        "tres_quartos_dir", "perfil_dir", "mestre"]  # fmt: skip
    # ficha mínima: igual a antes (sem dentes na ficha, nada a acrescentar)
    minima = {p: f"art_{p}" for p in (ficha.MESTRE, *ficha.FICHA_MINIMA)}
    assert ficha.referencias_do_quadro(minima, close_esq)[0] == [
        "tres_quartos_esq", "perfil", "mestre"]  # fmt: skip


def test_modelar_passa_dentes_e_imagens_da_ficha_ao_quadro_e_ao_juiz():
    shots = [SimpleNamespace(index=0, start=0.0, end=2.0, id="sht_0",
                             meta={"enquadramento": {"tipo": "close", "lado": "esq"}})]  # fmt: skip
    probe = {"width": 360, "height": 640, "fps": 30}
    source = SimpleNamespace(artifact_id="art_fonte", probe=probe)
    params = {"ficha": COMPLETA, "dentes": V2["dentes"], "ficha_versao": 2, "juiz": "ia",
              "referencias_personagem": 2}  # fmt: skip
    job = SimpleNamespace(params=params)
    specs = {s.key: s for s in recipes.get_recipe("modelar").plan(job, source, shots)}
    chave = specs["t000/quadro-chave"]
    assert chave.params["dentes"] == V2["dentes"]
    assert chave.inputs["personagem"] == {"artifact": "art_tres_quartos_esq"}
    assert chave.inputs["personagens"] == [{"artifact": "art_tres_quartos_esq"},
                                           {"artifact": "art_mestre"}]  # fmt: skip
    juiz = specs["t000/conferir-ia"].inputs["personagem"]
    # o juiz recebe os dentes da ficha mesmo quando o corte do quadro os deixou de fora
    assert {"artifact": "art_expressao:sorriso_dentes"} in juiz
    assert {"artifact": "art_dentes"} in juiz
    padrao = {s.key: s for s in recipes.get_recipe("modelar").plan(
        SimpleNamespace(params={"ficha": COMPLETA}), source, shots)}  # fmt: skip
    assert len(padrao["t000/quadro-chave"].inputs["personagens"]) == 4
    assert "dentes" not in padrao["t000/quadro-chave"].params  # sem bíblia: padrão no provedor


def _png(path: Path, largura: int = 64, altura: int = 96) -> Path:
    def bloco(tipo: bytes, dados: bytes) -> bytes:
        return struct.pack(">I", len(dados)) + tipo + dados + struct.pack(
            ">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF)  # fmt: skip

    linhas = b"".join(b"\x00" + b"\x80\x80\x80" * largura for _ in range(altura))
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + bloco(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0))
        + bloco(b"IDAT", zlib.compress(linhas))
        + bloco(b"IEND", b"")
    )
    return path


def test_provedores_mandam_as_varias_imagens_da_ficha(tmp_path: Path):
    """Sem rede: só monta o pedido. O quadro-chave envia a lista `personagens`; a ficha
    envia o mestre e, nas poses de corpo, o corpo-mestre como 2ª imagem."""
    quadro = _png(tmp_path / "quadro.png", 90, 160)
    refs = [_png(tmp_path / f"r{i}.png") for i in range(3)]
    ctx = RunContext(capability=Cap.KEYFRAME, params={"dentes": V2["dentes"]},
                     inputs={"quadro": quadro, "personagem": refs[0], "personagens": refs},
                     workdir=tmp_path / "w")  # fmt: skip
    pedido = get_provider("openai-quadro").pedido(ctx)
    assert len(pedido["arquivos"]) == 4  # o quadro + 3 da ficha
    assert V2["dentes"] in pedido["campos"]["prompt"]
    ident = RunContext(capability=Cap.IMAGE_EDIT_IDENTITY, params={"prompt": "x"},
                       inputs={"referencia": refs[0], "corpo": refs[1]},
                       workdir=tmp_path / "w2")  # fmt: skip
    pedido = get_provider("openai-identidade").pedido(ident)
    assert len(pedido["arquivos"]) == 2 and "Images 1, 2" in pedido["campos"]["prompt"]


# ------------------------------------------------------------------ versão da ficha (motor)


def _personagem_com_mestre() -> tuple[str, str]:
    with session_scope() as session:
        project = services.create_project(session, "Versoes")
        character = services.create_character(session, project, "Lia")
        personagens.salvar_biblia(session, character, BIBLIA | V2 | DECLARACOES)
        rostos = personagens.criar_rostos(session, character, quantidade=1, provedor="simulado")
        ids = (project.id, character.id, rostos.id)
    assert engine.run_job(ids[2]) == Status.DONE
    with session_scope() as session:
        character = personagens.get_character(session, ids[1])
        personagens.escolher_mestre(session, character, ids[2], "rosto01", aceitar_simulado=True)
    return ids[0], ids[1]


def _ficha_aprovada_pelo_olho(character_id: str, **kwargs) -> str:
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        job_id = personagens.criar_ficha(session, character, tamanho="completa",
                                         provedor="simulado", **kwargs).id  # fmt: skip
    assert engine.run_job(job_id) == Status.WAITING  # sem medidor: espera o olho do fundador
    with session_scope() as session:
        assert engine.approve_task(session, job_id)  # "aprovar todos" (portões comuns)
    assert engine.run_job(job_id) == Status.DONE
    return job_id


def test_versao_da_ficha_congela_e_rascunho_nao_mexe_na_aprovada():
    _, character_id = _personagem_com_mestre()
    primeira = _ficha_aprovada_pelo_olho(character_id, grupos=["dentes", "maos"])
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        assert session.get(Job, primeira).params["ficha_versao_base"] == 0
        criadas = personagens.aprovar_ficha(session, character, primeira)
        assert sorted(a.role for a in criadas) == ["dentes", "maos_dorso", "maos_objeto",
                                                   "maos_palma"]  # fmt: skip
        for asset in criadas:
            # sem medidor: nunca aparece como conferida por medidor
            assert asset.meta["conferido_por"] == "olho" and asset.meta["estado"] == "manual"
            assert asset.meta["nota_semelhanca"] is None and asset.meta["ficha_versao"] == 1
        assert personagens.versao_da_ficha(character) == 1
        dentes_v1 = personagens.ficha_do_personagem(character)["dentes"]
        resumo = personagens.resumo_da_ficha(character)
        assert resumo["progresso"]["feitas"] == 5 and resumo["conferencia"]["olho"] == 4
        # aprovar de novo o mesmo trabalho sem mudança nenhuma: recusado
        with pytest.raises(services.ServiceError, match="nada mudou"):
            personagens.aprovar_ficha(session, character, primeira)

    # refazer o close dos dentes depois de aprovada = rascunho da versão 2
    rascunho = _ficha_aprovada_pelo_olho(character_id, papeis=["dentes"], semente=9000)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        assert session.get(Job, rascunho).params["ficha_versao_base"] == 1
        # enquanto o rascunho não é aprovado, a versão 1 continua em uso
        assert personagens.ficha_do_personagem(character)["dentes"] == dentes_v1
        assert personagens.params_do_personagem(character)["ficha_versao"] == 1
        personagens.aprovar_ficha(session, character, rascunho)
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        assert personagens.versao_da_ficha(character) == 2
        nova = personagens.ficha_do_personagem(character)
        assert nova["dentes"] != dentes_v1 and "maos_palma" in nova  # o resto segue igual
        guardada = next(a for a in character.assets if a.artifact_id == dentes_v1)
        assert guardada.meta["substituida_na_versao"] == 2  # a anterior fica guardada
        historico = character.bible["ficha_versoes"]
        assert [v["versao"] for v in historico] == [1, 2]
        assert historico[1]["papeis"] == ["dentes"]


def test_trabalhos_que_usam_o_personagem_gravam_a_versao_da_ficha(clipe_sintetico: Path):
    from fastapi.testclient import TestClient

    from fabrica.api import app

    _, character_id = _personagem_com_mestre()
    job_id = _ficha_aprovada_pelo_olho(character_id, grupos=["dentes"])
    with session_scope() as session:
        personagens.aprovar_ficha(session, personagens.get_character(session, character_id),
                                  job_id)  # fmt: skip
    api = TestClient(app)
    vista = api.get(f"/api/personagens/{character_id}").json()
    assert vista["ficha_info"]["versao"] == 1
    assert vista["ficha_info"]["progresso"]["feitas"] == 2
    assert vista["imagens_anteriores"] == []
    dentes = next(i for i in vista["imagens"] if i["papel"] == "dentes")
    assert dentes["conferido_por"] == "olho" and dentes["ficha_versao"] == 1
    with session_scope() as session:
        source_id = services.import_source(session, services.get_project(session, "versoes"),
                                           clipe_sintetico, rights="sintetico").id  # fmt: skip
    pedido = {"fonte_id": source_id, "personagem_id": character_id, "iniciar": False,
              "params": {"tomadas": [0]}, "provedores": {"image.keyframe": "simulado"}}  # fmt: skip
    criado = api.post("/api/trabalhos", json=pedido)
    assert criado.status_code == 201, criado.text
    params = criado.json()["params"]
    assert params["ficha_versao"] == 1 and params["dentes"] == V2["dentes"]
    # versão e dentes nunca vêm do cliente
    for campo, valor in (("ficha_versao", 7), ("dentes", "separados")):
        ruim = pedido | {"params": {"tomadas": [0], campo: valor}}
        recusado = api.post("/api/trabalhos", json=ruim)
        assert recusado.status_code == 400 and campo in recusado.json()["detail"]
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        assert personagens.params_do_personagem(character)["ficha_versao"] == 1


def test_estimativa_por_grupo_antes_de_gerar(monkeypatch):
    from fastapi.testclient import TestClient

    from fabrica.api import app
    from fabrica.config import get_settings

    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    get_settings.cache_clear()
    _, character_id = _personagem_com_mestre()
    api = TestClient(app)
    custo = api.post(f"/api/personagens/{character_id}/ficha/estimar",
                     json={"tamanho": "completa", "provedor": "openai-identidade",
                           "conferente": "conferente-sim"}).json()  # fmt: skip
    grupos = {g["grupo"]: g for g in custo["por_grupo"]}
    assert list(grupos) == list(ficha.GRUPOS)
    assert {g: v["imagens"] for g, v in grupos.items()} == {
        "giro": 7, "expressoes": 9, "dentes": 1, "corpo": 6, "maos": 3, "roupa": 2, "cenario": 3,
    }  # fmt: skip
    # expressões: todas medidas, pior caso = 3 tentativas cada
    exp = grupos["expressoes"]
    assert exp["minimo_usd"] > 0 and exp["ate_usd"] == pytest.approx(3 * exp["minimo_usd"], 1e-3)
    # dentes: sem medidor, nada de refação automática
    assert grupos["dentes"]["ate_usd"] == pytest.approx(grupos["dentes"]["minimo_usd"])
    assert sum(g["minimo_usd"] for g in grupos.values()) == pytest.approx(custo["minimo_usd"],
                                                                         abs=1e-3)  # fmt: skip
    assert sum(g["ate_usd"] for g in grupos.values()) == pytest.approx(custo["total_usd"],
                                                                      abs=1e-3)  # fmt: skip
    # um grupo só, e nada ficou gravado
    so = api.post(f"/api/personagens/{character_id}/ficha/estimar",
                  json={"tamanho": "completa", "grupos": ["dentes"],
                        "provedor": "openai-identidade"}).json()  # fmt: skip
    assert [g["grupo"] for g in so["por_grupo"]] == ["dentes"]
    assert [t["receita"] for t in api.get(f"/api/personagens/{character_id}").json()[
        "trabalhos"]] == ["rostos"]  # fmt: skip
    # juiz IA ligado sem modelo: erro claro antes de gastar
    sem_juiz = api.post(f"/api/personagens/{character_id}/ficha/estimar",
                        json={"tamanho": "completa", "grupos": ["dentes"],
                              "juiz_olho": "ia"})  # fmt: skip
    assert sem_juiz.status_code == 400 and "juiz por IA" in sem_juiz.json()["detail"]

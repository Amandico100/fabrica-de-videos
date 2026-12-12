"""Formatos de blocos em YAML (fatia F6): carga, entradas -> plano, erros juntos e um formato
de fábrica rodando de ponta a ponta na receita `blocos` com material sintético (sem rede)."""

from __future__ import annotations

from pathlib import Path

import pytest

import fabrica.receitas_blocos  # noqa: F401 - registra a receita
from fabrica import artifacts, engine, formatos, ofertas, procedencia, services
from fabrica.blocos import modelos
from fabrica.blocos import plano as pl
from fabrica.config import get_settings
from fabrica.db import Artifact, Evidence, Job, Status, session_scope
from fabrica.media import ffmpeg

FABRICA = ("ugc_com_produto", "tres_motivos", "antes_e_depois_trend", "vsl_curta", "mini_drama",
           "aplicativo_demo")  # fmt: skip
PEQUENO = {"largura": 216, "altura": 384, "fps": 15}


@pytest.fixture(autouse=True)
def sem_baixar_fontes(monkeypatch: pytest.MonkeyPatch):
    from fabrica.media import estilos_loja

    monkeypatch.setattr(estilos_loja, "garantir_fontes",
                        lambda estilo: (not estilo.arquivos, "teste: sem baixar fontes"))


def _instalar(nome: str, texto: str) -> Path:
    pasta = get_settings().data_dir / "formatos"
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / nome
    caminho.write_text(texto, encoding="utf-8")
    return caminho


SIMPLES = """
id: simples
nome: Simples
descricao: Uma cartela e um close.
entradas:
  frase: {rotulo: Frase, tipo: texto, obrigatoria: true, exemplo: Olha isso}
  foto: {rotulo: Foto do produto, tipo: material, obrigatoria: true, exemplo: art_FOTO}
  selo: {rotulo: Selo, tipo: imagem}
  extra: {rotulo: Texto extra, tipo: texto}
  duracao: {rotulo: Duração do close, tipo: numero, padrao: 3}
blocos:
  - {id: abre, tipo: cartela_de_texto, duracao_s: 2, movel: false,
     texto: {tela: "{{frase}} {{extra}}"}}
  - id: close
    tipo: close_do_produto
    duracao_s: "{{duracao}}"
    fonte: {material: "{{foto}}"}
    sobreposicoes: [{imagem: "{{selo}}", de_s: 0.5, ate_s: 1.5}]
  - {id: fim, tipo: cartela_de_texto, duracao_s: 1, se: [extra], texto: {tela: "{{extra}}"}}
variar:
  textos: {abre: [Outra frase, "{{frase}}!"], fim: [Tchau]}
  legenda: [impacto, neon]
"""


def test_todos_os_formatos_de_fabrica_montam_plano_valido_com_o_exemplo():
    carregados = {f.id: f for f in modelos.carregar()}
    assert set(FABRICA) <= set(carregados)
    for formato_id in FABRICA:
        formato = carregados[formato_id]
        assert formato.valido, f"{formato_id}: {formato.erro}"
        assert formato.origem == "fabrica" and formato.descricao and formato.variar
        plano = modelos.montar_plano(formato, formato.exemplo())
        normal = pl.normalizar(plano)  # só tipos grátis já construídos, por padrão
        assert normal["formato"] == formato_id and normal["eixos"] == plano["eixos"]
        assert modelos.pendentes(plano) == []
        info = formato.publico()
        assert info["pronto"] and info["gratis"] and info["entradas"]
        # blocos animados só como opcionais, claramente marcados
        assert all(b["opcional"] for b in info["blocos"] if b["animado"]), formato_id


def test_bloco_animado_opcional_entra_so_com_as_entradas_e_fica_pendente():
    formato = modelos.obter("ugc_com_produto")
    publico = {b["id"]: b for b in formato.publico()["blocos"]}
    assert publico["pessoa_animada"]["animado"] and publico["pessoa_animada"]["opcional"]
    assert "pessoa_animada" not in [b["id"] for b in
                                    modelos.montar_plano(formato, formato.exemplo())["blocos"]]
    entradas = formato.exemplo() | {"video_origem": "src_X", "trecho_animado": "1,5-4",
                                    "personagem": "chr_X"}  # fmt: skip
    com_pessoa = modelos.montar_plano(formato, entradas)
    bloco = next(b for b in com_pessoa["blocos"] if b["id"] == "pessoa_animada")
    assert bloco["fonte"] == {"trecho": [1.5, 4.0]} and bloco["duracao_s"] == 2.5  # dura o trecho
    assert bloco["elementos"] == {"personagem": "chr_X", "produto": "ofr_EXEMPLO"}
    assert modelos.fonte_das_entradas(formato, entradas) == "src_X"
    if not modelos.registro.obter("fala_para_camera").construido:
        assert modelos.pendentes(com_pessoa) == ["fala_para_camera"]


def test_entradas_viram_plano_e_opcional_vazio_some():
    formato = modelos.ler_arquivo(_instalar("simples.yaml", SIMPLES), "instalado")
    assert formato.valido, formato.erro
    plano = modelos.montar_plano(formato, {"frase": "Oi", "foto": "art_1"})
    abre, close = plano["blocos"]  # "fim" só entra com "extra"
    assert abre["texto"]["tela"] == "Oi"  # marcador vazio dentro do texto some sem espaço
    assert close["duracao_s"] == 3  # padrão da entrada, como número
    assert close["fonte"] == {"material": "art_1"} and close["sobreposicoes"] == []
    assert plano["eixos"]["textos"] == {"abre": ["Outra frase", "Oi!"]}  # "fim" saiu
    completo = modelos.montar_plano(formato, {"frase": "Oi", "foto": "art_1", "selo": "art_2",
                                              "extra": "Leva", "duracao": "2,5"})
    assert [b["id"] for b in completo["blocos"]] == ["abre", "close", "fim"]
    assert completo["blocos"][0]["texto"]["tela"] == "Oi Leva"
    assert completo["blocos"][1]["duracao_s"] == 2.5
    assert completo["blocos"][1]["sobreposicoes"][0]["imagem"] == "art_2"


def test_todos_os_erros_das_entradas_vem_juntos_em_portugues():
    formato = modelos.ler_arquivo(_instalar("simples.yaml", SIMPLES), "instalado")
    with pytest.raises(modelos.FormatoInvalido) as exc:
        modelos.montar_plano(formato, {"duracao": "muito", "sobrou": "x"})
    erros = exc.value.erros
    assert any("falta 'Frase' (frase)" in e and "Olha isso" in e for e in erros)
    assert any("falta 'Foto do produto'" in e for e in erros)
    assert any("Duração do close" in e and "número" in e for e in erros)
    assert any("não usa: sobrou" in e for e in erros)
    assert "problemas" in str(exc.value)
    with pytest.raises(modelos.FormatoInvalido, match="dura 99 s"):
        modelos.montar_plano(formato, {"frase": "Oi", "foto": "art_1", "duracao": 99})


def test_arquivo_invalido_aparece_com_erro_sem_derrubar_a_lista():
    _instalar("quebrado.yaml", "id: quebrado\nnome: [sem fechar\n")
    _instalar("marcador.yaml", SIMPLES.replace("id: simples", "id: marcador").replace(
        "{{frase}} {{extra}}", "{{nao_declarada}}"))  # fmt: skip
    _instalar("tipo.yaml", SIMPLES.replace("id: simples", "id: tipo_errado").replace(
        "tipo: close_do_produto", "tipo: musical"))  # fmt: skip
    _instalar("simples.yaml", SIMPLES)
    lista = {f.arquivo: f for f in modelos.carregar()}
    assert "não é um YAML válido" in lista["quebrado.yaml"].erro
    assert "{{nao_declarada}}" in lista["marcador.yaml"].erro
    assert "musical" in lista["tipo.yaml"].erro and "com as entradas de exemplo" in \
        lista["tipo.yaml"].erro  # fmt: skip
    assert lista["simples.yaml"].valido and lista["simples.yaml"].origem == "instalado"
    assert all(lista[f"{f}.yaml"].valido for f in FABRICA)
    with pytest.raises(modelos.FormatoInvalido, match="tem erro"):
        modelos.obter("marcador")
    with pytest.raises(modelos.FormatoInvalido, match="não existe; use um destes"):
        modelos.obter("nada")


def test_instalado_com_mesmo_id_substitui_o_de_fabrica():
    _instalar("meu.yaml", SIMPLES.replace("id: simples", "id: tres_motivos"))
    formato = modelos.obter("tres_motivos")
    assert formato.origem == "instalado" and formato.arquivo == "meu.yaml"
    assert sum(1 for f in modelos.carregar() if f.id == "tres_motivos") == 1


def test_cartoes_de_blocos_na_lista_de_formatos():
    cartoes = formatos.cartoes()
    motor = [c for c in cartoes if c["familia"] == "motor"]
    blocos = {c["id"]: c for c in cartoes if c["familia"] == "blocos"}
    assert len(motor) == len(formatos.FORMATOS) and all(c["aceita_campanha"] for c in motor)
    assert {"blocos", *(f"blocos.{f}" for f in FABRICA)} <= set(blocos)
    tres = blocos["blocos.tres_motivos"]
    assert tres["situacao"] == "pronto" and tres["receita"] == "blocos"
    assert tres["formato_blocos"] == "tres_motivos" and tres["aceita_campanha"] is False
    assert tres["custo"]["max_brl"] == 0 and tres["pede_do_dono"] and tres["entradas"]
    assert len(formatos.cartoes(incluir_blocos=False)) == len(formatos.FORMATOS)
    with pytest.raises(KeyError, match="ainda não entra em campanha"):
        formatos.obter("blocos.tres_motivos")


# ------------------------------------------------------------------ ponta a ponta


def _foto(destino: Path, fonte: str = "testsrc2", tamanho: str = "360x640") -> Path:
    junta = ":" if "=" in fonte else "="
    ffmpeg._ffmpeg("-f", "lavfi", "-i", f"{fonte}{junta}size={tamanho}:rate=1", "-frames:v", "1",
                   str(destino))  # fmt: skip
    return destino


def _arquivo(projeto: str, caminho: Path) -> str:
    with session_scope() as session:
        art = artifacts.put_file(session, caminho)
        procedencia.registrar(session, art, projeto=projeto, de="biblioteca", referencia=False,
                              evidencia=Evidence.EXTERNAL)  # fmt: skip
        return art.id


def test_tres_motivos_roda_de_ponta_a_ponta_com_material_sintetico(tmp_path):
    with session_scope() as session:
        projeto = services.create_project(session, "Três motivos").id
        p = services.get_project(session, projeto)
        oferta = ofertas.criar(session, p, {"nome": "Garrafa", "tipo": "produto_fisico"})
        ofertas.adicionar_material(session, oferta.id, _foto(tmp_path / "garrafa.png",
                                                             "smptebars"), origem="proprio")
        oferta_id = oferta.id
    selo = _arquivo(projeto, _foto(tmp_path / "selo.png", "color=c=white", "60x60"))
    formato = modelos.obter("tres_motivos")
    plano = modelos.montar_plano(formato, {
        "produto": oferta_id, "titulo": "3 motivos para ter", "motivo1": "Gelada",
        "motivo2": "Não vaza", "motivo3": "Cabe na bolsa", "imagem2": selo})  # fmt: skip
    plano["global"] |= PEQUENO
    motivo2 = next(b for b in plano["blocos"] if b["id"] == "motivo2")
    assert motivo2["sobreposicoes"][0]["imagem"] == selo
    assert all(not b.get("sobreposicoes") for b in plano["blocos"] if b["id"] != "motivo2")
    with session_scope() as session:
        job_id = engine.create_job(session, project_id=projeto, source_id=None,
                                   recipe_id="blocos", params={"plano": plano}).id  # fmt: skip
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        tarefas = {t.key: t for t in session.get(Job, job_id).tasks}
        final = tarefas["final/montar-blocos"].last_good_attempt
        assert final.cost_usd == 0 and final.evidence == Evidence.DETERMINISTIC
        assert [b["id"] for b in final.cost_basis["blocos"]] == [
            "titulo", "motivo1", "motivo2", "motivo3", "chamada"]  # fmt: skip
        video = artifacts.local_path(session.get(Artifact, final.outputs["video"]))
        info = ffmpeg.probe(video)
        assert info.duration == pytest.approx(13.5, abs=0.2)
        assert (info.width, info.height) == (216, 384)

"""Ficha feita fora (ChatGPT) e importada (SPEC-004, seção de 2026-12-10).

Pacote de pedidos (mesmos textos de `ficha.pedido_completo`), importação pelo nome do arquivo,
conferência pelo motor (conferente de teste na borda), evidência `externo`, custo zero,
reprovada fora, aprovação como versão nova. E `fabrica modelar --modo-referencia/--instrucao`.

Nada aqui usa rede, chave ou modelo baixado.
"""

from __future__ import annotations

import re
import struct
import zlib
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from fabrica import catalog, cli, engine, ficha, personagens, services
from fabrica.catalog import Entry
from fabrica.db import CharacterAsset, Evidence, Job, Status, session_scope
from fabrica.providers import register
from fabrica.providers.base import Cap, RunContext, RunResult

BIBLIA = {
    "aparencia": "mulher de 30 anos, cabelo castanho ondulado na altura do ombro, olhos verdes",
    "idade_aparente": 30,
    "nunca_muda": ["olhos verdes", "pinta acima do lábio"],
    "dentes": "retos, brancos naturais, sem espaço entre os da frente",
    "tracos_a_ignorar": ["tatuagem", "óculos"],
    "roupa_assinatura": "blazer verde-oliva sobre camiseta branca",
    "cenario_padrao": "home office claro com estante de livros e planta",
    "nao_e_pessoa_real": {"declarado": True, "data": "2026-12-10"},
    "busca_reversa": {"feita": True, "data": "2026-12-10"},
}
REPROVAR: set[str] = set()  # papéis que o conferente de teste reprova


class ConferenteTeste:
    """Dublê do medidor local (borda): reprova os papéis de REPROVAR, aprova os outros.
    Devolve "montagem" como o medidor local de verdade (sem IA)."""

    id = "conferente-teste"

    def run(self, ctx: RunContext) -> RunResult:
        papel = ctx.params.get("papel")
        ok = papel not in REPROVAR
        nota = 0.9 if ok else 0.12
        return RunResult(outputs={}, evidence=Evidence.DETERMINISTIC, model="dublê",
                         veredito={"aprovado": ok, "nota": nota, "limiar": 0.363,
                                   "motivo": "ok" if ok else "outra pessoa"})  # fmt: skip


register(ConferenteTeste())


@pytest.fixture(autouse=True)
def catalogo_com_dubles(monkeypatch: pytest.MonkeyPatch):
    original = catalog.load
    extra = (Entry("conferente-teste", Cap.FACE_SIMILARITY, "conferente-teste", "bancada"),)
    monkeypatch.setattr(catalog, "load", lambda path=catalog.CATALOG_PATH: original(path) + extra)
    REPROVAR.clear()


def _png(path: Path, largura: int = 64, altura: int = 96, cor: bytes = b"\x80\x80\x80") -> Path:
    def bloco(tipo: bytes, dados: bytes) -> bytes:
        return struct.pack(">I", len(dados)) + tipo + dados + struct.pack(
            ">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF)  # fmt: skip

    linhas = b"".join(b"\x00" + cor * largura for _ in range(altura))
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + bloco(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0))
        + bloco(b"IDAT", zlib.compress(linhas))
        + bloco(b"IEND", b"")
    )
    return path


def _personagem(*, mestre_real: bool = True, biblia: dict | None = None) -> str:
    """Personagem com mestre. `mestre_real`: o mestre (de um gerador simulado, só para ter um
    arquivo) é marcado como `generativo`, como o rosto-mestre de verdade da Lia."""
    with session_scope() as session:
        project = services.create_project(session, "Externa")
        character = services.create_character(session, project, "Lia Teste")
        personagens.salvar_biblia(session, character, biblia or BIBLIA)
        rostos = personagens.criar_rostos(session, character, quantidade=1, provedor="simulado")
        ids = (character.id, rostos.id)
    assert engine.run_job(ids[1]) == Status.DONE
    with session_scope() as session:
        character = personagens.get_character(session, ids[0])
        mestre = personagens.escolher_mestre(session, character, ids[1], "rosto01",
                                             aceitar_simulado=True)  # fmt: skip
        if mestre_real:
            mestre.meta = {**mestre.meta, "evidencia": Evidence.GENERATIVE}
    return ids[0]


def _pasta(tmp_path: Path, papeis: list[str], nome: str = "pasta") -> Path:
    pasta = tmp_path / nome
    pasta.mkdir(exist_ok=True)
    for i, papel in enumerate(papeis):
        _png(pasta / ficha.nome_externo(papel), cor=bytes([40 + i * 20, 90, 120]))
    return pasta


def _blocos_de_pedido(texto: str) -> dict[str, str]:
    """{arquivo: pedido} lidos do PEDIDOS.md (o pedido vem num bloco ```text)."""
    achados = re.findall(r"Salvar como: `([^`]+)`.*?```text\n(.*?)\n```", texto, re.S)
    return dict(achados)


# ------------------------------------------------------------------ nomes de arquivo


def test_nomes_de_arquivo_reversiveis_para_os_31_papeis():
    nomes = [ficha.nome_externo(p.papel) for p in ficha.POSES_COMPLETA]
    assert len(nomes) == len(set(nomes)) == 31
    for pose, nome in zip(ficha.POSES_COMPLETA, nomes, strict=True):
        assert ":" not in nome and re.fullmatch(r"\d{2}-[a-z0-9_-]+\.png", nome), nome
        assert ficha.papel_do_nome(nome) == pose.papel
        # o ChatGPT/Windows pode mudar maiúsculas e a extensão: continua casando
        assert ficha.papel_do_nome(nome.upper().replace(".PNG", ".webp")) == pose.papel
    assert ficha.nome_externo("perfil_esq") == "03-perfil_esq.png"
    assert ficha.nome_externo("expressao:sorriso_dentes") == "09-expressao-sorriso_dentes.png"
    # número errado, nome solto, extensão perigosa ou caminho: não casa
    for ruim in ("04-perfil_esq.png", "perfil_esq.png", "03-perfil_esq.png.exe",
                 "03-perfil_esq.svg", "../03-perfil_esq.png", "03-mestre.png", ""):  # fmt: skip
        assert ficha.papel_do_nome(ruim) is None, ruim
    assert "03-perfil_esq.png" in ficha.dica_do_nome("04-perfil_esq.png")


# ------------------------------------------------------------------ pacote de pedidos


def test_pacote_tem_os_mesmos_pedidos_da_ficha_na_ordem_certa(tmp_path: Path):
    character_id = _personagem()
    destino = tmp_path / "pacote"
    saida = CliRunner().invoke(cli.app, ["personagem", "pedidos", character_id,
                                         "--pasta", str(destino)])  # fmt: skip
    assert saida.exit_code == 0, saida.output
    assert "31 pedido(s)" in saida.output
    assert (destino / "00-rosto-mestre.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    leia = (destino / "LEIA-ME.md").read_text(encoding="utf-8")
    assert "ChatGPT" in leia and "00-rosto-mestre.png" in leia and "18-corpo_inteiro.png" in leia
    texto = (destino / "PEDIDOS.md").read_text(encoding="utf-8")
    blocos = _blocos_de_pedido(texto)
    assert len(blocos) == 31
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        biblia = personagens.biblia_do_pedido(character)
    for pose in ficha.POSES_COMPLETA:
        esperado = ficha.pedido_completo(pose.papel, biblia, ancora_corpo=pose.ancora_corpo)
        assert blocos[ficha.nome_externo(pose.papel)] == esperado, pose.papel
    # ordem: numerados de 01 a 31, corpo-mestre antes das poses que ancoram nele
    ordem = list(blocos)
    assert ordem == sorted(ordem)
    corpo = ordem.index(ficha.nome_externo(ficha.CORPO_MESTRE))
    for pose in ficha.POSES_COMPLETA:
        if pose.ancora_corpo:
            assert ordem.index(ficha.nome_externo(pose.papel)) > corpo
            trecho = texto.split(f"`{ficha.nome_externo(pose.papel)}`")[1].split("```text")[0]
            assert "18-corpo_inteiro.png" in trecho  # pede para anexar o corpo-mestre
    # só alguns grupos
    so = _pacote(character_id, tmp_path / "so", grupos=["dentes"])
    assert [p["arquivo"] for p in so["pedidos"]] == ["17-dentes.png"]


def _pacote(character_id: str, pasta: Path, **kw) -> dict:
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        return personagens.gerar_pacote_externo(session, character, pasta=pasta, **kw)


def test_pacote_avisa_o_que_falta_na_biblia_e_pula_o_ja_aprovado(tmp_path: Path):
    sem_cenario = {k: v for k, v in BIBLIA.items() if k != "cenario_padrao"}
    character_id = _personagem(biblia=sem_cenario)
    pacote = _pacote(character_id, tmp_path / "p")
    assert len(pacote["pedidos"]) == 28
    assert {f["papel"] for f in pacote["faltam_na_biblia"]} == {
        "cenario:frente", "cenario:esquerda", "cenario:direita"}  # fmt: skip
    assert "cenário padrão" in pacote["faltam_na_biblia"][0]["motivo"]
    # importa e aprova o close dos dentes: no pacote seguinte ele é pulado (a não ser --todos)
    resultado = personagens.importar_ficha_externa(
        character_id, _pasta(tmp_path, ["dentes"]), conferente="conferente-teste")
    with session_scope() as session:
        engine.approve_all(session, resultado["trabalho"])
    engine.run_job(resultado["trabalho"])
    with session_scope() as session:
        personagens.aprovar_ficha(session, personagens.get_character(session, character_id),
                                  resultado["trabalho"])  # fmt: skip
    de_novo = _pacote(character_id, tmp_path / "p")
    assert "dentes" in de_novo["pulados"] and len(de_novo["pedidos"]) == 27
    todos = _pacote(character_id, tmp_path / "p", todos=True)
    assert len(todos["pedidos"]) == 28


# ------------------------------------------------------------------ importar


def test_importacao_grava_externo_sem_custo_e_reprovada_nao_entra(tmp_path: Path):
    character_id = _personagem()
    REPROVAR.add("perfil_esq")
    pasta = _pasta(tmp_path, ["tres_quartos_esq", "perfil_esq", "dentes", "corpo_tres_quartos"])
    resultado = personagens.importar_ficha_externa(character_id, pasta,
                                                   conferente="conferente-teste")  # fmt: skip
    por_papel = {i["papel"]: i for i in resultado["imagens"]}
    assert por_papel["tres_quartos_esq"]["situacao"] == "aprovada"
    assert por_papel["dentes"]["situacao"] == "conferir no olho"
    reprovada = por_papel["perfil_esq"]
    assert reprovada["situacao"] == "reprovada" and reprovada["nota"] == pytest.approx(0.12)
    assert "gere de novo e salve com o mesmo nome" in reprovada["orientacao"]
    assert "03-perfil_esq.png" in reprovada["orientacao"]
    job_id = resultado["trabalho"]
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert job.params["externa"]["ferramenta"] == "ChatGPT"
        geradas = [t for t in job.tasks if t.capability == Cap.IMAGE_EDIT_IDENTITY]
        assert len(geradas) == 4
        for task in geradas:
            tentativa = task.last_good_attempt
            assert tentativa.evidence == Evidence.EXTERNAL  # nunca "generativo"
            assert tentativa.provider == "arquivo" and tentativa.cost_usd == 0
            assert "feita fora (ChatGPT)" in tentativa.cost_basis["declarado"]
            assert tentativa.duration_s >= 0 and tentativa.cost_basis["origem"].endswith(".png")
            # o pedido da etapa é o mesmo do pacote
            pose = ficha.POSES[task.params["papel"]]
            biblia = personagens.biblia_do_pedido(personagens.get_character(session,
                                                                            character_id))
            assert task.params["prompt"] == ficha.pedido_completo(
                pose.papel, biblia, ancora_corpo=pose.ancora_corpo)  # fmt: skip
        # nada cobrado em etapa nenhuma; e nenhuma refação (o arquivo não muda sozinho)
        tentativas = [a for t in job.tasks for a in t.attempts]
        assert sum(a.cost_usd for a in tentativas) == 0
        assert all(len(t.attempts) == 1 for t in job.tasks if t.status == Status.DONE)
        # conferência aconteceu pelo motor, com o conferente pedido
        conf = next(t for t in job.tasks if t.key == "tres_quartos_esq/conferir")
        assert conf.last_attempt.provider == "conferente-teste"
    # o olho do fundador aprova o close dos dentes; a reprovada fica de fora
    with session_scope() as session:
        lote = engine.approve_all(session, job_id)
        assert lote["aprovadas"] == ["dentes/gerar"]
    assert engine.run_job(job_id) == Status.WAITING  # só a reprovada espera
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        criadas = personagens.aprovar_ficha(session, character, job_id)
        assert sorted(a.role for a in criadas) == ["corpo_tres_quartos", "dentes",
                                                   "tres_quartos_esq"]  # fmt: skip
        for asset in criadas:
            assert asset.meta["evidencia"] == Evidence.EXTERNAL
            assert asset.meta["procedencia"] == personagens.PROCEDENCIA_EXTERNA
            assert asset.meta["provedor"] == "arquivo"
        assert personagens.versao_da_ficha(character) == 1
        assert "perfil_esq" not in personagens.ficha_do_personagem(character)

    # gerou de novo o perfil e salvou com o mesmo nome: importa só ele (o resto já aprovado)
    REPROVAR.clear()
    resultado2 = personagens.importar_ficha_externa(character_id, pasta,
                                                    conferente="conferente-teste")  # fmt: skip
    assert [i["papel"] for i in resultado2["imagens"]] == ["perfil_esq"]
    assert set(resultado2["pulados"]) == {"tres_quartos_esq", "dentes", "corpo_tres_quartos"}
    assert engine.run_job(resultado2["trabalho"]) == Status.DONE
    with session_scope() as session:
        character = personagens.get_character(session, character_id)
        personagens.aprovar_ficha(session, character, resultado2["trabalho"])
        assert personagens.versao_da_ficha(character) == 2
        assert "perfil_esq" in personagens.ficha_do_personagem(character)
        assert character.bible["ficha_versoes"][1]["papeis"] == ["perfil_esq"]


def test_importacao_recusa_o_que_nao_e_imagem_e_lista_o_que_sobrou(tmp_path: Path):
    character_id = _personagem()
    pasta = _pasta(tmp_path, ["tres_quartos_esq"])
    (pasta / ficha.nome_externo("perfil_esq")).write_text("<html>não sou imagem</html>")
    (pasta / ficha.nome_externo("de_cima")).write_bytes(b"\x89PNG\r\n\x1a\n" + b"lixo" * 10)
    _png(pasta / "foto-aleatoria.png")
    _png(pasta / "04-perfil_esq.png")  # número errado
    _png(pasta / "03-perfil_esq.png.lnk")
    (pasta / "subpasta").mkdir()
    (pasta / "LEIA-ME.md").write_text("pacote", encoding="utf-8")  # do próprio pacote: ignora
    saida = CliRunner().invoke(cli.app, ["personagem", "importar", character_id, str(pasta),
                                         "--provedor-conferente", "conferente-teste"])  # fmt: skip
    assert saida.exit_code == 0, saida.output
    texto = saida.output
    assert "não é uma imagem" in texto and "03-perfil_esq.png" in texto
    assert "05-de_cima.png" in texto
    assert "foto-aleatoria.png" in texto and "não reconhecido" in texto
    assert "04-perfil_esq.png" in texto and "o certo é 03-perfil_esq.png" in texto
    assert "03-perfil_esq.png.lnk" in texto and "subpasta" in texto
    assert "LEIA-ME.md" not in texto
    assert "Faltam 30" in texto
    with session_scope() as session:
        job = session.query(Job).filter(Job.recipe == "ficha").one()
        assert [t.params["papel"] for t in job.tasks
                if t.capability == Cap.IMAGE_EDIT_IDENTITY] == ["tres_quartos_esq"]  # fmt: skip


def test_importacao_sem_nenhuma_imagem_valida_nao_cria_trabalho(tmp_path: Path):
    character_id = _personagem()
    pasta = tmp_path / "vazia"
    pasta.mkdir()
    (pasta / ficha.nome_externo("dentes")).write_bytes(b"GIF89a" + b"\x00" * 40)
    grande = pasta / ficha.nome_externo("nuca")
    _png(grande)
    with grande.open("ab") as f:
        f.truncate(ficha.EXTERNA_MAX_MB * 1024 * 1024 + 1)
    with pytest.raises(services.ServiceError) as erro:
        personagens.importar_ficha_externa(character_id, pasta, conferente="conferente-teste")
    mensagem = str(erro.value)
    assert "17-dentes.png" in mensagem and "07-nuca.png" in mensagem and "MB" in mensagem
    with pytest.raises(services.ServiceError, match="não existe"):
        personagens.importar_ficha_externa(character_id, tmp_path / "nada")
    with session_scope() as session:
        assert session.query(Job).filter(Job.recipe == "ficha").count() == 0


def test_link_na_pasta_nao_e_seguido(tmp_path: Path):
    character_id = _personagem()
    fora = _png(tmp_path / "fora.png")
    pasta = _pasta(tmp_path, ["tres_quartos_esq"])
    try:
        (pasta / ficha.nome_externo("perfil_esq")).symlink_to(fora)
    except OSError:
        pytest.skip("este Windows não deixa criar link sem permissão de administrador")
    resultado = personagens.importar_ficha_externa(character_id, pasta,
                                                   conferente="conferente-teste")  # fmt: skip
    assert [i["papel"] for i in resultado["imagens"]] == ["tres_quartos_esq"]
    assert any("atalho" in r["motivo"] for r in resultado["recusados"])


def test_conferente_simulado_nao_julga_rosto_mestre_de_verdade(tmp_path: Path):
    character_id = _personagem()
    with pytest.raises(services.ServiceError, match="conferente de teste"):
        personagens.importar_ficha_externa(character_id, _pasta(tmp_path, ["dentes"]),
                                           conferente="simulado-semelhanca")  # fmt: skip
    with session_scope() as session:
        assert session.query(Job).filter(Job.recipe == "ficha").count() == 0
        assert session.query(CharacterAsset).count() == 1  # só o rosto-mestre


# ------------------------------------------------------------------ modelar pela linha de comando


def test_modelar_cli_passa_modo_de_referencia_e_instrucao(monkeypatch: pytest.MonkeyPatch):
    capturado: dict = {}

    def criar(session, **kw):
        capturado.update(kw["params"])
        raise services.ServiceError("parei aqui (teste)")

    monkeypatch.setattr(services, "get_source",
                        lambda session, fonte: SimpleNamespace(project_id="p", project=None))
    monkeypatch.setattr(cli, "_criar_com_padroes", criar)
    saida = CliRunner().invoke(cli.app, ["modelar", "src_x", "--modo-referencia", "movimento",
                                         "--instrucao", "  trocar o moletom pela jaqueta  "])
    assert saida.exit_code == 1 and "parei aqui" in saida.output
    assert capturado["modo"] == "movimento"
    assert capturado["instrucao"] == "trocar o moletom pela jaqueta"
    capturado.clear()
    vazia = CliRunner().invoke(cli.app, ["modelar", "src_x", "--instrucao", "   "])
    assert "instrucao" not in capturado and "parei aqui" in vazia.output
    ruim = CliRunner().invoke(cli.app, ["modelar", "src_x", "--modo-referencia", "copiar"])
    assert ruim.exit_code != 0 and "trocar" in ruim.output and "movimento" in ruim.output

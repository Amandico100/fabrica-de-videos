"""Receita genérica `blocos`: o vídeo é uma sequência de blocos (fatia F3).

Lê `params["plano"]` (o plano já aprovado; ele fica fixo no trabalho), confere com
`fabrica/blocos/plano.py`, chama o tipo de cada bloco (cada um devolve as suas etapas e a
referência do vídeo dele) e termina em `final/montar-blocos` (capacidade `compose.blocks`):
junta os blocos na ordem, com transição, texto de tela por bloco, imagens por cima e chamada
final. Com música (`global.trilha`) ou legenda (`global.legendas`), entra o acabamento que já
existe (`recipes._finishing_specs`).

Blocos animados (F4, `fabrica/blocos/tipo_placa.py`): cada um planeja as suas imagens-base e
devolve itens de placa; aqui eles viram UMA etapa `placa/animar` para o trabalho inteiro (uma
sessão de placa, com teto), e o vídeo de cada bloco animado sai dela.

Procedência honesta: se algum material de bloco descende de terceiros (vídeo de origem
"referência" ou material de oferta com origem "terceiros"), a etapa final carrega isso em
`params.procedencia`, e o motor marca cada arquivo gerado a partir dele como de terceiros.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fabrica import blocos as registro
from fabrica import recipes
from fabrica.blocos import plano as plano_mod
from fabrica.blocos.contexto import Contexto
from fabrica.db import Job, Rights, Shot, Source
from fabrica.providers.base import Cap
from fabrica.recipes import Campo, Recipe, TaskSpec, register

CHAVE_FINAL = "final/montar-blocos"
recipes.DELIVERY_ORDER += (CHAVE_FINAL,)  # sem acabamento, o vídeo entregue é o montado
EXT_AUDIO = frozenset({".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".opus"})


def _sessao(job: Job) -> Any:
    from sqlalchemy.orm import object_session

    return object_session(job)


def _conferir_trilha(trilha: str) -> None:
    caminho = Path(trilha)
    if caminho.suffix.lower() not in EXT_AUDIO:
        raise ValueError(f"a música '{caminho.name}' não é um arquivo de áudio (use "
                         f"{', '.join(sorted(EXT_AUDIO))})")  # fmt: skip
    if not caminho.is_file():
        raise ValueError(f"não achei a música '{trilha}': confira o caminho do arquivo (ou deixe "
                         "vazio e escolha a música no aplicativo ao postar)")  # fmt: skip


def _plan_blocos(job: Job, source: Source | None, shots: list[Shot]) -> list[TaskSpec]:
    bruto = job.params.get("plano")
    if bruto in (None, "", {}):
        raise ValueError("mande o plano do vídeo (campo 'plano', em JSON, com a lista de blocos)")
    plano = plano_mod.normalizar(bruto)
    global_ = plano["global"]
    if global_["trilha"]:
        _conferir_trilha(global_["trilha"])
    contexto = Contexto(job, source, shots, plano, session=_sessao(job))
    specs: list[TaskSpec] = []
    videos: list[dict[str, str]] = []
    de_terceiros: list[str] = []
    itens_de_placa: list[dict[str, Any]] = []
    gerados: list[str] = []
    for bloco in plano["blocos"]:
        tipo = registro.obter(bloco["tipo"])
        assert tipo.planejar is not None  # o plano já recusou os não construídos
        saida = tipo.planejar(bloco, contexto)
        specs += saida.specs
        videos.append(saida.video)
        itens_de_placa += saida.itens_de_placa
        if saida.terceiros or any(s.params.get("terceiros") for s in saida.specs):
            de_terceiros.append(bloco["id"])
        if saida.gerado_por_ia:
            gerados.append(bloco["id"])
    if itens_de_placa:
        # Todos os blocos animados numa etapa só (uma sessão de placa por trabalho, com teto).
        # Quem depende dela (ex.: a colagem de um bloco com várias tomadas) vem depois.
        from fabrica.blocos import tipo_placa

        placa = tipo_placa.etapa_da_placa(itens_de_placa, contexto)
        antes = [s for s in specs if placa.key not in s.depends_on]
        specs = [*antes, placa, *(s for s in specs if placa.key in s.depends_on)]
    imagens: list[str] = []
    for bloco in plano["blocos"]:
        for s in bloco["sobreposicoes"]:
            tipo_arquivo, terceiros = contexto.artefato(
                s["imagem"], f"bloco '{bloco['id']}', imagem por cima")
            if tipo_arquivo != "foto":
                raise ValueError(f"bloco '{bloco['id']}': a imagem por cima '{s['imagem']}' é um "
                                 "vídeo; use uma imagem (png ou jpg)")  # fmt: skip
            if terceiros and bloco["id"] not in de_terceiros:
                de_terceiros.append(bloco["id"])
            if s["imagem"] not in imagens:
                imagens.append(s["imagem"])
    fonte_de_terceiros = source is not None and source.rights == Rights.REFERENCE
    procedencia = {
        "terceiros": bool(de_terceiros),
        "blocos_de_terceiros": de_terceiros,
        "fonte_do_trabalho": ({"id": source.id, "direitos": source.rights}
                              if source is not None else None),
        "gerado_por_ia": bool(gerados),  # blocos animados: imagem refeita por IA na placa
        "blocos_gerados_por_ia": gerados,
        "aviso": ("há material de terceiros: use só como apoio (conteúdo não original é "
                  "punido pelas redes) e ele nunca vai para serviço de fora sem a trava do "
                  "projeto deixar" if de_terceiros or fonte_de_terceiros else ""),
    }  # fmt: skip
    inputs: dict[str, Any] = {"blocos": videos}
    if imagens:
        inputs["imagens"] = [{"artifact": a} for a in imagens]
    specs.append(TaskSpec(
        key=CHAVE_FINAL, capability=Cap.COMPOSE_BLOCKS, inputs=inputs,
        params={"etapa": "montar", "plano": plano, "imagens_ids": imagens,
                "procedencia": procedencia},
        depends_on=list(dict.fromkeys(v["task"] for v in videos)),
    ))  # fmt: skip
    acabamento: dict[str, Any] = {"som": bool(global_["trilha"]),
                                  "legendas": bool(global_["legendas"]), "cameras": False}
    if global_["trilha"]:
        acabamento |= {"trilha": global_["trilha"], "efeitos": "nenhum"}
    if acabamento["som"] or acabamento["legendas"]:
        finishing, _ = recipes._finishing_specs(acabamento, CHAVE_FINAL)
        specs += finishing
    return specs


def exemplo() -> dict[str, Any]:
    """Um plano curto que funciona (troque os ids pelos arquivos do seu projeto)."""
    return {
        "formato": "ugc",
        "global": {"estilo": "classico", "chamada": "Link na bio"},
        "blocos": [
            {"id": "gancho", "tipo": "cartela_de_texto", "duracao_s": 2,
             "texto": {"tela": "Você está limpando errado"}, "estilo": {"entrada": "pop"}},
            {"id": "produto", "tipo": "close_do_produto", "duracao_s": 3,
             "fonte": {"material": "art_FOTO_DO_PRODUTO"}, "texto": {"tela": "Olha isso"},
             "estilo": {"transicao": "fusao", "camera": "aproximar"},
             "sobreposicoes": [{"imagem": "art_SELO", "de_s": 0.5, "ate_s": 2.5,
                                "posicao": "canto_direito"}]},
            {"id": "app", "tipo": "tela_de_aplicativo", "duracao_s": 3,
             "fonte": {"material": "art_GRAVACAO_DE_TELA"}, "estilo": {"quadro": "celular"}},
            {"id": "resultado", "tipo": "antes_e_depois", "duracao_s": 3,
             "fonte": {"material": ["art_ANTES", "art_DEPOIS"]},
             "estilo": {"comparacao": "cortina", "transicao": "fusao"}},
        ],
    }  # fmt: skip


def _provedores_padrao(params: dict[str, Any]) -> dict[str, str]:
    from fabrica.blocos import tipo_placa

    return tipo_placa.provedores_padrao(params.get("plano"))


register(Recipe(
    id="blocos",
    title="Vídeo por blocos (formato livre)",
    description=(
        "Monte qualquer formato como uma sequência de blocos: cartela de texto, close do "
        "produto, imagem de apoio, tela de aplicativo, antes e depois (grátis, nesta máquina, "
        "com o seu material real) e blocos animados com o personagem do projeto — fala para a "
        "câmera e produto na mão — feitos a partir de um trecho do vídeo de origem (imagem-base "
        "aprovada por você + uma sessão de placa alugada para todos os blocos animados; a fala "
        "vira a voz do personagem). Cada bloco tem o seu tempo, estilo de texto, transição e "
        f"imagens por cima. Tipos que já funcionam: {', '.join(registro.construidos())}."
    ),
    plan=_plan_blocos,
    campos=(
        Campo("plano", "Plano do vídeo (JSON)", "texto_longo", obrigatorio=True, grupo="Plano",
              ajuda="A lista de blocos: tipo, duração, material, texto, estilo e imagens por "
              "cima de cada um. O plano fica fixo no trabalho."),
        Campo("teto_placa_usd", "Teto da placa (US$)", "numero", grupo="Placa alugada",
              ajuda="Só com blocos animados: o máximo que a sessão de placa pode gastar. Vazio = "
              "o teto sugerido pela estimativa."),
    ),
    precisa_de_fonte=False,  # o material pode vir da biblioteca e das ofertas
    provedores_padrao=_provedores_padrao,
    params_help={
        "plano": "o plano do vídeo: {formato, global: {estilo, trilha, chamada, qualidade, "
        "resolucao_placa}, "
        "blocos: [{id, tipo, duracao_s, fonte, elementos, texto, estilo, sobreposicoes, "
        "instrucao}]}",
        "teto_placa_usd": "teto da sessão de placa dos blocos animados (US$)",
        "resolucao_placa": "blocos animados: 480 (padrão, 480×832) ou 720 (720×1280, letras "
        "pequenas como o rótulo do produto); global.resolucao_placa do plano vale mais",
    },
))  # fmt: skip

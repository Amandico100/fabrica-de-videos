"""Formatos como cartões (SPEC-020): os "aplicativos" do dono, um cartão por formato.

Cada cartão descreve o formato em português simples, o que ele pede do dono, o custo por
vídeo com a marca de confiança (📊 medido, 🧮 calculado, 💭 estimado) e qual receita do
motor o executa. A situação (`pronto` ou `em_construcao`) é DESCOBERTA na hora, consultando
o registro de receitas: quando uma receita nova é registrada, o cartão vira `pronto` sozinho,
sem depender da ordem em que as receitas são construídas.

Fonte dos números: tabela 5.1 de docs/PLANO-MAQUINA-DE-VENDAS.md (valores em reais).
"""

from __future__ import annotations

import importlib
import logging
import pkgutil
from dataclasses import dataclass, field
from typing import Any

import fabrica
from fabrica import recipes

log = logging.getLogger("fabrica.formatos")

MARCAS = {"medido": "📊", "calculado": "🧮", "estimado": "💭"}


@dataclass(frozen=True)
class Formato:
    id: str
    ordem: int
    nome: str
    descricao: str
    pede_do_dono: tuple[str, ...]
    custo_min_brl: float
    custo_max_brl: float
    custo_por: str
    marca: str  # medido | calculado | estimado
    # Receitas que executam o formato, em ordem de preferência: vale a primeira registrada.
    receitas: tuple[str, ...] = ()
    tem_rosto: bool = False
    # Selo de IA: "sempre" (há pessoa/voz/cena gerada) ou "so_se_houver_ia".
    selo_ia: str = "sempre"
    precisa_de_fonte: bool = False  # vale enquanto a receita não estiver registrada
    bloqueio: str | None = None  # por que ainda não existe (quando não há receita)
    params_padrao: dict[str, Any] = field(default_factory=dict)


FORMATOS: tuple[Formato, ...] = (
    Formato(
        id="produto_narrado", ordem=1,
        nome="Filmagem do produto + texto + música ou narração",
        descricao="O produto real, filmado ou fotografado por você, com frases curtas na tela "
        "(inclui o \"3 motivos para ter\") e música ou narração. O produto nunca é redesenhado.",
        pede_do_dono=("fotos e vídeos reais do produto (na oferta)", "o link de afiliado",
                      "o que pode e o que não pode ser dito"),
        custo_min_brl=0.01, custo_max_brl=0.35, custo_por="vídeo", marca="calculado",
        receitas=("produto_narrado",), selo_ia="so_se_houver_ia",
    ),
    Formato(
        id="achadinhos", ordem=2, nome="Achadinhos em lista",
        descricao="De 3 a 6 produtos em sequência, cada um com o nome, o preço e uma frase. "
        "Bom para casa e cozinha e para a Shopee.",
        pede_do_dono=("de 3 a 6 ofertas com fotos ou vídeos reais", "os links de afiliado"),
        custo_min_brl=0.05, custo_max_brl=0.40, custo_por="vídeo", marca="calculado",
        receitas=("achadinhos",), selo_ia="so_se_houver_ia",
    ),
    Formato(
        id="roupa_dobrada", ordem=3, nome="Roupa como produto (mãos e peça dobrada)",
        descricao="A peça real sobre uma superfície bonita, mostrada pelas mãos, com texto e "
        "música. Usa a mesma receita da filmagem do produto.",
        pede_do_dono=("a peça em mãos, filmada de 3 ou 4 ângulos", "o link de afiliado"),
        custo_min_brl=0.05, custo_max_brl=0.40, custo_por="vídeo", marca="calculado",
        receitas=("roupa_dobrada", "produto_narrado"), selo_ia="so_se_houver_ia",
    ),
    Formato(
        id="carrossel", ordem=4, nome="Carrossel \"de revista\"",
        descricao="De 3 a 8 fotos do personagem usando a peça, como post separado no "
        "Instagram.",
        pede_do_dono=("a peça (fotos reais)", "o personagem do projeto"),
        custo_min_brl=0.03, custo_max_brl=0.30, custo_por="post", marca="calculado",
        receitas=("carrossel",), tem_rosto=True,
        bloqueio="falta a receita no motor e a prova de que a peça sai igual à foto (prova P2)",
    ),
    Formato(
        id="produto_na_mao", ordem=5, nome="Produto na mão, sem rosto",
        descricao="Mãos usando o produto; fundo e mãos trocados pela IA; o produto real é "
        "colado de volta por cima e conferido contra a foto.",
        pede_do_dono=("vídeo real do produto em uso (20 a 60 segundos)", "o link de afiliado"),
        custo_min_brl=0.50, custo_max_brl=1.00, custo_por="15 s", marca="calculado",
        receitas=("produto_na_mao",),
        bloqueio="falta a receita no motor e a prova de que o produto real volta por cima sem "
        "costura aparente (prova P1)",
    ),
    Formato(
        id="manequim", ordem=6, nome="Manequim com a roupa",
        descricao="Um corpo vestindo a peça, girando, com troca de cor. A peça precisa sair "
        "igual à real (conferência lado a lado com as fotos).",
        pede_do_dono=("fotos reais da peça (frente, costas, detalhe)", "o link de afiliado"),
        custo_min_brl=0.15, custo_max_brl=1.60, custo_por="10 s", marca="calculado",
        receitas=("manequim",),
        bloqueio="falta a receita no motor e a prova de que a cor e a estampa saem iguais às "
        "fotos (prova P2)",
    ),
    Formato(
        id="receita_curta", ordem=7, nome="Receita curta com o utensílio",
        descricao="Mãos cozinhando com o produto, em poucos passos.",
        pede_do_dono=("o utensílio real filmado", "a receita"),
        custo_min_brl=0.50, custo_max_brl=1.00, custo_por="15 s", marca="estimado",
        receitas=("receita_curta",),
        bloqueio="falta a receita no motor (mãos cozinhando com o utensílio real)",
    ),
    Formato(
        id="mascote", ordem=8, nome="Mascote ou animal falante",
        descricao="Um personagem claramente não humano (pet, mascote) apresentando o produto.",
        pede_do_dono=("a oferta", "a escolha do mascote"),
        custo_min_brl=0.30, custo_max_brl=2.80, custo_por="20 s", marca="estimado",
        receitas=("mascote",),
        bloqueio="falta a receita no motor (personagem não humano falando)",
    ),
    Formato(
        id="apresentador_ia", ordem=9, nome="Apresentador de IA criado do zero (UGC)",
        descricao="Uma pessoa criada pela IA falando para a câmera com o produto. O jeito mais "
        "natural: você grava a fala (a fábrica converte para a voz do personagem); a voz criada "
        "a partir do texto também existe, mas ainda soa sintética. Este formato ainda não foi "
        "provado em placa de verdade dentro do motor.",
        pede_do_dono=("o personagem do projeto (imagem e voz)", "a oferta",
                      "a fala gravada (melhor) ou o roteiro"),
        # Cálculo: ≈ R$ 0,70 de placa por 9 s de vídeo (≈ R$ 3,30/min), mais a imagem do
        # apresentador uma vez por personagem (custo de projeto, fora desta faixa).
        custo_min_brl=0.60, custo_max_brl=0.80, custo_por="9 s", marca="calculado",
        receitas=("apresentador_ia", "ugc"), tem_rosto=True,
    ),
    Formato(
        id="especialista", ordem=10, nome="Especialista modelado",
        descricao="O nosso personagem com a atuação de um vídeo que já funcionou (de outra "
        "pessoa ou gravado por você): mesma fala e mesmo ritmo, rosto, roupa e cenário novos.",
        pede_do_dono=("o vídeo de referência (um por vídeo do lote)", "o personagem do projeto"),
        custo_min_brl=0.84, custo_max_brl=2.86, custo_por="15 s", marca="calculado",
        receitas=("modelar",), tem_rosto=True, precisa_de_fonte=True,
    ),
)  # fmt: skip
POR_ID = {f.id: f for f in FORMATOS}

_PACOTES_DE_RECEITA = "receitas_"  # módulos fabrica/receitas_*.py registram receitas ao importar
_falhas_ao_carregar: dict[str, str] = {}
_carregou = False
# Que receitas cada módulo registra: com o módulo quebrado, o cartão diz o erro de carga.
RECEITAS_DO_MODULO = {"fabrica.receitas_loja": ("produto_narrado", "achadinhos", "copy_loja"),
                      "fabrica.receitas_fala": ("apresentador_ia",),
                      "fabrica.receitas_blocos": ("blocos",)}


def carregar_receitas_extras(*, de_novo: bool = False) -> dict[str, str]:
    """Importa os módulos `fabrica/receitas_*.py` (receitas de outros construtores), UMA vez
    por processo (achado E7: antes tentava de novo a cada pedido do painel).

    Módulo com erro não derruba a lista de formatos: o erro fica anotado, o cartão sai
    `em_construcao` com "erro ao carregar" no bloqueio e `/api/saude` mostra o erro.
    Devolve {módulo: erro} dos que falharam.
    """
    global _carregou
    if _carregou and not de_novo:
        return erros_de_carga()
    _carregou = True
    for info in pkgutil.iter_modules(fabrica.__path__):
        if not info.name.startswith(_PACOTES_DE_RECEITA):
            continue
        nome = f"fabrica.{info.name}"
        try:
            importlib.import_module(nome)
            _falhas_ao_carregar.pop(nome, None)
        except Exception as exc:  # noqa: BLE001 - receita em construção não derruba o painel
            log.warning("não consegui carregar %s: %r", nome, exc)
            _falhas_ao_carregar[nome] = repr(exc)
    return erros_de_carga()


def erros_de_carga() -> dict[str, str]:
    """{módulo: erro} das receitas que não carregaram (as de `recipes.py` e as extras)."""
    return {**getattr(recipes, "ERROS_DE_CARGA", {}), **_falhas_ao_carregar}


def _erro_da_receita(receita: str) -> str | None:
    for modulo, erro in erros_de_carga().items():
        if receita in RECEITAS_DO_MODULO.get(modulo, ()):
            return erro
    return None


def _registradas() -> dict[str, recipes.Recipe]:
    carregar_receitas_extras()
    return {r.id: r for r in recipes.all_recipes()}


def receita_de(
    formato: Formato, registradas: dict[str, recipes.Recipe] | None = None
) -> str | None:
    """A receita que executa o formato agora (a primeira registrada), ou None."""
    registradas = _registradas() if registradas is None else registradas
    return next((r for r in formato.receitas if r in registradas), None)


def obter(formato_id: str) -> Formato:
    try:
        return POR_ID[formato_id]
    except KeyError:
        if formato_id == "blocos" or formato_id.startswith("blocos."):
            raise KeyError(
                f"'{formato_id}' é um formato de blocos: ainda não entra em campanha. Crie os "
                "vídeos pelo formato de blocos (POST /api/blocos/trabalhos ou "
                "'fabrica blocos criar')"
            ) from None
        raise KeyError(
            f"formato '{formato_id}' não existe (disponíveis: {', '.join(POR_ID)})"
        ) from None


def _brl(valor: float) -> str:
    return f"{valor:.2f}".replace(".", ",")


def custo(formato: Formato) -> dict[str, Any]:
    simbolo = MARCAS[formato.marca]
    return {
        "min_brl": formato.custo_min_brl,
        "max_brl": formato.custo_max_brl,
        "por": formato.custo_por,
        "marca": formato.marca,
        "simbolo": simbolo,
        "texto": f"R$ {_brl(formato.custo_min_brl)} a {_brl(formato.custo_max_brl)} por "
        f"{formato.custo_por} {simbolo}",
    }


def cartao(formato: Formato, registradas: dict[str, recipes.Recipe] | None = None) -> dict:
    registradas = _registradas() if registradas is None else registradas
    receita = receita_de(formato, registradas)
    planejada = formato.receitas[0] if formato.receitas else None
    precisa_de_fonte = (
        registradas[receita].precisa_de_fonte if receita else formato.precisa_de_fonte
    )
    bloqueio = None
    if receita is None:
        erro = next((e for r in formato.receitas if (e := _erro_da_receita(r))), None)
        if erro:
            bloqueio = (f"erro ao carregar a receita: {erro}. É defeito da fábrica, não do seu "
                        "pedido: avise o suporte técnico")  # fmt: skip
        else:
            bloqueio = formato.bloqueio or "falta a receita no motor"
    return {
        "id": formato.id,
        "ordem": formato.ordem,
        "nome": formato.nome,
        "descricao": formato.descricao,
        "receita": receita or planejada,
        "receita_registrada": receita is not None,
        "situacao": "pronto" if receita else "em_construcao",
        "bloqueio": bloqueio,
        "pede_do_dono": list(formato.pede_do_dono),
        "custo": custo(formato),
        "tem_rosto": formato.tem_rosto,
        "selo_ia": formato.selo_ia,
        "precisa_de_fonte": precisa_de_fonte,
        "estrategia": estrategia(formato.id),
        "familia": "motor",  # "blocos" = formato de blocos (F6), fora de campanha
        "aceita_campanha": True,
    }


def cartoes(*, incluir_blocos: bool = True) -> list[dict[str, Any]]:
    """Os cartões do motor e, depois deles, os formatos de blocos (F6: um arquivo YAML por
    formato, `familia: "blocos"`, criados por POST /api/blocos/trabalhos, fora de campanha)."""
    registradas = _registradas()
    lista = [cartao(f, registradas) for f in FORMATOS]
    if incluir_blocos:
        try:
            from fabrica.blocos import modelos

            lista += modelos.cartoes(set(registradas), ordem_inicial=len(FORMATOS) + 90)
        except Exception as exc:  # noqa: BLE001 - formato de blocos quebrado não derruba a lista
            log.warning("não consegui listar os formatos de blocos: %r", exc)
    return lista


# ---------------------------------------------------------------- estratégia de venda
#
# "Um formato tem que ter uma estratégia de vendas; e aí eu posso replicar isso" (dono,
# 11/12). Fontes: R23 §2–3, §6–7 e §10; R22 §1; R19 §4–7; R21 §2; plano seções 5 e 7.
# Marcas: 📊 medido/fonte oficial · 🧮 calculado · 💭 estimativa (recalibrar com ~300 vídeos
# reais). Ganchos são "modelos de trabalho, não dados" (R23 §2.3). Nada aqui é número de
# mercado inventado: o que não está nas pesquisas fica marcado como não confirmado.

LINK_POR_REDE: dict[str, str] = {
    "tiktok": "marque o produto do TikTok Shop no app em cada post (é o que conta a venda) e "
    "deixe na bio o link da página de links do projeto; em conta pessoal, link na bio só "
    "libera com um mínimo de seguidores (número não confirmado 💭)",
    "instagram": "link na bio (até 5 links 💭, regra de 2023 não reconfirmada) e etiqueta de "
    "produto marcada no app",
    "facebook": "o Reels sai da mesma conta do Instagram; onde vai o link não está confirmado: "
    "use a bio da página e a legenda 💭",
    "youtube": "links do canal; o lugar exato do link no Shorts não está confirmado 💭",
    "shopee": "insira o produto no vídeo pelo app da Shopee: é o produto inserido que gera "
    "comissão 📊",
    "kwai": "postagem só pelo app; o Kwai Shop paga comissão por produto (relato, não "
    "confirmado 💭); onde vai o link não está confirmado",
    "mercadolivre": "o link de afiliado do Mercado Livre vai na bio e na legenda das outras "
    "redes (Reels, Shorts, Kwai) 💭; o lugar no próprio Mercado Livre não está confirmado",
    "outra": "link na bio e na legenda",
}

MEDICAO: dict[str, Any] = {
    "regua": "a mediana da própria conta nos últimos 30 posts (nunca a média)",
    "24h": "retenção nos 3 primeiros segundos abaixo de 70% da mediana tira o gancho da fila",
    "72h_promissor": "3 vezes a mediana de visualizações da conta, ou envios entre os 25% "
    "melhores da conta",
    "7d_vencedor": "o promissor cuja comissão por mil visualizações ficou na mediana da conta "
    "ou acima (em conta que ainda não vende: cliques no link)",
    "vencedor_dispara": "até 3 ganchos novos na mesma conta, ângulos novos e repostagem limpa "
    "nas outras redes",
    "arquivar": "produto sem vencedor depois de 40 a 60 vídeos somando todas as redes 🧮",
    "aviso_nao_original": "30 dias sem variação naquela conta",
    "marca": "💭",
    "fonte": "plano 7.4; R23 §7.3 e §10.1",
}

CADENCIA: dict[str, str] = {
    "conta_nova": "1 a 2 vídeos por dia; no máximo 3 💭",
    "depois": "4 ou 5 por dia só depois de 30 dias sem nenhum aviso da rede 💭",
    "horario_inicial": "tarde de dia útil, das 13 h às 18 h 💭 (testar e ajustar pela conta)",
    "variacoes": "no máximo 3 variações do mesmo vídeo-base por conta, com 48 horas entre "
    "elas; cada variação muda pelo menos 2 coisas de verdade (gancho, voz, cena, ordem) 💭",
}

REGRAS_COMUNS: tuple[str, ...] = (
    "selo de IA ligado sempre que houver voz, imagem, pessoa ou cena gerada 📊 (TikTok, "
    "Shopee, YouTube e Meta); vídeo só com filmagem real e texto não leva selo",
    "aviso de publicidade (#publi) em toda postagem de afiliado 📊 (guia do CONAR)",
    "nada de vídeo idêntico ou quase idêntico: trocar só a legenda não conta como novo 📊",
    "sem depoimento de cliente inventado, sem bastidor de pedidos inventado, sem antes e "
    "depois de beleza ou saúde feito com IA",
    "o produto aparece já no primeiro quadro e é o produto real, sem redesenho 📊",
    "vídeo de loja leva pelo menos 3 segundos de imagem real em movimento (regra dos EUA, "
    "fonte secundária 💭)",
    "música: no TikTok só a biblioteca comercial, escolhida no app; na Shopee só música sem "
    "direito autoral 📊",
)

_CHAMADAS_LOJA = (
    "Toca no carrinho laranja e garante o seu antes que acabe",
    "O link está aqui embaixo: corre que o preço muda",
)
_ESTRUTURA_LOJA = (
    {"parte": "gancho", "segundos": "0–3", "o_que": "produto no 1º quadro + frase de preço, "
     "curiosidade ou POV na tela"},
    {"parte": "prova", "segundos": "3–15", "o_que": "o produto real em uso, 2 ou 3 "
     "benefícios curtos, preço e escassez (frete grátis, desconto, tempo limitado)"},
    {"parte": "chamada", "segundos": "últimos 2–3", "o_que": "dizer exatamente o que fazer, "
     "com seta para o link 📊 (roteiro oficial do TikTok Shop)"},
)  # fmt: skip


def _estrategia(
    *,
    serve_para: str,
    tipos_oferta: tuple[str, ...],
    nichos: tuple[str, ...],
    ganchos: tuple[str, str, str],
    duracao: tuple[int, int, str],
    redes: tuple[str, ...],
    estrutura: tuple[dict[str, str], ...] = _ESTRUTURA_LOJA,
    chamadas: tuple[str, str] = _CHAMADAS_LOJA,
    regras_extras: tuple[str, ...] = (),
) -> dict[str, Any]:
    minimo, maximo, marca = duracao
    return {
        "serve_para": serve_para,
        "tipos_oferta": list(tipos_oferta),
        "nichos": list(nichos),
        "estrutura": [dict(p) for p in estrutura],
        "ganchos": list(ganchos),
        "ganchos_regra": "cada rodada testa pelo menos 1 gancho de preço, 1 de curiosidade "
        "ou erro e 1 de POV 💭 (R23 §10.1); troque [P] pelo produto e [R$] pelo preço",
        "chamadas": list(chamadas),
        "link_por_rede": {r: LINK_POR_REDE[r] for r in redes},
        "redes": list(redes),
        "cadencia": dict(CADENCIA),
        "duracao": {"min_s": minimo, "max_s": maximo, "marca": marca,
                    "texto": f"de {minimo} a {maximo} segundos {MARCAS[marca]}"},
        "medicao": dict(MEDICAO),
        "regras": [*REGRAS_COMUNS, *regras_extras],
    }  # fmt: skip


_LOJA = ("tiktok", "shopee", "instagram", "facebook", "youtube", "kwai", "mercadolivre")
_TODAS = (*_LOJA, "outra")

ESTRATEGIAS: dict[str, dict[str, Any]] = {
    "produto_narrado": _estrategia(
        serve_para="topo de funil, compra por impulso; o \"3 motivos\" ajuda a comparar e decidir",
        tipos_oferta=("produto_fisico",), nichos=("casa e cozinha", "eletrônicos", "beleza"),
        ganchos=("SIM, esse [P] custou só [R$]", "3 coisas que eu não sabia que esse [P] fazia",
                 "POV: você achou o [P] de [R$] que resolve [X]"),
        duracao=(10, 25, "estimado"), redes=_LOJA,
    ),
    "achadinhos": _estrategia(
        serve_para="afiliado Shopee e TikTok Shop, compra por impulso com vários produtos",
        tipos_oferta=("produto_fisico",), nichos=("casa e cozinha", "organização", "presentes"),
        ganchos=("O achadinho que mudou minha [cozinha]", "Sinto muito por quem comprou ontem",
                 "Achei o [P] de [R$] que parece de [R$×5]"),
        duracao=(20, 60, "estimado"), redes=_LOJA,
        regras_extras=("cada produto da lista com o seu próprio link e preço reais",),
    ),
    "roupa_dobrada": _estrategia(
        serve_para="moda básica, a peça real em foco, sem rosto",
        tipos_oferta=("roupa",), nichos=("moda feminina", "moda fitness", "plus size"),
        ganchos=("POV: a [peça] de [R$] que vai com qualquer look",
                 "Tecido grosso ou fininho? Olha de perto", "SIM, essa [peça] custou só [R$]"),
        duracao=(8, 15, "estimado"), redes=_LOJA,
        regras_extras=("a cor e o tecido mostrados são os da peça real",),
    ),
    "carrossel": _estrategia(
        serve_para="moda e decoração, como post separado no Instagram",
        tipos_oferta=("roupa", "produto_fisico"), nichos=("moda feminina", "decoração"),
        ganchos=("POV: a [peça] de [R$] que vai com qualquer look",
                 "3 jeitos de usar a mesma [peça]", "Achei a [peça] de [R$] que parece de grife"),
        duracao=(10, 20, "estimado"), redes=("instagram", "facebook", "tiktok"),
        estrutura=(
            {"parte": "gancho", "segundos": "1ª foto", "o_que": "a peça vestida + frase"},
            {"parte": "prova", "segundos": "fotos do meio", "o_que": "detalhes, combinações"},
            {"parte": "chamada", "segundos": "última foto", "o_que": "preço e chamada 💭"},
        ),
        regras_extras=("no TikTok Shop dos EUA vídeo só de fotos não é vendável (fonte "
                       "secundária; no Brasil não confirmado)",),
    ),
    "produto_na_mao": _estrategia(
        serve_para="mostrar o produto funcionando nas mãos, sem rosto",
        tipos_oferta=("produto_fisico",), nichos=("perfume", "cozinha", "casa", "eletrônicos"),
        ganchos=("Para de comprar [P] errado: olha isso", "Ninguém fala desse [P]…",
                 "Devia ter visto isso antes de comprar o meu"),
        duracao=(15, 30, "estimado"), redes=_LOJA,
        regras_extras=("produto com efeito de beleza ou saúde só com filmagem real do efeito",),
    ),
    "manequim": _estrategia(
        serve_para="moda: a peça vestida num corpo, giro e troca de cor",
        tipos_oferta=("roupa",), nichos=("moda feminina", "biquíni", "plus size"),
        ganchos=("POV: a [peça] de [R$] que vai com qualquer look",
                 "Tecido grosso ou fininho? Olha de perto",
                 "Esgotou 3 vezes e eu entendi por quê"),
        duracao=(8, 15, "estimado"), redes=_LOJA,
        regras_extras=("a peça gerada tem de sair igual à real (conferência lado a lado com "
                       "as fotos); a regra dos EUA e do Reino Unido proíbe alterar o produto 📊",),
    ),
    "receita_curta": _estrategia(
        serve_para="utensílio de cozinha em uso; liga com infoproduto de receitas",
        tipos_oferta=("produto_fisico", "infoproduto"),
        nichos=("air fryer", "formas e garrafas", "receitas"),
        ganchos=("O achadinho que mudou minha cozinha", "Não compre [P] antes de ver isso",
                 "POV: você achou o [P] de [R$] que resolve o jantar"),
        duracao=(15, 30, "estimado"), redes=_LOJA,
    ),
    "mascote": _estrategia(
        serve_para="produtos pet, com personagem claramente não humano",
        tipos_oferta=("produto_fisico",), nichos=("pet",),
        ganchos=("Meu humano comprou esse [P] e olha no que deu",
                 "Ninguém fala desse [P]…", "SIM, esse [P] custou só [R$]"),
        duracao=(15, 30, "estimado"), redes=_LOJA,
        regras_extras=("o personagem nunca finge ser pessoa real nem dá conselho de saúde "
                       "animal",),
    ),
    "apresentador_ia": _estrategia(
        serve_para="meio de funil, qualquer categoria; também marca própria e infoproduto",
        tipos_oferta=("produto_fisico", "roupa", "infoproduto"),
        nichos=("qualquer nicho", "infoproduto sem jaleco (cozinha, organização, idiomas)"),
        ganchos=("Devia ter visto isso antes de comprar o meu",
                 "3 erros que te impedem de [resultado]", "Para de comprar [P] errado: olha isso"),
        duracao=(15, 45, "estimado"), redes=_TODAS,
        chamadas=("O link está na bio: toca e garante o seu",
                  "Comenta QUERO que eu te mando o link"),
        regras_extras=("personagem de IA não se apresenta como médico, nutricionista ou "
                       "professor endossando produto de saúde 📊",
                       "infoproduto sem promessa de ganho"),
    ),
    "especialista": _estrategia(
        serve_para="a atuação de um vídeo que já funcionou, com o nosso personagem; serve a "
        "infoproduto e produto em nicho \"sem jaleco\"",
        tipos_oferta=("infoproduto", "produto_fisico"),
        nichos=("cozinha", "organização", "idiomas", "IA no trabalho", "pets"),
        ganchos=("3 erros que te impedem de [resultado]", "Ninguém fala disso sobre [tema]…",
                 "Não faça [X] antes de ver isso"),
        duracao=(15, 45, "estimado"), redes=_TODAS,
        estrutura=(
            {"parte": "gancho", "segundos": "0–3", "o_que": "a mesma abertura do vídeo que "
             "funcionou, com as menções trocadas pelas do projeto"},
            {"parte": "prova", "segundos": "3–30", "o_que": "o conteúdo do especialista "
             "(dica, erro, passo a passo)"},
            {"parte": "chamada", "segundos": "últimos 3", "o_que": "link na bio ou \"comente "
             "PALAVRA\" + mensagem automática (sem marca de confiança, R19 §5.1)"},
        ),
        chamadas=("O link está na bio: lá tem o passo a passo completo",
                  "Comenta QUERO que eu te mando o material"),
        regras_extras=("saúde, emagrecimento, finanças e renda extra são armadilha: sem "
                       "jaleco, sem título, sem conselho de tratamento",
                       "nenhuma imagem nem som gravado do vídeo original no vídeo final"),
    ),
}  # fmt: skip


def estrategia(formato_id: str) -> dict[str, Any]:
    """Cópia da estratégia do formato (quem altera não mexe no padrão)."""
    import copy

    return copy.deepcopy(ESTRATEGIAS[formato_id])


def estrategia_efetiva(formato_id: str, sobrepor: dict[str, Any] | None) -> dict[str, Any]:
    """Estratégia do formato com o que a campanha sobrepôs (troca campo a campo; nos
    dicionários, chave a chave)."""
    base = estrategia(formato_id)
    for chave, valor in (sobrepor or {}).items():
        if isinstance(valor, dict) and isinstance(base.get(chave), dict):
            base[chave] = {**base[chave], **valor}
        else:
            base[chave] = valor
    return base


CAMPOS_ESTRATEGIA = ("serve_para", "tipos_oferta", "nichos", "estrutura", "ganchos",
                     "ganchos_regra", "chamadas", "link_por_rede", "redes", "cadencia",
                     "duracao", "medicao", "regras")  # fmt: skip

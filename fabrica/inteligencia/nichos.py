"""Rótulo de nicho a partir do texto (título, categoria da fonte). Regra simples por palavras.

Não é classificação perfeita: é o suficiente para agrupar e contar. O nicho é escolha do dono
por projeto; aqui o sistema só sugere.
"""

from __future__ import annotations

import re
import unicodedata

# nicho -> palavras (sem acento, minúsculas), separadas por "|". A ORDEM importa: o primeiro
# nicho que casar vence, então os específicos (plus size, moda praia, perfumes, pele) vêm antes
# dos gerais (moda, beleza, casa). Palavra de até 4 letras só vale inteira ("pet" ≠ "petróleo").
_LISTA: tuple[tuple[str, str], ...] = (
    ("infoproduto: emagrecimento",
     "emagrec|perder peso|perda de peso|dieta|jejum intermitente|nutricionista|barriga chapada|"
     "lipedema|ozempic|mounjaro|reeducacao alimentar|weight loss"),
    ("infoproduto: finanças",
     "financas|financeira|investir|investimento|renda extra|renda passiva|tesouro direto|"
     "bolsa de valores|acoes|dividendos|cdb|dinheiro|milionario|primo rico|me poupe|"
     "personal finance|investing"),
    ("infoproduto: idiomas",
     "ingles|english|espanhol|spanish|idioma|vocabulario|pronuncia|fluencia|teacher|"
     "aprender lingua"),
    ("moda plus size",
     "plus size|plussize|gordinha|curvy|tamanho grande|tamanhos grandes|g1 g2|plus-size|"
     "moda gg|moda curvy|mid size|midsize"),
    ("moda praia",
     "biquini|biquinis|bikini|bikinis|maio de praia|maio feminino|maio body|maios|"
     "moda praia|saida de praia|canga|swimsuit|swimwear|beachwear|sunquini|cortininha|"
     "fio dental praia"),
    ("moda fitness",
     "legging|leggings|moda fitness|roupa fitness|roupa de academia|roupas de academia|"
     "look academia|look fitness|looks fitness|conjunto fitness|top fitness|top academia|"
     "short fitness|short esportivo|dry fit|activewear|shorts esportivo|macaquinho fitness|"
     "bermuda ciclista|sports bra|gym wear|gymwear|workout set|workout clothes"),
    ("perfumes", "perfume|body splash|fragrancia|colonia|eau de|arabe|fragrance|parfum"),
    ("beleza e cuidados com a pele",
     "skin|skincare|serum|peptideo|ghk|anti-idade|antiidade|anti idade|manchas|rugas|"
     "linhas de expressao|acne|espinha|retinol|vitamina c|acido hialuronico|niacinamida|"
     "hidratante|protetor solar|creme facial|cuidados com a pele|dermatolog|"
     "maquiagem|batom|gloss|base liquida|rimel|cilios|sobrancelha|corretivo|blush|"
     "shampoo|condicionador|cabelo|capilar|unha|esmalte|secador|chapinha|escova|"
     "beleza|beauty|makeup|hair|lip|cosmetic|glow|medicube"),
    ("moda feminina",
     "vestido|blusa|camiseta|calca|short|saia|lingerie|moda|roupa|look|tenis|sandalia|"
     "bolsa|mochila|relogio|oculos|fashion|dress|shoes|sneaker|jeans|conjunto|macacao|"
     "macaquinho|alfaiataria|cropped|colete|jaqueta|casaco|bermuda|provador|outfit"),
    ("fitness e suplementos",
     "creatina|whey|suplemento|vitamina|melatonina|colageno|fitness|academia|treino|"
     "proteina|termogenico|supplement|protein|creatine|gym|workout|yoga"),
    ("pet",
     "pet|pets|cachorro|cachorros|gato|gatos|racao|coleira|areia sanitaria|dog|dogs|cat|cats|"
     "puppy|filhote|arranhador|comedouro|caminha pet|cama pet|tapete higienico|"
     "petisco|antipulgas|guia retratil|pet shop|caixa de transporte"),
    ("bebê e infantil",
     "bebe|bebes|fralda|fraldas|enxoval|infantil|crianca|criancas|brinquedo|lego|boneca|"
     "baby|toy|toys|kids|maternidade|mamadeira|chupeta|carrinho de bebe|berco|babador|"
     "body de bebe|layette|gestante|gravida|recem-nascido|recem nascido"),
    ("casa e cozinha",
     "cozinha|panela|frigideira|air fryer|airfryer|fritadeira|garrafa|copo|termic|pote|"
     "organizador|organizacao|limpeza|aspirador|mop|vassoura|lixeira|toalha|lencol|cama|"
     "travesseiro|cortina|decoracao|casa|lar|kitchen|cookware|home|cleaning|vacuum|tumbler|"
     "stanley|faqueiro|liquidificador|cafeteira|moedor|chaleira|purificador|filtro|"
     "utensilio|escorredor|tapete|banheiro|saboneteira|lavanderia|moveis|furniture|"
     "eletroportatil|mesa de jantar|sofa|colchao|guarda-roupa|bolsa termica|marmita|"
     "micro-ondas|microondas|forno|luminaria|abajur|enxoval de cama"),
    ("eletrônicos",
     "iphone|celular|smartphone|fone|headphone|earbud|carregador|cabo|smartwatch|notebook|"
     "tablet|caixa de som|speaker|tv|playstation|ps5|xbox|console|starlink|camera|drone|"
     "monitor|mouse|teclado|gamer|ssd|power bank|airpods|kindle|alexa|electronics|phone|"
     "charger|gadget|gadgets|microfone|redmi|xiaomi|samsung|poco|bluetooth|tech"),
    ("ferramentas e carro",
     "parafusadeira|furadeira|ferramenta|chave de|automotivo|carro|moto|pneu|tool|tools|"
     "drill|car|triciclo|patinete"),
    ("livros e papelaria", "livro|caderno|caneta|papelaria|book|planner|harry potter"),
    ("esportes e lazer",
     "bicicleta|bike|futebol|camping|pesca|piscina|esporte|sports"),
)  # fmt: skip
NICHOS: dict[str, tuple[str, ...]] = {n: tuple(p.split("|")) for n, p in _LISTA}
# Frases que decidem antes da ordem geral ("bolsa térmica" é cozinha, não moda).
FRASES: dict[str, str] = {
    "bolsa termica": "casa e cozinha", "garrafa termica": "casa e cozinha",
    "short fitness": "moda fitness", "sabonete": "beleza e cuidados com a pele",
    "vacuum": "casa e cozinha", "aspirador": "casa e cozinha", "robo aspirador": "casa e cozinha",
    "hair removal": "beleza e cuidados com a pele", "depila": "beleza e cuidados com a pele",
    "power station": "eletrônicos", "printer": "eletrônicos", "impressora": "eletrônicos",
}  # fmt: skip

OUTRO = "outro"


def sem_acento(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in texto if not unicodedata.combining(c)).lower()


def _padrao(palavra: str) -> str:
    palavra = palavra.strip()
    inicio = r"(?<![a-z0-9])" + re.escape(palavra)
    # Palavra curta (pet, tv, cat) só vale inteira: "pet" não pode casar "petróleo".
    return inicio + (r"(?![a-z0-9])" if len(palavra) <= 4 else "")


_REGRAS = {
    nicho: re.compile("|".join(_padrao(p) for p in palavras)) for nicho, palavras in NICHOS.items()
}  # palavra longa casa no começo de uma palavra do texto ("termic" casa "termica")

# Termos de busca por nicho para as fontes que aceitam busca (busca no YouTube). O Mercado
# Livre Tendências e o Google Trends não aceitam termo: lá estes nichos aparecem quando as
# palavras acima casam com o que a fonte trouxe no dia.
BUSCAS_POR_NICHO: dict[str, dict[str, tuple[str, ...]]] = {
    "moda praia": {"BR": ("provador biquini moda praia",), "US": ("swimsuit try on haul",)},
    "moda fitness": {"BR": ("roupa de academia shopee achadinhos",),
                     "US": ("workout set try on haul",)},
    "moda plus size": {"BR": ("provador moda plus size",), "US": ("plus size try on haul",)},
    "pet": {"BR": ("achadinhos pet cachorro gato",), "US": ("amazon pet finds",)},
    "bebê e infantil": {"BR": ("achadinhos bebe shopee",), "US": ("amazon baby finds",)},
}  # fmt: skip

# Buscas genéricas demais para virar projeto ("produtos", "presente").
BUSCAS_GENERICAS = {
    "produtos", "produto", "presente", "presentes", "promocao", "promocoes", "oferta", "ofertas",
    "black friday", "natal", "frete gratis", "cupom", "barato", "kit", "rastrear meu pedido",
    "calendario 2026", "calendario 2027", "mercado livre", "shopee",
}  # fmt: skip


def nicho_de(*textos: str) -> str:
    alvo = re.sub(r"\s+", " ", sem_acento(" ".join(t for t in textos if t)))
    for frase, nicho in FRASES.items():
        if frase in alvo:
            return nicho
    for nicho, regra in _REGRAS.items():
        if regra.search(alvo):
            return nicho
    return OUTRO


_VAZIAS = (
    "de da do das dos para com sem e o a os as um uma em no na nos nas por que kit pro max "
    "the and for with of in on to new novo nova original oficial unidade unidades pcs pecas "
    "shorts tiktok shop achadinhos achadinho shopee amazon mercado livre link bio"
)
_PALAVRAS_VAZIAS = set(_VAZIAS.split())


def palavras_chave(texto: str, minimo: int = 4) -> list[str]:
    """Palavras que identificam o produto (para achar o mesmo produto em várias fontes)."""
    palavras = re.findall(r"[a-z0-9]+", sem_acento(texto))
    return [p for p in palavras if len(p) >= minimo and p not in _PALAVRAS_VAZIAS
            and not p.isdigit()]  # fmt: skip

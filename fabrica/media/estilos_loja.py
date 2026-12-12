"""Estilos visuais dos formatos de loja: fonte, tamanho, cores, contorno, animação de entrada,
cor da palavra falada e emoji, prontos para escolher por um campo (`estilo_visual`).

Fontes: só de licença livre (SIL Open Font License 1.1, do repositório google/fonts), baixadas
uma vez para `dados/fontes/` (fora do git). Sem internet, o estilo cai para a fonte do sistema
(Arial Black) e sem emoji, e o registro da tentativa diz isso.

Posição: tudo dentro da faixa segura de TikTok/Reels/Shorts. Textos de cima começam a 14–16%
da altura (abaixo da barra do aplicativo); a margem direita é de 15% da largura (os botões de
curtir/comentar); a legenda da fala fica com a base a 73% (acima da descrição do post).
"""

from __future__ import annotations

import logging
import re
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

from fabrica.config import get_settings
from fabrica.media import legendas

log = logging.getLogger("fabrica.estilos_loja")

_BASE_URL = "https://github.com/google/fonts/raw/main/ofl/"
# arquivo local -> caminho no google/fonts (todas SIL OFL 1.1)
FONTES = {
    "Anton-Regular.ttf": "anton/Anton-Regular.ttf",
    "BebasNeue-Regular.ttf": "bebasneue/BebasNeue-Regular.ttf",
    "DMSerifDisplay-Regular.ttf": "dmserifdisplay/DMSerifDisplay-Regular.ttf",
    "Poppins-Black.ttf": "poppins/Poppins-Black.ttf",
    "Poppins-ExtraBold.ttf": "poppins/Poppins-ExtraBold.ttf",
    "Poppins-SemiBold.ttf": "poppins/Poppins-SemiBold.ttf",
    "NotoEmoji[wght].ttf": "notoemoji/NotoEmoji%5Bwght%5D.ttf",
}
FAMILIA_EMOJI = "Noto Emoji"
ESTILO_PADRAO = "classico"


@dataclass(frozen=True)
class Estilo:
    id: str
    nome: str
    descricao: str
    fonte: str  # família da fonte dos textos de tela
    arquivos: tuple[str, ...]  # arquivos em dados/fontes de que o estilo precisa
    fonte_legenda: str
    caixa: bool  # True = texto dentro de caixa opaca; False = contorno + sombra
    cor_texto: str  # #RRGGBB
    cor_fundo: str  # cor da caixa (ou do contorno, sem caixa)
    cor_item: str  # caixa/contorno do "1. Nome" dos achadinhos
    cor_texto_item: str
    cor_chamada: str
    contorno: float = 0.0  # espessura do contorno, em fração do tamanho da letra
    sombra: float = 0.0
    desfoque: int = 0  # brilho (neon)
    escala: float = 1.0
    maiusculas: bool = False
    animacao: str = "pop"  # pop | deslize | subir
    cor_destaque: str = "amarelo"  # palavra falada na legenda
    contorno_legenda: str = "#000000"
    emoji_gancho: str = ""
    emoji_chamada: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


ESTILOS: dict[str, Estilo] = {e.id: e for e in (
    Estilo("classico", "Clássico do TikTok", "Caixa branca com letra preta, a mais lida nas "
           "lojas. Usa a Arial Black do sistema.", "Arial Black", (), "Arial Black", True,
           "#000000", "#FFFFFF", "#FFE600", "#000000", "#FFE600"),
    Estilo("impacto", "Impacto", "Letra condensada em maiúsculas, branca com contorno grosso "
           "e sombra; bom para preço e achadinhos.", "Anton", ("Anton-Regular.ttf",
           "Poppins-Black.ttf", "NotoEmoji[wght].ttf"), "Poppins Black", False, "#FFFFFF",
           "#000000", "#000000", "#FFE600", "#FFE600", contorno=0.12, sombra=0.06, escala=1.4,
           maiusculas=True, emoji_gancho="🔥", emoji_chamada="🛒"),
    Estilo("neon", "Neon", "Branco com brilho colorido e entrada deslizando; bom para "
           "eletrônicos e casa moderna.", "Poppins Black", ("Poppins-Black.ttf",
           "NotoEmoji[wght].ttf"), "Poppins Black", False, "#FFFFFF", "#00E5FF", "#FF3EA5",
           "#FFFFFF", "#FF3EA5", contorno=0.10, sombra=0.06, desfoque=3, escala=1.2,
           animacao="deslize",
           cor_destaque="ciano", contorno_legenda="#1A0033", emoji_gancho="⚡"),
    Estilo("suave", "Suave", "Caixa rosa clara com letra escura, entrada deslizando; para "
           "moda, beleza e roupa.", "Poppins ExtraBold", ("Poppins-ExtraBold.ttf",
           "Poppins-Black.ttf", "NotoEmoji[wght].ttf"), "Poppins Black", True, "#3A1F2B",
           "#FFD6E7", "#E9D5FF", "#3A1F2B", "#FFD6E7", escala=1.2, animacao="deslize",
           cor_destaque="rosa",
           emoji_gancho="✨", emoji_chamada="💖"),
    Estilo("revista", "Revista", "Letra serifada elegante com sombra suave, subindo devagar; "
           "para produtos de presente e decoração.", "DM Serif Display",
           ("DMSerifDisplay-Regular.ttf", "Poppins-SemiBold.ttf"), "Poppins SemiBold", False,
           "#FFFFFF", "#1A1A1A", "#1A1A1A", "#F5D06F", "#F5D06F", contorno=0.05, sombra=0.08,
           escala=1.3, animacao="subir", cor_destaque="#F5D06F"),
    Estilo("achado", "Achadinho", "Letra preta sobre amarelo e números em laranja, cara de "
           "promoção; para listas da Shopee e do TikTok Shop.", "Bebas Neue",
           ("BebasNeue-Regular.ttf", "Poppins-Black.ttf", "NotoEmoji[wght].ttf"),
           "Poppins Black", True, "#000000", "#FFE600", "#FF8A00", "#000000", "#FF8A00",
           escala=1.5, maiusculas=True, cor_destaque="laranja", emoji_chamada="🛒"),
)}  # fmt: skip


def obter(estilo_id: str | None) -> Estilo:
    chave = str(estilo_id or ESTILO_PADRAO).strip().lower()
    if chave not in ESTILOS:
        raise ValueError(f"estilo visual '{estilo_id}' não existe: use {', '.join(ESTILOS)}")
    return ESTILOS[chave]


def pasta_fontes() -> Path:
    return get_settings().data_dir / "fontes"


def garantir_fontes(estilo: Estilo) -> tuple[bool, str]:
    """Baixa (uma vez) as fontes livres do estilo. Devolve (todas presentes, motivo)."""
    if not estilo.arquivos:
        return True, "fonte do sistema"
    pasta = pasta_fontes()
    pasta.mkdir(parents=True, exist_ok=True)
    faltam = []
    for arquivo in estilo.arquivos:
        destino = pasta / arquivo
        if destino.is_file() and destino.stat().st_size > 10_000:
            continue
        try:
            with urllib.request.urlopen(_BASE_URL + FONTES[arquivo], timeout=30) as resposta:
                dados = resposta.read()
            if not dados.startswith((b"\x00\x01\x00\x00", b"OTTO", b"true")):
                raise ValueError("o arquivo baixado não é uma fonte")
            destino.write_bytes(dados)
        except Exception as exc:  # noqa: BLE001 - sem internet: cai para a fonte do sistema
            log.warning("não consegui baixar a fonte %s: %r", arquivo, exc)
            faltam.append(arquivo)
    if faltam:
        return False, f"faltam fontes ({', '.join(faltam)}): usei Arial Black, sem emoji"
    return True, "fontes livres (SIL OFL 1.1) em dados/fontes"


def pasta_para(estilo: Estilo, completo: bool) -> Path | None:
    if estilo.arquivos and completo:
        return pasta_fontes()
    return legendas.fonte()[1]


def cor(valor: str) -> str:
    return legendas.cor_ass(valor)


def _contorno(estilo: Estilo, tamanho: int) -> int:
    return max(0, round(tamanho * estilo.contorno))


def linha_de_estilo(nome: str, estilo: Estilo, fonte: str, tamanho: int, texto: str,
                    fundo: str, alinhamento: int, ml: int, mr: int, mv: int) -> str:  # fmt: skip
    """Linha `Style:` do ASS. Com caixa: BorderStyle 3 (a cor da caixa é a OutlineColour)."""
    if estilo.caixa:
        borda, sombra, tipo = max(6, tamanho // 4), 0, 3
    else:
        borda, sombra, tipo = _contorno(estilo, tamanho), round(tamanho * estilo.sombra), 1
    sombra_cor = "&H80000000"
    return (f"Style: {nome},{fonte},{tamanho},{cor(texto)},{cor(texto)},{cor(fundo)},"
            f"{sombra_cor},-1,0,0,0,100,100,0,0,{tipo},{borda},{sombra},{alinhamento},"
            f"{ml},{mr},{mv},1")  # fmt: skip


def ajustar_legenda(ass: str, estilo: Estilo, fonte: str, largura: int, altura: int) -> str:
    """Troca fonte, contorno e sombra do estilo `Legenda` de `legendas.montar_ass`."""
    def trocar(m: re.Match[str]) -> str:
        partes = m.group(0).split(",")
        tamanho = int(partes[2])
        partes[1] = fonte
        partes[5] = cor(estilo.contorno_legenda)
        partes[16] = str(max(3, round(tamanho * 0.11)))
        partes[17] = str(max(0, round(tamanho * 0.05)))
        return ",".join(partes)

    return re.sub(r"^Style: Legenda,.*$", trocar, ass, count=1, flags=re.M)


def entrada(estilo: Estilo, x: float, y: float, escala: float = 1.0) -> str:
    """Tags de animação de entrada para texto ancorado em cima, no centro (\\an8)."""
    if estilo.animacao == "deslize":
        dx = 70 * escala
        return f"{{\\an8\\move({x - dx:.0f},{y:.0f},{x:.0f},{y:.0f},0,220)\\fad(160,0)}}"
    if estilo.animacao == "subir":
        dy = 45 * escala
        return f"{{\\an8\\move({x:.0f},{y + dy:.0f},{x:.0f},{y:.0f},0,320)\\fad(260,0)}}"
    return (f"{{\\an8\\pos({x:.0f},{y:.0f})\\fscx82\\fscy82\\t(0,150,\\fscx100\\fscy100)"
            f"\\fad(60,0)}}")  # fmt: skip


def com_emoji(texto: str, emoji: str, fonte: str, completo: bool) -> str:
    """Emoji no fim do texto, na fonte de emoji livre (sem ela, nada de emoji)."""
    if not emoji or not completo:
        return texto
    return f"{texto} {{\\fn{FAMILIA_EMOJI}}}{emoji}{{\\fn{fonte}}}"


JEITOS_DE_ENTRAR = {
    "pop": "aparece com um pulinho",
    "deslize": "entra deslizando de lado",
    "subir": "sobe devagar",
}


def _hex(valor: str) -> str:
    """Nome de cor ('amarelo') ou '#rrggbb' -> '#RRGGBB' (o painel pinta com isto)."""
    bruto = legendas._CORES.get(valor.strip().lower(), valor.strip())
    return "#" + bruto.lstrip("#").upper()


def cores(estilo: Estilo) -> dict:
    """As cores reais que o vídeo usa (as mesmas das linhas de estilo do ASS)."""
    return {
        "texto": _hex(estilo.cor_texto),
        "fundo": _hex(estilo.cor_fundo),  # cor da caixa (com caixa) ou do contorno (sem)
        "caixa": estilo.caixa,
        "destaque": _hex(estilo.cor_destaque),  # palavra falada na legenda
        "item": _hex(estilo.cor_item),
        "texto_item": _hex(estilo.cor_texto_item),
        "chamada": _hex(estilo.cor_chamada),
        "contorno_legenda": _hex(estilo.contorno_legenda),
    }


def lista_publica() -> list[dict]:
    return [
        {"id": e.id, "nome": e.nome, "descricao": e.descricao, "fonte": e.fonte,
         "fonte_legenda": e.fonte_legenda, "animacao": e.animacao,
         "jeito_de_entrar": JEITOS_DE_ENTRAR.get(e.animacao, e.animacao),
         "cores": cores(e), "emoji": bool(e.emoji_gancho or e.emoji_chamada),
         "emojis": [x for x in (e.emoji_gancho, e.emoji_chamada) if x],
         "maiusculas": e.maiusculas, "padrao": e.id == ESTILO_PADRAO,
         "amostra_url": f"/api/loja/estilos/{e.id}/amostra.png"}
        for e in ESTILOS.values()
    ]  # fmt: skip


# ------------------------------------------------------------------ amostra (imagem)

AMOSTRA_VERSAO = 1  # mude quando o desenho mudar: as amostras guardadas são refeitas
AMOSTRA_LARGURA, AMOSTRA_ALTURA = 540, 960
AMOSTRA_FUNDO = "0x55606E"  # cinza neutro: mostra caixa, contorno e brilho
AMOSTRA_GANCHO = "SIM, custou só R$ 19,90"
AMOSTRA_CHAMADA = "Toque no carrinho"


def pasta_amostras() -> Path:
    return get_settings().data_dir / "estilos_amostras"


def amostra_png(estilo_id: str) -> Path:
    """Imagem de amostra do estilo, desenhada pelo MESMO código que põe os textos no vídeo
    (`montagem_produto.ass_por_cima` + ffmpeg), gerada uma vez e guardada em `dados/`.

    Sem as fontes livres (sem internet), a amostra sai com a fonte do sistema, igual ao
    vídeo; o nome do arquivo guarda isso, e a amostra é refeita quando as fontes chegarem.
    """
    import uuid

    from fabrica.media import ffmpeg
    from fabrica.media import montagem_produto as mp

    estilo = obter(estilo_id)
    completo, _ = garantir_fontes(estilo)
    pasta = pasta_amostras()
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"{estilo.id}_v{AMOSTRA_VERSAO}_{'livre' if completo else 'sistema'}.png"
    if destino.is_file():
        return destino
    blocos = [mp.Bloco(0.0, 2.0, AMOSTRA_GANCHO, "gancho"),
              mp.Bloco(0.0, 2.0, AMOSTRA_CHAMADA, "chamada")]  # fmt: skip
    ass = mp.ass_por_cima(blocos, largura=AMOSTRA_LARGURA, altura=AMOSTRA_ALTURA, estilo=estilo,
                          fontes_completas=completo)  # fmt: skip
    marca = uuid.uuid4().hex[:8]
    arquivo_ass = pasta / f"_{estilo.id}_{marca}.ass"
    temporario = pasta / f"_{estilo.id}_{marca}.png"
    arquivo_ass.write_text(ass, encoding="utf-8")
    filtro = f"subtitles=filename={ffmpeg.filter_path(arquivo_ass)}"
    fontes = pasta_para(estilo, completo)
    if fontes is not None and fontes.is_dir():
        filtro += f":fontsdir={ffmpeg.filter_path(fontes)}"
    try:
        ffmpeg._ffmpeg(
            "-f", "lavfi", "-i",
            f"color=c={AMOSTRA_FUNDO}:s={AMOSTRA_LARGURA}x{AMOSTRA_ALTURA}:d=2:r=10",
            "-vf", filtro, "-ss", "1.0", "-frames:v", "1", str(temporario),
        )  # fmt: skip
        temporario.replace(destino)
    finally:
        arquivo_ass.unlink(missing_ok=True)
        temporario.unlink(missing_ok=True)
    return destino

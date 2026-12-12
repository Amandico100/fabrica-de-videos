"""Montagem do vídeo por blocos (fatia F2): junta os vídeos dos blocos na ordem do plano.

Num comando ffmpeg só:
- cada bloco preenche o quadro (recorte central), no fps pedido, com a duração exata do plano;
- transição por bloco: corte seco ou fusão curta. A fusão NÃO come tempo: o bloco que sai
  segura o último quadro durante a fusão, e o total continua sendo a soma das durações;
- imagens por cima (sobreposições): cada uma entra e sai num intervalo do seu bloco, numa
  posição da faixa segura, com entrada suave (aparece e sobe um pouco);
- textos de tela por bloco, no estilo do bloco (ou no do vídeo), reaproveitando os estilos de
  `estilos_loja` (fonte, cores, contorno, animação de entrada); chamada final com seta no fim;
- o áudio de cada bloco é preservado; bloco sem áudio ganha silêncio.

Nada aqui é gerado por IA: é montagem (rótulo "montagem").
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from fabrica.media import ffmpeg, legendas

TRANSICAO_S = 0.3  # fusão curta
ENTRADA_IMAGEM_S = 0.25  # imagem por cima aparece em 0,25 s
DESLIZE_IMAGEM = 0.02  # e sobe 2% da altura ao entrar

# Posição de cada imagem por cima: (fração da largura, fração máxima da altura, x, y). As
# expressões usam W/H (vídeo) e w/h (imagem) do filtro overlay. Tudo dentro da faixa segura
# (de 14% a 80% da altura; margem direita de 15% por causa dos botões do aplicativo). As de
# cima começam a 24%: abaixo do texto de tela do topo, que fica a 14%.
GEOMETRIA = {
    "centro": (0.70, 0.50, "(W-w)/2", "(H-h)/2"),
    "topo": (0.70, 0.30, "(W-w)/2", "H*0.24"),
    "baixo": (0.70, 0.30, "(W-w)/2", "H*0.80-h"),
    "canto_esquerdo": (0.38, 0.25, "W*0.06", "H*0.24"),
    "canto_direito": (0.38, 0.25, "W*0.85-w", "H*0.24"),
    "tela_cheia": (1.0, 1.0, "0", "0"),
}
Y_TEXTO = {"topo": 0.14, "meio": 0.40, "baixo": 0.62}  # alto do texto (fração da altura)


@dataclass
class Sobreposicao:
    imagem: Path
    de_s: float  # dentro do bloco
    ate_s: float
    posicao: str = "centro"
    largura: float | None = None  # fração da largura do vídeo (vazio = a da posição)


@dataclass
class Parte:
    """Um bloco pronto para montar."""

    video: Path
    duracao: float
    transicao: str = "corte"  # como ESTE bloco entra (o primeiro sempre entra seco)
    sobreposicoes: list[Sobreposicao] = field(default_factory=list)


@dataclass
class TextoNaTela:
    inicio: float  # no vídeo final
    fim: float
    texto: str
    estilo: str = ""  # id de estilos_loja; vazio = o do vídeo
    entrada: str = ""  # pop | deslize | subir; vazio = a do estilo
    posicao: str = "topo"  # topo | meio | baixo
    tamanho: float = 0.072  # fração do menor lado do quadro, antes da escala do estilo


# ------------------------------------------------------------------ pedaços de filtro


def cobrir(largura: int, altura: int) -> str:
    """Preenche o quadro inteiro (aumenta e corta o que sobra, no centro)."""
    return (f"scale={largura}:{altura}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={largura}:{altura},setsar=1")  # fmt: skip


def caber(largura: int, altura: int, fundo: str = "black") -> str:
    """Cabe inteiro no quadro (sem cortar), com faixas na cor `fundo`."""
    return (f"scale={largura}:{altura}:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"pad={largura}:{altura}:(ow-iw)/2:(oh-ih)/2:color={fundo},setsar=1")  # fmt: skip


def cor_ffmpeg(cor: str) -> str:
    """'#1A1A2E' -> '0x1A1A2E'."""
    return "0x" + cor.strip().lstrip("#").upper()


def fonte_de_fundo(fundo: str, largura: int, altura: int, fps: float, duracao: float) -> str:
    """Entrada lavfi do fundo: uma cor ou um gradiente de duas cores (na diagonal)."""
    cores = [c for c in fundo.split(",") if c.strip()]
    if len(cores) >= 2:
        return (f"gradients=s={largura}x{altura}:r={fps:g}:d={duracao:.3f}:"
                f"c0={cor_ffmpeg(cores[0])}:c1={cor_ffmpeg(cores[1])}:nb_colors=2:"
                f"x0=0:y0=0:x1={largura}:y1={altura}:speed=0.004")  # fmt: skip
    return f"color=c={cor_ffmpeg(cores[0])}:s={largura}x{altura}:r={fps:g}:d={duracao:.3f}"


def silencio(duracao: float) -> list[str]:
    return ["-f", "lavfi", "-t", f"{duracao:.3f}", "-i",
            "anullsrc=channel_layout=stereo:sample_rate=48000"]  # fmt: skip


# ------------------------------------------------------------------ textos (ASS)


def _estilo(estilo_id: str):
    from fabrica.media import estilos_loja

    return estilos_loja.obter(estilo_id or None)


def preparar_fontes(estilos_ids: list[str]) -> tuple[dict[str, bool], Path | None, str]:
    """Garante as fontes livres de cada estilo usado. Devolve ({estilo: completo}, pasta das
    fontes para o ffmpeg, motivo legível)."""
    from fabrica.media import estilos_loja

    completos: dict[str, bool] = {}
    motivos = []
    for estilo_id in dict.fromkeys(estilos_ids):
        estilo = _estilo(estilo_id)
        ok, motivo = estilos_loja.garantir_fontes(estilo)
        completos[estilo.id] = ok
        motivos.append(f"{estilo.id}: {motivo}")
    livres = [e for e, ok in completos.items() if ok and _estilo(e).arquivos]
    pasta = estilos_loja.pasta_fontes() if livres else legendas.fonte()[1]
    return completos, pasta, "; ".join(motivos)


def _ajuste(texto: str, limite: int = 22) -> str:
    n = len(texto)
    return "" if n <= limite else f"{{\\fs{max(60, round(100 * limite / n))}}}"


def ass_textos(
    textos: list[TextoNaTela], *, largura: int, altura: int, estilo_padrao: str,
    completos: dict[str, bool] | None = None,
) -> str | None:  # fmt: skip
    """ASS com os textos de tela, cada um no seu estilo, posição e animação de entrada.

    Usa as mesmas linhas de estilo e animações dos formatos de loja (`estilos_loja`). Sem
    nenhum texto, devolve None.
    """
    from fabrica.media import estilos_loja

    completos = completos or {}
    base = min(largura, altura)
    ml, mr = round(largura * 0.07), round(largura * 0.15)
    x = (ml + largura - mr) / 2
    escala_px = base / 1080
    estilos: dict[tuple[str, int], str] = {}
    linhas_estilo: list[str] = []
    eventos: list[str] = []
    for item in textos:
        limpo = legendas.escapar_ass(item.texto or "")
        if not limpo or item.fim - item.inicio <= 0.02:
            continue
        estilo = _estilo(item.estilo or estilo_padrao)
        completo = completos.get(estilo.id, not estilo.arquivos)
        fonte = estilo.fonte if completo or not estilo.arquivos else legendas.fonte()[0]
        tamanho = round(base * item.tamanho * estilo.escala)
        chave = (estilo.id, tamanho)
        if chave not in estilos:
            nome = f"T{len(estilos) + 1}"
            estilos[chave] = nome
            linhas_estilo.append(estilos_loja.linha_de_estilo(
                nome, estilo, fonte, tamanho, estilo.cor_texto, estilo.cor_fundo, 8, ml, mr,
                round(altura * Y_TEXTO["topo"])))  # fmt: skip
        if item.entrada:
            estilo = replace(estilo, animacao=item.entrada)
        y = round(altura * Y_TEXTO.get(item.posicao, Y_TEXTO["topo"]))
        texto = limpo.upper() if estilo.maiusculas else limpo
        brilho = f"{{\\blur{estilo.desfoque}}}" if estilo.desfoque else ""
        eventos.append(
            f"Dialogue: 1,{legendas._tempo(item.inicio)},{legendas._tempo(item.fim)},"
            f"{estilos[chave]},,0,0,0,,{estilos_loja.entrada(estilo, x, y, escala_px)}{brilho}"
            f"{_ajuste(texto)}{texto}"
        )
    if not eventos:
        return None
    cabecalho = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {largura}", f"PlayResY: {altura}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        *linhas_estilo, "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]  # fmt: skip
    return "\n".join([*cabecalho, *eventos]) + "\n"


def filtro_legenda(ass: Path, pasta_fontes: Path | None) -> str:
    filtro = f"subtitles=filename={ffmpeg.filter_path(ass)}"
    if pasta_fontes is not None and pasta_fontes.is_dir():
        filtro += f":fontsdir={ffmpeg.filter_path(pasta_fontes)}"
    return filtro


# ------------------------------------------------------------------ montagem


def _par(valor: float) -> int:
    return max(2, 2 * round(valor / 2))


def montar(
    partes: list[Parte], dst: Path, *, largura: int = 1080, altura: int = 1920,
    fps: float = 30, camadas_ass: list[Path] | None = None, pasta_fontes: Path | None = None,
    transicao_s: float = TRANSICAO_S,
) -> dict[str, Any]:  # fmt: skip
    """Monta as partes em sequência (um comando ffmpeg). Devolve as medidas da montagem."""
    if not partes:
        raise ValueError("nenhum bloco para montar")
    if largura % 2 or altura % 2:
        raise ValueError("largura e altura do vídeo precisam ser números pares")
    n = len(partes)
    inicios, t = [], 0.0
    for parte in partes:
        if parte.duracao <= 0:
            raise ValueError("um bloco chegou sem duração; refaça o plano")
        inicios.append(round(t, 3))
        t += parte.duracao
    total = round(t, 3)
    fusoes = [0.0] * n  # duração da fusão com que cada parte ENTRA
    for i in range(1, n):
        if partes[i].transicao == "fusao":
            fusoes[i] = round(min(transicao_s, partes[i - 1].duracao / 2, partes[i].duracao / 2), 3)
    args: list[str] = []
    filtros: list[str] = []
    entrada = 0
    rotulos_audio: list[str] = []
    for i, parte in enumerate(partes):
        info = ffmpeg.probe(parte.video)
        extra = fusoes[i + 1] if i + 1 < n else 0.0  # segura o último quadro durante a fusão
        comprimento = parte.duracao + extra
        args += ["-i", str(parte.video)]
        filtros.append(
            f"[{entrada}:v]{cobrir(largura, altura)},fps={fps:g},format=yuv420p,"
            f"tpad=stop_mode=clone:stop_duration={comprimento + 1:.3f},"
            # settb: corte (concat) e fusão (xfade) misturados exigem a mesma base de tempo.
            f"trim=duration={comprimento:.4f},setpts=PTS-STARTPTS,settb=AVTB[v{i}]"
        )
        if info.has_audio:
            filtros.append(
                f"[{entrada}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"apad,atrim=0:{parte.duracao:.4f},asetpts=PTS-STARTPTS[a{i}]"
            )
            entrada += 1
        else:
            entrada += 1
            args += silencio(parte.duracao)
            filtros.append(f"[{entrada}:a]aformat=sample_fmts=fltp:channel_layouts=stereo,"
                           f"atrim=0:{parte.duracao:.4f},asetpts=PTS-STARTPTS[a{i}]")  # fmt: skip
            entrada += 1
        rotulos_audio.append(f"[a{i}]")
    atual = "v0"
    for i in range(1, n):
        saida = f"j{i}"
        if fusoes[i] > 0:
            filtros.append(f"[{atual}][v{i}]xfade=transition=fade:duration={fusoes[i]:.3f}:"
                           f"offset={inicios[i]:.3f}[{saida}]")  # fmt: skip
        else:
            filtros.append(f"[{atual}][v{i}]concat=n=2:v=1:a=0,settb=AVTB[{saida}]")
        atual = saida
    # Imagens por cima: entram com fade e sobem um pouco; saem com fade.
    sobreposicoes = []
    for i, parte in enumerate(partes):
        for s in parte.sobreposicoes:
            a = round(inicios[i] + s.de_s, 3)
            b = round(inicios[i] + min(s.ate_s, parte.duracao), 3)
            if b - a < 0.05:
                continue
            fracao, alto, x, y = GEOMETRIA.get(s.posicao, GEOMETRIA["centro"])
            fracao = s.largura or fracao
            if s.posicao == "tela_cheia":
                escala = cobrir(largura, altura)
            else:
                escala = (f"scale={_par(largura * fracao)}:{_par(altura * alto)}:"
                          f"force_original_aspect_ratio=decrease:flags=lanczos,setsar=1")
            fade = min(ENTRADA_IMAGEM_S, (b - a) / 3)
            args += ["-loop", "1", "-framerate", f"{fps:g}", "-t", f"{b + 0.1:.3f}",
                     "-i", str(s.imagem)]  # fmt: skip
            k = len(sobreposicoes)
            filtros.append(
                f"[{entrada}:v]{escala},format=rgba,"
                f"fade=t=in:st={a:.3f}:d={fade:.3f}:alpha=1,"
                f"fade=t=out:st={b - fade:.3f}:d={fade:.3f}:alpha=1[o{k}]"
            )
            subida = f"H*{DESLIZE_IMAGEM}*(1-min(1,max(0,(t-{a:.3f})/{fade:.3f})))"
            y_mov = f"{y}+{subida}" if s.posicao != "tela_cheia" else y
            saida = f"s{k}"
            filtros.append(
                f"[{atual}][o{k}]overlay=x='{x}':y='{y_mov}':eval=frame:eof_action=pass:"
                f"enable='between(t,{a:.3f},{b:.3f})'[{saida}]"
            )
            atual = saida
            entrada += 1
            sobreposicoes.append({"bloco": i + 1, "imagem": s.imagem.name, "de_s": a, "ate_s": b,
                                  "posicao": s.posicao})  # fmt: skip
    for k, ass in enumerate(camadas_ass or []):
        filtros.append(f"[{atual}]{filtro_legenda(ass, pasta_fontes)}[t{k}]")
        atual = f"t{k}"
    filtros.append(f"[{atual}]format=yuv420p[v]")
    filtros.append("".join(rotulos_audio) + f"concat=n={n}:v=0:a=1[a]")
    dst.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg._ffmpeg(
        *args, "-filter_complex", ";".join(filtros), "-map", "[v]", "-map", "[a]",
        *ffmpeg._VIDEO_ARGS, *ffmpeg._AUDIO_ARGS, "-r", f"{fps:g}", "-t", f"{total:.3f}",
        "-movflags", "+faststart", str(dst),
    )  # fmt: skip
    return {
        "inicios": inicios,
        "duracao_total_s": total,
        "fusoes_s": fusoes,
        "sobreposicoes": sobreposicoes,
    }


# ------------------------------------------------------------------ etapa completa


def montar_etapa(
    plano: dict[str, Any], videos: list[Path], imagens: dict[str, Path], workdir: Path,
) -> tuple[dict[str, Path], dict[str, Any]]:  # fmt: skip
    """A etapa `final/montar-blocos`: plano normalizado + vídeo de cada bloco (na ordem) +
    {id do artefato: caminho} das imagens por cima -> vídeo montado e relatório."""
    from fabrica.media import montagem_produto

    blocos = plano["blocos"]
    if len(videos) != len(blocos):
        raise ValueError(f"o plano tem {len(blocos)} blocos e chegaram {len(videos)} vídeos; "
                         "refaça o trabalho")  # fmt: skip
    global_ = plano["global"]
    largura, altura = int(global_["largura"]), int(global_["altura"])
    fps = float(global_["fps"])
    partes: list[Parte] = []
    for bloco, video in zip(blocos, videos, strict=True):
        sobre = []
        for s in bloco.get("sobreposicoes") or []:
            if s["imagem"] not in imagens:
                raise ValueError(f"a imagem por cima '{s['imagem']}' do bloco '{bloco['id']}' "
                                 "não chegou; confira se ela é deste projeto")  # fmt: skip
            sobre.append(Sobreposicao(imagens[s["imagem"]], float(s["de_s"]), float(s["ate_s"]),
                                      s.get("posicao") or "centro", s.get("largura")))
        partes.append(Parte(video, float(bloco["duracao_s"]),
                            (bloco.get("estilo") or {}).get("transicao") or "corte", sobre))
    inicios = []
    t = 0.0
    for parte in partes:
        inicios.append(t)
        t += parte.duracao
    total = round(t, 3)
    # Textos de tela por bloco (a cartela já desenha o próprio texto).
    textos: list[TextoNaTela] = []
    for bloco, inicio in zip(blocos, inicios, strict=True):
        tela = (bloco.get("texto") or {}).get("tela") or ""
        if not tela or bloco["tipo"] == "cartela_de_texto":
            continue
        estilo = bloco.get("estilo") or {}
        textos.append(TextoNaTela(
            inicio + 0.1, inicio + float(bloco["duracao_s"]) - 0.05, tela,
            estilo=estilo.get("legenda") or "", entrada=estilo.get("entrada") or "",
            posicao=estilo.get("posicao_texto") or "topo",
        ))  # fmt: skip
    usados = [global_["estilo"], *(t.estilo for t in textos if t.estilo)]
    completos, pasta, motivo_fontes = preparar_fontes(usados)
    workdir.mkdir(parents=True, exist_ok=True)
    camadas: list[Path] = []
    texto_ass = ass_textos(textos, largura=largura, altura=altura,
                           estilo_padrao=global_["estilo"], completos=completos)  # fmt: skip
    if texto_ass:
        camadas.append(workdir / "textos.ass")
        camadas[-1].write_text(texto_ass, encoding="utf-8")
    chamada = str(global_.get("chamada") or "")
    janela_chamada = None
    if chamada:
        ultimo = float(blocos[-1]["duracao_s"])
        janela_chamada = [round(total - min(2.6, ultimo), 3), total]
        estilo = _estilo(global_["estilo"])
        ass = montagem_produto.ass_por_cima(
            [montagem_produto.Bloco(janela_chamada[0], total, chamada, "chamada")],
            largura=largura, altura=altura, estilo=estilo,
            fontes_completas=completos.get(estilo.id, True),
        )  # fmt: skip
        camadas.append(workdir / "chamada.ass")
        camadas[-1].write_text(ass, encoding="utf-8")
    dst = workdir / "blocos.mp4"
    medidas = montar(partes, dst, largura=largura, altura=altura, fps=fps, camadas_ass=camadas,
                     pasta_fontes=pasta)  # fmt: skip
    relatorio = [
        {"numero": i + 1, "id": b["id"], "tipo": b["tipo"], "inicio_s": medidas["inicios"][i],
         "duracao_s": b["duracao_s"], "transicao": partes[i].transicao if i else "nenhuma",
         "fusao_s": medidas["fusoes_s"][i], "texto_de_tela": (b.get("texto") or {}).get("tela"),
         "sobreposicoes": len(partes[i].sobreposicoes)}
        for i, b in enumerate(blocos)
    ]  # fmt: skip
    arquivo = workdir / "blocos.json"
    arquivo.write_text(json.dumps({"formato": plano.get("formato"), "blocos": relatorio,
                                   "sobreposicoes": medidas["sobreposicoes"]},
                                  ensure_ascii=False, indent=1), encoding="utf-8")  # fmt: skip
    basis = {
        "tipo": "cpu-local",
        "o_que_e": "montagem dos blocos (corte, fusão, textos e imagens por cima); nada gerado "
        "por IA nesta etapa",
        "formato": plano.get("formato"),
        "blocos": relatorio,
        "sobreposicoes": medidas["sobreposicoes"],
        "textos_de_tela": len(textos),
        "chamada_final": {"texto": chamada, "na_tela_s": janela_chamada} if chamada else None,
        "resolucao": f"{largura}x{altura}",
        "fps": fps,
        "duracao_final_s": medidas["duracao_total_s"],
        "estilo_visual": global_["estilo"],
        "fontes": motivo_fontes,
    }
    return {"video": dst, "blocos": arquivo}, basis

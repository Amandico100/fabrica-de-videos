"""Tipos de bloco GRÁTIS (fatia F3): feitos nesta máquina com ffmpeg e o material real.

- `cartela_de_texto`: tela com texto no estilo escolhido; fundo de cor, gradiente ou uma foto
  ou vídeo do projeto (escurecido para o texto ser lido);
- `close_do_produto`: foto ou clipe real do produto, de perto (foto ganha movimento de câmera;
  clipe é recortado ao tempo do bloco e aproximado);
- `b_roll`: imagem de apoio real (foto com movimento ou clipe recortado);
- `tela_de_aplicativo`: gravação de tela do dono, inteira ou dentro de um celular desenhado
  pelo código (sem arte de terceiros);
- `antes_e_depois`: duas fotos ou clipes, com cortina deslizante ou lado a lado, e os rótulos
  "ANTES" e "DEPOIS".

Nada aqui é gerado por IA: o rótulo é "montagem". Cada bloco vira UMA etapa `bloco/<id>`
(capacidade `compose.blocks`, etapa "bloco") com a duração exata do plano.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fabrica import blocos as registro
from fabrica.blocos.contexto import Contexto, MaterialDoBloco
from fabrica.media import cenas, ffmpeg, legendas
from fabrica.media import montagem_blocos as mb
from fabrica.providers.base import Cap, RunContext
from fabrica.recipes import TaskSpec, ref

AMPLITUDE = {"close_do_produto": 0.12, "b_roll": 0.08, "cartela_de_texto": 0.06,
             "tela_de_aplicativo": 0.0, "antes_e_depois": 0.0}  # fmt: skip
ZOOM_CLIPE = {"close_do_produto": 1.15}  # clipe do close fica um pouco mais perto
FUNDOS = {  # fundo padrão da cartela e da tela de aplicativo, por estilo de texto
    "classico": "#14141F,#34344F", "impacto": "#111111,#3A3A3A", "neon": "#0B0221,#2A0A4A",
    "suave": "#FFE4EF,#EBDDFF", "revista": "#1C1A17,#4A4033", "achado": "#FFB800,#FF6A00",
}  # fmt: skip
COR_DO_CELULAR = (24, 24, 28)


def _chave(bloco: dict[str, Any]) -> str:
    return f"bloco/{bloco['id']}"


# ------------------------------------------------------------------ conferências (sem custo)


def _tem_fonte(bloco: dict[str, Any]) -> bool:
    fonte = bloco.get("fonte") or {}
    return bool(fonte.get("material") or fonte.get("trecho") or fonte.get("tomadas")
                or (bloco.get("elementos") or {}).get("produto"))  # fmt: skip


def _conferir_cartela(bloco: dict[str, Any]) -> list[str]:
    erros = []
    if not bloco["texto"].get("tela"):
        erros.append("a cartela precisa do texto de tela (texto.tela)")
    if (bloco.get("fonte") or {}).get("roteiro"):
        erros.append("a cartela não usa roteiro; ponha o texto em texto.tela")
    return erros


def _conferir_material_real(bloco: dict[str, Any]) -> list[str]:
    if not _tem_fonte(bloco):
        return ["falta o material real: aponte uma foto ou vídeo do projeto (fonte.material), "
                "um trecho ou tomadas do vídeo de origem, ou a oferta em elementos.produto"]
    if (bloco.get("fonte") or {}).get("roteiro"):
        return ["este tipo usa material real, não roteiro (roteiro é para cena gerada)"]
    return []


def _conferir_tela(bloco: dict[str, Any]) -> list[str]:
    fonte = bloco.get("fonte") or {}
    if not (fonte.get("material") or fonte.get("trecho") or fonte.get("tomadas")):
        return ["falta a gravação de tela: aponte o vídeo (ou a captura) em fonte.material, ou "
                "um trecho do vídeo de origem"]
    return []


def _conferir_antes_e_depois(bloco: dict[str, Any]) -> list[str]:
    material = (bloco.get("fonte") or {}).get("material")
    if not isinstance(material, list) or len(material) != 2:
        return ["o antes e depois precisa de exatamente 2 arquivos em fonte.material, na ordem "
                "[antes, depois]"]
    return []


# ------------------------------------------------------------------ planejar


def _planejar(bloco: dict[str, Any], contexto: Contexto) -> registro.SaidaDoTipo:
    onde = f"bloco '{bloco['id']}'"
    materiais: list[MaterialDoBloco] = contexto.materiais(bloco, onde)
    if bloco["tipo"] == "tela_de_aplicativo" and not materiais:
        raise ValueError(f"{onde}: falta a gravação de tela")
    g = contexto.global_
    params: dict[str, Any] = {
        "etapa": "bloco", "tipo": bloco["tipo"], "bloco": bloco,
        "materiais_info": [m.info() for m in materiais],
        "largura": g["largura"], "altura": g["altura"], "fps": g["fps"], "estilo": g["estilo"],
        "terceiros": any(m.terceiros for m in materiais),
    }  # fmt: skip
    inputs: dict[str, Any] = {}
    if materiais:
        inputs["materiais"] = [{"artifact": m.artifact} for m in materiais]
    spec = TaskSpec(key=_chave(bloco), capability=Cap.COMPOSE_BLOCKS, inputs=inputs,
                    params=params)  # fmt: skip
    return registro.SaidaDoTipo(specs=[spec], video=ref(_chave(bloco)))


# ------------------------------------------------------------------ execução: ajudantes


@dataclass
class _Segmento:
    arquivo: Path
    tipo: str  # foto | video
    inicio: float
    comprimento: float
    movimento: str = "parado"


@dataclass
class _Pedido:
    bloco: dict[str, Any]
    largura: int
    altura: int
    fps: float
    duracao: float
    estilo: str
    materiais: list[tuple[Path, dict[str, Any]]]
    workdir: Path


def _pedido(ctx: RunContext) -> _Pedido:
    p = ctx.params
    arquivos = ctx.many("materiais") if "materiais" in ctx.inputs else []
    info = list(p.get("materiais_info") or [])
    if len(arquivos) != len(info):
        raise ValueError("algum material do bloco não chegou (apagado do depósito?); envie de "
                         "novo e refaça o trabalho")  # fmt: skip
    bloco = p["bloco"]
    ctx.workdir.mkdir(parents=True, exist_ok=True)
    return _Pedido(bloco, int(p["largura"]), int(p["altura"]), float(p["fps"]),
                   float(bloco["duracao_s"]), str(p.get("estilo") or "classico"),
                   list(zip(arquivos, info, strict=True)), ctx.workdir)  # fmt: skip


def _segmentos(pedido: _Pedido, materiais: list[tuple[Path, dict[str, Any]]] | None = None,
               duracao: float | None = None) -> list[_Segmento]:  # fmt: skip
    """Divide o tempo do bloco entre os materiais. Só vídeos: um depois do outro até encher
    (o último segura o quadro se faltar). Com foto: partes iguais."""
    materiais = pedido.materiais if materiais is None else materiais
    duracao = pedido.duracao if duracao is None else duracao
    camera = (pedido.bloco.get("estilo") or {}).get("camera") or ""
    movimentos = cenas.movimentos_para(len(materiais), len(pedido.bloco["id"]))
    if not materiais:
        return []
    if all(info["tipo"] == "video" for _, info in materiais):
        saida: list[_Segmento] = []
        falta = duracao
        for arquivo, info in materiais:
            fim = float(info.get("fim") or 0) or ffmpeg.probe(arquivo).duration
            disponivel = max(0.0, fim - float(info.get("inicio") or 0))
            if disponivel < 0.1:
                continue
            usar = min(disponivel, falta)
            saida.append(_Segmento(arquivo, "video", float(info.get("inicio") or 0), usar))
            falta -= usar
            if falta <= 1e-3:
                break
        if not saida:
            raise ValueError("os trechos do bloco estão vazios; escolha outro trecho")
        if falta > 1e-3:
            saida[-1].comprimento += falta
        return saida
    parte = duracao / len(materiais)
    return [
        _Segmento(arquivo, info["tipo"], float(info.get("inicio") or 0), parte,
                  (camera or movimentos[i]) if info["tipo"] == "foto" else "parado")
        for i, (arquivo, info) in enumerate(materiais)
    ]  # fmt: skip


def _entradas_do_segmento(
    seg: _Segmento, indice: int, largura: int, altura: int, fps: float, *, modo: str = "cobrir",
    zoom: float = 1.0, amplitude: float = 0.08, fundo: str = "black",
) -> tuple[list[str], list[str], int]:  # fmt: skip
    """Argumentos de entrada e filtros de UM segmento -> [c{indice}] e [d{indice}] (áudio).
    Devolve (args, filtros, quantas entradas usou)."""
    ajuste = mb.cobrir(largura, altura) if modo == "cobrir" else mb.caber(largura, altura, fundo)
    d = seg.comprimento
    if seg.tipo == "foto":
        quadros = max(1, round(d * fps))
        movimento = ""
        if seg.movimento != "parado" and amplitude > 0 and modo == "cobrir":
            filtro = cenas.filtro_movimento(seg.movimento, quadros, amplitude)
            movimento = f"format=yuv444p,{filtro},"
        args = ["-loop", "1", "-framerate", f"{fps:g}", "-t", f"{d + 0.2:.3f}",
                "-i", str(seg.arquivo), *mb.silencio(d)]  # fmt: skip
        filtros = [
            f"[{indice}:v]{ajuste},{movimento}fps={fps:g},trim=duration={d:.4f},"
            f"setpts=PTS-STARTPTS,format=yuv420p,setsar=1[c{indice}]",
            f"[{indice + 1}:a]aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"atrim=0:{d:.4f},asetpts=PTS-STARTPTS[d{indice}]",
        ]
        return args, filtros, 2
    info = ffmpeg.probe(seg.arquivo)
    perto = ""
    if zoom > 1.001 and modo == "cobrir":
        lz, az = 2 * round(largura * zoom / 2), 2 * round(altura * zoom / 2)
        perto = f",scale={lz}:{az}:flags=lanczos,crop={largura}:{altura}"
    args = ["-ss", f"{seg.inicio:.3f}", "-t", f"{d + 0.5:.3f}", "-i", str(seg.arquivo)]
    filtros = [
        f"[{indice}:v]{ajuste}{perto},fps={fps:g},format=yuv420p,"
        f"tpad=stop_mode=clone:stop_duration={d + 1:.3f},trim=duration={d:.4f},"
        f"setpts=PTS-STARTPTS,setsar=1[c{indice}]"
    ]
    if info.has_audio:
        filtros.append(f"[{indice}:a]aresample=48000,aformat=sample_fmts=fltp:"
                       f"channel_layouts=stereo,apad,atrim=0:{d:.4f},asetpts=PTS-STARTPTS"
                       f"[d{indice}]")  # fmt: skip
        return args, filtros, 1
    args += mb.silencio(d)
    filtros.append(f"[{indice + 1}:a]aformat=sample_fmts=fltp:channel_layouts=stereo,"
                   f"atrim=0:{d:.4f},asetpts=PTS-STARTPTS[d{indice}]")  # fmt: skip
    return args, filtros, 2


def _sequencia(segs: list[_Segmento], largura: int, altura: int, fps: float, **opcoes: Any
               ) -> tuple[list[str], list[str], int]:  # fmt: skip
    """Os segmentos colados em sequência -> [seq] (vídeo) e [seqa] (áudio)."""
    args: list[str] = []
    filtros: list[str] = []
    indice = 0
    rotulos = []
    for seg in segs:
        a, f, usadas = _entradas_do_segmento(seg, indice, largura, altura, fps, **opcoes)
        args += a
        filtros += f
        rotulos.append(f"[c{indice}][d{indice}]")
        indice += usadas
    filtros.append("".join(rotulos) + f"concat=n={len(segs)}:v=1:a=1[seq][seqa]")
    return args, filtros, indice


def _gravar(args: list[str], filtros: list[str], atual: str, audio: str, pedido: _Pedido,
            camadas_ass: list[Path], pasta_fontes: Path | None, nome: str) -> Path:  # fmt: skip
    for k, ass in enumerate(camadas_ass):
        filtros.append(f"[{atual}]{mb.filtro_legenda(ass, pasta_fontes)}[txt{k}]")
        atual = f"txt{k}"
    filtros.append(f"[{atual}]format=yuv420p[vout]")
    dst = pedido.workdir / nome
    ffmpeg._ffmpeg(
        *args, "-filter_complex", ";".join(filtros), "-map", "[vout]", "-map", f"[{audio}]",
        *ffmpeg._VIDEO_ARGS, *ffmpeg._AUDIO_ARGS, "-r", f"{pedido.fps:g}",
        "-t", f"{pedido.duracao:.3f}", "-movflags", "+faststart", str(dst),
    )  # fmt: skip
    return dst


def _basis(pedido: _Pedido, o_que_e: str, **extra: Any) -> dict[str, Any]:
    avisos = []
    if (pedido.bloco.get("texto") or {}).get("fala"):
        avisos.append("a fala deste bloco não vira voz nos blocos grátis (a voz entra com a "
                      "fala para a câmera); use o texto de tela ou um vídeo que já tenha som")
    return {
        "tipo": "cpu-local",
        "bloco": pedido.bloco["id"],
        "tipo_de_bloco": pedido.bloco["tipo"],
        "o_que_e": o_que_e,
        "materiais": [{"arquivo": a.name, **info} for a, info in pedido.materiais],
        "terceiros": any(info.get("terceiros") for _, info in pedido.materiais),
        "duracao_s": pedido.duracao,
        "resolucao": f"{pedido.largura}x{pedido.altura}",
        "avisos": avisos,
        **extra,
    }


def _fundo(pedido: _Pedido) -> str:
    estilo = pedido.bloco.get("estilo") or {}
    return estilo.get("fundo") or FUNDOS.get(estilo.get("legenda") or pedido.estilo,
                                             FUNDOS["classico"])


# ------------------------------------------------------------------ cartela de texto


def _render_cartela(ctx: RunContext) -> tuple[dict[str, Path], dict[str, Any]]:
    pedido = _pedido(ctx)
    bloco, d = pedido.bloco, pedido.duracao
    estilo = bloco.get("estilo") or {}
    texto = mb.TextoNaTela(
        min(0.15, d / 4), d - 0.05, bloco["texto"]["tela"], estilo=estilo.get("legenda") or "",
        entrada=estilo.get("entrada") or "", posicao=estilo.get("posicao_texto") or "meio",
        tamanho=0.09,
    )  # fmt: skip
    completos, pasta, motivo = mb.preparar_fontes([estilo.get("legenda") or pedido.estilo])
    ass = mb.ass_textos([texto], largura=pedido.largura, altura=pedido.altura,
                        estilo_padrao=pedido.estilo, completos=completos)  # fmt: skip
    arquivo_ass = pedido.workdir / "cartela.ass"
    arquivo_ass.write_text(ass or "", encoding="utf-8")
    if pedido.materiais:
        segs = _segmentos(pedido, pedido.materiais[:1])
        args, filtros, _ = _sequencia(segs, pedido.largura, pedido.altura, pedido.fps,
                                      amplitude=AMPLITUDE["cartela_de_texto"])  # fmt: skip
        filtros.append("[seq]eq=brightness=-0.16:saturation=0.85[esc]")
        atual, audio, fundo = "esc", "seqa", f"{pedido.materiais[0][0].name} (escurecido)"
    else:
        fundo = _fundo(pedido)
        args = ["-f", "lavfi", "-i", mb.fonte_de_fundo(fundo, pedido.largura, pedido.altura,
                                                       pedido.fps, d), *mb.silencio(d)]
        filtros = ["[0:v]format=yuv420p,setsar=1[fundo]",
                   "[1:a]aformat=sample_fmts=fltp:channel_layouts=stereo[mudo]"]
        atual, audio = "fundo", "mudo"
    dst = _gravar(args, filtros, atual, audio, pedido, [arquivo_ass] if ass else [], pasta,
                  "cartela.mp4")  # fmt: skip
    return {"video": dst}, _basis(pedido, "cartela de texto montada (fundo + texto)",
                                  fundo=fundo, fontes=motivo)  # fmt: skip


# ------------------------------------------------------------------ close e imagem de apoio


def _render_material(ctx: RunContext) -> tuple[dict[str, Path], dict[str, Any]]:
    pedido = _pedido(ctx)
    tipo = pedido.bloco["tipo"]
    if not pedido.materiais:
        raise ValueError(f"o bloco '{pedido.bloco['id']}' ficou sem material; refaça o plano")
    segs = _segmentos(pedido)
    args, filtros, _ = _sequencia(segs, pedido.largura, pedido.altura, pedido.fps,
                                  zoom=ZOOM_CLIPE.get(tipo, 1.0),
                                  amplitude=AMPLITUDE.get(tipo, 0.08))  # fmt: skip
    dst = _gravar(args, filtros, "seq", "seqa", pedido, [], None, f"{tipo}.mp4")
    nome = "close do produto" if tipo == "close_do_produto" else "imagem de apoio"
    return {"video": dst}, _basis(
        pedido, f"{nome} com o material real (foto com movimento de câmera feito pela montagem; "
        "clipe recortado ao tempo do bloco)",
        planos=[{"arquivo": s.arquivo.name, "tipo": s.tipo, "inicio": s.inicio,
                 "comprimento_s": round(s.comprimento, 3), "movimento": s.movimento}
                for s in segs],
    )  # fmt: skip


# ------------------------------------------------------------------ tela de aplicativo


def geometria_do_celular(largura: int, altura: int) -> dict[str, int]:
    """Onde o celular desenhado fica no quadro (fica abaixo do texto de tela do topo)."""
    ph = round(altura * 0.70)
    pw = min(round(ph * 0.49), round(largura * 0.86))
    px, py = (largura - pw) // 2, round(altura * 0.22)
    borda = max(2, round(pw * 0.035))
    sw, sh = mb._par(pw - 2 * borda), mb._par(ph - 2 * borda)
    return {"px": px, "py": py, "pw": pw, "ph": ph, "borda": borda, "raio": round(pw * 0.13),
            "sx": px + (pw - sw) // 2, "sy": py + (ph - sh) // 2, "sw": sw, "sh": sh}


def _retangulo_redondo(x0: float, y0: float, x1: float, y1: float, r: float) -> str:
    """Expressão do geq: 1 dentro do retângulo de cantos redondos, 0 fora."""
    return (f"lte(pow(max(max({x0 + r:.1f}-X,X-{x1 - r:.1f}),0),2)+"
            f"pow(max(max({y0 + r:.1f}-Y,Y-{y1 - r:.1f}),0),2),{r * r:.1f})*"
            f"between(X,{x0:.1f},{x1:.1f})*between(Y,{y0:.1f},{y1:.1f})")


def desenhar_celular(largura: int, altura: int, dst: Path) -> Path:
    """Moldura de celular (PNG com transparência) desenhada pelo código: corpo de cantos
    redondos, tela vazada e a câmera em pílula. Nenhuma arte de terceiros."""
    g = geometria_do_celular(largura, altura)
    x0, y0, x1, y1 = g["px"], g["py"], g["px"] + g["pw"] - 1, g["py"] + g["ph"] - 1
    r = g["raio"]
    sx0, sy0 = g["sx"], g["sy"]
    sx1, sy1 = sx0 + g["sw"] - 1, sy0 + g["sh"] - 1
    ri = max(1, r - g["borda"])
    pw_p, ph_p = g["pw"] * 0.26, max(4, g["ph"] * 0.022)
    cx, top = (x0 + x1) / 2, sy0 + g["ph"] * 0.012
    corpo = _retangulo_redondo(x0, y0, x1, y1, r)
    tela = _retangulo_redondo(sx0, sy0, sx1, sy1, ri)
    pilula = _retangulo_redondo(cx - pw_p / 2, top, cx + pw_p / 2, top + ph_p, ph_p / 2)
    alfa = f"255*min(1,({corpo})*(1-({tela}))+({pilula}))"
    cr, cg, cb = COR_DO_CELULAR
    ffmpeg._ffmpeg(
        "-f", "lavfi", "-i", f"color=c=black:s={largura}x{altura}:d=1", "-vf",
        f"format=rgba,geq=r='{cr}':g='{cg}':b='{cb}':a='{alfa}'", "-frames:v", "1", str(dst),
    )  # fmt: skip
    return dst


def _render_tela(ctx: RunContext) -> tuple[dict[str, Path], dict[str, Any]]:
    pedido = _pedido(ctx)
    quadro = (pedido.bloco.get("estilo") or {}).get("quadro") or "celular"
    segs = _segmentos(pedido)
    for s in segs:
        s.movimento = "parado"  # tela de aplicativo nunca balança
    if quadro == "inteira":
        args, filtros, _ = _sequencia(segs, pedido.largura, pedido.altura, pedido.fps,
                                      modo="caber", fundo="black")  # fmt: skip
        dst = _gravar(args, filtros, "seq", "seqa", pedido, [], None, "tela.mp4")
        return {"video": dst}, _basis(pedido, "gravação de tela inteira (montagem)",
                                      quadro="inteira")  # fmt: skip
    g = geometria_do_celular(pedido.largura, pedido.altura)
    moldura = desenhar_celular(pedido.largura, pedido.altura, pedido.workdir / "celular.png")
    args, filtros, usadas = _sequencia(segs, g["sw"], g["sh"], pedido.fps, modo="caber",
                                       fundo="black")  # fmt: skip
    fundo = _fundo(pedido)
    args += ["-f", "lavfi", "-i", mb.fonte_de_fundo(fundo, pedido.largura, pedido.altura,
                                                    pedido.fps, pedido.duracao),
             "-loop", "1", "-framerate", f"{pedido.fps:g}", "-t", f"{pedido.duracao + 0.2:.3f}",
             "-i", str(moldura)]  # fmt: skip
    filtros += [
        f"[{usadas}:v]format=yuv420p,setsar=1[fundo]",
        f"[fundo][seq]overlay=x={g['sx']}:y={g['sy']}[comtela]",
        f"[{usadas + 1}:v]format=rgba[moldura]",
        "[comtela][moldura]overlay=x=0:y=0:shortest=0:eof_action=pass[celular]",
    ]
    dst = _gravar(args, filtros, "celular", "seqa", pedido, [], None, "tela.mp4")
    return {"video": dst}, _basis(
        pedido, "gravação de tela dentro de um celular desenhado pelo código (montagem)",
        quadro="celular", fundo=fundo, celular=g,
    )  # fmt: skip


# ------------------------------------------------------------------ antes e depois


def _ass_rotulos(pedido: _Pedido, eventos: list[tuple[float, float, str, str]]) -> Path:
    """Rótulos "ANTES"/"DEPOIS" em caixa, no estilo do bloco, no alto (abaixo da barra)."""
    from fabrica.media import estilos_loja

    estilo = estilos_loja.obter((pedido.bloco.get("estilo") or {}).get("legenda") or pedido.estilo)
    completos, _, _ = mb.preparar_fontes([estilo.id])
    fonte = (estilo.fonte if completos.get(estilo.id) or not estilo.arquivos
             else legendas.fonte()[0])  # fmt: skip
    w, h = pedido.largura, pedido.altura
    tamanho = max(12, round(min(w, h) * 0.055))
    caixa = _caixa(estilo)
    y = round(h * 0.22)
    estilos = [
        estilos_loja.linha_de_estilo("Antes", caixa, fonte, tamanho, caixa.cor_texto,
                                     caixa.cor_fundo, 7, 0, 0, 0),
        estilos_loja.linha_de_estilo("Depois", caixa, fonte, tamanho, caixa.cor_texto_item,
                                     caixa.cor_item, 9, 0, 0, 0),
    ]  # fmt: skip
    linhas = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {w}", f"PlayResY: {h}",
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        *estilos, "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]  # fmt: skip
    for inicio, fim, nome, texto in eventos:
        x = round(w * 0.07) if nome == "Antes" else round(w * 0.85)
        linhas.append(f"Dialogue: 2,{legendas._tempo(inicio)},{legendas._tempo(fim)},{nome},,0,0,"
                      f"0,,{{\\pos({x},{y})\\fad(120,0)}}{texto}")  # fmt: skip
    arquivo = pedido.workdir / "rotulos.ass"
    arquivo.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return arquivo


def _caixa(estilo: Any) -> Any:
    """Os rótulos sempre em caixa (ficam legíveis em cima de qualquer imagem)."""
    from dataclasses import replace

    if estilo.caixa:
        return estilo
    return replace(estilo, caixa=True, cor_texto="#000000", cor_fundo="#FFFFFF",
                   cor_texto_item="#000000", cor_item="#FFE600")  # fmt: skip


def _render_antes_e_depois(ctx: RunContext) -> tuple[dict[str, Path], dict[str, Any]]:
    pedido = _pedido(ctx)
    if len(pedido.materiais) != 2:
        raise ValueError("o antes e depois precisa de 2 arquivos; refaça o plano")
    comparacao = (pedido.bloco.get("estilo") or {}).get("comparacao") or "cortina"
    w, h, fps, d = pedido.largura, pedido.altura, pedido.fps, pedido.duracao
    antes, depois = pedido.materiais
    pasta = mb.preparar_fontes([(pedido.bloco.get("estilo") or {}).get("legenda")
                                or pedido.estilo])[1]  # fmt: skip
    if comparacao == "lado_a_lado":
        meia = mb._par(w / 2)
        args: list[str] = []
        filtros: list[str] = []
        indice = 0
        sons = []
        for k, material in enumerate((antes, depois)):
            seg = _segmentos(pedido, [material], d)[0]
            seg.movimento = "parado"
            a, f, usadas = _entradas_do_segmento(seg, indice, meia, h, fps)
            args += a
            filtros += [x.replace(f"[c{indice}]", f"[lado{k}]") for x in f]
            sons.append(f"d{indice}")
            indice += usadas
        filtros += [f"[lado0][lado1]hstack=inputs=2,scale={w}:{h},setsar=1,"
                    f"drawbox=x={w // 2 - 2}:y=0:w=4:h={h}:color=white:t=fill[lado]"]
        filtros.append(f"[{sons[0]}]anull[mudo]")  # o som do "antes" (silêncio se for foto)
        filtros.append(f"[{sons[1]}]anullsink")
        rotulos = _ass_rotulos(pedido, [(0.1, d, "Antes", "ANTES"), (0.1, d, "Depois", "DEPOIS")])
        dst = _gravar(args, filtros, "lado", "mudo", pedido, [rotulos], pasta, "antes_depois.mp4")
        return {"video": dst}, _basis(pedido, "antes e depois lado a lado (montagem)",
                                      comparacao="lado_a_lado")  # fmt: skip
    corte = round(d * 0.4, 3)
    cortina = round(min(0.9, max(0.3, d * 0.25)), 3)
    seg_a = _segmentos(pedido, [antes], corte + cortina)[0]
    seg_b = _segmentos(pedido, [depois], d - corte)[0]
    seg_a.movimento = seg_b.movimento = "parado"
    args, filtros, usadas_a = _entradas_do_segmento(seg_a, 0, w, h, fps)
    a2, f2, usadas_b = _entradas_do_segmento(seg_b, usadas_a, w, h, fps)
    args += a2
    filtros += f2
    barra = max(4, mb._par(w * 0.008))
    indice_barra = usadas_a + usadas_b
    args += ["-f", "lavfi", "-i", f"color=c=white:s={barra}x{h}:r={fps:g}:d={d:.3f}",
             *mb.silencio(d)]  # fmt: skip
    progresso = f"clip((t-{corte:.3f})/{cortina:.3f},0,1)"
    filtros += [
        f"[c0][c{usadas_a}]xfade=transition=wipeleft:duration={cortina:.3f}:offset={corte:.3f}"
        "[cort]",
        f"[cort][{indice_barra}:v]overlay=x='W*(1-{progresso})-w/2':y=0:eval=frame:"
        f"enable='between(t,{corte:.3f},{corte + cortina:.3f})'[corb]",
        f"[{indice_barra + 1}:a]aformat=sample_fmts=fltp:channel_layouts=stereo[mudo]",
        "[d0]anullsink",
        f"[d{usadas_a}]anullsink",
    ]
    meio = corte + cortina / 2
    rotulos = _ass_rotulos(pedido, [(0.1, meio, "Antes", "ANTES"), (meio, d, "Depois", "DEPOIS")])
    dst = _gravar(args, filtros, "corb", "mudo", pedido, [rotulos], pasta, "antes_depois.mp4")
    return {"video": dst}, _basis(
        pedido, "antes e depois com cortina deslizante (montagem)", comparacao="cortina",
        cortina_s=[corte, round(corte + cortina, 3)],
    )  # fmt: skip


# ------------------------------------------------------------------ registro

registro.registrar(registro.TipoDeBloco(
    "cartela_de_texto", "Cartela de texto",
    "Tela com texto no estilo escolhido; fundo de cor, gradiente, foto ou vídeo do projeto.",
    construido=True, conferir=_conferir_cartela, planejar=_planejar,
    renderizar=_render_cartela,
))  # fmt: skip
registro.registrar(registro.TipoDeBloco(
    "close_do_produto", "Close do produto",
    "Foto ou vídeo real do produto, de perto (foto com movimento de câmera).",
    construido=True, conferir=_conferir_material_real, planejar=_planejar,
    renderizar=_render_material,
))  # fmt: skip
registro.registrar(registro.TipoDeBloco(
    "b_roll", "Imagem de apoio",
    "Clipe ou foto real de apoio (foto com movimento de câmera; clipe recortado).",
    construido=True, conferir=_conferir_material_real, planejar=_planejar,
    renderizar=_render_material,
))  # fmt: skip
registro.registrar(registro.TipoDeBloco(
    "tela_de_aplicativo", "Tela de aplicativo",
    "Gravação de tela sua, inteira ou dentro de um celular desenhado pela fábrica.",
    construido=True, conferir=_conferir_tela, planejar=_planejar, renderizar=_render_tela,
))  # fmt: skip
registro.registrar(registro.TipoDeBloco(
    "antes_e_depois", "Antes e depois",
    "Duas fotos ou clipes com cortina deslizante ou lado a lado, com os rótulos ANTES e DEPOIS.",
    construido=True, conferir=_conferir_antes_e_depois, planejar=_planejar,
    renderizar=_render_antes_e_depois,
))  # fmt: skip

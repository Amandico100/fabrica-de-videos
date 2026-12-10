"""Partes comuns dos provedores de imagem por referência (Gemini, OpenAI).

Os dois aceitam as mesmas entradas e montam o pedido do mesmo jeito: cada imagem recebe um
número e um papel (`quadro`, `personagem`, `roupa`, `cenario`, `objeto`, `produto`,
`outro`, `base`), e a instrução cita as imagens pelo número. Assim um troca pelo outro em
`provider_overrides` sem mudar receita nenhuma. Aqui fica só o que não depende do serviço:
formato do pedido, preço e erros ficam em cada provedor.
"""

from __future__ import annotations

import mimetypes
import struct
from pathlib import Path
from typing import Any

from fabrica.media import ffmpeg
from fabrica.providers.base import Cap, NotCharged, RunContext

# Papéis das imagens de referência e como cada um é descrito para o modelo.
PAPEIS_EXTRAS = {
    "roupa": "OUTFIT reference",
    "cenario": "SETTING / BACKGROUND reference",
    "objeto": "OBJECT reference",
    "produto": "PRODUCT reference",
    "outro": "additional reference",
}
MIME_ACEITOS = {"image/png", "image/jpeg", "image/webp"}

KEYFRAME_PROMPT = (
    "Edit Image 1. Image 1 is a frame from a vertical video: keep exactly its framing, camera "
    "angle, pose, hand positions, body proportions, lighting, color grade and aspect ratio. "
    "Replace the person in Image 1 with the person shown in {personagem}: same face, hair, "
    "skin tone and body type. Take ONLY the identity from {personagem}: ignore the facial "
    "expression in {personagem} (a neutral face or a closed-mouth smile there must NOT be "
    "copied), and ignore their pose and framing too. The facial expression comes from "
    "Image 1{expressao}: copy exactly the mouth opening and shape (open or closed, "
    "mid-speech), which teeth are visible, eye openness, gaze direction, eyebrows and head "
    "tilt, so the new frame can replace the original frame of the video. Do not zoom in "
    "or out and do not reframe: the head has the same size and the same position in the "
    "frame as in Image 1, and the shoulders and hands stay where they are."
)
# Recorte do rosto do quadro original (etapa `image.face_crop` da `modelar`).
EXPRESSAO_DESCRICAO = (
    "EXPRESSION REFERENCE (close crop of the face in Image 1: copy only the expression)"
)
EXPRESSAO_PROMPT = (
    "{expressao} is the EXPRESSION REFERENCE, a close crop of the face in Image 1: reproduce "
    "exactly its mouth opening and shape, which teeth are visible, eye openness, gaze "
    "direction, eyebrows and head tilt. Take ONLY the expression from {expressao}, never the "
    "identity: hair, skin and facial features come from {personagem}. Do not copy its "
    "framing either: the head keeps the size and position it has in Image 1."
)
EXPRESSAO_CORRECAO = (
    "If the correction below mentions the mouth, eyes, eyebrows or expression, fix it by "
    "copying the mouth opening, eye openness and eyebrows exactly from {expressao}; the teeth "
    "themselves are never copied from {expressao} (see the teeth rule below)."
)
# Dentes: a ABERTURA da boca vem do original; os dentes em si são do personagem. Sem isto o
# gerador copiava o espaço entre os dentes da pessoa do vídeo original (prova7, 2026-12-10).
DENTES_PADRAO = (
    "natural, healthy, well-aligned teeth with even spacing and straight incisor edges, "
    "natural off-white color (not bleached, not glowing), no gap between the front teeth, "
    "no chipped, rounded, crooked or oversized teeth"
)
DENTES_PROMPT = (
    "Teeth: only the mouth opening and how much of the teeth shows follow Image 1; the teeth "
    "themselves belong to {personagem} and are never copied from the person in Image 1"
    "{expressao}: {dentes}. Keep them photorealistic, with the normal small irregularities of "
    "real teeth, never a flat white strip."
)
VARIACAO_PROMPT = (
    "Small variation for this version only, never changing identity, pose, framing or facial "
    "expression: {variacao}."
)
# Sem personagem (SPEC-015): a pessoa do vídeo fica; muda só o que as referências pedem.
KEYFRAME_PROMPT_SEM_PERSONAGEM = (
    "Edit Image 1. Image 1 is a frame from a vertical video: keep exactly its framing, camera "
    "angle, pose, hand positions, body proportions and aspect ratio. Keep the SAME person: "
    "same face, hair, skin tone, facial expression, mouth shape (open or closed, mid-speech), "
    "eye direction and head tilt, so the new frame can replace the original frame of the video. "
    "Do not zoom in or out and do not reframe: the head has the same size and the same "
    "position in the frame as in Image 1."
)
# Modos da criação por referência (parâmetro `modo` da etapa).
TROCAR_PROMPT = (
    "Change ONLY what the references and the instruction below ask for; everything else "
    "stays exactly as in Image 1."
)
MOVIMENTO_PROMPT = (
    "From Image 1 keep ONLY the movement: pose, gesture, body position, facial expression, "
    "mouth shape, framing and camera angle. Rebuild the outfit, the setting and the lighting "
    "from the references and the instruction below, as a new scene shot with the same camera."
)


def png_size(path: Path) -> tuple[int, int] | None:
    """Largura e altura lidas do cabeçalho do PNG (sem abrir outro programa)."""
    with path.open("rb") as handle:
        head = handle.read(24)
    if len(head) == 24 and head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
        return struct.unpack(">II", head[16:24])
    return None


def tamanho_da_imagem(path: Path) -> tuple[int, int]:
    size = png_size(path)
    if size is None:
        info = ffmpeg.probe(path)
        size = (info.width, info.height)
    return size


def preparar(path: Path, workdir: Path) -> tuple[Path, str]:
    """Garante PNG, JPEG ou WebP (converte o resto para PNG). Devolve (arquivo, tipo)."""
    tipo = mimetypes.guess_type(path.name)[0] or ""
    if tipo not in MIME_ACEITOS:
        convertido = workdir / f"ref_{path.stem}.png"
        ffmpeg.to_png(path, convertido)
        path, tipo = convertido, "image/png"
    return path, tipo


def lista(value: Path | list[Path] | None) -> list[Path]:
    if value is None:
        return []
    return list(value) if isinstance(value, list) else [value]


def nomes(numeros: list[int]) -> str:
    texto = ", ".join(str(n) for n in numeros)
    return f"Image {texto}" if len(numeros) == 1 else f"Images {texto}"


ESTILO_CENA_PADRAO = (
    "photorealistic smartphone photo, natural light, realistic skin texture, vertical 9:16"
)


def prompt_da_cena(ctx: RunContext) -> str:
    """Pedido de imagem de UMA cena do roteiro (receita `criar`, SPEC-007).

    Com a entrada `roteiro` (JSON do `text.script`) e o parâmetro `cena` (número, a partir
    de 1), o pedido vem da `descricao_visual` daquela cena + `estilo_visual`. Sem roteiro,
    devolve "" e vale o `prompt` de sempre.
    """
    import json

    arquivo = ctx.inputs.get("roteiro")
    if not isinstance(arquivo, Path):
        return ""
    try:
        numero = int(ctx.params.get("cena"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        raise NotCharged("diga qual cena do roteiro desenhar (parâmetro 'cena')") from None
    try:
        roteiro = json.loads(arquivo.read_text(encoding="utf-8"))
        cenas = list(roteiro["cenas"])
    except (OSError, ValueError, KeyError, TypeError):
        raise NotCharged("não consegui ler o roteiro; refaça a etapa do roteiro") from None
    cena = next((c for c in cenas if int(c.get("numero", 0)) == numero), None)
    if cena is None:
        raise NotCharged(
            f"o roteiro tem {len(cenas)} cena(s) e não tem a cena {numero}; refaça o roteiro "
            "pedindo o número certo de cenas"
        )
    descricao = " ".join(str(cena.get("descricao_visual") or "").split()).rstrip(".")
    if not descricao:
        raise NotCharged(f"a cena {numero} do roteiro veio sem descrição visual; refaça o roteiro")
    estilo = " ".join(str(ctx.params.get("estilo_visual") or ESTILO_CENA_PADRAO).split())
    return (
        f"Scene {numero} of a short vertical social media video: {descricao}. "
        f"Visual style: {estilo.rstrip('.')}. A single photo, no text, no letters, no captions, "
        "no logos, no watermark, no borders; natural hands with five fingers. Composition: "
        "leave clear headroom, with the top of the head below the top fifth of the frame "
        "(a title is added there later), and keep the lower third free of faces and hands "
        "(captions go there)."
    )


class Pedido:
    """Imagens do pedido, na ordem, cada uma com número, papel e descrição.

    Cada provedor transforma isso no formato do seu serviço (subclasse com `_incluir`).
    """

    def __init__(self, workdir: Path) -> None:
        self.workdir = workdir
        self.rotulos: list[dict[str, str]] = []
        self.arquivos: list[Path] = []
        self.descricoes: list[str] = []

    def imagem(self, papel: str, descricao: str, path: Path) -> int:
        numero = len(self.rotulos) + 1
        pronto, tipo = preparar(path, self.workdir)
        self._incluir(numero, descricao, pronto, tipo)
        self.arquivos.append(pronto)
        self.descricoes.append(descricao)
        self.rotulos.append({"imagem": str(numero), "papel": papel, "arquivo": path.name,
                             "tipo": tipo})  # fmt: skip
        return numero

    def _incluir(self, numero: int, descricao: str, path: Path, tipo: str) -> None:
        """Gancho para o provedor montar a parte do pedido (o Gemini põe a imagem inline)."""

    def numeros(self, papel: str) -> list[int]:
        return [int(r["imagem"]) for r in self.rotulos if r["papel"] == papel]


class _Referencias:
    """Monta pedido e instrução. A subclasse diz o tipo de `Pedido` e a proporção."""

    id: str
    classe_pedido: type[Pedido] = Pedido

    def _novo_pedido(self, ctx: RunContext) -> Pedido:
        return self.classe_pedido(ctx.workdir)

    def _proporcao(self, ctx: RunContext, base: Path | None) -> Any:  # pragma: no cover
        """Proporção pedida ao serviço; `base` é a imagem cuja proporção deve ser mantida."""
        raise NotImplementedError

    def _extras(self, ctx: RunContext, pedido: Pedido) -> None:
        for papel, descricao in PAPEIS_EXTRAS.items():
            for path in lista(ctx.inputs.get(papel)):  # type: ignore[arg-type]
                pedido.imagem(papel, descricao, path)

    def _frases_extras(self, pedido: Pedido) -> list[str]:
        frases = []
        if n := pedido.numeros("roupa"):
            frases.append(f"The person wears exactly the outfit shown in {nomes(n)}.")
        if n := pedido.numeros("cenario"):
            frases.append(
                f"Replace the background with the setting shown in {nomes(n)}, matching the "
                "original camera angle, perspective and lighting direction."
            )
        for papel, nome in (("objeto", "object"), ("produto", "product"), ("outro", "element")):
            if n := pedido.numeros(papel):
                frases.append(
                    f"Include the {nome} shown in "
                    f"{nomes(n)} naturally in the scene, keeping its exact shape, colors and "
                    "details."
                )
        return frases

    def _montar(self, ctx: RunContext) -> tuple[Pedido, Any]:  # pragma: no cover
        raise NotImplementedError

    def _prompt(self, ctx: RunContext, pedido: Pedido) -> str:  # pragma: no cover
        raise NotImplementedError


class Gerar(_Referencias):
    """Texto → imagem (vertical 9:16 por padrão). Aceita referências opcionais por papel."""

    capacidade = Cap.IMAGE_GENERATE
    nome_saida = "personagem"

    def _montar(self, ctx: RunContext) -> tuple[Pedido, Any]:
        if not str(ctx.params.get("prompt") or "").strip() and "roteiro" not in ctx.inputs:
            raise NotCharged("falta a descrição da imagem (parâmetro 'prompt')")
        prompt_da_cena(ctx)  # roteiro sem a cena pedida: erro claro antes de gastar
        pedido = self._novo_pedido(ctx)
        for path in lista(ctx.inputs.get("personagem")):  # type: ignore[arg-type]
            pedido.imagem("personagem", "CHARACTER reference (same face and hair)", path)
        self._extras(ctx, pedido)
        return pedido, self._proporcao(ctx, None)

    def _prompt(self, ctx: RunContext, pedido: Pedido) -> str:
        frases = [prompt_da_cena(ctx) or str(ctx.params["prompt"]).strip()]
        if n := pedido.numeros("personagem"):
            frases.append(f"The person is exactly the one shown in {nomes(n)}.")
        frases += self._frases_extras(pedido)
        if ctx.params.get("instrucao"):
            frases.append(str(ctx.params["instrucao"]))
        return " ".join(frases)


class Quadro(_Referencias):
    """Quadro-chave: o primeiro quadro da tomada com o NOSSO personagem, mesma pose e cena.

    Mesmas entradas do quadro-chave do Hugging Face (`quadro`, `personagem`) e mesmos
    parâmetros (`roupa`, `cenario`, `prompt_completo`, `semente`), mais referências opcionais
    por papel (`roupa`, `cenario`, `objeto`, `produto`, `outro`: imagens) e `instrucao`.
    """

    capacidade = Cap.KEYFRAME
    nome_saida = "quadro_chave"

    def _montar(self, ctx: RunContext) -> tuple[Pedido, Any]:
        # Sem personagem vale se houver referência ou frase (SPEC-015): a pessoa do vídeo
        # fica e muda só a roupa, o cenário ou o objeto.
        tem_pedido = ctx.params.get("instrucao") or any(p in ctx.inputs for p in PAPEIS_EXTRAS)
        if "quadro" not in ctx.inputs or ("personagem" not in ctx.inputs and not tem_pedido):
            raise NotCharged(f"{self.id} precisa do quadro original e da imagem do personagem")
        pedido = self._novo_pedido(ctx)
        quadro = ctx.one("quadro")
        pedido.imagem("quadro", "ORIGINAL VIDEO FRAME (keep pose, framing and light)", quadro)
        # Ficha com várias imagens (até 4: ângulo, mestre, dentes, corpo) chega em
        # "personagens"; "personagem" é a principal, para quem aceita uma só.
        imagens_personagem = ctx.inputs.get("personagens") or ctx.inputs.get("personagem")
        for path in lista(imagens_personagem):  # type: ignore[arg-type]
            pedido.imagem(
                "personagem", "CHARACTER reference (use this face and hair only)", path
            )
        # Só com personagem: sem ele a pessoa do vídeo fica e a expressão já é a dela.
        if "personagem" in ctx.inputs and isinstance(ctx.inputs.get("expressao"), Path):
            pedido.imagem("expressao", EXPRESSAO_DESCRICAO, ctx.one("expressao"))
        self._extras(ctx, pedido)
        return pedido, self._proporcao(ctx, quadro)

    def _prompt(self, ctx: RunContext, pedido: Pedido) -> str:
        if ctx.params.get("prompt_completo"):
            return str(ctx.params["prompt_completo"])
        movimento = ctx.params.get("modo") == "movimento"
        if pedido.numeros("personagem"):
            personagem = nomes(pedido.numeros("personagem"))
            expressao = nomes(pedido.numeros("expressao")) if pedido.numeros("expressao") else ""
            frases = [KEYFRAME_PROMPT.format(
                personagem=personagem,
                expressao=f" and its close-up in {expressao}" if expressao else "",
            )]  # fmt: skip
            if expressao:
                frases.append(EXPRESSAO_PROMPT.format(expressao=expressao, personagem=personagem))
                if ctx.note:
                    frases.append(EXPRESSAO_CORRECAO.format(expressao=expressao))
            frases.append(DENTES_PROMPT.format(
                personagem=personagem,
                expressao=f" or from {expressao}" if expressao else "",
                dentes=str(ctx.params.get("dentes") or DENTES_PADRAO).strip().rstrip("."),
            ))  # fmt: skip
        else:
            frases = [KEYFRAME_PROMPT_SEM_PERSONAGEM]
        if movimento:
            frases.append(MOVIMENTO_PROMPT)
        elif ctx.params.get("modo") == "trocar":
            frases.append(TROCAR_PROMPT)
        # No modo "movimento" a roupa e o cenário NÃO vêm do quadro original: saem das
        # referências, do texto e da frase. Nos demais, o que não foi pedido fica igual.
        roupa, cenario = ctx.params.get("roupa"), ctx.params.get("cenario")
        if not pedido.numeros("roupa"):
            if roupa:
                frases.append(f"The person wears: {roupa}.")
            elif not movimento:
                frases.append("Keep the clothing of the person in Image 1.")
        if not pedido.numeros("cenario"):
            if cenario:
                frases.append(
                    f"Replace the background with: {cenario}, keeping the camera angle and light."
                )
            elif not movimento:
                frases.append("Keep the background of Image 1 unchanged.")
        frases += self._frases_extras(pedido)
        if ctx.params.get("instrucao"):
            frases.append(f"Also: {ctx.params['instrucao']}")
        if ctx.params.get("variacao"):
            frases.append(VARIACAO_PROMPT.format(variacao=ctx.params["variacao"]))
        frases.append(
            "Photorealistic smartphone video frame, natural skin texture, correct hands, "
            "no text, no watermark, no borders."
        )
        return " ".join(frases)


class Edicao(_Referencias):
    """Edição: imagem + referências por papel + instrução → mesma imagem com a troca pedida."""

    capacidade = Cap.IMAGE_EDIT
    nome_saida = "editada"

    def _montar(self, ctx: RunContext) -> tuple[Pedido, Any]:
        if "imagem" not in ctx.inputs:
            raise NotCharged(f"{self.id} precisa da imagem a editar (entrada 'imagem')")
        pedido = self._novo_pedido(ctx)
        imagem = ctx.one("imagem")
        pedido.imagem("base", "IMAGE TO EDIT", imagem)
        for path in lista(ctx.inputs.get("personagem")):  # type: ignore[arg-type]
            pedido.imagem("personagem", "CHARACTER reference (use this face and hair)", path)
        self._extras(ctx, pedido)
        if len(pedido.rotulos) == 1 and not ctx.params.get("instrucao"):
            raise NotCharged(
                "diga o que muda: mande uma referência (roupa, cenário, objeto) ou o texto "
                "'instrucao'"
            )
        return pedido, self._proporcao(ctx, imagem)

    def _prompt(self, ctx: RunContext, pedido: Pedido) -> str:
        if ctx.params.get("prompt_completo"):
            return str(ctx.params["prompt_completo"])
        frases = [
            "Edit Image 1. Keep everything that is not mentioned exactly the same: the "
            "person's face and identity, pose, framing, camera angle, lighting, background "
            "and aspect ratio."
        ]
        if n := pedido.numeros("personagem"):
            frases.append(f"The person must look exactly like {nomes(n)}.")
        frases += self._frases_extras(pedido)
        if ctx.params.get("instrucao"):
            frases.append(f"Change: {ctx.params['instrucao']}")
        frases.append("Photorealistic, no text, no watermark, no borders.")
        return " ".join(frases)

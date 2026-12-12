"""Contrato entre o motor e quem executa o trabalho.

O motor só conhece CAPACIDADES ("recortar", "trocar personagem", "montar"). Um PROVEDOR
declara quais capacidades atende e devolve arquivos + custo + classe de evidência.
Trocar de modelo (Wan → sucessor, GPU própria → API) é registrar outro provedor para a
mesma capacidade: receitas, apps e painel não mudam.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


class Cap:
    """Capacidades conhecidas. Novas entram aqui e no catálogo."""

    CUT = "media.cut"
    FRAME = "media.frame"
    IMAGE_GENERATE = "image.generate"
    KEYFRAME = "image.keyframe"
    REPLACE_CHARACTER = "video.replace_character"
    CONCAT = "compose.concat"
    COMPARE = "compose.compare"
    CONFORM = "media.conform"
    TRANSCRIBE = "audio.transcribe"
    CAPTIONS = "compose.captions"
    MULTICAM = "compose.multicam"
    AUDIO_MASTER = "audio.master"
    COLLECT_LIST = "collect.list"  # listar vídeos e métricas públicas de um perfil (sem baixar)
    COLLECT_DOWNLOAD = "collect.download"  # baixar um vídeo de terceiros como referência
    IMAGE_EDIT = "image.edit"  # refazer uma imagem a partir de referências (roupa, cenário, objeto)
    SPEECH = "audio.speech"  # texto -> fala
    SFX = "audio.sfx"  # efeito sonoro a partir de descrição
    MUSIC = "audio.music"  # trilha instrumental a partir de descrição
    VOICE_APPLY = "compose.voice"  # troca a faixa de áudio do vídeo pela narração
    DUB = "compose.dub"  # encaixa a fala traduzida no tempo do vídeo original (dublagem)
    TRANSLATE = "text.translate"  # traduzir a transcrição mantendo tempos e tom
    SCRIPT = "text.script"  # escrever/reescrever roteiro
    JUDGE = "judge.vision"  # juiz automático: olha imagens/quadros e dá nota com motivo
    # Ficha de personagem (SPEC-004)
    IMAGE_EDIT_IDENTITY = "image.edit_identity"  # variação da mesma pessoa (ângulo, corpo, roupa)
    FACE_SIMILARITY = "image.face_similarity"  # nota de semelhança de rosto contra o mestre
    FRAMING = "image.framing"  # enquadramento da tomada (close/meio/corpo, frente/lado)
    BURNED_TEXT = "video.burned_text"  # o vídeo já tem legenda queimada? em que faixa?
    FACE_CROP = "image.face_crop"  # recorte do rosto do quadro original (referência de expressão)
    # Criar do zero (SPEC-007)
    COMPOSE_STILLS = "compose.stills"  # vídeo a partir de imagens paradas + narração
    # Modelar na placa alugada (fabrica/placa): uma sessão anima a imagem-base de cada tomada
    ANIMATE_BASE = "video.animate_base"
    MIRROR = "media.mirror"  # espelhar a atuação antes de gerar (grátis, CPU)
    MENTIONS = "text.mentions"  # nome, @, preço e cupom do original, para o dono revisar
    # Formatos de loja (receitas_loja.py)
    COPY = "text.copy"  # copy de produto: 3 variações de gancho, narração, telas e legenda
    COMPOSE_PRODUCT = "compose.product"  # vídeo de produto montado com o material real
    # Imagem nível máximo (fabrica/qualidade_imagem.py)
    SET_IDENTITY = "image.set_identity"  # o conjunto da ficha é o mesmo rosto? qual destoa?
    # Voz do personagem criada pela fábrica (fabrica/placa/narracao.py): descrição -> tomadas
    # de referência -> a mais limpa vira a voz fixa
    VOICE_DESIGN = "audio.voice_design"
    # Fala para fala (fabrica/placa/fala_para_fala.py): gravação humana (ou voz de texto) ->
    # a mesma fala no timbre do personagem (Seed-VC 44 kHz). Saídas iguais às de audio.speech
    # (audio + transcricao), para quem consome a narração não ver diferença.
    VOICE_CONVERT = "audio.voice_convert"
    # Fala nova e apresentador (fabrica/placa/fala.py, InfiniteTalk, prova 23)
    REDUB = "video.redub"  # vídeo + áudio novo -> o mesmo vídeo com a boca no áudio novo
    TALKING_HEAD = "video.talking_head"  # imagem do personagem + áudio -> vídeo falando
    # Vídeo = sequência de blocos (fabrica/blocos): o vídeo de cada bloco grátis e a montagem
    # final (corte/fusão, textos por bloco, imagens por cima). Provedor local: ffmpeg.
    COMPOSE_BLOCKS = "compose.blocks"


@dataclass
class RunContext:
    capability: str
    params: dict[str, Any]
    inputs: dict[str, Path | list[Path]]
    workdir: Path
    note: str = ""  # pedido de correção humano ("corrija a mão"), quando é refação
    entry: dict[str, Any] = field(default_factory=dict)  # linha do catálogo escolhida
    # Pior classe de evidência entre as etapas que alimentam esta ("montagem" se nenhuma).
    upstream_evidence: str = "montagem"
    attempt: int = 1  # número da tentativa desta etapa (1 na primeira)

    def one(self, name: str) -> Path:
        value = self.inputs[name]
        if isinstance(value, list):
            raise TypeError(f"entrada '{name}' é uma lista; use many()")
        return value

    def many(self, name: str) -> list[Path]:
        value = self.inputs[name]
        return value if isinstance(value, list) else [value]


@dataclass
class RunResult:
    outputs: dict[str, Path]
    evidence: str
    model: str = ""
    model_version: str = ""
    cost_usd: float = 0.0
    cost_basis: dict[str, Any] = field(default_factory=dict)
    # Só de quem confere (etapa com `confere`): {aprovado, nota, limiar, motivo}.
    veredito: dict[str, Any] | None = None


def note_offset(note: str) -> int:
    """Pedido de correção muda a semente: a refação não repete o mesmo resultado."""
    return sum(note.encode()) % 9973 if note else 0


def seed_for(ctx: RunContext, default: int) -> int:
    """Semente efetiva = base + (tentativa − 1) + deslocamento do pedido de correção.

    A primeira tentativa sem pedido usa a semente base, igual a antes; refazer sozinho
    (conferente reprovou) nunca repete a mesma imagem.
    """
    base = int(ctx.params.get("semente", default))
    return base + max(ctx.attempt - 1, 0) + note_offset(ctx.note)


def limiar_pedido(ctx: RunContext, padrao: float) -> float:
    """Limiar da conferência: o pedido, senão o do catálogo, senão `padrao`.

    Um valor explícito (inclusive 0) vale como veio; só "vazio" (ausente, None, "") cai no
    seguinte. Antes, `or` tratava 0 como vazio e o limiar pedido sumia sem aviso.
    """
    for valor in (ctx.params.get("limiar"), ctx.entry.get("limiar")):
        if valor not in (None, ""):
            return float(valor)
    return float(padrao)


class Provider(Protocol):
    """Provedor pago declara `metered = True` e `estimate_cost(ctx) -> (usd, base)`.

    O motor usa a estimativa para aplicar o teto de gasto ANTES da chamada e deixa o valor
    reservado na tentativa; o provedor não precisa (nem deve) cuidar do teto sozinho.

    Provedor que manda mídia da fonte para fora desta máquina declara `externo = True`:
    o motor recusa rodá-lo em fonte marcada como "referência" (vídeo de terceiros).
    """

    id: str

    def run(self, ctx: RunContext) -> RunResult: ...


# Rótulo único do custo "medido" (chave `custo_medido` em cost_basis): NÃO é a cobrança do
# extrato; é o uso que o próprio serviço informou na resposta multiplicado pelo preço de tabela.
TIPO_CUSTO_MEDIDO = "calculado pelo uso informado × tabela (conferir no extrato)"


class ProviderError(RuntimeError):
    """Falha esperada de um provedor (fila cheia, entrada recusada, saldo, tempo esgotado).

    `custo_parcial_usd`: o que o provedor JÁ sabe que foi cobrado antes de falhar (ex.: duas
    chamadas pagas com resposta fora do formato). O motor grava o maior entre isto e a reserva.

    `custo_exato`: o provedor garante que `custo_parcial_usd` é TUDO o que foi cobrado (ex.:
    placa alugada por tempo, já apagada e conferida). Só então o motor grava esse valor no
    lugar da reserva, mesmo sendo menor: o gasto registrado é o medido, não o teto.
    """

    def __init__(
        self,
        *args: object,
        custo_parcial_usd: float | None = None,
        base_custo_parcial: dict[str, Any] | None = None,
        custo_exato: bool = False,
    ) -> None:
        super().__init__(*args)
        self.custo_parcial_usd = custo_parcial_usd
        self.base_custo_parcial = base_custo_parcial or {}
        self.custo_exato = custo_exato


class NotCharged(ProviderError):
    """Falha de provedor pago ANTES de qualquer cobrança (chave ausente, entrada recusada)."""

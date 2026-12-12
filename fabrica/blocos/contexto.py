"""Contexto de planejamento: o que um tipo de bloco precisa saber do trabalho.

Resolve a `fonte` de cada bloco em material concreto (arquivo do depósito + trecho), conferindo
já na criação do trabalho que o arquivo existe, é deste projeto e é foto ou vídeo, e anota se
ele descende de material de terceiros (procedência honesta: o motor também propaga isso para
cada arquivo gerado a partir dele).

Ordem: `fonte.material` (com `fonte.trecho`, recorta o vídeo do material) → `fonte.trecho`
(trecho do vídeo de origem do trabalho) → `fonte.tomadas` (tomadas do vídeo de origem) →
`elementos.produto` (o material real da oferta, vídeo primeiro).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from fabrica.db import Artifact, Job, Rights, Shot, Source


@dataclass(frozen=True)
class MaterialDoBloco:
    artifact: str
    tipo: str  # foto | video
    inicio: float = 0.0
    fim: float = 0.0  # 0 = até o fim do arquivo
    terceiros: bool = False
    de_onde: str = ""

    def info(self) -> dict[str, Any]:
        dado = asdict(self)
        dado.pop("artifact")
        return dado


@dataclass
class Contexto:
    job: Job | None
    source: Source | None
    shots: list[Shot]
    plano: dict[str, Any]
    session: Any = None
    _ofertas: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def global_(self) -> dict[str, Any]:
        return self.plano["global"]

    @property
    def project_id(self) -> str:
        return self.job.project_id if self.job is not None else ""

    # ------------------------------------------------------------ artefatos

    def artefato(self, artifact_id: str, onde: str) -> tuple[str, bool]:
        """(tipo "foto"|"video", descende de terceiros) de um arquivo do projeto."""
        from fabrica import procedencia

        if self.session is None:
            raise ValueError(f"{onde}: os arquivos só são conferidos ao criar o trabalho pelo "
                             "painel ou pela API")  # fmt: skip
        artefato = self.session.get(Artifact, artifact_id)
        if artefato is None:
            raise ValueError(f"{onde}: o arquivo '{artifact_id}' não existe no depósito; envie "
                             "a foto ou o vídeo para o projeto e use o id que ele recebeu")
        motivo = procedencia.motivo_de_outro_projeto(self.session, artifact_id, self.project_id)
        if motivo:
            raise ValueError(f"{onde}: {motivo}")
        tipo = {"imagem": "foto", "video": "video"}.get(artefato.kind)
        if tipo is None:
            raise ValueError(f"{onde}: o arquivo '{artifact_id}' não é foto nem vídeo")
        terceiros = procedencia.descende_de_referencia(
            procedencia.origens(self.session, artifact_id))
        return tipo, terceiros

    def oferta(self, oferta_id: str, onde: str) -> dict[str, Any]:
        from fabrica import ofertas
        from fabrica.services import ServiceError

        if oferta_id not in self._ofertas:
            if self.session is None or self.job is None:
                raise ValueError(f"{onde}: a oferta só é lida ao criar o trabalho pelo painel ou "
                                 "pela API")  # fmt: skip
            try:
                self._ofertas[oferta_id] = ofertas.snapshot(self.session, oferta_id,
                                                            self.job.project_id)
            except ServiceError as exc:
                raise ValueError(f"{onde}: oferta '{oferta_id}': {exc}") from None
        return self._ofertas[oferta_id]

    # ------------------------------------------------------------ material do bloco

    def materiais(self, bloco: dict[str, Any], onde: str) -> list[MaterialDoBloco]:
        fonte = bloco.get("fonte") or {}
        terceiros_da_fonte = self.source is not None and self.source.rights == Rights.REFERENCE
        if fonte.get("material"):
            ids = fonte["material"] if isinstance(fonte["material"], list) else [fonte["material"]]
            trecho = fonte.get("trecho") or [0.0, 0.0]
            saida = []
            for artifact_id in ids:
                tipo, terceiros = self.artefato(artifact_id, onde)
                a, b = (trecho if tipo == "video" else (0.0, 0.0))
                saida.append(MaterialDoBloco(artifact_id, tipo, a, b, terceiros, "material"))
            return saida
        if fonte.get("trecho"):
            if self.source is None:
                raise ValueError(f"{onde}: pediu um trecho, mas o trabalho não tem vídeo de "
                                 "origem; escolha o vídeo ou use 'material'")  # fmt: skip
            a, b = fonte["trecho"]
            duracao = float((self.source.probe or {}).get("duration") or 0)
            if duracao and a >= duracao:
                raise ValueError(f"{onde}: o trecho começa em {a:g} s, mas o vídeo de origem tem "
                                 f"{duracao:.1f} s")  # fmt: skip
            return [MaterialDoBloco(self.source.artifact_id, "video", a, b, terceiros_da_fonte,
                                    f"trecho {a:g}-{b:g} s do vídeo de origem")]  # fmt: skip
        if fonte.get("tomadas"):
            if self.source is None:
                raise ValueError(f"{onde}: pediu tomadas, mas o trabalho não tem vídeo de origem")
            por_indice = {s.index: s for s in self.shots}
            faltam = [t for t in fonte["tomadas"] if t not in por_indice]
            if faltam:
                existem = ", ".join(str(i) for i in sorted(por_indice)) or "nenhuma"
                raise ValueError(f"{onde}: a(s) tomada(s) {faltam} não existe(m) no vídeo de "
                                 f"origem (existem: {existem})")  # fmt: skip
            return [
                MaterialDoBloco(self.source.artifact_id, "video", round(por_indice[t].start, 3),
                                round(por_indice[t].end, 3), terceiros_da_fonte, f"tomada {t}")
                for t in fonte["tomadas"]
            ]  # fmt: skip
        produto = (bloco.get("elementos") or {}).get("produto")
        if produto:
            oferta = self.oferta(produto, onde)
            itens = [m for m in oferta.get("material") or [] if m.get("artifact")]
            itens.sort(key=lambda m: 0 if m.get("tipo") == "video" else 1)  # vídeo primeiro
            if not itens:
                raise ValueError(f"{onde}: a oferta '{oferta.get('nome')}' não tem fotos nem "
                                 "vídeos; envie o material real do produto para a oferta")
            return [
                MaterialDoBloco(str(m["artifact"]), "video" if m.get("tipo") == "video" else "foto",
                                terceiros=m.get("origem") == "terceiros",
                                de_onde=f"oferta {oferta.get('nome')}")
                for m in itens
            ]  # fmt: skip
        return []

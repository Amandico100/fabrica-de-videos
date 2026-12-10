"""Procedência dos artefatos: de que projeto veio, se descende de vídeo de terceiros e com que
rótulo de evidência nasceu.

Por que existe: o depósito é endereçado por conteúdo (sha256) e compartilhado pela instalação
inteira. Um id de artefato sozinho não diz de onde o arquivo veio. Sem isso, um quadro tirado
de um vídeo "referência" (de terceiros) poderia ir para um serviço de fora como "foto do
personagem", ou a imagem de um projeto entrar no trabalho de outro.

Duas fontes de verdade, sempre somadas (erra para o lado seguro):

1. `Artifact.meta["origens"]`: gravada no momento em que o arquivo nasce ou entra (importar
   fonte, guardar resultado de etapa, envio para a biblioteca ou para o personagem, linha de
   comando). O mesmo arquivo pode ter várias origens (o mesmo conteúdo em dois projetos).
2. Derivada do banco, para artefatos antigos (antes de existir o campo): fonte que usa o
   arquivo, referência da biblioteca, imagem de personagem e tentativa que o produziu.

Regras:
- se QUALQUER origem conhecida descende de fonte "referência", o arquivo é "referência";
- o arquivo pertence a um projeto se alguma origem conhecida é daquele projeto;
- sem nenhuma origem conhecida, a procedência é desconhecida (quem pergunta decide; o motor
  RECUSA mandar para serviço de fora);
- evidência de origem = o pior rótulo entre as origens; sem origem, "externo".
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import String, cast, select
from sqlalchemy.orm import Session

from fabrica.db import (
    Artifact,
    Attempt,
    Character,
    CharacterAsset,
    Evidence,
    Referencia,
    Rights,
    Source,
    Status,
)

# Do pior para o melhor (o mesmo critério do motor). Desconhecido conta como simulado.
_ORDEM = (Evidence.SIMULATED, Evidence.EXTERNAL, Evidence.GENERATIVE, Evidence.DETERMINISTIC)


def pior(rotulos: set[str] | list[str]) -> str:
    presentes = set(rotulos)
    if not presentes:
        return Evidence.EXTERNAL
    if presentes - set(_ORDEM):
        return Evidence.SIMULATED
    return next(e for e in _ORDEM if e in presentes)


# ------------------------------------------------------------------ gravar


def registrar(
    session: Session,
    artifact: Artifact,
    *,
    projeto: str,
    de: str,
    referencia: bool,
    evidencia: str,
    **extra: Any,
) -> None:
    """Acrescenta uma origem ao artefato (sem repetir a mesma)."""
    nova = {
        "projeto": projeto,
        "de": de,
        "referencia": bool(referencia),
        "evidencia": evidencia,
        **{k: v for k, v in extra.items() if v not in (None, "")},
    }
    meta = dict(artifact.meta or {})
    origens = [dict(o) for o in meta.get("origens") or []]
    if nova in origens:
        return
    origens.append(nova)
    meta["origens"] = origens
    artifact.meta = meta  # dicionário novo: o SQLAlchemy só grava JSON reatribuído
    session.flush()


def registrar_envio(
    session: Session, artifact: Artifact, projeto: str, *, de: str = "envio"
) -> None:
    """Arquivo do usuário (envio pelo painel ou caminho na linha de comando).

    Não dá para saber de onde ele veio: fica "externo" e não "referência". Se o MESMO
    conteúdo já tiver uma origem "referência" (ex.: um quadro de vídeo de terceiros baixado e
    reenviado), a regra "qualquer origem referência vale" continua barrando.
    """
    registrar(session, artifact, projeto=projeto, de=de, referencia=False,
              evidencia=Evidence.EXTERNAL)  # fmt: skip


# ------------------------------------------------------------------ ler


def _tentativas_que_produziram(session: Session, artifact_id: str) -> list[Attempt]:
    candidatas = session.scalars(
        select(Attempt).where(
            Attempt.status == Status.DONE,
            cast(Attempt.outputs, String).like(f'%"{artifact_id}"%'),
        )
    ).all()
    return [a for a in candidatas if artifact_id in (a.outputs or {}).values()]


def _ids_de_entrada(inputs: dict[str, Any]) -> list[str]:
    ids: list[str] = []
    for value in (inputs or {}).values():
        for item in value if isinstance(value, list) else [value]:
            if isinstance(item, dict) and item.get("artifact"):
                ids.append(str(item["artifact"]))
    return ids


def origens(
    session: Session,
    artifact_id: str,
    *,
    com_referencia: bool = True,
    _vistos: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Todas as origens conhecidas do artefato (gravadas + derivadas do banco).

    `com_referencia=False` pula a parte cara (seguir as entradas dos trabalhos antigos para
    saber se descendem de "referência"): serve para quem só quer o rótulo de evidência.
    """
    vistos = _vistos if _vistos is not None else set()
    vistos.add(artifact_id)
    artifact = session.get(Artifact, artifact_id)
    if artifact is None:
        return []
    achadas: list[dict[str, Any]] = [dict(o) for o in (artifact.meta or {}).get("origens") or []]
    for source in session.scalars(select(Source).where(Source.artifact_id == artifact_id)):
        achadas.append({"projeto": source.project_id, "de": "fonte", "direitos": source.rights,
                        "referencia": source.rights == Rights.REFERENCE,
                        "evidencia": Evidence.EXTERNAL})  # fmt: skip
    for ref in session.scalars(select(Referencia).where(Referencia.artifact_id == artifact_id)):
        achadas.append({"projeto": ref.project_id, "de": "biblioteca", "referencia": False,
                        "evidencia": Evidence.EXTERNAL})  # fmt: skip
    assets = session.scalars(
        select(CharacterAsset).where(CharacterAsset.artifact_id == artifact_id)
    ).all()
    for asset in assets:
        character = session.get(Character, asset.character_id)
        achadas.append({
            "projeto": character.project_id if character else None, "de": "personagem",
            "referencia": False,
            "evidencia": (asset.meta or {}).get("evidencia") or Evidence.EXTERNAL,
        })  # fmt: skip
    # Artefato antigo (sem origem gravada) produzido por uma etapa: o projeto é o do trabalho
    # e ele descende de "referência" se a fonte do trabalho é, ou se qualquer arquivo de
    # entrada do trabalho é (conta para cima: o trabalho inteiro, não só a etapa).
    for attempt in _tentativas_que_produziram(session, artifact_id):
        job = attempt.task.job
        referencia = bool(job.source is not None and job.source.rights == Rights.REFERENCE)
        if not referencia and com_referencia:
            for task in job.tasks:
                for entrada in _ids_de_entrada(task.inputs):
                    if entrada in vistos:
                        continue
                    if descende_de_referencia(origens(session, entrada, _vistos=vistos)):
                        referencia = True
                        break
                if referencia:
                    break
        achadas.append({"projeto": job.project_id, "de": "tarefa", "trabalho": job.id,
                        "referencia": referencia, "evidencia": attempt.evidence})  # fmt: skip
    return achadas


def descende_de_referencia(lista: list[dict[str, Any]]) -> bool:
    return any(o.get("referencia") for o in lista)


def projetos(lista: list[dict[str, Any]]) -> set[str]:
    return {str(o["projeto"]) for o in lista if o.get("projeto")}


def evidencia_de_origem(session: Session, artifact_id: str) -> str:
    """Pior rótulo entre as origens do arquivo; sem origem conhecida, "externo"."""
    lista = origens(session, artifact_id, com_referencia=False)
    return pior({str(o.get("evidencia") or "") for o in lista})


def motivo_para_nao_enviar(session: Session, artifact_id: str, project_id: str) -> str | None:
    """Por que este arquivo NÃO pode ir para um serviço de fora num trabalho deste projeto.

    Devolve None quando pode. Em dúvida, recusa (procedência desconhecida).
    """
    lista = origens(session, artifact_id)
    if not lista:
        return (
            f"não sei de onde veio o arquivo {artifact_id} (sem procedência registrada), então "
            "ele não vai para um serviço de fora. Envie a imagem de novo pelo painel (biblioteca "
            "de referências ou imagens do personagem) ou use um modelo que rode nesta máquina."
        )
    if descende_de_referencia(lista):
        return (
            f"o arquivo {artifact_id} veio de um vídeo marcado como \"referência\" (de terceiros, "
            "só para estudo) e não sai desta máquina para serviço nenhum. Use uma imagem "
            "própria, licenciada ou gerada pela fábrica."
        )
    if project_id not in projetos(lista):
        return (
            f"o arquivo {artifact_id} é de outro projeto e não entra neste trabalho. Envie a "
            "imagem para a biblioteca deste projeto ou escolha um personagem deste projeto."
        )
    return None

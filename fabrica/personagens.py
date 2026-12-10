"""Casos de uso da ficha de personagem (SPEC-004), com sessão de banco.

Usados igualmente pela API e pela linha de comando:
bíblia → trabalho `rostos` → escolher o mestre → trabalho `ficha` → aprovar a ficha.
E, na hora de modelar um vídeo, a ficha resolvida por papel para a receita (que é pura).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from fabrica import catalog, engine, ficha, services
from fabrica.db import Character, CharacterAsset, Evidence, Job, Source, Status, Task, now
from fabrica.providers.base import Cap

ServiceError = services.ServiceError


def get_character(session: Session, character_id: str) -> Character:
    character = session.get(Character, character_id)
    if character is None:
        raise ServiceError(f"personagem '{character_id}' não existe")
    return character


def _mestre(character: Character) -> CharacterAsset | None:
    return next((a for a in character.assets if a.role == ficha.MESTRE), None)


def ficha_do_personagem(character: Character) -> dict[str, str]:
    """Imagens por papel {papel: id do artefato}. Personagem antigo: `frente` vale como mestre."""
    roles: dict[str, str] = {}
    for asset in character.assets:
        if ficha.papel_valido(asset.role) and asset.role not in roles:
            roles[asset.role] = asset.artifact_id
    if ficha.MESTRE not in roles:
        front = next((a for a in character.assets if a.role == ficha.LEGADO_FRENTE), None)
        if front is not None:
            roles[ficha.MESTRE] = front.artifact_id
    return roles


def params_para_modelar(session: Session, character: Character, source: Source) -> dict[str, Any]:
    """Parâmetros da `modelar` para um personagem: a ficha por papel. Antes, mede o
    enquadramento das tomadas de fonte antiga (a receita só lê o que já está gravado)."""
    if character.project_id != source.project_id:
        raise ServiceError("o personagem é de outro projeto")
    roles = ficha_do_personagem(character)
    if ficha.MESTRE not in roles:
        raise ServiceError("o personagem ainda não tem imagem de referência")
    services.ensure_framing(session, source)
    return {"ficha": roles, "personagem_id": character.id}


# ------------------------------------------------------------------ bíblia


def salvar_biblia(session: Session, character: Character, bible: dict[str, Any]) -> Character:
    """Grava a bíblia (formato da SPEC-004). Recusa idade < 21 e título regulamentado."""
    errors = ficha.validar_biblia(bible)
    if errors:
        raise ServiceError("bíblia recusada: " + "; ".join(errors))
    character.bible = dict(bible)
    session.flush()
    return character


def _overrides(pairs: dict[str, str | None]) -> dict[str, str]:
    chosen = {cap: provider for cap, provider in pairs.items() if provider}
    for capability, provider in chosen.items():
        catalog.choose(capability, provider)  # erro claro antes de criar o trabalho
    return chosen


# ------------------------------------------------------------------ rostos e mestre


def criar_rostos(
    session: Session,
    character: Character,
    *,
    quantidade: int = 8,
    semente: int | None = None,
    provedor: str | None = None,
) -> Job:
    """Trabalho `rostos`: candidatos a mestre gerados só de texto (sem imagem de entrada)."""
    if _mestre(character) is not None:
        raise ServiceError(
            "esta personagem já tem rosto-mestre, e ele não muda. Para outro rosto, crie "
            "outra personagem."
        )
    errors = ficha.validar_biblia(character.bible or {})
    if errors:
        raise ServiceError("complete a bíblia antes de gerar rostos: " + "; ".join(errors))
    params: dict[str, Any] = {
        "personagem_id": character.id,
        "aparencia": character.bible["aparencia"],
        "quantidade": quantidade,
    }
    if semente is not None:
        params["semente"] = semente
    try:
        return engine.create_job(
            session,
            project_id=character.project_id,
            source_id=None,
            recipe_id="rostos",
            params=params,
            provider_overrides=_overrides({Cap.IMAGE_GENERATE: provedor}),
        )
    except (engine.EngineError, catalog.CatalogError, ValueError) as exc:
        raise ServiceError(str(exc)) from exc


def _meta_de(task: Task, attempt: Any, **extra: Any) -> dict[str, Any]:
    """Proveniência de uma imagem da ficha (os 8 campos da SPEC-004 + de onde veio)."""
    basis = attempt.cost_basis or {}
    return {
        "tentativa": attempt.number,
        "modelo": attempt.model,
        "versao": attempt.model_version,
        "pedido": basis.get("prompt") or task.params.get("prompt", ""),
        "semente": basis.get("semente", task.params.get("semente")),
        "data": now().isoformat(),
        "trabalho": task.job_id,
        "tarefa": task.key,
        "tentativa_id": attempt.id,
        "provedor": attempt.provider,
        **extra,
    }


def escolher_mestre(
    session: Session,
    character: Character,
    job_id: str,
    task_key: str,
    *,
    aceitar_simulado: bool = False,
) -> CharacterAsset:
    """Grava um candidato do trabalho `rostos` como `mestre` (D8).

    Só aceita saída de `image.generate` de um trabalho `rostos` sem nenhuma imagem de entrada,
    com evidência `generativo`. Candidato `simulado` só vira mestre DE TESTE, com pedido
    explícito, e fica marcado "simulado" para sempre (a ficha herda o rótulo).
    """
    if _mestre(character) is not None:
        raise ServiceError(
            "esta personagem já tem rosto-mestre, e ele não muda. Para outro rosto, crie "
            "outra personagem."
        )
    job = session.get(Job, job_id)
    if job is None or job.recipe != "rostos" or job.source_id is not None:
        raise ServiceError(
            "o rosto-mestre só pode vir de um candidato de um trabalho 'rostos' (gerado só de "
            "texto). Quadro-chave, quadro de vídeo ou imagem enviada nunca viram mestre."
        )
    if job.params.get("personagem_id") != character.id:
        raise ServiceError("esse trabalho de rostos é de outra personagem")
    task = next((t for t in job.tasks if t.key == task_key), None)
    if task is None:
        raise ServiceError(f"o candidato '{task_key}' não existe no trabalho {job_id}")
    if task.capability != Cap.IMAGE_GENERATE or task.inputs:
        raise ServiceError(
            "só imagem gerada a partir de texto, sem nenhuma imagem de entrada, vira mestre"
        )
    attempt = task.last_good_attempt
    if attempt is None:
        raise ServiceError(f"o candidato {task_key} ainda não tem imagem pronta")
    evidence = attempt.evidence
    if evidence == Evidence.SIMULATED and not aceitar_simulado:
        raise ServiceError(
            "esse candidato é SIMULADO (um retângulo de teste, não um rosto). Ele só vira "
            "mestre de teste com pedido explícito (aceitar simulado), e a ficha inteira fica "
            "marcada como simulada."
        )
    if evidence not in (Evidence.GENERATIVE, Evidence.SIMULATED):
        raise ServiceError(
            "o rosto-mestre só aceita imagem gerada pela fábrica por um modelo de IA a partir de "
            f"texto (evidência 'generativo'); esta é '{evidence}'"
        )
    artifact_id = attempt.outputs.get("imagem")
    if not artifact_id:
        raise ServiceError(f"o candidato {task_key} não tem imagem")
    asset = CharacterAsset(
        character_id=character.id,
        role=ficha.MESTRE,
        artifact_id=artifact_id,
        meta=_meta_de(task, attempt, nota_semelhanca=None, estado="aprovada",
                      evidencia=evidence, origem="rostos"),  # fmt: skip
    )
    session.add(asset)
    session.flush()
    session.refresh(character)
    return asset


# ------------------------------------------------------------------ ficha


def criar_ficha(
    session: Session,
    character: Character,
    *,
    tamanho: str = "minima",
    provedor: str | None = None,
    conferente: str | None = None,
    semente: int | None = None,
    limiar: float | None = None,
    papeis: list[str] | None = None,
) -> Job:
    """Trabalho `ficha`: variações da mesma pessoa a partir do mestre, cada uma conferida.

    `papeis` (opcional) troca a lista do tamanho por papéis escolhidos (ex.: refazer só o perfil).
    """
    mestre = _mestre(character)
    if mestre is None:
        raise ServiceError(
            "a ficha só roda para personagem com rosto-mestre: gere os rostos e escolha um"
        )
    params: dict[str, Any] = {
        "personagem_id": character.id,
        "ficha": {ficha.MESTRE: mestre.artifact_id},
        "tamanho": tamanho,
        "aparencia": (character.bible or {}).get("aparencia", ""),
    }
    if semente is not None:
        params["semente"] = semente
    if limiar is not None:
        params["limiar"] = limiar
    mestre_simulado = (mestre.meta or {}).get("evidencia") == Evidence.SIMULATED
    if conferente is None and mestre_simulado:
        # Mestre de teste é um retângulo, não um rosto: o medidor de verdade não tem régua.
        # A conferência também fica simulada (e a ficha inteira, rotulada como tal).
        conferente = "simulado-semelhanca"
    elif conferente and "simulado" in conferente and not mestre_simulado:
        # Conferente de teste inventa a nota: com rosto de verdade ele mandaria refazer imagem
        # paga por um número falso e a ficha pareceria conferida sem ter sido.
        raise ServiceError(
            "o conferente de teste (simulado) só serve com rosto-mestre de teste. Com rosto de "
            "verdade, use o medidor local de semelhança (deixe o conferente em branco)."
        )
    if papeis:
        params["papeis"] = list(papeis)
    try:
        return engine.create_job(
            session,
            project_id=character.project_id,
            source_id=None,
            recipe_id="ficha",
            params=params,
            provider_overrides=_overrides(
                {Cap.IMAGE_EDIT_IDENTITY: provedor, Cap.FACE_SIMILARITY: conferente}
            ),
        )
    except (engine.EngineError, catalog.CatalogError, ValueError) as exc:
        raise ServiceError(str(exc)) from exc


def aprovar_ficha(session: Session, character: Character, job_id: str) -> list[CharacterAsset]:
    """"Aprovar ficha": grava as imagens do trabalho `ficha` com papel, nota e proveniência.

    Exige as duas declarações da bíblia (não é pessoa real; busca reversa feita). Antes
    disso nada entra na ficha do personagem.
    """
    errors = ficha.validar_biblia(character.bible or {}, para_aprovar=True)
    if errors:
        raise ServiceError("a ficha não pode ser aprovada ainda: " + "; ".join(errors))
    job = session.get(Job, job_id)
    if job is None or job.recipe != "ficha":
        raise ServiceError(f"o trabalho {job_id} não é uma ficha")
    if job.params.get("personagem_id") != character.id:
        raise ServiceError("essa ficha é de outra personagem")
    if job.status != Status.DONE:
        raise ServiceError(
            f"a ficha ainda não terminou (estado: {job.status}). Aprove, corrija ou refaça o "
            "que está parado e tente de novo."
        )
    mestre = _mestre(character)
    if mestre is None or job.params.get("ficha", {}).get(ficha.MESTRE) != mestre.artifact_id:
        raise ServiceError("essa ficha foi feita com outro rosto-mestre")
    mestre_evidence = (mestre.meta or {}).get("evidencia", Evidence.EXTERNAL)
    by_conferida = {t.confere: t for t in job.tasks if t.confere}
    created: list[CharacterAsset] = []
    for task in job.tasks:
        if task.capability != Cap.IMAGE_EDIT_IDENTITY:
            continue
        attempt = task.last_good_attempt
        if attempt is None or not attempt.outputs.get("imagem"):
            raise ServiceError(f"{task.key} não tem imagem pronta")
        role = task.params["papel"]
        verdict = attempt.veredito or {}
        accepted_anyway = False
        # Quem deu a nota também conta para o rótulo: nota de conferente simulado é inventada,
        # então a imagem fica "simulado" (nunca "aprovada por IA de verdade").
        conferencia = by_conferida.get(task.key)
        nota_simulada = conferencia is not None and any(
            a.evidence == Evidence.SIMULATED for a in conferencia.attempts
        )
        rotulos = {attempt.evidence, mestre_evidence}
        if nota_simulada:
            rotulos.add(Evidence.SIMULATED)
        if task.key not in by_conferida:
            state = "manual"  # sem rosto visível: revisada pelo fundador, sem nota
        elif verdict.get("aprovado"):
            state = "aprovada"
        elif verdict.get("medido") is False:
            state = "manual"  # o medidor não conseguiu medir; o fundador aprovou olhando
        else:
            state, accepted_anyway = "reprovada", True
        for old in [a for a in character.assets if a.role == role]:
            session.delete(old)
        asset = CharacterAsset(
            character_id=character.id,
            role=role,
            artifact_id=attempt.outputs["imagem"],
            meta=_meta_de(
                task,
                attempt,
                nota_semelhanca=verdict.get("nota"),
                limiar=verdict.get("limiar"),
                estado=state,
                aceita_pelo_fundador=accepted_anyway,
                # Vale o pior rótulo: ficha feita de mestre simulado é simulada.
                evidencia=engine._worst(rotulos),
                nota_simulada=nota_simulada,
                origem="ficha",
            ),
        )
        session.add(asset)
        created.append(asset)
    character.bible = {
        **(character.bible or {}),
        "ficha_aprovada": {"data": now().isoformat(), "trabalho": job.id},
    }
    session.flush()
    session.refresh(character)
    return created

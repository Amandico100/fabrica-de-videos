"""Casos de uso da ficha de personagem (SPEC-004), com sessão de banco.

Usados igualmente pela API e pela linha de comando:
bíblia → trabalho `rostos` → escolher o mestre → trabalho `ficha` → aprovar a ficha.
E, na hora de modelar um vídeo, a ficha resolvida por papel para a receita (que é pura).
"""

from __future__ import annotations

import os
import re
import shutil
import time
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from fabrica import artifacts, catalog, engine, ficha, services
from fabrica.db import (
    Artifact,
    Character,
    CharacterAsset,
    Evidence,
    Job,
    Source,
    Status,
    Task,
    new_id,
    now,
    session_scope,
)
from fabrica.providers.base import Cap

ServiceError = services.ServiceError


def get_character(session: Session, character_id: str) -> Character:
    character = session.get(Character, character_id)
    if character is None:
        raise ServiceError(f"personagem '{character_id}' não existe")
    return character


def _mestre(character: Character) -> CharacterAsset | None:
    return next((a for a in character.assets if a.role == ficha.MESTRE), None)


def ativa(asset: CharacterAsset) -> bool:
    """Imagem em uso. A substituída por uma versão nova da ficha fica guardada, fora de uso."""
    return not (asset.meta or {}).get("substituida_na_versao")


def imagens_ativas(character: Character) -> list[CharacterAsset]:
    return [a for a in character.assets if ativa(a)]


def versao_da_ficha(character: Character) -> int:
    """Número da ficha aprovada em uso (0 = nenhuma). Ficha aprovada antes das versões = 1."""
    bible = character.bible or {}
    if isinstance(bible.get("ficha_versao"), int):
        return bible["ficha_versao"]
    return 1 if bible.get("ficha_aprovada") else 0


def ficha_do_personagem(character: Character) -> dict[str, str]:
    """Imagens por papel {papel: id do artefato}. Personagem antigo: `frente` vale como mestre."""
    roles: dict[str, str] = {}
    for asset in imagens_ativas(character):
        if ficha.papel_valido(asset.role) and asset.role not in roles:
            roles[asset.role] = asset.artifact_id
    if ficha.MESTRE not in roles:
        front = next((a for a in character.assets if a.role == ficha.LEGADO_FRENTE), None)
        if front is not None:
            roles[ficha.MESTRE] = front.artifact_id
    return roles


FORA_DE_VERSAO = (
    "imagem enviada fora de uma versão da ficha: aprove uma versão nova para incluí-la"
)


def _versao_da_imagem(asset: CharacterAsset, tem_versoes: bool) -> int | None:
    """Em que versão da ficha a imagem entrou (None = fica fora de qualquer versão).

    Mestre (de `rostos`) e o `frente` antigo valem desde a v1. Sem `ficha_versao`: imagem
    de ficha aprovada antes das versões conta como v1; imagem enviada à mão conta como v1
    só se o personagem ainda não tem versões (depois disso não dá para saber quando entrou).
    """
    meta = asset.meta or {}
    if asset.role in (ficha.MESTRE, ficha.LEGADO_FRENTE):
        return 1
    if isinstance(meta.get("ficha_versao"), int):
        return meta["ficha_versao"]
    if meta.get("origem") == "ficha":
        return 1
    if meta.get("fora_de_versao") or tem_versoes:
        return None
    return 1


def ficha_da_versao(character: Character, n: int) -> tuple[dict[str, str], list[str]]:
    """Imagens por papel da versão `n` da ficha, mesmo que já substituídas: ({papel: id},
    avisos). Entra cada imagem com versão ≤ n cuja `substituida_na_versao` está vazia ou é
    maior que n. O rosto-mestre entra em todas. Versão inexistente ou futura = erro."""
    atual = versao_da_ficha(character)
    if not isinstance(n, int) or n < 1 or n > max(atual, 1):
        raise ServiceError(
            f"a ficha v{n} não existe para {character.name}: a versão atual é v{atual or 1}"
        )
    tem_versoes = bool((character.bible or {}).get("ficha_versoes"))
    roles: dict[str, str] = {}
    escolhida: dict[str, int] = {}
    avisos: list[str] = []
    for asset in character.assets:
        if not ficha.papel_valido(asset.role) and asset.role != ficha.LEGADO_FRENTE:
            continue
        versao = _versao_da_imagem(asset, tem_versoes)
        if versao is None:
            if FORA_DE_VERSAO not in avisos:
                avisos.append(FORA_DE_VERSAO)
            continue
        substituida = (asset.meta or {}).get("substituida_na_versao")
        if versao > n or (isinstance(substituida, int) and substituida <= n):
            continue
        # Duas imagens válidas no mesmo papel: vale a de versão mais nova.
        if asset.role not in roles or versao >= escolhida[asset.role]:
            roles[asset.role] = asset.artifact_id
            escolhida[asset.role] = versao
    if ficha.MESTRE not in roles and ficha.LEGADO_FRENTE in roles:
        roles[ficha.MESTRE] = roles[ficha.LEGADO_FRENTE]
    roles.pop(ficha.LEGADO_FRENTE, None)
    return roles, avisos


def params_do_personagem(character: Character, versao: int | None = None) -> dict[str, Any]:
    """O que todo trabalho que usa o personagem recebe: a ficha por papel, a versão da ficha
    em uso (fica gravada no trabalho) e a descrição dos dentes da bíblia (vazia = padrão).

    Com `versao` (padrão do projeto, SPEC-016), usa a ficha congelada daquela versão."""
    if versao is None:
        imagens, numero = ficha_do_personagem(character), versao_da_ficha(character)
    else:
        imagens, _ = ficha_da_versao(character, versao)
        numero = versao
    params: dict[str, Any] = {
        "ficha": imagens,
        "personagem_id": character.id,
        "ficha_versao": numero,
    }
    dentes = str((character.bible or {}).get("dentes") or "").strip()
    if dentes:
        params["dentes"] = dentes
    return params


def params_para_modelar(
    session: Session, character: Character, source: Source, versao: int | None = None
) -> dict[str, Any]:
    """Parâmetros da `modelar` para um personagem: a ficha por papel. Antes, mede o
    enquadramento das tomadas de fonte antiga (a receita só lê o que já está gravado)."""
    if character.project_id != source.project_id:
        raise ServiceError("o personagem é de outro projeto")
    params = params_do_personagem(character, versao)
    if ficha.MESTRE not in params["ficha"]:
        raise ServiceError("o personagem ainda não tem imagem de referência")
    services.ensure_framing(session, source)
    return params


def resumo_da_ficha(character: Character) -> dict[str, Any]:
    """Para o painel: versão, histórico, progresso da completa ("12 de 32") e quantas imagens
    foram conferidas por medidor × as que só o olho confere.

    "medidor" e "juiz_ia" contam só nota de verdade e APROVADA (time vermelho 3, V7). Nota de
    conferente simulado vai para "simulada"; imagem reprovada que o fundador aceitou mesmo
    assim vai para "reprovada_aceita".
    """
    ativos = imagens_ativas(character)
    papeis = {a.role for a in ativos}
    if ficha.MESTRE not in papeis and ficha.LEGADO_FRENTE in papeis:
        papeis.add(ficha.MESTRE)
    por_conferencia = {"medidor": 0, "juiz_ia": 0, "olho": 0, "simulada": 0,
                       "reprovada_aceita": 0}  # fmt: skip
    for asset in ativos:
        if asset.role in (ficha.MESTRE, ficha.LEGADO_FRENTE):
            continue
        meta = asset.meta or {}
        quem = meta.get("conferido_por") or (
            "medidor" if meta.get("nota_semelhanca") is not None else "olho"
        )
        if quem in ("medidor", "juiz_ia"):
            if meta.get("nota_simulada"):
                quem = "simulada"
            elif meta.get("estado") == "reprovada" or meta.get("aceita_pelo_fundador"):
                quem = "reprovada_aceita"
        por_conferencia[quem] = por_conferencia.get(quem, 0) + 1
    bible = character.bible or {}
    return {
        "versao": versao_da_ficha(character),
        "historico": list(bible.get("ficha_versoes") or []),
        "progresso": ficha.progresso(papeis),
        "conferencia": por_conferencia,
    }


# ------------------------------------------------------------------ bíblia


def salvar_biblia(session: Session, character: Character, bible: dict[str, Any]) -> Character:
    """Grava a bíblia (formato da SPEC-004). Recusa idade < 21 e título regulamentado.

    A versão da ficha (`ficha_aprovada`, `ficha_versao`, `ficha_versoes`) é da fábrica: o que
    vier do painel nessas chaves é ignorado e o valor gravado continua.
    """
    errors = ficha.validar_biblia(bible)
    if errors:
        raise ServiceError("bíblia recusada: " + "; ".join(errors))
    atual = character.bible or {}
    nova = {k: v for k, v in bible.items() if k not in ficha.CHAVES_DO_SERVIDOR}
    nova |= {k: atual[k] for k in ficha.CHAVES_DO_SERVIDOR if k in atual}
    character.bible = nova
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
    grupos: list[str] | None = None,
    limiar_angulo: float | None = None,
    juiz_olho: str | None = None,
    juiz: str | None = None,
    externa: dict[str, Any] | None = None,
    qualidade_imagem: str | None = None,
    teto_imagem_usd: float | None = None,
) -> Job:
    """Trabalho `ficha`: variações da mesma pessoa a partir do mestre, cada uma conferida.

    `qualidade_imagem` (rascunho, padrao, maximo; padrão maximo) e `teto_imagem_usd` valem
    para o gerador "laço de qualidade" (catálogo maximo-*): ver `fabrica/qualidade_imagem.py`.

    `externa` (só na completa): a ficha foi feita fora e as imagens chegam prontas
    (`importar_ficha_externa`); nada é gerado pelo motor.

    `tamanho`: minima, padrao ou completa. `grupos` (só na completa): gerar só alguns grupos.
    `papeis` (opcional) troca a lista do tamanho por papéis escolhidos (ex.: refazer só o perfil).
    `juiz_olho` = "ia" liga o juiz por IA (`juiz` = id do catálogo de judge.vision) nas imagens
    sem medidor local; por padrão desligado (o fundador confere no olho).
    Depois de uma ficha aprovada, o trabalho é o rascunho da versão seguinte: a aprovada
    continua em uso até esta ser aprovada.
    """
    mestre = _mestre(character)
    if mestre is None:
        raise ServiceError(
            "a ficha só roda para personagem com rosto-mestre: gere os rostos e escolha um"
        )
    bible = character.bible or {}
    params: dict[str, Any] = {
        "personagem_id": character.id,
        "ficha": {ficha.MESTRE: mestre.artifact_id},
        "tamanho": tamanho,
        "aparencia": bible.get("aparencia", ""),
        "ficha_versao_base": versao_da_ficha(character),
    }
    if externa is not None:
        if tamanho != "completa":
            raise ServiceError("a ficha feita fora existe só no nível completa")
        # Feita fora: cada imagem chega pronta pelo provedor "arquivo"; refazer sozinho não
        # muda o arquivo, então a conferência reprovada para logo na primeira (nada é gerado).
        params["externa"] = dict(externa)
        params["max_tentativas"] = 1
    if tamanho == "completa":
        params["biblia_pedido"] = {
            k: v for k, v in biblia_do_pedido(character).items() if k != "aparencia"
        }
        corpo = next(
            (a for a in imagens_ativas(character) if a.role == ficha.CORPO_MESTRE), None
        )
        if corpo is not None:
            params["corpo_mestre"] = corpo.artifact_id
    if grupos:
        params["grupos"] = list(grupos)
    if semente is not None:
        params["semente"] = semente
    if limiar is not None:
        params["limiar"] = limiar
    if limiar_angulo is not None:
        params["limiar_angulo"] = limiar_angulo
    if juiz_olho and juiz_olho != "nenhum":
        if juiz_olho != "ia":
            raise ServiceError("juiz das imagens sem medidor: use 'nenhum' ou 'ia'")
        if not juiz:
            raise ServiceError(
                "o juiz por IA das imagens sem medidor precisa de um modelo: escolha um de "
                "judge.vision (é pago, centavos por imagem) ou deixe o juiz desligado"
            )
        params["juiz_olho"] = juiz_olho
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
    if qualidade_imagem:
        params["qualidade_imagem"] = qualidade_imagem
    if teto_imagem_usd is not None:
        params["teto_imagem_usd"] = float(teto_imagem_usd)
    try:
        return engine.create_job(
            session,
            project_id=character.project_id,
            source_id=None,
            recipe_id="ficha",
            params=params,
            provider_overrides=_overrides(
                {Cap.IMAGE_EDIT_IDENTITY: provedor, Cap.FACE_SIMILARITY: conferente,
                 Cap.JUDGE: juiz}  # fmt: skip
            ),
        )
    except (engine.EngineError, catalog.CatalogError, ValueError) as exc:
        raise ServiceError(str(exc)) from exc


def _conferir_base_do_rascunho(job: Job, historico: list[dict[str, Any]], papeis: set[str]):
    """Rascunho feito sobre uma versão antiga não desfaz o que outra aprovação já trocou
    (time vermelho 3, V6). Versões seguintes do MESMO trabalho (refazer uma imagem e aprovar
    de novo) continuam valendo."""
    base = job.params.get("ficha_versao_base")
    if base is None:
        return  # trabalho antigo, de antes de existir a versão-base
    depois = [
        v for v in historico
        if int(v.get("versao") or 0) > int(base) and v.get("trabalho") != job.id
        and papeis & set(v.get("papeis") or [])
    ]  # fmt: skip
    if depois:
        ultima = max(int(v.get("versao") or 0) for v in depois)
        trocados = sorted(papeis & {p for v in depois for p in v.get("papeis") or []})
        raise ServiceError(
            f"esta ficha foi feita sobre a versão {base}, e a versão {ultima} (de outro "
            f"trabalho) já trocou {', '.join(trocados)}. Aprovar agora desfaria essa troca. "
            "Gere esses papéis de novo a partir da versão em uso."
        )


def _conferir_corpo_mestre(character: Character, job: Job) -> None:
    """A âncora de corpo do trabalho precisa ser um corpo-mestre DESTE personagem (V3)."""
    corpo = job.params.get("corpo_mestre")
    if not corpo:
        return
    proprios = {a.artifact_id for a in character.assets if a.role == ficha.CORPO_MESTRE}
    if str(corpo) not in proprios:
        raise ServiceError(
            "o corpo usado como âncora nesta ficha não é um corpo-mestre deste personagem. "
            "Gere a ficha de novo pela tela do personagem."
        )


def aprovar_ficha(session: Session, character: Character, job_id: str) -> list[CharacterAsset]:
    """"Aprovar ficha": grava as imagens do trabalho `ficha` com papel, nota e proveniência.

    Exige as duas declarações da bíblia (não é pessoa real; busca reversa feita). Antes
    disso nada entra na ficha do personagem.

    Cada aprovação cria a versão seguinte da ficha (1, 2, 3...), que fica congelada: as
    imagens de papéis refeitos não são apagadas, ficam guardadas como "substituída na versão
    N"; os papéis que este trabalho não tocou seguem iguais na versão nova.
    """
    errors = ficha.validar_biblia(character.bible or {}, para_aprovar=True)
    if errors:
        raise ServiceError("a ficha não pode ser aprovada ainda: " + "; ".join(errors))
    job = session.get(Job, job_id)
    if job is None or job.recipe != "ficha":
        raise ServiceError(f"o trabalho {job_id} não é uma ficha")
    if job.params.get("personagem_id") != character.id:
        raise ServiceError("essa ficha é de outra personagem")
    externa = bool(job.params.get("externa"))
    # Ficha feita fora: imagem reprovada pelo conferente não entra (fica parada no portão;
    # gerar de novo e importar outra vez). Só "aprovar a melhor mesmo assim" naquela etapa,
    # ação explícita sua, a traz de volta, marcada como reprovada e aceita por você.
    recusadas = _recusadas_na_importacao(job) if externa else set()
    if not _pronta_para_aprovar(job, recusadas):
        raise ServiceError(
            f"a ficha ainda não terminou (estado: {job.status}). Aprove, corrija ou refaça o "
            "que está parado e tente de novo."
        )
    mestre = _mestre(character)
    if mestre is None or job.params.get("ficha", {}).get(ficha.MESTRE) != mestre.artifact_id:
        raise ServiceError("essa ficha foi feita com outro rosto-mestre")
    mestre_evidence = (mestre.meta or {}).get("evidencia", Evidence.EXTERNAL)
    by_conferida = {t.confere: t for t in job.tasks if t.confere}
    geradas = [
        t for t in job.tasks
        if t.capability == Cap.IMAGE_EDIT_IDENTITY and t.key not in recusadas
    ]  # fmt: skip
    if not geradas:
        raise ServiceError(
            "nenhuma imagem desta importação passou na conferência: gere de novo as "
            "reprovadas, salve com o mesmo nome e importe outra vez"
        )
    for task in geradas:
        attempt = task.last_good_attempt
        if attempt is None or not attempt.outputs.get("imagem"):
            raise ServiceError(f"{task.key} não tem imagem pronta")
    usadas = {t.params["papel"]: t.last_good_attempt.id for t in geradas}  # type: ignore[union-attr]
    historico = list((character.bible or {}).get("ficha_versoes") or [])
    _conferir_base_do_rascunho(job, historico, set(usadas))
    _conferir_corpo_mestre(character, job)
    for anterior in historico:
        if anterior.get("trabalho") == job.id and anterior.get("tentativas") == usadas:
            raise ServiceError(
                f"este trabalho já foi aprovado como versão {anterior.get('versao')} da ficha e "
                "nada mudou desde então. Refaça uma imagem ou gere outro grupo para criar a "
                "versão seguinte."
            )
    versao = versao_da_ficha(character) + 1
    created: list[CharacterAsset] = []
    for task in geradas:
        attempt = task.last_good_attempt
        assert attempt is not None
        role = task.params["papel"]
        verdict = attempt.veredito or {}
        accepted_anyway = False
        tipo_conferencia = task.params.get("conferencia") or ficha.conferencia_de(role)
        # Quem deu a nota também conta para o rótulo: nota de conferente simulado é inventada,
        # então a imagem fica "simulado" (nunca "aprovada por IA de verdade").
        conferencia = by_conferida.get(task.key)
        nota_simulada = conferencia is not None and any(
            a.evidence == Evidence.SIMULATED for a in conferencia.attempts
        )
        rotulos = {attempt.evidence, mestre_evidence}
        if nota_simulada:
            rotulos.add(Evidence.SIMULATED)
        if conferencia is None:
            # Sem medidor local (nuca, costas, mãos, dentes, cenário): revisada pelo fundador.
            state, conferido_por = "manual", "olho"
        else:
            conferido_por = "juiz_ia" if conferencia.capability == Cap.JUDGE else "medidor"
            if verdict.get("aprovado"):
                state = "aprovada"
            elif verdict.get("medido") is False:
                # O medidor não conseguiu medir; o fundador aprovou olhando.
                state, conferido_por = "manual", "olho"
            else:
                state, accepted_anyway = "reprovada", True
        # A versão anterior não é apagada: fica guardada, fora de uso.
        for old in [a for a in character.assets if a.role == role and ativa(a)]:
            old.meta = {**(old.meta or {}), "substituida_na_versao": versao}
        asset = CharacterAsset(
            character_id=character.id,
            role=role,
            artifact_id=attempt.outputs["imagem"],
            meta=_meta_de(
                task,
                attempt,
                nota_semelhanca=verdict.get("nota") if conferido_por == "medidor" else None,
                nota_juiz=verdict.get("nota") if conferido_por == "juiz_ia" else None,
                limiar=verdict.get("limiar"),
                # Limiar de perfil/de cima/de baixo ainda não calibrado (💭).
                limiar_calibrado=tipo_conferencia != ficha.CONF_ANGULO,
                conferencia=tipo_conferencia,
                conferido_por=conferido_por,
                estado=state,
                aceita_pelo_fundador=accepted_anyway,
                # Vale o pior rótulo: ficha feita de mestre simulado é simulada.
                evidencia=engine._worst(rotulos),
                nota_simulada=nota_simulada,
                origem="ficha",
                ficha_versao=versao,
                grupo=task.params.get("grupo"),
                **({"feita_fora": True, "procedencia": PROCEDENCIA_EXTERNA} if externa else {}),
            ),
        )
        session.add(asset)
        created.append(asset)
    data = now().isoformat()
    historico.append({
        "versao": versao,
        "data": data,
        "trabalho": job.id,
        "papeis": sorted(usadas),
        "tentativas": usadas,
    })  # fmt: skip
    character.bible = {
        **(character.bible or {}),
        "ficha_aprovada": {"data": data, "trabalho": job.id, "versao": versao},
        "ficha_versao": versao,
        "ficha_versoes": historico,
    }
    session.flush()
    session.refresh(character)
    return created


def _recusadas_na_importacao(job: Job) -> set[str]:
    """Etapas de imagem (`.../gerar`) cuja conferência reprovou e ninguém aceitou mesmo assim."""
    recusadas: set[str] = set()
    for task in job.tasks:
        last = task.last_attempt if task.confere else None
        if last is None or task.status != Status.DONE or task.approved or not task.gate:
            continue
        veredito = last.veredito or {}
        if veredito.get("aprovado") is False and veredito.get("medido") is not False:
            recusadas.add(task.confere)
    return recusadas


def _pronta_para_aprovar(job: Job, recusadas: set[str]) -> bool:
    if job.status == Status.DONE:
        return True
    if not recusadas or job.status not in (Status.DONE, Status.WAITING):
        return False
    # Tudo concluído, e o que ainda espera você são só as conferências reprovadas.
    return all(t.status == Status.DONE for t in job.tasks) and all(
        t.confere in recusadas for t in engine.waiting_approval(job)
    )


# ------------------------------------------------------------------ ficha feita fora (ChatGPT)

PROCEDENCIA_EXTERNA = "feita fora (ChatGPT) e enviada por você"
FERRAMENTA_EXTERNA = "ChatGPT"
# Arquivos do próprio pacote (e lixo do sistema) que a importação ignora sem reclamar.
_IGNORAR_NA_PASTA = {
    "leia-me.md", "pedidos.md", ficha.ARQUIVO_MESTRE_EXTERNO, ficha.ARQUIVO_CORPO_EXTERNO,
    "desktop.ini", "thumbs.db", ".ds_store",
}  # fmt: skip
_ASSINATURAS = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")  # PNG, JPG (WEBP: RIFF....WEBP)
_CONFERENCIA_TEXTO = {
    ficha.CONF_ROSTO: "automática (semelhança do rosto com o rosto-mestre)",
    ficha.CONF_ANGULO: "automática (semelhança de ângulo; régua ainda não calibrada)",
    ficha.CONF_OLHO: "você confere no olho (não há medidor para esta pose)",
}


def biblia_do_pedido(character: Character) -> dict[str, Any]:
    """O pedaço da bíblia que entra nos pedidos da ficha completa (mesma fonte para o motor e
    para o pacote externo)."""
    bible = character.bible or {}
    escolhidos = {
        k: bible[k]
        for k in ("dentes", "roupa_assinatura", "cenario_padrao", "tracos_a_ignorar",
                  "guarda_roupa")
        if bible.get(k)
    }  # fmt: skip
    return escolhidos | {"aparencia": bible.get("aparencia", "")}


def _pasta_padrao(character: Character) -> Path:
    import unicodedata

    from fabrica.config import get_settings

    texto = unicodedata.normalize("NFKD", character.name or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower()
    nome = re.sub(r"[^a-z0-9]+", "-", texto).strip("-") or character.id
    return get_settings().data_dir / "fichas-externas" / nome


def _copiar_imagem(session: Session, artifact_id: str, destino: Path) -> None:
    from fabrica.media import ffmpeg

    artifact = session.get(Artifact, artifact_id)
    if artifact is None:
        raise ServiceError(f"a imagem {artifact_id} sumiu do depósito")
    origem = artifacts.local_path(artifact)
    if origem.suffix.lower() == ".png":
        shutil.copyfile(origem, destino)
    else:
        destino.unlink(missing_ok=True)
        ffmpeg.to_png(origem, destino)


def gerar_pacote_externo(
    session: Session,
    character: Character,
    *,
    grupos: list[str] | None = None,
    pasta: Path | None = None,
    todos: bool = False,
) -> dict[str, Any]:
    """Pacote para fazer a ficha completa fora (ChatGPT): LEIA-ME.md, PEDIDOS.md e o
    rosto-mestre como `00-rosto-mestre.png`. Sem rede, sem custo. Papéis já aprovados na ficha
    em uso ficam de fora, a não ser com `todos`."""
    mestre = _mestre(character)
    if mestre is None:
        raise ServiceError(
            "o pacote só sai para personagem com rosto-mestre: gere os rostos e escolha um"
        )
    try:
        papeis = ficha.papeis_do_nivel("completa", grupos)
    except ValueError as exc:
        raise ServiceError(str(exc)) from exc
    aprovados = set(ficha_do_personagem(character))
    pulados = [] if todos else [p for p in papeis if p in aprovados]
    pedidos, faltam = ficha.pedidos_externos(
        biblia_do_pedido(character), [p for p in papeis if p not in pulados]
    )
    destino = Path(pasta) if pasta else _pasta_padrao(character)
    destino.mkdir(parents=True, exist_ok=True)
    _copiar_imagem(session, mestre.artifact_id, destino / ficha.ARQUIVO_MESTRE_EXTERNO)
    corpo_no_pacote = any(p["papel"] == ficha.CORPO_MESTRE for p in pedidos)
    corpo_anexo = ficha.nome_externo(ficha.CORPO_MESTRE)
    if not corpo_no_pacote and any(p["ancora_corpo"] for p in pedidos):
        corpo = next((a for a in imagens_ativas(character) if a.role == ficha.CORPO_MESTRE), None)
        if corpo is not None:
            _copiar_imagem(session, corpo.artifact_id, destino / ficha.ARQUIVO_CORPO_EXTERNO)
            corpo_anexo = ficha.ARQUIVO_CORPO_EXTERNO
    mestre_simulado = (mestre.meta or {}).get("evidencia") == Evidence.SIMULATED
    (destino / "PEDIDOS.md").write_text(
        _pedidos_md(character.name, pedidos, corpo_anexo), encoding="utf-8", newline="\n"
    )
    (destino / "LEIA-ME.md").write_text(
        _leia_me(character, pedidos, faltam, pulados, corpo_anexo, mestre_simulado),
        encoding="utf-8", newline="\n",
    )  # fmt: skip
    return {
        "pasta": str(destino),
        "pedidos": pedidos,
        "faltam_na_biblia": faltam,
        "pulados": pulados,
        "mestre_simulado": mestre_simulado,
    }


def _anexos(pedido: dict[str, Any], corpo_anexo: str) -> str:
    anexos = f"`{ficha.ARQUIVO_MESTRE_EXTERNO}`"
    if pedido["ancora_corpo"]:
        anexos += f" e `{corpo_anexo}` (o corpo inteiro de frente)"
    if pedido["sem_pessoa"]:
        anexos += " (só para o clima: a pessoa NÃO aparece nesta imagem)"
    return anexos


def _pedidos_md(nome: str, pedidos: list[dict[str, Any]], corpo_anexo: str) -> str:
    linhas = [
        f"# Pedidos da ficha de {nome}",
        "",
        f"{len(pedidos)} pedido(s). Faça na ordem. Antes, leia o LEIA-ME.md.",
        "",
    ]
    for p in pedidos:
        linhas += [
            f"## {p['numero']:02d} · {p['rotulo']}",
            "",
            f"- Salvar como: `{p['arquivo']}`",
            f"- Anexar no ChatGPT: {_anexos(p, corpo_anexo)}",
            f"- Conferência na importação: {_CONFERENCIA_TEXTO[p['conferencia']]}",
            "",
            "```text",
            p["pedido"],
            "```",
            "",
        ]
    return "\n".join(linhas)


def _leia_me(
    character: Character,
    pedidos: list[dict[str, Any]],
    faltam: list[dict[str, str]],
    pulados: list[str],
    corpo_anexo: str,
    mestre_simulado: bool,
) -> str:
    corpo = [p["numero"] for p in pedidos if p["ancora_corpo"]]
    linhas = [
        f"# Ficha de {character.name}: como fazer no ChatGPT",
        "",
        "Esta pasta tem tudo para você criar as imagens da ficha no ChatGPT (no seu plano, sem "
        "custo extra) e depois trazer para a fábrica. A ficha é feita uma vez por projeto: vale "
        "caprichar.",
        "",
        "## O que tem aqui",
        "",
        f"- `{ficha.ARQUIVO_MESTRE_EXTERNO}`: o rosto-mestre. Ele é a régua: toda imagem parte "
        "dele.",
        f"- `PEDIDOS.md`: os {len(pedidos)} pedidos, numerados, na ordem certa.",
        "",
        "## Passo a passo (repita para cada pedido, na ordem)",
        "",
        "1. Abra uma conversa NOVA no ChatGPT (uma por pedido: assim uma imagem não contamina a "
        "outra).",
        f"2. Anexe o arquivo `{ficha.ARQUIVO_MESTRE_EXTERNO}` desta pasta.",
    ]
    if corpo:
        linhas.append(
            f"   - Nos pedidos {corpo[0]:02d} a {corpo[-1]:02d} (corpo), anexe também "
            f"`{corpo_anexo}`: a imagem de corpo inteiro de frente"
            + (" que você já salvou nesta pasta" if corpo_anexo != ficha.ARQUIVO_CORPO_EXTERNO
               else " já aprovada")
            + ". Assim o corpo não muda de uma pose para outra."
        )  # fmt: skip
    linhas += [
        "3. Copie o texto do pedido (o bloco em inglês, inteiro, sem mudar nada) e cole na "
        "conversa.",
        "4. Se a imagem não ficou boa (outra pessoa, mão estranha, dentes esquisitos), peça de "
        "novo na mesma conversa até ficar bom.",
        "5. Baixe a imagem e salve NESTA pasta com o NOME EXATO indicado no pedido (ex.: "
        "`03-perfil_esq.png`). O número e o nome dizem à fábrica qual pose é qual.",
        "",
        "## Depois de salvar as imagens",
        "",
        "Peça ao Claude para importar, ou rode:",
        "",
        f"    fabrica personagem importar {character.id} \"<esta pasta>\"",
        "",
        "A fábrica confere cada imagem com rosto contra o rosto-mestre, de graça, nesta máquina. "
        "Imagem reprovada não entra: gere de novo, salve com o mesmo nome e importe outra vez. "
        "Mãos, nuca, costas, dentes e cenário não têm medidor: você confere no olho. No fim, "
        "aprove a ficha como sempre (com as declarações da bíblia). As imagens ficam marcadas "
        f"como \"{PROCEDENCIA_EXTERNA}\" (evidência externa), nunca como geradas pela fábrica.",
        "",
        "Pode importar aos poucos: o que já foi aprovado não precisa ser refeito.",
    ]
    if pulados:
        linhas += ["", "## Já aprovadas (fora deste pacote)", "",
                   ", ".join(ficha.nome_externo(p) for p in pulados)]  # fmt: skip
    if faltam:
        linhas += ["", "## Fora deste pacote porque falta texto na bíblia", ""]
        linhas += [f"- {f['rotulo']}: {f['motivo']}" for f in faltam]
    if mestre_simulado:
        linhas += ["", "ATENÇÃO: o rosto-mestre desta personagem é SIMULADO (de teste). Não "
                   "use este pacote para a ficha de verdade."]  # fmt: skip
    return "\n".join(linhas) + "\n"


def _nome_visivel(nome: str) -> str:
    """Nome de arquivo para mostrar: sem caractere de controle, com tamanho limitado."""
    return "".join(c if c.isprintable() else "?" for c in nome)[:120]


def _e_imagem(cabeca: bytes) -> bool:
    return cabeca.startswith(_ASSINATURAS) or (cabeca[:4] == b"RIFF" and cabeca[8:12] == b"WEBP")


def ler_pasta_externa(pasta: Path, preparo: Path) -> dict[str, Any]:
    """Lê a pasta (só o primeiro nível, sem seguir atalho nem link), casa cada arquivo com a
    pose pelo nome e confere que é imagem de verdade: a assinatura do arquivo e a leitura
    completa (regravada como PNG em `preparo`). Não para no primeiro erro.

    Devolve {"casados": {papel: {"nome", "png"}}, "recusados": [{"arquivo", "motivo"}]}.
    """
    from fabrica.media import ffmpeg

    pasta = Path(pasta)
    if pasta.is_symlink() or not pasta.is_dir():
        raise ServiceError(f"a pasta {pasta} não existe (ou é um atalho): confira o caminho")
    limite = ficha.EXTERNA_MAX_MB * 1024 * 1024
    candidatos: dict[str, list[tuple[str, os.DirEntry[str]]]] = {}
    recusados: list[dict[str, str]] = []
    with os.scandir(pasta) as itens:
        entradas = sorted(itens, key=lambda e: e.name)
    for entrada in entradas:
        nome = _nome_visivel(entrada.name)
        if entrada.name.lower() in _IGNORAR_NA_PASTA:
            continue
        if entrada.is_symlink() or entrada.is_junction():
            recusados.append({"arquivo": nome, "motivo": "é um atalho/link: não sigo atalhos. "
                              "Copie a imagem de verdade para a pasta"})  # fmt: skip
            continue
        if entrada.is_dir(follow_symlinks=False):
            recusados.append({"arquivo": nome, "motivo": "é uma pasta: ponha as imagens direto "
                              "na pasta do pacote"})  # fmt: skip
            continue
        papel = ficha.papel_do_nome(entrada.name)
        if papel is None or not entrada.is_file(follow_symlinks=False):
            recusados.append({"arquivo": nome, "motivo": ficha.dica_do_nome(entrada.name)})
            continue
        candidatos.setdefault(papel, []).append((nome, entrada))
    casados: dict[str, dict[str, Any]] = {}
    preparo.mkdir(parents=True, exist_ok=True)
    for papel, lista in candidatos.items():
        if len(lista) > 1:
            for nome, _ in lista:
                recusados.append({"arquivo": nome, "motivo": "dois arquivos para a mesma pose: "
                                  "deixe só um"})  # fmt: skip
            continue
        nome, entrada = lista[0]
        tamanho = entrada.stat(follow_symlinks=False).st_size
        if tamanho > limite:
            recusados.append({"arquivo": nome, "motivo": f"maior que {ficha.EXTERNA_MAX_MB} MB: "
                              "baixe a imagem de novo ou salve em PNG/JPG menor"})  # fmt: skip
            continue
        with open(entrada.path, "rb") as arquivo:
            cabeca = arquivo.read(16)
        limpo = preparo / f"{ficha.chave(papel)}.png"
        motivo = "não é uma imagem de verdade (use PNG, JPG ou WEBP): baixe de novo do ChatGPT"
        if not _e_imagem(cabeca):
            recusados.append({"arquivo": nome, "motivo": motivo})
            continue
        try:
            ffmpeg.to_png(Path(entrada.path), limpo)
        except Exception:  # noqa: BLE001 - arquivo corrompido ou disfarçado
            limpo.unlink(missing_ok=True)
            recusados.append({"arquivo": nome, "motivo": motivo})
            continue
        casados[papel] = {"nome": nome, "png": limpo}
    return {"casados": casados, "recusados": recusados}


def _entregar_arquivo(job_id: str, task_key: str, png: Path, nome: str) -> None:
    """Grava a imagem feita fora como a tentativa da etapa `.../gerar`, pelo mesmo caminho de
    guarda do motor (`engine._store_result`): tentativa com provedor `arquivo`, tempo, custo
    zero com a base escrita, evidência `externo` e procedência registrada. A conferência roda
    depois, pelo motor, como em qualquer ficha."""
    from fabrica.db import Attempt
    from fabrica.providers.base import RunContext, RunResult

    inicio = time.monotonic()
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert job is not None
        task = next(t for t in job.tasks if t.key == task_key)
        attempt = Attempt(task_id=task.id, number=len(task.attempts) + 1,
                          job_version=job.version, provider="arquivo",
                          model="arquivo externo")  # fmt: skip
        session.add(attempt)
        task.status = Status.RUNNING
        session.flush()
        prepared = engine._Prepared(
            attempt_id=attempt.id,
            task_key=task.key,
            provider=None,
            provider_id="arquivo",
            ctx=RunContext(capability=task.capability, params=dict(task.params), inputs={},
                           workdir=png.parent),  # fmt: skip
            input_ids=set(),
            metered=False,
            project_id=job.project_id,
        )
        task_id = task.id
    result = RunResult(
        outputs={"imagem": png},
        evidence=Evidence.EXTERNAL,
        model="arquivo externo",
        cost_usd=0.0,
        cost_basis={
            "origem": nome, "declarado": PROCEDENCIA_EXTERNA, "ferramenta": FERRAMENTA_EXTERNA,
            "tipo": "gratis", "motivo": "feita fora no plano do ChatGPT; a fábrica não pagou nada",
        },  # fmt: skip
    )
    engine._store_result(job_id, task_id, prepared, result, time.monotonic() - inicio)


def importar_ficha_externa(
    character_id: str,
    pasta: Path,
    *,
    conferente: str | None = None,
    todos: bool = False,
) -> dict[str, Any]:
    """Importa a ficha feita fora: casa os arquivos pelo nome, cria o trabalho `ficha` (nível
    completa, só com as poses presentes), grava cada imagem como tentativa `externo` de custo
    zero e roda a conferência pelo motor (YuNet+SFace local por padrão). A aprovação continua
    sendo `aprovar_ficha`. Poses já aprovadas na ficha em uso ficam de fora (a não ser `todos`).
    """
    from fabrica.config import get_settings

    preparo = get_settings().work_dir / "importar" / new_id("imp")
    try:
        lido = ler_pasta_externa(Path(pasta), preparo)
        casados, recusados = lido["casados"], lido["recusados"]
        ordem = [p.papel for p in ficha.POSES_COMPLETA]
        with session_scope() as session:
            character = get_character(session, character_id)
            aprovados = set(ficha_do_personagem(character))
            pulados = [] if todos else [p for p in ordem if p in casados and p in aprovados]
            entram = [p for p in ordem if p in casados and p not in pulados]
            faltam = [p for p in ordem if p not in casados and p not in aprovados]
            if not entram:
                partes = [f"{r['arquivo']}: {r['motivo']}" for r in recusados]
                if pulados:
                    partes.append("já aprovadas (use --todos para trocar): "
                                  + ", ".join(ficha.nome_externo(p) for p in pulados))  # fmt: skip
                raise ServiceError(
                    "nenhuma imagem da pasta pôde entrar"
                    + (": " + "; ".join(partes) if partes else ": a pasta não tem imagens do "
                       "pacote (nomes como 03-perfil_esq.png)")
                )  # fmt: skip
            job = criar_ficha(
                session, character, tamanho="completa", conferente=conferente, papeis=entram,
                externa={"ferramenta": FERRAMENTA_EXTERNA, "pasta": str(Path(pasta)),
                         "arquivos": {p: casados[p]["nome"] for p in entram}},
            )  # fmt: skip
            job_id = job.id
            tarefas = {t.params["papel"]: t.key for t in job.tasks
                       if t.capability == Cap.IMAGE_EDIT_IDENTITY}  # fmt: skip
        for papel in entram:
            _entregar_arquivo(job_id, tarefas[papel], casados[papel]["png"], casados[papel]["nome"])
        engine.run_job(job_id)
        with session_scope() as session:
            resumo = resultado_da_importacao(session.get(Job, job_id))
    finally:
        shutil.rmtree(preparo, ignore_errors=True)
    return resumo | {"recusados": recusados, "pulados": pulados, "faltam": faltam,
                     "pasta": str(Path(pasta))}  # fmt: skip


def resultado_da_importacao(job: Job) -> dict[str, Any]:
    """Por pose: aprovada, reprovada (não entra, com a nota e o que fazer), conferir no olho
    ou conferência que não rodou."""
    conferencias = {t.confere: t for t in job.tasks if t.confere}
    imagens: list[dict[str, Any]] = []
    for task in job.tasks:
        if task.capability != Cap.IMAGE_EDIT_IDENTITY:
            continue
        papel = task.params["papel"]
        item: dict[str, Any] = {
            "papel": papel,
            "rotulo": ficha.POSES[papel].rotulo,
            "arquivo": ficha.nome_externo(papel),
            "tarefa": task.key,
            "nota": None,
            "orientacao": "",
        }
        conf = conferencias.get(task.key)
        last = conf.last_attempt if conf is not None else None
        if conf is None:
            item["situacao"] = "conferir no olho"
            item["orientacao"] = "sem medidor para esta pose: olhe e aprove (ou não)"
        elif last is None or last.status != Status.DONE:
            item["situacao"] = "conferência não rodou"
            erro = (last.error if last is not None else "").splitlines()
            item["orientacao"] = (erro[0] if erro else "") or "tente importar de novo"
        else:
            veredito = last.veredito or {}
            item["nota"] = veredito.get("nota")
            if veredito.get("aprovado"):
                item["situacao"] = "aprovada"
            elif veredito.get("medido") is False:
                item["situacao"] = "conferir no olho"
                item["orientacao"] = (veredito.get("motivo") or "o medidor não conseguiu medir "
                                      "o rosto") + ": olhe e aprove (ou não)"  # fmt: skip
            else:
                item["situacao"] = "reprovada"
                nota = item["nota"]
                limiar = veredito.get("limiar")
                medida = (f"nota {nota:.2f}" if isinstance(nota, int | float) else "sem nota") + (
                    f", abaixo do mínimo {limiar:.2f}" if isinstance(limiar, int | float) else "")
                item["orientacao"] = (
                    f"não entra na ficha ({medida}): gere de novo e salve com o mesmo nome "
                    f"({item['arquivo']}), depois importe outra vez"
                )
        imagens.append(item)
    return {"trabalho": job.id, "estado": job.status, "imagens": imagens}

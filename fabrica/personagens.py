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
) -> Job:
    """Trabalho `ficha`: variações da mesma pessoa a partir do mestre, cada uma conferida.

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
    if tamanho == "completa":
        params["biblia_pedido"] = {
            k: bible[k]
            for k in ("dentes", "roupa_assinatura", "cenario_padrao", "tracos_a_ignorar",
                      "guarda_roupa")
            if bible.get(k)
        }  # fmt: skip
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
    geradas = [t for t in job.tasks if t.capability == Cap.IMAGE_EDIT_IDENTITY]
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

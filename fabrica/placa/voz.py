# ruff: noqa: E501  (mensagens ao fundador ficam numa linha só)
"""Voz do personagem pela biblioteca: a amostra fixa guardada na ficha.

A bíblia do personagem já tem o campo `voz.amostra` (SPEC-004 v2, `ficha.VOZ_CAMPOS`). Aqui ele
guarda o id do artefato de áudio. Essa amostra serve a duas coisas:
- é a voz-alvo da troca de voz da `modelar` na placa (Seed-VC 44 kHz), quando o trabalho não traz
  outra (`voz_alvo_artifact`);
- é a referência fixa que a narração pela voz aberta (VoxCPM2) CLONA sempre, para a voz ser a
  mesma em todo vídeo.

Duas formas de ter a amostra:
1. o dono envia uma gravação (`guardar_amostra`): antes de guardar, a fábrica mede de graça a
   banda e a duração (`fabrica.media.limpeza_voz`). Gravação abafada (de telefone) ou curta vira
   AVISO na resposta, na ficha e em todo trabalho que a usar; não bloqueia.
2. a fábrica cria a voz pela descrição (receita `voz-personagem`, `criar_trabalho`): 3 a 5
   tomadas numa sessão de placa, a mais limpa vira a amostra e as outras ficam em
   `voz.finalistas` para o dono ouvir e trocar (`escolher_finalista`). Quando o trabalho termina,
   `colher` grava o resultado na ficha (a rota GET da voz colhe sozinha).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from fabrica import artifacts, procedencia
from fabrica.db import Artifact, Character, Evidence, Job, Status
from fabrica.media import limpeza_voz
from fabrica.services import ServiceError

DURACAO_MIN_S, DURACAO_MAX_S = 3.0, 120.0
EXTENSOES = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac"}
RECEITA = "voz-personagem"
PROVEDOR_PADRAO = "runpod-placa-voxcpm2-desenho"
TAREFA = "voz/desenhar"


def _voz(character: Character) -> dict[str, Any]:
    voz = (character.bible or {}).get("voz")
    return dict(voz) if isinstance(voz, dict) else {}


def _gravar_voz(character: Character, voz: dict[str, Any]) -> None:
    bible = dict(character.bible or {})
    bible["voz"] = voz
    character.bible = bible


def amostra_do_personagem(session: Session | None, personagem_id: str | None) -> str | None:
    """Id do artefato da amostra de voz do personagem (None se não houver)."""
    if session is None or not personagem_id:
        return None
    character = session.get(Character, personagem_id)
    if character is None:
        return None
    amostra = str(_voz(character).get("amostra") or "").strip()
    if amostra and session.get(Artifact, amostra) is not None:
        return amostra
    return None


def referencia_para_narrar(session: Session | None, personagem_id: str | None) -> dict[str, Any] | None:
    """O que a narração pela voz aberta precisa para clonar a voz fixa do personagem:
    {"artifact", "referencia_texto"} (texto vazio = clonagem só pela referência). None se não há."""
    amostra = amostra_do_personagem(session, personagem_id)
    if amostra is None or session is None:
        return None
    voz = _voz(session.get(Character, personagem_id))  # type: ignore[arg-type]
    return {"artifact": amostra, "referencia_texto": str(voz.get("referencia_texto") or "")}


def aviso_da_amostra(session: Session | None, personagem_id: str | None) -> str | None:
    """O aviso de qualidade (abafada, curta) guardado com a amostra, para mostrar na estimativa."""
    if session is None or not personagem_id:
        return None
    character = session.get(Character, personagem_id)
    if character is None:
        return None
    return (_voz(character).get("qualidade_amostra") or {}).get("aviso")


def _resumo(conf: dict[str, Any]) -> dict[str, Any]:
    m = conf.get("medidas") or {}
    return {"abafada": conf.get("abafada", False), "curta": conf.get("curta", False), "aviso": conf.get("aviso"),
            **{k: m.get(k) for k in ("duracao_s", "banda_995_hz", "energia_acima_4k_pct", "cpps_db", "cpps_metodo") if k in m},
            **({} if m.get("medido", True) else {"motivo": m.get("motivo")})}  # fmt: skip


def conferir_arquivo(caminho: Path) -> dict[str, Any]:
    """Conferência grátis de um arquivo de voz (para `--voz-alvo` e para a estimativa)."""
    return _resumo(limpeza_voz.conferir_alvo(caminho))


def guardar_amostra(session: Session, character: Character, caminho: Path, *,
                    de: str = "painel") -> dict[str, Any]:  # fmt: skip
    """Confere o áudio (duração de 3 s a 2 min), mede a qualidade de graça (abafada? curta?),
    guarda no depósito com a procedência do projeto e grava o id em `bible.voz.amostra`.
    Devolve {"amostra", "duracao_s", "aviso", "qualidade"}."""
    from fabrica.media import audio

    if caminho.suffix.lower() not in EXTENSOES:
        raise ServiceError(f"a amostra de voz precisa ser áudio ({', '.join(sorted(EXTENSOES))})")
    try:
        duracao = audio.duracao(caminho)
    except Exception as exc:  # noqa: BLE001
        raise ServiceError("não consegui ler o áudio enviado; mande um .wav ou .mp3") from exc
    if not DURACAO_MIN_S <= duracao <= DURACAO_MAX_S:
        raise ServiceError(
            f"a amostra tem {duracao:.0f} s: mande de {DURACAO_MIN_S:.0f} s a "
            f"{DURACAO_MAX_S / 60:.0f} min de fala limpa (o ideal é 10 a 30 s, sem música)"
        )
    qualidade = conferir_arquivo(caminho)
    artefato = artifacts.put_file(session, caminho)
    procedencia.registrar_envio(session, artefato, character.project_id, de=de)
    voz = _voz(character)
    anterior = str(voz.get("amostra") or "")
    if anterior and anterior != artefato.id:
        _guardar_como_finalista(voz, anterior, "anterior", voz)
    voz["amostra"] = artefato.id
    voz["origem"] = "enviada"
    voz["qualidade_amostra"] = qualidade
    voz.pop("referencia_texto", None)  # a transcrição da gravação enviada não é conhecida
    voz.pop("evidencia", None)
    _gravar_voz(character, voz)
    session.flush()
    return {"amostra": artefato.id, "duracao_s": round(duracao, 2), "aviso": qualidade.get("aviso"),
            "qualidade": qualidade}  # fmt: skip


def _guardar_como_finalista(voz: dict[str, Any], amostra: str, nome: str, origem: dict[str, Any]) -> None:
    finalistas = [f for f in voz.get("finalistas") or [] if f.get("amostra") != amostra]
    finalistas.append({"amostra": amostra, "nome": nome, "origem": origem.get("origem") or "enviada",
                       "referencia_texto": origem.get("referencia_texto") or "",
                       "qualidade": origem.get("qualidade_amostra") or {}})  # fmt: skip
    voz["finalistas"] = finalistas


# ---------------------------------------------------------------- criar a voz pela descrição


def garantir_receita() -> None:
    """Registra a receita `voz-personagem` (uma etapa, sem vídeo de origem) se ainda não está."""
    from fabrica import recipes
    from fabrica.providers.base import Cap

    try:
        recipes.get_recipe(RECEITA)
        return
    except KeyError:
        pass

    def plano(job: Job, _source: Any, _shots: list[Any]) -> list[Any]:
        p = job.params or {}
        params = {k: p[k] for k in ("descricao", "tomadas", "texto_referencia", "teto_placa_usd", "semente",
                                    "prazo_max_min", "idioma") if p.get(k) not in (None, "")}  # fmt: skip
        return [recipes.TaskSpec(key=TAREFA, capability=Cap.VOICE_DESIGN, params=params)]

    recipes.register(recipes.Recipe(
        id=RECEITA, title="Voz do personagem",
        description="Cria a voz do personagem pela descrição: algumas tomadas de uma fala de referência numa placa alugada; a mais limpa (medida de graça) vira a voz fixa e as outras ficam para você ouvir e trocar.",
        plan=plano, precisa_de_fonte=False,
        params_help={"descricao": "como é a voz (idade, timbre, sotaque, gravação limpa)",
                     "tomadas": "quantas tomadas de referência (1 a 5; padrão 3)",
                     "teto_placa_usd": "teto da sessão de placa em US$ (padrão: 1,5 × o previsto + 0,10)",
                     "personagem_id": "a ficha que recebe a voz"},
        provedores_padrao=lambda _p: {Cap.VOICE_DESIGN: PROVEDOR_PADRAO},
    ))  # fmt: skip


RECEITA_NARRAR = "narrar-personagem"
PROVEDOR_NARRAR = "runpod-placa-voxcpm2"
TAREFA_NARRAR = "voz/narrar"


def garantir_receita_narrar() -> None:
    """Registra a receita `narrar-personagem`: um ou vários textos falados com a voz fixa do
    personagem (clonada da amostra), numa sessão de placa só."""
    from fabrica import recipes
    from fabrica.providers.base import Cap

    try:
        recipes.get_recipe(RECEITA_NARRAR)
        return
    except KeyError:
        pass

    def plano(job: Job, _source: Any, _shots: list[Any]) -> list[Any]:
        p = job.params or {}
        params = {k: p[k] for k in ("textos", "voz_referencia_texto", "teto_placa_usd", "idioma", "semente",
                                    "prazo_max_min") if p.get(k) not in (None, "")}  # fmt: skip
        return [recipes.TaskSpec(key=TAREFA_NARRAR, capability=Cap.SPEECH, params=params,
                                 inputs={"voz_referencia": {"artifact": p["voz_referencia_artifact"]}})]  # fmt: skip

    recipes.register(recipes.Recipe(
        id=RECEITA_NARRAR, title="Narração com a voz do personagem",
        description="Fala um ou vários textos com a voz fixa do personagem (a voz aberta na placa alugada clona a amostra da ficha), todos numa sessão só.",
        plan=plano, precisa_de_fonte=False,
        params_help={"textos": "lista de textos (cada um vira audio_N e transcricao_N)",
                     "teto_placa_usd": "teto da sessão de placa em US$", "personagem_id": "de quem é a voz"},
        provedores_padrao=lambda _p: {Cap.SPEECH: PROVEDOR_NARRAR},
    ))  # fmt: skip


def estimar_narracao(textos: list[str], *, teto_placa_usd: float | None = None,
                     provedor: str | None = None) -> dict[str, Any]:  # fmt: skip
    from fabrica import catalog
    from fabrica.config import get_settings
    from fabrica.placa import narracao
    from fabrica.providers.base import Cap

    textos = [" ".join(t.split()) for t in textos if t.strip()]
    if not textos:
        raise ServiceError("escreva pelo menos um texto para a narração")
    entrada = catalog.choose(Cap.SPEECH, provedor or PROVEDOR_NARRAR)
    preco = (entrada.raw.get("custo") or {}).get("usd_por_hora_referencia")
    fixa = narracao.Voz(referencia=Path("amostra"))  # só o modo conta na estimativa
    falas = [narracao.Fala(f"fala_{k}", t, fixa) for k, t in enumerate(textos, start=1)]
    return narracao.estimar_falas(falas, usd_por_hora=preco, usd_brl=get_settings().usd_brl, teto_usd=teto_placa_usd)


def criar_narracao(session: Session, character: Character, *, textos: list[str], teto_placa_usd: float | None = None,
                   provedor: str | None = None, idioma: str = "pt") -> Job:  # fmt: skip
    """Cria o trabalho `narrar-personagem` (não roda). Precisa da amostra fixa na ficha."""
    from fabrica import engine
    from fabrica.providers.base import Cap

    estimar_narracao(textos, teto_placa_usd=teto_placa_usd, provedor=provedor)
    ref = referencia_para_narrar(session, character.id)
    if ref is None:
        raise ServiceError("o personagem ainda não tem voz: crie uma com `fabrica placa voz-criar` ou envie uma amostra (`fabrica placa voz`)")
    garantir_receita_narrar()
    params: dict[str, Any] = {"textos": [" ".join(t.split()) for t in textos if t.strip()], "personagem_id": character.id,
                              "voz_referencia_artifact": ref["artifact"], "idioma": idioma}  # fmt: skip
    if ref["referencia_texto"]:
        params["voz_referencia_texto"] = ref["referencia_texto"]
    if teto_placa_usd:
        params["teto_placa_usd"] = float(teto_placa_usd)
    return engine.create_job(session, project_id=character.project_id, source_id=None, recipe_id=RECEITA_NARRAR,
                             params=params, provider_overrides={Cap.SPEECH: provedor or PROVEDOR_NARRAR})  # fmt: skip


def estimar_criacao(descricao: str, *, tomadas: int | None = None, teto_placa_usd: float | None = None,
                    provedor: str | None = None) -> dict[str, Any]:  # fmt: skip
    """Custo previsto de criar a voz, ANTES de ligar a placa."""
    from fabrica import catalog
    from fabrica.config import get_settings
    from fabrica.placa import narracao
    from fabrica.providers.base import Cap

    try:
        falas = narracao.falas_do_desenho(descricao, tomadas=int(tomadas or narracao.TOMADAS_PADRAO))
    except ValueError as exc:
        raise ServiceError(str(exc)) from None
    entrada = catalog.choose(Cap.VOICE_DESIGN, provedor or PROVEDOR_PADRAO)
    preco = (entrada.raw.get("custo") or {}).get("usd_por_hora_referencia")
    est = narracao.estimar_falas(falas, usd_por_hora=preco, usd_brl=get_settings().usd_brl, teto_usd=teto_placa_usd)
    est["o_que_e"] = (f"{len(falas)} tomadas da fala de referência (~{narracao.segundos_previstos(narracao.TEXTO_REFERENCIA):.0f} s cada) "
                      "numa sessão; a mais limpa vira a voz fixa do personagem. Custo de UMA vez por personagem.")  # fmt: skip
    est["simulado"] = entrada.state == "bancada"
    est["para_que_serve"] = ("a voz desenhada serve de TIMBRE-ALVO limpo para a troca de voz; a naturalidade vem da "
                             "gravação de origem (a voz falando direto do texto foi reprovada no seu teste cego de 11/12)")  # fmt: skip
    return est


def criar_trabalho(session: Session, character: Character, *, descricao: str, tomadas: int | None = None,
                   teto_placa_usd: float | None = None, provedor: str | None = None) -> Job:  # fmt: skip
    """Cria o trabalho `voz-personagem` (não roda: quem chama manda rodar) e marca na ficha."""
    from fabrica import engine
    from fabrica.providers.base import Cap

    estimar_criacao(descricao, tomadas=tomadas, teto_placa_usd=teto_placa_usd, provedor=provedor)  # confere o pedido
    garantir_receita()
    params: dict[str, Any] = {"descricao": " ".join(descricao.split()), "personagem_id": character.id}
    if tomadas:
        params["tomadas"] = int(tomadas)
    if teto_placa_usd:
        params["teto_placa_usd"] = float(teto_placa_usd)
    job = engine.create_job(session, project_id=character.project_id, source_id=None, recipe_id=RECEITA,
                            params=params, provider_overrides={Cap.VOICE_DESIGN: provedor or PROVEDOR_PADRAO})  # fmt: skip
    voz = _voz(character)
    voz["criacao"] = {"trabalho": job.id, "descricao": params["descricao"], "colhida": False}
    _gravar_voz(character, voz)
    session.flush()
    return job


def colher(session: Session, character: Character) -> dict[str, Any] | None:
    """Trabalho de criação terminado e ainda não colhido: a mais limpa vira a amostra e as
    outras viram finalistas. Devolve o estado da criação (None se não há criação)."""
    voz = _voz(character)
    criacao = dict(voz.get("criacao") or {})
    if not criacao:
        return None
    if criacao.get("colhida"):
        return criacao
    job = session.get(Job, criacao.get("trabalho"))
    if job is None:
        criacao |= {"estado": "falhou", "erro": "o trabalho de criação da voz sumiu"}
    elif job.status == Status.FAILED or job.status == Status.PARADO:
        tarefa = next((t for t in job.tasks if t.key == TAREFA), None)
        ultimo = tarefa.attempts[-1].error if tarefa is not None and tarefa.attempts else ""
        criacao |= {"estado": "falhou" if job.status == Status.FAILED else "parado",
                    "erro": job.error or ultimo or "a criação da voz não terminou"}  # fmt: skip
    elif job.status != Status.DONE:
        criacao["estado"] = "rodando"
    else:
        tarefa = next(t for t in job.tasks if t.key == TAREFA)
        tentativa = tarefa.last_good_attempt
        assert tentativa is not None
        saidas = tentativa.outputs
        dados = json.loads(artifacts.local_path(session.get(Artifact, saidas["medidas"])).read_text(encoding="utf-8"))
        melhor_id = saidas.get(dados["melhor"]) or saidas["melhor"]
        simulado = tentativa.evidence == Evidence.SIMULATED
        anterior = str(voz.get("amostra") or "")
        if anterior and anterior not in saidas.values():
            _guardar_como_finalista(voz, anterior, "anterior", voz)
        finalistas = [f for f in voz.get("finalistas") or [] if f.get("amostra") not in saidas.values()]
        for nome in sorted(k for k in saidas if k.startswith("tomada_")):
            med = (dados.get("medidas") or {}).get(nome) or {}
            finalistas.append({"amostra": saidas[nome], "nome": nome, "origem": "criada pela fábrica",
                               "referencia_texto": dados.get("referencia_texto") or "",
                               "qualidade": _resumo(limpeza_voz.conferir_alvo(Path("."), medidas=med)),
                               "escolhida_pela_fabrica": saidas[nome] == melhor_id})  # fmt: skip
        voz["finalistas"] = finalistas
        escolhida = next(f for f in finalistas if f["amostra"] == melhor_id)
        voz |= {"amostra": melhor_id, "origem": "criada pela fábrica (VoxCPM2)", "descricao": dados.get("descricao") or criacao.get("descricao"),
                "referencia_texto": escolhida["referencia_texto"], "qualidade_amostra": escolhida["qualidade"],
                "evidencia": tentativa.evidence}  # fmt: skip
        criacao |= {"estado": "pronta", "colhida": True, "custo_usd": tentativa.cost_usd, "evidencia": tentativa.evidence,
                    "escolha": dados.get("escolha"),
                    **({"aviso": "SIMULADO: a voz é um tom de teste (nenhuma IA rodou); não use em vídeo de verdade"} if simulado else {})}  # fmt: skip
    voz["criacao"] = criacao
    _gravar_voz(character, voz)
    session.flush()
    return criacao


def escolher_finalista(session: Session, character: Character, amostra: str) -> dict[str, Any]:
    """Troca a voz fixa por uma das finalistas (o dono ouviu e preferiu outra)."""
    voz = _voz(character)
    finalistas = list(voz.get("finalistas") or [])
    escolhida = next((f for f in finalistas if f.get("amostra") == amostra), None)
    if escolhida is None:
        raise ServiceError("essa voz não está entre as finalistas deste personagem: escolha uma da lista")
    atual = str(voz.get("amostra") or "")
    if atual and atual != amostra and not any(f.get("amostra") == atual for f in finalistas):
        _guardar_como_finalista(voz, atual, "anterior", voz)
    voz |= {"amostra": amostra, "origem": escolhida.get("origem") or "enviada",
            "referencia_texto": escolhida.get("referencia_texto") or "", "qualidade_amostra": escolhida.get("qualidade") or {}}  # fmt: skip
    _gravar_voz(character, voz)
    session.flush()
    return estado(session, character)


def estado(session: Session, character: Character) -> dict[str, Any]:
    """Tudo o que o painel mostra da voz: amostra atual, aviso, finalistas e a criação."""
    criacao = colher(session, character)
    voz = _voz(character)
    amostra = amostra_do_personagem(session, character.id)
    r: dict[str, Any] = {"tem_amostra": bool(amostra), "amostra": amostra}
    if amostra:
        artefato = session.get(Artifact, amostra)
        qualidade = voz.get("qualidade_amostra") or {}
        r |= {"arquivo": artifacts.local_path(artefato).name if artefato else None,
              "origem": voz.get("origem") or "enviada", "descricao": voz.get("descricao"),
              "tem_transcricao_da_referencia": bool(voz.get("referencia_texto")),
              "qualidade": qualidade, "aviso": qualidade.get("aviso"),
              "evidencia": voz.get("evidencia")}  # fmt: skip
    else:
        r["o_que_fazer"] = (f"envie 10 a 30 s de fala limpa em POST /api/personagens/{character.id}/voz (campo audio) "
                            f"ou crie a voz pela descrição em POST /api/personagens/{character.id}/voz/criar")  # fmt: skip
    r["finalistas"] = [f | {"atual": f.get("amostra") == amostra} for f in voz.get("finalistas") or []]
    if criacao:
        r["criacao"] = criacao
    r["como_funciona"] = COMO_FUNCIONA
    return r


# ---------------------------------------------------------------- narração a partir de uma gravação

RECEITA_GRAVACAO = "voz-da-gravacao"
PROVEDOR_CONVERTER = "runpod-placa-seedvc-fala"
PROVEDOR_ENCADEADO = "texto-e-troca-de-voz"
COMO_FUNCIONA = (
    "A voz do personagem (enviada ou desenhada pela fábrica) serve de TIMBRE-ALVO; a naturalidade "
    "(ritmo, emoção, respiração) vem da gravação de origem: grave a fala no celular e a fábrica "
    "troca só o timbre (Seed-VC 44 kHz, o caminho aprovado no seu teste cego de 11/12)."
)


def garantir_receita_gravacao() -> None:
    """Registra a receita `voz-da-gravacao`: gravação humana → transcrição local (tempos medidos)
    → troca de voz para o timbre do personagem. Com `voz_texto_por` + `texto`, o encadeado: uma
    voz de texto fala e a troca de voz passa para o timbre do personagem (candidato, não provado)."""
    from fabrica import recipes
    from fabrica.providers.base import Cap

    try:
        recipes.get_recipe(RECEITA_GRAVACAO)
        return
    except KeyError:
        pass

    def plano(job: Job, _source: Any, _shots: list[Any]) -> list[Any]:
        p = job.params or {}
        comuns = {k: p[k] for k in ("teto_placa_usd", "prazo_max_min", "idioma") if p.get(k) not in (None, "")}
        alvo = {"artifact": p["voz_alvo_artifact"]}
        if p.get("gravacao_artifact"):
            grav = {"artifact": p["gravacao_artifact"]}
            para_whisper = {"artifact": p.get("gravacao_video_artifact") or p["gravacao_artifact"]}
            return [
                recipes.TaskSpec(key="voz/transcrever", capability=Cap.TRANSCRIBE, inputs={"video": para_whisper},
                                 params={k: p[k] for k in ("idioma", "modelo_whisper") if p.get(k)}),
                recipes.TaskSpec(key="voz/converter", capability=Cap.VOICE_CONVERT, params=comuns,
                                 inputs={"gravacao": grav, "voz_alvo": alvo,
                                         "transcricao": recipes.ref("voz/transcrever", "transcricao")},
                                 depends_on=["voz/transcrever"]),
            ]  # fmt: skip
        return [
            recipes.TaskSpec(key="voz/falar", capability=Cap.SPEECH,
                             params={k: p[k] for k in ("texto", "voz", "idioma", "estilo") if p.get(k)}),
            recipes.TaskSpec(key="voz/converter", capability=Cap.VOICE_CONVERT, params=comuns,
                             inputs={"gravacao": recipes.ref("voz/falar", "audio"), "voz_alvo": alvo,
                                     "transcricao": recipes.ref("voz/falar", "transcricao")},
                             depends_on=["voz/falar"]),
        ]  # fmt: skip

    recipes.register(recipes.Recipe(
        id=RECEITA_GRAVACAO, title="Narração da gravação na voz do personagem",
        description="Você grava a fala no celular; a fábrica confere a gravação de graça, transcreve nesta máquina e troca só o timbre pela voz do personagem numa placa alugada (Seed-VC 44 kHz). Ritmo e emoção ficam os seus.",
        plan=plano, precisa_de_fonte=False,
        params_help={"gravacao_artifact": "a gravação (id do artefato)", "personagem_id": "de quem é a voz",
                     "teto_placa_usd": "teto da sessão de placa em US$",
                     "voz_texto_por": "encadeado (candidato): quem fala o texto antes da troca de voz",
                     "texto": "encadeado: o que a voz de texto fala"},
        provedores_padrao=lambda _p: {Cap.VOICE_CONVERT: PROVEDOR_CONVERTER},
    ))  # fmt: skip


def _alvo_do_personagem(session: Session, character: Character) -> Artifact:
    amostra = amostra_do_personagem(session, character.id)
    if amostra is None:
        raise ServiceError("o personagem ainda não tem voz-alvo: envie uma amostra limpa (`fabrica placa voz`) ou crie pela descrição (`fabrica placa voz-criar`)")
    return session.get(Artifact, amostra)  # type: ignore[return-value]


def estimar_gravacao(session: Session, character: Character, gravacao: Path, *, teto_placa_usd: float | None = None,
                     provedor: str | None = None) -> dict[str, Any]:  # fmt: skip
    """Conferência grátis da gravação e da voz-alvo + custo previsto, ANTES de gastar."""
    from fabrica import catalog
    from fabrica.config import get_settings
    from fabrica.placa import fala_para_fala as fpf
    from fabrica.providers.base import Cap

    alvo = artifacts.local_path(_alvo_do_personagem(session, character))
    entrada = catalog.choose(Cap.VOICE_CONVERT, provedor or PROVEDOR_CONVERTER)
    preco = (entrada.raw.get("custo") or {}).get("usd_por_hora_referencia")
    est = fpf.estimar_conversoes([fpf.Conversao("fala", gravacao, alvo)], usd_por_hora=preco,
                                 usd_brl=get_settings().usd_brl, teto_usd=teto_placa_usd)  # fmt: skip
    grav = limpeza_voz.conferir_gravacao(gravacao)
    avisos = [f"gravação: {grav['aviso']}"] if grav["aviso"] else []
    aviso_alvo = (_voz(character).get("qualidade_amostra") or {}).get("aviso")
    if aviso_alvo:
        avisos.append(f"voz do personagem: {aviso_alvo}")
    return {"estimativa": est, "gravacao": _resumo(grav) | {"ruidosa": grav["ruidosa"], "fala_menos_fundo_db": grav["medidas"].get("fala_menos_fundo_db")},
            "avisos": avisos, "como_funciona": COMO_FUNCIONA, "simulado": entrada.state == "bancada"}  # fmt: skip


def criar_da_gravacao(session: Session, character: Character, gravacao: Path, *, teto_placa_usd: float | None = None,
                      provedor: str | None = None, idioma: str = "pt", de: str = "painel") -> Job:  # fmt: skip
    """Guarda a gravação (procedência do projeto) e cria o trabalho `voz-da-gravacao` (não roda)."""
    from fabrica import engine
    from fabrica.providers.base import Cap

    if gravacao.suffix.lower() not in EXTENSOES:
        raise ServiceError(f"a gravação precisa ser áudio ({', '.join(sorted(EXTENSOES))})")
    alvo = _alvo_do_personagem(session, character)
    artefato = artifacts.put_file(session, gravacao)
    procedencia.registrar_envio(session, artefato, character.project_id, de=de)
    # O transcritor do motor (whisper-local) lê vídeo: a mesma gravação vai junto com uma imagem
    # preta parada (montagem local, sem IA; o som é o da gravação, sem reencodar o tempo).
    import tempfile

    from fabrica.media import ffmpeg

    with tempfile.TemporaryDirectory() as tmp:
        video = Path(tmp) / "gravacao_para_transcrever.mkv"
        ffmpeg._ffmpeg("-f", "lavfi", "-i", "color=c=black:s=64x64:r=2", "-i", str(gravacao), "-map", "0:v", "-map", "1:a",
                       "-shortest", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "pcm_s16le", "-ac", "1", str(video))  # fmt: skip
        companheiro = artifacts.put_file(session, video)
    procedencia.registrar_envio(session, companheiro, character.project_id, de=de)
    garantir_receita_gravacao()
    params: dict[str, Any] = {"gravacao_artifact": artefato.id, "gravacao_video_artifact": companheiro.id,
                              "voz_alvo_artifact": alvo.id,
                              "personagem_id": character.id, "idioma": idioma}  # fmt: skip
    if teto_placa_usd:
        params["teto_placa_usd"] = float(teto_placa_usd)
    return engine.create_job(session, project_id=character.project_id, source_id=None, recipe_id=RECEITA_GRAVACAO,
                             params=params, provider_overrides={Cap.VOICE_CONVERT: provedor or PROVEDOR_CONVERTER})  # fmt: skip


def criar_encadeado(session: Session, character: Character, *, texto: str, voz_texto_por: str,
                    teto_placa_usd: float | None = None, provedor: str | None = None, idioma: str = "pt") -> Job:  # fmt: skip
    """Encadeado (CANDIDATO, não provado no ouvido): voz de texto → troca de voz para o timbre."""
    from fabrica import engine
    from fabrica.providers.base import Cap

    if not texto.strip():
        raise ServiceError("escreva o texto que a voz de texto vai falar")
    alvo = _alvo_do_personagem(session, character)
    garantir_receita_gravacao()
    params: dict[str, Any] = {"texto": " ".join(texto.split()), "voz_alvo_artifact": alvo.id,
                              "personagem_id": character.id, "idioma": idioma, "voz_texto_por": voz_texto_por}  # fmt: skip
    if teto_placa_usd:
        params["teto_placa_usd"] = float(teto_placa_usd)
    return engine.create_job(session, project_id=character.project_id, source_id=None, recipe_id=RECEITA_GRAVACAO,
                             params=params, provider_overrides={Cap.SPEECH: voz_texto_por,
                                                                Cap.VOICE_CONVERT: provedor or PROVEDOR_ENCADEADO})  # fmt: skip

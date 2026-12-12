# ruff: noqa: E501  (textos ao fundador ficam numa linha só)
"""Fala nova e apresentador de IA criado do zero (InfiniteTalk na placa, `fabrica/placa/fala.py`).

Regra do dono (11/12/2026, depois de ver a prova P4): voz criada do texto soou sintética. Por isso,
em todo lugar onde entra fala, a 1ª opção é uma GRAVAÇÃO de uma pessoa (o dono lendo o roteiro), que
o motor passa para a voz do personagem (`audio.voice_convert`, quando o personagem tem amostra de
voz). A voz criada do texto (`audio.speech`) continua como 2ª opção, rotulada "mais sintética".

Receita `apresentador_ia` (formato "Apresentador de IA criado do zero (UGC)"):
- sem gravação: o trabalho escreve o roteiro (copy da oferta) e PARA no portão de leitura, para o
  dono ler em voz alta e gravar; depois ele cria o apresentador com a gravação;
- com gravação: imagem do apresentador (do personagem ou gerada, portão) → [voz do personagem]
  → InfiniteTalk imagem→vídeo na placa (trechos emendados acima de 20 s) → montagem 9:16 →
  legenda e som.
- `fonte_fala = voz_criada`: roteiro (portão) → voz criada do texto → o resto igual.

Também dá à `modelar` (recipes.py) as etapas da fala nova: `fala_nova_pedida` e `specs_da_fala_nova`.
"""

from __future__ import annotations

from typing import Any

from fabrica import recipes
from fabrica.db import Job, Shot, Source
from fabrica.placa import custo
from fabrica.providers.base import Cap
from fabrica.recipes import Campo, Recipe, TaskSpec, ref, register

FONTES_FALA = ("gravacao", "voz_criada")
CHAVE_VIDEO = "placa/apresentador"
TAMANHO_9X16 = {"width": 1080, "height": 1920, "fps": 30}
PROMPT_APRESENTADOR = (
    "Vertical 9:16 photo of {quem}{roupa}{cenario}, a UGC creator talking to a smartphone camera: "
    "medium close-up from the chest up, facing the camera and looking into the lens, relaxed natural "
    "expression, mouth gently closed, both shoulders visible, hands low or out of frame{produto}, soft "
    "natural light on the face, sharp focus on the face, photorealistic smartphone photo, no text, "
    "no logos, no watermark."
)


# ------------------------------------------------------------------ peças comuns (fala)


def _gravacao(params: dict[str, Any], *nomes: str) -> str:
    for nome in nomes:
        valor = str(params.get(nome) or "").strip()
        if valor:
            return valor
    return ""


def fala_nova_pedida(params: dict[str, Any]) -> str | None:
    """Na `modelar`: "gravacao" (arquivo gravado por uma pessoa, 1ª opção), "texto" (voz criada do
    texto, 2ª opção) ou None (sem fala nova)."""
    gravacao = _gravacao(params, "audio_novo_artifact", "audio_novo")
    texto = str(params.get("fala_nova") or "").strip()
    if gravacao and texto:
        raise ValueError(
            "mande a fala nova de um jeito só: a sua gravação (mais natural) OU o texto para a voz "
            "criada (mais sintética)"
        )
    return "gravacao" if gravacao else ("texto" if texto else None)


def _sessao(job: Job) -> Any:
    from sqlalchemy.orm import object_session

    return object_session(job)


def voz_do_personagem(job: Job) -> dict[str, str]:
    """Voz criada do texto: a voz da bíblia do personagem (voz_id), se o pedido não trouxer outra."""
    params = job.params
    if params.get("voz") or not params.get("personagem_id"):
        return {}
    session = _sessao(job)
    if session is None:
        return {}
    from fabrica.db import Character

    character = session.get(Character, params["personagem_id"])
    voz = (character.bible or {}).get("voz") if character is not None else None
    voz_id = str((voz or {}).get("voz_id") or "").strip() if isinstance(voz, dict) else ""
    return {"voz": voz_id} if voz_id else {}


def amostra_de_voz(job: Job) -> str:
    """A amostra da voz do personagem (pedido > ficha da biblioteca); vazio se não houver."""
    amostra = str(job.params.get("voz_alvo_artifact") or "").strip()
    if amostra:
        return amostra
    from fabrica.placa import voz as placa_voz

    return placa_voz.amostra_do_personagem(_sessao(job), job.params.get("personagem_id")) or ""


def _specs_da_fala(
    job: Job, prefixo: str, *, gravacao: str, voz_alvo: str, texto: str = "",
    roteiro: dict[str, str] | None = None, depois_de: list[str] | None = None,
) -> tuple[list[TaskSpec], dict[str, str], dict[str, str] | None]:
    """(etapas, áudio, transcrição) da fala. Gravação: vira a voz do personagem quando há amostra
    (senão entra como foi gravada). Texto (ou o roteiro): voz criada (`audio.speech`)."""
    params = job.params
    idioma = str(params.get("idioma_voz") or params.get("idioma") or "pt-BR")
    deps = list(depois_de or [])
    if gravacao:
        if voz_alvo and params.get("converter_voz", True):
            chave = f"{prefixo}/converter"
            # Contrato do provedor da troca de voz (runpod_placa_voz.py): entradas `gravacao` e
            # `voz_alvo`, saída `audio`. A legenda transcreve o vídeo final (a duração não muda).
            spec = TaskSpec(key=chave, capability=Cap.VOICE_CONVERT,
                            inputs={"gravacao": {"artifact": gravacao}, "voz_alvo": {"artifact": voz_alvo}},
                            params={"idioma": idioma}, depends_on=deps)  # fmt: skip
            return [spec], ref(chave, "audio"), None
        return [], {"artifact": gravacao}, None  # a voz de quem gravou (a legenda transcreve)
    chave = f"{prefixo}/voz"
    voz_params: dict[str, Any] = {"idioma": idioma} | recipes._pick(params, "voz", "estabilidade")
    voz_params |= voz_do_personagem(job) | recipes._estilo_voz(params)
    inputs: dict[str, Any] = {}
    if texto:
        voz_params["texto"] = texto
    elif roteiro is not None:
        inputs["transcricao"] = roteiro
        deps.append(roteiro["task"])
    spec = TaskSpec(key=chave, capability=Cap.SPEECH, inputs=inputs, params=voz_params,
                    depends_on=list(dict.fromkeys(deps)))  # fmt: skip
    return [spec], ref(chave, "audio"), ref(chave, "transcricao")


def specs_da_fala_nova(job: Job, voz_alvo: str) -> tuple[list[TaskSpec], dict[str, str], dict[str, str] | None]:
    """Etapas da fala nova da `modelar` (antes da placa): gravação → voz do personagem, ou texto
    → voz criada. O dublar em si acontece NA MESMA sessão de placa da animação."""
    params = job.params
    gravacao = _gravacao(params, "audio_novo_artifact", "audio_novo")
    return _specs_da_fala(job, "fala", gravacao=gravacao, voz_alvo=voz_alvo,
                          texto=str(params.get("fala_nova") or "").strip())  # fmt: skip


def texto_da_cena(params: dict[str, Any]) -> str:
    from fabrica.placa.fala import texto_da_fala

    return texto_da_fala(params)


# ------------------------------------------------------------------ apresentador_ia


def _roteiro(job: Job) -> tuple[list[TaskSpec], dict[str, str] | None, int]:
    """Copy da oferta (portão de leitura) quando não veio o texto do dono."""
    from fabrica import copy_loja, receitas_loja

    params = job.params
    oferta_params = receitas_loja.params_da_oferta(params.get("oferta") or {})
    oferta_params |= {k: params[k] for k in receitas_loja._CAMPOS_OFERTA if params.get(k) not in (None, "")}
    if not oferta_params.get("produto"):
        return [], None, 1
    oferta_params["formato"] = "produto_narrado"
    oferta_params.setdefault("chamada_final", receitas_loja.CHAMADA_PADRAO)
    try:
        copy_loja.oferta_dos_params(oferta_params)
        copy_loja.duracao_alvo(oferta_params)
    except copy_loja.NotCharged as exc:
        raise ValueError(str(exc)) from None
    variacao = recipes._inteiro(params, "variacao", 1, 1, copy_loja.VARIACOES)
    spec = TaskSpec(key="roteiro/copy", capability=Cap.COPY, params=oferta_params,
                    gate=bool(params.get("aprovar_copy", True)), gate_tipo="texto")  # fmt: skip
    return [spec], ref("roteiro/copy", f"fala{variacao}"), variacao


def _imagem(job: Job) -> tuple[list[TaskSpec], dict[str, str]]:
    params = job.params
    pronta = str(params.get("imagem_artifact") or "").strip()
    if pronta:
        return [], {"artifact": pronta}
    personagem = recipes._imagens_do_personagem(params)
    quem = str(params.get("descricao_personagem") or "").strip()
    if not personagem and not quem:
        raise ValueError(
            "diga quem é o apresentador: escolha um personagem do projeto, mande a imagem pronta "
            "(imagem_artifact) ou descreva a pessoa (descricao_personagem)"
        )
    oferta = params.get("oferta") or {}
    produto = str(params.get("produto") or oferta.get("nome") or "").strip()
    roupa = str(params.get("roupa") or "").strip()
    cenario = str(params.get("cenario") or "").strip()
    prompt = PROMPT_APRESENTADOR.format(
        quem=quem or "the person shown in the reference image",
        roupa=f", wearing {roupa}" if roupa else "",
        cenario=f", in {cenario}" if cenario else ", at home in a bright, tidy room",
        produto=f", holding {produto} near the chest so it is clearly visible" if produto else "",
    )
    inputs: dict[str, Any] = {}
    if personagem:
        inputs["personagem"] = list(personagem)
    grupos = params.get("referencias_por_papel") or {}
    for papel in ("roupa", "cenario", "produto", "objeto"):
        if grupos.get(papel):
            inputs[papel] = [{"artifact": str(a)} for a in grupos[papel]]
    fotos = [m["artifact"] for m in oferta.get("material") or [] if m.get("artifact") and m.get("tipo") != "video"]
    if fotos and "produto" not in inputs:
        inputs["produto"] = [{"artifact": str(fotos[0])}]
    chave = "apresentador/imagem"
    spec = TaskSpec(
        key=chave, capability=Cap.IMAGE_GENERATE, inputs=inputs,
        params={"prompt": prompt, "semente": int(params.get("semente") or 5000)}
        | recipes._pick(params, "qualidade_imagem", "estilo_visual"),
        gate=bool(params.get("aprovar_imagens", True)),
    )  # fmt: skip
    return [spec], ref(chave, "imagem")


def _plan_apresentador(job: Job, source: Source | None, shots: list[Shot]) -> list[TaskSpec]:
    params = job.params
    nivel = custo.nivel_fala(params.get("qualidade"))
    gravacao = _gravacao(params, "gravacao_artifact", "audio_artifact")
    fonte = "gravacao" if gravacao else str(params.get("fonte_fala") or "gravacao")
    if fonte not in FONTES_FALA:
        raise ValueError("de onde vem a fala: 'gravacao' (a sua gravação, mais natural) ou "
                         "'voz_criada' (voz criada do texto, mais sintética)")  # fmt: skip
    texto = str(params.get("texto") or "").strip()
    specs: list[TaskSpec] = []
    roteiro = None
    if not gravacao and not texto:
        specs, roteiro, _ = _roteiro(job)
        if roteiro is None:
            raise ValueError(
                "diga o que o apresentador fala: mande a sua gravação lendo o roteiro (mais natural), "
                "escreva o roteiro (texto) ou escolha uma oferta/produto para a fábrica escrever a copy"
            )
    if fonte == "gravacao" and not gravacao:
        if roteiro is None:
            raise ValueError(
                "você já tem o texto: grave você mesmo lendo em voz alta (celular perto da boca, "
                "lugar quieto) e mande a gravação (gravacao_artifact). Se preferir a voz criada do "
                "texto (mais sintética), escolha fonte_fala = voz_criada"
            )
        # Só o roteiro: o trabalho para no portão com o texto para o dono ler em voz alta e gravar.
        return specs
    img_specs, imagem = _imagem(job)
    specs += img_specs
    # A fala paga (voz criada) só roda depois de o dono aprovar a imagem (como na `criar`).
    depois = [s.key for s in img_specs if s.gate]
    fala_specs, audio, transcricao = _specs_da_fala(
        job, "fala", gravacao=gravacao, voz_alvo=amostra_de_voz(job) if gravacao else "",
        texto=texto, roteiro=roteiro, depois_de=depois,
    )  # fmt: skip
    specs += fala_specs
    placa_params: dict[str, Any] = {
        "qualidade": nivel.id, "texto_cena": texto_da_cena(params),
        "semente": int(params.get("semente_placa") or custo.FALA_SEMENTE),
        "fps_saida": TAMANHO_9X16["fps"], "largura_saida": TAMANHO_9X16["width"],
        "altura_saida": TAMANHO_9X16["height"],
        **recipes._pick(params, "teto_placa_usd", "prazo_max_min", "espera_placa_min", "duracao_alvo_s"),
    }  # fmt: skip
    deps = [s.key for s in img_specs + fala_specs]
    specs.append(TaskSpec(key=CHAVE_VIDEO, capability=Cap.TALKING_HEAD,
                          inputs={"imagem": imagem, "audio": audio}, params=placa_params,
                          depends_on=list(dict.fromkeys(deps))))  # fmt: skip
    specs.append(TaskSpec(key="final/montar", capability=Cap.CONCAT, inputs={"partes": [ref(CHAVE_VIDEO)]},
                          params=dict(TAMANHO_9X16), depends_on=[CHAVE_VIDEO]))  # fmt: skip
    acabamento = {"som": nivel.id != "rascunho"} | params | {"cameras": False}
    finishing, _ = recipes._finishing_specs(acabamento, "final/montar", default_on=True,
                                            transcricao=transcricao)  # fmt: skip
    return specs + finishing


_PESSOA, _FALA, _OFERTA, _PLACA = "Apresentador", "Fala", "Oferta e roteiro", "Placa alugada"
_CAMPOS_APRESENTADOR = (
    Campo("personagem_id", "Personagem", "personagem", grupo=_PESSOA,
          ajuda="O rosto do apresentador (ficha do projeto). Vazio: descreva a pessoa abaixo."),
    Campo("descricao_personagem", "Quem é (sem personagem)", "texto", grupo=_PESSOA,
          ajuda="Em inglês rende melhor. Ex.: a 30-year-old Brazilian woman with curly hair."),
    Campo("roupa", "Roupa (opcional)", "texto", grupo=_PESSOA),
    Campo("cenario", "Cenário (opcional)", "texto", grupo=_PESSOA,
          ajuda="Ex.: a bright kitchen. Vazio: uma sala clara e arrumada."),
    Campo("referencias", "Fotos de roupa, cenário ou produto", "referencias", grupo=_PESSOA),
    Campo("aprovar_imagens", "Quero aprovar a imagem antes da placa", "sim_nao", padrao=True,
          grupo=_PESSOA),
    Campo("fonte_fala", "De onde vem a fala", "opcao", padrao="gravacao", opcoes=FONTES_FALA,
          grupo=_FALA, rotulos=("Gravação sua lendo o roteiro (mais natural; vira a voz do personagem)",
                                "Voz criada do texto (mais sintética)"),
          ajuda="Sem a gravação, o trabalho escreve o roteiro e para para você ler em voz alta e "
          "gravar; depois crie o apresentador com a gravação."),
    Campo("gravacao_artifact", "Sua gravação (arquivo de áudio)", "audio", grupo=_FALA,
          ajuda="Celular perto da boca, lugar quieto, sem música. Se o personagem tem amostra de "
          "voz, a fala vira a voz dele."),
    Campo("texto", "Roteiro (o que ele fala)", "texto_longo", grupo=_OFERTA,
          ajuda="Seu texto. Vazio: a fábrica escreve a copy da oferta e você aprova antes."),
    Campo("oferta_id", "Oferta", "oferta", grupo=_OFERTA),
    Campo("produto", "Produto (sem oferta)", "texto", grupo=_OFERTA),
    Campo("beneficios", "Benefícios (um por linha)", "texto_longo", grupo=_OFERTA),
    Campo("provedor_voz", "Quem fala (só com voz criada)", "provedor", capacidade=Cap.SPEECH,
          grupo=_FALA),
    Campo("voz", "Voz (só com voz criada)", "texto", grupo=_FALA),
    Campo("qualidade", "Qualidade", "opcao", padrao="padrao", opcoes=tuple(custo.NIVEIS_FALA),
          grupo=_PLACA, rotulos=tuple(f"{n.nome}: {n.descricao}" for n in custo.NIVEIS_FALA.values())),
    Campo("provedor_placa", "Quem faz o vídeo", "provedor", capacidade=Cap.TALKING_HEAD,
          obrigatorio=True, grupo=_PLACA,
          ajuda="InfiniteTalk na placa alugada (em teste: o dono ainda não aprovou o resultado)."),
    Campo("teto_placa_usd", "Teto da placa (US$)", "numero", grupo=_PLACA,
          ajuda="Vazio: 1,5 × o previsto + US$ 0,10. A placa é apagada antes de passar dele."),
    Campo("legendas", "Legendas", "sim_nao", padrao=True, grupo="Acabamento"),
    recipes._C_LEGENDA_ESTILO,
    Campo("som", "Acabamento de som", "sim_nao", padrao=True, grupo="Acabamento"),
)  # fmt: skip


def _provedores_do_apresentador(params: dict[str, Any]) -> dict[str, str]:
    """A imagem sai pelo laço de qualidade quando não há campeão. O vídeo NUNCA tem padrão: o
    InfiniteTalk ainda não foi aprovado pelo dono (11/12/2026)."""
    from fabrica import catalog

    try:
        catalog.choose(Cap.IMAGE_GENERATE)
        return {}
    except catalog.CatalogError:
        pass
    ids = {e.id for e in catalog.load() if e.capability == Cap.IMAGE_GENERATE}
    return {Cap.IMAGE_GENERATE: "maximo-imagem"} if "maximo-imagem" in ids else {}


register(Recipe(
    id="apresentador_ia",
    title="Apresentador de IA criado do zero (UGC)",
    description=(
        "Uma pessoa criada pela IA fala para a câmera, em vídeo vertical, com legenda e som. A "
        "fala vem da SUA gravação lendo o roteiro (mais natural; vira a voz do personagem) ou, "
        "como 2ª opção, da voz criada do texto (mais sintética). Sem gravação, o trabalho escreve "
        "o roteiro e para para você ler em voz alta e gravar. PAGO: placa alugada por tempo, com "
        "teto; estimativa antes de ligar."
    ),
    plan=_plan_apresentador,
    campos=_CAMPOS_APRESENTADOR,
    precisa_de_fonte=False,
    provedores_padrao=_provedores_do_apresentador,
    params_help={
        "gravacao_artifact": "sua gravação lendo o roteiro (1ª opção, mais natural)",
        "fonte_fala": "gravacao (padrão) ou voz_criada (voz criada do texto, mais sintética)",
        "texto": "o roteiro; vazio = copy da oferta (com portão de leitura)",
        "imagem_artifact": "imagem pronta do apresentador (pula a geração)",
        "descricao_personagem": "quem é a pessoa, sem personagem do projeto",
        "converter_voz": "a gravação vira a voz do personagem quando há amostra (padrão: sim)",
        "qualidade": "rascunho, padrao (padrão) ou maximo (melhor de 2 pela boca + nitidez)",
        "teto_placa_usd": "teto da sessão de placa em US$",
        "aprovar_imagens": "para na imagem até você aprovar (padrão: sim)",
        "aprovar_copy": "para na copy até você aprovar (padrão: sim)",
    },
))  # fmt: skip

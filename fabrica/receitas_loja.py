"""Formatos de loja (plano da máquina de vendas, seção 5.1, formatos 1 e 2).

Receitas:
- `produto_narrado`: o material real do produto (o vídeo de origem + fotos da biblioteca) vira
  um vídeo vertical de 12 a 30 s com gancho, cortes ritmados, narração (ou só textos), legenda,
  chamada final e som no volume das redes;
- `achadinhos`: 3 a 7 produtos em sequência, cada um com número e nome na tela;
- `copy_loja`: só a copy (3 variações + legenda de postagem), sem vídeo.

Cadeia: copy (portão de leitura: o dono aprova ou pede correção) → [voz de cada variação] →
montagem de cada variação. Com `variacoes` > 1, cada variação muda de verdade (plano 5.4):
gancho e primeira fala (copy), primeiro plano e ordem dos cortes (montagem) e, se pedido, voz e
música. A montagem é `montagem` (nenhum pixel do produto é gerado: regra 5.2).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fabrica import copy_loja, recipes
from fabrica.config import get_settings
from fabrica.db import Evidence, Job, Shot, Source
from fabrica.media import estilos_loja, montagem_produto
from fabrica.providers import register as registrar_provedor
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult
from fabrica.recipes import Campo, Recipe, TaskSpec, ref, register

VARIACOES_MAX = copy_loja.VARIACOES
NARRACOES = ("voz", "sem")
CHAMADA_PADRAO = "Toque no carrinho e confira"
CHAVE_FINAL = "final/loja"
recipes.DELIVERY_ORDER += (CHAVE_FINAL,)  # as variações (final/loja-v2...) entram na soma
_CAMPOS_OFERTA = ("produto", "nome_curto", "beneficios", "preco", "chamada_final", "publico",
                  "nicho", "tema", "detalhes", "tom", "produtos", "itens", "duracao_alvo_s",
                  "copy_pronta", "copy_editada", "aviso_publi", "nao_pode_dizer",
                  "link")  # fmt: skip
EXT_AUDIO = frozenset({".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".opus"})
_CAMPOS_MONTAGEM = ("efeitos", "legendas", "estilo_legenda", "cor_destaque", "largura", "altura",
                    "fps", "plano_min_s", "plano_max_s", "volume_trilha", "estilo_visual",
                    "cortes_na_batida")  # fmt: skip


# ------------------------------------------------------------------ provedor de montagem


class MontagemLoja:
    """compose.product: monta a variação pedida da copy com o material real, nesta máquina."""

    id = "loja-montagem"

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.COMPOSE_PRODUCT:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        copy = copy_loja.ler_copy(ctx.one("copy"))
        numero = int(ctx.params.get("variacao") or 1)
        variacoes = copy["variacoes"]
        if not 1 <= numero <= len(variacoes):
            raise ProviderError(
                f"a copy tem {len(variacoes)} variação(ões) e foi pedida a {numero}; refaça o "
                "trabalho com uma variação que exista"
            )
        try:
            materiais = self._materiais(ctx)
            transcricao = None
            if "transcricao" in ctx.inputs:
                transcricao = json.loads(ctx.one("transcricao").read_text(encoding="utf-8"))
            trilha = str(ctx.params.get("trilha") or "").strip()
            saidas, basis = montagem_produto.montar_etapa(
                materiais, variacoes[numero - 1],
                formato=str(ctx.params.get("formato") or "produto_narrado"),
                workdir=ctx.workdir, params=ctx.params,
                audio=ctx.one("audio") if "audio" in ctx.inputs else None,
                transcricao=transcricao, trilha=Path(trilha) if trilha else None,
                pasta_efeitos=get_settings().work_dir / "_cache" / "efeitos-sonoros",
            )  # fmt: skip
        except (ValueError, OSError) as exc:
            raise ProviderError(str(exc)) from exc
        narrado = "audio" in ctx.inputs
        basis["selo_ia"] = (
            "sim: a narração é voz gerada por IA" if narrado
            else "não precisa: filmagem real + texto, nada realista gerado (plano 7.3)"
        )
        basis["origem_da_copy"] = copy.get("origem")
        return RunResult(outputs=saidas, evidence=Evidence.DETERMINISTIC, model="ffmpeg",
                         cost_basis=basis)  # fmt: skip

    @staticmethod
    def _materiais(ctx: RunContext) -> list[montagem_produto.Material]:
        """`materiais` (artefatos) + `materiais_info` ({tipo, inicio, fim, produto} de cada um)."""
        if "materiais" not in ctx.inputs:
            raise ValueError("não chegou material do produto: mande um vídeo ou fotos")
        arquivos = ctx.many("materiais")
        info = list(ctx.params.get("materiais_info") or [])
        if len(info) != len(arquivos):
            raise ValueError("a lista de materiais está incompleta; crie o trabalho de novo")
        return [
            montagem_produto.material(arq, d.get("inicio"), d.get("fim"),
                                      int(d.get("produto") or 0), d.get("tipo"))
            for arq, d in zip(arquivos, info, strict=True)
        ]  # fmt: skip


# ------------------------------------------------------------------ material e oferta


def _inteiro(params: dict[str, Any], nome: str, padrao: int, minimo: int, maximo: int) -> int:
    return recipes._inteiro(params, nome, padrao, minimo, maximo)


def _lista(texto: Any) -> list[str]:
    if isinstance(texto, list):
        return [str(t).strip() for t in texto if str(t).strip()]
    partes = str(texto or "").replace(",", "\n").splitlines()
    return [p.strip() for p in partes if p.strip()]


@dataclass
class _Mat:
    artifact: str
    tipo: str  # video | foto
    inicio: float = 0.0
    fim: float = 0.0
    produto: int = 0

    def info(self) -> dict[str, Any]:
        return {"tipo": self.tipo, "inicio": self.inicio, "fim": self.fim,
                "produto": self.produto}  # fmt: skip


def preco_em_reais(valor: Any) -> str:
    """49.9 -> 'R$ 49,90'."""
    numero = f"{float(valor):,.2f}"
    return "R$ " + numero.replace(",", "X").replace(".", ",").replace("X", ".")


def params_da_oferta(oferta: dict[str, Any]) -> dict[str, Any]:
    """O que a copy e a montagem leem da fotografia da oferta (SPEC-020, `params.oferta`)."""
    dados: dict[str, Any] = {}
    if oferta.get("nome"):
        dados["produto"] = str(oferta["nome"])
    if oferta.get("preco_brl") not in (None, ""):
        dados["preco"] = preco_em_reais(oferta["preco_brl"])
    if oferta.get("pode_dizer"):
        dados["beneficios"] = "\n".join(str(b) for b in oferta["pode_dizer"])
    if oferta.get("nao_pode_dizer"):
        dados["nao_pode_dizer"] = "\n".join(str(b) for b in oferta["nao_pode_dizer"])
    if oferta.get("chamada_final"):
        dados["chamada_final"] = str(oferta["chamada_final"])
    links = oferta.get("links") or {}
    if links.get("padrao") or links:
        dados["link"] = links.get("padrao") or next(iter(links.values()))
    return dados


def _materiais_da_oferta(oferta: dict[str, Any], produto: int = 0) -> list[_Mat]:
    itens = [m for m in oferta.get("material") or [] if m.get("artifact")]
    itens.sort(key=lambda m: 0 if m.get("tipo") == "video" else 1)  # vídeo primeiro
    return [_Mat(str(m["artifact"]), "video" if m.get("tipo") == "video" else "foto",
                 produto=produto) for m in itens]  # fmt: skip


def _sessao(job: Job) -> Any:
    from sqlalchemy.orm import object_session

    return object_session(job)


def _ofertas_da_lista(job: Job, ids: list[str]) -> list[dict[str, Any]]:
    """Achadinhos com ofertas: a fotografia de cada uma, conferindo que é deste projeto."""
    from fabrica import ofertas
    from fabrica.services import ServiceError

    sessao = _sessao(job)
    if sessao is None:
        raise ValueError("as ofertas só são lidas ao criar o trabalho pelo painel ou pela API")
    fotos = []
    for oferta_id in ids:
        try:
            fotos.append(ofertas.snapshot(sessao, oferta_id, job.project_id))
        except ServiceError as exc:
            raise ValueError(f"oferta {oferta_id}: {exc}") from None
    return fotos


def _fonte_do_projeto(job: Job, fonte_id: str) -> Source:
    sessao = _sessao(job)
    fonte = sessao.get(Source, fonte_id) if sessao is not None else None
    if fonte is None or fonte.project_id != job.project_id:
        raise ValueError(f"o vídeo '{fonte_id}' não existe neste projeto")
    return fonte


def _intervalo(texto: str, onde: str) -> tuple[float, float]:
    try:
        a, b = (float(x.strip().replace(",", ".")) for x in texto.split("-", 1))
    except ValueError:
        raise ValueError(
            f"o trecho {onde} ('{texto}') precisa ser início-fim em segundos, ex.: 2-5,5"
        ) from None
    return a, b


def _tomadas(shots: list[Shot]) -> list[Shot]:
    return [s for s in shots if s.end - s.start >= 0.4]


def _material_dos_itens(
    job: Job, itens: list[dict[str, str]], source: Source | None, shots: list[Shot]
) -> list[_Mat]:
    """Achadinhos: o material de cada produto.

    Cada linha pode apontar o seu material no 4º campo: "2-5,5" (trecho do vídeo de origem),
    "src_..." (outro vídeo do projeto, inteiro) ou "src_... 2-5,5" (trecho dele). Sem nada,
    as tomadas do vídeo de origem são divididas em ordem entre os produtos; sem tomadas
    suficientes, o vídeo é dividido em partes iguais.
    """
    n = len(itens)
    mats: list[_Mat] = []
    if all(item.get("trecho") for item in itens):
        for i, item in enumerate(itens, start=1):
            partes = item["trecho"].split()
            if partes[0].startswith("src_"):
                fonte = _fonte_do_projeto(job, partes[0])
                a, b = _intervalo(partes[1], f"do produto {i}") if len(partes) > 1 else (0, 0)
                mats.append(_Mat(fonte.artifact_id, "video", a, b, i))
            else:
                if source is None:
                    raise ValueError(f"o produto {i} aponta um trecho, mas não há vídeo de origem")
                a, b = _intervalo(item["trecho"], f"do produto {i}")
                mats.append(_Mat(source.artifact_id, "video", a, b, i))
        return mats
    if source is None:
        return []
    tomadas = _tomadas(shots)
    if len(tomadas) >= n:
        base, sobra = divmod(len(tomadas), n)
        k = 0
        for i in range(1, n + 1):
            quantas = base + (1 if i <= sobra else 0)
            for s in tomadas[k : k + quantas]:
                mats.append(_Mat(source.artifact_id, "video", round(s.start, 3),
                                 round(s.end, 3), i))  # fmt: skip
            k += quantas
        return mats
    duracao = float((source.probe or {}).get("duration") or 0) or max(
        (s.end for s in shots), default=0.0)
    parte = duracao / n
    return [_Mat(source.artifact_id, "video", round((i - 1) * parte, 3), round(i * parte, 3), i)
            for i in range(1, n + 1)]  # fmt: skip


def _fotos_da_biblioteca(params: dict[str, Any]) -> list[str]:
    grupos = params.get("referencias_por_papel") or {}
    if params.get("referencias") and not grupos:
        raise ValueError(
            "as fotos escolhidas não foram resolvidas; crie o trabalho pelo painel ou pela API "
            "(elas conferem se cada imagem é deste projeto)"
        )
    return [str(a) for papel in ("produto", "objeto") for a in grupos.get(papel) or []]


def _juntar_proibidas(*fontes: Any) -> str:
    """Junta o "não pode dizer" de várias ofertas (texto com uma frase por linha ou lista),
    sem repetir (achado E3: nos achadinhos, o de cada oferta vale para o vídeo inteiro)."""
    frases: list[str] = []
    for fonte in fontes:
        for frase in copy_loja.linhas(fonte):
            if frase.lower() not in {f.lower() for f in frases}:
                frases.append(frase)
    return "\n".join(frases)


def _achadinhos_das_ofertas(job: Job, ids: list[str], oferta_params: dict[str, Any]
                            ) -> list[dict[str, Any]]:  # fmt: skip
    """Achadinhos com uma oferta por produto: itens (nome, 1º benefício, preço) na ordem, se
    a lista de produtos não veio, e o "não pode dizer" de TODAS as ofertas (e o da oferta da
    campanha, se houver) na conferência da copy."""
    params = job.params
    fotografias = _ofertas_da_lista(job, ids)
    if not copy_loja.linhas(params.get("produtos")):
        itens = []
        for f in fotografias:
            item = {"nome": str(f.get("nome") or "")}
            if f.get("pode_dizer"):
                item["beneficio"] = str(f["pode_dizer"][0])
            if f.get("preco_brl") not in (None, ""):
                item["preco"] = preco_em_reais(f["preco_brl"])
            itens.append(item)
        oferta_params["itens"] = itens
    proibidas = _juntar_proibidas(
        oferta_params.get("nao_pode_dizer"), (params.get("oferta") or {}).get("nao_pode_dizer"),
        *(f.get("nao_pode_dizer") for f in fotografias),
    )  # fmt: skip
    if proibidas:
        oferta_params["nao_pode_dizer"] = proibidas
    return fotografias


def _conferir_trilhas(params: dict[str, Any]) -> None:
    """Achado E6: música com caminho errado vira erro claro já na criação (antes, o vídeo
    falhava no meio com erro técnico)."""
    trilhas = [str(params.get("trilha") or "").strip(), *_lista(params.get("trilhas"))]
    for trilha in (t for t in trilhas if t):
        caminho = Path(trilha)
        if caminho.suffix.lower() not in EXT_AUDIO:
            raise ValueError(f"a música '{caminho.name}' não é um arquivo de áudio (use "
                             f"{', '.join(sorted(EXT_AUDIO))})")  # fmt: skip
        if not caminho.is_file():
            raise ValueError(f"não achei a música '{trilha}': confira o caminho do arquivo "
                             "(ou deixe vazio e escolha a música no aplicativo ao postar)")


def _conferir_copy_editada(params: dict[str, Any], oferta_params: dict[str, Any],
                           precisa: int) -> None:  # fmt: skip
    """Copy que o dono editou na prévia, antes de criar o trabalho (`copy_editada`): passa
    pelas mesmas conferências (frases proibidas, preço igual ao da oferta) já na criação."""
    if not params.get("copy_editada"):
        return
    try:
        brutas = copy_loja.copy_do_dono({"copy_editada": params["copy_editada"]},
                                        copy_loja.oferta_dos_params(oferta_params)) or []
        if len(brutas) < precisa:
            raise ValueError(f"o vídeo usa a variação {precisa} da copy: mande pelo menos "
                             f"{precisa} variações na copy editada (pode repetir as que não "
                             "mudou)")  # fmt: skip
        copy_loja.validar_copy({"variacoes": brutas}, copy_loja.oferta_dos_params(oferta_params),
                               faixa_s=None, quantas=len(brutas), conferir_numeros=False,
                               publi=bool(params.get("aviso_publi", True)))  # fmt: skip
    except (copy_loja.CopyInvalida, copy_loja.NotCharged) as exc:
        raise ValueError(f"a sua copy não passou na conferência: {exc}") from None


def _oferta_e_material(
    job: Job, source: Source | None, shots: list[Shot], formato: str
) -> tuple[dict[str, Any], list[_Mat]]:
    """Os campos da oferta (o que o trabalho traz vale mais que a fotografia da oferta) e o
    material, na ordem em que a montagem usa."""
    params = job.params
    oferta_params = params_da_oferta(params.get("oferta") or {}) if formato != "achadinhos" else {}
    oferta_params |= {k: params[k] for k in _CAMPOS_OFERTA if params.get(k) not in (None, "")}
    oferta_params["formato"] = formato
    oferta_params.setdefault("chamada_final", CHAMADA_PADRAO)
    fotos = _fotos_da_biblioteca(params)
    mats: list[_Mat] = []
    if formato == "achadinhos":
        ids = _lista(params.get("ofertas_ids"))
        if ids:
            fotografias = _achadinhos_das_ofertas(job, ids, oferta_params)
            for i, f in enumerate(fotografias, start=1):
                mats += _materiais_da_oferta(f, i)
        elif (params.get("oferta") or {}).get("nao_pode_dizer"):
            oferta_params["nao_pode_dizer"] = _juntar_proibidas(
                oferta_params.get("nao_pode_dizer"), params["oferta"]["nao_pode_dizer"])
        try:
            itens = copy_loja.oferta_dos_params(oferta_params)["itens"]
        except copy_loja.NotCharged as exc:
            raise ValueError(str(exc)) from None
        if ids and len(ids) != len(itens):
            raise ValueError(f"a lista tem {len(itens)} produtos e {len(ids)} ofertas; use uma "
                             "oferta por produto, na mesma ordem")  # fmt: skip
        if not ids:
            mats += _material_dos_itens(job, itens, source, shots)
        if fotos and len(fotos) != len(itens):
            raise ValueError(f"mande uma foto por produto ({len(itens)}, na ordem da lista) ou "
                             f"nenhuma; vieram {len(fotos)}")  # fmt: skip
        mats += [_Mat(a, "foto", produto=i) for i, a in enumerate(fotos, start=1)]
        faltam = [i for i in range(1, len(itens) + 1) if not any(m.produto == i for m in mats)]
        if faltam:
            raise ValueError(f"falta material do(s) produto(s) {faltam}: aponte um vídeo, um "
                             "trecho, uma oferta com fotos ou vídeos, ou uma foto por produto")
        return oferta_params, mats
    if source is not None:
        trechos = params.get("trechos") or [
            [round(s.start, 3), round(s.end, 3)] for s in _tomadas(shots)] or [[0, 0]]
        mats += [_Mat(source.artifact_id, "video", float(t[0]), float(t[1])) for t in trechos]
    mats += _materiais_da_oferta(params.get("oferta") or {})
    mats += [_Mat(a, "foto") for a in fotos]
    if not mats:
        raise ValueError("mande o material do produto: um vídeo de origem, uma oferta com fotos "
                         "ou vídeos, ou fotos da biblioteca (tipo produto)")
    return oferta_params, mats


# ------------------------------------------------------------------ plano


def _plano_loja(job: Job, source: Source | None, shots: list[Shot], formato: str) -> list[TaskSpec]:
    params = job.params
    narracao = str(params.get("narracao") or "voz")
    if narracao not in NARRACOES:
        raise ValueError("narração: use 'voz' (voz gerada lê a copy) ou 'sem' (só textos)")
    variacoes = _inteiro(params, "variacoes", 1, 1, VARIACOES_MAX)
    escolhida = _inteiro(params, "variacao", 1, 1, VARIACOES_MAX)
    if copy_loja.linhas(params.get("copy_pronta")) and (variacoes > 1 or escolhida > 1):
        raise ValueError(
            "com a sua própria copy só existe 1 variação: deixe 'variações' em 1, ou apague a "
            "sua copy para a fábrica escrever as 3"
        )
    estilos_loja.obter(params.get("estilo_visual"))  # estilo que não existe: erro já aqui
    _conferir_trilhas(params)
    oferta_params, mats = _oferta_e_material(job, source, shots, formato)
    # Confere a oferta já na criação (erro claro antes de gastar qualquer coisa).
    try:
        copy_loja.oferta_dos_params(oferta_params)
        copy_loja.duracao_alvo(oferta_params)
    except copy_loja.NotCharged as exc:
        raise ValueError(str(exc)) from None
    _conferir_copy_editada(params, oferta_params, variacoes if variacoes > 1 else escolhida)
    vozes = _lista(params.get("vozes"))
    trilhas = _lista(params.get("trilhas")) if params.get("trilhas") else []
    copy_key = "copy/escrever"
    specs = [
        TaskSpec(
            key=copy_key,
            capability=Cap.COPY,
            params=oferta_params,
            gate=bool(params.get("aprovar_copy", True)),
            gate_tipo="texto",  # o dono lê a copy: nunca entra no "aprovar todos"
        )
    ]
    base = int(params.get("semente") or 0)
    numeros = list(range(1, variacoes + 1)) if variacoes > 1 else [escolhida]
    for k, numero in enumerate(numeros, start=1):
        inputs: dict[str, Any] = {
            "copy": ref(copy_key, "copy"),
            "materiais": [{"artifact": m.artifact} for m in mats],
        }
        deps = [copy_key]
        if narracao == "voz":
            voz_key = "voz/falar" if k == 1 else f"voz/falar-v{k}"
            voz_params: dict[str, Any] = {"idioma": str(params.get("idioma_voz") or "pt-BR")}
            voz = vozes[(k - 1) % len(vozes)] if vozes else params.get("voz")
            if voz:
                voz_params["voz"] = voz
            voz_params |= recipes._estilo_voz(params)
            specs.append(TaskSpec(
                key=voz_key, capability=Cap.SPEECH,
                inputs={"transcricao": ref(copy_key, f"fala{numero}")},
                params=voz_params | recipes._pick(params, "estabilidade"), depends_on=[copy_key],
            ))  # fmt: skip
            inputs["audio"] = ref(voz_key, "audio")
            inputs["transcricao"] = ref(voz_key, "transcricao")
            deps.append(voz_key)
        montar_params: dict[str, Any] = {
            "formato": formato,
            "variacao": numero,
            "semente": base,
            "materiais_info": [m.info() for m in mats],
            **recipes._pick(params, *_CAMPOS_MONTAGEM),
        }
        if oferta_params.get("link"):
            montar_params["link"] = oferta_params["link"]
        trilha = trilhas[(k - 1) % len(trilhas)] if trilhas else params.get("trilha")
        if trilha:
            montar_params["trilha"] = str(trilha)
        specs.append(TaskSpec(
            key=chave_da_variacao(k), capability=Cap.COMPOSE_PRODUCT, inputs=inputs,
            params=montar_params, depends_on=deps,
        ))  # fmt: skip
    return specs


def chave_da_variacao(k: int) -> str:
    """final/loja, final/loja-v2, final/loja-v3: todas saem como vídeos entregues do trabalho."""
    return CHAVE_FINAL if k == 1 else f"{CHAVE_FINAL}-v{k}"


def _plan_produto_narrado(job: Job, source: Source | None, shots: list[Shot]) -> list[TaskSpec]:
    return _plano_loja(job, source, shots, "produto_narrado")


def _plan_achadinhos(job: Job, source: Source | None, shots: list[Shot]) -> list[TaskSpec]:
    return _plano_loja(job, source, shots, "achadinhos")


def _plan_copy_loja(job: Job, source: Source | None, shots: list[Shot]) -> list[TaskSpec]:
    params = job.params
    formato = str(params.get("formato") or "produto_narrado")
    oferta_params = (params_da_oferta(params.get("oferta") or {})
                     if formato != "achadinhos" else {})  # fmt: skip
    oferta_params |= {k: params[k] for k in _CAMPOS_OFERTA if params.get(k) not in (None, "")}
    oferta_params["formato"] = formato
    oferta_params.setdefault("chamada_final", CHAMADA_PADRAO)
    if formato == "achadinhos":
        # Prévia dos achadinhos com várias ofertas (uma por produto, na ordem): mesmos itens
        # e mesmo "não pode dizer" de todas que o vídeo vai usar.
        ids = _lista(params.get("ofertas_ids"))
        if ids:
            _achadinhos_das_ofertas(job, ids, oferta_params)
        elif (params.get("oferta") or {}).get("nao_pode_dizer"):
            oferta_params["nao_pode_dizer"] = _juntar_proibidas(
                oferta_params.get("nao_pode_dizer"), params["oferta"]["nao_pode_dizer"])
    try:
        copy_loja.oferta_dos_params(oferta_params)
        copy_loja.duracao_alvo(oferta_params)
    except copy_loja.NotCharged as exc:
        raise ValueError(str(exc)) from None
    if formato == "achadinhos" and (ids := _lista(params.get("ofertas_ids"))):
        itens = copy_loja.oferta_dos_params(oferta_params)["itens"]
        if len(ids) != len(itens):
            raise ValueError(f"a lista tem {len(itens)} produtos e {len(ids)} ofertas; use uma "
                             "oferta por produto, na mesma ordem")  # fmt: skip
    return [TaskSpec(key="copy/escrever", capability=Cap.COPY, params=oferta_params)]


# ------------------------------------------------------------------ formulários do painel

_OFERTA, _COPY, _VOZ, _VAR, _ACAB = "Oferta", "Copy", "Voz", "Variações", "Acabamento"
_C_PROVEDOR_COPY = Campo(
    "provedor_copy", "Quem escreve a copy", "provedor", capacidade=Cap.COPY, grupo=_COPY,
    ajuda="Padrão: modelos de frase prontos, grátis, sem IA. IA (OpenAI ou Claude): centavos "
    "por copy, mais natural. Você lê e aprova antes do vídeo.",
)  # fmt: skip
_C_COPY_PRONTA = Campo(
    "copy_pronta", "Minha própria copy (opcional)", "texto_longo", grupo=_COPY,
    ajuda="Uma fala por linha; a 1ª linha é o gancho. Preenchida, a fábrica não escreve nada: "
    "só confere as regras (sem promessa enganosa).",
)  # fmt: skip
_C_CHAMADA = Campo("chamada_final", "Chamada final", "texto", padrao=CHAMADA_PADRAO,
                   grupo=_OFERTA, ajuda="O que a pessoa faz no fim. Ex.: toque no carrinho.")
_COMUNS = (
    _C_PROVEDOR_COPY,
    Campo("aprovar_copy", "Quero ler e aprovar a copy antes do vídeo", "sim_nao", padrao=True,
          grupo=_COPY),
    _C_COPY_PRONTA,
    Campo("narracao", "Narração", "opcao", padrao="voz", opcoes=NARRACOES, grupo=_VOZ,
          rotulos=("Voz gerada lê a copy (leva selo de IA)",
                   "Sem voz: só textos na tela (sem selo de IA)")),
    Campo("provedor_voz", "Quem fala", "provedor", capacidade=Cap.SPEECH, grupo=_VOZ,
          ajuda="Obrigatório com narração. Gemini: o mais barato (~R$ 0,03 por vídeo). "
          "ElevenLabs: mais natural, com tempo medido de cada palavra."),
    Campo("voz", "Voz", "texto", grupo=_VOZ,
          ajuda="ElevenLabs: id da voz. Gemini: Kore, Puck, Aoede... Vazio: a voz padrão."),
    Campo("estilo_voz", "Jeito de falar", "texto", grupo=_VOZ,
          ajuda="Gemini: texto livre (ex.: animada, como amiga contando um achado)."),
    Campo("variacoes", "Quantas variações", "numero", padrao=1, grupo=_VAR,
          ajuda="De 1 a 3. Cada variação muda o gancho, a primeira fala, o primeiro plano e a "
          "ordem dos cortes (e a voz e a música, se você der mais de uma). Use no máximo 3 por "
          "conta, com 48 h entre elas."),
    Campo("variacao", "Qual variação da copy (com 1 vídeo)", "opcao", padrao="1",
          opcoes=("1", "2", "3"), grupo=_VAR),
    Campo("vozes", "Uma voz por variação (opcional)", "texto", grupo=_VAR,
          ajuda="Separadas por vírgula, ex.: Kore, Puck, Aoede."),
    Campo("trilhas", "Uma música por variação (opcional)", "texto_longo", grupo=_VAR,
          ajuda="Caminho de um arquivo de música por linha (música sua ou de banco livre)."),
    Campo("legendas", "Legenda da narração", "sim_nao", padrao=True, grupo=_ACAB),
    recipes._C_LEGENDA_ESTILO,
    Campo("efeitos", "Efeitos nos cortes", "opcao", padrao="", grupo=_ACAB,
          opcoes=("", "nenhum", "sutil", "marcado"),
          rotulos=("Automático (sutil com voz ou música; nada sem som)", "Nenhum", "Sutil",
                   "Marcado")),
    Campo("trilha", "Música de fundo (opcional)", "texto", grupo=_ACAB,
          ajuda="Caminho de uma música sua ou de banco livre. No TikTok, deixe vazio e "
          "escolha a música no aplicativo ao postar."),
    Campo("cortes_na_batida", "Cortes na batida da música", "sim_nao", padrao=True,
          grupo=_ACAB, ajuda="Só sem narração e com música: os cortes e as trocas de texto "
          "caem na batida (medida nesta máquina, grátis)."),
)  # fmt: skip
_C_ESTILO = Campo(
    "estilo_visual", "Estilo dos textos", "opcao", padrao=estilos_loja.ESTILO_PADRAO,
    opcoes=tuple(estilos_loja.ESTILOS), grupo="Estilo",
    rotulos=tuple(f"{e.nome}: {e.descricao}" for e in estilos_loja.ESTILOS.values()),
    ajuda="Fonte, cores, animação de entrada, cor da palavra falada e emoji. Todos ficam na "
    "área segura do TikTok, Reels e Shorts.",
)  # fmt: skip
_C_OFERTA = Campo(
    "oferta_id", "Oferta", "oferta", grupo=_OFERTA,
    ajuda="A oferta do projeto: nome, preço, o que pode e o que não pode ser dito, chamada, "
    "link e o material real (fotos e vídeos). Com ela, o vídeo de origem é opcional.",
)  # fmt: skip

_CAMPOS_PRODUTO_NARRADO = (
    _C_OFERTA,
    Campo("produto", "Nome do produto", "texto", grupo=_OFERTA,
          ajuda="Obrigatório sem oferta. Com oferta, vazio = o nome da oferta."),
    Campo("nome_curto", "Nome curto para a tela", "texto", grupo=_OFERTA,
          ajuda="Até 3 palavras. Ex.: mini processador."),
    Campo("beneficios", "Benefícios (um por linha)", "texto_longo", grupo=_OFERTA,
          ajuda="Só o que o produto faz de verdade. A copy não inventa nada além disto."),
    Campo("preco", "Preço (opcional)", "texto", grupo=_OFERTA, ajuda="Ex.: R$ 29,90."),
    _C_CHAMADA,
    Campo("publico", "Para quem é", "texto", grupo=_OFERTA),
    Campo("detalhes", "Fatos do produto (opcional)", "texto_longo", grupo=_OFERTA,
          ajuda="Medidas, material, voltagem... A copy só cita números que estiverem aqui."),
    Campo("referencias", "Fotos do produto", "referencias", grupo="Material",
          ajuda="Opcional: fotos da biblioteca (tipo produto) entram entre os cortes do vídeo, "
          "com movimento de câmera. Entra junto do vídeo de origem e do material da oferta."),
    Campo("duracao_alvo_s", "Duração (segundos)", "numero", padrao=20, grupo=_OFERTA,
          ajuda="De 12 a 30."),
    _C_ESTILO,
    *_COMUNS,
)  # fmt: skip

_CAMPOS_ACHADINHOS = (
    Campo("ofertas_ids", "Ofertas (uma por produto)", "ofertas", grupo=_OFERTA,
          ajuda="De 3 a 7 ofertas do projeto, na ordem do vídeo: cada uma entra com o nome, o "
          "preço e o próprio material (vídeo ou fotos). Sem ofertas, use a lista abaixo."),
    Campo("produtos", "Produtos (um por linha)", "texto_longo", grupo=_OFERTA,
          ajuda="De 3 a 7, na ordem do vídeo: Nome | benefício | preço | material. Material: "
          "um trecho do vídeo de origem (2-5,5), outro vídeo do projeto (src_...) ou um trecho "
          "dele (src_... 2-5,5). Sem material, as tomadas do vídeo de origem são divididas em "
          "ordem entre os produtos. Com ofertas, esta lista só troca os nomes."),
    Campo("tema", "Tema da lista", "texto", grupo=_OFERTA,
          ajuda="Ex.: de cozinha. Entra no gancho: '5 achadinhos de cozinha...'."),
    _C_CHAMADA,
    Campo("referencias", "Uma foto por produto (opcional)", "referencias", grupo="Material",
          ajuda="Na mesma ordem da lista. Entram junto da filmagem de cada produto."),
    _C_ESTILO,
    *_COMUNS,
)  # fmt: skip

_CAMPOS_COPY_LOJA = (
    Campo("formato", "Formato", "opcao", padrao="produto_narrado", opcoes=copy_loja.FORMATOS,
          rotulos=("Um produto, narrado", "Achadinhos (lista de produtos)"), grupo=_OFERTA),
    _C_OFERTA,
    Campo("ofertas_ids", "Ofertas (achadinhos: uma por produto)", "ofertas", grupo=_OFERTA,
          ajuda="Formato achadinhos: de 3 a 7 ofertas, na ordem do vídeo. A copy usa o nome, o "
          "preço e respeita o que cada uma não pode dizer."),
    Campo("produto", "Nome do produto", "texto", grupo=_OFERTA,
          ajuda="Formato 'um produto'."),
    Campo("beneficios", "Benefícios (um por linha)", "texto_longo", grupo=_OFERTA),
    Campo("preco", "Preço (opcional)", "texto", grupo=_OFERTA),
    Campo("produtos", "Produtos (achadinhos, um por linha)", "texto_longo", grupo=_OFERTA,
          ajuda="Nome | benefício | preço."),
    Campo("tema", "Tema da lista", "texto", grupo=_OFERTA),
    _C_CHAMADA,
    Campo("detalhes", "Fatos do produto (opcional)", "texto_longo", grupo=_OFERTA),
    _C_PROVEDOR_COPY,
)  # fmt: skip

_AJUDA_COMUM = {
    "beneficios": "benefícios reais, um por linha (a copy não inventa outros)",
    "preco": "preço informado (único preço que a copy pode citar)",
    "chamada_final": f"o que fazer no fim (padrão: {CHAMADA_PADRAO})",
    "detalhes": "fatos (medidas, material); a copy só cita números daqui",
    "narracao": "voz (padrão: a voz gerada lê a copy) ou sem (só textos)",
    "voz": "id da voz no provedor de voz",
    "vozes": "uma voz por variação, separadas por vírgula",
    "estilo_voz": "Gemini: jeito de falar em texto livre",
    "variacoes": "quantos vídeos diferentes, de 1 a 3 (cada um com gancho, abertura e ordem "
    "próprios)",
    "variacao": "com 1 vídeo: qual das 3 variações da copy usar (padrão: 1)",
    "copy_pronta": "sua copy, uma fala por linha (1ª = gancho); a fábrica só confere",
    "copy_editada": "copy que você editou na prévia: {\"variacoes\": [...]} (mesmo formato de "
    "GET /api/loja/trabalhos/{id}/copy); o vídeo usa esse texto, só conferido",
    "aprovar_copy": "para na copy até alguém aprovar (padrão: sim)",
    "trilha": "caminho de uma música sua ou de banco livre (opcional)",
    "trilhas": "uma música por variação, um caminho por linha",
    "efeitos": "nenhum, sutil ou marcado (padrão: sutil com voz ou música; nada sem som)",
    "legendas": "legenda da narração queimada (padrão: sim)",
    "trechos": "[[início, fim, produto], ...] do vídeo de origem (padrão: as tomadas)",
    "semente": "muda a ordem dos cortes",
    "aviso_publi": "acrescenta #publi às hashtags (padrão: sim; guia do CONAR)",
    "oferta_id": "oferta do projeto (o servidor põe a fotografia dela em 'oferta')",
    "ofertas_ids": "achadinhos: ids das ofertas, uma por produto, na ordem do vídeo",
    "estilo_visual": f"estilo dos textos: {', '.join(estilos_loja.ESTILOS)} (padrão: "
    f"{estilos_loja.ESTILO_PADRAO})",
    "cortes_na_batida": "sem narração e com trilha: cortes na batida (padrão: sim)",
}

register(Recipe(
    id="produto_narrado",
    title="Vídeo de produto (loja)",
    description=(
        "A filmagem real do produto vira um vídeo vertical de 12 a 30 s: gancho na tela desde o "
        "1º segundo, cortes rápidos, narração com legenda (ou só textos), chamada final com "
        "seta e som no volume das redes. O produto nunca é redesenhado: é montagem. A copy "
        "(3 variações) é escrita primeiro e você aprova antes do vídeo."
    ),
    plan=_plan_produto_narrado,
    campos=_CAMPOS_PRODUTO_NARRADO,
    precisa_de_fonte=False,  # o material pode vir só da oferta (SPEC-020)
    params_help={"produto": "nome do produto (obrigatório)",
                 "nome_curto": "nome curto para a tela (até 3 palavras)",
                 "duracao_alvo_s": "duração aproximada, de 12 a 30 s (padrão: 20)",
                 **_AJUDA_COMUM},
))  # fmt: skip

register(Recipe(
    id="achadinhos",
    title="Achadinhos (lista de produtos)",
    description=(
        "De 3 a 7 produtos em sequência, cada um com número e nome na tela, de 2 a 4 s cada, "
        "com gancho de abertura ('5 achadinhos de cozinha que...') e chamada final. Usa a "
        "filmagem real de cada produto: uma oferta por produto, um vídeo por produto ou um "
        "vídeo com todos, em ordem."
    ),
    plan=_plan_achadinhos,
    campos=_CAMPOS_ACHADINHOS,
    precisa_de_fonte=False,  # material por oferta, por vídeo do projeto ou do vídeo de origem
    params_help={"produtos": "um por linha: Nome | benefício | preço | início-fim (3 a 7)",
                 "tema": "tema da lista (ex.: de cozinha)", **_AJUDA_COMUM},
))  # fmt: skip

register(Recipe(
    id="copy_loja",
    title="Copy de produto (só o texto)",
    description=(
        "Escreve 3 variações de copy para um produto ou uma lista de achadinhos: gancho, "
        "narração, textos de tela, chamada final e legenda da postagem com hashtags. Sem "
        "promessa enganosa, sem depoimento inventado, sem número que você não informou."
    ),
    plan=_plan_copy_loja,
    campos=_CAMPOS_COPY_LOJA,
    precisa_de_fonte=False,
    params_help={"formato": "produto_narrado (padrão) ou achadinhos", **_AJUDA_COMUM},
))  # fmt: skip

registrar_provedor(MontagemLoja())
copy_loja.registrar_provedores()

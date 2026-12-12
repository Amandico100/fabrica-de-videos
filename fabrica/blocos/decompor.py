"""Decompositor (fatia F5): vídeo de origem → rascunho de plano de blocos.

Sem chamada paga e sem medir nada de novo: lê o que o banco já tem de cada tomada (duração,
enquadramento medido na importação — tem rosto? de que tamanho? — e a transcrição, se alguma
já foi feita) e sugere o tipo de cada bloco:

- rosto + fala → `fala_para_camera`;
- rosto sem fala → `produto_na_mao` (se o produto foi dado) ou `fala_para_camera`, com aviso;
- sem rosto → `close_do_produto` com o material real do produto (se dado) ou `b_roll` com o
  trecho do próprio vídeo.

Uma tomada = um bloco: tomadas vizinhas do mesmo tipo NÃO se juntam (cada corte seco pede a sua
imagem-base). Cada bloco sai com `fonte.tomadas`, `duracao_s`, `texto.fala` (havendo
transcrição) e `revisar` ({confianca: alta|media|baixa, aviso}) para o humano conferir antes de
gerar. O plano devolvido passa em `fabrica.blocos.plano.normalizar`.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from fabrica.blocos import plano as plano_mod
from fabrica.db import Job, Rights, Shot, Source, Task
from fabrica.providers.base import Cap

TOMADA_CURTA_S = plano_mod.DURACAO_MIN_S  # abaixo disto o bloco não anima


def transcricao_guardada(session: Session, source: Source) -> dict[str, Any] | None:
    """A transcrição do vídeo de origem que o banco já tem (nada é transcrito aqui).

    Procura em `source.meta["transcricao"]` e nas etapas de transcrição já prontas de trabalhos
    desta fonte que transcreveram o vídeo INTEIRO da fonte (ex.: `fonte/transcrever`)."""
    from fabrica import artifacts

    guardada = (source.meta or {}).get("transcricao")
    if isinstance(guardada, dict) and isinstance(guardada.get("segmentos"), list):
        return guardada
    tarefas = session.scalars(
        select(Task).join(Job, Task.job_id == Job.id)
        .where(Job.source_id == source.id, Task.capability == Cap.TRANSCRIBE)
    ).all()  # fmt: skip
    for tarefa in sorted(tarefas, key=lambda t: t.id, reverse=True):
        if (tarefa.inputs or {}).get("video") != {"artifact": source.artifact_id}:
            continue
        tentativa = tarefa.last_good_attempt
        artefato_id = (tentativa.outputs or {}).get("transcricao") if tentativa else None
        artefato = session.get(artifacts.Artifact, artefato_id) if artefato_id else None
        if artefato is None:
            continue
        try:
            dado = json.loads(artifacts.local_path(artefato).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(dado, dict) and isinstance(dado.get("segmentos"), list):
            return dado
    return None


def _fala_da_tomada(transcricao: dict[str, Any], inicio: float, fim: float) -> str:
    """O texto falado dentro da tomada: palavra a palavra quando há tempo de palavra; senão,
    o segmento inteiro vai para a tomada onde fica o meio dele."""
    partes: list[str] = []
    for seg in transcricao.get("segmentos") or []:
        palavras = seg.get("palavras") or []
        if palavras:
            dentro = [str(p.get("palavra") or "").strip() for p in palavras
                      if inicio <= (float(p["inicio"]) + float(p["fim"])) / 2 < fim]  # fmt: skip
            partes += [p for p in dentro if p]
            continue
        try:
            meio = (float(seg["inicio"]) + float(seg["fim"])) / 2
        except (KeyError, TypeError, ValueError):
            continue
        if inicio <= meio < fim and str(seg.get("texto") or "").strip():
            partes.append(str(seg["texto"]).strip())
    texto = " ".join(partes).strip()
    if len(texto) > plano_mod.FALA_MAX:
        texto = texto[: plano_mod.FALA_MAX - 1].rstrip() + "…"
    return texto


def _enquadramento(shot: Shot) -> dict[str, Any] | None:
    medida = (shot.meta or {}).get("enquadramento")
    if not isinstance(medida, dict) or medida.get("erro") or not medida.get("tipo"):
        return None
    return medida


def _sugerir(shot: Shot, fala: str, tem_transcricao: bool, produto: str | None,
             terceiros: bool) -> dict[str, Any]:  # fmt: skip
    """Tipo, confiança e aviso de UMA tomada."""
    duracao = round(shot.end - shot.start, 3)
    medida = _enquadramento(shot)
    avisos: list[str] = []
    if duracao < TOMADA_CURTA_S:
        tipo, confianca = "b_roll", "baixa"
        avisos.append(f"tomada curta ({duracao:g} s) não anima; ficou como imagem de apoio do "
                      "próprio trecho")  # fmt: skip
    elif medida is None:
        tipo, confianca = "b_roll", "baixa"
        avisos.append("o enquadramento desta tomada não foi medido: não sei se tem rosto; "
                      "confira o tipo")  # fmt: skip
    elif medida["tipo"] != "sem_rosto":
        if medida["tipo"] == "corpo":
            avisos.append("rosto pequeno (corpo inteiro): a boca pode sair menos fiel")
        if not tem_transcricao:
            tipo, confianca = "fala_para_camera", "media"
            avisos.append("sem transcrição: não sei se há fala nesta tomada; confira")
        elif fala:
            tipo = "fala_para_camera"
            confianca = "alta" if medida["tipo"] != "corpo" else "media"
        elif produto:
            tipo, confianca = "produto_na_mao", "media"
            avisos.append("rosto sem fala: sugeri o produto na mão; confira se a pessoa mostra o "
                          "produto")  # fmt: skip
        else:
            tipo, confianca = "fala_para_camera", "baixa"
            avisos.append("rosto sem fala: pode ser alguém mostrando um produto (use produto na "
                          "mão e diga o produto) ou só uma reação")  # fmt: skip
    elif produto:
        tipo, confianca = "close_do_produto", "media"
        avisos.append("sem rosto: troquei a tomada pelo material real do produto; se ela mostrava "
                      "outra coisa, use imagem de apoio")  # fmt: skip
    else:
        tipo, confianca = "b_roll", "media"
        avisos.append("sem rosto: imagem de apoio com o trecho do próprio vídeo")
    if tipo in ("b_roll", "close_do_produto") and fala:
        avisos.append("há fala neste trecho, e este tipo de bloco não leva a voz do personagem")
    if tipo == "b_roll" and terceiros:
        avisos.append("o trecho é de terceiros (imagem e som originais): troque por material seu "
                      "antes de postar")  # fmt: skip
    bloco: dict[str, Any] = {
        "id": f"t{shot.index:03d}",
        "tipo": tipo,
        "duracao_s": min(max(duracao, plano_mod.DURACAO_MIN_S), plano_mod.DURACAO_MAX_S),
        "fonte": {"tomadas": [shot.index]},
        "revisar": {"confianca": confianca},
    }
    if tipo == "close_do_produto":
        bloco["fonte"] = {}  # o material real do produto, não a tomada de origem
    if tipo in ("produto_na_mao", "close_do_produto"):
        bloco["elementos"] = {"produto": produto}
    if fala:
        bloco["texto"] = {"fala": fala}
    if avisos:
        bloco["revisar"]["aviso"] = _curto("; ".join(avisos))
    return bloco


def _curto(aviso: str) -> str:
    if len(aviso) > plano_mod.AVISO_MAX:
        return aviso[: plano_mod.AVISO_MAX - 1].rstrip() + "…"
    return aviso


def decompor(
    session: Session,
    source: Source,
    *,
    tomadas: list[int] | None = None,
    transcricao: dict[str, Any] | None = None,
    produto: str | None = None,
    qualidade: str | None = None,
    formato: str = "modelado",
) -> dict[str, Any]:
    """Rascunho de plano a partir das tomadas do vídeo de origem (nada pago, nada medido de novo).

    `tomadas`: só estas (índices); vazio = todas. `transcricao`: a que já existe (sem ela, procura
    no banco). `produto`: oferta (`of_...`) ou referência de produto (`ref_...`) do projeto,
    usada nos blocos de produto. `qualidade`: rascunho | padrao | maximo (vai para `global`).
    """
    shots = sorted(source.shots, key=lambda s: s.index)
    if not shots:
        raise ValueError("o vídeo de origem ainda não foi dividido em tomadas; importe de novo")
    if tomadas:
        existentes = {s.index for s in shots}
        faltam = [t for t in tomadas if t not in existentes]
        if faltam:
            raise ValueError(f"a(s) tomada(s) {faltam} não existe(m) no vídeo de origem (existem: "
                             f"{', '.join(str(i) for i in sorted(existentes))})")  # fmt: skip
        pedidas = set(tomadas)
        shots = [s for s in shots if s.index in pedidas]
    if transcricao is None:
        transcricao = transcricao_guardada(session, source)
    produto = (produto or "").strip() or None
    terceiros = source.rights == Rights.REFERENCE
    blocos: list[dict[str, Any]] = []
    total = 0.0
    sobrou = 0
    for shot in shots:
        fala = _fala_da_tomada(transcricao, shot.start, shot.end) if transcricao else ""
        bloco = _sugerir(shot, fala, transcricao is not None, produto, terceiros)
        cheio = len(blocos) >= plano_mod.BLOCOS_MAX
        if cheio or total + bloco["duracao_s"] > plano_mod.TOTAL_MAX_S:
            sobrou += 1
            continue
        blocos.append(bloco)
        total += bloco["duracao_s"]
    if sobrou:
        ultimo = blocos[-1]["revisar"]
        extra = (f"o vídeo de origem tem mais {sobrou} tomada(s) que não couberam (até "
                 f"{plano_mod.BLOCOS_MAX} blocos e {plano_mod.TOTAL_MAX_S:g} s por vídeo); "
                 "decomponha o resto em outro vídeo")  # fmt: skip
        ultimo["aviso"] = _curto(f"{extra}; {ultimo['aviso']}" if ultimo.get("aviso") else extra)
        ultimo["confianca"] = "baixa"
    global_: dict[str, Any] = {}
    if qualidade:
        global_["qualidade"] = qualidade
    plano = {"formato": formato, "global": global_, "blocos": blocos}
    plano_mod.normalizar(plano)  # confere já aqui: o rascunho sai sempre válido
    return plano

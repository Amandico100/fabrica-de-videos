# ruff: noqa: E501  (mensagens ao fundador ficam numa linha só)
"""Rotas da `modelar` na placa alugada, para o painel.

- POST /api/personagens/{id}/voz   envia a amostra da voz do personagem (campo `audio`, 3 s a
  2 min; o ideal é 10 a 30 s de fala limpa). Fica na ficha (`bible.voz.amostra`) e vale para
  todo vídeo modelado do personagem.
- GET  /api/personagens/{id}/voz   amostra atual, aviso de qualidade (abafada/curta), finalistas e
  a criação pela descrição (colhe o resultado sozinha quando o trabalho termina).
- POST /api/personagens/{id}/voz/criar    {descricao, tomadas?, teto_placa_usd?, so_estimar?,
  provedor?}: cria a voz pela descrição (VoxCPM2 na placa); com so_estimar, só o custo previsto.
- POST /api/personagens/{id}/voz/escolher {amostra}: troca a voz fixa por uma finalista.
- POST /api/personagens/{id}/voz/converter  (multipart: audio, so_estimar?, teto_placa_usd?, provedor?,
  idioma?): narração a partir de uma GRAVAÇÃO (o caminho aprovado): conferência grátis + custo;
  sem so_estimar, cria e roda o trabalho voz-da-gravacao.
- POST /api/placa/estimar          custo da placa nos três níveis, ANTES de gerar, em R$ por
  minuto e com as marcas 📊/🧮/💭. Corpo: {fonte_id, tomadas?, ate_segundo?, teto_placa_usd?,
  camadas?}.
- GET  /api/trabalhos/{id}/mencoes os trechos marcados (nome, @, preço, cupom) para revisar.
- GET  /api/placa/estado           saldo, máquinas e volumes da conta do RunPod (consulta grátis);
  toda máquina `fabrica-` aparece em `sobras_da_fabrica`, com `aviso` para apagar.
- POST /api/placa/limpar           apaga toda máquina `fabrica-` (nunca as de outro nome) e diz
  o que apagou, o que falhou e o que restou.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from fabrica import artifacts, services
from fabrica.config import get_settings
from fabrica.db import Artifact, Character, Job, Source, session_scope
from fabrica.placa import custo
from fabrica.placa import voz as placa_voz

router = APIRouter(prefix="/api", tags=["placa"])


@router.post("/personagens/{character_id}/voz")
def enviar_voz(character_id: str, audio: UploadFile = File(...)) -> dict[str, Any]:
    sufixo = Path(audio.filename or "").suffix.lower()
    if sufixo not in placa_voz.EXTENSOES:
        raise HTTPException(400, "a amostra de voz precisa ser áudio: "
                            + ", ".join(sorted(placa_voz.EXTENSOES)))  # fmt: skip
    limite = 50 * 1024 * 1024
    with tempfile.NamedTemporaryFile(delete=False, suffix=sufixo) as h:
        caminho = Path(h.name)
        escrito = 0
        while bloco := audio.file.read(1024 * 1024):
            escrito += len(bloco)
            if escrito > limite:
                h.close()
                caminho.unlink(missing_ok=True)
                raise HTTPException(413, "amostra maior que 50 MB: mande até 2 minutos de fala")
            h.write(bloco)
    try:
        with session_scope() as session:
            character = session.get(Character, character_id)
            if character is None:
                raise HTTPException(404, f"personagem {character_id} não existe")
            return placa_voz.guardar_amostra(session, character, caminho, de="painel")
    except services.ServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        caminho.unlink(missing_ok=True)


@router.get("/personagens/{character_id}/voz")
def ver_voz(character_id: str) -> dict[str, Any]:
    """Amostra atual (com o aviso de qualidade), finalistas e a criação pela descrição (colhe
    sozinha quando o trabalho de criação termina)."""
    with session_scope() as session:
        character = session.get(Character, character_id)
        if character is None:
            raise HTTPException(404, f"personagem {character_id} não existe")
        return placa_voz.estado(session, character)


class PedidoCriarVoz(BaseModel):
    descricao: str
    tomadas: int | None = None
    teto_placa_usd: float | None = None
    so_estimar: bool = False
    provedor: str | None = None  # padrão: runpod-placa-voxcpm2-desenho; simulado-placa-voz = teste


@router.post("/personagens/{character_id}/voz/criar")
def criar_voz(character_id: str, pedido: PedidoCriarVoz) -> dict[str, Any]:
    """Cria a voz do personagem pela descrição numa placa alugada. Com `so_estimar`, só mostra
    o custo previsto (nada é criado nem cobrado)."""
    from fabrica import catalog, engine

    with session_scope() as session:
        character = session.get(Character, character_id)
        if character is None:
            raise HTTPException(404, f"personagem {character_id} não existe")
        try:
            est = placa_voz.estimar_criacao(pedido.descricao, tomadas=pedido.tomadas,
                                            teto_placa_usd=pedido.teto_placa_usd, provedor=pedido.provedor)  # fmt: skip
            if pedido.so_estimar:
                return {"estimativa": est, "criado": False, "para_que_serve": est["para_que_serve"]}
            job = placa_voz.criar_trabalho(session, character, descricao=pedido.descricao, tomadas=pedido.tomadas,
                                           teto_placa_usd=pedido.teto_placa_usd, provedor=pedido.provedor)  # fmt: skip
            job_id = job.id
        except (services.ServiceError, engine.EngineError, catalog.CatalogError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc
    from fabrica.api import runner

    runner.submit(job_id)
    return {"estimativa": est, "criado": True, "trabalho": job_id,
            "acompanhar": f"GET /api/personagens/{character_id}/voz (a voz entra na ficha quando o trabalho terminar)"}  # fmt: skip


class PedidoEscolherVoz(BaseModel):
    amostra: str


def _receber_audio(arquivo: UploadFile, limite_mb: int = 200) -> Path:
    sufixo = Path(arquivo.filename or "").suffix.lower()
    if sufixo not in placa_voz.EXTENSOES:
        raise HTTPException(400, "a gravação precisa ser áudio: " + ", ".join(sorted(placa_voz.EXTENSOES)))
    with tempfile.NamedTemporaryFile(delete=False, suffix=sufixo) as h:
        caminho = Path(h.name)
        escrito = 0
        while bloco := arquivo.file.read(1024 * 1024):
            escrito += len(bloco)
            if escrito > limite_mb * 1024 * 1024:
                h.close()
                caminho.unlink(missing_ok=True)
                raise HTTPException(413, f"gravação maior que {limite_mb} MB: divida em partes de até 10 minutos")
            h.write(bloco)
    return caminho


# Formatos que o navegador grava pelo microfone; viram WAV aqui antes de entrar no depósito.
_DO_NAVEGADOR = {".webm", ".opus", ".weba"}


def _para_wav(caminho: Path) -> Path:
    """Gravação do navegador (webm/opus) regravada como WAV mono de 44,1 kHz. Apaga a original."""
    from fabrica.media import ffmpeg

    destino = caminho.with_suffix(".wav")
    try:
        ffmpeg._ffmpeg("-i", str(caminho), "-vn", "-ac", "1", "-ar", "44100", str(destino), timeout=300)
    except Exception as exc:  # noqa: BLE001
        destino.unlink(missing_ok=True)
        raise HTTPException(400, "não consegui ler esta gravação; grave de novo ou mande um arquivo "
                            ".wav ou .mp3") from exc  # fmt: skip
    finally:
        caminho.unlink(missing_ok=True)
    return destino


@router.post("/projetos/{slug}/audios", status_code=201)
def enviar_audio(slug: str, audio: UploadFile = File(...)) -> dict[str, Any]:
    """Gravação de fala enviada pelo painel (arquivo ou microfone): entra no depósito como
    áudio do dono e devolve o código para usar em `gravacao_artifact` (apresentador) ou
    `audio_novo_artifact` (fala nova do modelar). Já traz a conferência grátis da gravação
    (abafada, ruído, curta); o aviso não bloqueia."""
    from fabrica import procedencia
    from fabrica.media import audio as m_audio
    from fabrica.media import limpeza_voz

    sufixo = Path(audio.filename or "").suffix.lower()
    if sufixo in _DO_NAVEGADOR:
        with tempfile.NamedTemporaryFile(delete=False, suffix=sufixo) as h:
            caminho = Path(h.name)
            escrito = 0
            while bloco := audio.file.read(1024 * 1024):
                escrito += len(bloco)
                if escrito > 200 * 1024 * 1024:
                    h.close()
                    caminho.unlink(missing_ok=True)
                    raise HTTPException(413, "gravação maior que 200 MB: divida em partes de até 10 minutos")
                h.write(bloco)
        caminho = _para_wav(caminho)
    else:
        caminho = _receber_audio(audio)
    try:
        try:
            duracao = float(m_audio.duracao(caminho))
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(400, "este arquivo não parece ser áudio; mande .wav, .mp3 ou .m4a") from exc
        if duracao <= 0:
            raise HTTPException(400, "a gravação está vazia; grave de novo")
        try:
            conferencia = limpeza_voz.conferir_gravacao(caminho)
        except Exception:  # noqa: BLE001  (a conferência é um aviso; nunca impede o envio)
            conferencia = {"avisos": [], "aviso": None}
        with session_scope() as session:
            try:
                project = services.get_project(session, slug)
            except services.ServiceError as exc:
                raise HTTPException(404, str(exc)) from exc
            artefato = artifacts.put_file(session, caminho, kind="audio")
            procedencia.registrar_envio(session, artefato, project.id, de="painel")
            return {"artefato_id": artefato.id, "url": f"/api/artefatos/{artefato.id}",
                    "duracao_s": round(duracao, 2), "aviso": conferencia.get("aviso"),
                    "avisos": conferencia.get("avisos") or []}  # fmt: skip
    finally:
        caminho.unlink(missing_ok=True)


@router.post("/personagens/{character_id}/voz/converter")
def converter_gravacao(character_id: str, audio: UploadFile = File(...), so_estimar: bool = Form(False),
                       teto_placa_usd: float | None = Form(None), provedor: str | None = Form(None),
                       idioma: str = Form("pt")) -> dict[str, Any]:  # fmt: skip
    """Narração a partir de uma gravação (o caminho aprovado): a fala gravada vira a voz do
    personagem. Sempre devolve a conferência grátis (abafada, ruído, curta) e o custo previsto;
    com so_estimar, só isso (nada é criado nem cobrado)."""
    from fabrica import catalog, engine

    caminho = _receber_audio(audio)
    try:
        with session_scope() as session:
            character = session.get(Character, character_id)
            if character is None:
                raise HTTPException(404, f"personagem {character_id} não existe")
            try:
                previa = placa_voz.estimar_gravacao(session, character, caminho, teto_placa_usd=teto_placa_usd,
                                                    provedor=provedor)  # fmt: skip
                if so_estimar:
                    return previa | {"criado": False}
                job = placa_voz.criar_da_gravacao(session, character, caminho, teto_placa_usd=teto_placa_usd,
                                                  provedor=provedor, idioma=idioma)  # fmt: skip
                job_id = job.id
            except (services.ServiceError, engine.EngineError, catalog.CatalogError, ValueError) as exc:
                raise HTTPException(400, str(exc)) from exc
    finally:
        caminho.unlink(missing_ok=True)
    from fabrica.api import runner

    runner.submit(job_id)
    return previa | {"criado": True, "trabalho": job_id,
                     "resultado": f"saídas audio e transcricao da tarefa voz/converter do trabalho {job_id}"}  # fmt: skip


@router.post("/personagens/{character_id}/voz/escolher")
def escolher_voz(character_id: str, pedido: PedidoEscolherVoz) -> dict[str, Any]:
    """Troca a voz fixa por uma das finalistas."""
    with session_scope() as session:
        character = session.get(Character, character_id)
        if character is None:
            raise HTTPException(404, f"personagem {character_id} não existe")
        try:
            return placa_voz.escolher_finalista(session, character, pedido.amostra)
        except services.ServiceError as exc:
            raise HTTPException(400, str(exc)) from exc


class PedidoEstimativa(BaseModel):
    fonte_id: str
    tomadas: list[int] | None = None
    ate_segundo: float | None = None
    teto_placa_usd: float | None = None
    camadas: bool = False
    personagem_id: str | None = None  # para mostrar o aviso de qualidade da voz dele


@router.post("/placa/estimar")
def estimar_placa(pedido: PedidoEstimativa) -> dict[str, Any]:
    from fabrica.recipes import select_shots

    with session_scope() as session:
        source = session.get(Source, pedido.fonte_id)
        if source is None:
            raise HTTPException(404, f"fonte {pedido.fonte_id} não existe")
        params = {k: v for k, v in (("tomadas", pedido.tomadas), ("ate_segundo", pedido.ate_segundo))
                  if v is not None}  # fmt: skip
        try:
            duracoes = [s.end - s.start for s in select_shots(list(source.shots), params)]
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        aviso_voz = placa_voz.aviso_da_amostra(session, pedido.personagem_id)
    usd_brl = get_settings().usd_brl
    niveis = {}
    for nome in custo.NIVEIS:
        est = custo.estimar(duracoes, nome, usd_brl=usd_brl, teto_usd=pedido.teto_placa_usd,
                            camadas=pedido.camadas and nome == "maximo")  # fmt: skip
        img = custo.imagem_base(len(duracoes), nome, usd_brl=usd_brl)
        niveis[nome] = est.como_dict() | {"texto": est.texto(), "imagem_base": img,
                                          "total_minimo_brl": round(est.brl + img["minimo_brl"], 2),
                                          "total_pior_caso_brl": round(est.brl + img["pior_caso_brl"], 2)}  # fmt: skip
    return {"tomadas": len(duracoes), "segundos_video": round(sum(duracoes), 2), "niveis": niveis,
            "aviso": "Placa + imagens-base (uma por tomada, paga uma vez, pelo laço de qualidade); o "
            "previsto é 🧮 (tempo medido × preço da hora) e o teto é o máximo que a fábrica deixa "
            "gastar.", **({"aviso_voz": aviso_voz} if aviso_voz else {})}  # fmt: skip


def _api_da_conta() -> Any:
    """A conta do RunPod de verdade (trocada nos testes pela de mentira)."""
    from fabrica.placa.sessao import ApiRunPodHttp

    return ApiRunPodHttp(get_settings().secret("runpod_api_key"))


@router.get("/placa/estado")
def estado_da_placa() -> dict[str, Any]:
    from fabrica.placa.sessao import estado_da_conta

    return estado_da_conta(_api_da_conta())


@router.post("/placa/limpar")
def limpar_placa() -> dict[str, Any]:
    from fabrica.placa.sessao import limpar_sobras

    api = _api_da_conta()
    if not api.tem_chave():
        raise HTTPException(400, "falta a chave RUNPOD_API_KEY no arquivo .env")
    r = limpar_sobras(api)
    if r["restam"]:
        r["o_que_fazer"] = "ainda aparecem na conta: tente de novo em 1 minuto ou apague no site do RunPod"
    return r


@router.get("/trabalhos/{job_id}/mencoes")
def mencoes_do_trabalho(job_id: str) -> dict[str, Any]:
    with session_scope() as session:
        job = session.get(Job, job_id)
        if job is None:
            raise HTTPException(404, f"trabalho {job_id} não existe")
        tarefa = next((t for t in job.tasks if t.key == "fonte/mencoes"), None)
        if tarefa is None or tarefa.last_good_attempt is None:
            return {"pronto": False, "mencoes": [],
                    "motivo": "este trabalho não pediu revisão de menções ou ainda não chegou lá"}  # fmt: skip
        artefato = session.get(Artifact, tarefa.last_good_attempt.outputs.get("mencoes", ""))
        dados = json.loads(artifacts.local_path(artefato).read_text(encoding="utf-8")) if artefato else {}
        return {"pronto": True, "aprovado": bool(tarefa.approved),
                "aprovar": f"POST /api/trabalhos/{job_id}/aprovar com a tarefa fonte/mencoes",
                **dados}  # fmt: skip

# ruff: noqa: E501  (chamadas e textos ao fundador ficam numa linha só; fmt: skip nos blocos)
"""Narração pela voz ABERTA na placa alugada: VoxCPM2 (openbmb/VoxCPM2, Apache-2.0).

O que passou na prova 22 (P3a, dados/insumos/prova22/medidas_p3a.json): VoxCPM2 em português do
Brasil sem rouquidão, 0% de palavras erradas no Whisper, ≈ US$ 0,007 por minuto de áudio numa A40
de US$ 0,59/h. A receita de voz de personagem que funcionou:
1. desenhar a voz pela DESCRIÇÃO em texto e gerar 3 a 5 tomadas de uma fala de referência;
2. medir a limpeza de cada uma nesta máquina (grátis, `fabrica.media.limpeza_voz`) e fixar a
   mais limpa como a voz do personagem (`bible.voz.amostra`);
3. daí em diante CLONAR sempre dessa referência: a voz fica a mesma em todo vídeo.

Regras da placa (as mesmas da `modelar`, `fabrica/placa/fluxo.py`):
- UMA sessão para a fila inteira de textos (`narrar_varios`): ligar a placa custa minutos fixos
  (≈ 8 min medidos/estimados abaixo), então em lote a narração sai a centavos; sozinha, não;
- estimativa ANTES de ligar, teto obrigatório, a máquina é apagada sempre;
- cada áudio é baixado assim que fica pronto e guardado num cache local: se a sessão cair no meio,
  tentar de novo NÃO paga outra vez o que já foi falado.
Tempo por palavra: o VoxCPM2 não devolve. A fábrica fala frase a frase (até 300 letras por vez),
MEDE o começo e o fim de cada frase e distribui as palavras dentro dela pelo tamanho: os tempos
saem "estimados" (rótulo no JSON), bem mais perto do real que dividir o áudio inteiro.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fabrica.media import audio, limpeza_voz
from fabrica.placa import PASTA_MAQUINA
from fabrica.placa.custo import CALCULADO, ESTIMADO, MEDIDO, Medida, teto_sugerido
from fabrica.placa.sessao import ErroPlaca, Limites, Maquina, Sessao, W

MODELO = "VoxCPM2 (openbmb/VoxCPM2, Apache-2.0), placa alugada no RunPod"
VERSAO = "voxcpm2 · cfg 2.0 · 10 passos · sem filtro de ruído"
CFG, PASSOS = 2.0, 10  # prova 22 (tts22.py)
PAUSA_S = 0.15  # respiro entre frases faladas em separado
PEDACO_MAX = 300  # letras por chamada: as falas da prova tinham 150 a 290 letras numa chamada só
TOMADAS_PADRAO, TOMADAS_MIN, TOMADAS_MAX = 3, 1, 5
SEMENTE_DESENHO = 100  # prova 22: vox_ref usou torch.manual_seed(100 + k)
SCRIPTS = ("tts_setup.sh", "tts.sh", "tts_run.py")
# Fala de referência da prova 22 (~17 s): neutra, com pergunta, explicação e chamada.
TEXTO_REFERENCIA = (
    "Oi, tudo bem? Hoje eu quero te contar uma coisa que aprendi no consultório. A maioria das "
    "pessoas acha que cuidar da saúde é complicado, mas não é. Pequenos hábitos, todo dia, fazem "
    "uma diferença enorme. E o melhor: você pode começar agora mesmo, sem gastar quase nada."
)
# A40 primeiro (passou na prova 22, US$ 0,59/h); a 4090 comunitária não respondeu ao exec lá.
PLACAS = ("NVIDIA A40", "NVIDIA RTX A6000", "NVIDIA L40S", "NVIDIA L40", "NVIDIA GeForce RTX 4090",
          "NVIDIA GeForce RTX 5090")  # fmt: skip
PLACA_REFERENCIA = "NVIDIA A40"
USD_POR_HORA_MAX = 1.0  # a voz usa ~6 GB de placa: não vale pagar placa grande

PRECO_REFERENCIA_H = Medida(0.59, MEDIDO, "RunPod SECURE, A40, preço pago na prova 22 (11/12/2026)")
LIGAR_MIN = Medida((121 + 43) / 60, MEDIDO, "prova 22 (A40): a máquina respondeu em 121 s e passou no teste de saúde em 43 s")
INSTALAR_MIN = Medida(3.0, ESTIMADO, "prova 22: o ambiente do VoxCPM2 ficou pronto ~2 min depois da saúde (junto com outros 5 em paralelo); com folga")
CARGA_MIN = Medida(118.2 / 60, MEDIDO, "prova 22: 1ª carga do VoxCPM2 em 118 s (42 s na 2ª)")
RTF_CLONE = Medida(0.706, MEDIDO, "prova 22 (A40): 0,706 s de placa por s de fala, clonando a referência")
RTF_DESENHO = Medida(0.655, MEDIDO, "prova 22 (A40): 0,655 s de placa por s de fala, voz pela descrição")
BAIXAR_MIN_POR_FALA = Medida(0.15, ESTIMADO, "envio do texto e download do áudio pelo exec do RunPod")
APAGAR_MIN = Medida(0.5, ESTIMADO, "apagar a máquina e conferir que sobrou zero")
CARACTERES_POR_SEGUNDO = Medida(14.0, ESTIMADO, "fala em português: ~14 letras por segundo (a mesma conta do gemini-voz)")


# ---------------------------------------------------------------- pedido


@dataclass(frozen=True)
class Voz:
    """Referência fixa do personagem (clonar) OU descrição em texto (desenhar)."""

    referencia: Path | None = None
    referencia_texto: str = ""  # transcrição da referência: com ela, a "clonagem completa"
    descricao: str = ""

    @property
    def modo(self) -> str:
        return "clone" if self.referencia is not None else "desenho"

    def conferir(self) -> None:
        if self.referencia is None and not self.descricao.strip():
            raise ValueError("diga qual voz: a amostra fixa do personagem ou uma descrição da voz")


@dataclass(frozen=True)
class Fala:
    nome: str
    texto: str
    voz: Voz
    semente: int = 42


@dataclass
class ResultadoNarracao:
    audios: dict[str, Path]  # nome -> WAV 44,1 kHz mono (formato comum da fábrica)
    pedacos: dict[str, list[dict[str, Any]]]  # nome -> [{texto, inicio, fim}] medidos na geração
    relatorio: dict[str, Any] = field(default_factory=dict)
    sessao: Sessao | None = None


def segundos_previstos(texto: str) -> float:
    return max(1.0, len(" ".join(texto.split())) / CARACTERES_POR_SEGUNDO.valor)


def _sha(*partes: bytes | str) -> str:
    h = hashlib.sha256()
    for p in partes:
        h.update(p if isinstance(p, bytes) else p.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:32]


# ---------------------------------------------------------------- estimativa


def estimar(segundos_clone: float = 0.0, segundos_desenho: float = 0.0, falas: int = 1, *,
            placa: str = PLACA_REFERENCIA, usd_por_hora: float | None = None, usd_brl: float = 5.70,
            teto_usd: float | None = None) -> dict[str, Any]:  # fmt: skip
    """Custo previsto de UMA sessão de voz na placa, ANTES de ligar, com as marcas 📊/🧮/💭."""
    preco = float(usd_por_hora if usd_por_hora is not None else PRECO_REFERENCIA_H.valor)
    itens: list[dict[str, Any]] = [
        {"o_que": "ligar a placa e testar a saúde", "minutos": round(LIGAR_MIN.valor, 2), "marca": LIGAR_MIN.marca, "fonte": LIGAR_MIN.fonte},
        {"o_que": "instalar a voz aberta (VoxCPM2)", "minutos": INSTALAR_MIN.valor, "marca": INSTALAR_MIN.marca, "fonte": INSTALAR_MIN.fonte},
        {"o_que": "carregar o modelo (uma vez para a fila inteira)", "minutos": round(CARGA_MIN.valor, 2), "marca": CARGA_MIN.marca, "fonte": CARGA_MIN.fonte},
    ]  # fmt: skip
    if segundos_clone > 0:
        itens.append({"o_que": f"falar {segundos_clone:.0f} s com a voz fixa do personagem", "minutos": round(RTF_CLONE.valor * segundos_clone / 60, 2), "marca": CALCULADO, "fonte": RTF_CLONE.fonte})
    if segundos_desenho > 0:
        itens.append({"o_que": f"falar {segundos_desenho:.0f} s com a voz pela descrição", "minutos": round(RTF_DESENHO.valor * segundos_desenho / 60, 2), "marca": CALCULADO, "fonte": RTF_DESENHO.fonte})
    itens += [
        {"o_que": f"baixar {falas} áudio(s)", "minutos": round(BAIXAR_MIN_POR_FALA.valor * falas, 2), "marca": BAIXAR_MIN_POR_FALA.marca, "fonte": BAIXAR_MIN_POR_FALA.fonte},
        {"o_que": "apagar a placa", "minutos": APAGAR_MIN.valor, "marca": APAGAR_MIN.marca, "fonte": APAGAR_MIN.fonte},
    ]  # fmt: skip
    minutos = sum(i["minutos"] for i in itens)
    usd = minutos / 60 * preco
    audio_s = segundos_clone + segundos_desenho
    fixo_usd = (LIGAR_MIN.valor + INSTALAR_MIN.valor + CARGA_MIN.valor + APAGAR_MIN.valor) / 60 * preco
    por_min_usd = RTF_CLONE.valor * preco / 60
    teto = float(teto_usd) if teto_usd else teto_sugerido(usd)

    def br(v: float) -> str:
        return f"{v:.2f}".replace(".", ",")

    brl = round(usd * usd_brl, 2)
    brl_min = round(brl / (audio_s / 60), 2) if audio_s > 0 else None
    texto = (
        f"Voz aberta na placa: {CALCULADO} cerca de R$ {br(brl)} para {audio_s:.0f} s de fala "
        f"({minutos:.0f} min de {placa.replace('NVIDIA ', '')} a US$ {br(preco)}/h). Ligar a placa "
        f"custa ~R$ {br(fixo_usd * usd_brl)} fixos por sessão; cada minuto de fala a mais custa "
        f"~R$ {br(por_min_usd * usd_brl)}. Compensa juntar várias narrações numa sessão (lote). "
        f"Teto da sessão: US$ {br(teto)}; a placa é apagada antes de passar dele."
    )
    return {
        "modelo": MODELO, "placa": placa, "usd_por_hora": preco, "falas": falas,
        "segundos_audio": round(audio_s, 1), "minutos_placa": round(minutos, 2),
        "previsto_usd": round(usd, 4), "previsto_brl": brl, "brl_por_minuto_de_fala": brl_min,
        "fixo_por_sessao_usd": round(fixo_usd, 4), "usd_por_minuto_de_fala_a_mais": round(por_min_usd, 5),
        "teto_usd": round(teto, 2), "marca": CALCULADO, "itens": itens, "texto": texto,
        "como_ler": f"{CALCULADO} = minutos de placa previstos × US$ {preco:.2f}/h. Cada parcela diz se o tempo foi medido (📊) ou é palpite (💭).",
    }  # fmt: skip


def estimar_falas(falas: list[Fala], **kw: Any) -> dict[str, Any]:
    clone = sum(segundos_previstos(f.texto) for f in falas if f.voz.modo == "clone")
    desenho = sum(segundos_previstos(f.texto) for f in falas if f.voz.modo == "desenho")
    return estimar(clone, desenho, len(falas), **kw)


def limites(teto_usd: float, nome: str, *, prazo_max_min: float = 45, espera_placa_min: float = 15) -> Limites:
    """Limites da sessão de voz: placas baratas, disco do contêiner (o teste de saúde pede 60 GB livres)."""
    return Limites(teto_usd=teto_usd, prazo_max_min=prazo_max_min, espera_placa_min=espera_placa_min,
                   placas=PLACAS, usd_por_hora_max=USD_POR_HORA_MAX, disco_gb=80, ram_min_gb=24,
                   nome=nome)  # fmt: skip


# ---------------------------------------------------------------- a sessão


def _preparar_referencias(falas: list[Fala], prep: Path) -> dict[str, tuple[Path, str]]:
    """Cada referência diferente vira um WAV mono 44,1 kHz: sha -> (arquivo local, caminho na placa)."""
    refs: dict[str, tuple[Path, str]] = {}
    for f in falas:
        if f.voz.referencia is None:
            continue
        sha = _sha(f.voz.referencia.read_bytes())[:16]
        if sha not in refs:
            local = audio.para_wav(f.voz.referencia, prep / f"voz_{sha}.wav")
            refs[sha] = (local, f"in/voz_{sha}.wav")
    return refs


def _chave(f: Fala, rotulo: str) -> str:
    ref = f.voz.referencia.read_bytes() if f.voz.referencia is not None else b""
    return _sha(rotulo, VERSAO, " ".join(f.texto.split()), ref, f.voz.referencia_texto, f.voz.descricao, str(f.semente))


class _Narrador:
    def __init__(self, falas: list[Fala], *, pasta: Path, cache: Path,
                 abrir_sessao: Callable[[float], Sessao], avisar: Callable[[str], None] | None,
                 rotulo_cache: str) -> None:  # fmt: skip
        nomes = [f.nome for f in falas]
        if len(set(nomes)) != len(nomes):
            raise ValueError("duas falas com o mesmo nome na mesma fila")
        for f in falas:
            if not f.texto.strip():
                raise ValueError(f"a fala {f.nome} não tem texto")
            f.voz.conferir()
        self.falas, self.pasta, self.cache = falas, pasta, cache
        self.abrir_sessao = abrir_sessao
        self.avisar = avisar or (lambda _t: None)
        self.rotulo = rotulo_cache
        self.relatorio: dict[str, Any] = {"falas": {}, "eventos": [], "modelo": MODELO, "versao": VERSAO}
        self.sessao: Sessao | None = None
        self.chaves = {f.nome: _chave(f, rotulo_cache) for f in falas}

    def _evento(self, texto: str) -> None:
        self.relatorio["eventos"].append(texto)
        self.avisar(texto)

    def _wav(self, nome: str) -> Path:
        return self.cache / f"{self.chaves[nome]}.wav"

    def _json(self, nome: str) -> Path:
        return self.cache / f"{self.chaves[nome]}.json"

    def pendentes(self) -> list[Fala]:
        return [f for f in self.falas if not (self._wav(f.nome).is_file() and self._json(f.nome).is_file())]

    def _previstos(self, pend: list[Fala]) -> Callable[[str], float]:
        est = estimar_falas(pend)

        def previstos(_placa: str) -> float:
            return float(est["minutos_placa"])

        return previstos

    def _sessao(self, pend: list[Fala]) -> None:
        previstos = self._previstos(pend)
        s = self.abrir_sessao(previstos(PLACA_REFERENCIA))
        s.lim.minutos_previstos = previstos
        self.sessao = s
        prep = self.pasta / "prep"
        prep.mkdir(parents=True, exist_ok=True)
        refs = _preparar_referencias(pend, prep)
        por_maquina = {self.chaves[f.nome][:16]: f for f in pend}
        fila = {"itens": []}
        for mnome, f in por_maquina.items():
            item: dict[str, Any] = {"nome": mnome, "pedacos": audio.dividir_texto(f.texto, PEDACO_MAX),
                                    "modo": f.voz.modo, "semente": f.semente, "cfg": CFG, "passos": PASSOS,
                                    "pausa_s": PAUSA_S}  # fmt: skip
            if f.voz.referencia is not None:
                item["ref"] = refs[_sha(f.voz.referencia.read_bytes())[:16]][1]
                item["ref_texto"] = " ".join(f.voz.referencia_texto.split())
            else:
                item["descricao"] = " ".join(f.voz.descricao.split())
            fila["itens"].append(item)
        arquivo_fila = prep / "tts_fila.json"
        arquivo_fila.write_text(json.dumps(fila, ensure_ascii=False, indent=1), encoding="utf-8")
        with s:
            m = s.abrir()
            self.relatorio["placa"] = s.atual.placa if s.atual else PLACA_REFERENCIA
            for nome in SCRIPTS:
                m.enviar(PASTA_MAQUINA / nome, f"{W}/{nome}")
            m.rodar(f"sed -i 's/\\r$//' {W}/tts_setup.sh {W}/tts.sh {W}/tts_run.py")
            m.rodar(f"cd {W} && (nohup bash {W}/tts_setup.sh > {W}/tts_setup.out 2>&1 &)")
            for local, remoto in refs.values():
                m.enviar(local, f"{W}/{remoto}")
            m.enviar(arquivo_fila, f"{W}/in/tts_fila.json")
            m.rodar(f"cd {W} && mkdir -p out log && (nohup bash {W}/tts.sh in/tts_fila.json > {W}/tts.out 2>&1 &)")
            self._acompanhar(s, m, por_maquina, previstos(PLACA_REFERENCIA))

    def _acompanhar(self, s: Sessao, m: Maquina, por_maquina: dict[str, Fala], previsto_min: float) -> None:
        """Baixa cada áudio assim que aparece no progresso; para no fim da fila, no prazo ou no teto."""
        feitos: set[str] = set()
        t0 = s.relogio()
        limite_min = previsto_min * 2 + 10
        self.cache.mkdir(parents=True, exist_ok=True)
        while True:
            fim = m.ler(f"{W}/out/TTS_FIM")
            for linha in m.ler(f"{W}/out/progresso.txt").splitlines():
                partes = linha.split()
                if len(partes) != 2 or partes[0] in feitos or partes[0] not in por_maquina:
                    continue
                mnome, rc = partes
                feitos.add(mnome)
                f = por_maquina[mnome]
                if rc != "0":
                    erro = m.ler(f"{W}/out/{mnome}.erro")[-300:]
                    self._evento(f"fala {f.nome}: falhou na placa ({erro.strip() or 'sem detalhe'})")
                    continue
                tmp_w = self._wav(f.nome).with_suffix(".wav.parcial")
                tmp_j = self._json(f.nome).with_suffix(".json.parcial")
                if m.baixar(f"{W}/out/{mnome}.wav", tmp_w) and m.baixar(f"{W}/out/{mnome}.json", tmp_j):
                    tmp_j.replace(self._json(f.nome))
                    tmp_w.replace(self._wav(f.nome))  # baixado inteiro: só agora vale como cache
                    self._evento(f"fala {f.nome}: pronta e guardada")
                else:
                    self._evento(f"fala {f.nome}: o áudio não apareceu na placa")
            if fim:
                if "ambiente_da_voz_falhou" in fim:
                    detalhe = m.ler(f"{W}/TTS_FALHOU")[-600:]
                    raise ErroPlaca("a voz aberta (VoxCPM2) não instalou na placa: " + (detalhe.strip() or "sem detalhe"))
                return
            if (s.relogio() - t0) / 60 > limite_min or s.restante_min() < 1.5:
                self._evento("a fila de falas não terminou no prazo/teto da sessão")
                return
            s.dormir(15)

    def rodar(self) -> ResultadoNarracao:
        pend = self.pendentes()
        self.relatorio["reaproveitado_do_cache"] = len(self.falas) - len(pend)
        erro: Exception | None = None
        if pend:
            try:
                self._sessao(pend)
            except Exception as exc:  # noqa: BLE001 - a sessão já foi fechada pelo `with`
                erro = exc
        faltando = [f.nome for f in self.pendentes()]
        if erro is not None or faltando:
            motivo = str(erro) if erro is not None else f"faltam as falas {', '.join(faltando)}"
            raise ErroPlaca(
                f"a sessão de voz não terminou tudo: {motivo}. O que já foi falado ficou guardado: "
                "tentar de novo não paga essas falas outra vez."
            ) from erro
        audios: dict[str, Path] = {}
        pedacos: dict[str, list[dict[str, Any]]] = {}
        saida = self.pasta / "saida"
        saida.mkdir(parents=True, exist_ok=True)
        for f in self.falas:
            dados = json.loads(self._json(f.nome).read_text(encoding="utf-8"))
            audios[f.nome] = audio.para_wav(self._wav(f.nome), saida / f"{f.nome}.wav")
            pedacos[f.nome] = list(dados.get("pedacos") or [])
            self.relatorio["falas"][f.nome] = {
                "modo": f.voz.modo, "duracao_s": dados.get("duracao_s"),
                "segundos_geracao": dados.get("segundos_geracao"), "semente": f.semente,
            }  # fmt: skip
        return ResultadoNarracao(audios=audios, pedacos=pedacos, relatorio=self.relatorio, sessao=self.sessao)


def narrar_varios(falas: list[Fala], *, pasta: Path, cache: Path, abrir_sessao: Callable[[float], Sessao],
                  avisar: Callable[[str], None] | None = None, rotulo_cache: str = "real",
                  narrador: list[_Narrador] | None = None) -> ResultadoNarracao:  # fmt: skip
    """Fala uma fila de textos numa sessão SÓ (lote). `abrir_sessao(previsto_min)` devolve a
    `Sessao` com teto e prazo; o que já está no cache não liga placa nenhuma.

    `narrador` (opcional, lista vazia): recebe o objeto da execução, para quem chama ler a
    sessão e o relatório mesmo quando a execução levanta (conta do gasto parcial).
    """
    n = _Narrador(falas, pasta=pasta, cache=cache, abrir_sessao=abrir_sessao, avisar=avisar,
                  rotulo_cache=rotulo_cache)  # fmt: skip
    if narrador is not None:
        narrador.append(n)
    return n.rodar()


def transcricao_estimada(texto_pedacos: list[dict[str, Any]], *, duracao_total: float, idioma: str) -> dict[str, Any]:
    """JSON de transcrição no formato do whisper-local: frases com tempo MEDIDO na geração e
    palavras distribuídas dentro de cada frase (tempos "estimados")."""
    palavras: list[dict[str, Any]] = []
    for p in texto_pedacos:
        palavras += audio.palavras_estimadas(str(p.get("texto") or ""), float(p.get("inicio") or 0), float(p.get("fim") or 0))
    return audio.montar_transcricao(
        palavras, duracao_total=duracao_total, idioma=idioma, tempos="estimados",
        fonte="estimados pela fábrica: começo e fim de cada frase medidos na geração; as palavras divididas pelo tamanho dentro da frase",
    )  # fmt: skip


# ---------------------------------------------------------------- desenhar a voz do personagem


@dataclass
class ResultadoDesenho:
    tomadas: dict[str, Path]
    medidas: dict[str, dict[str, Any]]
    melhor: str
    referencia_texto: str
    descricao: str
    relatorio: dict[str, Any] = field(default_factory=dict)
    sessao: Sessao | None = None


def falas_do_desenho(descricao: str, *, tomadas: int = TOMADAS_PADRAO, texto: str = TEXTO_REFERENCIA,
                     semente: int = SEMENTE_DESENHO) -> list[Fala]:  # fmt: skip
    if not descricao.strip():
        raise ValueError("descreva a voz (ex.: 'mulher brasileira de 30 anos, voz clara e calorosa, gravação limpa de estúdio')")
    if not TOMADAS_MIN <= int(tomadas) <= TOMADAS_MAX:
        raise ValueError(f"tomadas de referência: de {TOMADAS_MIN} a {TOMADAS_MAX} (padrão {TOMADAS_PADRAO})")
    voz = Voz(descricao=descricao)
    return [Fala(nome=f"tomada_{k}", texto=texto, voz=voz, semente=semente + k) for k in range(1, int(tomadas) + 1)]


def desenhar_voz(descricao: str, *, pasta: Path, cache: Path, abrir_sessao: Callable[[float], Sessao],
                 tomadas: int = TOMADAS_PADRAO, texto: str = TEXTO_REFERENCIA, semente: int = SEMENTE_DESENHO,
                 avisar: Callable[[str], None] | None = None, rotulo_cache: str = "real",
                 medir: Callable[[Path], dict[str, Any]] = limpeza_voz.medir,
                 narrador: list[_Narrador] | None = None) -> ResultadoDesenho:  # fmt: skip
    """Descrição → N tomadas da fala de referência (uma sessão) → medida de limpeza local e
    grátis de cada uma → a mais limpa (maior CPPS, banda >= 7 kHz) vira a referência fixa."""
    falas = falas_do_desenho(descricao, tomadas=tomadas, texto=texto, semente=semente)
    r = narrar_varios(falas, pasta=pasta, cache=cache, abrir_sessao=abrir_sessao, avisar=avisar,
                      rotulo_cache=rotulo_cache, narrador=narrador)  # fmt: skip
    medidas = {nome: medir(caminho) for nome, caminho in r.audios.items()}
    melhor = limpeza_voz.escolher_mais_limpa(medidas) or falas[0].nome
    rel = r.relatorio | {"medidas": medidas, "melhor": melhor,
                         "escolha": "maior limpeza (CPPS), entre as de banda útil >= 7 kHz quando há"}  # fmt: skip
    return ResultadoDesenho(tomadas=r.audios, medidas=medidas, melhor=melhor, referencia_texto=texto,
                            descricao=descricao, relatorio=rel, sessao=r.sessao)  # fmt: skip

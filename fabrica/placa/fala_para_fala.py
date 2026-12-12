# ruff: noqa: E501  (chamadas e textos ao fundador ficam numa linha só; fmt: skip nos blocos)
"""Narração a partir de uma GRAVAÇÃO (fala para fala): o caminho aprovado pelo ouvido do dono.

No teste cego de 11/12/2026 o dono ouviu as vozes da prova 22: a troca de voz (Seed-VC 44 kHz, áudio
feito a partir de outro áudio) foi "o único bom, mais realista"; todas as vozes criadas do texto
(VoxCPM2, Qwen3, ZONOS e até o ElevenLabs) ficaram "muito abaixo". Então a narração de verdade é:
1. uma pessoa grava a fala no celular (ritmo, emoção e respiração humanos);
2. a fábrica confere a gravação de graça (abafada, ruído, curta: `limpeza_voz.conferir_gravacao`);
3. numa placa alugada, o Seed-VC 44 kHz (os mesmos argumentos da troca de voz da `modelar`,
   `maquina/voz.sh`) troca só o TIMBRE pela voz-alvo do personagem. A duração fica idêntica, então
   os tempos de palavra da transcrição da gravação (Whisper local, `audio.transcribe`) valem para
   o áudio convertido: a legenda das receitas de loja funciona sem transcrever de novo.

A voz-alvo é a amostra fixa do personagem (`bible.voz.amostra`): uma gravação limpa ou a voz
desenhada pela fábrica (`narracao.desenhar_voz`), que serve só de TIMBRE; a naturalidade vem da
gravação de origem. Também serve encadeado: qualquer voz de texto → esta troca (opção candidata,
ainda não provada no ouvido).

Regras da placa (as mesmas da `modelar` e da narração): uma sessão para a fila inteira (lote),
estimativa antes, teto, apagar sempre, cada áudio baixado e guardado no cache assim que fica pronto.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fabrica.media import audio
from fabrica.placa import PASTA_MAQUINA, custo, narracao
from fabrica.placa.custo import CALCULADO, ESTIMADO, Medida, teto_sugerido
from fabrica.placa.sessao import ErroPlaca, Maquina, Sessao, W

MODELO = "Seed-VC v1 44 kHz (tom automático, 50 passos, cfg 0,5), placa alugada no RunPod"
# A mesma versão da troca de voz da modelar (fluxo.VERSAO_VOZ): mudar lá muda aqui.
VERSAO = "seed-vc v1 · 44 kHz · tom automático · 50 passos · cfg 0.5"
SCRIPTS = ("vc_setup.sh", "voz.sh", "vc_run.py")
INSTALAR_MIN = Medida(3.0, ESTIMADO, "prova 22: o ambiente do Seed-VC ficou pronto ~2 min depois da saúde (junto com outros 5 em paralelo); com folga")


@dataclass(frozen=True)
class Conversao:
    nome: str
    gravacao: Path  # a fala gravada (ou a voz de texto, no encadeado)
    alvo: Path  # a voz-alvo do personagem (timbre)


@dataclass
class ResultadoConversao:
    audios: dict[str, Path]  # nome -> WAV 44,1 kHz mono, mesma duração da gravação
    relatorio: dict[str, Any] = field(default_factory=dict)
    sessao: Sessao | None = None


def _sha(*partes: bytes | str) -> str:
    h = hashlib.sha256()
    for p in partes:
        h.update(p if isinstance(p, bytes) else p.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:32]


def estimar(segundos: float, conversoes: int = 1, *, placa: str = narracao.PLACA_REFERENCIA,
            usd_por_hora: float | None = None, usd_brl: float = 5.70, teto_usd: float | None = None) -> dict[str, Any]:  # fmt: skip
    """Custo previsto de UMA sessão de troca de voz, ANTES de ligar, com as marcas 📊/🧮/💭."""
    preco = float(usd_por_hora if usd_por_hora is not None else narracao.PRECO_REFERENCIA_H.valor)
    L, A, B = narracao.LIGAR_MIN, narracao.APAGAR_MIN, narracao.BAIXAR_MIN_POR_FALA
    itens = [
        {"o_que": "ligar a placa e testar a saúde", "minutos": round(L.valor, 2), "marca": L.marca, "fonte": L.fonte},
        {"o_que": "instalar a troca de voz (Seed-VC)", "minutos": INSTALAR_MIN.valor, "marca": INSTALAR_MIN.marca, "fonte": INSTALAR_MIN.fonte},
        {"o_que": f"trocar a voz de {segundos:.0f} s de gravação", "minutos": round(custo.VOZ_S_POR_S.valor * segundos / 60, 2), "marca": CALCULADO, "fonte": custo.VOZ_S_POR_S.fonte},
        {"o_que": f"enviar e baixar {conversoes} áudio(s)", "minutos": round(B.valor * conversoes, 2), "marca": B.marca, "fonte": B.fonte},
        {"o_que": "apagar a placa", "minutos": A.valor, "marca": A.marca, "fonte": A.fonte},
    ]  # fmt: skip
    minutos = sum(i["minutos"] for i in itens)
    usd = minutos / 60 * preco
    fixo = (L.valor + INSTALAR_MIN.valor + A.valor) / 60 * preco
    por_min = custo.VOZ_S_POR_S.valor * preco / 60  # US$ por minuto de gravação
    teto = float(teto_usd) if teto_usd else teto_sugerido(usd)
    brl = round(usd * usd_brl, 2)

    def br(v: float) -> str:
        return f"{v:.2f}".replace(".", ",")

    texto = (
        f"Narração da gravação na voz do personagem: {CALCULADO} cerca de R$ {br(brl)} para {segundos:.0f} s "
        f"({minutos:.0f} min de {placa.replace('NVIDIA ', '')} a US$ {br(preco)}/h). Ligar a placa custa "
        f"~R$ {br(fixo * usd_brl)} fixos por sessão; cada minuto de gravação a mais custa ~R$ {br(por_min * usd_brl)}. "
        f"Compensa juntar várias gravações numa sessão. Teto: US$ {br(teto)}; a placa é apagada antes de passar dele."
    )
    return {"modelo": MODELO, "placa": placa, "usd_por_hora": preco, "conversoes": conversoes,
            "segundos_audio": round(segundos, 1), "minutos_placa": round(minutos, 2), "previsto_usd": round(usd, 4),
            "previsto_brl": brl, "brl_por_minuto_de_fala": round(brl / (segundos / 60), 2) if segundos > 0 else None,
            "fixo_por_sessao_usd": round(fixo, 4), "usd_por_minuto_de_fala_a_mais": round(por_min, 5),
            "teto_usd": round(teto, 2), "marca": CALCULADO, "itens": itens, "texto": texto}  # fmt: skip


def estimar_conversoes(itens: list[Conversao], **kw: Any) -> dict[str, Any]:
    segundos = 0.0
    for c in itens:
        try:
            segundos += audio.duracao(c.gravacao)
        except Exception:  # noqa: BLE001 - arquivo ilegível: a conferência avisa; aqui conta 30 s
            segundos += 30.0
    return estimar(segundos, len(itens), **kw)


class _Conversor:
    def __init__(self, itens: list[Conversao], *, pasta: Path, cache: Path, abrir_sessao: Callable[[float], Sessao],
                 avisar: Callable[[str], None] | None, rotulo_cache: str) -> None:  # fmt: skip
        nomes = [c.nome for c in itens]
        if len(set(nomes)) != len(nomes):
            raise ValueError("duas gravações com o mesmo nome na mesma fila")
        if not itens:
            raise ValueError("nenhuma gravação para converter")
        self.itens, self.pasta, self.cache = itens, pasta, cache
        self.abrir_sessao = abrir_sessao
        self.avisar = avisar or (lambda _t: None)
        self.relatorio: dict[str, Any] = {"conversoes": {}, "eventos": [], "modelo": MODELO, "versao": VERSAO}
        self.sessao: Sessao | None = None
        self.chaves = {c.nome: _sha(rotulo_cache, VERSAO, c.gravacao.read_bytes(), c.alvo.read_bytes()) for c in itens}

    def _evento(self, texto: str) -> None:
        self.relatorio["eventos"].append(texto)
        self.avisar(texto)

    def _wav(self, nome: str) -> Path:
        return self.cache / f"{self.chaves[nome]}.wav"

    def pendentes(self) -> list[Conversao]:
        return [c for c in self.itens if not self._wav(c.nome).is_file()]

    def _sessao(self, pend: list[Conversao]) -> None:
        est = estimar_conversoes(pend)
        s = self.abrir_sessao(est["minutos_placa"])
        s.lim.minutos_previstos = lambda _placa: float(est["minutos_placa"])
        self.sessao = s
        prep = self.pasta / "prep"
        prep.mkdir(parents=True, exist_ok=True)
        grupos: dict[str, list[tuple[str, Conversao]]] = {}
        alvos: dict[str, Path] = {}
        for c in pend:
            sha = _sha(c.alvo.read_bytes())[:16]
            alvos.setdefault(sha, audio.para_wav(c.alvo, prep / f"alvo_{sha}.wav"))
            grupos.setdefault(sha, []).append((self.chaves[c.nome][:16], c))
        with s:
            m = s.abrir()
            self.relatorio["placa"] = s.atual.placa if s.atual else narracao.PLACA_REFERENCIA
            for nome in SCRIPTS:
                m.enviar(PASTA_MAQUINA / nome, f"{W}/{nome}")
            m.rodar(f"sed -i 's/\\r$//' {W}/*.sh {W}/*.py")  # sem o nome dos scripts: a placa de mentira reage a eles
            m.rodar(f"cd {W} && mkdir -p in out log && (nohup bash {W}/vc_setup.sh > {W}/vc_setup.out 2>&1 &)")
            for sha, local in alvos.items():
                m.enviar(local, f"{W}/in/alvo_{sha}.wav")
            for sha, lista in grupos.items():
                for mnome, c in lista:
                    fala = audio.para_wav(c.gravacao, prep / f"{mnome}_fala.wav")
                    m.enviar(fala, f"{W}/in/{mnome}_fala.wav")
                self._grupo(s, m, sha, dict(lista))

    def _grupo(self, s: Sessao, m: Maquina, sha: str, por_maquina: dict[str, Conversao]) -> None:
        """Uma voz-alvo: roda o voz.sh para todas as gravações dela e baixa cada uma assim que sai."""
        m.rodar(f"cd {W} && rm -f out/VOZ_FIM && (nohup bash {W}/voz.sh in/alvo_{sha}.wav {' '.join(por_maquina)} > {W}/out/voz_{sha}.out 2>&1 &)")
        feitos: set[str] = set()
        segundos = sum(audio.duracao(c.gravacao) for c in por_maquina.values())
        limite_min = 15 + custo.VOZ_S_POR_S.valor * segundos / 60 * 2 + 5  # espera do ambiente + o trabalho com folga
        t0 = s.relogio()
        self.cache.mkdir(parents=True, exist_ok=True)
        while True:
            fim = m.ler(f"{W}/out/VOZ_FIM")
            linhas = (fim or m.ler(f"{W}/out/VOZ_FIM.parcial")).splitlines()
            if "ambiente_da_voz_falhou" in fim:
                raise ErroPlaca("a troca de voz (Seed-VC) não instalou na placa: " + (m.ler(f"{W}/VOZ_FALHOU")[-500:].strip() or "sem detalhe"))
            for linha in linhas:
                partes = linha.split()
                if len(partes) != 2 or partes[0] in feitos or partes[0] not in por_maquina:
                    continue
                mnome, rc = partes
                feitos.add(mnome)
                c = por_maquina[mnome]
                if rc != "0":
                    self._evento(f"gravação {c.nome}: a troca de voz falhou na placa (rc={rc})")
                    continue
                tmp = self._wav(c.nome).with_suffix(".parcial")
                if m.baixar(f"{W}/out/{mnome}_voz.wav", tmp):
                    tmp.replace(self._wav(c.nome))  # baixado inteiro: só agora vale como cache
                    self._evento(f"gravação {c.nome}: convertida e guardada")
                else:
                    self._evento(f"gravação {c.nome}: o áudio convertido não apareceu na placa")
            if fim:
                return
            if (s.relogio() - t0) / 60 > limite_min or s.restante_min() < 1.5:
                self._evento("a troca de voz não terminou no prazo/teto da sessão")
                return
            s.dormir(15)

    def rodar(self) -> ResultadoConversao:
        pend = self.pendentes()
        self.relatorio["reaproveitado_do_cache"] = len(self.itens) - len(pend)
        erro: Exception | None = None
        if pend:
            try:
                self._sessao(pend)
            except Exception as exc:  # noqa: BLE001 - a sessão já foi fechada pelo `with`
                erro = exc
        faltando = [c.nome for c in self.pendentes()]
        if erro is not None or faltando:
            motivo = str(erro) if erro is not None else f"faltam as gravações {', '.join(faltando)}"
            raise ErroPlaca(f"a troca de voz não terminou tudo: {motivo}. O que já foi convertido ficou guardado: tentar de novo não paga essas gravações outra vez.") from erro
        saida = self.pasta / "saida"
        saida.mkdir(parents=True, exist_ok=True)
        audios: dict[str, Path] = {}
        for c in self.itens:
            audios[c.nome] = audio.para_wav(self._wav(c.nome), saida / f"{c.nome}.wav")
            d_in, d_out = audio.duracao(c.gravacao), audio.duracao(audios[c.nome])
            self.relatorio["conversoes"][c.nome] = {"duracao_gravacao_s": round(d_in, 3), "duracao_convertida_s": round(d_out, 3),
                                                    "diferenca_ms": round(abs(d_out - d_in) * 1000)}  # fmt: skip
        return ResultadoConversao(audios=audios, relatorio=self.relatorio, sessao=self.sessao)


def converter_varios(itens: list[Conversao], *, pasta: Path, cache: Path, abrir_sessao: Callable[[float], Sessao],
                     avisar: Callable[[str], None] | None = None, rotulo_cache: str = "real",
                     execucao: list[_Conversor] | None = None) -> ResultadoConversao:  # fmt: skip
    """Converte uma fila de gravações para a voz de cada personagem numa sessão SÓ (lote).
    `execucao` (opcional, lista vazia) recebe o objeto da execução, para quem chama ler a sessão
    mesmo quando a execução levanta (conta do gasto parcial)."""
    conv = _Conversor(itens, pasta=pasta, cache=cache, abrir_sessao=abrir_sessao, avisar=avisar, rotulo_cache=rotulo_cache)
    if execucao is not None:
        execucao.append(conv)
    return conv.rodar()

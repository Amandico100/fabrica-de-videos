# ruff: noqa: E501  (chamadas e textos ao fundador ficam numa linha só; fmt: skip nos blocos)
"""Sessão de placa no RunPod: liga UMA máquina com prazo e teto, apaga sempre, confere zero.

Reaproveita a lógica provada na bancada (`bancada/placa/runpod_sessao.py`, `wananimate_prova.py`,
`wananimate17_prova.py`, `prova21.py`):
- nome com prefixo `fabrica-`; sem volume (nenhum `mounts`), só disco de contêiner;
- `stopAt` na criação; processo principal com prazo + vigia `runpodctl remove pod` +
  `restarts = NEVER` e `terminateOnExit` (a máquina some sozinha se a fábrica morrer);
- teste de saúde no primeiro minuto (placa, multiplicação, download >= 50 MB/s, disco);
- placa que não sobe ou não passa na saúde é apagada na hora e a próxima opção é tentada;
- `fechar()` apaga (DELETE, nunca só parar), espera a máquina sumir da conta e confere
  que não sobrou máquina `fabrica-` nem volume.

Tudo que fala com a rede está em `ApiRunPod` (a implementação de verdade é `ApiRunPodHttp`).
O teste e o provedor simulado usam `fabrica.placa.falso.ApiFalsa`: nenhuma chamada sai da máquina.
O valor da chave nunca é impresso: só a presença.
"""

from __future__ import annotations

import base64
import contextlib
import datetime as dt
import json
import math
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from fabrica.placa import PASTA_MAQUINA
from fabrica.providers.base import NotCharged, ProviderError

PREFIXO = "fabrica-"
W = "/root/prova"
IMAGEM_PADRAO = "runpod/pytorch:3.0.0-cu1281-torch291-ubuntu2404"


class ErroPlaca(ProviderError):
    """Falha da sessão de placa, com mensagem para o fundador (o que houve e o que fazer)."""


@dataclass(frozen=True)
class Opcao:
    placa: str  # id da placa no RunPod, ex.: "NVIDIA GeForce RTX 5090"
    nuvem: str  # SECURE ou COMMUNITY
    usd_por_hora: float


class Maquina(Protocol):
    """Uma máquina ligada: mandar arquivo, rodar comando, ler arquivo, baixar arquivo."""

    def enviar(self, local: Path, remoto: str) -> None: ...

    def rodar(self, comando: str) -> str: ...

    def ler(self, remoto: str) -> str: ...

    def baixar(self, remoto: str, local: Path) -> bool: ...


class ApiRunPod(Protocol):
    """Tudo o que a fábrica pede ao RunPod. Trocável no teste (ApiFalsa)."""

    def tem_chave(self) -> bool: ...

    def saldo(self) -> float: ...

    def opcoes(self) -> list[Opcao]: ...

    def criar(self, **kwargs: Any) -> dict[str, Any]: ...

    def estado(self, pod_id: str) -> str: ...

    def apagar(self, pod_id: str) -> None: ...

    def maquinas(self) -> list[dict[str, Any]]: ...

    def volumes(self) -> list[dict[str, Any]]: ...

    def maquina(self, pod_id: str) -> Maquina: ...


# ---------------------------------------------------------------- RunPod de verdade


class ApiRunPodHttp:
    """API v2 do RunPod (só biblioteca padrão), como na bancada. Chave vem do .env."""

    URL = "https://api.runpod.io/v2"

    def __init__(self, chave: str | None, *, dormir: Callable[[float], None] = time.sleep):
        self._chave = chave
        self._dormir = dormir

    def tem_chave(self) -> bool:
        return bool(self._chave)

    def _req(self, metodo: str, caminho: str, corpo: dict | None = None, *, tentativas: int = 4,
             timeout: float = 60) -> Any:  # fmt: skip
        if not self._chave:
            raise NotCharged("falta a chave RUNPOD_API_KEY no arquivo .env; nada foi cobrado")
        dados = json.dumps(corpo).encode() if corpo is not None else None
        ultimo = ""
        for i in range(tentativas):
            req = urllib.request.Request(self.URL + caminho, data=dados, method=metodo)
            req.add_header("Authorization", "Bearer " + self._chave)
            req.add_header("Accept", "application/json")
            req.add_header("User-Agent", "fabrica-motor/0.1")
            if dados is not None:
                req.add_header("Content-Type", "application/json")
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    txt = r.read().decode("utf-8", "replace")
                    return json.loads(txt) if txt.strip() else {}
            except urllib.error.HTTPError as e:
                txt = e.read().decode("utf-8", "replace")[:1500]
                if e.code in (409, 429, 500, 502, 503, 504) and i < tentativas - 1:
                    self._dormir(min(float(e.headers.get("Retry-After") or (2 + 3 * i)), 20))
                    ultimo = f"HTTP {e.code}: {txt}"
                    continue
                raise ErroPlaca(f"RunPod {metodo} {caminho} -> HTTP {e.code}: {txt}") from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                ultimo = repr(e)
                if i < tentativas - 1:
                    self._dormir(2 + 3 * i)
                    continue
                raise ErroPlaca(f"RunPod {metodo} {caminho} -> rede: {e!r}") from None
        raise ErroPlaca(f"RunPod {metodo} {caminho} -> {ultimo}")

    def saldo(self) -> float:
        return float(self._req("GET", "/billing/balance")["balanceAmount"])

    def opcoes(self) -> list[Opcao]:
        """Placas disponíveis agora, com CUDA >= 12.8 (a imagem usa cu128)."""
        achadas: list[Opcao] = []
        for nuvem in ("COMMUNITY", "SECURE"):
            r = self._req("GET", f"/catalog/gpus?include=AVAILABILITY&product=POD&cloud={nuvem}")
            for g in r.get("gpus", []):
                preco = (g.get("price") or {}).get("community" if nuvem == "COMMUNITY" else "secure")
                cudas = [c["version"] for c in g.get("cudaVersions", []) if c.get("available")]
                cuda_ok = any(tuple(map(int, v.split("."))) >= (12, 8) for v in cudas)
                if preco and g.get("availability") != "NONE" and cuda_ok:
                    achadas.append(Opcao(g["id"], nuvem, float(preco)))
        return achadas

    def criar(self, *, nome: str, imagem: str, placa: str, nuvem: str, disco_gb: int,
              prazo_min: int, comando: str, ram_min_gb: int, cuda_min: str) -> dict[str, Any]:  # fmt: skip
        if not nome.startswith(PREFIXO):
            raise ErroPlaca(f"nome da máquina precisa começar com {PREFIXO!r}")
        stop_at = (dt.datetime.now(dt.UTC) + dt.timedelta(minutes=prazo_min + 5)).replace(
            microsecond=0
        )
        corpo = {
            "name": nome, "cloud": nuvem, "image": imagem,
            "gpu": {"id": placa, "count": 1, "minRamPerGpu": ram_min_gb, "minCudaVersion": cuda_min},
            "disk": disco_gb, "entrypoint": ["/bin/bash", "-c"], "cmd": [comando],
            "ports": ["22/tcp"], "env": {},
            "stopAt": stop_at.isoformat().replace("+00:00", "Z"),
            "restarts": {"policy": "NEVER", "terminateOnExit": True},
        }  # fmt: skip
        return self._req("POST", "/pods", corpo, tentativas=1, timeout=120)

    def estado(self, pod_id: str) -> str:
        return str(self._req("GET", f"/pods/{pod_id}").get("status") or "")

    def apagar(self, pod_id: str) -> None:
        try:
            self._req("DELETE", f"/pods/{pod_id}", tentativas=5)
        except ErroPlaca as e:
            if "404" not in str(e):
                raise

    def maquinas(self) -> list[dict[str, Any]]:
        r = self._req("GET", "/pods?includeClusterPods=true")
        return r.get("pods", r if isinstance(r, list) else [])

    def volumes(self) -> list[dict[str, Any]]:
        achados: list[dict[str, Any]] = []
        for tipo in ("network-volumes", "global-volumes", "external-volumes"):
            try:
                r = self._req("GET", "/" + tipo)
            except ErroPlaca as e:
                achados.append({"tipo": tipo, "erro": str(e)[:200]})
                continue
            itens = r if isinstance(r, list) else [x for v in r.values() if isinstance(v, list)
                                                    for x in v]  # fmt: skip
            achados += [{"tipo": tipo, **i} for i in itens if isinstance(i, dict)]
        return [v for v in achados if "erro" not in v]

    def executar(self, pod_id: str, comando: list[str], timeout_s: int = 25) -> dict[str, Any]:
        """Roda um comando dentro da máquina (endpoint exec, sem SSH)."""
        return self._req("POST", f"/pods/{pod_id}/exec",
                         {"command": comando, "timeoutSeconds": max(1, min(25, timeout_s))},
                         tentativas=6, timeout=60)  # fmt: skip

    def maquina(self, pod_id: str) -> Maquina:
        return MaquinaRunPod(self, pod_id, dormir=self._dormir)


class MaquinaRunPod:
    """Arquivos e comandos pelo `exec` do RunPod (base64 em partes, como na bancada)."""

    PARTE_ENVIO = 4000  # caracteres de base64 por argumento
    GRUPO_ENVIO = 60  # argumentos por chamada (~240 KB): a 1ª prova caiu com 800 KB (HTTP 504)
    PEDACO_DOWNLOAD = 700_000  # bytes por chamada

    def __init__(self, api: ApiRunPodHttp, pod_id: str, *,
                 dormir: Callable[[float], None] = time.sleep):  # fmt: skip
        self.api, self.pod_id, self._dormir = api, pod_id, dormir

    def _sh(self, comando: str) -> dict[str, Any]:
        return self.api.executar(self.pod_id, ["sh", "-c", comando])

    def rodar(self, comando: str) -> str:
        r = self._sh(comando)
        return (r.get("stdout") or "") + (("\n" + r["stderr"]) if r.get("stderr") else "")

    def ler(self, remoto: str) -> str:
        try:
            return self._sh(f"cat {remoto} 2>/dev/null").get("stdout") or ""
        except ProviderError:
            return ""  # exec passageiro fora do ar: quem espera tenta de novo

    def enviar(self, local: Path, remoto: str) -> None:
        b = base64.b64encode(local.read_bytes()).decode()
        partes = [b[i:i + self.PARTE_ENVIO] for i in range(0, len(b), self.PARTE_ENVIO)]
        grupos = [partes[i:i + self.GRUPO_ENVIO] for i in range(0, len(partes), self.GRUPO_ENVIO)]
        self._sh(f"rm -rf {remoto}.partes && mkdir -p {remoto}.partes $(dirname {remoto})")
        for n, grupo in enumerate(grupos):
            for tent in range(8):
                try:
                    r = self.api.executar(self.pod_id, [
                        "python3", "-c",
                        "import sys;open(sys.argv[1],'w').write(''.join(sys.argv[2:]))",
                        f"{remoto}.partes/{n:05d}", *grupo])  # fmt: skip
                    if r.get("exitCode") in (0, None):
                        break
                except ProviderError:
                    pass
                self._dormir(min(10 + 10 * tent, 60))
            else:
                raise ErroPlaca(f"não consegui enviar {local.name} para a placa")
        r = self._sh(f"cat {remoto}.partes/* | base64 -d > {remoto} && rm -rf {remoto}.partes "
                     f"&& stat -c %s {remoto}")  # fmt: skip
        tam = int((r.get("stdout") or "0").strip() or 0)
        if tam != local.stat().st_size:
            raise ErroPlaca(f"{local.name} chegou incompleto na placa ({tam} de "
                            f"{local.stat().st_size} bytes)")  # fmt: skip

    def baixar(self, remoto: str, local: Path) -> bool:
        r = self._sh(f"stat -c %s {remoto} 2>/dev/null || echo -1")
        tam = int((r.get("stdout") or "-1").strip().splitlines()[-1])
        if tam < 0:
            return False
        local.parent.mkdir(parents=True, exist_ok=True)
        dados = bytearray()
        for i in range(math.ceil(tam / self.PEDACO_DOWNLOAD) or 1):
            r = self._sh(f"dd if={remoto} bs={self.PEDACO_DOWNLOAD} skip={i} count=1 2>/dev/null "
                         "| base64 -w0")  # fmt: skip
            dados += base64.b64decode(r.get("stdout") or "")
        if len(dados) != tam:
            raise ErroPlaca(f"{Path(remoto).name} veio incompleto da placa ({len(dados)} de {tam})")
        local.write_bytes(bytes(dados))
        return True


# ---------------------------------------------------------------- a sessão


@dataclass
class Limites:
    """Prazo e teto são obrigatórios: sem eles a sessão não abre."""

    teto_usd: float
    prazo_max_min: float = 60.0
    espera_placa_min: float = 15.0  # quanto esperar por placa disponível e de pé
    placas: tuple[str, ...] = ("NVIDIA GeForce RTX 5090", "NVIDIA A40", "NVIDIA RTX A6000")
    usd_por_hora_max: float = 2.0
    disco_gb: int = 80
    ram_min_gb: int = 24
    cuda_min: str = "12.8"
    imagem: str = IMAGEM_PADRAO
    nome: str = "fabrica-motor"
    minimo_util_min: float = 8.0  # sessão mais curta que isto não paga nem a instalação
    # minutos previstos de uso para cada placa (para escolher pelo custo, não pelo preço da hora)
    minutos_previstos: Callable[[str], float] | None = None
    saude: bool = True

    def conferir(self) -> None:
        if not (self.teto_usd and self.teto_usd > 0):
            raise NotCharged("a sessão de placa precisa de um teto de gasto maior que zero")
        if not (self.prazo_max_min and self.prazo_max_min > 0):
            raise NotCharged("a sessão de placa precisa de um prazo máximo")
        if not self.nome.startswith(PREFIXO):
            raise NotCharged(f"nome da máquina precisa começar com {PREFIXO!r}")


@dataclass
class Tentativa:
    pod_id: str
    placa: str
    nuvem: str
    usd_por_hora: float
    prazo_min: int
    inicio: float
    fim: float | None = None
    stop_at: str | None = None
    erro: str = ""
    saude: dict[str, Any] = field(default_factory=dict)
    apagada: bool = False

    def minutos(self, agora: float) -> float:
        return max(0.0, ((self.fim if self.fim is not None else agora) - self.inicio) / 60)

    def custo(self, agora: float) -> float:
        return self.minutos(agora) / 60 * self.usd_por_hora

    def como_dict(self, agora: float) -> dict[str, Any]:
        return {
            "pod_id": self.pod_id, "placa": self.placa, "nuvem": self.nuvem,
            "usd_por_hora": self.usd_por_hora, "prazo_min": self.prazo_min,
            "stop_at": self.stop_at, "minutos_ligada": round(self.minutos(agora), 2),
            "custo_usd": round(self.custo(agora), 4), "apagada": self.apagada,
            **({"erro": self.erro} if self.erro else {}),
            **({"saude": self.saude} if self.saude else {}),
        }  # fmt: skip


ESTADOS_MORTOS = ("EXITED", "TERMINATED", "DEAD", "FAILED")


class Sessao:
    """Uma máquina por vez. Use `with Sessao(...) as s:`: o `fechar()` roda sempre."""

    def __init__(
        self,
        api: ApiRunPod,
        limites: Limites,
        *,
        relogio: Callable[[], float] = time.monotonic,
        dormir: Callable[[float], None] = time.sleep,
        avisar: Callable[[str], None] | None = None,
    ) -> None:
        limites.conferir()
        self.api, self.lim = api, limites
        self.relogio, self.dormir = relogio, dormir
        self.avisar = avisar or (lambda _texto: None)
        self.tentativas: list[Tentativa] = []
        self.maquina: Maquina | None = None
        self.atual: Tentativa | None = None
        self.conferencia: dict[str, Any] = {}
        self.saldo_antes: float | None = None

    # ---- contas
    def custo_usd(self) -> float:
        agora = self.relogio()
        return sum(t.custo(agora) for t in self.tentativas)

    def minutos_ligada(self) -> float:
        return self.atual.minutos(self.relogio()) if self.atual else 0.0

    def restante_min(self) -> float:
        """Minutos que ainda cabem no prazo E no teto (com 5% de folga no dinheiro)."""
        if not self.atual:
            return 0.0
        pelo_prazo = self.atual.prazo_min - self.minutos_ligada()
        sobra_usd = self.lim.teto_usd * 0.95 - self.custo_usd()
        pelo_teto = sobra_usd / self.atual.usd_por_hora * 60
        return min(pelo_prazo, pelo_teto)

    def base_custo(self) -> dict[str, Any]:
        agora = self.relogio()
        return {
            "tipo": "placa por tempo",
            "como": "minutos ligada (do pedido de criação até a máquina sumir da conta, no "
            "relógio da fábrica) × US$ por hora informado pelo RunPod na escolha da placa",
            "custo_medido": True,
            "conferir": "no extrato do RunPod (a cobrança real pode ter arredondamento)",
            "teto_usd": self.lim.teto_usd,
            "tentativas_de_placa": [t.como_dict(agora) for t in self.tentativas],
            "minutos_ligada_total": round(sum(t.minutos(agora) for t in self.tentativas), 2),
            **({"saldo_antes_usd": self.saldo_antes} if self.saldo_antes is not None else {}),
            **({"conferencia_final": self.conferencia} if self.conferencia else {}),
        }

    # ---- ciclo de vida
    def __enter__(self) -> Sessao:
        return self

    def __exit__(self, *exc: object) -> None:
        self.fechar()

    def _sobras(self) -> list[dict[str, Any]]:
        return [m for m in self.api.maquinas() if str(m.get("name", "")).startswith(PREFIXO)]

    def _escolher(self, excluir: set[tuple[str, str]]) -> tuple[Opcao, int] | None:
        candidatas = [
            o for o in self.api.opcoes()
            if o.placa in self.lim.placas and o.usd_por_hora <= self.lim.usd_por_hora_max
            and (o.placa, o.nuvem) not in excluir
        ]  # fmt: skip
        escolhas: list[tuple[float, int, Opcao, int]] = []
        for o in candidatas:
            prazo = int(min(self.lim.prazo_max_min,
                            (self.lim.teto_usd * 0.95 - self.custo_usd()) / o.usd_por_hora * 60 - 5))  # fmt: skip
            if prazo < self.lim.minimo_util_min:
                continue
            previsto = self.lim.minutos_previstos(o.placa) if self.lim.minutos_previstos else 1.0
            if self.lim.minutos_previstos and previsto + 2 > prazo:
                continue  # o trabalho previsto não cabe no prazo que o teto paga
            ordem = self.lim.placas.index(o.placa)
            escolhas.append((o.usd_por_hora * previsto, ordem, o, prazo))
        if not escolhas:
            return None
        escolhas.sort(key=lambda e: (e[0], e[1], e[2].nuvem != "SECURE"))
        return escolhas[0][2], escolhas[0][3]

    def abrir(self) -> Maquina:
        """Liga a máquina (ou levanta ErroPlaca/NotCharged com o que fazer)."""
        if not self.api.tem_chave():
            raise NotCharged(
                "falta a chave RUNPOD_API_KEY no arquivo .env: sem ela a fábrica não liga a "
                "placa. Nada foi cobrado."
            )
        sobras = self._sobras()
        if sobras:
            nomes = ", ".join(f"{m.get('name')} ({m.get('id')})" for m in sobras)
            raise NotCharged(
                f"já existe uma placa da fábrica ligada na conta do RunPod: {nomes}. A fábrica "
                "liga uma por vez. Espere o outro trabalho terminar ou rode `fabrica placa "
                "limpar` para apagá-la. Nada foi cobrado por este trabalho."
            )
        self.saldo_antes = self.api.saldo()
        if self.saldo_antes < self.lim.teto_usd:
            raise NotCharged(
                f"o saldo do RunPod (US$ {self.saldo_antes:.2f}) é menor que o teto desta sessão "
                f"(US$ {self.lim.teto_usd:.2f}). Deposite no RunPod ou baixe o teto. Nada foi "
                "cobrado."
            )
        limite = self.relogio() + self.lim.espera_placa_min * 60
        excluir: set[tuple[str, str]] = set()
        avisou_espera = False
        while True:
            escolha = self._escolher(excluir)
            if escolha is None:
                if self.relogio() > limite:
                    raise self._erro_sem_placa()
                if not avisou_espera:
                    self.avisar("nenhuma placa da lista disponível dentro do teto; consulto de novo")
                    avisou_espera = True
                self.dormir(45)
                continue
            opcao, prazo = escolha
            tent = self._criar(opcao, prazo)
            if tent is None:
                excluir.add((opcao.placa, opcao.nuvem))
                continue
            if self._subir(tent):
                return self.maquina  # type: ignore[return-value]
            self._apagar(tent)
            excluir.add((opcao.placa, opcao.nuvem))
            if opcao.nuvem == "COMMUNITY":  # comunitária que travou uma vez: não insiste
                excluir.update((o.placa, o.nuvem) for o in self.api.opcoes()
                               if o.nuvem == "COMMUNITY")  # fmt: skip
            if self.relogio() > limite:
                raise self._erro_sem_placa()

    def _erro_sem_placa(self) -> ErroPlaca:
        gasto = self.custo_usd()
        return ErroPlaca(
            f"a placa não ligou em {self.lim.espera_placa_min:.0f} minutos (nenhuma placa da "
            f"lista ficou pronta dentro do teto de US$ {self.lim.teto_usd:.2f}). Nada foi "
            f"cobrado além de US$ {gasto:.2f}. Tente de novo mais tarde (a oferta de placas muda "
            "a cada hora) ou aumente o teto.",
            custo_parcial_usd=gasto,
            base_custo_parcial=self.base_custo(),
        )

    def _criar(self, opcao: Opcao, prazo: int) -> Tentativa | None:
        vigia_s = prazo * 60
        comando = (
            f"(nohup sh -c 'sleep {vigia_s + 300}; runpodctl remove pod $RUNPOD_POD_ID' "
            "> /root/vigia.log 2>&1 &); "
            "if [ -x /start.sh ]; then (nohup /start.sh > /root/start.log 2>&1 &); fi; "
            f"echo vigia-armado-{vigia_s}s; sleep {vigia_s}; echo prazo-acabou"
        )
        self.avisar(
            f"ligando {opcao.placa} ({opcao.nuvem}) a US$ {opcao.usd_por_hora:.2f}/h, prazo "
            f"{prazo} min (pior caso US$ {opcao.usd_por_hora * (prazo + 5) / 60:.2f})"
        )
        inicio = self.relogio()
        try:
            pod = self.api.criar(
                nome=self.lim.nome, imagem=self.lim.imagem, placa=opcao.placa, nuvem=opcao.nuvem,
                disco_gb=self.lim.disco_gb, prazo_min=prazo, comando=comando,
                ram_min_gb=self.lim.ram_min_gb, cuda_min=self.lim.cuda_min,
            )  # fmt: skip
        except ProviderError as exc:
            self.avisar(f"criação recusada pelo RunPod: {str(exc)[:200]}")
            return None
        tent = Tentativa(pod_id=str(pod["id"]), placa=opcao.placa, nuvem=opcao.nuvem,
                         usd_por_hora=opcao.usd_por_hora, prazo_min=prazo, inicio=inicio,
                         stop_at=pod.get("stopAt"))  # fmt: skip
        self.tentativas.append(tent)
        self.atual = tent
        return tent

    def _subir(self, tent: Tentativa) -> bool:
        limite_s = 180 if tent.nuvem == "COMMUNITY" else 420
        t0 = self.relogio()
        try:
            while True:
                estado = self.api.estado(tent.pod_id)
                if estado == "RUNNING":
                    break
                if estado in ESTADOS_MORTOS:
                    raise ErroPlaca(f"a máquina terminou antes de subir ({estado})")
                if self.relogio() - t0 > limite_s:
                    raise ErroPlaca(f"a máquina não subiu em {limite_s // 60} min ({estado})")
                self.dormir(10)
            maquina = self.api.maquina(tent.pod_id)
            while True:
                try:
                    if maquina.rodar("echo ok").strip().endswith("ok"):
                        break
                except ProviderError:
                    pass
                if self.relogio() - t0 > limite_s:
                    raise ErroPlaca(f"a máquina subiu mas não respondeu em {limite_s // 60} min")
                self.dormir(10)
            self.maquina = maquina
            if self.lim.saude and not self._saude(tent, maquina):
                self.maquina = None
                return False
            return True
        except ProviderError as exc:
            tent.erro = str(exc)[:300]
            self.avisar(f"máquina não ficou pronta: {tent.erro}")
            return False

    def _saude(self, tent: Tentativa, maquina: Maquina) -> bool:
        maquina.enviar(PASTA_MAQUINA / "saude.sh", f"{W}/saude.sh")
        maquina.rodar(f"sed -i 's/\\r$//' {W}/saude.sh && (nohup bash {W}/saude.sh "
                      f"> {W}/saude.out 2>&1 &)")  # fmt: skip
        t0 = self.relogio()
        txt = ""
        while self.relogio() - t0 < 200:
            self.dormir(10)
            txt = maquina.ler(f"{W}/saude.txt")
            if "SAUDE_FIM" in txt:
                break
        vel, disco = 0.0, 0
        for linha in txt.splitlines():
            if linha.startswith("velocidade_mb_s="):
                vel = float(linha.split("=")[1].split()[0] or 0)
            if linha.startswith("disco_livre="):
                disco = int(re.sub(r"\D", "", linha.split("=")[1]) or 0)
        ok = "nvidia_smi_ok" in txt and "matmul_ok" in txt and vel >= 50 and disco >= 60
        tent.saude = {"ok": ok, "download_mb_s": vel, "disco_livre_gb": disco,
                      "segundos": round(self.relogio() - t0)}  # fmt: skip
        if not ok:
            tent.erro = "não passou no teste de saúde (placa, download ou disco)"
            self.avisar(f"{tent.placa} não passou no teste de saúde: {txt[-300:]}")
        return ok

    def _apagar(self, tent: Tentativa) -> None:
        """Apaga ESTA máquina (pelo id) e espera ela sumir da conta."""
        for i in range(5):
            try:
                self.api.apagar(tent.pod_id)
                break
            except ProviderError as exc:
                self.avisar(f"falha ao apagar {tent.pod_id} ({str(exc)[:120]}); de novo")
                self.dormir(5 + 5 * i)
        for _ in range(12):
            try:
                restam = [m for m in self.api.maquinas() if m.get("id") == tent.pod_id]
            except ProviderError:
                restam = [{"id": tent.pod_id}]
            if not restam:
                tent.apagada = True
                break
            with contextlib.suppress(ProviderError):
                self.api.apagar(str(restam[0].get("id")))
            self.dormir(10)
        tent.fim = self.relogio()
        if self.atual is tent:
            self.atual = None
            self.maquina = None

    def fechar(self) -> dict[str, Any]:
        """Apaga a máquina (se houver) e confere que sobrou zero máquina `fabrica-` e zero volume.

        Nunca levanta: o resultado fica em `self.conferencia` (o provedor decide o que dizer).
        """
        if self.atual is not None:
            self._apagar(self.atual)
        try:
            restantes = [{"id": m.get("id"), "nome": m.get("name"), "estado": m.get("status")}
                         for m in self._sobras()]  # fmt: skip
            volumes = self.api.volumes()
            self.conferencia = {
                "maquinas_fabrica_restantes": restantes,
                "volumes": volumes,
                "zero": not restantes and not volumes,
                "minhas_apagadas": all(t.apagada for t in self.tentativas),
            }
        except ProviderError as exc:
            self.conferencia = {
                "zero": False, "erro": f"não consegui conferir a conta: {str(exc)[:200]}",
                "minhas_apagadas": all(t.apagada for t in self.tentativas),
            }  # fmt: skip
        return self.conferencia

    def aviso_de_sobra(self) -> str | None:
        """Texto para o fundador se alguma máquina NÃO sumiu (None = tudo apagado)."""
        presas = [t for t in self.tentativas if not t.apagada]
        if not presas:
            return None
        t = presas[0]
        return (
            f"ATENÇÃO: a placa {t.pod_id} não sumiu da conta do RunPod depois de apagada. Ela "
            f"se apaga sozinha no prazo ({t.stop_at or 'hora marcada'}), mas rode agora "
            "`fabrica placa limpar` ou apague no site do RunPod."
        )

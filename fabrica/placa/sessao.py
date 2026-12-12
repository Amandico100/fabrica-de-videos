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
import http.client
import json
import math
import os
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
# Trava entre processos (painel e linha de comando): uma placa por vez neste computador.
TRAVA_PADRAO = "placa_runpod"
PLACA_OCUPADA = (
    "já há um vídeo usando a placa alugada neste computador (a fábrica liga uma placa por vez). "
    "Este vídeo não ligou nada e nada foi cobrado: rode-o de novo quando o outro terminar (o "
    "andamento aparece no painel)."
)
# Fila da placa: o segundo vídeo espera a vez (sem ligar nada, sem cobrar) em vez de ser recusado.
FILA_PADRAO_MIN = 180.0
FILA_PASSO_S = 20.0
NA_FILA = ("na fila da placa alugada: outro vídeo está usando a placa; este começa sozinho quando "
           "ele terminar (nada ligado, nada cobrado enquanto espera)")  # fmt: skip
LIMPAR = "há máquina ligada cobrando: apague com `fabrica placa limpar` (ou no site do RunPod)"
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
                try:
                    txt = e.read().decode("utf-8", "replace")[:1500]
                except Exception:  # noqa: BLE001 - corpo do erro cortado: o código basta
                    txt = ""
                if e.code in (409, 429, 500, 502, 503, 504) and i < tentativas - 1:
                    try:
                        espera = float(e.headers.get("Retry-After") or (2 + 3 * i))
                    except (TypeError, ValueError):
                        espera = 2 + 3 * i
                    self._dormir(min(espera, 20))
                    ultimo = f"HTTP {e.code}: {txt}"
                    continue
                raise ErroPlaca(f"RunPod {metodo} {caminho} -> HTTP {e.code}: {txt}") from None
            # Rede caída, SSL, resposta cortada (IncompleteRead) ou JSON inválido: tudo vira
            # ErroPlaca. Nada de rede pode escapar daqui sem rótulo (quem apaga conta com isso).
            except (OSError, http.client.HTTPException, ValueError) as e:
                ultimo = repr(e)[:300]
                if i < tentativas - 1:
                    self._dormir(2 + 3 * i)
                    continue
                raise ErroPlaca(f"RunPod {metodo} {caminho} -> rede: {ultimo}") from None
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
        """Volumes na conta. Consulta que falhou entra como item `{"tipo", "erro"}`: quem
        confere o zero nunca pode tomar "não consegui ver" por "não há nada" (só o 404, tipo
        de volume que a conta não tem, conta como zero)."""
        achados: list[dict[str, Any]] = []
        for tipo in ("network-volumes", "global-volumes", "external-volumes"):
            try:
                r = self._req("GET", "/" + tipo)
            except ErroPlaca as e:
                if "HTTP 404" not in str(e):
                    achados.append({"tipo": tipo, "erro": str(e)[:200]})
                continue
            if isinstance(r, list):
                itens = r
            elif isinstance(r, dict):
                itens = [x for v in r.values() if isinstance(v, list) for x in v]
            else:
                achados.append({"tipo": tipo, "erro": f"resposta inesperada: {str(r)[:100]}"})
                continue
            achados += [{"tipo": tipo, **i} for i in itens if isinstance(i, dict)]
        return achados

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
    # quanto esperar na fila se outro vídeo estiver com a placa (None = FABRICA_FILA_PLACA_MIN,
    # padrão 180 min; 0 = recusa na hora)
    espera_fila_min: float | None = None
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

    def pior_caso(self, agora: float) -> float:
        """Apagada: o medido. Não confirmada: até a hora marcada para ela se apagar sozinha."""
        if self.apagada:
            return self.custo(agora)
        return max(self.custo(agora), self.usd_por_hora * (self.prazo_min + 5) / 60)

    def como_dict(self, agora: float) -> dict[str, Any]:
        return {
            "pod_id": self.pod_id or "desconhecido (a criação não respondeu)",
            "placa": self.placa, "nuvem": self.nuvem,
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
        pasta_trava: Path | None = None,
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
        self._pasta_trava = pasta_trava
        self._trava: Any = None  # arquivo aberto com a trava do sistema operacional
        self._ultima_opcao: tuple[Opcao, int] | None = None

    # ---- trava "uma placa por vez" entre processos
    def _pegar_trava(self) -> None:
        """Trava de arquivo do sistema operacional (como `fabrica.locks`): some sozinha se o
        processo morrer, então nunca prende o próximo trabalho para sempre."""
        if self._trava is not None:
            return
        from fabrica import locks
        from fabrica.config import get_settings

        pasta = self._pasta_trava or get_settings().work_dir
        pasta.mkdir(parents=True, exist_ok=True)
        nome = str(getattr(self.api, "nome_trava", TRAVA_PADRAO) or TRAVA_PADRAO)
        limite, t0, avisou = self._espera_fila_min(), self.relogio(), False
        while True:
            handle = (pasta / f"{nome}.lock").open("a+b")
            try:
                locks._try_lock(handle)
                break
            except OSError:
                handle.close()
            esperou = (self.relogio() - t0) / 60
            if esperou >= limite:
                fila = f" Esperou {esperou:.0f} min na fila." if limite > 0 else ""
                raise NotCharged(PLACA_OCUPADA + fila) from None
            if not avisou:
                self.avisar(NA_FILA)
                avisou = True
            self.dormir(FILA_PASSO_S)
        self._trava = handle

    def _espera_fila_min(self) -> float:
        if self.lim.espera_fila_min is not None:
            return max(0.0, float(self.lim.espera_fila_min))
        try:
            return max(0.0, float(os.environ.get("FABRICA_FILA_PLACA_MIN", FILA_PADRAO_MIN)))
        except ValueError:
            return FILA_PADRAO_MIN

    def _soltar_trava(self) -> None:
        if self._trava is None:
            return
        from fabrica import locks

        handle, self._trava = self._trava, None
        locks._unlock(handle)

    # ---- contas
    def custo_usd(self) -> float:
        agora = self.relogio()
        return sum(t.custo(agora) for t in self.tentativas)

    def custo_pior_caso_usd(self) -> float:
        """Medido para as máquinas confirmadas como apagadas; para as que não confirmaram,
        o pior caso (até a hora marcada para se apagarem sozinhas)."""
        agora = self.relogio()
        return sum(t.pior_caso(agora) for t in self.tentativas)

    def custo_e_exato(self) -> bool:
        """O gasto medido é tudo o que foi cobrado: toda máquina confirmada como apagada e a
        conferência final da conta deu zero. Só então o motor pode gravar o medido no lugar da
        reserva quando o trabalho falha."""
        return (bool(self.tentativas) and all(t.apagada for t in self.tentativas)
                and bool(self.conferencia) and bool(self.conferencia.get("zero")))  # fmt: skip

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

    def _minhas_na_conta(self) -> list[dict[str, Any]]:
        """Máquinas com o nome desta sessão (único por trabalho). Pode levantar."""
        return [m for m in self.api.maquinas() if str(m.get("name", "")) == self.lim.nome]

    def _adotar(self, m: dict[str, Any]) -> Tentativa:
        """Máquina com o nome desta sessão que a fábrica não registrou (a criação deu erro mas
        o RunPod ligou): vira tentativa, para ser apagada e cobrada no pior caso se não sumir."""
        pod_id = str(m.get("id") or "")
        for t in self.tentativas:
            if t.pod_id == pod_id:
                return t
        sem_id = next((t for t in self.tentativas if not t.pod_id), None)
        if sem_id is not None:
            sem_id.pod_id = pod_id
            sem_id.erro = "a criação deu erro, mas a máquina ligou: achada pelo nome e apagada"
            return sem_id
        opcao, prazo = self._ultima_opcao or (Opcao("desconhecida", "SECURE", self.lim.usd_por_hora_max),
                                              int(self.lim.prazo_max_min))  # fmt: skip
        t = Tentativa(pod_id=pod_id, placa=opcao.placa, nuvem=opcao.nuvem,
                      usd_por_hora=opcao.usd_por_hora, prazo_min=prazo, inicio=self.relogio(),
                      erro="máquina desta sessão achada na conta sem registro: apagada")  # fmt: skip
        self.tentativas.append(t)
        return t

    def _erro_presa(self, t: Tentativa) -> ErroPlaca:
        """Uma máquina não confirmou que sumiu: a fábrica NÃO liga outra (pagaria duas)."""
        gasto = self.custo_pior_caso_usd()
        return ErroPlaca(
            f"a placa {t.pod_id or '(sem número)'} não confirmou que foi apagada; por segurança "
            "a fábrica não liga outra enquanto isso. Ela se apaga sozinha na hora marcada "
            f"({t.stop_at or 'prazo da sessão'}), mas {LIMPAR}. Gasto contado no pior caso: "
            f"US$ {gasto:.2f}.",
            custo_parcial_usd=gasto,
            base_custo_parcial=self.base_custo() | {"aviso": "máquina não confirmada como "
                                                    "apagada: contado o pior caso"},
        )  # fmt: skip

    def _escolher(self, excluir: set[tuple[str, str]]) -> tuple[Opcao, int] | None:
        candidatas = [
            o for o in self.api.opcoes()
            if o.placa in self.lim.placas and o.usd_por_hora <= self.lim.usd_por_hora_max
            and (o.placa, o.nuvem) not in excluir
        ]  # fmt: skip
        escolhas: list[tuple[float, int, Opcao, int]] = []
        ja_gasto = self.custo_pior_caso_usd()
        for o in candidatas:
            prazo = int(min(self.lim.prazo_max_min,
                            (self.lim.teto_usd * 0.95 - ja_gasto) / o.usd_por_hora * 60 - 5))  # fmt: skip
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
        """Liga a máquina (ou levanta ErroPlaca/NotCharged com o que fazer).

        Pega a trava "uma placa por vez" (solta no fim de `fechar()`; se nada foi ligado e
        a abertura falhou, solta na hora)."""
        if not self.api.tem_chave():
            raise NotCharged(
                "falta a chave RUNPOD_API_KEY no arquivo .env: sem ela a fábrica não liga a "
                "placa. Nada foi cobrado."
            )
        self._pegar_trava()
        try:
            return self._abrir()
        except BaseException:
            if not self.tentativas:
                self._soltar_trava()  # nada ligado: não prende o próximo trabalho
            raise

    def _abrir(self) -> Maquina:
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
            if not tent.apagada:  # nunca liga a segunda com a primeira ainda cobrando
                raise self._erro_presa(tent)
            excluir.add((opcao.placa, opcao.nuvem))
            if opcao.nuvem == "COMMUNITY":  # comunitária que travou uma vez: não insiste
                excluir.update((o.placa, o.nuvem) for o in self.api.opcoes()
                               if o.nuvem == "COMMUNITY")  # fmt: skip
            if self.relogio() > limite:
                raise self._erro_sem_placa()

    def _erro_sem_placa(self) -> ErroPlaca:
        gasto = self.custo_pior_caso_usd()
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
        self._ultima_opcao = (opcao, prazo)
        try:
            pod = self.api.criar(
                nome=self.lim.nome, imagem=self.lim.imagem, placa=opcao.placa, nuvem=opcao.nuvem,
                disco_gb=self.lim.disco_gb, prazo_min=prazo, comando=comando,
                ram_min_gb=self.lim.ram_min_gb, cuda_min=self.lim.cuda_min,
            )  # fmt: skip
            pod_id = str((pod or {}).get("id") or "")
            if not pod_id:
                raise ErroPlaca(f"o RunPod respondeu à criação sem o número da máquina: {str(pod)[:200]}")
        except Exception as exc:  # noqa: BLE001 - erro de rede no meio: a máquina pode ter ligado
            self.avisar(f"criação deu erro no RunPod: {str(exc)[:200]}; confiro se ligou mesmo assim")
            self._procurar_fantasma(opcao, prazo, inicio)
            return None
        tent = Tentativa(pod_id=pod_id, placa=opcao.placa, nuvem=opcao.nuvem,
                         usd_por_hora=opcao.usd_por_hora, prazo_min=prazo, inicio=inicio,
                         stop_at=pod.get("stopAt"))  # fmt: skip
        self.tentativas.append(tent)
        self.atual = tent
        return tent

    def _procurar_fantasma(self, opcao: Opcao, prazo: int, inicio: float) -> None:
        """O pedido de criação falhou (prazo estourado, 500, rede). O RunPod pode ter ligado a
        máquina mesmo assim: procura pelo nome desta sessão, adota e apaga. Se não dá para
        conferir a conta, para tudo (contando o pior caso) em vez de ligar outra."""
        conferiu = False
        for vez in range(3):
            try:
                achadas = self._minhas_na_conta()
                conferiu = True
            except Exception:  # noqa: BLE001 - conta fora do ar: tenta de novo
                achadas = []
            conhecidas = {t.pod_id for t in self.tentativas if t.apagada}
            achadas = [m for m in achadas if str(m.get("id") or "") not in conhecidas]
            if achadas:
                for m in achadas:
                    t = self._adotar(m)
                    t.placa, t.nuvem, t.usd_por_hora = opcao.placa, opcao.nuvem, opcao.usd_por_hora
                    t.prazo_min, t.inicio = prazo, inicio
                    t.erro = "a criação deu erro, mas a máquina ligou: achada pelo nome e apagada"
                    self.avisar(f"a criação deu erro mas a máquina {t.pod_id} ligou: apago agora")
                    self._apagar(t)
                    if not t.apagada:
                        raise self._erro_presa(t)
                return
            if vez < 2:
                self.dormir(10)
        if conferiu:
            return  # a conta respondeu e não há máquina desta sessão: a criação não ligou nada
        t = Tentativa(pod_id="", placa=opcao.placa, nuvem=opcao.nuvem,
                      usd_por_hora=opcao.usd_por_hora, prazo_min=prazo, inicio=inicio,
                      erro="a criação não respondeu e a conta do RunPod não pôde ser conferida")  # fmt: skip
        self.tentativas.append(t)
        raise self._erro_presa(t)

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
        """Apaga ESTA máquina (pelo id) e espera ela sumir da conta. Nunca levanta: qualquer
        erro (de rede ou não) vira aviso e a próxima tentativa de apagar."""
        if not tent.pod_id:
            return  # sem número: quem acha pelo nome é o `fechar()`
        for i in range(5):
            try:
                self.api.apagar(tent.pod_id)
                break
            except Exception as exc:  # noqa: BLE001 - apagar é o que protege o dinheiro
                self._avisar_seguro(f"falha ao apagar {tent.pod_id} ({str(exc)[:120]}); de novo")
                self.dormir(5 + 5 * i)
        for _ in range(12):
            try:
                restam = [m for m in self.api.maquinas() if str(m.get("id")) == tent.pod_id]
            except Exception:  # noqa: BLE001 - não deu para ver: conta como ainda lá
                restam = [{"id": tent.pod_id}]
            if not restam:
                tent.apagada = True
                break
            with contextlib.suppress(Exception):  # tenta de novo na próxima volta
                self.api.apagar(tent.pod_id)
            self.dormir(10)
        tent.fim = self.relogio()
        if self.atual is tent:
            self.atual = None
            self.maquina = None

    def _avisar_seguro(self, texto: str) -> None:
        with contextlib.suppress(Exception):  # aviso nunca derruba quem apaga
            self.avisar(texto)

    def _apagar_pelo_nome(self) -> None:
        """Apaga toda máquina com o nome desta sessão, registrada ou não (criação que deu erro
        mas ligou). Marca como apagada a tentativa que sumiu da conta depois."""
        try:
            minhas = self._minhas_na_conta()
        except Exception as exc:  # noqa: BLE001 - a conferência abaixo marca zero = False
            self._avisar_seguro(f"não consegui listar as máquinas para apagar: {str(exc)[:120]}")
            return
        for m in minhas:
            t = self._adotar(m)
            t.apagada = False
            t.fim = None
            self._apagar(t)
        try:
            vivas = {str(m.get("id")) for m in self._minhas_na_conta()}
        except Exception:  # noqa: BLE001
            return
        agora = self.relogio()
        for t in self.tentativas:
            if t.apagada:
                continue
            if not t.pod_id:  # a conta respondeu e não há máquina desta sessão: nunca ligou
                t.apagada, t.fim = True, t.inicio
                t.erro += "; a conta do RunPod não mostrou máquina nenhuma desta sessão"
            elif t.pod_id not in vivas:
                t.apagada = True
                t.fim = t.fim if t.fim is not None else agora

    def fechar(self) -> dict[str, Any]:
        """Apaga a máquina (se houver) e toda máquina com o nome desta sessão, e confere que
        sobrou zero máquina `fabrica-` e zero volume.

        Nunca levanta: o resultado fica em `self.conferencia` (o provedor decide o que dizer).
        Solta a trava "uma placa por vez" no fim, aconteça o que acontecer.
        """
        try:
            if self.atual is not None:
                self._apagar(self.atual)
            if self.tentativas or self._ultima_opcao is not None:
                self._apagar_pelo_nome()
            try:
                restantes = [{"id": m.get("id"), "nome": m.get("name"), "estado": m.get("status")}
                             for m in self._sobras()]  # fmt: skip
                volumes = self.api.volumes()
                falhas = [v for v in volumes if "erro" in v]
                self.conferencia = {
                    "maquinas_fabrica_restantes": restantes,
                    "volumes": volumes,
                    "zero": not restantes and not volumes,
                    "minhas_apagadas": all(t.apagada for t in self.tentativas),
                    **({"erro": "não consegui consultar os volumes: "
                        + "; ".join(str(v["erro"])[:120] for v in falhas)} if falhas else {}),
                }  # fmt: skip
            except Exception as exc:  # noqa: BLE001 - "não consegui ver" nunca vira "zero"
                self.conferencia = {
                    "zero": False, "erro": f"não consegui conferir a conta: {str(exc)[:200]}",
                    "minhas_apagadas": all(t.apagada for t in self.tentativas),
                }  # fmt: skip
        except Exception as exc:  # noqa: BLE001 - fechar nunca levanta
            self.conferencia = {
                "zero": False, "erro": f"falha ao fechar a sessão: {str(exc)[:200]}",
                "minhas_apagadas": all(t.apagada for t in self.tentativas),
            }  # fmt: skip
        finally:
            self._soltar_trava()
        return self.conferencia

    def aviso_de_sobra(self) -> str | None:
        """Texto para o fundador se alguma máquina NÃO sumiu ou a conferência final não deu
        zero (None = tudo apagado e conferido)."""
        presas = [t for t in self.tentativas if not t.apagada]
        if presas:
            t = presas[0]
            return (
                f"ATENÇÃO: a placa {t.pod_id or '(sem número: a criação não respondeu)'} não "
                "sumiu da conta do RunPod depois de apagada. Ela se apaga sozinha no prazo "
                f"({t.stop_at or 'hora marcada'}), mas rode agora `fabrica placa limpar` ou "
                "apague no site do RunPod."
            )
        c = self.conferencia
        if not c or c.get("zero", True):
            return None
        if c.get("maquinas_fabrica_restantes"):
            ids = ", ".join(str(m.get("id")) for m in c["maquinas_fabrica_restantes"])
            return f"ATENÇÃO: sobrou máquina da fábrica na conta do RunPod ({ids}): {LIMPAR}."
        if c.get("erro"):
            return (
                f"ATENÇÃO: {c['erro']}. Pode haver máquina ou disco cobrando: rode `fabrica placa "
                "estado` e, se aparecer máquina da fábrica, `fabrica placa limpar`."
            )
        return (
            "ATENÇÃO: há volume (disco) na conta do RunPod, que cobra mesmo parado. A fábrica "
            "não cria volumes: confira com `fabrica placa estado` e apague no site do RunPod."
        )


# ---------------------------------------------------------------- estado e limpeza da conta


def estado_da_conta(api: ApiRunPod) -> dict[str, Any]:
    """Saldo, máquinas e volumes (consulta grátis). Toda máquina com o prefixo da fábrica é
    sobra que cobra, esteja ou não nas tentativas registradas. Nunca levanta."""
    r: dict[str, Any] = {"tem_chave": api.tem_chave()}
    if not r["tem_chave"]:
        return r | {"o_que_fazer": "coloque RUNPOD_API_KEY no arquivo .env"}
    erros: list[str] = []
    try:
        r["saldo_usd"] = round(float(api.saldo()), 4)
    except Exception as exc:  # noqa: BLE001
        erros.append(f"saldo: {str(exc)[:150]}")
    try:
        maquinas = api.maquinas()
    except Exception as exc:  # noqa: BLE001
        maquinas = None
        erros.append(f"máquinas: {str(exc)[:150]}")
    r["maquinas"] = [
        {"id": m.get("id"), "nome": m.get("name"), "estado": m.get("status"),
         "da_fabrica": str(m.get("name", "")).startswith(PREFIXO)}
        for m in (maquinas or [])
    ]  # fmt: skip
    r["sobras_da_fabrica"] = [m for m in r["maquinas"] if m["da_fabrica"]]
    try:
        volumes = api.volumes()
    except Exception as exc:  # noqa: BLE001
        volumes = []
        erros.append(f"volumes: {str(exc)[:150]}")
    r["volumes"] = [v for v in volumes if "erro" not in v]
    erros += [f"volumes ({v.get('tipo')}): {str(v['erro'])[:150]}" for v in volumes if "erro" in v]
    r["erros"] = erros
    avisos = []
    if r["sobras_da_fabrica"]:
        avisos.append(f"ATENÇÃO: {LIMPAR}.")
    if r["volumes"]:
        avisos.append("ATENÇÃO: há volume (disco) na conta, que cobra mesmo parado: apague no "
                      "site do RunPod.")  # fmt: skip
    if erros:
        avisos.append("não consegui conferir tudo; rode de novo em 1 minuto.")
    r["aviso"] = " ".join(avisos) or None
    r["zero"] = maquinas is not None and not r["maquinas"] and not r["volumes"] and not erros
    return r


def limpar_sobras(api: ApiRunPod, *, dormir: Callable[[float], None] = time.sleep,
                  esperas: int = 6) -> dict[str, Any]:  # fmt: skip
    """Apaga TODA máquina com o prefixo da fábrica (ligada ou parada) e confere. Nunca toca
    em máquina de outro nome. Nunca levanta: diz o que apagou, o que falhou e o que restou."""
    try:
        alvo = [m for m in api.maquinas() if str(m.get("name", "")).startswith(PREFIXO)]
    except Exception as exc:  # noqa: BLE001
        return {"apagadas": [], "falhas": [], "restam": [],
                "erro": f"não consegui listar as máquinas: {str(exc)[:200]}"}  # fmt: skip
    pedidas: list[dict[str, Any]] = []
    falhas: list[dict[str, Any]] = []
    for m in alvo:
        item = {"id": str(m.get("id")), "nome": m.get("name")}
        try:
            api.apagar(item["id"])
            pedidas.append(item)
        except Exception as exc:  # noqa: BLE001 - segue apagando as outras
            falhas.append(item | {"erro": str(exc)[:200]})
    restam: list[dict[str, Any]] = []
    erro = ""
    for vez in range(max(1, esperas)):
        try:
            restam = [{"id": str(m.get("id")), "nome": m.get("name")} for m in api.maquinas()
                      if str(m.get("name", "")).startswith(PREFIXO)]  # fmt: skip
            erro = ""
        except Exception as exc:  # noqa: BLE001
            erro = f"não consegui conferir: {str(exc)[:200]}"
            restam = [{"id": i["id"], "nome": i["nome"]} for i in pedidas + falhas]
        if not restam:
            break
        for m in restam:  # pede de novo (DELETE repetido é inofensivo)
            with contextlib.suppress(Exception):
                api.apagar(m["id"])
        if vez < esperas - 1:
            dormir(10)
    ids_restam = {m["id"] for m in restam}
    return {
        "apagadas": [i for i in pedidas + falhas if i["id"] not in ids_restam],
        "falhas": falhas, "restam": restam, **({"erro": erro} if erro else {}),
    }  # fmt: skip

"""Sessão de placa no RunPod (API v2), reaproveitável pela bancada.

Só biblioteca padrão. A chave vem do `.env` da raiz do projeto (variável
RUNPOD_API_KEY) e NUNCA é impressa: nenhuma função devolve nem registra o valor.

Regras embutidas (SPEC-003, "Sessão de placa"):
- nome obrigatório com prefixo `fabrica-`;
- sem volume (nenhum `mounts`), só disco de contêiner;
- `stopAt` na criação;
- processo principal com prazo e `restarts = NEVER + terminateOnExit`
  (o contêiner some sozinho quando o prazo acaba);
- `apagar()` usa DELETE (terminar), nunca só parar;
- `limpar()` apaga qualquer máquina `fabrica-` que tenha sobrado.

Uso rápido pela linha de comando:
    python bancada/placa/runpod_sessao.py saldo
    python bancada/placa/runpod_sessao.py maquinas
    python bancada/placa/runpod_sessao.py placas [5090 ...]
    python bancada/placa/runpod_sessao.py limpar
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.runpod.io/v2"
PREFIXO = "fabrica-"
RAIZ = Path(__file__).resolve().parents[2]


class ErroRunPod(RuntimeError):
    pass


def _chave() -> str:
    env = RAIZ / ".env"
    for linha in env.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if linha.startswith("RUNPOD_API_KEY="):
            valor = linha.split("=", 1)[1].strip().strip('"').strip("'")
            if valor:
                return valor
    raise ErroRunPod("RUNPOD_API_KEY ausente no .env")


def _req(metodo: str, caminho: str, corpo: dict | None = None, *, tentativas: int = 4, timeout: float = 60):
    url = API + caminho
    dados = json.dumps(corpo).encode() if corpo is not None else None
    ultimo = None
    for i in range(tentativas):
        req = urllib.request.Request(url, data=dados, method=metodo)
        req.add_header("Authorization", "Bearer " + _chave())
        req.add_header("Accept", "application/json")
        req.add_header("User-Agent", "fabrica-bancada/0.1")
        if dados is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                txt = r.read().decode("utf-8", "replace")
                return json.loads(txt) if txt.strip() else {}
        except urllib.error.HTTPError as e:
            txt = e.read().decode("utf-8", "replace")[:2000]
            # 409/503 com Retry-After (contêiner subindo) e 429/5xx: tentar de novo
            if e.code in (409, 429, 500, 502, 503, 504) and i < tentativas - 1:
                espera = float(e.headers.get("Retry-After") or (2 + 3 * i))
                time.sleep(min(espera, 20))
                ultimo = f"HTTP {e.code}: {txt}"
                continue
            raise ErroRunPod(f"{metodo} {caminho} -> HTTP {e.code}: {txt}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            ultimo = repr(e)
            if i < tentativas - 1:
                time.sleep(2 + 3 * i)
                continue
            raise ErroRunPod(f"{metodo} {caminho} -> rede: {e!r}") from None
    raise ErroRunPod(f"{metodo} {caminho} -> {ultimo}")


# ---------------------------------------------------------------- consultas

def saldo() -> float:
    return float(_req("GET", "/billing/balance")["balanceAmount"])


def maquinas() -> list[dict]:
    r = _req("GET", "/pods?includeClusterPods=true")
    return r.get("pods", r if isinstance(r, list) else [])


def volumes() -> dict:
    out = {}
    for tipo in ("network-volumes", "global-volumes", "external-volumes"):
        try:
            r = _req("GET", "/" + tipo)
            itens = r.get("networkVolumes") or r.get("globalVolumes") or r.get("externalVolumes") \
                or r.get("volumes") or r.get("items") or (r if isinstance(r, list) else [])
            if isinstance(r, dict) and not itens:
                itens = [v for k, v in r.items() if isinstance(v, list) for v in v]
            out[tipo] = itens
        except ErroRunPod as e:
            out[tipo] = f"erro: {e}"
    return out


def placas(filtro: list[str] | None = None, cloud: str = "COMMUNITY") -> list[dict]:
    r = _req("GET", f"/catalog/gpus?include=AVAILABILITY&product=POD&cloud={cloud}")
    gpus = r.get("gpus", [])
    if filtro:
        gpus = [g for g in gpus if any(f.lower() in (g.get("id", "") + g.get("name", "")).lower() for f in filtro)]
    return gpus


def maquina(pod_id: str) -> dict:
    return _req("GET", f"/pods/{pod_id}")


# ---------------------------------------------------------------- ciclo de vida

def criar(
    *,
    nome: str,
    imagem: str,
    gpu_id: str,
    nuvem: str,
    disco_gb: int,
    prazo_min: int,
    comando_principal: str,
    env: dict[str, str] | None = None,
    portas: list[str] | None = None,
    ram_min_gb: int | None = None,
    cuda_min: str | None = None,
) -> dict:
    """Cria a máquina com as três travas da criação.

    - `stopAt` = agora + prazo_min + 5 min (parada pelo próprio RunPod);
    - processo principal `bash -c "<comando>; ... timeout"` com restarts NEVER +
      terminateOnExit: quando o prazo do processo acaba, a máquina é APAGADA;
    - sem `mounts` (nenhum volume).
    """
    if not nome.startswith(PREFIXO):
        raise ErroRunPod(f"nome precisa começar com {PREFIXO!r}")
    stop_at = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=prazo_min + 5)).replace(microsecond=0)
    gpu: dict = {"id": gpu_id, "count": 1}
    if ram_min_gb:
        gpu["minRamPerGpu"] = ram_min_gb
    if cuda_min:
        gpu["minCudaVersion"] = cuda_min
    corpo = {
        "name": nome,
        "cloud": nuvem,
        "image": imagem,
        "gpu": gpu,
        "disk": disco_gb,
        "entrypoint": ["/bin/bash", "-c"],
        "cmd": [comando_principal],
        "ports": portas or [],
        "env": env or {},
        "stopAt": stop_at.isoformat().replace("+00:00", "Z"),
        "restarts": {"policy": "NEVER", "terminateOnExit": True},
    }
    return _req("POST", "/pods", corpo, tentativas=1, timeout=120)


def apagar(pod_id: str) -> None:
    try:
        _req("DELETE", f"/pods/{pod_id}", tentativas=5)
    except ErroRunPod as e:
        if "404" in str(e):
            return
        raise


def limpar() -> list[str]:
    apagadas = []
    for p in maquinas():
        if str(p.get("name", "")).startswith(PREFIXO):
            apagar(p["id"])
            apagadas.append(p["id"])
    return apagadas


def executar(pod_id: str, comando: str, timeout: int = 20) -> dict:
    """Roda `sh -c comando` dentro da máquina (endpoint exec, sem SSH)."""
    return _req("POST", f"/pods/{pod_id}/exec",
                {"command": ["sh", "-c", comando], "timeoutSeconds": max(1, min(25, timeout))},
                tentativas=6, timeout=60)


def esperar_rodando(pod_id: str, limite_s: int = 900, a_cada: int = 10) -> dict:
    t0 = time.time()
    ultimo = None
    while time.time() - t0 < limite_s:
        p = maquina(pod_id)
        est = p.get("status")
        if est != ultimo:
            print(f"  [{int(time.time()-t0)}s] estado da máquina: {est}", flush=True)
            ultimo = est
        if est == "RUNNING":
            return p
        if est in ("EXITED", "TERMINATED", "DEAD", "FAILED"):
            raise ErroRunPod(f"máquina terminou antes de subir: {est}")
        time.sleep(a_cada)
    raise ErroRunPod(f"máquina não ficou pronta em {limite_s}s (último estado {ultimo})")


def conferir_zero() -> dict:
    ms = maquinas()
    vs = volumes()
    return {
        "maquinas": [{"id": m.get("id"), "nome": m.get("name"), "estado": m.get("status")} for m in ms],
        "volumes": vs,
    }


if __name__ == "__main__":
    acao = sys.argv[1] if len(sys.argv) > 1 else "saldo"
    if acao == "saldo":
        print(f"saldo: US$ {saldo():.4f}")
    elif acao == "maquinas":
        print(json.dumps(conferir_zero(), indent=1, ensure_ascii=False))
    elif acao == "placas":
        for nuvem in ("COMMUNITY", "SECURE"):
            for g in placas(sys.argv[2:] or None, nuvem):
                print(nuvem, json.dumps(g, ensure_ascii=False))
    elif acao == "limpar":
        print("apagadas:", limpar())
        print(json.dumps(conferir_zero(), indent=1, ensure_ascii=False))
    else:
        print(__doc__)

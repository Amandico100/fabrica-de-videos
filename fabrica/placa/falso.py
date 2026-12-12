# ruff: noqa: E501  (chamadas e textos ao fundador ficam numa linha só; fmt: skip nos blocos)
"""RunPod de mentira: nenhuma chamada sai desta máquina, nenhum centavo é gasto.

Usado pelos testes e pelo provedor `simulado-placa`. A "máquina" é uma pasta local que faz o
papel de `/root/prova`; os comandos que a fábrica manda (instalar, subir o ComfyUI, gerar,
trocar a voz) são reconhecidos e "executados" na hora:
- gerar = o vídeo-guia com a cor trocada e a faixa "SIMULADO - sem IA" queimada;
- trocar a voz = a mesma fala copiada (ninguém converteu voz nenhuma).
Tudo o que sai daqui é rotulado "simulado" pelo provedor. O relógio também é de mentira:
esperar não espera, só avança o relógio.
"""

from __future__ import annotations

import itertools
import json
import re
import shlex
import shutil
from pathlib import Path
from typing import Any

from fabrica.media import audio, ffmpeg
from fabrica.placa.sessao import ErroPlaca, Opcao

W = "/root/prova"


class RelogioFalso:
    def __init__(self, inicio: float = 1000.0) -> None:
        self.agora = inicio

    def __call__(self) -> float:
        return self.agora

    def dormir(self, segundos: float) -> None:
        self.agora += float(segundos)


class MaquinaFalsa:
    """Máquina de mentira numa pasta local. `falhar`: {"geracao", "voz", "setup", "saude"}."""

    def __init__(self, pasta: Path, relogio: RelogioFalso, *, falhar: set[str],
                 segundos_por_geracao: float, estados: dict[str, Any]) -> None:  # fmt: skip
        self.pasta, self.relogio, self.falhar = pasta, relogio, falhar
        self.segundos_por_geracao = segundos_por_geracao
        self.estados = estados  # compartilhado com a ApiFalsa (para o teste olhar)
        self.comandos: list[str] = estados.setdefault("comandos", [])

    def _local(self, remoto: str) -> Path:
        return self.pasta / remoto.lstrip("/")

    def enviar(self, local: Path, remoto: str) -> None:
        destino = self._local(remoto)
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local, destino)
        self.relogio.dormir(1)

    def baixar(self, remoto: str, local: Path) -> bool:
        origem = self._local(remoto)
        if not origem.is_file():
            return False
        local.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origem, local)
        self.relogio.dormir(1)
        self.estados.setdefault("baixados", []).append(remoto)
        return True

    def ler(self, remoto: str) -> str:
        p = self._local(remoto)
        return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""

    def _escrever(self, remoto: str, texto: str) -> None:
        p = self._local(remoto)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")

    def rodar(self, comando: str) -> str:
        self.comandos.append(comando)
        self.relogio.dormir(1)
        if comando.strip() == "echo ok":
            return "ok"
        if achado := re.match(r"tail -n (\d+) (\S+)", comando.strip()):
            registro = self._local(achado.group(2))
            if not registro.is_file():
                return ""
            linhas = registro.read_text(encoding="utf-8", errors="replace").splitlines()
            return "\n".join(linhas[-int(achado.group(1)):])
        if achado := re.fullmatch(r"test -f (\S+) && echo sim", comando.strip()):
            return "sim" if self._local(achado.group(1)).is_file() else ""
        if "saude.sh" in comando and "nohup" in comando:
            if "saude" in self.falhar:
                self._escrever(f"{W}/saude.txt", "SAUDE_FIM\n")
            else:
                self._escrever(f"{W}/saude.txt", "NVIDIA GeForce RTX 5090, 32607 MiB\nnvidia_smi_ok\n"
                               "matmul_ok tflops=100\ndisco_livre=120G\nvelocidade_mb_s=300.0 "
                               "tamanho=1264219396\nSAUDE_FIM\n")  # fmt: skip
            return ""
        # Voz aberta (narração, fabrica/placa/narracao.py): antes do setup.sh, que o nome contém.
        if "tts_setup.sh" in comando and "nohup" in comando:
            self.relogio.dormir(120)
            self._escrever(f"{W}/TTS_FALHOU" if "tts_ambiente" in self.falhar else f"{W}/TTS_OK",
                           "erro de mentira\n" if "tts_ambiente" in self.falhar else "")  # fmt: skip
            return ""
        if "tts.sh" in comando and "nohup" in comando:
            self._tts()
            return ""
        # Fala para fala (fabrica/placa/fala_para_fala.py): só o ambiente do Seed-VC.
        if "vc_setup.sh" in comando and "nohup" in comando:
            self.relogio.dormir(150)
            self._escrever(f"{W}/VOZ_FALHOU" if "voz" in self.falhar else f"{W}/VOZ_OK",
                               "erro de mentira no ambiente da voz\n" if "voz" in self.falhar else "")
            self._escrever(f"{W}/out/vc_setup.txt", "ok\n")  # o setup de verdade cria out/
            self.estados.setdefault("vc_setup", []).append(comando)
            return ""
        # Fala nova e apresentador (fabrica/placa/fala.py): InfiniteTalk de mentira.
        if "setup_fala.sh" in comando and "nohup" in comando:
            self.relogio.dormir(90)
            if "fala_setup" in self.falhar:
                self._escrever(f"{W}/FALA_FALHOU", "o peso wan do InfiniteTalk não baixou (de mentira)")
            else:
                self._escrever(f"{W}/FALA_OK", "pronto")
            self.estados.setdefault("setup_fala", []).append(comando)
            return ""
        if "cliente_fala.py" in comando:
            self._fala(comando)
            return ""
        if "setup.sh" in comando and "nohup" in comando:
            self.relogio.dormir(60)
            if "setup" in self.falhar:
                self._escrever(f"{W}/imports.txt", "erro\nimports_rc=1\n")
                self._escrever(f"{W}/SETUP_OK", "pronto")
                return ""
            self._escrever(f"{W}/imports.txt", "torch 2.9.1 12.8 True RTX 5090\nimports_rc=0\n")
            self._escrever(f"{W}/pip.log", "pip_rc=0\n")
            self._escrever(f"{W}/SETUP_OK", "pronto")
            self._escrever(f"{W}/V2_PESO_OK", "")
            if "VOZ=1" in comando:
                self._escrever(f"{W}/VOZ_FALHOU" if "voz" in self.falhar else f"{W}/VOZ_OK",
                               "erro de mentira no ambiente da voz\n" if "voz" in self.falhar else "")
            if "SAGE=1" in comando:
                self._escrever(f"{W}/SAGE_OK", "")
            if "CAMADAS=1" in comando:
                self._escrever(f"{W}/CAM_FALHOU" if "camadas" in self.falhar else f"{W}/CAM_OK", "")
            if "FUNDO=1" in comando:
                self._escrever(f"{W}/FUNDO_OK", "")
            self.estados["setup"] = comando
            return ""
        if "servidor.sh" in comando:
            self.estados.setdefault("servidor", []).append("sage" if "sage" in comando else "")
            return ""
        if "object_info" in comando:
            return "NOS True\nVIVO"
        if "cliente_wan.py" in comando:
            self._gerar(comando)
            return ""
        if "cliente_camadas.py" in comando:
            self._camadas(comando)
            return ""
        if "voz.sh" in comando:
            self._voz(comando)
            return ""
        return ""

    def _gerar(self, comando: str) -> None:
        partes = shlex.split(comando.split("cliente_wan.py", 1)[1].split(">", 1)[0])
        args = dict(zip(partes[::2], partes[1::2], strict=False))
        nome = args["--nome"]
        self.relogio.dormir(self.segundos_por_geracao)
        self.estados.setdefault("geracoes", []).append(args)
        if "sem_memoria" in self.falhar:
            met = {"status": "error", "erro": {"node_type": "SamplerCustom", "exception_message":
                   "Allocation on device. torch.OutOfMemoryError: CUDA out of memory (de mentira)"}}
        elif "geracao" in self.falhar or f"geracao:{nome}" in self.falhar:
            met = {"status": "error", "erro": {"exception_message": "falha de mentira"}}
        else:
            guia = self._local(f"{W}/{args['--guia']}")
            saida = self._local(f"{W}/out/{nome}.mp4")
            saida.parent.mkdir(parents=True, exist_ok=True)
            w, h = int(args.get("--w", 480)), int(args.get("--h", 832))
            faixa = ffmpeg.drawtext("SIMULADO - sem IA", x="(w-text_w)/2", y="h-text_h-24",
                                    size=22, box="red@0.75")  # fmt: skip
            seed = int(args.get("--seed", 42))
            ffmpeg._ffmpeg(
                "-i", str(guia),
                "-vf", f"scale={w}:{h},hue=h={seed % 300 + 30},{faixa}",
                "-r", str(args.get("--fps", 24)), "-frames:v", str(args.get("--quadros", 121)),
                "-an", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                str(saida),
            )  # fmt: skip
            met = {"status": "success", "execucao_s": self.segundos_por_geracao}
        self._escrever(f"{W}/out/{nome}.json", json.dumps(met))
        self._escrever(f"{W}/out/{nome}.done", f"status={met['status']}\n")

    def _camadas(self, comando: str) -> None:
        """Fundo de mentira (a imagem do cenário com a cor andando) e recorte de mentira (uma
        elipse no centro). Nada disso é IA."""
        import av
        import numpy as np

        partes = shlex.split(comando.split("cliente_camadas.py", 1)[1].split(">", 1)[0])
        tipo, args = partes[0], dict(zip(partes[1::2], partes[2::2], strict=False))
        nome = args["--nome"]
        self.estados.setdefault("camadas", []).append({"tipo": tipo, **args})
        ok = "recorte" not in self.falhar
        if tipo == "fundo":
            self.relogio.dormir(300)
            ffmpeg._ffmpeg("-loop", "1", "-i", str(self._local(f"{W}/{args['--imagem']}")),
                           "-vf", f"scale={args['--w']}:{args['--h']},hue=h=t*40", "-r", "16",
                           "-frames:v", args.get("--quadros", "81"), "-c:v", "libx264", "-preset", "ultrafast",
                           "-pix_fmt", "yuv420p", str(self._local(f"{W}/out/{nome}.mp4")))  # fmt: skip
        elif ok:
            self.relogio.dormir(60)
            with av.open(str(self._local(f"{W}/{args['--video']}"))) as c:
                n = sum(1 for _ in c.decode(video=0))
            w, h = int(args["--w"]), int(args["--h"])
            yy, xx = np.mgrid[0:h, 0:w]
            elipse = (((xx - w / 2) / (w * 0.3)) ** 2 + ((yy - h * 0.55) / (h * 0.35)) ** 2 <= 1).astype(np.uint8) * 255
            pilha = np.repeat(elipse[None], n, axis=0)
            np.savez_compressed(self._local(f"{W}/out/{nome}_sam.npz"), obj0=pilha)
            np.savez_compressed(self._local(f"{W}/out/{nome}_biref.npz"), alpha=pilha)
            if "--extra" in args:
                np.savez_compressed(self._local(f"{W}/out/{nome}_extra.npz"), obj0=pilha)
        status = "success" if ok or tipo == "fundo" else "error"
        self._escrever(f"{W}/out/{nome}.done", f"status={status}\n")

    def _fala(self, comando: str) -> None:
        """InfiniteTalk de mentira: a entrada (vídeo ou imagem) com a cor trocada e a faixa
        SIMULADO, a 25 qps, com os quadros pedidos. Nenhuma boca mexe: não é IA.
        `falhar`: "fala" (todas as gerações falham) ou "fala:<nome>" (só essa)."""
        partes = shlex.split(comando.split("cliente_fala.py", 1)[1].split(">", 1)[0])
        args = dict(zip(partes[::2], partes[1::2], strict=False))
        nome = args["--nome"]
        self.relogio.dormir(self.segundos_por_geracao)
        self.estados.setdefault("falas", []).append(args)
        if "fala" in self.falhar or f"fala:{nome}" in self.falhar:
            met = {"status": "error", "erro": {"exception_message": "falha de mentira"}}
        else:
            saida = self._local(f"{W}/out/{nome}.mp4")
            saida.parent.mkdir(parents=True, exist_ok=True)
            w, h, quadros = int(args["--w"]), int(args["--h"]), args["--quadros"]
            faixa = ffmpeg.drawtext("SIMULADO - sem IA", x="(w-text_w)/2", y="h-text_h-24",
                                    size=22, box="red@0.75")  # fmt: skip
            seed = int(args.get("--seed", 2))
            if args["--modo"] == "v2v":
                entrada = ["-i", str(self._local(f"{W}/{args['--video']}"))]
            else:
                entrada = ["-loop", "1", "-i", str(self._local(f"{W}/{args['--imagem']}"))]
            ffmpeg._ffmpeg(*entrada, "-vf", f"scale={w}:{h},hue=h={seed * 47 % 300 + 30},{faixa}",
                           "-r", "25", "-frames:v", str(quadros), "-an", "-c:v", "libx264",
                           "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(saida))  # fmt: skip
            met = {"status": "success", "execucao_s": self.segundos_por_geracao}
        self._escrever(f"{W}/out/{nome}.json", json.dumps(met))
        self._escrever(f"{W}/out/{nome}.done", f"status={met['status']}\n")

    def _tts(self) -> None:
        """Narração de mentira: um tom (nunca IA) com ~14 letras por segundo de duração, a 48 kHz
        como o VoxCPM2, com o começo e o fim de cada frase. `falhar`: "tts_ambiente" (o
        ambiente não instala), "tts" (todas as falas falham), "tts:<n>" (só a n-ésima, 1 = a
        primeira da fila), "tts_para" (a fila para no meio: só a 1ª fala sai)."""
        if (self._local(f"{W}/TTS_FALHOU")).is_file():
            self._escrever(f"{W}/out/TTS_FIM", "ambiente_da_voz_falhou\n")
            return
        self._local(f"{W}/out").mkdir(parents=True, exist_ok=True)
        fila = json.loads(self.ler(f"{W}/in/tts_fila.json") or '{"itens": []}')
        self.estados.setdefault("tts_filas", []).append(fila)
        progresso = []
        for n, item in enumerate(fila["itens"], start=1):
            nome = item["nome"]
            if "tts_para" in self.falhar and n > 1:
                break
            if "tts" in self.falhar or f"tts:{n}" in self.falhar:
                self._escrever(f"{W}/out/{nome}.erro", "falha de mentira")
                progresso.append(f"{nome} 1")
                continue
            marcas, pos = [], 0.0
            for i, texto in enumerate(item["pedacos"]):
                if i:
                    pos += float(item.get("pausa_s", 0.15))
                dur = max(0.5, len(texto) / 14)
                marcas.append({"texto": texto, "inicio": round(pos, 3), "fim": round(pos + dur, 3)})
                pos += dur
            self.relogio.dormir(pos * 0.7)
            freq = 150 + (int(item.get("semente", 42)) * 37) % 200
            ffmpeg._ffmpeg("-f", "lavfi", "-t", f"{pos:.3f}", "-i", f"sine=frequency={freq}:sample_rate=48000",
                           "-ac", "1", str(self._local(f"{W}/out/{nome}.wav")))  # fmt: skip
            self._escrever(f"{W}/out/{nome}.json", json.dumps({"pedacos": marcas, "sr": 48000, "duracao_s": round(pos, 3),
                                                               "segundos_geracao": round(pos * 0.7, 2)}))  # fmt: skip
            progresso.append(f"{nome} 0")
        self._escrever(f"{W}/out/progresso.txt", "".join(f"{p}\n" for p in progresso))
        if "tts_para" not in self.falhar:
            self._escrever(f"{W}/out/TTS_FIM", "fim\n")

    def _voz(self, comando: str) -> None:
        partes = shlex.split(comando.split("voz.sh", 1)[1].split(">", 1)[0])
        nomes = partes[1:]
        self.relogio.dormir(5 * len(nomes))
        if "voz" in self.falhar:  # como o voz.sh de verdade quando o ambiente não instalou
            self._escrever(f"{W}/out/VOZ_FIM", "ambiente_da_voz_falhou\n")
            return
        linhas = []
        for nome in nomes:
            if "voz" in self.falhar:
                linhas.append(f"{nome} 1")
                continue
            # Voz de mentira = um tom com a duração da fala. Nunca a fala original: nem no
            # simulado o som gravado do original chega ao vídeo final.
            fala = self._local(f"{W}/in/{nome}_fala.wav")
            dur = audio.duracao(fala) if fala.is_file() else 1.0
            self._local(f"{W}/out").mkdir(parents=True, exist_ok=True)  # o comando faz mkdir -p out
            ffmpeg._ffmpeg("-f", "lavfi", "-t", f"{dur:.3f}", "-i", "sine=frequency=220:sample_rate=44100",
                           "-ac", "1", str(self._local(f"{W}/out/{nome}_voz.wav")))  # fmt: skip
            linhas.append(f"{nome} 0")
        self._escrever(f"{W}/out/VOZ_FIM", "\n".join(linhas) + "\n")


class ApiFalsa:
    """API do RunPod de mentira. Guarda tudo o que foi pedido em `pedidos` para o teste olhar.

    `falhar`: {"criar", "subir", "apagar", "sem_placa", "saude", "setup", "geracao",
    "geracao:<nome>", "voz"} e os modos de falha de dinheiro:
    - "criar_estoura": a 1ª criação liga a máquina e DEPOIS dá erro (prazo estourado/500);
    - "listar": a consulta de máquinas dá erro; "listar_depois_de_criar": só depois da 1ª
      criação;
    - "apagar_incompleto", "apagar_ssl", "apagar_json": o DELETE levanta o erro cru de rede
      (`IncompleteRead`, `SSLError`, JSON inválido), como a biblioteca faria;
    - "volumes": a consulta de volumes falha (vem o item com "erro", como na API de verdade).
    `sobras`: máquinas `fabrica-` que já estão na conta.
    """

    nome_trava = "placa_simulada"  # a trava "uma placa por vez" da placa de mentira

    def __init__(self, pasta: Path, *, relogio: RelogioFalso | None = None, saldo: float = 10.0,
                 opcoes: list[Opcao] | None = None, falhar: set[str] | None = None,
                 segundos_por_geracao: float = 140.0, chave: bool = True,
                 sobras: list[dict[str, Any]] | None = None) -> None:  # fmt: skip
        self.pasta = Path(pasta)
        self.relogio = relogio or RelogioFalso()
        self._saldo = saldo
        self._opcoes = opcoes if opcoes is not None else [
            Opcao("NVIDIA GeForce RTX 5090", "SECURE", 1.39),
            Opcao("NVIDIA A40", "SECURE", 0.59),
        ]  # fmt: skip
        self.falhar = set(falhar or ())
        self.segundos_por_geracao = segundos_por_geracao
        self._chave = chave
        self.pods: dict[str, dict[str, Any]] = {m["id"]: m for m in (sobras or [])}
        self.pedidos: list[dict[str, Any]] = []
        self.apagados: list[str] = []
        self.estados: dict[str, Any] = {}
        self._ids = itertools.count(1)

    def tem_chave(self) -> bool:
        return self._chave

    def saldo(self) -> float:
        return self._saldo

    def opcoes(self) -> list[Opcao]:
        return [] if "sem_placa" in self.falhar else list(self._opcoes)

    def criar(self, **kw: Any) -> dict[str, Any]:
        if "criar" in self.falhar:
            raise ErroPlaca("RunPod recusou (de mentira): sem estoque")
        if not str(kw.get("nome", "")).startswith("fabrica-"):
            raise ErroPlaca("nome sem prefixo")
        pod_id = f"falso{next(self._ids)}"
        self.pedidos.append(kw | {"id": pod_id})
        self.pods[pod_id] = {"id": pod_id, "name": kw["nome"],
                             "status": "DEAD" if "subir" in self.falhar else "RUNNING"}  # fmt: skip
        if "criar_estoura" in self.falhar:
            self.falhar.discard("criar_estoura")  # só a 1ª: a máquina ligou, a resposta não veio
            raise ErroPlaca("RunPod POST /pods -> rede: TimeoutError('The read operation timed out')")
        return {"id": pod_id, "stopAt": "2026-12-11T23:59:00Z"}

    def estado(self, pod_id: str) -> str:
        self.relogio.dormir(5)
        return str(self.pods.get(pod_id, {}).get("status") or "TERMINATED")

    def apagar(self, pod_id: str) -> None:
        if "apagar" in self.falhar:
            raise ErroPlaca("RunPod não respondeu ao apagar (de mentira)")
        if "apagar_incompleto" in self.falhar:
            import http.client

            raise http.client.IncompleteRead(b"{", 10)
        if "apagar_ssl" in self.falhar:
            import ssl

            raise ssl.SSLError("EOF occurred in violation of protocol (de mentira)")
        if "apagar_json" in self.falhar:
            json.loads("{resposta cortada")
        self.pods.pop(pod_id, None)
        self.apagados.append(pod_id)

    def maquinas(self) -> list[dict[str, Any]]:
        if "listar" in self.falhar or ("listar_depois_de_criar" in self.falhar and self.pedidos):
            raise ErroPlaca("RunPod GET /pods -> rede: ConnectionResetError (de mentira)")
        return list(self.pods.values())

    def volumes(self) -> list[dict[str, Any]]:
        if "volumes" in self.falhar:
            return [{"tipo": "network-volumes", "erro": "RunPod GET /network-volumes -> HTTP 500 (de mentira)"}]
        return []

    def maquina(self, pod_id: str) -> MaquinaFalsa:
        pasta = self.pasta / re.sub(r"\W", "_", pod_id)
        pasta.mkdir(parents=True, exist_ok=True)
        falhas = {f for f in self.falhar if f in ("saude", "setup", "voz", "geracao", "camadas", "recorte", "sem_memoria")
                  or f.startswith("geracao:")
                  or f in ("tts", "tts_ambiente", "tts_para") or f.startswith("tts:")
                  or f in ("fala", "fala_setup") or f.startswith("fala:")}  # fmt: skip
        return MaquinaFalsa(pasta, self.relogio, falhar=falhas,
                            segundos_por_geracao=self.segundos_por_geracao, estados=self.estados)  # fmt: skip

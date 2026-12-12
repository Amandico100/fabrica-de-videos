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
                self._escrever(f"{W}/VOZ_FALHOU" if "voz" in self.falhar else f"{W}/VOZ_OK", "")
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
        if "geracao" in self.falhar or f"geracao:{nome}" in self.falhar:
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

    def _voz(self, comando: str) -> None:
        partes = shlex.split(comando.split("voz.sh", 1)[1].split(">", 1)[0])
        nomes = partes[1:]
        self.relogio.dormir(5 * len(nomes))
        linhas = []
        for nome in nomes:
            if "voz" in self.falhar:
                linhas.append(f"{nome} 1")
                continue
            # Voz de mentira = um tom com a duração da fala. Nunca a fala original: nem no
            # simulado o som gravado do original chega ao vídeo final.
            fala = self._local(f"{W}/in/{nome}_fala.wav")
            dur = audio.duracao(fala) if fala.is_file() else 1.0
            ffmpeg._ffmpeg("-f", "lavfi", "-t", f"{dur:.3f}", "-i", "sine=frequency=220:sample_rate=44100",
                           "-ac", "1", str(self._local(f"{W}/out/{nome}_voz.wav")))  # fmt: skip
            linhas.append(f"{nome} 0")
        self._escrever(f"{W}/out/VOZ_FIM", "\n".join(linhas) + "\n")


class ApiFalsa:
    """API do RunPod de mentira. Guarda tudo o que foi pedido em `pedidos` para o teste olhar.

    `falhar`: {"criar", "subir", "apagar", "sem_placa", "saude", "setup", "geracao",
    "geracao:<nome>", "voz"}. `sobras`: máquinas `fabrica-` que já estão na conta.
    """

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
        return {"id": pod_id, "stopAt": "2026-12-11T23:59:00Z"}

    def estado(self, pod_id: str) -> str:
        self.relogio.dormir(5)
        return str(self.pods.get(pod_id, {}).get("status") or "TERMINATED")

    def apagar(self, pod_id: str) -> None:
        if "apagar" in self.falhar:
            raise ErroPlaca("RunPod não respondeu ao apagar (de mentira)")
        self.pods.pop(pod_id, None)
        self.apagados.append(pod_id)

    def maquinas(self) -> list[dict[str, Any]]:
        return list(self.pods.values())

    def volumes(self) -> list[dict[str, Any]]:
        return []

    def maquina(self, pod_id: str) -> MaquinaFalsa:
        pasta = self.pasta / re.sub(r"\W", "_", pod_id)
        pasta.mkdir(parents=True, exist_ok=True)
        falhas = {f for f in self.falhar if f in ("saude", "setup", "voz", "geracao", "camadas", "recorte")
                  or f.startswith("geracao:")}  # fmt: skip
        return MaquinaFalsa(pasta, self.relogio, falhar=falhas,
                            segundos_por_geracao=self.segundos_por_geracao, estados=self.estados)  # fmt: skip

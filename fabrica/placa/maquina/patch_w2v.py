"""Roda NA PLACA: remendo de compatibilidade do ComfyUI-WanVideoWrapper com o transformers 5.

Com o transformers 5, o wav2vec2 deixou de devolver `hidden_states` mesmo com
`output_hidden_states=True`, e o nó MultiTalkWav2VecEmbeds caía (prova 23, 11/12/2026). O remendo
captura a saída de cada camada do codificador com ganchos e usa essa lista quando `hidden_states`
vem vazio. É o MESMO remendo que rodou na prova 23 (reconstruído do registro da sessão; só o nome
da variável do laço mudou), agora idempotente: rodar duas vezes não remenda duas vezes.
"""

from pathlib import Path

ALVO = Path("/root/ComfyUI/custom_nodes/ComfyUI-WanVideoWrapper/multitalk/nodes.py")
MARCA = "# fabrica: transformers 5"
CHAMADA = ("            embeddings = wav2vec2(audio_feature.to(dtype), seq_len=int(video_length), "
           "output_hidden_states=True)")
PILHA = "            audio_emb = torch.stack(embeddings.hidden_states[1:], dim=1).squeeze(0)"


def remendar(texto: str) -> str:
    if MARCA in texto:
        return texto
    assert CHAMADA in texto, "linha da chamada não encontrada"
    texto = texto.replace(
        CHAMADA,
        "            _cap = []\n"
        "            _hk = [_cam.register_forward_hook(lambda m, i, o: _cap.append(o[0] if isinstance(o, (tuple, list)) else o)) for _cam in wav2vec2.encoder.layers]\n"  # noqa: E501
        + CHAMADA + "\n"
        "            for _h in _hk:\n"
        "                _h.remove()",
        1,
    )
    assert PILHA in texto, "linha do stack não encontrada"
    return texto.replace(
        PILHA,
        "            _hsx = embeddings.hidden_states if getattr(embeddings, 'hidden_states', None) is not None else (None,) + tuple(_cap)  " + MARCA + "\n"  # noqa: E501
        "            audio_emb = torch.stack(_hsx[1:], dim=1).squeeze(0)",
        1,
    )


if __name__ == "__main__":
    antes = ALVO.read_text()
    depois = remendar(antes)
    if depois != antes:
        ALVO.write_text(depois)
        print("patch ok")
    else:
        print("patch ja aplicado")

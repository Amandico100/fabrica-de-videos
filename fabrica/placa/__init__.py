"""Placa alugada por tempo dentro do motor (receita `modelar` no modo "animar a imagem-base").

- `custo`: níveis de qualidade (rascunho, padrão, máximo) e a estimativa em R$ por minuto, com a
  marca de cada número (📊 medido, 🧮 calculado, 💭 estimado).
- `sessao`: a sessão de placa no RunPod (liga uma máquina com prazo e teto, apaga sempre, confere
  que sobrou zero). Tudo que fala com a rede fica atrás de `ApiRunPod`, que o teste troca.
- `falso`: o RunPod de mentira (sem rede, sem dinheiro), usado pelos testes e pelo provedor
  simulado. O que sai dele é sempre "simulado".
- `fluxo`: o que roda numa sessão: instala, gera cada tomada, troca a voz, baixa cada saída assim
  que fica pronta e monta cada tomada na CPU local.
- `maquina/`: os scripts que rodam DENTRO da placa (copiados e adaptados de `bancada/placa/`).
"""

from pathlib import Path

PASTA_MAQUINA = Path(__file__).resolve().parent / "maquina"

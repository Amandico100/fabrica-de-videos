"""Redes ligadas ao painel: contas, números e postagem (ver ``base.py`` para o contrato).

``CAMINHOS`` é a decisão de caminho por rede (item A da frente), na forma que o painel mostra.
Marcas: 📊 confirmado na documentação ou medido em 2026-12-11 · 💭 estimativa · ❓ não
confirmado.
"""

from __future__ import annotations

from typing import Any

CAMINHOS: dict[str, dict[str, Any]] = {
    "tiktok": {
        "ler": "leitura pública (perfil inteiro: visualizações, curtidas, comentários; por "
               "vídeo também compartilhamentos) 📊",
        "publicar": "Upload-Post (integração auditada do TikTok; direto ou como rascunho) 📊",
        "recomendado": "uploadpost", "nota": 85,
        "dono_faz": "conectar o TikTok pelo link do painel (1 min) depois de assinar o "
                    "Upload-Post; marcar produto do TikTok Shop continua no app",
    },
    "instagram": {
        "ler": "leitura pública falhou no teste (perfil, Reels e post pedem login) 📊; números "
               "pelo Upload-Post (alcance, visualizações, salvos) ou digitados",
        "publicar": "Upload-Post (Reels, selo de IA) 📊",
        "recomendado": "uploadpost", "nota": 82,
        "dono_faz": "conta profissional; conectar pelo link do painel (1 min)",
    },
    "facebook": {
        "ler": "pelo Upload-Post (Página); leitura pública de vídeo e Reels falhou no teste 📊",
        "publicar": "Upload-Post (Reels na Página, selo de IA) 📊",
        "recomendado": "uploadpost", "nota": 75,
        "dono_faz": "Página da marca; conectar pelo link do painel e informar a Página",
    },
    "youtube": {
        "ler": "leitura pública (perfil e vídeo) 📊; ou chave simples do YouTube",
        "publicar": "API oficial do YouTube (grátis) ou Upload-Post 📊",
        "recomendado": "youtube", "nota": 80,
        "dono_faz": "uma vez: projeto no Google Cloud (15 min); depois 'Conectar' por canal",
    },
    "kwai": {
        "ler": "sem leitura automática (yt-dlp não tem Kwai; travou no teste) 📊: números "
               "digitados",
        "publicar": "sem porta oficial nem agregador ❓: pasta pronta + o dono posta + cola o "
                    "link",
        "recomendado": "manual", "nota": 60,
        "dono_faz": "postar no app e colar o link; digitar os números de vez em quando",
    },
    "shopee": {
        "ler": "vídeos: sem leitura automática ❓; vendas e comissões: API oficial do afiliado "
               "ou relatório CSV",
        "publicar": "sem porta de postagem ❓: pasta pronta",
        "recomendado": "manual", "nota": 65,
        "dono_faz": "postar no app; gerar App ID da Open API do afiliado (5 min) ou importar CSV",
    },
}  # fmt: skip

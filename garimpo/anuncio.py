"""Gera título, descrição e imagens do anúncio com a OpenAI (ChatGPT)."""
from __future__ import annotations

import base64
import json
from pathlib import Path

from . import DADOS, segredo
from .http import pedir, sessao

API = "https://api.openai.com/v1"

PROMPT = """Você é especialista em anúncios de marketplace no Brasil.
Crie um anúncio para uma peça impressa em 3D.

Produto: {termo}
Palavras dos anúncios que mais vendem: {palavras}
Reclamações comuns dos concorrentes (evite e responda no texto): {reclamacoes}
Material: PLA/PETG. Feito sob encomenda, prazo de produção {prazo} dias.

Responda SOMENTE com JSON:
{{
 "titulos": ["3 opções, máx. 60 caracteres cada, com as palavras de busca mais fortes primeiro"],
 "descricao": "descrição completa em português, com parágrafos curtos, benefícios, medidas aproximadas, material, cuidados e prazo; sem emojis em excesso; sem promessas falsas",
 "palavras_chave": ["até 10"],
 "cores_sugeridas": ["até 4 cores"]
}}"""


def _cliente():
    s = sessao()
    s.headers["Authorization"] = f"Bearer {segredo('OPENAI_API_KEY')}"
    return s


def palavras_fortes(titulos: list[str], n: int = 15) -> list[str]:
    from collections import Counter
    ignorar = {"de", "para", "com", "e", "o", "a", "em", "3d", "do", "da", "kit", "-", "|", "+"}
    c = Counter(w for t in titulos for w in t.lower().split() if w not in ignorar and len(w) > 2)
    return [w for w, _ in c.most_common(n)]


def gerar_texto(cfg: dict, termo: str, titulos_concorrentes: list[str], reclamacoes: str = "") -> dict:
    prompt = PROMPT.format(
        termo=termo,
        palavras=", ".join(palavras_fortes(titulos_concorrentes)),
        reclamacoes=reclamacoes or "quebra no envio, cor diferente da foto, tamanho menor que o esperado",
        prazo=cfg["publicacao"]["prazo_fabricacao_dias"],
    )
    r = pedir(_cliente(), "POST", f"{API}/chat/completions", json={
        "model": cfg["ia"]["modelo_texto"],
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"},
    })
    r.raise_for_status()
    return json.loads(r.json()["choices"][0]["message"]["content"])


def gerar_imagens(cfg: dict, rascunho_id: str, termo: str, quantidade: int = 3) -> list[str]:
    """Gera imagens e salva em docs/data/imagens. Devolve os caminhos relativos."""
    pasta = DADOS / "imagens"
    pasta.mkdir(parents=True, exist_ok=True)
    angulos = ["vista frontal", "vista em uso no ambiente, decoração clean", "detalhe de perto do acabamento"]
    caminhos = []
    for i in range(quantidade):
        r = pedir(_cliente(), "POST", f"{API}/images/generations", json={
            "model": cfg["ia"]["modelo_imagem"],
            "prompt": f"{termo}, {angulos[i % len(angulos)]}. {cfg['ia']['estilo_imagem']}",
            "size": "1024x1024",
            "n": 1,
        }, timeout=180)
        r.raise_for_status()
        b64 = r.json()["data"][0]["b64_json"]
        arquivo = pasta / f"{rascunho_id}_{i + 1}.png"
        arquivo.write_bytes(base64.b64decode(b64))
        caminhos.append(str(Path("data") / "imagens" / arquivo.name))
    return caminhos

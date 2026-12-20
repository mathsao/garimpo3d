"""MakerWorld: busca de modelos (STL/3MF) pela página pública de busca.

Não há API oficial; lemos os dados que a própria página entrega (__NEXT_DATA__).
Se o site bloquear o acesso a partir do GitHub, o painel só fica sem os links.
"""
import json
import re
from urllib.parse import quote

from ..http import pedir, sessao

BUSCA = "https://makerworld.com/pt/search/models?keyword={}"


def buscar(termo: str, limite: int = 10) -> list[dict]:
    s = sessao()
    r = pedir(s, "GET", BUSCA.format(quote(termo)))
    if r.status_code != 200:
        print(f"[makerworld] {r.status_code} — pulando '{termo}'")
        return []
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.S)
    if not m:
        print("[makerworld] página sem dados (provável bloqueio)")
        return []
    designs = json.loads(m.group(1)).get("props", {}).get("pageProps", {}).get("designs", [])
    modelos = []
    for d in designs[:limite]:
        modelos.append({
            "id": d["id"],
            "titulo": d.get("titleTranslated") or d["title"],
            "link": f"https://makerworld.com/pt/models/{d['id']}-{d.get('slug', '')}",
            "imagem": d.get("cover"),
            "licenca": d.get("license") or "desconhecida",
            "venda_permitida": _permite_venda(d.get("license")),
            "downloads": d.get("downloadCount", 0),
            "impressoes": d.get("printCount", 0),
            "curtidas": d.get("likeCount", 0),
            "autor": (d.get("designCreator") or {}).get("name"),
            "exclusivo": d.get("isExclusive", False),
            "termo": termo,
        })
    return modelos


def _permite_venda(licenca: str | None) -> bool | None:
    """True/False quando a licença é clara; None quando é preciso conferir."""
    if not licenca:
        return None
    l = licenca.upper()
    if "NC" in l or "STANDARD" in l:  # Standard Digital File License = só uso pessoal
        return False
    if l.startswith(("BY", "CC-BY")) or "CC0" in l:
        return True
    return None

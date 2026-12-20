"""Publica no Mercado Livre pela API oficial (POST /items)."""
from __future__ import annotations

from .. import RAIZ
from ..coletores.mercadolivre import API, token
from ..http import pedir, sessao


def _s():
    tk = token()
    if not tk:
        raise RuntimeError("Credenciais do Mercado Livre ausentes (ML_CLIENT_ID/SECRET/REFRESH_TOKEN).")
    s = sessao()
    s.headers["Authorization"] = f"Bearer {tk}"
    return s


def _categoria(s, titulo: str) -> str:
    r = pedir(s, "GET", f"{API}/sites/MLB/domain_discovery/search", params={"q": titulo, "limit": 1})
    r.raise_for_status()
    return r.json()[0]["category_id"]


def _atributos_obrigatorios(s, categoria: str, cfg: dict, rascunho: dict) -> list[dict]:
    r = pedir(s, "GET", f"{API}/categories/{categoria}/attributes")
    r.raise_for_status()
    valores = {"BRAND": cfg["publicacao"]["marca"], "MODEL": rascunho["termo"].title()[:60],
               "ITEM_CONDITION": "Novo", "MATERIAL": "PLA"}
    attrs = []
    for a in r.json():
        tags = a.get("tags") or {}
        if tags.get("required") or tags.get("catalog_required"):
            attrs.append({"id": a["id"], "value_name": valores.get(a["id"], "Não se aplica")})
    return attrs


def _subir_imagem(s, caminho: str) -> str:
    with open(RAIZ / "docs" / caminho, "rb") as f:
        r = pedir(s, "POST", f"{API}/pictures/items/upload", files={"file": f})
    r.raise_for_status()
    return r.json()["id"]


def publicar(cfg: dict, rascunho: dict) -> dict:
    s = _s()
    titulo = rascunho.get("anuncios", {}).get("mercadolivre", {}).get("titulo") or rascunho["titulo"][:60]
    categoria = _categoria(s, titulo)
    fotos = [{"id": _subir_imagem(s, c)} for c in rascunho.get("imagens", [])]
    peca = rascunho["peca"]
    ml = cfg["taxas"]["mercadolivre"]
    corpo = {
        "title": titulo,
        "category_id": categoria,
        "price": rascunho["precos"]["mercadolivre"],
        "currency_id": "BRL",
        "available_quantity": cfg["publicacao"]["estoque_inicial"],
        "buying_mode": "buy_it_now",
        "listing_type_id": "gold_pro" if ml["tipo_anuncio"] == "premium" else "gold_special",
        "condition": "new",
        "pictures": fotos,
        "attributes": _atributos_obrigatorios(s, categoria, cfg, rascunho),
        "sale_terms": [{"id": "MANUFACTURING_TIME",
                        "value_name": f"{cfg['publicacao']['prazo_fabricacao_dias']} dias"}],
        "shipping": {
            "mode": cfg["publicacao"]["ml_modo_envio"],
            "dimensions": "{}x{}x{},{}".format(*peca["dimensoes_cm"], peca["embalado_peso_g"]),
        },
    }
    r = pedir(s, "POST", f"{API}/items", json=corpo)
    if r.status_code >= 300:
        raise RuntimeError(f"ML recusou: {r.status_code} {r.text[:500]}")
    item = r.json()
    pedir(s, "POST", f"{API}/items/{item['id']}/description",
          json={"plain_text": rascunho["descricao"]})
    return {"id": item["id"], "link": item.get("permalink")}

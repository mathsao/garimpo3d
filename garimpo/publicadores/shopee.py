"""Publica na Shopee pela Open Platform v2 (product/add_item).

Segredos: SHOPEE_PARTNER_ID, SHOPEE_PARTNER_KEY, SHOPEE_SHOP_ID, SHOPEE_REFRESH_TOKEN.
"""
from __future__ import annotations

import hashlib
import hmac
import time

from .. import RAIZ, salvar_segredo, segredo
from ..http import pedir, sessao

HOST = "https://partner.shopeemobile.com"


class Shopee:
    def __init__(self):
        self.pid = int(segredo("SHOPEE_PARTNER_ID"))
        self.key = segredo("SHOPEE_PARTNER_KEY").encode()
        self.shop = int(segredo("SHOPEE_SHOP_ID"))
        self.s = sessao()
        self.access = self._renovar()

    def _assinar(self, path: str, ts: int, access: str = "", shop: bool = True) -> str:
        base = f"{self.pid}{path}{ts}{access}{self.shop if shop and access else ''}"
        return hmac.new(self.key, base.encode(), hashlib.sha256).hexdigest()

    def _renovar(self) -> str:
        path = "/api/v2/auth/access_token/get"
        ts = int(time.time())
        r = pedir(self.s, "POST", HOST + path,
                  params={"partner_id": self.pid, "timestamp": ts, "sign": self._assinar(path, ts)},
                  json={"refresh_token": segredo("SHOPEE_REFRESH_TOKEN"),
                        "partner_id": self.pid, "shop_id": self.shop})
        d = r.json()
        if d.get("error"):
            raise RuntimeError(f"Shopee auth: {d}")
        if d.get("refresh_token"):
            salvar_segredo("SHOPEE_REFRESH_TOKEN", d["refresh_token"])
        return d["access_token"]

    def chamar(self, metodo: str, path: str, **kw) -> dict:
        ts = int(time.time())
        params = {"partner_id": self.pid, "timestamp": ts, "access_token": self.access,
                  "shop_id": self.shop, "sign": self._assinar(path, ts, self.access),
                  **kw.pop("params", {})}
        r = pedir(self.s, metodo, HOST + path, params=params, **kw)
        d = r.json()
        if d.get("error"):
            raise RuntimeError(f"Shopee {path}: {d.get('error')} {d.get('message')}")
        return d.get("response", d)


def publicar(cfg: dict, rascunho: dict) -> dict:
    api = Shopee()
    titulo = rascunho.get("anuncios", {}).get("shopee", {}).get("titulo") or rascunho["titulo"][:120]
    cat = api.chamar("GET", "/api/v2/product/category_recommend",
                     params={"item_name": titulo})["category_id"][0]
    imagens = []
    for c in rascunho.get("imagens", []):
        with open(RAIZ / "docs" / c, "rb") as f:
            resp = api.chamar("POST", "/api/v2/media_space/upload_image", files={"image": f})
        imagens.append(resp["image_info"]["image_id"])
    peca = rascunho["peca"]
    canal = cfg["publicacao"]["shopee_canal_logistico_id"]
    if not canal:
        raise RuntimeError("Preencha publicacao.shopee_canal_logistico_id no config.yaml.")
    corpo = {
        "original_price": rascunho["precos"]["shopee"],
        "description": rascunho["descricao"],
        "item_name": titulo,
        "normal_stock": cfg["publicacao"]["estoque_inicial"],
        "seller_stock": [{"stock": cfg["publicacao"]["estoque_inicial"]}],
        "weight": peca["embalado_peso_g"] / 1000,
        "dimension": dict(zip(["package_length", "package_width", "package_height"],
                              [int(x) for x in peca["dimensoes_cm"]])),
        "category_id": cat,
        "image": {"image_id_list": imagens},
        "logistic_info": [{"logistic_id": canal, "enabled": True}],
        "condition": "NEW",
        "item_status": "NORMAL",
        "pre_order": {"is_pre_order": cfg["publicacao"]["prazo_fabricacao_dias"] > 2,
                      "days_to_ship": max(cfg["publicacao"]["prazo_fabricacao_dias"], 2)},
        "brand": {"brand_id": 0, "original_brand_name": "NoBrand"},
    }
    resp = api.chamar("POST", "/api/v2/product/add_item", json=corpo)
    item_id = resp["item_id"]
    return {"id": str(item_id), "link": f"https://shopee.com.br/product/{api.shop}/{item_id}"}

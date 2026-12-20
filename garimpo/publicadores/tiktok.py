"""Publica no TikTok Shop pela Partner API (versão 202309).

Segredos: TIKTOK_APP_KEY, TIKTOK_APP_SECRET, TIKTOK_REFRESH_TOKEN, TIKTOK_SHOP_CIPHER.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time

from .. import RAIZ, salvar_segredo, segredo
from ..http import pedir, sessao

HOST = "https://open-api.tiktokglobalshop.com"
AUTH = "https://auth.tiktok-shops.com/api/v2/token/refresh"


class TikTok:
    def __init__(self):
        self.key = segredo("TIKTOK_APP_KEY")
        self.secret = segredo("TIKTOK_APP_SECRET")
        self.cipher = segredo("TIKTOK_SHOP_CIPHER")
        self.s = sessao()
        self.access = self._renovar()

    def _renovar(self) -> str:
        r = pedir(self.s, "GET", AUTH, params={
            "app_key": self.key, "app_secret": self.secret,
            "refresh_token": segredo("TIKTOK_REFRESH_TOKEN"), "grant_type": "refresh_token"})
        d = r.json()
        if d.get("code") != 0:
            raise RuntimeError(f"TikTok auth: {d}")
        if d["data"].get("refresh_token"):
            salvar_segredo("TIKTOK_REFRESH_TOKEN", d["data"]["refresh_token"])
        return d["data"]["access_token"]

    def _assinar(self, path: str, params: dict, corpo: str) -> str:
        base = path + "".join(f"{k}{params[k]}" for k in sorted(params)
                              if k not in ("sign", "access_token"))
        base = self.secret + base + corpo + self.secret
        return hmac.new(self.secret.encode(), base.encode(), hashlib.sha256).hexdigest()

    def chamar(self, metodo: str, path: str, corpo: dict | None = None, files=None, **params) -> dict:
        p = {"app_key": self.key, "timestamp": int(time.time()), "shop_cipher": self.cipher, **params}
        texto = json.dumps(corpo, separators=(",", ":")) if corpo is not None else ""
        p["sign"] = self._assinar(path, p, "" if files else texto)
        headers = {"x-tts-access-token": self.access}
        if files:
            r = pedir(self.s, metodo, HOST + path, params=p, files=files, headers=headers)
        else:
            headers["Content-Type"] = "application/json"
            r = pedir(self.s, metodo, HOST + path, params=p, data=texto or None, headers=headers)
        d = r.json()
        if d.get("code") != 0:
            raise RuntimeError(f"TikTok {path}: {d.get('code')} {d.get('message')}")
        return d["data"]


def publicar(cfg: dict, rascunho: dict) -> dict:
    api = TikTok()
    titulo = rascunho.get("anuncios", {}).get("tiktok", {}).get("titulo") or rascunho["titulo"][:255]
    cat = api.chamar("POST", "/product/202309/categories/recommend",
                     {"product_title": titulo})["leaf_category_id"]
    imagens = []
    for c in rascunho.get("imagens", []):
        with open(RAIZ / "docs" / c, "rb") as f:
            d = api.chamar("POST", "/product/202309/images/upload",
                           files={"data": f, "use_case": (None, "MAIN_IMAGE")})
        imagens.append({"uri": d["uri"]})
    peca = rascunho["peca"]
    corpo = {
        "title": titulo,
        "description": rascunho["descricao"].replace("\n", "<br>"),
        "category_id": cat,
        "main_images": imagens,
        "package_weight": {"value": str(peca["embalado_peso_g"] / 1000), "unit": "KILOGRAM"},
        "package_dimensions": {"length": str(peca["dimensoes_cm"][0]), "width": str(peca["dimensoes_cm"][1]),
                               "height": str(peca["dimensoes_cm"][2]), "unit": "CENTIMETER"},
        "skus": [{
            "price": {"amount": f"{rascunho['precos']['tiktok']:.2f}", "currency": "BRL"},
            "inventory": [{"quantity": cfg["publicacao"]["estoque_inicial"]}],
        }],
    }
    d = api.chamar("POST", "/product/202309/products", corpo)
    return {"id": d["product_id"], "link": f"https://shop.tiktok.com/view/product/{d['product_id']}"}

"""Shopee: API oficial de Afiliados (productOfferV2).

É a forma estável de ler produtos, preços e vendas sem ser bloqueado.
Cadastro gratuito em https://affiliate.shopee.com.br > Open API.
Segredos: SHOPEE_AFILIADO_APP_ID e SHOPEE_AFILIADO_SECRET.
"""
import hashlib
import json
import time

from .. import segredo
from ..http import pedir, sessao

URL = "https://open-api.affiliate.shopee.com.br/graphql"

QUERY = """
query ($keyword: String, $page: Int, $limit: Int) {
  productOfferV2(keyword: $keyword, sortType: 2, page: $page, limit: $limit) {
    nodes {
      itemId productName priceMin priceMax sales ratingStar
      imageUrl productLink offerLink shopName shopId
    }
    pageInfo { page limit hasNextPage }
  }
}
"""


def _assinatura(app_id: str, secret: str, payload: str) -> dict:
    ts = str(int(time.time()))
    assinatura = hashlib.sha256(f"{app_id}{ts}{payload}{secret}".encode()).hexdigest()
    return {
        "Authorization": f"SHA256 Credential={app_id}, Timestamp={ts}, Signature={assinatura}",
        "Content-Type": "application/json",
    }


def buscar(termo: str, limite: int = 40) -> list[dict]:
    app_id = segredo("SHOPEE_AFILIADO_APP_ID", obrigatorio=False)
    secret = segredo("SHOPEE_AFILIADO_SECRET", obrigatorio=False)
    if not (app_id and secret):
        print("[shopee] sem chaves de afiliado — pulando")
        return []
    s = sessao()
    itens: list[dict] = []
    pagina = 1
    while len(itens) < limite:
        payload = json.dumps(
            {"query": QUERY, "variables": {"keyword": termo, "page": pagina, "limit": min(50, limite)}},
            separators=(",", ":"),
        )
        r = pedir(s, "POST", URL, data=payload, headers=_assinatura(app_id, secret, payload))
        dados = r.json()
        if dados.get("errors"):
            print("[shopee] erro:", dados["errors"])
            break
        bloco = dados["data"]["productOfferV2"]
        for n in bloco["nodes"]:
            itens.append({
                "plataforma": "shopee",
                "termo": termo,
                "id": str(n["itemId"]),
                "titulo": n["productName"],
                "preco": float(n["priceMin"]),
                "preco_max": float(n["priceMax"]),
                "vendas": int(n.get("sales") or 0),
                "avaliacao": float(n.get("ratingStar") or 0),
                "loja": n.get("shopName"),
                "link": n["productLink"],
                "imagem": n.get("imageUrl"),
            })
        if not bloco["pageInfo"]["hasNextPage"]:
            break
        pagina += 1
    return itens[:limite]

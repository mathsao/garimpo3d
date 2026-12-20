"""TikTok Shop: a API oficial de vendedor não oferece busca de produtos de outras lojas.

O TikTok Shop entra no cálculo de preço e na publicação (ver publicadores/tiktok.py).
Para garimpo, o painel usa Shopee e Mercado Livre como referência de demanda.
"""


def buscar(termo: str, limite: int = 40) -> list[dict]:
    return []

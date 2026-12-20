"""Coletores de produtos. Cada um devolve uma lista de dicionários no formato:

{plataforma, termo, id, titulo, preco, preco_max, vendas, avaliacao,
 loja, link, imagem}
"""
from . import makerworld, mercadolivre, shopee, tiktok

PLATAFORMAS = {
    "shopee": shopee.buscar,
    "mercadolivre": mercadolivre.buscar,
    "tiktok": tiktok.buscar,
}

__all__ = ["PLATAFORMAS", "makerworld"]

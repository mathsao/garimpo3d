"""Publicadores: cada um recebe um rascunho aprovado e devolve {id, link}."""
from . import mercadolivre, shopee, tiktok

PUBLICADORES = {
    "shopee": shopee.publicar,
    "mercadolivre": mercadolivre.publicar,
    "tiktok": tiktok.publicar,
}

from garimpo import carregar_config
from garimpo.taxas import custo_peca, lucro, preco_minimo, preco_sugerido, taxa

CFG = carregar_config()


def test_shopee_faixas():
    assert taxa(CFG, "shopee", 50).valor(50) == 14.50      # 20% + 4,50
    assert taxa(CFG, "shopee", 80).valor(80) == 27.20      # 14% + 16
    assert taxa(CFG, "shopee", 150).valor(150) == 41.00    # 14% + 20
    assert taxa(CFG, "shopee", 8).valor(8) == 5.60         # fixa = metade do preço


def test_tiktok_faixas():
    # abaixo de 50: 10% + 4 + 6% programa de frete
    assert taxa(CFG, "tiktok", 40).valor(40) == 10.40
    assert taxa(CFG, "tiktok", 100).valor(100) == 18.00    # 6% + 6 + 6%


def test_ml():
    assert taxa(CFG, "mercadolivre", 50).valor(50) == 13.75  # 12% + 7,75
    assert taxa(CFG, "mercadolivre", 100).valor(100) == 12.00


def test_preco_atinge_margem():
    custo = custo_peca(CFG, 60, 3)
    for p in ("shopee", "tiktok", "mercadolivre"):
        s = preco_sugerido(CFG, p, custo)
        assert lucro(CFG, p, s, custo)["margem"] >= CFG["custos"]["margem_desejada"]
        assert lucro(CFG, p, preco_minimo(CFG, p, custo), custo)["lucro"] >= 0

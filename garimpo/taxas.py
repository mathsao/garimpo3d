"""Custos de produção, taxas das plataformas e preço sugerido."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Taxa:
    percentual: float  # parte proporcional ao preço (0.20 = 20%)
    fixa: float        # parte fixa em R$

    def valor(self, preco: float) -> float:
        return round(preco * self.percentual + self.fixa, 2)


# ------------------------------------------------------------------ custo
def custo_peca(cfg: dict, peso_g: float, horas: float) -> float:
    """Custo de uma peça: filamento + perdas + energia + desgaste."""
    c = cfg["custos"]
    filamento = peso_g / 1000 * c["filamento_preco_kg"] * (1 + c["perda_percentual"])
    energia = c["impressora_watts"] / 1000 * horas * c["energia_kwh"]
    desgaste = c["depreciacao_hora"] * horas
    return round(filamento + energia + desgaste, 2)


# ------------------------------------------------------------------ taxas
def taxa(cfg: dict, plataforma: str, preco: float) -> Taxa:
    t = cfg["taxas"][plataforma]
    if plataforma == "shopee":
        for ate, pct, fixa in t["faixas"]:
            if preco <= ate:
                if preco < 9:  # regra de preço baixo (CNPJ): fixa = metade do preço
                    fixa = min(fixa, preco / 2)
                if t.get("cpf_acima_450_pedidos"):
                    fixa += 3
                return Taxa(pct, fixa)
    if plataforma == "tiktok":
        for ate, pct, fixa in t["faixas"]:
            if preco <= ate:
                extra = 0.0
                if t.get("usa_programa_frete"):
                    extra = min(preco * t["programa_frete_percentual"], t["programa_frete_teto"])
                # o extra é proporcional até o teto; tratamos como fixo no preço dado
                return Taxa(pct, fixa + extra)
    if plataforma == "mercadolivre":
        pct = t["percentual_premium"] if t["tipo_anuncio"] == "premium" else t["percentual_classico"]
        fixa = 0.0
        for ate, valor in t["custo_fixo_abaixo_79"]:
            if preco <= ate:
                fixa = valor
                break
        return Taxa(pct, fixa)
    raise ValueError(f"plataforma desconhecida: {plataforma}")


def lucro(cfg: dict, plataforma: str, preco: float, custo: float, unidades: int = 1) -> dict:
    """Quanto sobra de um pedido (kit de `unidades` peças paga taxa fixa e embalagem uma vez)."""
    c = cfg["custos"]
    tx = taxa(cfg, plataforma, preco).valor(preco)
    imposto = preco * c["imposto_percentual"]
    sobra = preco - tx - imposto - c["embalagem"] - custo * unidades
    return {
        "preco": round(preco, 2),
        "taxa": round(tx, 2),
        "imposto": round(imposto, 2),
        "custo": round(custo * unidades, 2),
        "lucro": round(sobra, 2),
        "margem": round(sobra / preco, 4) if preco else 0,
    }


def preco_sugerido(cfg: dict, plataforma: str, custo: float, unidades: int = 1,
                   margem: float | None = None) -> float:
    """Menor preço que atinge a margem desejada, respeitando as faixas de taxa.

    Busca de R$0,10 em R$0,10 — simples e sempre correta, mesmo com degraus nas faixas.
    """
    m = cfg["custos"]["margem_desejada"] if margem is None else margem
    preco = 1.0
    while preco < 5000:
        r = lucro(cfg, plataforma, preco, custo, unidades)
        if r["margem"] >= m:
            # arredonda para terminar em ,90 (psicológico) sem perder a margem
            redondo = int(preco) + 0.90
            if lucro(cfg, plataforma, redondo, custo, unidades)["margem"] >= m:
                return round(redondo, 2)
            return round(preco, 2)
        preco = round(preco + 0.10, 2)
    return round(preco, 2)


def preco_minimo(cfg: dict, plataforma: str, custo: float, unidades: int = 1) -> float:
    """Preço em que o lucro é zero."""
    return preco_sugerido(cfg, plataforma, custo, unidades, margem=0.0)

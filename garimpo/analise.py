"""Junta o que foi coletado e calcula nota do nicho, concorrência e preços."""
from __future__ import annotations

import statistics
from collections import Counter

from .taxas import custo_peca, lucro, preco_minimo, preco_sugerido

PLATS_PRECO = ["shopee", "tiktok", "mercadolivre"]


def dados_peca(cfg: dict, termo: str) -> dict:
    return {**cfg["peca_padrao"], **(cfg.get("pecas") or {}).get(termo, {})}


def _stats(itens: list[dict]) -> dict:
    if not itens:
        return {"anuncios": 0}
    precos = [i["preco"] for i in itens if i["preco"] > 0]
    vendas = [i["vendas"] for i in itens]
    total = sum(vendas) or 1
    com_loja = [i for i in itens if i.get("loja")]
    if len(com_loja) >= len(itens) * 0.6:
        por_loja = Counter()
        for i in itens:
            por_loja[i.get("loja") or "?"] += i["vendas"]
        top3 = sum(v for _, v in por_loja.most_common(3)) / total
    else:  # a plataforma não mostra a loja: mede pela concentração nos 3 maiores anúncios
        top3 = sum(sorted(vendas, reverse=True)[:3]) / total
    com_venda = sum(1 for v in vendas if v > 0)
    return {
        "anuncios": len(itens),
        "preco_mediano": round(statistics.median(precos), 2) if precos else 0,
        "preco_min": round(min(precos), 2) if precos else 0,
        "preco_max": round(max(precos), 2) if precos else 0,
        "vendas_total": sum(vendas),
        "concentracao_top3": round(top3, 3),
        "anuncios_com_venda": com_venda,
        "top": sorted(itens, key=lambda i: i["vendas"], reverse=True)[:10],
    }


def nota_nicho(st: dict, margem_no_mediano: float) -> dict:
    """Nota de 0 a 10: procura, concorrência, espaço para novatos e margem."""
    if not st.get("anuncios"):
        return {"nota": 0, "situacao": "sem dados"}
    procura = min(st["vendas_total"] / 2000, 1) * 10
    concorrencia = (1 - st["concentracao_top3"]) * 10
    espaco = (st["anuncios_com_venda"] / st["anuncios"]) * 10
    margem = max(0, min(margem_no_mediano / 0.35, 1)) * 10
    nota = round(0.35 * procura + 0.2 * concorrencia + 0.15 * espaco + 0.3 * margem, 1)
    if st["concentracao_top3"] > 0.7:
        situacao = "dominado"
    elif st["concentracao_top3"] > 0.45:
        situacao = "disputado"
    else:
        situacao = "aberto"
    return {"nota": nota, "situacao": situacao,
            "partes": {"procura": round(procura, 1), "concorrencia": round(concorrencia, 1),
                       "espaco": round(espaco, 1), "margem": round(margem, 1)}}


def analisar_termo(cfg: dict, termo: str, coletado: dict[str, list[dict]], modelos: list[dict]) -> dict:
    peca = dados_peca(cfg, termo)
    custo = custo_peca(cfg, peca["peso_g"], peca["horas"])
    precos = {}
    for p in PLATS_PRECO:
        sug = preco_sugerido(cfg, p, custo)
        precos[p] = {
            "sugerido": sug,
            "minimo": preco_minimo(cfg, p, custo),
            "lucro_sugerido": lucro(cfg, p, sug, custo),
            "kit2": preco_sugerido(cfg, p, custo, unidades=2),
            "kit3": preco_sugerido(cfg, p, custo, unidades=3),
        }
    plataformas = {}
    for p, itens in coletado.items():
        st = _stats(itens)
        if st.get("anuncios"):
            plat_preco = p if p in PLATS_PRECO else "shopee"
            l_med = lucro(cfg, plat_preco, st["preco_mediano"], custo)
            st["lucro_no_preco_mediano"] = l_med
            st["nicho"] = nota_nicho(st, l_med["margem"])
        plataformas[p] = st
    notas = [v["nicho"]["nota"] for v in plataformas.values() if v.get("nicho")]
    return {
        "termo": termo,
        "peca": peca,
        "custo_peca": custo,
        "precos": precos,
        "plataformas": plataformas,
        "nota": max(notas) if notas else 0,
        "modelos": modelos,
    }


def tendencia(historico: dict, termo: str, vendas_agora: int) -> float | None:
    """Variação de vendas acumuladas desde a coleta de 7 dias atrás (ou a mais antiga)."""
    pontos = historico.get(termo, [])
    if not pontos:
        return None
    base = pontos[-7] if len(pontos) >= 7 else pontos[0]
    if not base["vendas"]:
        return None
    return round((vendas_agora - base["vendas"]) / base["vendas"], 3)

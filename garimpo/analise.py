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


# ------------------------------------------------------------------ oportunidades
import math
import re
import unicodedata
from urllib.parse import quote

IGNORAR = set("""para com sem de da do das dos em no na nos nas e ou a o as os um uma uns umas
impressao impresso impressa 3d kit cor cores preto preta branco branca azul rosa verde vermelho
novo nova promocao frete gratis envio pronta entrega unidade unidades pecas peca modelo
universal decorativo decorativa decoracao personalizado personalizada""".split())


def _tokens(texto: str) -> set[str]:
    t = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    palavras = re.findall(r"[a-z0-9]+", t)
    return {p.rstrip("s") for p in palavras if len(p) > 2 and p not in IGNORAR}


def casar_modelo(titulo: str, modelos: list[dict]) -> tuple[dict | None, float]:
    """Acha o modelo do MakerWorld mais parecido com o anúncio (por palavras do título)."""
    alvo = _tokens(titulo)
    melhor, nota = None, 0.0
    for m in modelos:
        tm = _tokens(m.get("titulo", ""))
        if not alvo or not tm:
            continue
        comum = len(alvo & tm)
        s = comum / len(alvo | tm) + 0.1 * comum
        if s > nota:
            melhor, nota = m, s
    return (melhor, round(nota, 2)) if nota >= 0.2 else (None, round(nota, 2))


def busca_makerworld(titulo: str) -> str:
    palavras = [p for p in re.findall(r"\w+", titulo.lower()) if p not in IGNORAR and len(p) > 2][:4]
    return "https://makerworld.com/pt/search/models?keyword=" + quote(" ".join(palavras))


MARCAS = ["hello kitty", "harry potter", "pokemon", "pokémon", "gengar", "charizard", "pikachu", "gta",
          "naruto", "itachi", "luffy", "one piece", "marvel", "homem aranha", "homem-aranha", "spider",
          "batman", "deadpool", "homem de ferro", "disney", "mickey", "stitch", "star wars", "patolino",
          "hollow knight", "chanel", "nike", "adidas", "playstation", "xbox", "nintendo", "mario",
          "palmeiras", "corinthians", "flamengo", "são paulo", "santos", "vasco", "grêmio", "cruzeiro",
          "sculpy", "dragon ball", "goku", "minecraft", "sonic", "barbie", "lego"]


# peças para impressora, eletrônicos e itens que não são objetos impressos
NAO_IMPRESSO = re.compile(r"\b(5v|m[oó]dulos?|led 001|bambu ?lab|impressora 3d|a[cç]o inox|acr[ií]lico|metal|madeira|pl[aá]stico)\b", re.I)


def eh_impresso_3d(i: dict) -> bool:
    t = i["titulo"].lower()
    if NAO_IMPRESSO.search(t):
        return False
    loja = (i.get("loja") or "").lower()
    return bool(re.search(r"\b3d\b", t)) or "3d" in loja or "impress" in loja


def marca_registrada(texto: str) -> str | None:
    t = texto.lower()
    return next((m for m in MARCAS if m in t), None)


def confianca(sim: float) -> str:
    return "alta" if sim >= 0.9 else "média" if sim >= 0.5 else "baixa"


def oportunidades(cfg: dict, termo: str, itens: list[dict], modelos: list[dict], custo: float,
                  por_produto: dict | None = None) -> list[dict]:
    """Cada anúncio real de peça impressa em 3D vira uma oportunidade: o produto, o arquivo e o lucro."""
    from .coletores.makerworld import _permite_venda

    por_produto = por_produto or {}
    vistos, ops = set(), []
    for i in sorted(itens, key=lambda x: x["vendas"], reverse=True):
        chave = i["titulo"].lower()[:45]
        if chave in vistos or i["preco"] <= 0 or not eh_impresso_3d(i):
            continue
        vistos.add(chave)
        candidatos = (por_produto.get(i["id"]) or {}).get("modelos") or modelos
        for m in candidatos:
            m.setdefault("venda_permitida", _permite_venda(m.get("licenca")))
        modelo, sim = casar_modelo(i["titulo"], candidatos)
        alternativas = [m for m in candidatos if m is not modelo][:4]
        ganhos = {p: lucro(cfg, p, i["preco"], custo) for p in PLATS_PRECO}
        margem = ganhos["mercadolivre" if i["plataforma"] == "mercadolivre" else "shopee"]["margem"]
        marca = marca_registrada(i["titulo"]) or (marca_registrada(modelo["titulo"]) if modelo else None)
        pontos = (
            min(math.log10(i["vendas"] + 1) / 4, 1) * 45
            + max(0, min(margem / 0.4, 1)) * 25
            + {"alta": 20, "média": 12, "baixa": 4}[confianca(sim)] * (1 if modelo else 0)
            + (10 if modelo and modelo.get("venda_permitida") else 0)
            - (25 if marca else 0)
        )
        ops.append({
            "id": f"{i['plataforma'][:2]}-{i['id']}",
            "termo": termo,
            "produto": {k: i.get(k) for k in ("id", "plataforma", "titulo", "preco", "vendas", "loja",
                                                 "link", "imagem", "anuncio_pago")},
            "modelo": modelo,
            "confianca": confianca(sim) if modelo else None,
            "similaridade": sim,
            "alternativas": alternativas,
            "buscar_modelo": busca_makerworld(i["titulo"]),
            "marca_registrada": marca,
            "custo": custo,
            "lucro_no_preco_dele": ganhos,
            "preco_sugerido": {p: preco_sugerido(cfg, p, custo) for p in PLATS_PRECO},
            "pontos": max(0, round(pontos)),
        })
    return ops

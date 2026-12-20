"""Linha de comando.

  python -m garimpo.cli garimpar           # coleta e analisa tudo (robô agendado)
  python -m garimpo.cli gerar --top 3      # cria rascunhos de anúncio dos melhores nichos
  python -m garimpo.cli publicar --ids a,b # publica rascunhos aprovados
  python -m garimpo.cli demo               # dados de exemplo para ver o painel
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from datetime import datetime, timezone

from . import DADOS, carregar_config
from .analise import analisar_termo, oportunidades, tendencia
from .coletores import PLATAFORMAS, makerworld

GARIMPO = DADOS / "garimpo.json"
FILA = DADOS / "fila.json"
HISTORICO = DADOS / "historico.json"


def _ler(caminho, padrao):
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return padrao


def _salvar(caminho, dados):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")


def _agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------ garimpar
COLETA = DADOS.parent.parent / "coleta"


def _coleta_salva(fonte: str, termo: str) -> list[dict]:
    """Dados coletados no navegador (pasta coleta/), usados quando a API não traz nada."""
    try:
        return json.loads((COLETA / f"{fonte}.json").read_text(encoding="utf-8"))["termos"].get(termo, [])
    except FileNotFoundError:
        return []


def _coletar_padrao(plat, termo, n):
    itens = PLATAFORMAS[plat](termo, n)
    return itens or _coleta_salva(plat, termo)[:n]


def _modelos_padrao(termo, n):
    try:
        modelos = makerworld.buscar(termo, n)
    except Exception as e:
        print(f"[makerworld] falhou: {e}")
        modelos = []
    if not modelos:
        modelos = _coleta_salva("makerworld", termo)[:n]
    for m in modelos:
        m.setdefault("venda_permitida", makerworld._permite_venda(m.get("licenca")))
    return modelos


def garimpar(cfg: dict, coletar=None, buscar_modelos=None) -> dict:
    coletar = coletar or _coletar_padrao
    buscar_modelos = buscar_modelos or _modelos_padrao
    historico = _ler(HISTORICO, {})
    termos, ops = [], []
    try:
        por_produto = json.loads((COLETA / "makerworld_por_produto.json").read_text(encoding="utf-8"))["produtos"]
    except FileNotFoundError:
        por_produto = {}
    for termo in cfg["termos_busca"]:
        print(f"== {termo}")
        coletado = {}
        for plat in PLATAFORMAS:
            try:
                itens = coletar(plat, termo, cfg["resultados_por_termo"])
            except Exception as e:  # uma plataforma fora do ar não para o resto
                print(f"[{plat}] falhou: {e}")
                itens = []
            if itens:
                coletado[plat] = itens
        modelos = []
        if cfg["makerworld"]["ativo"]:
            try:
                modelos = buscar_modelos(termo, cfg["makerworld"]["resultados_por_termo"])
            except Exception as e:
                print(f"[makerworld] falhou: {e}")
        analise = analisar_termo(cfg, termo, coletado, modelos)
        todos = [i for itens in coletado.values() for i in itens]
        ops_termo = oportunidades(cfg, termo, todos, modelos, analise["custo_peca"], por_produto)
        ops.extend(ops_termo[:15])
        vendas = sum(p.get("vendas_total", 0) for p in analise["plataformas"].values())
        analise["tendencia_7d"] = tendencia(historico, termo, vendas)
        historico.setdefault(termo, []).append({"data": _agora()[:10], "vendas": vendas})
        historico[termo] = historico[termo][-60:]
        termos.append(analise)
    termos.sort(key=lambda t: t["nota"], reverse=True)
    fontes = {}
    for f in COLETA.glob("*.json") if COLETA.exists() else []:
        fontes[f.stem] = json.loads(f.read_text(encoding="utf-8")).get("coletado")
    ops.sort(key=lambda o: o["pontos"], reverse=True)
    saida = {"atualizado": _agora(), "termos": termos, "oportunidades": ops, "coletas_navegador": fontes,
             "config": {"custos": cfg["custos"], "taxas": cfg["taxas"]}}
    _salvar(GARIMPO, saida)
    _salvar(HISTORICO, historico)
    print(f"Pronto: {len(termos)} termos analisados.")
    return saida


# ------------------------------------------------------------------ gerar
LIMITE_TITULO = {"shopee": 120, "mercadolivre": 60, "tiktok": 255}


def cortar_titulo(t: str, limite: int) -> str:
    """Corta no último espaço antes do limite, sem deixar palavra pela metade."""
    if len(t) <= limite:
        return t
    return t[:limite].rsplit(" ", 1)[0].rstrip(" -|,")


def montar_rascunho(cfg: dict, rid: str, t: dict, texto: dict, imagens: list[str]) -> dict:
    """Anúncio completo, com os campos que cada plataforma pede."""
    from .taxas import lucro

    pub = cfg["publicacao"]
    peca = t["peca"]
    anuncios = {}
    for plat, v in t["precos"].items():
        preco = v["sugerido"]
        anuncios[plat] = {
            "titulo": cortar_titulo(texto["titulos"][0], LIMITE_TITULO[plat]),
            "limite_titulo": LIMITE_TITULO[plat],
            "preco": preco,
            # preço "cheio" para colocar 20% OFF em promoção e ainda vender pelo sugerido
            "preco_cheio_promocao": round(preco / 0.8, 2),
            "preco_minimo": v["minimo"],
            "lucro": lucro(cfg, plat, preco, t["custo_peca"]),
            "kit2": v["kit2"],
            "kit3": v["kit3"],
        }
    return {
        "id": rid,
        "criado": _agora(),
        "termo": t["termo"],
        "titulo": texto["titulos"][0],
        "titulos": texto["titulos"],
        "descricao": texto["descricao"],
        "palavras_chave": texto.get("palavras_chave", []),
        "cores": texto.get("cores_sugeridas", []),
        "imagens": imagens,
        "peca": peca,
        "ficha": {
            "material": "PLA",
            "marca": pub["marca"],
            "condicao": "Novo",
            "estoque": pub["estoque_inicial"],
            "prazo_fabricacao_dias": pub["prazo_fabricacao_dias"],
            "peso_embalado_g": peca["embalado_peso_g"],
            "dimensoes_cm": peca["dimensoes_cm"],
            "custo_peca": t["custo_peca"],
        },
        "anuncios": anuncios,
        "precos": {p: v["preco"] for p, v in anuncios.items()},
        "modelos": t["modelos"][:5],
        "status": "pendente",
        "publicado": {},
    }


def gerar(cfg: dict, top: int = 3, termos: list[str] | None = None, com_ia: bool = True,
          oportunidades_ids: list[str] | None = None) -> list[dict]:
    from .anuncio import gerar_imagens, gerar_texto

    garimpo = _ler(GARIMPO, {"termos": []})
    fila = _ler(FILA, [])
    if oportunidades_ids:
        return _gerar_de_oportunidades(cfg, garimpo, fila, oportunidades_ids, com_ia)
    escolhidos = [t for t in garimpo["termos"] if not termos or t["termo"] in termos][:top]
    novos = []
    for t in escolhidos:
        rid = hashlib.sha1(f"{t['termo']}{_agora()}".encode()).hexdigest()[:10]
        concorrentes = [i["titulo"] for p in t["plataformas"].values() for i in p.get("top", [])]
        texto = gerar_texto(cfg, t["termo"], concorrentes) if com_ia else {
            "titulos": [t["termo"].title()], "descricao": "", "palavras_chave": [], "cores_sugeridas": []}
        imagens = gerar_imagens(cfg, rid, t["termo"]) if com_ia and cfg["ia"]["gerar_imagens"] else []
        rascunho = montar_rascunho(cfg, rid, t, texto, imagens)
        fila.append(rascunho)
        novos.append(rascunho)
        print(f"Rascunho {rid}: {rascunho['titulo']}")
    _salvar(FILA, fila)
    if not cfg["publicacao"]["exige_aprovacao"] and novos:
        publicar(cfg, [r["id"] for r in novos])
    return novos


def _gerar_de_oportunidades(cfg, garimpo, fila, ids, com_ia):
    """Anúncio a partir de um produto garimpado: usa o título dele como referência e o arquivo casado."""
    from .anuncio import gerar_imagens, gerar_texto

    termos = {t["termo"]: t for t in garimpo["termos"]}
    novos = []
    for op in [o for o in garimpo.get("oportunidades", []) if o["id"] in ids]:
        t = termos[op["termo"]]
        rid = hashlib.sha1(f"{op['id']}{_agora()}".encode()).hexdigest()[:10]
        referencia = [op["produto"]["titulo"]] + [
            i["titulo"] for p in t["plataformas"].values() for i in p.get("top", [])]
        nome = op["modelo"]["titulo"] if op.get("modelo") else op["produto"]["titulo"]
        texto = gerar_texto(cfg, nome, referencia) if com_ia else {
            "titulos": [op["produto"]["titulo"]], "descricao": "", "palavras_chave": [], "cores_sugeridas": []}
        imagens = gerar_imagens(cfg, rid, nome) if com_ia and cfg["ia"]["gerar_imagens"] else []
        r = montar_rascunho(cfg, rid, t, texto, imagens)
        r["oportunidade"] = op["id"]
        r["referencia"] = op["produto"]
        r["arquivo_3d"] = op.get("modelo")
        r["modelos"] = [m for m in [op.get("modelo")] + op.get("alternativas", []) if m]
        fila.append(r)
        novos.append(r)
        print(f"Rascunho {rid}: {r['titulo']}")
    _salvar(FILA, fila)
    if not cfg["publicacao"]["exige_aprovacao"] and novos:
        publicar(cfg, [r["id"] for r in novos])
    return novos


# ------------------------------------------------------------------ publicar
def publicar(cfg: dict, ids: list[str]) -> None:
    from .publicadores import PUBLICADORES

    fila = _ler(FILA, [])
    for r in fila:
        if r["id"] not in ids or r["status"] == "publicado":
            continue
        r["status"] = "aprovado"
        for plat in cfg["publicacao"]["plataformas"]:
            if plat in r["publicado"] and r["publicado"][plat].get("id"):
                continue
            try:
                r["publicado"][plat] = PUBLICADORES[plat](cfg, r)
                print(f"[{plat}] publicado: {r['publicado'][plat]}")
            except Exception as e:
                r["publicado"][plat] = {"erro": str(e)[:400]}
                print(f"[{plat}] erro: {e}")
        ok = [p for p in r["publicado"].values() if p.get("id")]
        r["status"] = "publicado" if len(ok) == len(cfg["publicacao"]["plataformas"]) else (
            "parcial" if ok else "erro")
        r["atualizado"] = _agora()
    _salvar(FILA, fila)


# ------------------------------------------------------------------ demo
def demo(cfg: dict) -> None:
    """Dados inventados, só para ver o painel funcionando antes de ter as chaves."""
    rnd = random.Random(42)

    def falso(plat, termo, n):
        lojas = [f"Loja {c}" for c in "ABCDEFGHIJ"]
        return [{
            "plataforma": plat, "termo": termo, "id": f"{plat}-{i}",
            "titulo": f"{termo.title()} modelo {i}", "preco": round(rnd.uniform(15, 90), 2),
            "preco_max": 0, "vendas": int(rnd.paretovariate(1.2) * 20) if rnd.random() > .3 else 0,
            "avaliacao": round(rnd.uniform(4, 5), 1), "loja": rnd.choice(lojas),
            "link": "https://exemplo.invalid", "imagem": None,
        } for i in range(n)] if plat != "tiktok" else []

    def modelos(termo, n):
        lic = ["BY", "BY-NC", "BY-SA", "Standard Digital File License", "BY-NC-SA"]
        return [{"id": i, "titulo": f"{termo.title()} (modelo exemplo {i})",
                 "link": "https://makerworld.com/pt", "imagem": None,
                 "licenca": (l := rnd.choice(lic)), "venda_permitida": makerworld._permite_venda(l),
                 "downloads": rnd.randint(100, 9000), "impressoes": rnd.randint(50, 4000),
                 "curtidas": rnd.randint(10, 2000), "autor": "Autor exemplo",
                 "exclusivo": False, "termo": termo} for i in range(n)]

    out = garimpar(cfg, coletar=falso, buscar_modelos=modelos)
    out["demo"] = True
    _salvar(GARIMPO, out)

    # dois rascunhos de exemplo, com imagens provisórias, para ver o anúncio completo
    fila = []
    for t in out["termos"][:2]:
        rid = "exemplo" + hashlib.sha1(t["termo"].encode()).hexdigest()[:4]
        nome = t["termo"].replace(" impressão 3d", "").replace(" 3d", "").title()
        texto = {
            "titulos": [f"{nome} Impressão 3D Resistente Decoração Presente",
                        f"{nome} 3D Moderno Várias Cores Pronta Entrega",
                        f"Kit {nome} Impresso em 3D Acabamento Premium"],
            "descricao": (
                f"{nome} impresso em 3D com acabamento caprichado, pensado para durar.\n\n"
                "✔ Material: PLA de alta qualidade, resistente e leve\n"
                "✔ Feito sob encomenda, com conferência peça a peça\n"
                "✔ Embalagem reforçada para não quebrar no envio\n\n"
                "MEDIDAS APROXIMADAS\n"
                f"{t['peca']['dimensoes_cm'][0]} × {t['peca']['dimensoes_cm'][1]} × {t['peca']['dimensoes_cm'][2]} cm (embalado)\n\n"
                "CORES\nPreto, branco, cinza e azul. Informe a cor no chat ao comprar.\n\n"
                "CUIDADOS\nEvite deixar no sol forte ou dentro do carro: o PLA deforma acima de 55 °C.\n\n"
                f"PRAZO\nProduzimos em até {cfg['publicacao']['prazo_fabricacao_dias']} dias úteis e enviamos com rastreio.\n\n"
                "(Texto de exemplo. Com a chave da OpenAI, a IA escreve com as palavras dos anúncios que mais vendem.)"),
            "palavras_chave": [nome.lower(), "impressão 3d", "decoração", "presente", "organização"],
            "cores_sugeridas": ["Preto", "Branco", "Cinza", "Azul"],
        }
        fila.append(montar_rascunho(cfg, rid, t, texto, _imagens_exemplo(rid, nome)))
    _salvar(FILA, fila)


def _imagens_exemplo(rid: str, nome: str) -> list[str]:
    """Imagens provisórias (não são do produto), só para o painel ter o que mostrar."""
    from PIL import Image, ImageDraw

    pasta = DADOS / "imagens"
    pasta.mkdir(parents=True, exist_ok=True)
    cores = [(255, 122, 26), (62, 207, 142), (138, 180, 255)]
    caminhos = []
    for i, cor in enumerate(cores):
        img = Image.new("RGB", (800, 800), (245, 244, 240))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((220, 260 + i * 20, 580, 560), 40, fill=cor)
        d.ellipse((330, 160, 470, 300), fill=tuple(int(c * .8) for c in cor))
        d.text((40, 40), f"IMAGEM DE EXEMPLO {i + 1}/3", fill=(90, 90, 90))
        d.text((40, 740), nome, fill=(60, 60, 60))
        arq = pasta / f"{rid}_{i + 1}.jpg"
        img.save(arq, quality=85)
        caminhos.append(f"data/imagens/{arq.name}")
    return caminhos


def main():
    ap = argparse.ArgumentParser(prog="garimpo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("garimpar")
    g = sub.add_parser("gerar")
    g.add_argument("--top", type=int, default=3)
    g.add_argument("--termos", default="")
    g.add_argument("--oportunidades", default="")
    p = sub.add_parser("publicar")
    p.add_argument("--ids", required=True)
    sub.add_parser("demo")
    a = ap.parse_args()
    cfg = carregar_config()
    if a.cmd == "garimpar":
        garimpar(cfg)
    elif a.cmd == "gerar":
        gerar(cfg, a.top, [t.strip() for t in a.termos.split(",") if t.strip()] or None,
              oportunidades_ids=[o.strip() for o in a.oportunidades.split(",") if o.strip()] or None)
    elif a.cmd == "publicar":
        publicar(cfg, [i.strip() for i in a.ids.split(",") if i.strip()])
    elif a.cmd == "demo":
        demo(cfg)


if __name__ == "__main__":
    main()

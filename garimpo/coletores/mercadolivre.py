"""Mercado Livre: API oficial (busca e autenticação OAuth).

Crie um app em https://developers.mercadolivre.com.br e autorize com a sua conta.
Segredos: ML_CLIENT_ID, ML_CLIENT_SECRET, ML_REFRESH_TOKEN
(opcional GH_PAT para o robô atualizar o refresh token sozinho).
"""
from .. import salvar_segredo, segredo
from ..http import pedir, sessao

API = "https://api.mercadolibre.com"
_token_cache: str | None = None


def token() -> str | None:
    """Troca o refresh token por um access token (vale 6 horas)."""
    global _token_cache
    if _token_cache:
        return _token_cache
    cid = segredo("ML_CLIENT_ID", obrigatorio=False)
    csec = segredo("ML_CLIENT_SECRET", obrigatorio=False)
    rt = segredo("ML_REFRESH_TOKEN", obrigatorio=False)
    if not (cid and csec and rt):
        return None
    r = pedir(sessao(), "POST", f"{API}/oauth/token", data={
        "grant_type": "refresh_token", "client_id": cid,
        "client_secret": csec, "refresh_token": rt,
    })
    r.raise_for_status()
    dados = r.json()
    novo_rt = dados.get("refresh_token")
    # O ML troca o refresh token a cada uso: salvamos o novo nos segredos do repositório.
    if novo_rt and novo_rt != rt:
        salvar_segredo("ML_REFRESH_TOKEN", novo_rt)
    _token_cache = dados["access_token"]
    return _token_cache


def buscar(termo: str, limite: int = 40) -> list[dict]:
    tk = token()
    if not tk:
        print("[mercadolivre] sem credenciais — pulando")
        return []
    s = sessao()
    s.headers["Authorization"] = f"Bearer {tk}"
    itens: list[dict] = []
    offset = 0
    while len(itens) < limite:
        r = pedir(s, "GET", f"{API}/sites/MLB/search",
                  params={"q": termo, "limit": min(50, limite), "offset": offset})
        if r.status_code != 200:
            print(f"[mercadolivre] busca retornou {r.status_code}: {r.text[:200]}")
            break
        resultados = r.json().get("results", [])
        if not resultados:
            break
        for n in resultados:
            itens.append({
                "plataforma": "mercadolivre",
                "termo": termo,
                "id": n["id"],
                "titulo": n["title"],
                "preco": float(n["price"]),
                "preco_max": float(n.get("original_price") or n["price"]),
                "vendas": int(n.get("sold_quantity") or 0),
                "avaliacao": 0.0,
                "loja": (n.get("seller") or {}).get("nickname"),
                "link": n["permalink"],
                "imagem": n.get("thumbnail"),
            })
        offset += len(resultados)
    return itens[:limite]

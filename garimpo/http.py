"""Sessão HTTP com repetição automática e cabeçalhos de navegador."""
import time

import requests

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


def sessao() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "pt-BR,pt;q=0.9"})
    return s


def pedir(s: requests.Session, metodo: str, url: str, tentativas: int = 3, **kw) -> requests.Response:
    kw.setdefault("timeout", 30)
    ultimo = None
    for i in range(tentativas):
        try:
            r = s.request(metodo, url, **kw)
            if r.status_code in (429, 500, 502, 503, 504):
                ultimo = r
                time.sleep(2 ** i * 2)
                continue
            return r
        except requests.RequestException as e:  # rede instável
            ultimo = e
            time.sleep(2 ** i * 2)
    if isinstance(ultimo, requests.Response):
        return ultimo
    raise ultimo  # type: ignore[misc]

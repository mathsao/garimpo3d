"""Garimpo3D pessoal: garimpo de produtos 3D, comparação de preços e anúncios."""
import os
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "docs" / "data"


def carregar_config(caminho: str | os.PathLike | None = None) -> dict:
    with open(caminho or RAIZ / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def salvar_segredo(nome: str, valor: str) -> None:
    """Atualiza um segredo do repositório (tokens que mudam a cada renovação).

    Precisa do segredo GH_PAT (token do GitHub com permissão de Secrets).
    """
    import subprocess

    if not os.environ.get("GH_PAT"):
        print(f"AVISO: {nome} mudou mas GH_PAT não está configurado; atualize o segredo manualmente.")
        return
    subprocess.run(["gh", "secret", "set", nome, "--body", valor],
                   env={**os.environ, "GH_TOKEN": os.environ["GH_PAT"]}, check=False,
                   capture_output=True)
    os.environ[nome] = valor


def segredo(nome: str, obrigatorio: bool = True) -> str | None:
    """Lê chaves dos segredos do GitHub Actions (variáveis de ambiente)."""
    valor = os.environ.get(nome)
    if obrigatorio and not valor:
        raise RuntimeError(
            f"Segredo {nome} não configurado. Adicione em Settings > Secrets and variables > Actions."
        )
    return valor

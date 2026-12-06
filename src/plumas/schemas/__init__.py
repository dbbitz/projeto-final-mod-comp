"""Esquemas JSON (draft 2020-12) dos arquivos de metadados."""

import json
from functools import cache
from importlib import resources

from jsonschema import Draft202012Validator


@cache
def validador(nome: str) -> Draft202012Validator:
    texto = resources.files(__package__).joinpath(f"{nome}.schema.json").read_text(encoding="utf-8")
    return Draft202012Validator(json.loads(texto))


def erros(nome: str, dados) -> list[str]:
    """Lista legível de erros de esquema (vazia se válido)."""
    saida = []
    for e in sorted(validador(nome).iter_errors(dados), key=lambda e: list(e.absolute_path)):
        caminho = ".".join(str(p) for p in e.absolute_path) or "(raiz)"
        saida.append(f"{caminho}: {e.message}")
    return saida

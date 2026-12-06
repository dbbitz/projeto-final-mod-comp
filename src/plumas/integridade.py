"""Resumo de integridade (SHA-256) dos originais e derivados (FR-002, research R2)."""

import hashlib
from pathlib import Path

from .erros import IntegridadeViolada

_BLOCO = 1 << 20


def sha256_arquivo(caminho: Path | str) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        while bloco := f.read(_BLOCO):
            h.update(bloco)
    return h.hexdigest()


def sha256_bytes(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def conferir(caminho: Path | str, esperado: str) -> None:
    """Levanta :class:`IntegridadeViolada` se o hash do arquivo divergir de ``esperado``."""
    obtido = sha256_arquivo(caminho)
    if obtido != esperado:
        raise IntegridadeViolada(Path(caminho), esperado, obtido)

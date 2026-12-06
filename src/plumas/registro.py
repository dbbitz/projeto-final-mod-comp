"""Registro de execução em JSON (FR-022, research R11).

Uso::

    with registrar_execucao(projeto, "extrair", argumentos, semente=None) as reg:
        reg.adicionar_entrada(caminho_original)
        ...
        reg.adicionar_saida(caminho_gerado)

O arquivo ``experiments/runs/<AAAAMMDDTHHMMSSZ>_<comando>.json`` é gravado mesmo se houver exceção,
com ``status: "erro"``.
"""

import json
import platform
import subprocess
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any, Iterator

from .config import Projeto
from .integridade import sha256_arquivo

BIBLIOTECAS = ("av", "ImageHash", "pillow", "numpy", "PyYAML", "jsonschema", "plumas")


def agora_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _git(raiz: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(
            ["git", *args], cwd=raiz, capture_output=True, text=True, check=True, timeout=10
        )
        return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def versoes(raiz: Path) -> dict[str, Any]:
    libs = {}
    for nome in BIBLIOTECAS:
        try:
            libs[nome] = metadata.version(nome)
        except metadata.PackageNotFoundError:
            libs[nome] = None
    status = _git(raiz, "status", "--porcelain")
    return {
        "python": platform.python_version(),
        "bibliotecas": libs,
        "git_commit": _git(raiz, "rev-parse", "HEAD"),
        "git_sujo": bool(status) if status is not None else None,
    }


class Registro:
    def __init__(self, projeto: Projeto, comando: str, argumentos: dict, semente: int | None):
        self.projeto = projeto
        self.comando = comando
        self.argumentos = argumentos
        self.semente = semente
        self.entradas: list[dict] = []
        self.saidas: list[dict] = []
        self.notas: list[str] = []
        self.inicio = agora_utc()
        self.caminho: Path | None = None

    def _item(self, caminho: Path | str) -> dict:
        p = Path(caminho)
        return {
            "caminho": self.projeto.relativo(p),
            "sha256": sha256_arquivo(p) if p.is_file() else None,
        }

    def adicionar_entrada(self, caminho: Path | str) -> None:
        self.entradas.append(self._item(caminho))

    def adicionar_saida(self, caminho: Path | str) -> None:
        self.saidas.append(self._item(caminho))

    def anotar(self, texto: str) -> None:
        self.notas.append(texto)

    def gravar(self, status: str, erro: str | None = None) -> Path:
        fim = agora_utc()
        dados = {
            "comando": self.comando,
            "argumentos": self.argumentos,
            "config": self.projeto.config,
            "semente": self.semente,
            "versoes": versoes(self.projeto.raiz),
            "entradas": self.entradas,
            "saidas": self.saidas,
            "notas": self.notas,
            "inicio_utc": iso_utc(self.inicio),
            "fim_utc": iso_utc(fim),
            "status": status,
        }
        if erro:
            dados["erro"] = erro
        self.projeto.runs.mkdir(parents=True, exist_ok=True)
        base = f"{self.inicio.strftime('%Y%m%dT%H%M%SZ')}_{self.comando}"
        caminho = self.projeto.runs / f"{base}.json"
        n = 1
        while caminho.exists():
            n += 1
            caminho = self.projeto.runs / f"{base}_{n}.json"
        caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.caminho = caminho
        return caminho


@contextmanager
def registrar_execucao(
    projeto: Projeto, comando: str, argumentos: dict | None = None, semente: int | None = None
) -> Iterator[Registro]:
    reg = Registro(projeto, comando, argumentos or {}, semente)
    try:
        yield reg
    except BaseException as exc:
        reg.gravar("erro", f"{type(exc).__name__}: {exc}")
        raise
    reg.gravar("ok")

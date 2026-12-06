"""Configuração e caminhos do projeto (research R11; contracts/formatos.md)."""

import copy
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .erros import ErroUso

CONFIG_PADRAO = Path("configs/dados.yaml")

_CHAVES_OBRIGATORIAS = {
    "extracao": {"taxa_quadros", "formato"},
    "quase_duplicatas": {"algoritmo", "hash_size", "limiar_hamming", "faixa_folha_contatos"},
    "divisao": {"semente", "proporcao_treino_validacao"},
    "pluma_pequena": {"entrada_detector_px", "menor_lado_px", "fracao_minima_p5"},
    "negativos_publicos": {
        "fonte", "deslocamento_max_s", "espacamento_min_s", "por_sequencia", "sequencias",
    },
}


def _mesclar(base: dict, sobrescritas: dict) -> dict:
    saida = copy.deepcopy(base)
    for chave, valor in sobrescritas.items():
        if isinstance(valor, dict) and isinstance(saida.get(chave), dict):
            saida[chave] = _mesclar(saida[chave], valor)
        else:
            saida[chave] = valor
    return saida


def validar_config(cfg: dict) -> None:
    faltando = []
    for secao, chaves in _CHAVES_OBRIGATORIAS.items():
        if not isinstance(cfg.get(secao), dict):
            faltando.append(secao)
            continue
        faltando += [f"{secao}.{c}" for c in sorted(chaves - set(cfg[secao]))]
    if faltando:
        raise ErroUso("configuração incompleta; faltam: " + ", ".join(faltando))


def carregar_config(caminho: Path | str, sobrescritas: dict | None = None) -> dict:
    caminho = Path(caminho)
    if not caminho.exists():
        raise ErroUso(f"configuração não encontrada: {caminho}")
    with open(caminho, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    if sobrescritas:
        cfg = _mesclar(cfg, sobrescritas)
    validar_config(cfg)
    return cfg


@dataclass(frozen=True)
class Projeto:
    """Raiz do repositório, configuração efetiva e caminhos padronizados."""

    raiz: Path
    config: dict[str, Any] = field(default_factory=dict)

    def caminho(self, *partes: str) -> Path:
        return self.raiz.joinpath(*partes)

    @property
    def raw(self) -> Path:
        return self.caminho("data", "raw")

    @property
    def metadata(self) -> Path:
        return self.caminho("data", "metadata")

    @property
    def originais(self) -> Path:
        return self.metadata / "originais"

    @property
    def eventos(self) -> Path:
        return self.metadata / "eventos.yaml"

    @property
    def quadros_meta(self) -> Path:
        return self.metadata / "quadros"

    @property
    def derived(self) -> Path:
        return self.caminho("data", "derived")

    @property
    def frames(self) -> Path:
        return self.derived / "frames"

    @property
    def external(self) -> Path:
        return self.caminho("data", "external")

    @property
    def splits(self) -> Path:
        return self.caminho("data", "splits")

    @property
    def annotations(self) -> Path:
        return self.caminho("data", "annotations")

    @property
    def runs(self) -> Path:
        return self.caminho("experiments", "runs")

    def relativo(self, caminho: Path | str) -> str:
        """Caminho relativo à raiz, com ``/``, para gravar em metadados."""
        p = Path(caminho)
        try:
            return p.resolve().relative_to(self.raiz.resolve()).as_posix()
        except ValueError:
            return p.as_posix()


def carregar_projeto(
    raiz: Path | str | None = None,
    config: Path | str | None = None,
    sobrescritas: dict | None = None,
) -> Projeto:
    raiz = Path(raiz or os.environ.get("PLUMAS_RAIZ") or Path.cwd()).resolve()
    caminho_cfg = Path(config) if config else raiz / CONFIG_PADRAO
    return Projeto(raiz=raiz, config=carregar_config(caminho_cfg, sobrescritas))

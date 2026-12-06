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

    # Etapa 002 (detector)
    @property
    def modelos(self) -> Path:
        return self.caminho("experiments", "modelos")

    @property
    def avaliacoes(self) -> Path:
        return self.caminho("experiments", "avaliacoes")

    @property
    def relatorios(self) -> Path:
        return self.caminho("experiments", "relatorios")

    @property
    def predictions(self) -> Path:
        return self.caminho("data", "predictions")

    @property
    def yolo(self) -> Path:
        return self.derived / "yolo"

    @property
    def treinos(self) -> Path:
        return self.derived / "treinos"

    @property
    def dfire(self) -> Path:
        return self.external / "dfire"

    # Etapa 003 (segmentação)
    @property
    def masks(self) -> Path:
        return self.caminho("data", "masks")

    @property
    def mascaras_ref(self) -> Path:
        return self.annotations / "mascaras"

    @property
    def atributos(self) -> Path:
        return self.caminho("data", "atributos")

    @property
    def sam_derivados(self) -> Path:
        return self.derived / "sam"

    @property
    def avaliacoes_sam(self) -> Path:
        return self.caminho("experiments", "avaliacoes_sam")

    # Etapa 004 (análise temporal)
    @property
    def temporal(self) -> Path:
        return self.caminho("data", "temporal")

    # Etapa 005 (ERA5)
    @property
    def era5(self) -> Path:
        return self.caminho("data", "era5")

    @property
    def raw_era5(self) -> Path:
        return self.caminho("data", "raw", "era5")

    @property
    def external_era5(self) -> Path:
        return self.caminho("data", "external", "era5")

    @property
    def figuras_p3(self) -> Path:
        return self.relatorios / "p3_figuras"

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


CONFIG_DETECTOR = Path("configs/detector.yaml")

# Aumentos que criam cenas implausíveis para plumas (FR-003; research R4). Só podem ser ligados com
# ``comum.justificativa_aumento``.
AUMENTOS_IMPLAUSIVEIS = ("flipud", "mosaic", "mixup", "cutmix", "copy_paste", "degrees", "shear",
                         "perspective")


def carregar_config_detector(projeto: Projeto, caminho: Path | str | None = None) -> dict:
    """Lê e valida ``configs/detector.yaml`` (spec 002, FR-002, FR-003, FR-017)."""
    from . import schemas

    caminho = Path(caminho) if caminho else projeto.raiz / CONFIG_DETECTOR
    if not caminho.exists():
        raise ErroUso(f"configuração do detector não encontrada: {caminho}")
    cfg = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    validar_config_detector(cfg)
    return cfg


def validar_config_detector(cfg: dict) -> None:
    from . import schemas

    problemas = schemas.erros("config_detector", cfg)
    if problemas:
        raise ErroUso("configuração do detector inválida: " + "; ".join(problemas))
    ligados = [k for k in AUMENTOS_IMPLAUSIVEIS if cfg["comum"]["aumento"].get(k, 0)]
    if ligados and not cfg["comum"].get("justificativa_aumento"):
        raise ErroUso(f"aumentos implausíveis ligados sem justificativa (FR-003): {', '.join(ligados)}")
    confs = cfg["configuracoes"]
    for nome, c in confs.items():
        if c["partida"] != "modelo_base" and c["partida"] not in confs:
            raise ErroUso(f"configuração '{nome}': partida '{c['partida']}' desconhecida")
    if "projeto" in confs and "dfire_ajuste" in confs:
        a = {k: v for k, v in confs["projeto"].items() if k != "partida"}
        b = {k: v for k, v in confs["dfire_ajuste"].items() if k != "partida"}
        if a != b:
            diferentes = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
            raise ErroUso("'projeto' e 'dfire_ajuste' devem diferir só na partida (FR-017); "
                          f"diferem em: {', '.join(diferentes)}")


CONFIG_SEGMENTACAO = Path("configs/segmentacao.yaml")


def carregar_config_segmentacao(projeto: Projeto, caminho: Path | str | None = None) -> dict:
    """Lê e valida ``configs/segmentacao.yaml`` (spec 003, FR-001, FR-005)."""
    caminho = Path(caminho) if caminho else projeto.raiz / CONFIG_SEGMENTACAO
    if not caminho.exists():
        raise ErroUso(f"configuração da segmentação não encontrada: {caminho}")
    cfg = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    validar_config_segmentacao(cfg)
    return cfg


def validar_config_segmentacao(cfg: dict) -> None:
    from . import schemas

    problemas = schemas.erros("config_segmentacao", cfg)
    if problemas:
        raise ErroUso("configuração da segmentação inválida: " + "; ".join(problemas))
    sel = cfg["selecao"]
    if sel["criterio"] == "maior_escore" and sel.get("uso") != "comparacao":
        raise ErroUso("o critério 'maior_escore' só é aceito com 'uso: comparacao' (FR-005: a hipótese "
                      "não é escolhida pelo maior escore do segmentador)")
    if sel["cobertura_minima"] >= sel["cobertura_maxima"]:
        raise ErroUso("selecao.cobertura_minima deve ser menor que selecao.cobertura_maxima")


CONFIG_TEMPORAL = Path("configs/temporal.yaml")


def carregar_config_temporal(projeto: Projeto, caminho: Path | str | None = None) -> dict:
    """Lê e valida ``configs/temporal.yaml`` (spec 004)."""
    from . import schemas

    caminho = Path(caminho) if caminho else projeto.raiz / CONFIG_TEMPORAL
    if not caminho.exists():
        raise ErroUso(f"configuração temporal não encontrada: {caminho}")
    cfg = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    problemas = schemas.erros("config_temporal", cfg)
    if problemas:
        raise ErroUso("configuração temporal inválida: " + "; ".join(problemas))
    return cfg


CONFIG_ERA5 = Path("configs/era5.yaml")


def carregar_config_era5(projeto: Projeto, caminho: Path | str | None = None) -> dict:
    """Lê e valida ``configs/era5.yaml`` (spec 005)."""
    from . import schemas

    caminho = Path(caminho) if caminho else projeto.raiz / CONFIG_ERA5
    if not caminho.exists():
        raise ErroUso(f"configuração do ERA5 não encontrada: {caminho}")
    cfg = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    problemas = schemas.erros("config_era5", cfg)
    if problemas:
        raise ErroUso("configuração do ERA5 inválida: " + "; ".join(problemas))
    return cfg

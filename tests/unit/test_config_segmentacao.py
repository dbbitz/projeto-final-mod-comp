"""Configuração da segmentação (T006; FR-001, FR-005)."""

import copy
from pathlib import Path

import pytest
import yaml

from plumas.config import validar_config_segmentacao
from plumas.erros import ErroUso

PADRAO = yaml.safe_load((Path(__file__).parents[2] / "configs/segmentacao.yaml").read_text("utf-8"))


def test_configuracao_padrao_carrega():
    validar_config_segmentacao(copy.deepcopy(PADRAO))


def test_maior_escore_so_para_comparacao():
    cfg = copy.deepcopy(PADRAO)
    cfg["selecao"]["criterio"] = "maior_escore"
    with pytest.raises(ErroUso, match="maior_escore"):
        validar_config_segmentacao(cfg)
    cfg["selecao"]["uso"] = "comparacao"
    validar_config_segmentacao(cfg)


@pytest.mark.parametrize("caminho,valor", [(("refinamento", "iteracoes"), -1),
                                           (("selecao", "fixado_em"), "06/12/2026"),
                                           (("modelo", "sha256"), "abc")])
def test_valores_invalidos_recusados(caminho, valor):
    cfg = copy.deepcopy(PADRAO)
    cfg[caminho[0]][caminho[1]] = valor
    with pytest.raises(ErroUso, match="inválida"):
        validar_config_segmentacao(cfg)

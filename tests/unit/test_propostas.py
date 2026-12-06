"""Seleção da hipótese, pós-processamento e marcas (T012; FR-004–FR-007; research R4, R5)."""

import copy
from pathlib import Path

import numpy as np
import pytest
import yaml

from plumas.segmentacao.propostas import (marcas, metricas_mascara, pos_processar, propor,
                                          selecionar)
from tests.fakes import SegmentadorFalso

CFG = yaml.safe_load((Path(__file__).parents[2] / "configs/segmentacao.yaml").read_text("utf-8"))
CAIXA = [10, 10, 50, 40]


def _m(h=60, w=80):
    return np.zeros((h, w), bool)


def _met(cob, fora, comp, area=100):
    return {"cobertura_caixa": cob, "fracao_fora": fora, "componentes": comp, "area_px": area}


def test_metricas_da_mascara():
    m = _m()
    m[10:40, 10:30] = True        # 600 px dentro da caixa (40 × 30 = 1200)
    m[0:5, 0:4] = True            # 20 px fora, outra componente
    met = metricas_mascara(m, CAIXA)
    assert met["area_px"] == 620 and met["componentes"] == 2
    assert met["cobertura_caixa"] == pytest.approx(0.5)
    assert met["fracao_fora"] == pytest.approx(20 / 620, abs=1e-6)


def test_caixa_inteira_inelegivel_e_menos_componentes_vence():
    mets = [_met(1.0, 0.0, 1), _met(0.6, 0.01, 3), _met(0.5, 0.0, 1)]
    idx, motivo, fallback, eleg = selecionar(mets, [0.95, 0.9, 0.7], CFG["selecao"])
    assert idx == 2 and not fallback and eleg == [False, True, True]
    assert "h0" in motivo and "cobertura" in motivo and "componentes" in motivo


def test_menor_fracao_fora_vence_fora_da_tolerancia():
    mets = [_met(0.5, 0.20, 1), _met(0.5, 0.01, 4)]
    idx, _, _, _ = selecionar(mets, [0.99, 0.5], CFG["selecao"])
    assert idx == 1


def test_empate_vai_para_o_maior_escore():
    mets = [_met(0.5, 0.0, 1), _met(0.6, 0.01, 1)]
    assert selecionar(mets, [0.4, 0.8], CFG["selecao"])[0] == 1


def test_nenhuma_elegivel_usa_maior_escore_com_marca():
    mets = [_met(1.0, 0.0, 1), _met(0.01, 0.0, 1)]
    idx, motivo, fallback, _ = selecionar(mets, [0.3, 0.9], CFG["selecao"])
    assert idx == 1 and fallback and "nenhuma" in motivo


def test_criterio_maior_escore_para_comparacao():
    sel = {**CFG["selecao"], "criterio": "maior_escore", "uso": "comparacao"}
    assert selecionar([_met(1.0, 0.5, 9), _met(0.5, 0, 1)], [0.9, 0.1], sel)[0] == 0


def test_fechamento_une_metades_separadas_por_1px():
    m = _m()
    m[10:40, 10:29] = True
    m[10:40, 30:50] = True
    out = pos_processar(m, CAIXA, CFG["pos_processamento"])
    assert metricas_mascara(out, CAIXA)["componentes"] == 1


def test_ilha_pequena_some_e_buraco_e_preenchido():
    m = _m(100, 100)
    m[10:90, 10:90] = True
    m[40:50, 40:50] = False        # buraco
    m[95, 95] = True               # ilha de 1 px (< 1 % da maior)
    pp = {**CFG["pos_processamento"], "fechamento_frac": 0.0}
    out = pos_processar(m, [10, 10, 90, 90], pp)
    assert out[45, 45] and not out[95, 95]
    assert metricas_mascara(out, [10, 10, 90, 90])["componentes"] == 1


def test_marcas():
    al = CFG["alertas"]
    m = _m()
    m[0:20, 10:30] = True                    # toca a borda de cima
    assert "truncada" in marcas(m, CAIXA, al, fundida=False, fallback=False)
    assert "pequena" in marcas(m, [10, 10, 30, 30], al, False, False)
    assert "vazia" in marcas(_m(), CAIXA, al, False, False)
    fora = _m()
    fora[20:30, 20:30] = True
    fora[50:58, 60:78] = True                # 144 de 244 px fora da caixa
    assert "vazamento" in marcas(fora, CAIXA, al, False, False)
    assert set(marcas(fora, CAIXA, al, True, True)) >= {"fundida", "criterio_fallback"}


def test_propor_com_modelo_falso():
    seg = SegmentadorFalso()
    img = np.zeros((60, 80, 3), np.uint8)
    p = propor(seg, seg.embedding(img), CAIXA, CFG, fundida=False)
    assert p["maior_escore"] == 0 and p["escolhida"] == 1        # elipse, não a caixa inteira
    assert len(p["hipoteses"]) == 3 and not p["hipoteses"][0]["elegivel"]
    assert p["mascaras"]["hipoteses"].shape == (3, 60, 80)
    assert p["mascaras"]["final"].dtype == bool and p["metricas"]["componentes"] == 1
    assert seg.chamadas == 2                                      # 3 hipóteses + 1 refinamento
    sem = copy.deepcopy(CFG)
    sem["refinamento"]["iteracoes"] = 0
    p0 = propor(seg, seg.embedding(img), CAIXA, sem)
    assert (p0["mascaras"]["refinada"] == p0["mascaras"]["hipoteses"][1]).all()

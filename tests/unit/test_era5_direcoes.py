"""Direções do vento e diferença angular (spec 005, T005; R6)."""

import pytest

from plumas.era5.direcoes import calmo, diferenca_angular, direcao_de, direcao_para, velocidade


def test_exemplo_da_spec():
    assert velocidade(3, -4) == pytest.approx(5)
    assert direcao_para(3, -4) == pytest.approx(143.130, abs=1e-3)
    assert direcao_de(3, -4) == pytest.approx(323.130, abs=1e-3)


@pytest.mark.parametrize("u,v,para", [(0, 1, 0), (1, 0, 90), (0, -1, 180), (-1, 0, 270)])
def test_cardeais(u, v, para):
    assert direcao_para(u, v) == pytest.approx(para)
    assert direcao_de(u, v) == pytest.approx((para + 180) % 360)


def test_diferenca_cruzando_zero():
    assert diferenca_angular(350, 10) == pytest.approx(20)
    assert diferenca_angular(10, 350) == pytest.approx(20)
    assert diferenca_angular(90, 270) == pytest.approx(180)
    assert diferenca_angular(45, 45) == 0


def test_calmaria():
    assert calmo(0.3, 0.3, 0.5) and not calmo(0.4, 0.4, 0.5)

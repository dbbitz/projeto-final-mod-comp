"""Previsões versionadas (T039; FR-018, FR-020)."""

import pytest

from plumas import schemas
from plumas.detector.previsoes import caixa_saida


def test_caixa_em_pixels_e_fracao():
    c = caixa_saida([100.0, 50.0, 300.0, 250.0], 0.9123456, 400, 500, 0.25)
    assert c["xyxy_px"] == [100.0, 50.0, 300.0, 250.0]
    assert c["xywh_frac"] == pytest.approx([0.5, 0.3, 0.5, 0.4])
    assert c["escore"] == 0.9123 and c["acima_do_limiar"] is True
    assert caixa_saida([0, 0, 1, 1], 0.1, 10, 10, 0.25)["acima_do_limiar"] is False


def test_esquema_exige_quadros_sem_deteccao_com_lista_vazia():
    base = {"versao": "projeto-s42-00000000", "original": "x", "limiar_operacional": 0.25, "escore_minimo": 0.001,
            "unidade": "aparente", "divisao": 1}
    ok = {**base, "quadros": [{"id": "x_f000000", "subconjunto": "teste", "dentro_da_amostra": False,
                               "largura": 10, "altura": 10, "caixas": []}]}
    assert schemas.erros("previsoes", ok) == []
    sem_caixas = {**base, "quadros": [{"id": "x_f000000", "subconjunto": "teste", "dentro_da_amostra": False,
                                       "largura": 10, "altura": 10}]}
    assert schemas.erros("previsoes", sem_caixas)

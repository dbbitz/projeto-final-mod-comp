"""Figuras de revisão (T019; FR-012)."""

import numpy as np

from plumas.config import carregar_projeto
from plumas.segmentacao.figuras import AMARELO, MAGENTA, VERDE, figura, gerar_figuras, ordem_folha


def test_figura_tem_caixa_contorno_e_hipoteses():
    img = np.full((64, 64, 3), 30, np.uint8)
    final = np.zeros((64, 64), bool)
    final[20:40, 20:40] = True
    h = [np.ones((64, 64), bool), final, final]
    p = {"id": "q-c0", "caixa_xyxy_px": [10, 10, 50, 50], "escolhida": 1, "maior_escore": 0,
         "metricas": {"area_px": 400, "fracao_fora": 0.0, "componentes": 1}, "marcas": []}
    fig = np.asarray(figura(img, p, final, h, "pendente"))
    cores = {tuple(c) for c in fig.reshape(-1, 3)}
    assert AMARELO in cores and VERDE in cores
    assert any(c[0] > 120 and c[2] > 120 and c[1] < 100 for c in cores)        # magenta mesclado (h0)
    assert MAGENTA not in {tuple(c) for c in np.asarray(figura(img, p, final, None, "aceita")).reshape(-1, 3)}


def test_folha_poe_alertas_primeiro():
    ps = [{"id": "a-c0", "quadro": "a", "marcas": []}, {"id": "b-c0", "quadro": "b", "marcas": ["vazamento"]},
          {"id": "c-c0", "quadro": "c", "marcas": ["pequena"]}]
    assert [p["id"] for p in ordem_folha(ps)] == ["b-c0", "a-c0", "c-c0"]


def test_gerar_figuras(projeto_tmp):
    from tests.conftest import execucao_sintetica

    ex = execucao_sintetica(projeto_tmp)
    r = gerar_figuras(carregar_projeto(projeto_tmp), ex)
    assert r["n_figuras"] > 0 and r["n_folhas"] >= 1
    assert len(list(r["pasta"].glob("folha_*.png"))) == r["n_folhas"]

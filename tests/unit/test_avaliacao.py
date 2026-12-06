"""Avaliador da P1 (T019; FR-007–FR-011; research R7). Casos calculados à mão."""

import pytest

from plumas.detector.avaliacao import QuadroAval, ap_101, calcular, parear

CFG = {"limiar_confianca": 0.25, "limiar_iou": 0.5, "escore_minimo": 0.001, "regra_epoca": "ultima",
       "estrato_minimo": 5, "bootstrap": {"n": 200, "semente": 42}}


def ref(x1, y1, x2, y2, tipo="cinza", fundida="nao"):
    return {"xyxy": [x1, y1, x2, y2], "tipo_visual": tipo, "fundida": fundida}


def test_pareamento_guloso_uma_referencia_por_previsao():
    classes, ious, alvo, nao = parear([[0, 0, 10, 10]], [([0, 0, 10, 10], 0.9), ([0, 0, 10, 9], 0.8)], 0.5)
    assert classes == ["VP", "FP"] and alvo == [0, None] and nao == []
    assert ious[0] == pytest.approx(1.0)


def test_ap_101_calculado_a_mao():
    # 2 referências; previsões por escore: VP, FP, VP → envelope 1,0 até r=0,5 e 2/3 depois
    assert ap_101([0.9, 0.8, 0.7], [True, False, True], 2) == pytest.approx((51 + 50 * 2 / 3) / 101)
    assert ap_101([0.9], [True], 1) == pytest.approx(1.0)
    assert ap_101([], [], 3) == 0.0
    assert ap_101([0.5], [False], 0) is None


def test_precisao_revocacao_no_limiar_e_fundida():
    # pluma fundida: uma referência grande, três previsões dentro → 1 VP + 2 FP
    q = QuadroAval("a_f000000", [ref(0, 0, 100, 100, fundida="sim")],
                   [([0, 0, 100, 100], 0.9), ([0, 0, 50, 50], 0.8), ([50, 50, 100, 100], 0.7),
                    ([0, 0, 100, 100], 0.1)],  # abaixo do limiar: não conta em P/R
                   100, 100, estratos={"fundida": "sim"})
    g = calcular([q], CFG)["geral"]
    assert (g["vp"], g["fp"], g["fn"]) == (1, 2, 0)
    assert g["precisao"]["valor"] == pytest.approx(1 / 3)
    assert g["revocacao"]["valor"] == pytest.approx(1.0)


def test_negativos_por_tipo_e_origem():
    quadros = [
        QuadroAval("p_f000000", [ref(0, 0, 10, 10)], [([0, 0, 10, 10], 0.9)], 64, 64),
        QuadroAval("n1", [], [([1, 1, 5, 5], 0.6), ([6, 6, 9, 9], 0.3)], 64, 64, "publico", "nuvem"),
        QuadroAval("n2", [], [([1, 1, 5, 5], 0.2)], 64, 64, "publico", "nuvem"),
        QuadroAval("n3", [], [], 64, 64, "publico", "ceu_claro"),
    ]
    neg = calcular(quadros, CFG)["negativos"]
    assert neg["por_tipo"]["nuvem"] == {"n": 2, "taxa_fp": 0.5, "deteccoes_por_imagem": 1.0}
    assert neg["por_tipo"]["ceu_claro"]["taxa_fp"] == 0.0
    assert neg["por_origem"]["publico"]["n"] == 3
    assert neg["geral"]["taxa_fp"] == pytest.approx(1 / 3)


def test_estratos_descritivos_e_tipo_visual():
    quadros = [QuadroAval(f"p_f{k:06d}", [ref(0, 0, 10, 10, tipo="branca" if k else "escura")],
                          [([0, 0, 10, 10], 0.9)] if k else [], 64, 64,
                          estratos={"iluminacao": "noite"}) for k in range(3)]
    e = calcular(quadros, CFG)["estratos"]
    assert e["iluminacao"]["noite"]["n"] == 3 and e["iluminacao"]["noite"]["descritivo"] is True
    assert e["tipo_visual"]["branca"]["revocacao"] == 1.0
    assert e["tipo_visual"]["escura"]["revocacao"] == 0.0


def test_bootstrap_reprodutivel():
    quadros = [QuadroAval(f"p_f{k:06d}", [ref(0, 0, 10, 10)],
                          [([0, 0, 10, 10], 0.9)] if k % 2 else [([20, 20, 30, 30], 0.9)], 64, 64)
               for k in range(8)]
    a = calcular(quadros, CFG)["geral"]["revocacao"]["ic95"]
    b = calcular(quadros, CFG)["geral"]["revocacao"]["ic95"]
    assert a == b and a[0] < 0.5 < a[1]

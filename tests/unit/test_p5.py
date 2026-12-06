"""Critério de pluma pequena e decisão da P5 (T047; FR-021, FR-023; SC-008)."""

import json

import pytest

from plumas.config import carregar_projeto
from plumas.erros import ErroValidacao
from plumas.p5 import decidir


def _lote(proj, nome, caixas_px, largura=720, altura=1280):
    quadros = {}
    for k, (w, h) in enumerate(caixas_px):
        quadros[f"q_f{k:06d}"] = {"estado": "revisado", "largura": largura, "altura": altura, "caixas": [{
            "rotulo": "pluma", "xc": 0.5, "yc": 0.5, "w": w / largura, "h": h / altura,
            "px": {"xtl": 0, "ytl": 0, "xbr": w, "ybr": h},
            "tipo_visual": "cinza", "fonte": "queimada", "fundida": "nao"}]}
    quadros["neg"] = {"estado": "revisado", "largura": 80, "altura": 40, "caixas": []}
    quadros["pend"] = {"estado": "nao_anotado", "largura": largura, "altura": altura, "caixas": [{
        "rotulo": "pluma", "xc": 0.5, "yc": 0.5, "w": 0.01, "h": 0.01, "px": {},
        "tipo_visual": "cinza", "fonte": "queimada", "fundida": "nao"}]}
    base = proj.annotations / nome
    base.mkdir(parents=True)
    (base / "atributos.json").write_text(json.dumps(
        {"lote": nome, "unidade": "fração da imagem (aparente)", "quadros": quadros}), encoding="utf-8")


@pytest.fixture
def proj(projeto_tmp):
    return carregar_projeto(projeto_tmp)


def test_limite_de_32_px_na_entrada(proj):
    _lote(proj, "a", [(60, 100), (64, 100), (300, 400), (300, 400), (300, 400)])
    d = decidir(proj, "a", {"q"})
    assert d["escala_por_quadro"] == {"720x1280": 0.5}
    assert d["n_caixas"] == 5            # ignora negativo e quadro não anotado
    assert d["n_pequenas"] == 1          # só 60×100 → 30 px
    assert d["fracao_pequenas"] == 0.2
    assert d["p5_entra"] is True         # 20 % ≥ 20 %


def test_nenhuma_pequena(proj):
    _lote(proj, "b", [(64, 100)] * 5)
    d = decidir(proj, "b", {"q"})
    assert d["n_pequenas"] == 0 and d["p5_entra"] is False
    assert "aparente" in d["unidade"]


def test_reprodutivel(proj):
    _lote(proj, "c", [(60, 100), (500, 900)])
    decidir(proj, "c", {"q"})
    primeiro = (proj.metadata / "decisao_p5.json").read_text("utf-8")
    decidir(proj, "c", {"q"})
    assert (proj.metadata / "decisao_p5.json").read_text("utf-8") == primeiro


def test_sem_caixas_e_erro(proj):
    _lote(proj, "d", [])
    with pytest.raises(ErroValidacao):
        decidir(proj, "d", {"q"})


def test_ignora_quadros_fora_do_teste(proj):
    _lote(proj, "e", [(60, 100), (500, 900)])
    with pytest.raises(ErroValidacao):
        decidir(proj, "e", {"outro"})  # nenhum quadro do lote pertence ao teste
    d = decidir(proj, "e", {"q", "neg"})
    assert d["quadros_fora_do_teste_ignorados"] == 1  # o quadro "pend"

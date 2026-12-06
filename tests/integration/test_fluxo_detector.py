"""Fluxo do detector pela CLI sobre dados sintéticos (T023, T027, T040; SC-004–SC-006, SC-008)."""

import json

import pytest
import yaml

from plumas.__main__ import main
from plumas.config import carregar_projeto
from plumas.detector.comum import indice_imagens
from tests.conftest import config_detector_teste, lote_sintetico, projeto_com_divisao

pytestmark = pytest.mark.lento


def test_montar_treinar_avaliar_inspecionar_prever(projeto_detector):
    raiz = projeto_detector
    r = lambda *a: main(["--raiz", str(raiz), *a])  # noqa: E731
    d = projeto_com_divisao(raiz)
    cfg = config_detector_teste(epocas=2)
    cfg["minimo_quadros_revisados"] = 1
    (raiz / "configs/detector.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True))
    proj = carregar_projeto(raiz)
    imagens = indice_imagens(proj, so_selecionados=True)
    sub = {i: g["subconjunto"] for g in d["grupos"] for i in g["itens"]}
    tv = {q: [(0.5, 0.5, 0.5, 0.5)] for q, im in imagens.items() if sub.get(im.item) in ("treino", "validacao")}
    teste = sorted(q for q, im in imagens.items() if sub.get(im.item) == "teste")
    lote_sintetico(raiz, "treino-v1", tv)
    # teste: metade com pluma, metade negativos revisados, um não revisado
    lote_sintetico(raiz, "teste-v1", {q: ([(0.5, 0.4, 0.6, 0.5)] if k % 2 else []) if k < len(teste) - 1 else None
                                      for k, q in enumerate(teste)})

    assert r("detector", "montar", "--divisao", "1", "--lotes", "treino-v1") == 0
    cid = next((raiz / "data/derived/yolo").iterdir()).name
    assert r("detector", "treinar", "--configuracao", "projeto", "--conjunto", cid, "--semente", "42") == 0
    versao = next((raiz / "experiments/modelos").iterdir()).name

    assert r("detector", "avaliar", "--versao", versao, "--lote-teste", "teste-v1") == 0
    assert r("detector", "avaliar", "--versao", versao, "--lote-teste", "teste-v1") == 0
    base = raiz / "experiments/avaliacoes" / versao
    assert sorted(p.name for p in base.iterdir()) == ["consulta-1", "consulta-2"]  # FR-012
    met = json.loads((base / "consulta-1/metricas.json").read_text())
    assert met["geral"]["n_quadros"] == len(teste) - 1
    assert any("sem a tag 'revisado'" in a for a in met["avisos"])
    assert any("único original" in a for a in met["avisos"])

    assert r("detector", "inspecionar", "--versao", versao, "--consulta", "1", "--nota", "pluma fundida ok") == 0
    figs = list((raiz / "data/derived/inspecao" / versao / "consulta-1").glob("*.png"))
    assert len(figs) == len(teste) - 1  # SC-005: toda figura de quadro avaliado
    assert (base / "consulta-1/folha_fp_negativos.png").exists() and (base / "consulta-1/folha_fn.png").exists()
    assert "pluma fundida ok" in (base / "consulta-1/observacoes.md").read_text()

    assert r("detector", "prever", "--versao", versao) == 0
    prev = {p.stem: json.loads(p.read_text()) for p in (raiz / "data/predictions" / versao).glob("*.json")}
    todos = indice_imagens(proj)
    n = sum(len(v["quadros"]) for v in prev.values())
    assert n == sum(1 for im in todos.values() if im.origem == "projeto")  # SC-006, inclusive redundantes
    for original, v in prev.items():
        for q in v["quadros"]:
            assert q["dentro_da_amostra"] == (sub[original] in ("treino", "validacao"))
    assert r("detector", "prever", "--versao", versao) == 2  # FR-019

    assert r("relatorio", "p1") == 0
    assert list((raiz / "experiments/relatorios").glob("p1_*.md"))

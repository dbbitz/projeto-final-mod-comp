"""Atributos aparentes (T026; SC-001, SC-004, SC-005, SC-009; FR-015–FR-018)."""

import csv
import json
import math

import numpy as np
import pytest
import yaml

from plumas.config import carregar_projeto
from plumas.segmentacao.atributos import COLUNAS, atributos_mascara, extrair
from plumas.segmentacao.execucao import carregar_execucao, gravar_mascara
from plumas.segmentacao.revisao import aplicar_revisao, carregar_revisao, registrar_correcao
from tests.conftest import execucao_sintetica


def test_retangulo():
    m = np.zeros((100, 120), bool)
    m[30:50, 10:50] = True                      # 40 × 20 px com canto em (10, 30)
    a = atributos_mascara(m)
    assert a["area_px2_aparente"] == 800 and a["largura_px_aparente"] == 40 and a["altura_px_aparente"] == 20
    assert a["razao_aspecto_aparente"] == 2
    assert (a["centroide_x_px_aparente"], a["centroide_y_px_aparente"]) == (30, 40)
    assert a["orientacao_graus_aparente"] == pytest.approx(0, abs=1e-9)
    assert a["centroide_x_fracao_aparente"] == pytest.approx(0.25) and a["area_fracao_aparente"] == pytest.approx(800 / 12000)


@pytest.mark.parametrize("graus", [30, -45, 89])
def test_elipse_girada(graus):
    h = w = 301
    t = math.radians(graus)
    yy, xx = np.mgrid[0:h, 0:w] + 0.5
    dx, dy = xx - 150.5, yy - 150.5
    xr, yr = dx * math.cos(t) + dy * math.sin(t), -dx * math.sin(t) + dy * math.cos(t)
    m = (xr / 120) ** 2 + (yr / 40) ** 2 <= 1
    a = atributos_mascara(m)
    assert a["orientacao_graus_aparente"] == pytest.approx(graus, abs=1.0)
    assert a["centroide_x_px_aparente"] == pytest.approx(150.5, abs=1) and a["centroide_y_px_aparente"] == pytest.approx(150.5, abs=1)


def test_nomes_das_colunas():
    medidas = [c for c in COLUNAS if c.endswith("_aparente")]
    assert len(medidas) == 12
    for c in COLUNAS:
        assert not c.startswith(("u_", "v_")) and "_u_" not in c and "_v_" not in c
        assert not any(u in c for u in ("metro", "_m2", "_ms"))


def _editar(raiz, ex, alt):
    p = raiz / "data/masks" / ex / "revisao.yaml"
    d = yaml.safe_load(p.read_text())
    for pid, c in alt.items():
        d["propostas"][pid].update(c)
    p.write_text(yaml.safe_dump(d, sort_keys=False))


def test_extrair_so_revisadas_lacunas_e_correcao(projeto_tmp):
    from tests.conftest import projeto_com_divisao

    projeto_com_divisao(projeto_tmp)
    proj = carregar_projeto(projeto_tmp)
    from plumas.detector.comum import indice_imagens

    proprio = sorted(q for q, im in indice_imagens(proj).items() if im.item == "proprio")
    ex = execucao_sintetica(projeto_tmp, sem_caixa=(proprio[0],))
    reg, prop = carregar_execucao(proj, ex)
    ps = {p["quadro"]: p for p in prop["propostas"]}
    pa, pr, pc = ps[proprio[1]], ps[proprio[2]], ps[proprio[3]]
    _editar(projeto_tmp, ex, {pa["id"]: {"status": "aceita"},
                              pr["id"]: {"status": "rejeitada", "motivo": "nao_e_pluma"},
                              pc["id"]: {"status": "corrigida"}})
    aplicar_revisao(proj, ex, "integrante-a")
    r = extrair(proj, ex)
    linhas = list(csv.DictReader(open(r["pasta"] / "atributos.csv")))
    assert [ln["proposta"] for ln in linhas] == [pa["id"]]            # corrigida sem máscara não conta
    assert linhas[0]["usos_permitidos"] and linhas[0]["instante_s"] != ""
    lac = {ln["quadro"]: ln["motivo"] for ln in csv.DictReader(open(r["pasta"] / "lacunas.csv"))}
    assert lac[proprio[0]] == "sem_deteccao" and lac[pr["quadro"]] == "rejeitada" and lac[pc["quadro"]] == "pendente"
    assert set(lac) | {ln["quadro"] for ln in linhas} == set(reg["quadros"])          # SC-009
    assert r["pendentes"] == len(prop["propostas"]) - 2

    # correção importada prevalece e toca a borda: truncada
    m = np.zeros((pc["altura"], pc["largura"]), bool)
    m[0:5, 0:10] = True
    sha = gravar_mascara(m, projeto_tmp / "data/masks" / ex / "correcoes" / f"{pc['id']}.png")
    registrar_correcao(proj, ex, pc["id"], f"correcoes/{pc['id']}.png", sha, "integrante-a")
    extrair(proj, ex)
    ln = {x["proposta"]: x for x in csv.DictReader(open(r["pasta"] / "atributos.csv"))}[pc["id"]]
    assert ln["origem_mascara"] == "corrigida" and ln["area_px2_aparente"] == "50" and ln["truncada"] == "1"
    d = json.loads((r["pasta"] / "dicionario.json").read_text())
    assert "(u, v)" in d["convencoes"] and set(d["colunas"]) == set(COLUNAS)
    assert carregar_revisao(proj, ex)[pc["id"]]["status"] == "corrigida"


def test_nao_anotados_do_lote_de_referencia_viram_lacunas(projeto_tmp):
    """SC-009: quadro do lote sem anotação revisada aparece nas lacunas como 'nao_anotado'."""
    import copy

    from plumas.detector.comum import indice_imagens
    from plumas.segmentacao.execucao import caixas_referencia, segmentar
    from tests.conftest import CONFIG_SAM, lote_sintetico, projeto_com_divisao
    from tests.fakes import SegmentadorFalso

    projeto_com_divisao(projeto_tmp)
    proj = carregar_projeto(projeto_tmp)
    proprio = sorted(q for q, im in indice_imagens(proj).items() if im.item == "proprio")
    lote_sintetico(projeto_tmp, "teste-v1", {proprio[0]: [(0.5, 0.5, 0.6, 0.6)], proprio[1]: None})
    cfg = copy.deepcopy(yaml.safe_load(CONFIG_SAM.read_text("utf-8")))
    ex = segmentar(proj, cfg, caixas_referencia(proj, "teste-v1"), segmentador=SegmentadorFalso())["execucao"]
    r = extrair(proj, ex)
    lac = {ln["quadro"]: ln["motivo"] for ln in csv.DictReader(open(r["pasta"] / "lacunas.csv"))}
    assert lac == {proprio[0]: "pendente", proprio[1]: "nao_anotado"}

"""Métricas da P2 (T031; FR-019a–FR-022)."""

import copy

import numpy as np
import pytest
import yaml

from plumas.config import carregar_projeto
from plumas.detector.comum import indice_imagens
from plumas.erros import ErroValidacao
from plumas.segmentacao.avaliacao import avaliar, bootstrap, metricas_quadro, teto_anotadores
from plumas.segmentacao.execucao import caixas_referencia, segmentar
from plumas.segmentacao.referencias import importar_lote, sortear
from tests.conftest import CONFIG_SAM, execucao_sintetica, lote_sintetico, projeto_com_divisao
from tests.fakes import SegmentadorFalso
from tests.unit.test_referencias import _zip

CFG = yaml.safe_load(CONFIG_SAM.read_text("utf-8"))


def test_metricas_com_incerto():
    ref = np.array([[1, 1, 1, 1, 0, 0, 2, 2, 0, 0]], np.uint8)
    pred = np.array([[0, 1, 1, 1, 1, 1, 1, 0, 0, 0]], bool)
    m = metricas_quadro(pred, ref)
    assert m == {"iou": pytest.approx(0.5), "precisao": pytest.approx(0.6), "revocacao": pytest.approx(0.75)}


def test_teto_entre_anotadores():
    a = {"q": {"mascara": np.array([[1, 1, 0, 2]], np.uint8), "anotador": "a"}}
    b = {"q": {"mascara": np.array([[1, 0, 1, 1]], np.uint8), "anotador": "b"}}
    t = teto_anotadores(a, b)
    assert t["iou"]["valor"] == pytest.approx(1 / 3) and t["anotadores"] == ["a", "b"]
    assert teto_anotadores(a, {}) is None


def test_bootstrap_reprodutivel():
    pq = {f"q{i}": {"iou": i / 10, "precisao": 0.5, "revocacao": None} for i in range(8)}
    a, b = bootstrap(pq, 200, 42), bootstrap(pq, 200, 42)
    assert a == b and a["iou"]["valor"] == pytest.approx(0.35) and a["revocacao"]["valor"] is None
    assert a["iou"]["ic95"][0] < 0.35 < a["iou"]["ic95"][1]


@pytest.fixture
def cenario(projeto_tmp, tmp_path):
    """Execução de referência e do detector no teste (com um positivo perdido) e referências importadas."""
    projeto_com_divisao(projeto_tmp)
    proj = carregar_projeto(projeto_tmp)
    teste = sorted(q for q, im in indice_imagens(proj).items() if im.item == "proprio")
    cfg = copy.deepcopy(CFG)
    cfg["selecao"]["fixado_em"] = "2026-12-06"
    ex_det = execucao_sintetica(projeto_tmp, cfg=cfg, sem_caixa=(teste[0],))
    lote_sintetico(projeto_tmp, "teste-v1", {q: [(0.5, 0.5, 0.6, 0.6)] for q in teste})
    ex_ref = segmentar(proj, cfg, caixas_referencia(proj, "teste-v1"), segmentador=SegmentadorFalso())["execucao"]
    s = sortear(proj, cfg)
    importar_lote(proj, _zip(proj, tmp_path / "a.zip", s["avaliacao"]), "mascaras-avaliacao-v1", "avaliacao", "a")
    importar_lote(proj, _zip(proj, tmp_path / "d.zip", s["dupla"], incerto=False), "mascaras-dupla-v1", "dupla", "b")
    return proj, ex_ref, ex_det, teste, cfg


def test_consulta_numerada_com_duas_colunas(cenario):
    proj, ex_ref, ex_det, teste, _ = cenario
    met, caminho = avaliar(proj, ex_ref, ex_det)
    assert met["consulta"] == 1 and caminho.name == "metricas.json" and ex_det in str(caminho)
    det, ref = met["por_fonte"]["detector"], met["por_fonte"]["referencia"]
    assert det["perdidas"] == [teste[0]] and det["por_quadro"][teste[0]]["iou"] == 0.0
    assert ref["perdidas"] == [] and ref["n_quadros"] == det["n_quadros"] == len(teste)
    assert met["teto_anotadores"]["n_quadros"] == 5
    assert met["estabilidade_area"]["proprio"]["n_pares"] >= 1
    assert met["revisao"]["contagens"]["pendente"] == met["revisao"]["n"]
    assert avaliar(proj, ex_ref, ex_det)[0]["consulta"] == 2


def test_consulta_exige_fixado_em_e_mesma_configuracao(cenario, projeto_tmp):
    proj, ex_ref, ex_det, teste, cfg = cenario
    sem = copy.deepcopy(cfg)
    sem["selecao"]["fixado_em"] = None
    ex_sem = segmentar(proj, sem, caixas_referencia(proj, "teste-v1"), segmentador=SegmentadorFalso())["execucao"]
    with pytest.raises(ErroValidacao, match="fixado_em"):
        avaliar(proj, ex_sem)
    with pytest.raises(ErroValidacao, match="configurações diferentes"):
        avaliar(proj, ex_sem, ex_det)
    with pytest.raises(ErroValidacao, match="ajuste"):           # ainda sem referências de ajuste
        avaliar(proj, ex_sem, ajuste=True)


def test_ajuste_nao_numera_consulta(cenario, tmp_path):
    proj, _, _, _, cfg = cenario
    s = yaml.safe_load((proj.mascaras_ref / "sorteio.yaml").read_text("utf-8"))
    lote_sintetico(proj.raiz, "treino-v1", {q: [(0.5, 0.5, 0.6, 0.6)] for q in s["ajuste"]})
    sem = copy.deepcopy(cfg)
    sem["selecao"]["fixado_em"] = None                            # o ajuste vem antes de fixar
    ex = segmentar(proj, sem, caixas_referencia(proj, "treino-v1"), segmentador=SegmentadorFalso())["execucao"]
    importar_lote(proj, _zip(proj, tmp_path / "j.zip", s["ajuste"]), "mascaras-ajuste-v1", "ajuste", "a")
    met, caminho = avaliar(proj, ex, ajuste=True)
    assert met["consulta"] is None and met["funcao"] == "ajuste" and caminho.name.startswith("ajuste_")
    assert met["teto_anotadores"] is None and not list((proj.avaliacoes_sam / ex).glob("consulta-*"))


def test_consulta_sem_referencias(projeto_tmp):
    """Versão sem referências (decisão de 2026-12-06): a consulta sai sem IoU, com o aviso."""
    from plumas.relatorio import gerar_p2

    projeto_com_divisao(projeto_tmp)
    proj = carregar_projeto(projeto_tmp)
    cfg = copy.deepcopy(CFG)
    cfg["selecao"]["fixado_em"] = "2026-12-06"
    ex_det = execucao_sintetica(projeto_tmp, cfg=cfg)
    met, caminho = avaliar(proj, exec_det=ex_det)
    assert met["consulta"] == 1 and met["por_fonte"] == {} and met["teto_anotadores"] is None
    assert any("sem máscaras de referência" in a for a in met["avisos"]) and caminho.exists()
    rel, _ = gerar_p2(proj)
    texto = rel.read_text("utf-8")
    assert "Não medidas" in texto and "Revisão das máscaras" in texto
    with pytest.raises(ErroValidacao, match="ao menos uma"):
        avaliar(proj)

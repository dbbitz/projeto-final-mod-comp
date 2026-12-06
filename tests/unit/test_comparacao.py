"""Concordância entre propagação e segmentação quadro a quadro (spec 004, T009; FR-006)."""

import json

import numpy as np
import pytest
import yaml

from plumas.config import carregar_projeto
from plumas.erros import ErroValidacao
from plumas.segmentacao.execucao import caixas_referencia, carregar_execucao, mascara_proposta, segmentar
from plumas.segmentacao.propagacao import fonte_partida, propagar, quadros_da_sequencia
from plumas.segmentacao.revisao import aplicar_revisao
from plumas.temporal.comparacao import comparar
from tests.conftest import CONFIG_SAM, RAIZ_REPO, lote_sintetico, projeto_com_divisao
from tests.fakes import PropagadorFalso, SegmentadorFalso

CFG_T = yaml.safe_load((RAIZ_REPO / "configs" / "temporal.yaml").read_text("utf-8"))


def _aceitar_todas(proj, ex):
    p = proj.masks / ex / "revisao.yaml"
    d = yaml.safe_load(p.read_text("utf-8"))
    for v in d["propostas"].values():
        v["status"] = "aceita"
    p.write_text(yaml.safe_dump(d, sort_keys=False), encoding="utf-8")
    aplicar_revisao(proj, ex, "integrante-a")


def test_comparacao_entre_metodos(projeto_tmp):
    projeto_com_divisao(projeto_tmp)
    proj = carregar_projeto(projeto_tmp)
    q = [x["id"] for x in quadros_da_sequencia(proj, "proprio")]
    lote_sintetico(projeto_tmp, "teste-v1", {q[0]: [(0.4, 0.5, 0.4, 0.6)]})
    prop = propagar(proj, CFG_T, fonte_partida(proj, "teste-v1", q[0]), PropagadorFalso())["execucao"]
    cfg_s = yaml.safe_load(CONFIG_SAM.read_text("utf-8"))
    ref = segmentar(proj, cfg_s, caixas_referencia(proj, "teste-v1"), segmentador=SegmentadorFalso())["execucao"]
    for ex in (prop, ref):
        _aceitar_todas(proj, ex)
    dados, caminho = comparar(proj, prop, ref)
    assert list(dados["quadros"]) == [q[0]] and caminho.name == "comparacao.json"
    m = dados["quadros"][q[0]]
    _, pp = carregar_execucao(proj, prop)
    _, pr = carregar_execucao(proj, ref)
    a = mascara_proposta(proj, prop, pp["propostas"][0])
    b = mascara_proposta(proj, ref, pr["propostas"][0])
    assert m["iou"] == pytest.approx((a & b).sum() / (a | b).sum(), abs=1e-6)
    assert m["area_propagada"] == a.sum() and m["area_quadro_a_quadro"] == b.sum()
    assert 0 < m["iou"] < 1 and 0 <= m["fracao_fora"] <= 1
    assert "nenhum dos dois é referência" in json.loads(caminho.read_text("utf-8"))["interpretacao"]


def test_recusa_sem_quadro_em_comum(projeto_tmp):
    projeto_com_divisao(projeto_tmp)
    proj = carregar_projeto(projeto_tmp)
    q = [x["id"] for x in quadros_da_sequencia(proj, "proprio")]
    lote_sintetico(projeto_tmp, "teste-v1", {q[0]: [(0.4, 0.5, 0.4, 0.6)]})
    prop = propagar(proj, CFG_T, fonte_partida(proj, "teste-v1", q[0]), PropagadorFalso())["execucao"]
    with pytest.raises(ErroValidacao, match="nenhum quadro"):
        comparar(proj, prop, prop)   # nada aceito ainda

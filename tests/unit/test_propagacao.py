"""Propagação em vídeo com propagador falso (spec 004, T005–T006; FR-001–FR-004)."""

import csv
import json

import pytest
import yaml

from plumas.config import carregar_projeto
from plumas.detector.comum import indice_imagens
from plumas.erros import ErroValidacao
from plumas.segmentacao.atributos import extrair
from plumas.segmentacao.execucao import carregar_execucao
from plumas.segmentacao.propagacao import fonte_partida, propagar, quadros_da_sequencia
from plumas.segmentacao.revisao import aplicar_revisao
from tests.conftest import RAIZ_REPO, lote_sintetico, projeto_com_divisao
from tests.fakes import PropagadorFalso

CFG = yaml.safe_load((RAIZ_REPO / "configs" / "temporal.yaml").read_text("utf-8"))


@pytest.fixture
def cenario(projeto_tmp):
    projeto_com_divisao(projeto_tmp)
    proj = carregar_projeto(projeto_tmp)
    quadros = [q["id"] for q in quadros_da_sequencia(proj, "proprio")]
    lote_sintetico(projeto_tmp, "teste-v1", {quadros[0]: [(0.3, 0.5, 0.2, 0.4)], quadros[1]: None})
    return proj, quadros


def test_propaga_uma_proposta_por_quadro(cenario):
    proj, quadros = cenario
    partida = fonte_partida(proj, "teste-v1", quadros[0])
    r = propagar(proj, CFG, partida, PropagadorFalso(vazios=(2,)))
    assert r["execucao"].startswith("prop-proprio-") and not r["reutilizada"]
    reg, prop = carregar_execucao(proj, r["execucao"])
    assert reg["fonte"]["tipo"] == "propagacao" and reg["quadros"] == quadros
    ps = {p["quadro"]: p for p in prop["propostas"]}
    assert len(ps) + len(prop["lacunas"]) == len(quadros)
    assert prop["lacunas"] == [{"quadro": quadros[2], "motivo": "objeto_perdido"}]
    assert ps[quadros[0]]["distancia_partida"] == 0 and ps[quadros[3]]["distancia_partida"] == 3
    assert ps[quadros[0]]["caixa_xyxy_px"] == partida["caixa_xyxy_px"]
    assert ps[quadros[1]]["caixa_xyxy_px"][0] > ps[quadros[0]]["caixa_xyxy_px"][0]    # andou para a direita
    rev = yaml.safe_load((proj.masks / r["execucao"] / "revisao.yaml").read_text("utf-8"))
    assert {v["status"] for v in rev["propostas"].values()} == {"pendente"}
    # mesma partida e configuração: mesmo id, reaproveitado
    assert propagar(proj, CFG, partida, PropagadorFalso(vazios=(2,)))["reutilizada"]


def test_atributos_so_de_aceitas_e_lacuna_com_motivo(cenario):
    proj, quadros = cenario
    ex = propagar(proj, CFG, fonte_partida(proj, "teste-v1", quadros[0]), PropagadorFalso(vazios=(2,)))["execucao"]
    p = proj.masks / ex / "revisao.yaml"
    d = yaml.safe_load(p.read_text("utf-8"))
    d["propostas"][f"{quadros[0]}-c0"]["status"] = "aceita"
    d["propostas"][f"{quadros[1]}-c0"].update(status="rejeitada", motivo="nao_e_pluma")
    p.write_text(yaml.safe_dump(d, sort_keys=False), encoding="utf-8")
    aplicar_revisao(proj, ex, "integrante-a")
    r = extrair(proj, ex)
    linhas = list(csv.DictReader(open(r["pasta"] / "atributos.csv")))
    assert [ln["quadro"] for ln in linhas] == [quadros[0]]
    lac = {ln["quadro"]: ln["motivo"] for ln in csv.DictReader(open(r["pasta"] / "lacunas.csv"))}
    assert lac[quadros[1]] == "rejeitada" and lac[quadros[2]] == "objeto_perdido"          # T005
    assert set(lac) | {quadros[0]} == set(quadros)


def test_partida_no_meio_propaga_nos_dois_sentidos(cenario, projeto_tmp):
    proj, quadros = cenario
    lote_sintetico(projeto_tmp, "meio", {quadros[2]: [(0.5, 0.5, 0.2, 0.4)]})
    fake = PropagadorFalso()
    ex = propagar(proj, CFG, fonte_partida(proj, "meio", quadros[2]), fake)["execucao"]
    _, prop = carregar_execucao(proj, ex)
    dist = {p["quadro"]: p["distancia_partida"] for p in prop["propostas"]}
    assert fake.iniciados == 2 and dist[quadros[0]] == 2 and dist[quadros[2]] == 0


def test_recusa_quadro_sem_caixa(cenario):
    proj, quadros = cenario
    with pytest.raises(ErroValidacao, match="caixa revisada"):
        fonte_partida(proj, "teste-v1", quadros[1])

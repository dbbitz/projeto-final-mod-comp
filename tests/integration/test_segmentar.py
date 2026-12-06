"""Segmentação de ponta a ponta com o modelo falso (T013; FR-002, FR-007a, FR-008)."""

import copy
import json
from pathlib import Path

import pytest
import yaml

from plumas import schemas
from plumas.config import carregar_projeto
from plumas.detector.comum import indice_imagens
from plumas.quadros import carregar_manifesto, gravar_manifesto
from plumas.segmentacao.execucao import caixas_detector, caixas_referencia, segmentar
from tests.conftest import lote_sintetico, previsoes_sinteticas, projeto_com_divisao
from tests.fakes import SegmentadorFalso

CFG = yaml.safe_load((Path(__file__).parents[2] / "configs/segmentacao.yaml").read_text("utf-8"))


@pytest.fixture
def projeto_sam(projeto_tmp):
    projeto_com_divisao(projeto_tmp)
    return projeto_tmp


def test_detector_uma_proposta_por_caixa_e_lacunas(projeto_sam):
    proj = carregar_projeto(projeto_sam)
    # um quadro redundante continua sendo segmentado (FR-007a)
    m = carregar_manifesto(proj, "proprio", 2.0)
    m["quadros"][1]["selecionado_para_anotacao"] = False
    gravar_manifesto(proj, m)
    redundante = m["quadros"][1]["id"]
    sem = m["quadros"][2]["id"]
    por_orig = previsoes_sinteticas(projeto_sam, sem_caixa=(sem,))
    n_quadros = sum(len(v) for v in por_orig.values())

    r = segmentar(proj, CFG, caixas_detector(proj, "projeto-s42-0000abcd"), segmentador=SegmentadorFalso())
    assert not r["reutilizada"] and r["execucao"].startswith("projeto-s42-0000abcd-")
    pasta = projeto_sam / "data/masks" / r["execucao"]
    prop = json.loads((pasta / "propostas.json").read_text())
    assert schemas.erros("propostas", prop) == []
    assert schemas.erros("execucao_sam", json.loads((pasta / "execucao.json").read_text())) == []
    assert len(prop["propostas"]) == n_quadros - 1               # só a caixa acima do limiar
    assert prop["lacunas"] == [{"quadro": sem, "motivo": "sem_deteccao"}]
    assert any(p["quadro"] == redundante for p in prop["propostas"])
    p0 = prop["propostas"][0]
    assert p0["escolhida"] == 1 and p0["maior_escore"] == 0 and p0["id"].endswith("-c0")
    assert (pasta / p0["mascara"]["arquivo"]).exists()
    assert (projeto_sam / "data/derived/sam" / r["execucao"] / "intermediarias" / f"{p0['id']}_h2.png").exists()
    rev = yaml.safe_load((pasta / "revisao.yaml").read_text())
    assert {v["status"] for v in rev["propostas"].values()} == {"pendente"}

    # mesma combinação: reaproveita sem tocar nos arquivos
    antes = (pasta / "propostas.json").stat().st_mtime_ns
    seg = SegmentadorFalso()
    r2 = segmentar(proj, CFG, caixas_detector(proj, "projeto-s42-0000abcd"), segmentador=seg)
    assert r2["reutilizada"] and r2["execucao"] == r["execucao"] and seg.chamadas == 0
    assert (pasta / "propostas.json").stat().st_mtime_ns == antes

    # configuração diferente: outra execução
    cfg2 = copy.deepcopy(CFG)
    cfg2["pos_processamento"]["ilha_frac"] = 0.05
    r3 = segmentar(proj, cfg2, caixas_detector(proj, "projeto-s42-0000abcd"), segmentador=SegmentadorFalso())
    assert r3["execucao"] != r["execucao"]


def test_mascaras_identicas_ao_repetir(projeto_sam, tmp_path):
    proj = carregar_projeto(projeto_sam)
    previsoes_sinteticas(projeto_sam)
    r = segmentar(proj, CFG, caixas_detector(proj, "projeto-s42-0000abcd"), segmentador=SegmentadorFalso())
    pasta = projeto_sam / "data/masks" / r["execucao"]
    shas = {p["id"]: p["mascara"]["sha256"] for p in json.loads((pasta / "propostas.json").read_text())["propostas"]}
    import shutil

    shutil.move(pasta, tmp_path / "antiga")
    r2 = segmentar(proj, CFG, caixas_detector(proj, "projeto-s42-0000abcd"), segmentador=SegmentadorFalso())
    shas2 = {p["id"]: p["mascara"]["sha256"] for p in json.loads((pasta / "propostas.json").read_text())["propostas"]}
    assert r2["execucao"] == r["execucao"] and shas == shas2


def test_caixas_de_referencia(projeto_sam):
    proj = carregar_projeto(projeto_sam)
    imagens = indice_imagens(proj)
    teste = sorted(q for q, im in imagens.items() if im.item == "proprio")
    lote_sintetico(projeto_sam, "teste-v1", {teste[0]: [(0.5, 0.5, 0.5, 0.5)], teste[1]: [], teste[2]: None})
    r = segmentar(proj, CFG, caixas_referencia(proj, "teste-v1"), segmentador=SegmentadorFalso())
    assert r["execucao"].startswith("ref-teste-v1-")
    prop = json.loads((projeto_sam / "data/masks" / r["execucao"] / "propostas.json").read_text())
    assert [p["quadro"] for p in prop["propostas"]] == [teste[0]]
    assert prop["propostas"][0]["tipo_visual"] == "cinza" and prop["propostas"][0]["subconjunto"] == "teste"
    assert prop["lacunas"] == [{"quadro": teste[1], "motivo": "sem_deteccao"}]   # não anotado fica de fora

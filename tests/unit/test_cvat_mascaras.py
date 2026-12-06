"""Ida e volta das máscaras pelo CVAT, formato Segmentation mask 1.1 (T018; FR-013)."""

import numpy as np
import pytest
import yaml

from plumas.config import carregar_projeto
from plumas.segmentacao.execucao import carregar_execucao, mascara_proposta
from plumas.segmentacao.revisao import (CORES_ROTULOS, carregar_revisao, escrever_zip_mascaras, exportar_cvat,
                                        importar_correcoes, ler_zip_mascaras)
from tests.conftest import execucao_sintetica


@pytest.fixture
def ex(projeto_tmp):
    return execucao_sintetica(projeto_tmp)


def test_exportar_e_ler_de_volta(projeto_tmp, ex):
    proj = carregar_projeto(projeto_tmp)
    zipp, n = exportar_cvat(proj, ex, "todas")
    _, prop = carregar_execucao(proj, ex)
    assert n == len(prop["propostas"])
    _, quadros = ler_zip_mascaras(zipp)
    p = prop["propostas"][0]
    inst = quadros[p["quadro"]]["instancias"]
    assert len(inst) == 1 and inst[0][0] == "pluma"
    assert (inst[0][1] == mascara_proposta(proj, ex, p)).all()


def test_importa_casa_e_recusa(projeto_tmp, ex, tmp_path):
    proj = carregar_projeto(projeto_tmp)
    _, prop = carregar_execucao(proj, ex)
    p0, p1 = prop["propostas"][0], prop["propostas"][1]
    original = mascara_proposta(proj, ex, p0).copy()
    corrigida = original.copy()
    corrigida[: corrigida.shape[0] // 2] = False                    # corta a metade de cima
    vazio = np.zeros_like(mascara_proposta(proj, ex, p1))
    longe = vazio.copy()
    longe[0, 0] = True                                               # não sobrepõe a proposta de p1
    escrever_zip_mascaras(tmp_path / "c.zip",
                          {p0["quadro"]: [("pluma", corrigida)], p1["quadro"]: [("pluma", longe)],
                           "quadro-inexistente_f000000": [("pluma", corrigida)]},
                          {"pluma": CORES_ROTULOS["pluma"]})
    r = importar_correcoes(proj, ex, tmp_path / "c.zip", "integrante-a")
    assert r["importadas"] == [p0["id"]]
    assert any("quadro-inexistente" in x for x in r["recusadas"])
    assert any(p1["quadro"] in x and "não sobrepõe" in x for x in r["recusadas"])
    rev = carregar_revisao(proj, ex)[p0["id"]]
    assert rev["status"] == "corrigida" and rev["correcao"]["arquivo"] == f"correcoes/{p0['id']}.png"
    assert (mascara_proposta(proj, ex, p0) == original).all()              # proposta intacta
    from plumas.segmentacao.execucao import ler_mascara

    assert (ler_mascara(projeto_tmp / "data/masks" / ex / rev["correcao"]["arquivo"]) == corrigida).all()
    yml = yaml.safe_load((projeto_tmp / "data/masks" / ex / "revisao.yaml").read_text())
    assert yml["propostas"][p0["id"]]["status"] == "corrigida"


def test_casamento_ambiguo(projeto_tmp, tmp_path):
    """Duas propostas idênticas no mesmo quadro: a correção não sabe a qual pertence."""
    import json

    from tests.conftest import previsoes_sinteticas, projeto_com_divisao

    projeto_com_divisao(projeto_tmp)
    por = previsoes_sinteticas(projeto_tmp)
    pasta = projeto_tmp / "data/predictions/projeto-s42-0000abcd"
    orig = next(iter(por))
    d = json.loads((pasta / f"{orig}.json").read_text())
    d["quadros"][0]["caixas"].append(dict(d["quadros"][0]["caixas"][0], escore=0.7))
    (pasta / f"{orig}.json").write_text(json.dumps(d))
    ex = execucao_sintetica(projeto_tmp)
    proj = carregar_projeto(projeto_tmp)
    _, prop = carregar_execucao(proj, ex)
    q = d["quadros"][0]["id"]
    m = mascara_proposta(proj, ex, next(p for p in prop["propostas"] if p["quadro"] == q))
    escrever_zip_mascaras(tmp_path / "a.zip", {q: [("pluma", m)]}, {"pluma": CORES_ROTULOS["pluma"]})
    r = importar_correcoes(proj, ex, tmp_path / "a.zip", "x")
    assert r["importadas"] == [] and "ambíguo" in r["recusadas"][0]

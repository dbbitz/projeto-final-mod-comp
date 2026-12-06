"""Sorteio e importação das máscaras de referência (T030; FR-019, FR-019a, FR-020)."""

import numpy as np
import pytest
import yaml
from PIL import Image

from plumas.config import carregar_projeto
from plumas.detector.comum import indice_imagens
from plumas.erros import ErroValidacao
from plumas.segmentacao.referencias import carregar_referencias, importar_lote, sortear
from plumas.segmentacao.revisao import CORES_ROTULOS, escrever_zip_mascaras
from tests.conftest import CONFIG_SAM, projeto_com_divisao

CFG = yaml.safe_load(CONFIG_SAM.read_text("utf-8"))


@pytest.fixture
def proj(projeto_tmp):
    projeto_com_divisao(projeto_tmp)
    return carregar_projeto(projeto_tmp)


def _forma(proj, q):
    with Image.open(indice_imagens(proj)[q].caminho) as im:
        return im.height, im.width


def _zip(proj, destino, quadros, incerto=True):
    itens = {}
    for q in quadros:
        h, w = _forma(proj, q)
        pl = np.zeros((h, w), bool)
        pl[: h // 2] = True
        inc = np.zeros((h, w), bool)
        inc[h // 2 - 2: h // 2 + 2] = True                  # franja sobre a borda da pluma
        itens[q] = [("pluma", pl)] + ([("incerto", inc)] if incerto else [])
    escrever_zip_mascaras(destino, itens, CORES_ROTULOS)
    return destino


def test_sorteio(proj):
    s = sortear(proj, CFG)
    assert len(s["ajuste"]) == 3 and s["avisos"]                    # só 3 quadros de treino/validação
    assert {q.split("_f")[0] for q in s["ajuste"]} == {"terc-1", "terc-2", "terc-3"}
    assert all(q.startswith("proprio_") for q in s["avaliacao"])
    assert len(s["dupla"]) == 5 and set(s["dupla"]) <= set(s["avaliacao"])
    with pytest.raises(ErroValidacao, match="já existe"):
        sortear(proj, CFG)


def test_mesma_semente_mesma_lista(projeto_tmp, tmp_path):
    projeto_com_divisao(projeto_tmp)
    a = sortear(carregar_projeto(projeto_tmp), CFG)
    (projeto_tmp / "data/annotations/mascaras/sorteio.yaml").unlink()
    b = sortear(carregar_projeto(projeto_tmp), CFG)
    assert (a["ajuste"], a["dupla"]) == (b["ajuste"], b["dupla"])


def test_importacao_com_incerto(proj, tmp_path):
    s = sortear(proj, CFG)
    importar_lote(proj, _zip(proj, tmp_path / "a.zip", s["avaliacao"]), "mascaras-avaliacao-v1", "avaliacao", "integrante-a")
    refs = carregar_referencias(proj, "avaliacao")
    q = s["avaliacao"][0]
    m = refs[q]["mascara"]
    h = m.shape[0]
    assert set(np.unique(m)) == {0, 1, 2}
    assert (m[h // 2 - 2: h // 2 + 2] == 2).all()                  # incerto prevalece sobre pluma
    assert refs[q]["anotador"] == "integrante-a" and refs[q]["fracao_incerta"] > 0
    with pytest.raises(ErroValidacao, match="já existe"):
        importar_lote(proj, tmp_path / "a.zip", "mascaras-avaliacao-v1", "avaliacao", "x")


def test_quadro_fora_da_funcao_e_recusado(proj, tmp_path):
    s = sortear(proj, CFG)
    with pytest.raises(ErroValidacao) as e:
        importar_lote(proj, _zip(proj, tmp_path / "b.zip", s["ajuste"][:1] + s["avaliacao"][:1]), "l1", "ajuste", "x")
    assert "FR-020" in str(e.value)
    fora_da_dupla = [q for q in s["avaliacao"] if q not in s["dupla"]][0]
    with pytest.raises(ErroValidacao, match="fora da lista"):
        importar_lote(proj, _zip(proj, tmp_path / "c.zip", [fora_da_dupla]), "l2", "dupla", "x")
    assert not (proj.mascaras_ref / "l1").exists()

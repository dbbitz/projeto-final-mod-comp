"""Divisão v2 com herança da v1 (T030; FR-023 da spec 002; FR-015 da spec 001)."""

import yaml

from plumas.__main__ import main
from plumas.config import carregar_projeto
from plumas.dfire import recortar
from tests.conftest import catalogar_sintetico, gerar_video, projeto_com_divisao
from tests.unit.test_dfire import zip_sintetico


def _r(raiz, *args):
    return main(["--raiz", str(raiz), *args])


def _sub(d):
    return {i: g["subconjunto"] for g in d["grupos"] for i in g["itens"]}


def _com_recorte(raiz):
    v1 = projeto_com_divisao(raiz)
    zip_sintetico(raiz / "dfire.zip", n=(8, 4, 3, 7))
    proj = carregar_projeto(raiz, sobrescritas={"dfire": {"n_total": 20, "n_fumaca": 12, "n_negativos": 8,
                                                          "caixas_readme": None}})
    recortar(proj, zip_path=raiz / "dfire.zip", teste={})
    assert _r(raiz, "deduplicar") == 0
    return v1


def test_herda_subconjuntos_e_sorteia_so_o_dfire(projeto_tmp):
    v1 = _com_recorte(projeto_tmp)
    assert _r(projeto_tmp, "dividir", "--herdar", "1") == 2  # v2 exige justificativa
    assert _r(projeto_tmp, "dividir", "--herdar", "1", "--justificativa", "recorte do D-Fire") == 0
    v2 = yaml.safe_load((projeto_tmp / "data/splits/divisao_v2.yaml").read_text("utf-8"))
    assert v2["herdada_de"] == 1
    s1, s2 = _sub(v1), _sub(v2)
    assert all(s2[i] == s for i, s in s1.items())  # grupos da v1 no mesmo subconjunto
    dfire = {i: s for i, s in s2.items() if i.startswith("dfire-")}
    assert len(dfire) == 20 and set(dfire.values()) == {"treino", "validacao"}
    n_val = sum(1 for g in v2["grupos"] if g["subconjunto"] == "validacao" and g["itens"][0].startswith("dfire-"))
    n_dfire = sum(1 for g in v2["grupos"] if g["itens"][0].startswith("dfire-"))
    assert round(n_dfire * 0.2) == n_val
    assert {i for i, s in s2.items() if s == "teste"} == {i for i, s in s1.items() if s == "teste"}


import pytest


@pytest.mark.parametrize("evento", ["evento-b", "evento-d"])
def test_item_novo_reservado_ao_teste_e_recusado(projeto_tmp, evento):
    """evento-b liga o vídeo próprio novo a um grupo de treino da v1; evento-d cria um grupo novo de
    teste. Nos dois casos o teste mudaria (ou o próprio iria para o treino): recusa."""
    _com_recorte(projeto_tmp)
    if evento == "evento-d":
        eventos = projeto_tmp / "data/metadata/eventos.yaml"
        dados = yaml.safe_load(eventos.read_text("utf-8"))
        dados["eventos"].append({"id": "evento-d", "descricao": "D", "certeza": "confirmado"})
        eventos.write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")
    gerar_video(projeto_tmp / "media" / "video2.mp4", segundos=2.0)
    catalogar_sintetico(projeto_tmp, "media/video2.mp4", "proprio-2", autoria="grupo", evento=evento,
                        sequencia="seq-proprio-2")
    assert _r(projeto_tmp, "extrair") == 0 and _r(projeto_tmp, "deduplicar") == 0
    assert _r(projeto_tmp, "dividir", "--herdar", "1", "--justificativa", "x") == 2
    assert not (projeto_tmp / "data/splits/divisao_v2.yaml").exists()


def test_montagem_dfire_e_conjunto_do_projeto_igual_na_v2(projeto_tmp):
    from plumas.detector.montagem import montar
    from tests.conftest import config_detector_teste, lote_sintetico

    v1 = _com_recorte(projeto_tmp)
    assert _r(projeto_tmp, "dividir", "--herdar", "1", "--justificativa", "recorte do D-Fire") == 0
    caminho = projeto_tmp / "data/splits/divisao_v2.yaml"
    v2 = yaml.safe_load(caminho.read_text("utf-8"))
    v2["estado"] = "final"  # atalho de teste (ver projeto_com_divisao)
    caminho.write_text(yaml.safe_dump(v2, allow_unicode=True, sort_keys=False), encoding="utf-8")
    tv = [f"{i}_f000000" for i, s in _sub(v1).items() if s != "teste"]
    lote_sintetico(projeto_tmp, "l1", {q: [(0.5, 0.5, 0.3, 0.3)] for q in tv})
    proj = carregar_projeto(projeto_tmp)
    cfg = config_detector_teste()
    cfg["minimo_quadros_revisados"] = 1
    m1 = montar(proj, cfg, 1, ["l1"], ["projeto"])
    m2 = montar(proj, cfg, 2, ["l1"], ["projeto"])
    assert m1["id"] == m2["id"] and m2["reutilizado"]  # FR-023: mesmos quadros e rótulos
    md = montar(proj, cfg, 2, [], ["dfire"])
    assert md["contagens"]["treino"]["quadros"] + md["contagens"]["validacao"]["quadros"] == 20
    assert md["contagens"]["validacao"]["quadros"] > 0
    neg = md["contagens"]["treino"]["negativos"] + md["contagens"]["validacao"]["negativos"]
    assert neg == 8  # só fogo e nada viram negativos (FR-025)

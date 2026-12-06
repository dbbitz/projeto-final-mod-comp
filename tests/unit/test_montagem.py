"""Montagem do conjunto YOLO (T012; US1, cenários 2 e 3; FR-006; SC-003)."""

import json

import pytest
import yaml

from plumas.config import carregar_projeto
from plumas.detector.comum import Imagem, indice_imagens
from plumas.detector.montagem import montar, verificar_vazamento
from plumas.erros import ErroValidacao
from tests.conftest import config_detector_teste, lote_sintetico, projeto_com_divisao

CAIXA = [(0.5, 0.5, 0.4, 0.4)]


def _treino_val(d):
    return {s: [i for g in d["grupos"] if g["subconjunto"] == s for i in g["itens"]]
            for s in ("treino", "validacao", "teste")}


def test_monta_exclui_nao_revisado_e_reproduz_id(projeto_tmp):
    d = projeto_com_divisao(projeto_tmp)
    tv = _treino_val(d)
    assert tv["teste"] == ["proprio"] and len(tv["treino"] + tv["validacao"]) == 3
    proj = carregar_projeto(projeto_tmp)
    ids = sorted(f"{i}_f000000" for i in tv["treino"] + tv["validacao"])
    # um quadro revisado com caixa, um negativo revisado, um não anotado
    lote_sintetico(projeto_tmp, "l1", {ids[0]: CAIXA, ids[1]: [], ids[2]: None})
    cfg = config_detector_teste()
    cfg["minimo_quadros_revisados"] = 1
    sub_de = {i: s for s in ("treino", "validacao") for i in tv[s]}
    # garante treino e validação não vazios entre os dois revisados
    if {sub_de[ids[0].removesuffix("_f000000")], sub_de[ids[1].removesuffix("_f000000")]} != {"treino", "validacao"}:
        lote_sintetico(projeto_tmp, "l1", {i: CAIXA for i in ids})
    m = montar(proj, cfg, 1, ["l1"], ["projeto"])
    pasta = proj.yolo / m["id"]
    assert (pasta / "dados.yaml").exists() and (pasta / "manifesto.json").exists()
    excl = {e["id"]: e["motivo"] for e in m["excluidos"]}
    if ids[2] in excl:
        assert excl[ids[2]] == "nao_revisado"
    # nenhum quadro do teste foi incluído
    assert not any(q.startswith("proprio_") for q in m["treino"] + m["validacao"])
    # rótulos YOLO coerentes
    for sub, pasta_sub in (("treino", "train"), ("validacao", "val")):
        for q in m[sub]:
            assert (pasta / "labels" / pasta_sub / f"{q}.txt").exists()
    # mesmo conteúdo → mesmo id (reutilizado); rótulo diferente → outro id
    assert montar(proj, cfg, 1, ["l1"], ["projeto"])["id"] == m["id"]
    lote_sintetico(projeto_tmp, "l2", {i: [(0.5, 0.5, 0.2, 0.2)] for i in ids})
    assert montar(proj, cfg, 1, ["l2"], ["projeto"])["id"] != m["id"]


def test_recusas(projeto_tmp):
    d = projeto_com_divisao(projeto_tmp, finalizar=False)
    tv = _treino_val(d)
    ids = sorted(f"{i}_f000000" for i in tv["treino"] + tv["validacao"])
    lote_sintetico(projeto_tmp, "l1", {i: CAIXA for i in ids})
    proj = carregar_projeto(projeto_tmp)
    cfg = config_detector_teste()
    with pytest.raises(ErroValidacao, match="provisória"):
        montar(proj, cfg, 1, ["l1"], ["projeto"])
    caminho = projeto_tmp / "data/splits/divisao_v1.yaml"
    d["estado"] = "final"
    caminho.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
    cfg["minimo_quadros_revisados"] = 50
    with pytest.raises(ErroValidacao, match="mínimo"):
        montar(proj, cfg, 1, ["l1"], ["projeto"])
    # lote com erro (caixa fora da imagem) é recusado
    lote = json.loads((projeto_tmp / "data/annotations/l1/atributos.json").read_text())
    q = next(iter(lote["quadros"].values()))
    q["caixas"][0]["px"]["xbr"] = 10_000
    (projeto_tmp / "data/annotations/l1/atributos.json").write_text(json.dumps(lote))
    cfg["minimo_quadros_revisados"] = 1
    with pytest.raises(ErroValidacao, match="erros de validação"):
        montar(proj, cfg, 1, ["l1"], ["projeto"])


def test_vazamento_do_teste_e_quase_duplicata(projeto_tmp):
    d = projeto_com_divisao(projeto_tmp)
    proj = carregar_projeto(projeto_tmp)
    imagens = indice_imagens(proj)
    teste_q = next(i for i in imagens if i.startswith("proprio_"))
    treino_item = next(i for g in d["grupos"] if g["subconjunto"] != "teste" for i in g["itens"])
    treino_q = f"{treino_item}_f000000"
    # forçar um quadro do teste entre os incluídos
    r = verificar_vazamento([{"id": teste_q, "item": "proprio"}], d, imagens, 6)
    assert r["quadros_do_teste"] == [teste_q]
    # quase-duplicata: o quadro de treino com o mesmo pHash de um quadro do teste
    im = imagens[treino_q]
    imagens[treino_q] = Imagem(im.id, im.item, im.caminho, im.sha256, imagens[teste_q].phash, im.origem)
    r = verificar_vazamento([{"id": treino_q, "item": treino_item}], d, imagens, 6)
    assert r["quase_duplicatas_do_teste"] and teste_q in r["quase_duplicatas_do_teste"][0]

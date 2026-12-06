"""União de grupos e distância de Hamming (T029; FR-009, FR-011)."""

from pathlib import Path

from plumas.divisao import UniaoBusca, agrupar, atribuir, verificar
from plumas.duplicatas import ItemHash, hamming, pares_quase_identicos


def test_hamming():
    assert hamming("0000000000000000", "0000000000000000") == 0
    assert hamming("0000000000000000", "000000000000003f") == 6
    assert hamming("ffffffffffffffff", "0000000000000000") == 64


def test_pares_respeitam_limiar():
    itens = [ItemHash("a", "A", "s1", "0000000000000000", Path("a")),
             ItemHash("b", "B", "s2", "000000000000003f", Path("b")),   # d=6 de a
             ItemHash("c", "C", "s3", "000000000000007f", Path("c"))]   # d=7 de a, d=1 de b
    pares = {(p["a"], p["b"]): p["d"] for p in pares_quase_identicos(itens, 6)}
    assert pares == {("a", "b"): 6, ("b", "c"): 1}


def test_uniao_encadeada_evento_e_quase_duplicata():
    itens = {"A": {"evento": "ev1", "sequencia": "sA", "reservado_teste": False},
             "B": {"evento": "ev1", "sequencia": "sB", "reservado_teste": False},
             "C": {"evento": "ev2", "sequencia": "sC", "reservado_teste": False},
             "D": {"evento": "ev3", "sequencia": "sD", "reservado_teste": False}}
    quadro_item = {"b_f0": "B", "c_f0": "C"}
    grupos = agrupar(itens, quadro_item, [{"a": "b_f0", "b": "c_f0", "d": 3}])
    assert [g["itens"] for g in grupos] == [["A", "B", "C"], ["D"]]
    lig = grupos[0]["ligacoes"]
    assert any(l.startswith("evento: ev1") for l in lig)
    assert any("quase_duplicata: b_f0 × c_f0 (d=3)" in l for l in lig)


def test_uniao_busca_basica():
    uf = UniaoBusca()
    uf.unir("x", "y", "m")
    uf.adicionar("z")
    assert uf.achar("x") == uf.achar("y") != uf.achar("z")


def test_atribuicao_deterministica_e_verificacao_vazia():
    itens = {k: {"evento": k, "sequencia": k, "reservado_teste": k == "T"} for k in "ABCDET"}
    g1 = atribuir(agrupar(itens, {}, []), itens, 42, (0.8, 0.2))
    g2 = atribuir(agrupar(itens, {}, []), itens, 42, (0.8, 0.2))
    assert g1 == g2
    subs = {g["itens"][0]: g["subconjunto"] for g in g1}
    assert subs["T"] == "teste"
    assert sorted(subs.values()).count("validacao") == 1  # 5 grupos × 0,2
    v = verificar(g1, {}, [], itens)
    assert v == {"grupos_cruzados": [], "pares_quase_identicos_cruzados": []}


def test_verificacao_aponta_par_cruzado_forcado():
    itens = {"A": {"evento": "a", "sequencia": "a"}, "B": {"evento": "b", "sequencia": "b"}}
    grupos = [{"id": "g-A", "itens": ["A"], "ligacoes": [], "subconjunto": "treino"},
              {"id": "g-B", "itens": ["B"], "ligacoes": [], "subconjunto": "teste"}]
    v = verificar(grupos, {"a_f0": "A", "b_f0": "B"}, [{"a": "a_f0", "b": "b_f0", "d": 2}], itens)
    assert len(v["pares_quase_identicos_cruzados"]) == 1
    assert "a_f0" in v["pares_quase_identicos_cruzados"][0]

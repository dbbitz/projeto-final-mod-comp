"""Série temporal e deslocamento aparente (spec 004, T015 e T018; SC-001, SC-003–SC-005)."""

import csv
import json
import re

import numpy as np
import pytest
import yaml

from plumas.config import carregar_projeto
from plumas.erros import ErroValidacao
from plumas.segmentacao.atributos import extrair
from plumas.segmentacao.propagacao import fonte_partida, propagar, quadros_da_sequencia
from plumas.segmentacao.revisao import aplicar_revisao
from plumas.temporal.associacao import trechos
from plumas.temporal.serie import delta_orientacao, direcao_tela, montar_serie
from tests.conftest import RAIZ_REPO, lote_sintetico, projeto_com_divisao
from tests.fakes import PropagadorFalso

CFG = yaml.safe_load((RAIZ_REPO / "configs" / "temporal.yaml").read_text("utf-8"))


class PropagadorSalto(PropagadorFalso):
    """Retângulo que anda 2 px por quadro; no quadro ``salto`` pula para longe (quebra)."""

    def __init__(self, salto=None, **kw):
        super().__init__(**kw)
        self.salto = salto

    def quadro(self, i, rgb, caminho):
        m, e = super().quadro(i, rgb, caminho)
        if self.salto is not None and i >= self.salto and m.any():
            h, w = m.shape
            x1, y1, x2, y2 = self.caixa
            m = np.zeros_like(m)
            m[y1:y2, max(0, w - (x2 - x1) - 1):w - 1] = True
        return m, e


def _executar(projeto_tmp, propagador, rejeitar=(), pendentes=()):
    projeto_com_divisao(projeto_tmp)
    proj = carregar_projeto(projeto_tmp)
    q = [x["id"] for x in quadros_da_sequencia(proj, "proprio")]
    lote_sintetico(projeto_tmp, "teste-v1", {q[0]: [(0.25, 0.5, 0.2, 0.4)]})
    ex = propagar(proj, CFG, fonte_partida(proj, "teste-v1", q[0]), propagador)["execucao"]
    p = proj.masks / ex / "revisao.yaml"
    d = yaml.safe_load(p.read_text("utf-8"))
    for pid, v in d["propostas"].items():
        k = q.index(pid[:-3])
        if k in rejeitar:
            v.update(status="rejeitada", motivo="nao_e_pluma")
        elif k not in pendentes:
            v["status"] = "aceita"
    p.write_text(yaml.safe_dump(d, sort_keys=False), encoding="utf-8")
    aplicar_revisao(proj, ex, "integrante-a")
    extrair(proj, ex)
    return proj, ex, q


def _ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_deslocamento_conhecido(projeto_tmp):
    proj, ex, q = _executar(projeto_tmp, PropagadorFalso(passo=2))
    r = montar_serie(proj, ex, CFG)
    serie = _ler(r["pasta"] / "serie.csv")
    assert [ln["quadro"] for ln in serie] == q and all(ln["lacuna"] == "" for ln in serie)
    inst = {x["id"]: x["t_s"] for x in quadros_da_sequencia(proj, "proprio")}
    for d in _ler(r["pasta"] / "deslocamentos.csv"):
        assert float(d["dx_px_aparente"]) == pytest.approx(2.0, abs=0.5)        # SC-003
        assert float(d["dy_px_aparente"]) == pytest.approx(0.0, abs=0.5)
        dt = inst[d["quadro_b"]] - inst[d["quadro_a"]]
        assert float(d["dt_s"]) == pytest.approx(dt)
        assert float(d["modulo_px_s_aparente"]) == pytest.approx(float(d["modulo_px_aparente"]) / dt)
        assert float(d["direcao_graus_tela"]) == pytest.approx(0.0, abs=15)
    assert r["resumo"]["cobertura_temporal"] == 1.0 and r["resumo"]["n_trechos"] == 1
    assert r["resumo"]["n_deslocamentos"] == len(q) - 1


def test_convencoes_de_angulo():
    assert direcao_tela(1, 0) == 0 and direcao_tela(0, -1) == 90 and direcao_tela(-1, 0) == 180
    assert direcao_tela(0, 1) == -90
    assert delta_orientacao(89, -89) == pytest.approx(2) and delta_orientacao(-89, 89) == pytest.approx(-2)
    assert delta_orientacao(10, 30) == pytest.approx(20)


def test_lacunas_sem_preenchimento(projeto_tmp):
    proj, ex, q = _executar(projeto_tmp, PropagadorFalso(vazios=(2,)), rejeitar=(1,))
    r = montar_serie(proj, ex, CFG)
    serie = {ln["quadro"]: ln for ln in _ler(r["pasta"] / "serie.csv")}
    assert len(serie) == len(q)                                                   # SC-001
    assert serie[q[1]]["lacuna"] == "rejeitada" and serie[q[2]]["lacuna"] == "objeto_perdido"
    assert serie[q[1]]["area_px2_aparente"] == "" and serie[q[1]]["pluma"] == ""
    pares = {(d["quadro_a"], d["quadro_b"]) for d in _ler(r["pasta"] / "deslocamentos.csv")}
    assert not any(a in (q[1], q[2]) or b in (q[1], q[2]) for a, b in pares)     # SC-004
    lac = r["resumo"]["lacunas"]
    assert lac[0]["inicio"] == q[1] and lac[0]["fim"] == q[2] and lac[0]["n_quadros"] == 2
    assert lac[0]["motivos"] == ["objeto_perdido", "rejeitada"] and lac[0]["duracao_s"] > 0
    assert r["resumo"]["cobertura_temporal"] == pytest.approx((len(q) - 2) / len(q))
    assert serie[q[0]]["pluma"] != serie[q[3]]["pluma"]                          # novo trecho após lacuna


def test_quebra_inicia_novo_trecho(projeto_tmp):
    proj, ex, q = _executar(projeto_tmp, PropagadorSalto(salto=2))
    r = montar_serie(proj, ex, CFG)
    assoc = {(a["quadro_a"], a["quadro_b"]): a["resultado"] for a in _ler(r["pasta"] / "associacoes.csv")}
    assert assoc[(q[1], q[2])] == "quebra" and assoc[(q[0], q[1])] == "associada"
    pares = {(d["quadro_a"], d["quadro_b"]) for d in _ler(r["pasta"] / "deslocamentos.csv")}
    assert (q[1], q[2]) not in pares
    serie = {ln["quadro"]: ln["pluma"] for ln in _ler(r["pasta"] / "serie.csv")}
    assert serie[q[0]] == serie[q[1]] == "p1" and serie[q[2]] == "p2"


def test_pendentes_recusados_ou_lacuna(projeto_tmp):
    proj, ex, q = _executar(projeto_tmp, PropagadorFalso(), pendentes=(1,))
    with pytest.raises(ErroValidacao, match="pendentes"):
        montar_serie(proj, ex, CFG)
    r = montar_serie(proj, ex, CFG, permitir_pendentes=True)
    serie = {ln["quadro"]: ln["lacuna"] for ln in _ler(r["pasta"] / "serie.csv")}
    assert serie[q[1]] == "pendente"


def test_trechos():
    ordem = ["a", "b", "c", "d", "e"]
    pares = [{"quadro_a": "a", "quadro_b": "b", "resultado": "associada"},
             {"quadro_a": "b", "quadro_b": "c", "resultado": "lacuna"},
             {"quadro_a": "c", "quadro_b": "d", "resultado": "lacuna"},
             {"quadro_a": "d", "quadro_b": "e", "resultado": "quebra"}]
    assert trechos(ordem, pares, {"a", "b", "d", "e"}) == {"a": "p1", "b": "p1", "d": "p2", "e": "p3"}


def test_sem_unidades_fisicas(projeto_tmp):                                        # T018, SC-005
    proj, ex, _ = _executar(projeto_tmp, PropagadorFalso())
    r = montar_serie(proj, ex, CFG)
    proibido = re.compile(r"m/s|\bmetros?\b| m\b|\(u, ?v\)|\bvento\b", re.I)
    dic = json.loads((r["pasta"] / "dicionario.json").read_text("utf-8"))
    for nome in ("serie.csv", "deslocamentos.csv", "associacoes.csv"):
        cab = (r["pasta"] / nome).read_text("utf-8").splitlines()[0]
        assert not proibido.search(cab)
        for col, desc in dic[nome].items():
            assert not proibido.search(desc), (col, desc)
            if col.endswith("_aparente"):
                assert re.search(r"px|fração|graus|adimensional", desc), col
    for txt in r["resumo"]["limitacoes"]:
        assert "m/s" not in txt.replace("não são distâncias", "")
    assert any("aparente" in t for t in r["resumo"]["limitacoes"])

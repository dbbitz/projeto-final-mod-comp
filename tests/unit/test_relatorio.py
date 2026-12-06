"""Relatório da P1 (T022; FR-027, SC-009): média, amplitude e conclusão inconclusiva."""

import json

import pytest

from plumas.config import carregar_projeto
from plumas.erros import ErroValidacao
from plumas.relatorio import comparar, gerar, resumo


def _avaliacao(raiz, conf, semente, map50, taxa_fp=0.1, consultas=1):
    versao = f"{conf}-s{semente}-0000000{semente % 10}"
    d = raiz / "experiments/modelos" / versao
    d.mkdir(parents=True)
    (d / "registro.json").write_text(json.dumps({"versao": versao, "estado": "concluido",
                                                 "configuracao": conf, "semente": semente}))
    for n in range(1, consultas + 1):
        c = raiz / "experiments/avaliacoes" / versao / f"consulta-{n}"
        c.mkdir(parents=True)
        geral = {k: {"valor": map50 + (n - 1) * 0.5, "ic95": [0.0, 1.0]}
                 for k in ("precisao", "revocacao", "f1", "map50", "map50_95")}
        (c / "metricas.json").write_text(json.dumps({
            "geral": geral, "negativos": {"geral": {"taxa_fp": taxa_fp}, "por_tipo": {"nuvem": {"taxa_fp": taxa_fp, "n": 25}},
                                         "por_origem": {"publico": {"taxa_fp": taxa_fp, "n": 50}}},
            "estratos": {"iluminacao": {"noite": {"revocacao": 0.5, "n": 3, "descritivo": True}}},
            "avisos": ["um único vídeo"]}))
    return versao


def test_media_amplitude_e_comparacao(projeto_tmp):
    for s, v in ((42, 0.40), (43, 0.50), (44, 0.45)):
        _avaliacao(projeto_tmp, "projeto", s, v)
    for s, v in ((42, 0.48), (43, 0.52), (44, 0.50)):
        _avaliacao(projeto_tmp, "dfire_ajuste", s, v)
    proj = carregar_projeto(projeto_tmp)
    caminho, dados = gerar(proj)
    m = dados["configuracoes"]["projeto"]["map50"]
    assert m["media"] == pytest.approx(0.45) and m["amplitude"] == pytest.approx(0.10)
    c = dados["comparacao"]["map50"]
    assert c["diferenca"] == pytest.approx(0.05) and c["conclusao"] == "inconclusiva"
    texto = caminho.read_text(encoding="utf-8")
    assert "HPWREN" in texto and "D-Fire" in texto and "um único vídeo" in texto
    assert "inconclusiva" in texto


def test_diferenca_maior_que_amplitude_e_conclusiva():
    res = {"projeto": {"metricas": {k: {"media": 0.3, "amplitude": 0.02, "min": 0.29, "max": 0.31}
                                    for k in ("precisao", "revocacao", "f1", "map50", "map50_95", "taxa_fp_negativos")}},
           "dfire_ajuste": {"metricas": {k: {"media": 0.6, "amplitude": 0.03, "min": 0.58, "max": 0.61}
                                         for k in ("precisao", "revocacao", "f1", "map50", "map50_95", "taxa_fp_negativos")}}}
    assert comparar(res)["map50"]["conclusao"] == "dfire_ajuste maior"


def test_usa_a_primeira_consulta_por_padrao(projeto_tmp):
    v = _avaliacao(projeto_tmp, "projeto", 42, 0.40, consultas=2)
    proj = carregar_projeto(projeto_tmp)
    _, dados = gerar(proj)
    assert dados["configuracoes"]["projeto"]["map50"]["media"] == pytest.approx(0.40)
    _, dados = gerar(proj, {v: 2})
    assert dados["configuracoes"]["projeto"]["map50"]["media"] == pytest.approx(0.90)
    with pytest.raises(ErroValidacao):
        gerar(proj, {v: 7})


def test_sem_avaliacoes(projeto_tmp):
    with pytest.raises(ErroValidacao):
        gerar(carregar_projeto(projeto_tmp))
    assert resumo([]) == {}


def test_relatorio_p2(projeto_tmp):
    from plumas.relatorio import gerar_p2

    proj = carregar_projeto(projeto_tmp)
    with pytest.raises(ErroValidacao):
        gerar_p2(proj)
    met = {"consulta": 1, "data": "2026-12-10T10:00:00Z", "fixado_em": "2026-12-06", "funcao": "avaliacao",
           "por_fonte": {
               "referencia": {"execucao": "ref-teste-v1-00000000", "n_quadros": 14, "perdidas": [],
                              "iou": {"valor": 0.7, "ic95": [0.6, 0.8]}, "precisao": {"valor": 0.8, "ic95": None},
                              "revocacao": {"valor": 0.75, "ic95": None}, "por_quadro": {}},
               "detector": {"execucao": "projeto-s42-1-00000000", "n_quadros": 14, "perdidas": ["q1", "q2"],
                            "iou": {"valor": 0.55, "ic95": [0.4, 0.7]}, "precisao": {"valor": 0.8, "ic95": None},
                            "revocacao": {"valor": 0.6, "ic95": None}, "por_quadro": {}}},
           "teto_anotadores": {"n_quadros": 5, "anotadores": ["a", "b"], "iou": {"valor": 0.82, "min": 0.7, "max": 0.9}},
           "revisao": {"contagens": {"aceita": 10, "rejeitada": 2}, "proporcoes": {"aceita": 0.83, "rejeitada": 0.17}},
           "sem_referencia": {"aceita": {"n": 10, "componentes_media": 1.0, "fracao_fora_media": 0.01,
                                         "fracao_imagem_media": 0.2}},
           "estabilidade_area": {"proprio": {"n_pares": 13, "camera": "movel", "mediana": 0.1, "q1": 0.05, "q3": 0.2}},
           "avisos": ["teste com um único vídeo"]}
    d = projeto_tmp / "experiments/avaliacoes_sam/projeto-s42-1-00000000/consulta-1"
    d.mkdir(parents=True)
    (d / "metricas.json").write_text(json.dumps(met))
    caminho, _ = gerar_p2(proj)
    texto = caminho.read_text(encoding="utf-8")
    assert "0,700 (0,600–0,800)" in texto and "0,550" in texto and "0,820" in texto
    assert "detector (pipeline)" in texto and "um único vídeo" in texto and "consulta 1" in texto
    with pytest.raises(ErroValidacao):
        gerar_p2(proj, 9)

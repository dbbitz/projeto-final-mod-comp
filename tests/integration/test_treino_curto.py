"""Treino real curto (T013): registro completo, repetibilidade e nada aumentado gravado em disco."""

import json

import pytest

from tests.conftest import config_detector_teste, conjunto_sintetico
from plumas import schemas
from plumas.config import carregar_projeto
from plumas.detector.treino import treinar
from plumas.erros import ErroValidacao

pytestmark = pytest.mark.lento


def test_treino_curto_registra_e_repete(projeto_detector):
    proj = carregar_projeto(projeto_detector)
    pasta = conjunto_sintetico(projeto_detector)
    def imagens():
        return sorted(p.relative_to(projeto_detector) for ext in ("*.png", "*.jpg")
                      for p in projeto_detector.rglob(ext))

    imagens_antes = imagens()
    cfg = config_detector_teste()

    r1 = treinar(proj, cfg, "projeto", "c-0000abcd", 42)
    d = proj.modelos / r1["versao"]
    assert r1["estado"] == "concluido" and r1["epocas_concluidas"] == 2
    for nome in ("pesos.pt", "registro.json", "config.yaml", "metricas_validacao.csv"):
        assert (d / nome).exists(), nome
    reg = json.loads((d / "registro.json").read_text())
    assert schemas.erros("registro_treino", reg) == []
    efetiva = reg["config_efetiva"]
    assert efetiva["mosaic"] == 0.0 and efetiva["flipud"] == 0.0 and efetiva["fliplr"] == 0.5
    assert efetiva["seed"] == 42 and efetiva["epochs"] == 2 and efetiva["imgsz"] == 64
    assert reg["ambiente"]["gpu"] == "nenhuma"

    # nenhuma imagem nova (aumentada) gravada em disco (FR-022); plots desligados
    assert imagens() == imagens_antes

    # mesma configuração e semente → versão já existe
    with pytest.raises(ErroValidacao):
        treinar(proj, cfg, "projeto", "c-0000abcd", 42)

    # repetibilidade (SC-002): outro projeto, mesma semente → mesmas métricas de validação
    import shutil
    shutil.rmtree(d)
    shutil.rmtree(proj.treinos)
    r2 = treinar(proj, cfg, "projeto", "c-0000abcd", 42)
    assert r2["versao"] == r1["versao"]
    m1, m2 = r1["metricas_validacao_ultima_epoca"], r2["metricas_validacao_ultima_epoca"]
    for k in m1:
        assert abs(m1[k] - m2[k]) <= 0.01, (k, m1[k], m2[k])
    assert pasta.exists()


def test_ajuste_exige_partida_da_fase1(projeto_detector):
    proj = carregar_projeto(projeto_detector)
    conjunto_sintetico(projeto_detector)
    cfg = config_detector_teste()
    with pytest.raises(ErroValidacao, match="exige --partida"):
        treinar(proj, cfg, "dfire_ajuste", "c-0000abcd", 42)
    r = treinar(proj, cfg, "projeto", "c-0000abcd", 43)
    with pytest.raises(ErroValidacao, match="deve ser 'dfire_fase1'"):
        treinar(proj, cfg, "dfire_ajuste", "c-0000abcd", 42, partida=r["versao"])

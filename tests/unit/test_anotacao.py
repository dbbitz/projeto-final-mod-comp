"""Importação e validação de anotações do CVAT (T042; US4, cenários 1 e 2; SC-007)."""

import json
from pathlib import Path

import pytest

from plumas.anotacao import importar, validar
from plumas.config import carregar_projeto
from plumas.negativos import gravar_lista
from plumas.quadros import extrair
from tests.conftest import catalogar_sintetico

FIX = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.fixture
def proj(projeto_tmp):
    catalogar_sintetico(projeto_tmp, "media/video.mp4", "video-a")
    p = carregar_projeto(projeto_tmp)
    extrair(p, "video-a", 2)
    gravar_lista(p, {"itens": [{"id": "figlib-s1_1000", "sequencia": "s1",
                                "url": "https://exemplo.invalido/s1/1000_-02400.jpg",
                                "deslocamento_s": -2400, "revisao": "revisado_sem_fumaca",
                                "tipo_negativo": "nuvem", "proprio": False}]})
    return p


def test_aponta_exatamente_os_seis_erros(proj):
    importar(proj, FIX / "anotacao_com_erros.xml", "erros")
    erros = validar(proj, "erros")
    assert len(erros) == 6, erros
    texto = "\n".join(erros)
    for trecho in ("video-a_f000000", "video-a_f000005", "video-a_f000010", "video-a_f000015",
                   "figlib-s1_1000", "inexistente_f000099"):
        assert trecho in texto
    assert "video-a_f000020" not in texto


def test_importar_gera_yolo_e_atributos(proj):
    importar(proj, FIX / "anotacao_ok.xml", "ok")
    assert validar(proj, "ok") == []
    base = proj.annotations / "ok"
    assert (base / "cvat_export.xml").exists()
    linha = (base / "labels" / "video-a_f000000.txt").read_text().strip()
    assert linha == "0 0.250000 0.250000 0.500000 0.500000"
    attrs = json.loads((base / "atributos.json").read_text("utf-8"))
    q = attrs["quadros"]
    assert q["video-a_f000000"]["caixas"][0]["fundida"] == "sim"
    assert q["video-a_f000000"]["caixas"][0]["fonte"] == "pirotecnia"
    assert q["figlib-s1_1000"] == {**q["figlib-s1_1000"], "estado": "revisado", "caixas": []}
    assert q["video-a_f000005"]["estado"] == "nao_anotado"
    assert (base / "labels" / "figlib-s1_1000.txt").read_text() == ""
    assert not (base / "labels" / "video-a_f000005.txt").exists()  # não anotado ≠ negativo


def test_lote_com_erros_nao_gera_rotulos_e_falha_nao_deixa_resto(proj, monkeypatch):
    importar(proj, FIX / "anotacao_com_erros.xml", "erros2")
    assert (proj.annotations / "erros2" / "atributos.json").exists()  # guardado para inspeção
    assert not (proj.annotations / "erros2" / "labels").exists()      # sem rótulos YOLO
    import plumas.anotacao as an

    def falhar(*a, **k):
        raise OSError("disco cheio")
    monkeypatch.setattr(an.shutil, "copy2", falhar)
    with pytest.raises(OSError):
        importar(proj, FIX / "anotacao_ok.xml", "falho")
    assert not (proj.annotations / "falho").exists()
    assert not list(proj.annotations.glob(".*importando"))

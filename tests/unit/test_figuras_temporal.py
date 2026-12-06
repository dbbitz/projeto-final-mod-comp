"""Figuras e relatório da P3 (spec 004, T020 e T022; FR-012, FR-013, SC-008)."""

from PIL import Image

from plumas.relatorio import gerar_p3
from plumas.temporal.comparacao import comparar
from plumas.temporal.figuras import gerar_figuras, segmentos
from plumas.temporal.serie import montar_serie
from tests.fakes import PropagadorFalso
from tests.unit.test_serie_temporal import CFG, _executar


def test_segmentos_cortam_em_lacuna_e_quebra():
    serie = [{"quadro": "a", "pluma": "p1", "x": "1"}, {"quadro": "b", "pluma": "p1", "x": "2"},
             {"quadro": "c", "pluma": "", "x": ""}, {"quadro": "d", "pluma": "p2", "x": "4"},
             {"quadro": "e", "pluma": "p3", "x": "5"}]
    assert [[ln["quadro"] for ln in s] for s in segmentos(serie, "x")] == [["a", "b"], ["d"], ["e"]]


def test_figuras_e_relatorio(projeto_tmp):
    proj, ex, q = _executar(projeto_tmp, PropagadorFalso(vazios=(2,)))
    montar_serie(proj, ex, CFG)
    arquivos = gerar_figuras(proj, ex)
    assert [a.name for a in arquivos] == ["trajetoria.png", "series.png"]
    for a in arquivos:
        with Image.open(a) as im:
            assert im.size[0] > 500 and im.size[1] > 500
    comparar(proj, ex, ex)                     # a própria execução: IoU 1 (só para exercitar a seção)
    caminho, r = gerar_p3(proj)
    texto = caminho.read_text("utf-8")
    for trecho in ("Cobertura e lacunas", "objeto_perdido", "Δc", "Concordância", "IoU", "Limitações",
                   "aparentes", "sem horário UTC", "p3_figuras/", "não exatidão"):
        assert trecho in texto, trecho
    for lim in r["limitacoes"]:
        assert lim in texto
    assert "m/s" not in texto

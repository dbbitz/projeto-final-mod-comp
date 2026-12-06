"""Seleção de quadros por PTS e orientação (T023; FR-007, FR-008; research R5)."""

import json

from PIL import Image

from plumas.config import carregar_projeto
from plumas.quadros import extrair, selecionar_tempos
from tests.conftest import catalogar_sintetico, gerar_video


def test_selecao_taxa_constante():
    tempos = [i / 10 for i in range(30)]
    sel = selecionar_tempos(tempos, 2)
    assert [round(tempos[i], 3) for i in sel] == [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]


def test_selecao_taxa_variavel_usa_pts_e_nao_indice():
    tempos = [0.0, 0.1, 0.15, 0.9, 1.0, 1.6, 2.2]
    sel = selecionar_tempos(tempos, 2)
    assert [tempos[i] for i in sel] == [0.0, 0.9, 1.0, 1.6, 2.2]


def test_extracao_rotaciona_e_registra(projeto_tmp):
    catalogar_sintetico(projeto_tmp, "media/video.mp4", "video-a")
    proj = carregar_projeto(projeto_tmp)
    manifesto = extrair(proj, "video-a", 2)
    q = manifesto["quadros"]
    assert len(q) == 6
    assert [round(x["t_s"], 3) for x in q] == [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]
    with Image.open(projeto_tmp / "data/derived/frames/video-a/fps2-png" / q[0]["arquivo"].split("/")[-1]) as im:
        assert im.size == (32, 64)  # 64×32 rotacionado −90°
    ops = [t["operacao"] for t in q[0]["transformacoes"]]
    assert ops == ["decodificar", "rotacionar", "converter_formato"]
    assert q[0]["transformacoes"][1]["parametros"]["graus"] == -90
    assert len(q[0]["phash"]) == 16
    assert all(x["selecionado_para_anotacao"] for x in q)


def test_video_de_taxa_variavel_real(projeto_tmp):
    gerar_video(projeto_tmp / "media" / "vfr.mp4", pts_irregulares=[0.0, 0.1, 0.15, 0.9, 1.0, 1.6, 2.2])
    catalogar_sintetico(projeto_tmp, "media/vfr.mp4", "video-vfr")
    manifesto = extrair(carregar_projeto(projeto_tmp), "video-vfr", 2)
    assert [round(x["t_s"], 3) for x in manifesto["quadros"]] == [0.0, 0.9, 1.0, 1.6, 2.2]
    assert [x["indice"] for x in manifesto["quadros"]] == [0, 3, 4, 5, 6]


def test_imagem_gera_um_quadro_orientado(projeto_tmp):
    catalogar_sintetico(projeto_tmp, "media/foto.jpg", "foto-a")
    manifesto = extrair(carregar_projeto(projeto_tmp), "foto-a", 2)
    (q,) = manifesto["quadros"]
    assert q["id"] == "foto-a_f000000"
    assert q["t_s"] == 0.0
    with Image.open(projeto_tmp / "data/derived/frames/foto-a/fps2-png/foto-a_f000000.png") as im:
        assert im.size == (40, 80)
    resumo = json.loads((projeto_tmp / "data/metadata/quadros/foto-a_fps2.json").read_text("utf-8"))
    assert resumo["quadros"][0]["sha256"] == q["sha256"]

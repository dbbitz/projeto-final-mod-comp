"""Figuras de inspeção e observações (T025; FR-013–FR-015)."""

from PIL import Image

from plumas.detector.figuras import desenhar, folha, registrar_nota
from tests.conftest import imagem_com_pluma


def _linha(tipo, classe, caixa, escore=""):
    x1, y1, x2, y2 = caixa
    return {"tipo": tipo, "classe": classe, "x1_px": x1, "y1_px": y1, "x2_px": x2, "y2_px": y2, "escore": escore}


def test_desenha_referencia_e_previsao_com_cores_distintas(tmp_path):
    img = imagem_com_pluma(tmp_path / "q.png", None, 1, tamanho=128)
    im = desenhar(img, [_linha("ref", "VP", (10, 20, 60, 90)), _linha("prev", "VP", (70, 20, 120, 90), "0.83")],
                  "q VP=1 FP=0 FN=0")
    assert im.size == (128, 128)
    cores = {im.getpixel((10, 50)), im.getpixel((70, 50))}
    assert (40, 200, 80) in cores and (255, 140, 0) in cores  # verde (referência) e laranja (previsão)


def test_folha_agrupa_por_secao_e_aceita_vazia(tmp_path):
    a = Image.new("RGB", (100, 80), (200, 0, 0))
    folha([("nuvem / publico", a), ("ceu_claro / publico", a), ("nuvem / publico", a)], tmp_path / "f.png", "t")
    assert Image.open(tmp_path / "f.png").height > 2 * 240
    folha([], tmp_path / "vazia.png", "nenhum")
    assert (tmp_path / "vazia.png").exists()


def test_nota_acrescenta_sem_apagar(tmp_path):
    pasta = tmp_path / "versao" / "consulta-1"
    pasta.mkdir(parents=True)
    registrar_nota(pasta, "primeira")
    registrar_nota(pasta, "segunda")
    texto = (pasta / "observacoes.md").read_text()
    assert "primeira" in texto and "segunda" in texto and texto.count("## ") == 2

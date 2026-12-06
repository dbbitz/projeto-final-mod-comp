"""Fixtures compartilhadas: projeto temporário e mídias sintéticas (T012).

Nada aqui lê ou escreve em ``media/`` ou ``data/`` do repositório real.
"""

import shutil
from pathlib import Path

import av
import numpy as np
import pytest
import yaml
from PIL import Image

RAIZ_REPO = Path(__file__).resolve().parents[1]


def gerar_video(caminho: Path, segundos: float = 3.0, fps: int = 10, largura: int = 64,
                altura: int = 32, rotacao: int = 0, pts_irregulares: list[float] | None = None) -> Path:
    """Gera um vídeo H.264 sintético. Cada quadro tem um padrão distinto (índice codificado).

    ``pts_irregulares``: lista de instantes (s) para simular taxa variável.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    c = av.open(str(caminho), "w")
    s = c.add_stream("libx264", rate=fps)
    s.width, s.height, s.pix_fmt = largura, altura, "yuv420p"
    s.codec_context.options = {"crf": "18", "g": "1", "bf": "0"}
    from fractions import Fraction
    s.codec_context.time_base = Fraction(1, 1000)
    if rotacao:
        s.set_display_rotation(rotacao)
    tempos = pts_irregulares or [i / fps for i in range(int(round(segundos * fps)))]
    rng = np.random.default_rng(0)
    for i, t in enumerate(tempos):
        arr = rng.integers(0, 255, (altura, largura, 3), dtype=np.uint8)
        arr[: altura // 2, : largura // 2] = (i * 37) % 255
        f = av.VideoFrame.from_ndarray(arr, format="rgb24")
        f.pts = int(round(t * 1000))
        f.time_base = Fraction(1, 1000)
        for p in s.encode(f):
            c.mux(p)
    for p in s.encode():
        c.mux(p)
    c.close()
    return caminho


def gerar_jpeg_exif(caminho: Path, largura: int = 80, altura: int = 40, orientacao: int = 6) -> Path:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    arr = np.zeros((altura, largura, 3), np.uint8)
    arr[:, : largura // 2] = 200
    im = Image.fromarray(arr)
    exif = Image.Exif()
    exif[0x0110] = "Camera Teste"
    exif[0x0112] = orientacao
    ifd = exif.get_ifd(0x8769)
    ifd[0x9003] = "2025:02:02 14:15:14"
    ifd[0x9011] = "-03:00"
    im.save(caminho, "JPEG", exif=exif, quality=95)
    return caminho


@pytest.fixture
def projeto_tmp(tmp_path):
    """Raiz de projeto temporária com a configuração do repositório e ``media/`` sintética."""
    (tmp_path / "configs").mkdir()
    shutil.copy(RAIZ_REPO / "configs" / "dados.yaml", tmp_path / "configs" / "dados.yaml")
    eventos = {"eventos": [
        {"id": "evento-a", "descricao": "evento sintético A", "certeza": "confirmado"},
        {"id": "evento-b", "descricao": "evento sintético B", "certeza": "suspeito"},
    ]}
    (tmp_path / "data" / "metadata").mkdir(parents=True)
    (tmp_path / "data" / "metadata" / "eventos.yaml").write_text(
        yaml.safe_dump(eventos, allow_unicode=True), encoding="utf-8")
    gerar_video(tmp_path / "media" / "video.mp4", rotacao=-90)
    gerar_jpeg_exif(tmp_path / "media" / "foto.jpg")
    return tmp_path


def ficha_valida(**alteracoes) -> dict:
    """Ficha completa e válida de um vídeo, para testes de esquema e usos."""
    f = {
        "id": "video-teste",
        "tipo": "video",
        "arquivo": "video-teste/video.mp4",
        "origem_em_media": "media/video.mp4",
        "sha256": "0" * 64,
        "autoria": "grupo",
        "fonte": "integrante do grupo",
        "licenca": "uso do grupo",
        "inicio_utc": {"valor": "2023-02-12T01:07:00Z", "metodo": "relato", "incerteza": "±60 s"},
        "fuso_original": "-03:00",
        "local": {"lat": -23.5, "lon": -46.5, "incerteza_m": 50, "descricao": "teste"},
        "azimute_graus": "desconhecido",
        "inclinacao_graus": "desconhecido",
        "camera": "desconhecido",
        "resolucao": {"largura": 32, "altura": 64},
        "taxa_quadros": 10.0,
        "duracao_s": 3.0,
        "rotacao_graus": -90,
        "condicoes": ["noite"],
        "camera_estavel": False,
        "pluma_cortada": False,
        "posicao_fonte": "desconhecido",
        "evento": "evento-a",
        "sequencia": "seq-1",
        "observacoes": "",
    }
    f.update(alteracoes)
    return f


def catalogar_sintetico(raiz: Path, origem: str, id_: str, **alteracoes) -> dict:
    """Cataloga um arquivo de ``media/`` do projeto temporário e ajusta a ficha (evento válido etc.)."""
    from plumas.catalogo import gravar_ficha
    from plumas.config import carregar_projeto
    from plumas.catalogo import catalogar

    proj = carregar_projeto(raiz)
    ficha, caminho = catalogar(proj, origem, id_)
    ficha.update({"evento": "evento-a", **alteracoes})
    gravar_ficha(caminho, ficha)
    return ficha

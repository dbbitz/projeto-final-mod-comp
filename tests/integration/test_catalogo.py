"""Catalogar e validar originais (T014; US1, cenários 1 e 3)."""

import os

import yaml

from plumas.__main__ import main
from plumas.integridade import sha256_arquivo


def _rodar(raiz, *args):
    return main(["--raiz", str(raiz), *args])


def test_catalogar_copia_sem_alterar_origem(projeto_tmp):
    origem = projeto_tmp / "media" / "video.mp4"
    h0, m0 = sha256_arquivo(origem), os.stat(origem).st_mtime_ns
    assert _rodar(projeto_tmp, "catalogar", "media/video.mp4", "--id", "video-a") == 0
    copia = projeto_tmp / "data" / "raw" / "video-a" / "video.mp4"
    assert sha256_arquivo(copia) == h0
    assert sha256_arquivo(origem) == h0 and os.stat(origem).st_mtime_ns == m0
    ficha = yaml.safe_load((projeto_tmp / "data/metadata/originais/video-a.yaml").read_text("utf-8"))
    assert ficha["sha256"] == h0
    assert ficha["tipo"] == "video"
    assert ficha["rotacao_graus"] == -90
    assert ficha["resolucao"] == {"largura": 32, "altura": 64}  # já orientada
    assert ficha["inicio_utc"] == "desconhecido"
    assert ficha["autoria"] == "desconhecida"


def test_catalogar_imagem_le_exif(projeto_tmp):
    assert _rodar(projeto_tmp, "catalogar", "media/foto.jpg", "--id", "foto-a") == 0
    ficha = yaml.safe_load((projeto_tmp / "data/metadata/originais/foto-a.yaml").read_text("utf-8"))
    assert ficha["tipo"] == "imagem"
    assert ficha["rotacao_graus"] == -90  # EXIF Orientation 6
    assert ficha["resolucao"] == {"largura": 40, "altura": 80}
    assert ficha["camera"] == "Camera Teste"
    assert "2025:02:02 14:15:14" in ficha["observacoes"]
    assert ficha["inicio_utc"] == "desconhecido"  # sugestões nunca viram valor automaticamente


def test_id_repetido_e_hash_repetido_sao_recusados(projeto_tmp):
    assert _rodar(projeto_tmp, "catalogar", "media/video.mp4", "--id", "video-a") == 0
    assert _rodar(projeto_tmp, "catalogar", "media/foto.jpg", "--id", "video-a") == 2
    assert _rodar(projeto_tmp, "catalogar", "media/video.mp4", "--id", "video-b") == 2


def test_validar_detecta_copia_alterada(projeto_tmp, capsys):
    assert _rodar(projeto_tmp, "catalogar", "media/video.mp4", "--id", "video-a") == 0
    caminho_ficha = projeto_tmp / "data/metadata/originais/video-a.yaml"
    ficha = yaml.safe_load(caminho_ficha.read_text("utf-8"))
    ficha["evento"] = "evento-a"
    caminho_ficha.write_text(yaml.safe_dump(ficha, allow_unicode=True), encoding="utf-8")
    assert _rodar(projeto_tmp, "validar") == 0
    copia = projeto_tmp / "data" / "raw" / "video-a" / "video.mp4"
    dados = bytearray(copia.read_bytes())
    dados[-1] ^= 0xFF
    copia.write_bytes(bytes(dados))
    capsys.readouterr()
    assert _rodar(projeto_tmp, "validar") == 3
    assert "video-a" in capsys.readouterr().err


def test_validar_ficha_com_evento_inexistente(projeto_tmp):
    assert _rodar(projeto_tmp, "catalogar", "media/video.mp4", "--id", "video-a") == 0
    assert _rodar(projeto_tmp, "validar") == 2  # evento "desconhecido" não está em eventos.yaml


def test_copia_que_falha_nao_bloqueia_o_id(projeto_tmp, monkeypatch):
    import plumas.catalogo as cat

    def falhar(*a, **k):
        raise OSError("disco cheio")
    import pytest
    from plumas.config import carregar_projeto

    monkeypatch.setattr(cat.shutil, "copy2", falhar)
    with pytest.raises(OSError):
        cat.catalogar(carregar_projeto(projeto_tmp), "media/video.mp4", "video-a")
    monkeypatch.undo()
    assert not list((projeto_tmp / "data/raw").glob(".*copiando"))
    assert not (projeto_tmp / "data/raw/video-a").exists()
    assert _rodar(projeto_tmp, "catalogar", "media/video.mp4", "--id", "video-a") == 0

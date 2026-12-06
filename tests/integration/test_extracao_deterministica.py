"""Extração reprodutível e instante UTC (T024; US2, cenários 1–3; SC-002, SC-003)."""

import json

from plumas.__main__ import main
from tests.conftest import catalogar_sintetico

DIR = "data/derived/frames/video-a/fps2-png"


def _ler(raiz):
    return (raiz / DIR / "manifesto.json").read_text("utf-8")


def test_duas_extracoes_identicas(projeto_tmp):
    catalogar_sintetico(projeto_tmp, "media/video.mp4", "video-a")
    assert main(["--raiz", str(projeto_tmp), "extrair", "--id", "video-a"]) == 0
    m1 = _ler(projeto_tmp)
    bytes1 = {p.name: p.read_bytes() for p in (projeto_tmp / DIR).glob("*.png")}
    assert main(["--raiz", str(projeto_tmp), "extrair", "--id", "video-a"]) == 0
    assert _ler(projeto_tmp) == m1
    assert {p.name: p.read_bytes() for p in (projeto_tmp / DIR).glob("*.png")} == bytes1


def test_utc_desconhecido(projeto_tmp):
    catalogar_sintetico(projeto_tmp, "media/video.mp4", "video-a")
    assert main(["--raiz", str(projeto_tmp), "extrair"]) == 0
    m = json.loads(_ler(projeto_tmp))
    assert all(q["instante_utc"] == "desconhecido" for q in m["quadros"])
    assert m["quadros"][1]["t_s"] > 0


def test_utc_estimado_herda_incerteza(projeto_tmp):
    catalogar_sintetico(projeto_tmp, "media/video.mp4", "video-a",
                        inicio_utc={"valor": "2023-02-12T01:07:00Z", "metodo": "relato",
                                    "incerteza": "±60 s"})
    assert main(["--raiz", str(projeto_tmp), "extrair"]) == 0
    q = json.loads(_ler(projeto_tmp))["quadros"][1]
    assert q["instante_utc"] == {"valor": "2023-02-12T01:07:00.500Z", "incerteza": "±60 s"}


def test_original_alterado_interrompe(projeto_tmp):
    catalogar_sintetico(projeto_tmp, "media/video.mp4", "video-a")
    copia = projeto_tmp / "data/raw/video-a/video.mp4"
    dados = bytearray(copia.read_bytes())
    dados[-1] ^= 0xFF
    copia.write_bytes(bytes(dados))
    assert main(["--raiz", str(projeto_tmp), "extrair"]) == 3

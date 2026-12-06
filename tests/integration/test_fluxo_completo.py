"""Fluxo completo sobre dados sintéticos (T053; SC-001, FR-022)."""

import json

import yaml

from plumas.__main__ import main
from plumas.integridade import sha256_arquivo
from tests.conftest import catalogar_sintetico


def test_fluxo_preserva_originais_e_registra_execucoes(projeto_tmp):
    r = lambda *a: main(["--raiz", str(projeto_tmp), *a])  # noqa: E731
    origens = {p.name: sha256_arquivo(p) for p in (projeto_tmp / "media").iterdir()}
    catalogar_sintetico(projeto_tmp, "media/video.mp4", "proprio", autoria="grupo")
    catalogar_sintetico(projeto_tmp, "media/foto.jpg", "terceiro", autoria="terceiros",
                        evento="evento-b")
    copias = {p: sha256_arquivo(p) for p in (projeto_tmp / "data/raw").rglob("*") if p.is_file()}

    assert r("validar") == 0
    assert r("extrair") == 0
    assert r("deduplicar", "--folha-contatos") == 0
    assert r("dividir") == 0

    assert {p.name: sha256_arquivo(p) for p in (projeto_tmp / "media").iterdir()} == origens
    assert {p: sha256_arquivo(p) for p in copias} == copias

    runs = sorted((projeto_tmp / "experiments/runs").glob("*.json"))
    comandos = [json.loads(p.read_text("utf-8"))["comando"] for p in runs]
    for c in ("validar", "extrair", "deduplicar", "dividir"):
        assert c in comandos
    extr = next(json.loads(p.read_text("utf-8")) for p in runs if p.name.endswith("_extrair.json"))
    assert extr["status"] == "ok" and extr["entradas"] and extr["saidas"]
    assert extr["versoes"]["bibliotecas"]["av"]

    d = yaml.safe_load((projeto_tmp / "data/splits/divisao_v1.yaml").read_text("utf-8"))
    assert d["verificacao"] == {"grupos_cruzados": [], "pares_quase_identicos_cruzados": []}

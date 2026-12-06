"""Download pelo CDS com cliente falso e ausência de credenciais (spec 005, T011; FR-003, SC-006)."""

import re
import shutil

import pytest

from plumas.erros import ErroValidacao
from plumas.era5 import download
from plumas.era5.pedido import gravar_pedido, montar_pedido
from tests.era5_sintetico import gerar
from tests.unit.test_era5_pedido import proj  # noqa: F401

AREA = (-23.0, -47.0, -24.25, -45.75)
CHAVE = "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
PADRAO_CREDENCIAL = re.compile(r"key\s*:|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|token", re.I)


class ClienteFalso:
    def __init__(self, origem):
        self.origem, self.chamadas = origem, []

    def retrieve(self, dataset, request, target):
        self.chamadas.append((dataset, request))
        shutil.copyfile(self.origem, target)


def test_sem_credenciais_recusa(proj, monkeypatch, tmp_path):
    p, cfg = proj
    monkeypatch.delenv("CDSAPI_URL", raising=False)
    monkeypatch.delenv("CDSAPI_KEY", raising=False)
    monkeypatch.setenv("CDSAPI_RC", str(tmp_path / "nao-existe"))
    chamado = []
    monkeypatch.setattr(download, "_cliente_cds", lambda: chamado.append(1))
    with pytest.raises(ErroValidacao, match="ERA5_CDS.md"):
        download.baixar(p, cfg, montar_pedido(p, "fogos-arena", cfg))
    assert not chamado and not list(p.raw_era5.glob("*.registro.json"))


def test_credenciais_por_arquivo_ou_ambiente(monkeypatch, tmp_path):
    monkeypatch.delenv("CDSAPI_URL", raising=False)
    monkeypatch.delenv("CDSAPI_KEY", raising=False)
    rc = tmp_path / "rc"
    monkeypatch.setenv("CDSAPI_RC", str(rc))
    assert not download.credenciais_disponiveis()
    rc.write_text("url: x\n")
    assert download.credenciais_disponiveis()


def test_baixar_com_cliente_falso_sem_vazar_credenciais(proj, tmp_path, monkeypatch):
    p, cfg = proj
    monkeypatch.setenv("CDSAPI_KEY", CHAVE)
    ped = montar_pedido(p, "fogos-arena", cfg)
    gravar_pedido(p, ped)
    cli = ClienteFalso(gerar(tmp_path / "s.nc", area=AREA))
    reg, novo = download.baixar(p, cfg, ped, cliente=cli)
    assert novo and reg["obtido_por"] == "cds" and reg["servico"] == "cds.climate.copernicus.eu"
    assert cli.chamadas[0][0] == "reanalysis-era5-single-levels" and cli.chamadas[0][1] == ped["cds"]["request"]
    assert not list(p.raw_era5.glob(".*baixando"))
    assert download.baixar(p, cfg, ped, cliente=cli)[1] is False and len(cli.chamadas) == 1
    for f in list((p.raiz / "data").rglob("*.json")) + list((p.raiz / "data").rglob("*.yaml")):   # SC-006
        assert not PADRAO_CREDENCIAL.search(f.read_text("utf-8")), f


def test_erro_do_cds_vira_mensagem(proj):
    p, cfg = proj

    class Recusa:
        def retrieve(self, *a):
            raise RuntimeError("required licences not accepted")

    with pytest.raises(ErroValidacao, match="licences not accepted"):
        download.baixar(p, cfg, montar_pedido(p, "fogos-arena", cfg), cliente=Recusa())

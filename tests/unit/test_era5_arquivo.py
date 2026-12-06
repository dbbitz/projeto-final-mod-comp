"""Leitura, conferência e registro do arquivo ERA5 (spec 005, T009; FR-005, FR-006)."""

import json
from datetime import datetime, timezone

import numpy as np
import pytest

from plumas.erros import ErroValidacao, IntegridadeViolada
from plumas.era5.arquivo import arquivo_conferido, conferir, ler, registrar
from plumas.era5.pedido import montar_pedido
from tests.era5_sintetico import gerar, horas_entre, valor
from tests.unit.test_era5_pedido import proj  # noqa: F401  (fixture)

AREA = (-23.0, -47.0, -24.25, -45.75)


@pytest.mark.parametrize("opcoes", [{}, {"tempo": "time"}, {"lon360": True}, {"lat_decrescente": False},
                                    {"expver": ["0001"]}, {"zip_dividido": True}])
def test_leitura_variantes(tmp_path, opcoes):
    d = ler(gerar(tmp_path / "a.nc", area=AREA, **opcoes))
    assert set(d.variaveis) == {"u10", "v10", "u100", "v100", "t2m", "z"}
    assert np.all(np.diff(d.lats) > 0) and np.all(np.diff(d.lons) > 0) and d.lons.min() == -47.0
    i = d.tempos.index(datetime(2023, 2, 12, 1, tzinfo=timezone.utc))
    j, k = list(d.lats).index(-23.5), list(d.lons).index(-46.5)
    assert d.variaveis["u10"][i, j, k] == pytest.approx(valor("u10", d.tempos[i], -23.5, -46.5), abs=1e-4)


def test_conferencia(tmp_path, proj):
    p, cfg = proj
    ped = montar_pedido(p, "fogos-arena", cfg)
    assert conferir(ler(gerar(tmp_path / "ok.nc", area=AREA)), ped) == []
    assert "variáveis faltando: z" in conferir(ler(gerar(tmp_path / "v.nc", area=AREA, variaveis=("u10", "v10", "u100", "v100", "t2m"))), ped)
    poucas = horas_entre(datetime(2023, 2, 12, 0, tzinfo=timezone.utc), datetime(2023, 2, 12, 3, tzinfo=timezone.utc))
    assert any("horas da janela" in x for x in conferir(ler(gerar(tmp_path / "h.nc", area=AREA, horas=poucas)), ped))
    assert any("não cobre" in x for x in conferir(ler(gerar(tmp_path / "a.nc", area=(-23.25, -46.75, -24.0, -46.0))), ped))
    assert any("expver" in x for x in conferir(ler(gerar(tmp_path / "e.nc", area=AREA, expver=["0001", "0005"])), ped))


def test_registro_imutavel_e_divergencia(tmp_path, proj):
    p, cfg = proj
    ped = montar_pedido(p, "fogos-arena", cfg)
    with pytest.raises(ErroValidacao, match="não confere"):
        registrar(p, cfg, ped, gerar(tmp_path / "ruim.nc", area=AREA, variaveis=("u10",)), "manual")
    assert not (p.raw_era5 / f"{ped['id']}.nc").exists()
    reg, novo = registrar(p, cfg, ped, gerar(tmp_path / "ok.nc", area=AREA), "manual")
    assert novo and reg["arquivo"] == f"data/raw/era5/{ped['id']}.nc" and reg["versionado"]
    assert reg["sha256"] == json.loads((p.raw_era5 / f"{ped['id']}.registro.json").read_text())["sha256"]
    assert registrar(p, cfg, ped, tmp_path / "ok.nc", "manual") == (reg, False)
    with pytest.raises(ErroValidacao, match="divergência"):
        registrar(p, cfg, ped, gerar(tmp_path / "outro.nc", area=AREA, tempo="time"), "manual")
    caminho, _ = arquivo_conferido(p, ped["id"])
    caminho.write_bytes(caminho.read_bytes() + b"x")
    with pytest.raises(IntegridadeViolada):
        arquivo_conferido(p, ped["id"])

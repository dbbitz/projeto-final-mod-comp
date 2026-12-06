"""Pedido ao ERA5 a partir da ficha (spec 005, T007; FR-001, FR-002, SC-002)."""

import shutil

import pytest
import yaml

from plumas.config import carregar_config_era5, carregar_projeto
from plumas.erros import ErroValidacao
from plumas.era5.pedido import area, gravar_pedido, montar_pedido
from tests.conftest import RAIZ_REPO


@pytest.fixture
def proj(tmp_path):
    (tmp_path / "configs").mkdir()
    for nome in ("dados.yaml", "era5.yaml"):
        shutil.copy(RAIZ_REPO / "configs" / nome, tmp_path / "configs" / nome)
    (tmp_path / "data/metadata/originais").mkdir(parents=True)
    for o in ("fogos-arena", "caio-fixo"):
        shutil.copy(RAIZ_REPO / f"data/metadata/originais/{o}.yaml", tmp_path / f"data/metadata/originais/{o}.yaml")
    p = carregar_projeto(tmp_path)
    return p, carregar_config_era5(p)


def test_pedido_fogos(proj):
    p, cfg = proj
    ped = montar_pedido(p, "fogos-arena", cfg)
    assert ped["area"] == [-23.0, -47.0, -24.25, -45.75]
    assert ped["janela"]["inicio"] == "2023-02-11T22:00:00Z" and ped["janela"]["fim"] == "2023-02-12T05:00:00Z"
    assert len(ped["janela"]["horas"]) == 8
    r = ped["cds"]["request"]
    assert r["day"] == ["11", "12"] and r["month"] == ["02"] and r["year"] == ["2023"]
    assert set(r["time"]) == {"22:00", "23:00", "00:00", "01:00", "02:00", "03:00", "04:00", "05:00"}
    assert r["area"] == ped["area"] and "100m_u_component_of_wind" in r["variable"]
    assert ped["incerteza_s"] == 60 and ped["ponto"]["lat"] == pytest.approx(-23.5457)


def test_pedido_deterministico(proj):
    p, cfg = proj
    a, b = montar_pedido(p, "fogos-arena", cfg), montar_pedido(p, "fogos-arena", cfg)
    assert a == b
    c1, novo1 = gravar_pedido(p, a)
    texto = c1.read_bytes()
    c2, novo2 = gravar_pedido(p, b)
    assert novo1 and not novo2 and c2.read_bytes() == texto


def test_recusa_sem_local_ou_horario(proj):
    p, cfg = proj
    with pytest.raises(ErroValidacao, match="local .* nem inicio_utc"):
        montar_pedido(p, "caio-fixo", cfg)
    f = p.originais / "fogos-arena.yaml"
    d = yaml.safe_load(f.read_text("utf-8"))
    d["inicio_utc"] = "desconhecido"
    f.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ErroValidacao, match="inicio_utc"):
        montar_pedido(p, "fogos-arena", cfg)


def test_area_arredonda_para_fora():
    assert area(-23.5457, -46.4726, 0.5, 0.25) == [-23.0, -47.0, -24.25, -45.75]
    assert area(-23.5, -46.5, 0.5, 0.25) == [-23.0, -47.0, -24.0, -46.0]

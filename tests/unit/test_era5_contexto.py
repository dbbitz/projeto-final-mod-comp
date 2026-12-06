"""Contexto meteorológico com campo sintético (spec 005, T015; SC-001, SC-002, SC-003)."""

import csv
import json
from datetime import datetime, timedelta, timezone

import pytest

from plumas.era5.arquivo import ler, registrar
from plumas.era5.contexto import bilinear, distancia_km, extrair_contexto, mais_proxima, pesos_tempo
from plumas.era5.direcoes import direcao_para
from plumas.era5.pedido import gravar_pedido, montar_pedido
from tests.era5_sintetico import gerar, valor
from tests.unit.test_era5_pedido import proj  # noqa: F401

AREA = (-23.0, -47.0, -24.25, -45.75)


@pytest.fixture
def contexto(proj, tmp_path):
    p, cfg = proj
    ped = montar_pedido(p, "fogos-arena", cfg)
    gravar_pedido(p, ped)
    registrar(p, cfg, ped, gerar(tmp_path / "s.nc", area=AREA), "manual")
    return p, cfg, ped, extrair_contexto(p, ped["id"], cfg)


def _linha(r, tipo, esp, temp):
    return next(ln for ln in r["linhas"] if (ln["tipo_instante"], ln["metodo_espacial"], ln["metodo_temporal"]) == (tipo, esp, temp))


def test_bilinear_e_linear_reproduzem_campo_linear(contexto):
    p, cfg, ped, r = contexto
    lat, lon = ped["ponto"]["lat"], ped["ponto"]["lon"]
    meio = datetime.fromisoformat(r["resumo"]["instante_meio_utc"].replace("Z", "+00:00"))
    ln = _linha(r, "video_meio", "bilinear", "linear")
    for var in ("u10", "v10", "u100", "v100"):
        assert ln[f"{var}_m_s"] == pytest.approx(valor(var, meio, lat, lon), abs=0.01)          # SC-001
    assert ln["t2m_k"] == pytest.approx(valor("t2m", meio, lat, lon), abs=0.01)
    assert ln["relevo_modelo_m"] == pytest.approx(valor("z", meio, lat, lon) / 9.80665, abs=0.01)
    assert ln["dif_altitude_m"] == pytest.approx(791.8 - ln["relevo_modelo_m"], abs=0.01)
    u, v = valor("u100", meio, lat, lon), valor("v100", meio, lat, lon)
    assert ln["dir_para100_graus"] == pytest.approx(direcao_para(u, v), abs=0.1)
    assert ln["dir_de100_graus"] == pytest.approx((direcao_para(u, v) + 180) % 360, abs=0.1)


def test_mais_proxima_e_distancia(contexto, tmp_path):
    p, cfg, ped, r = contexto
    ln = _linha(r, "video_meio", "mais_proxima", "mais_proxima")
    assert ln["celulas"] == "-23.50/-46.50"
    assert ln["distancia_km"] == pytest.approx(distancia_km(-23.5457, -46.4726, -23.5, -46.5), abs=1e-3)
    assert 5 < ln["distancia_km"] < 7
    hora = datetime(2023, 2, 12, 1, tzinfo=timezone.utc)
    assert ln["u10_m_s"] == pytest.approx(valor("u10", hora, -23.5, -46.5), abs=1e-4)


def test_tempo_e_direcao_pelas_componentes(tmp_path):
    d = ler(gerar(tmp_path / "s.nc", area=AREA))
    t = datetime(2023, 2, 12, 1, 15, tzinfo=timezone.utc)
    (i0, w0), (i1, w1) = pesos_tempo(d, t, "linear")
    assert d.tempos[i0].hour == 1 and w0 == pytest.approx(0.75) and w1 == pytest.approx(0.25)
    assert pesos_tempo(d, t, "mais_proxima") == [(i0, 1.0)]
    assert pesos_tempo(d, t + timedelta(minutes=30), "mais_proxima") == [(i1, 1.0)]
    nos, pesos = bilinear(d, -23.6, -46.4)
    assert sum(pesos) == pytest.approx(1) and len(nos) == 4


def test_direcao_cruzando_zero_e_interpolada_nas_componentes():
    # média de 350° e 10° pelas componentes = 0°, e não 180° (média ingênua dos ângulos)
    import math
    u = (math.sin(math.radians(350)) + math.sin(math.radians(10))) / 2
    v = (math.cos(math.radians(350)) + math.cos(math.radians(10))) / 2
    assert min(direcao_para(u, v), 360 - direcao_para(u, v)) == pytest.approx(0, abs=1e-6)


def test_saidas_deterministicas_e_com_limitacoes(contexto):
    p, cfg, ped, r = contexto
    pasta = r["pasta"]
    antes = {f.name: f.read_bytes() for f in r["arquivos"]}
    extrair_contexto(p, ped["id"], cfg)
    assert {f.name: f.read_bytes() for f in r["arquivos"]} == antes                       # SC-002
    linhas = list(csv.DictReader(open(pasta / "contexto.csv", encoding="utf-8")))
    assert len(linhas) == 8 * 2 + 3 * 2 * 2
    res = json.loads((pasta / "resumo.json").read_text("utf-8"))
    texto = " ".join(res["limitacoes"])
    for termo in ("escala de grade", "10 m e 100 m", "relevo", "±60 s", "não causalidade"):
        assert termo in texto, termo                                                       # SC-003
    dic = json.loads((pasta / "dicionario.json").read_text("utf-8"))
    assert "para leste" in dic["convencoes"] and "px" not in json.dumps(dic)
    assert res["variacao_na_incerteza_do_horario"]["vel100_m_s"] is not None

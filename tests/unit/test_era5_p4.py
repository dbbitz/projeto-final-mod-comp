"""P4 com casos sintéticos e estado "não testável" (spec 005, T017; SC-004, SC-005)."""

import json
import shutil

import pytest
import yaml

from plumas.config import carregar_config_era5, carregar_projeto
from plumas.erros import ErroValidacao
from plumas.era5.p4 import avaliar_p4, comparar, direcao_lateral
from tests.conftest import RAIZ_REPO

P4 = {"nivel_vento": "100m", "limiar_graus": 45, "dx_minimo_px": 1, "calmaria_m_s": 0.5, "fixado_em": "2026-12-06"}


def _it(dx, k=0):
    return {"quadro_a": f"q{k}", "quadro_b": f"q{k + 1}", "instante_utc": "2023-02-12T01:07:00Z", "dx_px_aparente": dx}


@pytest.mark.parametrize("dx,u,v,esperado,dif", [
    (2.0, 5.0, 0.0, "compativel", 0.0),         # câmera para o norte, pluma para a direita, vento para leste
    (2.0, -5.0, 0.0, "incompativel", 180.0),    # vento para oeste
    (2.0, 0.0, 5.0, "incompativel", 90.0),      # vento para o norte
    (-2.0, -5.0, 0.0, "compativel", 0.0),       # pluma para a esquerda, vento para oeste
    (2.0, 4.0, 4.0, "compativel", 45.0),        # exatamente no limiar
    (0.5, 5.0, 0.0, "indeterminado", None),     # |Δx| abaixo do mínimo
    (2.0, 0.2, 0.2, "indeterminado", None),     # vento calmo
])
def test_casos_sinteticos(dx, u, v, esperado, dif):                                             # SC-005
    ints, resumo = comparar([_it(dx)], lambda t: (u, v), 0.0, P4)
    assert ints[0]["resultado"] == esperado
    if dif is not None:
        assert ints[0]["diferenca_graus"] == pytest.approx(dif, abs=1e-6)


def test_azimute_e_resumo():
    assert direcao_lateral(270, 3) == 0 and direcao_lateral(270, -3) == 180 and direcao_lateral(10, -1) == 280
    ints, r = comparar([_it(2, 0), _it(-2, 1), _it(0.1, 2)], lambda t: (0.0, 6.0), 270.0, P4)  # câmera para oeste
    assert [i["resultado"] for i in ints] == ["compativel", "incompativel", "indeterminado"]
    assert r == {"n_compativel": 1, "n_incompativel": 1, "n_indeterminado": 1, "fracao_compativel": 0.5,
                 "fracao_sinal_concordante": 0.5}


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


def test_nao_testavel_com_motivos(proj):                                                         # SC-004
    p, cfg = proj
    for original, termos in (("fogos-arena", ("azimute_graus", "camera_estavel", "sem série")),
                             ("caio-fixo", ("pluma_cortada", "inicio_utc", "local", "azimute_graus"))):
        caminho, d = avaliar_p4(p, original, cfg)
        assert d["estado"] == "nao_testavel" and "intervalos" not in d and "resumo" not in d
        texto = " ".join(d["motivos"])
        for t in termos:
            assert t in texto, (original, t)
        assert "associação" in d["interpretacao"] and "não prova causalidade" in d["interpretacao"]
        assert json.loads(caminho.read_text("utf-8"))["motivos"] == d["motivos"]


def test_exige_limiares_fixados(proj):
    p, cfg = proj
    cfg["p4"]["fixado_em"] = None
    with pytest.raises(ErroValidacao, match="fixados"):
        avaliar_p4(p, "fogos-arena", cfg)


def test_testavel_com_video_sintetico_elegivel(proj, tmp_path):
    """Ficha elegível inventada só no projeto temporário do teste, com série e ERA5 sintéticos."""
    from plumas.era5.arquivo import registrar
    from plumas.era5.pedido import gravar_pedido, montar_pedido
    from tests.era5_sintetico import gerar

    p, cfg = proj
    f = p.originais / "fogos-arena.yaml"
    d = yaml.safe_load(f.read_text("utf-8"))
    d.update(azimute_graus=0, camera_estavel=True, pluma_cortada=False)
    f.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
    pasta = p.temporal / "prop-sint"
    pasta.mkdir(parents=True)
    (pasta / "resumo.json").write_text(json.dumps({"original": "fogos-arena"}))
    (pasta / "serie.csv").write_text("quadro,instante_s\na,0.0\nb,0.5\nc,1.0\n")
    (pasta / "deslocamentos.csv").write_text("quadro_a,quadro_b,dx_px_aparente\na,b,3.0\nb,c,-3.0\n")
    ped = montar_pedido(p, "fogos-arena", cfg)
    gravar_pedido(p, ped)
    registrar(p, cfg, ped, gerar(tmp_path / "s.nc", area=(-23.0, -47.0, -24.25, -45.75)), "manual")
    _, r = avaliar_p4(p, "fogos-arena", cfg, execucao="prop-sint")
    assert r["estado"] == "testavel" and len(r["intervalos"]) == 2
    # campo sintético: vento a 100 m com u > 0 e v < 0 perto do ponto → para sudeste; direita = leste
    a, b = r["intervalos"]
    assert a["direcao_lateral_graus"] == 90 and b["direcao_lateral_graus"] == 270
    assert {a["resultado"], b["resultado"]} <= {"compativel", "incompativel"}
    assert r["resumo"]["n_compativel"] + r["resumo"]["n_incompativel"] == 2


def test_relatorio_p4_com_e_sem_contexto(proj, tmp_path):                                       # T020
    from plumas.era5.arquivo import registrar
    from plumas.era5.contexto import extrair_contexto
    from plumas.era5.pedido import gravar_pedido, montar_pedido
    from plumas.relatorio import gerar_p4
    from tests.era5_sintetico import gerar

    p, cfg = proj
    for o in ("fogos-arena", "caio-fixo"):
        avaliar_p4(p, o, cfg)
    ped = montar_pedido(p, "fogos-arena", cfg)
    gravar_pedido(p, ped)
    caminho, r = gerar_p4(p)
    texto = caminho.read_text("utf-8")
    assert not r["contexto"] and "Contexto pendente" in texto and "docs/ERA5_CDS.md" in texto
    assert texto.count("não testável") >= 2 and "azimute_graus = desconhecido" in texto
    registrar(p, cfg, ped, gerar(tmp_path / "s.nc", area=(-23.0, -47.0, -24.25, -45.75)), "manual")
    extrair_contexto(p, ped["id"], cfg)
    caminho, r = gerar_p4(p)
    texto = caminho.read_text("utf-8")
    assert r["contexto"] and "Contexto meteorológico no meio do vídeo" in texto and "Janela de horas" in texto
    assert texto.index("## Estado da P4") < texto.index("## Contexto meteorológico")
    for termo in ("Hersbach", "doi:10.24381/cds.adbb2d47", "CC-BY 4.0", "Copernicus", "escala de grade",
                  "associação", "não** responde"):
        assert termo in texto, termo

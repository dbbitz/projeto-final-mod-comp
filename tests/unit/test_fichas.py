"""Esquema da ficha e usos permitidos (T013; FR-004, FR-005)."""

import pytest

from plumas.fichas import erros_esquema, usos_permitidos
from tests.conftest import ficha_valida


def test_ficha_valida_passa():
    assert erros_esquema(ficha_valida()) == []


def test_campo_ausente_e_erro():
    f = ficha_valida()
    del f["azimute_graus"]
    assert any("azimute_graus" in e for e in erros_esquema(f))


def test_desconhecido_e_valido():
    f = ficha_valida(local="desconhecido", inicio_utc="desconhecido", camera_estavel="desconhecido")
    assert erros_esquema(f) == []


def test_estimado_sem_incerteza_e_invalido():
    f = ficha_valida(inicio_utc={"valor": "2023-02-12T01:07:00Z", "metodo": "relato"})
    assert erros_esquema(f)


def test_autoria_invalida():
    assert erros_esquema(ficha_valida(autoria="eu"))


def test_video_do_grupo_na_mao():
    usos, bloqueios = usos_permitidos(ficha_valida())
    assert usos == ["teste_positivo"]
    assert "camera_estavel" in " ".join(bloqueios["P3"])
    assert any("P3" in b for b in bloqueios["P4"])
    assert any("azimute_graus" in b for b in bloqueios["P4"])
    assert "treino_validacao" in bloqueios


def test_terceiros_vao_para_treino_validacao():
    usos, bloqueios = usos_permitidos(ficha_valida(autoria="terceiros"))
    assert "treino_validacao" in usos
    assert "teste_positivo" in bloqueios


def test_video_estavel_completo_libera_p3_e_p4():
    f = ficha_valida(camera_estavel=True, azimute_graus={"valor": 120, "metodo": "bússola",
                                                         "incerteza": "±10°"})
    usos, bloqueios = usos_permitidos(f)
    assert {"teste_positivo", "P3", "P4"} <= set(usos)


def test_pluma_cortada_bloqueia_p3():
    usos, bloqueios = usos_permitidos(ficha_valida(camera_estavel=True, pluma_cortada=True))
    assert "P3" not in usos
    assert "pluma_cortada" in " ".join(bloqueios["P3"])


def test_imagem_nao_tem_p3():
    f = ficha_valida(tipo="imagem", autoria="terceiros", taxa_quadros=None, duracao_s=None)
    usos, bloqueios = usos_permitidos(f)
    assert usos == ["treino_validacao"]
    assert "P3" in bloqueios and "teste_positivo" in bloqueios


@pytest.mark.parametrize("campo", ["camera_estavel", "pluma_cortada"])
def test_desconhecido_bloqueia_p3(campo):
    f = ficha_valida(**{"camera_estavel": True, campo: "desconhecido"})
    usos, _ = usos_permitidos(f)
    assert "P3" not in usos

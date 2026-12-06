"""Configuração do detector (T009; FR-002, FR-003, FR-017)."""

import copy
import subprocess
import sys

import pytest
import yaml

from plumas.config import validar_config_detector
from plumas.erros import ErroUso
from tests.conftest import RAIZ_REPO


@pytest.fixture
def cfg():
    return yaml.safe_load((RAIZ_REPO / "configs/detector.yaml").read_text(encoding="utf-8"))


def test_configuracao_do_repositorio_valida(cfg):
    validar_config_detector(cfg)


def test_projeto_e_ajuste_so_diferem_na_partida(cfg):
    c = copy.deepcopy(cfg)
    c["configuracoes"]["dfire_ajuste"]["epocas"] = 50
    with pytest.raises(ErroUso, match="epocas"):
        validar_config_detector(c)


def test_aumento_implausivel_exige_justificativa(cfg):
    c = copy.deepcopy(cfg)
    c["comum"]["aumento"]["mosaic"] = 1.0
    with pytest.raises(ErroUso, match="mosaic"):
        validar_config_detector(c)
    c["comum"]["justificativa_aumento"] = "teste"
    validar_config_detector(c)


def test_partida_desconhecida(cfg):
    c = copy.deepcopy(cfg)
    c["configuracoes"]["dfire_ajuste"]["partida"] = "inexistente"
    with pytest.raises(ErroUso):
        validar_config_detector(c)


def test_comandos_da_001_nao_importam_torch(projeto_tmp):
    codigo = ("import sys; from plumas.__main__ import main; "
              f"main(['--raiz', {str(projeto_tmp)!r}, 'validar']); print('torch' in sys.modules)")
    r = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ_REPO, capture_output=True, text=True)
    assert r.stdout.strip().splitlines()[-1] == "False", r.stdout + r.stderr


def test_carregar_yolo_preserva_o_image_open_do_pillow():
    from PIL import Image

    original = Image.open
    from plumas.detector import carregar_yolo

    carregar_yolo()
    import os
    assert Image.open is original or Image.open.__module__.startswith("PIL")
    assert os.environ["YOLO_OFFLINE"] == "1" and os.environ["YOLO_AUTOINSTALL"] == "False"


def test_integridade_violada_aceita_mensagem_simples():
    from plumas.erros import IntegridadeViolada

    e = IntegridadeViolada("pesos de 'x' diferem do hash registrado")
    assert e.codigo_saida == 3 and "pesos" in str(e)
    assert "esperado a" in str(IntegridadeViolada("arq", "a", "b"))


def test_ajuda_do_sam_nao_importa_torch(projeto_tmp):
    codigo = ("import sys; from plumas.__main__ import main\n"
              "try:\n    main(['sam', '--help'])\nexcept SystemExit:\n    pass\n"
              "print('torch' in sys.modules)")
    r = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ_REPO, capture_output=True, text=True)
    assert r.stdout.strip().splitlines()[-1] == "False", r.stdout + r.stderr

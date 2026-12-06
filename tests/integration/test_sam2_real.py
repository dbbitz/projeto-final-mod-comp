"""SAM 2.1 real com o checkpoint da Meta (spec 004, T011; SC-002). Pulado sem o checkpoint."""

import numpy as np
import pytest
import yaml

from tests.conftest import RAIZ_REPO

pytestmark = pytest.mark.lento
CFG = yaml.safe_load((RAIZ_REPO / "configs" / "temporal.yaml").read_text("utf-8"))
CKPT = RAIZ_REPO / "data/external/modelos" / CFG["modelo"]["nome"]


def _quadros():
    """Três quadros sintéticos: uma mancha escura que anda 6 px para a direita a cada quadro."""
    saida = []
    for k in range(3):
        img = np.full((240, 320, 3), 210, np.uint8)
        img[60:180, 100 + 6 * k:160 + 6 * k] = 35
        saida.append(img)
    return saida


@pytest.mark.skipif(not CKPT.exists(), reason="checkpoint do SAM 2.1 não baixado")
def test_carga_propagacao_e_determinismo(tmp_path):
    from plumas.segmentacao.propagacao import PropagadorSAM2

    prop = PropagadorSAM2(CKPT, CFG)
    rodadas = []
    for _ in range(2):
        prop.iniciar(3, [95, 55, 165, 185])
        saida = [prop.quadro(i, img, tmp_path / f"q{i}.png") for i, img in enumerate(_quadros())]
        rodadas.append([m for m, _ in saida])
        for k, (m, escore) in enumerate(saida):
            assert m.shape == (240, 320) and escore == 1.0
            assert m[120, 130 + 6 * k]                       # acompanha a mancha
            assert not m[120, 20] and not m[120, 300]        # não pega o fundo
    assert all((a == b).all() for a, b in zip(*rodadas))

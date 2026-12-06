"""SAM real com o checkpoint da Meta (T011; SC-002). Pulado sem o checkpoint."""

import numpy as np
import pytest
import yaml

from tests.conftest import CONFIG_SAM, RAIZ_REPO

pytestmark = pytest.mark.lento
CFG = yaml.safe_load(CONFIG_SAM.read_text("utf-8"))
CKPT = RAIZ_REPO / "data/external/modelos" / CFG["modelo"]["nome"]


@pytest.mark.skipif(not CKPT.exists(), reason="checkpoint do SAM não baixado")
def test_carga_e_determinismo():
    from plumas.segmentacao.modelo import SegmentadorSAM

    seg = SegmentadorSAM(CKPT, CFG["modelo"]["sha256"] or None, 4)
    img = np.full((240, 320, 3), 200, np.uint8)
    img[80:160, 100:220] = 40
    saidas = []
    for _ in range(2):
        _, esc, m = seg.decodificar(seg.embedding(img), [90, 70, 230, 170])
        # o escore é a IoU prevista pelo SAM, sem limite superior: pode passar um pouco de 1
        assert len(esc) == 3 and all(np.isfinite(e) and e > 0 for e in esc)
        assert m.shape == (3, 240, 320) and m[:, 120, 160].any()            # alguma hipótese cobre a mancha
        saidas.append(m)
    assert (saidas[0] == saidas[1]).all()

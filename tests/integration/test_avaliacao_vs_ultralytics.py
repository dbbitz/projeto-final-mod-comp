"""Avaliador próprio × funções de métrica do Ultralytics (T020; research R7).

Compara, sobre as MESMAS previsões (as do ``predict``, que também alimentam o SAM), o pareamento
(``DetectionValidator.match_predictions``) e o AP (``ap_per_class``) do Ultralytics com os do avaliador
próprio. O ``model.val()`` não serve de referência direta: no YOLO26 ele não suprime caixas sobrepostas
nem as recorta à imagem, ao contrário do ``predict``, então avalia outras previsões.
"""

import numpy as np
import pytest
import torch
from PIL import Image

from plumas.config import carregar_projeto
from plumas.detector.avaliacao import LIMIARES_COCO, QuadroAval, calcular, inferir
from plumas.detector.treino import pesos_concluidos, treinar
from tests.conftest import config_detector_teste, conjunto_sintetico

pytestmark = pytest.mark.lento


def test_map_coincide_com_as_funcoes_do_ultralytics(projeto_detector):
    from ultralytics.models.yolo.detect import DetectionValidator
    from ultralytics.utils.metrics import ap_per_class, box_iou

    from plumas.detector import desfazer_patches

    desfazer_patches()

    proj = carregar_projeto(projeto_detector)
    pasta = conjunto_sintetico(projeto_detector, n_treino=12, n_val=9)
    cfg = config_detector_teste(epocas=30)
    r = treinar(proj, cfg, "projeto", "c-0000abcd", 42)
    pesos = pesos_concluidos(proj, r["versao"])

    imagens = sorted((pasta / "images" / "val").glob("*.png"))
    quadros, tps, confs, n_ref = [], [], [], 0
    validador = DetectionValidator()
    for img, prevs in zip(imagens, inferir(pesos, imagens, cfg)):
        w, h = Image.open(img).size
        refs = []
        for linha in (pasta / "labels" / "val" / f"{img.stem}.txt").read_text().splitlines():
            _, xc, yc, bw, bh = map(float, linha.split())
            refs.append([(xc - bw / 2) * w, (yc - bh / 2) * h, (xc + bw / 2) * w, (yc + bh / 2) * h])
        quadros.append(QuadroAval(img.stem, [{"xyxy": x} for x in refs], prevs, w, h))
        n_ref += len(refs)
        if not prevs:
            continue
        confs += [c for _, c in prevs]
        if refs:
            iou = box_iou(torch.tensor(refs), torch.tensor([b for b, _ in prevs]))
            tp = validador.match_predictions(torch.zeros(len(prevs)), torch.zeros(len(refs)), iou).numpy()
        else:
            tp = np.zeros((len(prevs), 10), dtype=bool)
        tps.append(tp)
    proprio = calcular(quadros, cfg["avaliacao"])["geral"]
    ap = ap_per_class(np.concatenate(tps), np.array(confs), np.zeros(len(confs)), np.zeros(n_ref))[5][0]
    assert proprio["map50"]["valor"] > 0.1, "o modelo sintético deveria detectar algo"
    assert abs(proprio["map50"]["valor"] - ap[0]) <= 0.01, (proprio["map50"]["valor"], ap[0])
    assert abs(proprio["map50_95"]["valor"] - ap.mean()) <= 0.01, (proprio["map50_95"]["valor"], ap.mean())
    assert len(ap) == len(LIMIARES_COCO)

"""Modelo falso com a interface ``Segmentador`` (spec 003, T008).

Determinístico e sem pesos. Para uma caixa, devolve 3 hipóteses:

0. a caixa inteira, com o maior escore (inelegível pelo critério: cobertura > 0,98);
1. uma elipse inscrita na caixa (1 componente);
2. a mesma elipse partida em 3 componentes por duas faixas verticais.

Com ``mascara_entrada`` (refinamento), devolve essa máscara binarizada no tamanho original.
"""

import math

import numpy as np

LADO = 256


def _elipse(h: int, w: int, caixa) -> np.ndarray:
    x1, y1, x2, y2 = caixa
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy, rx, ry = (x1 + x2) / 2, (y1 + y2) / 2, max((x2 - x1) / 2, 1), max((y2 - y1) / 2, 1)
    return ((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - cy) / ry) ** 2 <= 1


def _para_logits(m: np.ndarray) -> np.ndarray:
    h, w = m.shape
    yi = (np.arange(LADO) * h // LADO).clip(0, h - 1)
    xi = (np.arange(LADO) * w // LADO).clip(0, w - 1)
    return np.where(m[yi][:, xi], 8.0, -8.0).astype(np.float32)


def _de_logits(logits: np.ndarray, h: int, w: int) -> np.ndarray:
    yi = (np.arange(h) * LADO // h).clip(0, LADO - 1)
    xi = (np.arange(w) * LADO // w).clip(0, LADO - 1)
    return logits[yi][:, xi] > 0


class SegmentadorFalso:
    identificador = "f" * 64

    def __init__(self):
        self.chamadas = 0

    def embedding(self, imagem):
        return {"forma": imagem.shape[:2]}

    def decodificar(self, features, caixa, mascara_entrada=None, multimask=True):
        self.chamadas += 1
        h, w = features["forma"]
        if mascara_entrada is not None:
            m = _de_logits(np.asarray(mascara_entrada), h, w)
            return _para_logits(m)[None], np.array([0.9], np.float32), m[None]
        x1, y1 = (max(0, math.floor(v)) for v in caixa[:2])
        x2, y2 = min(w, math.ceil(caixa[2])), min(h, math.ceil(caixa[3]))
        inteira = np.zeros((h, w), bool)
        inteira[y1:y2, x1:x2] = True
        elipse = _elipse(h, w, caixa)
        partida = elipse.copy()
        largura = max(x2 - x1, 3)
        for k in (1, 2):
            c = x1 + k * largura // 3
            partida[:, max(c - 1, 0):c + 1] = False
        mascaras = np.stack([inteira, elipse, partida])
        if not multimask:
            mascaras = mascaras[1:2]
        escores = np.array([0.95, 0.80, 0.70][: len(mascaras)], np.float32)
        return np.stack([_para_logits(m) for m in mascaras]), escores, mascaras


class PropagadorFalso:
    """Propagador determinístico (spec 004): um retângulo que anda ``passo`` px em x a cada quadro da
    ordem de propagação, a partir da caixa de partida. Devolve vazio nas posições de ``vazios``."""

    identificador = "e" * 64

    def __init__(self, passo: int = 2, vazios: tuple[int, ...] = ()):
        self.passo, self.vazios, self.iniciados = passo, set(vazios), 0

    def iniciar(self, n_quadros, caixa_xyxy):
        self.caixa, self.iniciados = [int(round(v)) for v in caixa_xyxy], self.iniciados + 1

    def quadro(self, i, rgb, caminho):
        h, w = rgb.shape[:2]
        m = np.zeros((h, w), bool)
        if i in self.vazios:
            return m, 0.0
        x1, y1, x2, y2 = self.caixa
        d = self.passo * i
        m[max(0, y1):min(h, y2), max(0, x1 + d):min(w, x2 + d)] = True
        return m, 1.0

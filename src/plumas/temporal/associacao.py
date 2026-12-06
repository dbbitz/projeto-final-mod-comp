"""Associação da pluma entre quadros consecutivos (spec 004, FR-007; research R6).

Uma pluma por cena: cada par de quadros consecutivos é ``associada`` se o IoU das máscaras atinge o
limiar fixado na configuração, ``quebra`` se não atinge e ``lacuna`` se um dos lados não tem máscara
utilizável. Nenhuma posição é prevista: só pares observados entram nos deslocamentos.
"""

import math

import numpy as np

from .mascaras import iou


def associar(ordem: list[str], mascaras: dict[str, np.ndarray], centroides: dict[str, tuple[float, float]],
             iou_minimo: float) -> list[dict]:
    pares = []
    for a, b in zip(ordem, ordem[1:]):
        if a not in mascaras or b not in mascaras:
            pares.append({"quadro_a": a, "quadro_b": b, "iou_mascaras": None,
                          "distancia_centroides_px_aparente": None, "resultado": "lacuna"})
            continue
        v = iou(mascaras[a], mascaras[b])
        (xa, ya), (xb, yb) = centroides[a], centroides[b]
        pares.append({"quadro_a": a, "quadro_b": b, "iou_mascaras": round(v, 6),
                      "distancia_centroides_px_aparente": round(math.hypot(xb - xa, yb - ya), 6),
                      "resultado": "associada" if v >= iou_minimo else "quebra"})
    return pares


def trechos(ordem: list[str], pares: list[dict], com_mascara: set[str]) -> dict[str, str]:
    """Identificador ``p1``, ``p2``… de cada quadro com máscara; lacunas e quebras iniciam novo trecho."""
    resultado = {(p["quadro_a"], p["quadro_b"]): p["resultado"] for p in pares}
    ids, atual, anterior = {}, 0, None
    for q in ordem:
        if q not in com_mascara:
            anterior = None
            continue
        if anterior is None or resultado.get((anterior, q)) != "associada":
            atual += 1
        ids[q] = f"p{atual}"
        anterior = q
    return ids

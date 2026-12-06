"""Proposta de máscara para uma caixa: hipóteses, critério de seleção, refinamento,
pós-processamento, métricas sem referência e marcas (spec 003, FR-004–FR-007; research R3–R5).

Tudo aqui opera em máscaras ``bool`` (H, W) no tamanho original do quadro; coordenadas de imagem são
``(x, y)`` com origem no canto superior esquerdo (Princípio III).
"""

import math

import cv2
import numpy as np
from scipy import ndimage

OITO_VIZINHOS = np.ones((3, 3), bool)


def janela(caixa, h: int, w: int) -> tuple[int, int, int, int]:
    """Caixa em índices inteiros de pixel, recortada à imagem."""
    x1, y1, x2, y2 = caixa
    return (max(0, math.floor(x1)), max(0, math.floor(y1)), min(w, math.ceil(x2)), min(h, math.ceil(y2)))


def componentes(m: np.ndarray) -> int:
    return int(ndimage.label(m, structure=OITO_VIZINHOS)[1]) if m.any() else 0


def metricas_mascara(m: np.ndarray, caixa) -> dict:
    h, w = m.shape
    x1, y1, x2, y2 = janela(caixa, h, w)
    area = int(m.sum())
    dentro = int(m[y1:y2, x1:x2].sum())
    area_caixa = max((x2 - x1) * (y2 - y1), 1)
    return {"area_px": area, "cobertura_caixa": round(dentro / area_caixa, 6),
            "fracao_fora": round((area - dentro) / area, 6) if area else 0.0,
            "componentes": componentes(m), "fracao_imagem": round(area / (h * w), 6)}


def selecionar(mets: list[dict], escores, sel: dict) -> tuple[int, str, bool, list[bool]]:
    """Critério explícito (R4). Devolve (índice, motivo, usou_fallback, elegíveis)."""
    escores = [float(e) for e in escores]
    maior = int(np.argmax(escores))
    cmin, cmax = float(sel["cobertura_minima"]), float(sel["cobertura_maxima"])
    eleg = [cmin <= m["cobertura_caixa"] <= cmax for m in mets]
    if sel["criterio"] == "maior_escore":
        return maior, f"critério maior_escore (só para comparação): h{maior}", False, eleg
    partes = []
    for i, (m, ok) in enumerate(zip(mets, eleg)):
        if not ok:
            lado = "<" if m["cobertura_caixa"] < cmin else ">"
            lim = cmin if lado == "<" else cmax
            partes.append(f"h{i} inelegível (cobertura {m['cobertura_caixa']:.2f} {lado} {lim:.2f})")
    validas = [i for i, ok in enumerate(eleg) if ok]
    if not validas:
        partes.append(f"nenhuma hipótese elegível; usada a de maior escore (h{maior})")
        return maior, "; ".join(partes), True, eleg
    melhor = min(mets[i]["fracao_fora"] for i in validas)
    tol = float(sel["tol_fora"])
    cand = [i for i in validas if mets[i]["fracao_fora"] <= melhor + tol]
    partes.append(f"menor fração fora da caixa {melhor:.3f} (tolerância {tol:.3f}): "
                  + ", ".join(f"h{i}" for i in cand))
    if len(cand) > 1:
        menos = min(mets[i]["componentes"] for i in cand)
        cand = [i for i in cand if mets[i]["componentes"] == menos]
        partes.append(f"menos componentes ({menos}): " + ", ".join(f"h{i}" for i in cand))
    if len(cand) > 1:
        cand = [max(cand, key=lambda i: (escores[i], -i))]
        partes.append(f"desempate pelo maior escore: h{cand[0]}")
    return cand[0], "; ".join(partes), False, eleg


def pos_processar(m: np.ndarray, caixa, pp: dict) -> np.ndarray:
    """Fechamento (borda replicada), remoção de ilhas e preenchimento de buracos (R5; lição 5)."""
    m = m.astype(bool)
    if not m.any():
        return m
    x1, y1, x2, y2 = caixa
    raio = round(float(pp["fechamento_frac"]) * math.hypot(x2 - x1, y2 - y1))
    if pp["fechamento_frac"] > 0:
        raio = max(1, raio)
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * raio + 1, 2 * raio + 1))
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, k, borderType=cv2.BORDER_REPLICATE) > 0
    rot, n = ndimage.label(m, structure=OITO_VIZINHOS)
    if n > 1:
        tamanhos = np.bincount(rot.ravel())
        tamanhos[0] = 0
        manter = tamanhos >= float(pp["ilha_frac"]) * tamanhos.max()
        manter[0] = False
        m = manter[rot]
    if pp["preencher_buracos"]:
        m = ndimage.binary_fill_holes(m)
    return m


def marcas(m: np.ndarray, caixa, alertas: dict, fundida: bool, fallback: bool) -> list[str]:
    h, w = m.shape
    met = metricas_mascara(m, caixa)
    saida = []
    if m.any() and (m[0].any() or m[-1].any() or m[:, 0].any() or m[:, -1].any()):
        saida.append("truncada")
    x1, y1, x2, y2 = caixa
    if min(x2 - x1, y2 - y1) < alertas["lado_pequeno_px"]:
        saida.append("pequena")
    if fundida:
        saida.append("fundida")
    if met["area_px"] < alertas["area_minima_px"]:
        saida.append("vazia")
    if met["fracao_fora"] > alertas["fora_maxima"]:
        saida.append("vazamento")
    if fallback:
        saida.append("criterio_fallback")
    return saida


def propor(segmentador, features, caixa, cfg: dict, fundida: bool = False) -> dict:
    """Hipóteses → seleção → refinamento → pós-processamento (FR-004–FR-007)."""
    logits, escores, hipoteses = segmentador.decodificar(features, list(map(float, caixa)), None, True)
    mets = [metricas_mascara(h, caixa) for h in hipoteses]
    idx, motivo, fallback, eleg = selecionar(mets, escores, cfg["selecao"])
    m, lg = hipoteses[idx], logits[idx]
    for _ in range(int(cfg["refinamento"]["iteracoes"])):
        lgs, _, ms = segmentador.decodificar(features, list(map(float, caixa)), lg, False)
        m, lg = ms[0], lgs[0]
    refinada = m.astype(bool)
    final = pos_processar(refinada, caixa, cfg["pos_processamento"])
    return {
        "hipoteses": [{"escore_sam": round(float(e), 6), **{k: mt[k] for k in
                       ("area_px", "cobertura_caixa", "fracao_fora", "componentes")}, "elegivel": ok}
                      for e, mt, ok in zip(escores, mets, eleg)],
        "escolhida": idx, "maior_escore": int(np.argmax(escores)), "motivo": motivo,
        "metricas": metricas_mascara(final, caixa),
        "marcas": marcas(final, caixa, cfg["alertas"], fundida, fallback),
        "mascaras": {"hipoteses": np.asarray(hipoteses, bool), "refinada": refinada, "final": final},
    }

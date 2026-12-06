"""Concordância entre a propagação e a segmentação quadro a quadro (spec 004, FR-006; research R5).

Nenhum dos dois métodos é referência: o resultado é concordância entre métodos, não exatidão."""

import json

from ..config import Projeto
from ..erros import ErroValidacao
from ..registro import iso_utc, agora_utc
from .mascaras import iou, mascaras_utilizaveis


def comparar(projeto: Projeto, prop: str, ref: str):
    a, _ = mascaras_utilizaveis(projeto, prop)
    b, _ = mascaras_utilizaveis(projeto, ref)
    comuns = sorted(set(a) & set(b))
    if not comuns:
        raise ErroValidacao(f"nenhum quadro com máscara aceita ou corrigida em '{prop}' e em '{ref}'")
    quadros = {}
    for q in comuns:
        ma, mb = a[q], b[q]
        if ma.shape != mb.shape:
            raise ErroValidacao(f"{q}: máscaras com tamanhos diferentes {ma.shape} e {mb.shape}")
        area = int(ma.sum())
        quadros[q] = {"iou": round(iou(ma, mb), 6),
                      "fracao_fora": round(float((ma & ~mb).sum()) / area, 6) if area else 0.0,
                      "area_propagada": area, "area_quadro_a_quadro": int(mb.sum())}
    dados = {"execucao_propagada": prop, "execucao_quadro_a_quadro": ref, "data": iso_utc(agora_utc()),
             "interpretacao": "concordância entre métodos; nenhum dos dois é referência (FR-006)",
             "quadros": quadros}
    pasta = projeto.temporal / prop
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / "comparacao.json"
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return dados, caminho

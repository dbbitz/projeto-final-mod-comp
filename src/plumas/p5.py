"""Decisão sobre a P5 pelo critério fixado de pluma pequena (US5; FR-021, FR-023; SC-008).

Critério (configs/dados.yaml, ``pluma_pequena``), fixado antes de ver o teste: uma caixa é pequena se
o menor lado tiver menos de ``menor_lado_px`` na imagem redimensionada para ``entrada_detector_px`` no
maior lado. A P5 entra se pelo menos ``fracao_minima_p5`` das caixas do teste forem pequenas.
Todas as medidas são aparentes (pixels ou fração da imagem).
"""

import json

from .anotacao import carregar_lote
from .config import Projeto
from .erros import ErroValidacao
from .registro import registrar_execucao

BORDAS_PX = [0, 8, 16, 32, 64, 128, 256, 512, 10_000]
BORDAS_FRACAO = [0, 0.001, 0.01, 0.05, 0.1, 0.25, 0.5, 1.0001]


def _histograma(valores: list[float], bordas: list[float]) -> list[dict]:
    saida = []
    for lo, hi in zip(bordas, bordas[1:]):
        saida.append({"de": lo, "ate": min(hi, 1.0) if bordas is BORDAS_FRACAO else hi,
                      "n": sum(1 for v in valores if lo <= v < hi)})
    return saida


def decidir(projeto: Projeto, lote: str) -> dict:
    cfg = projeto.config["pluma_pequena"]
    entrada = int(cfg["entrada_detector_px"])
    limite = float(cfg["menor_lado_px"])
    dados = carregar_lote(projeto, lote)
    menores, areas, escalas = [], [], {}
    for qid, q in sorted(dados["quadros"].items()):
        if q["estado"] != "revisado":
            continue
        escala = entrada / max(q["largura"], q["altura"])
        if q["caixas"]:
            escalas[f"{q['largura']}x{q['altura']}"] = round(escala, 6)
        for c in q["caixas"]:
            w_px, h_px = c["w"] * q["largura"], c["h"] * q["altura"]
            menores.append(round(min(w_px, h_px) * escala, 4))
            areas.append(round(c["w"] * c["h"], 6))
    if not menores:
        raise ErroValidacao(f"o lote '{lote}' não tem caixas revisadas")
    pequenas = sum(1 for m in menores if m < limite)
    fracao = pequenas / len(menores)
    decisao = {
        "lote": lote,
        "unidade": "pixels na entrada do detector e fração da área da imagem (medidas aparentes)",
        "criterio": {"entrada_detector_px": entrada, "menor_lado_px": limite,
                     "fracao_minima_p5": cfg["fracao_minima_p5"]},
        "escala_por_quadro": escalas,
        "n_caixas": len(menores),
        "n_pequenas": pequenas,
        "fracao_pequenas": round(fracao, 6),
        "p5_entra": fracao >= float(cfg["fracao_minima_p5"]),
        "histograma_menor_lado_px": _histograma(menores, BORDAS_PX),
        "histograma_fracao_area": _histograma(areas, BORDAS_FRACAO),
    }
    destino = projeto.metadata / "decisao_p5.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(decisao, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return decisao


def cli_p5(projeto: Projeto, args) -> int:
    with registrar_execucao(projeto, "p5", vars(args)) as reg:
        d = decidir(projeto, args.lote)
        reg.adicionar_saida(projeto.metadata / "decisao_p5.json")
    print(f"{d['n_pequenas']} de {d['n_caixas']} caixas pequenas ({d['fracao_pequenas']:.1%}; "
          f"limite {d['criterio']['fracao_minima_p5']:.0%}) → P5 {'ENTRA' if d['p5_entra'] else 'não entra'}")
    return 0

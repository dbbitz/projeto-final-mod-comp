"""Avaliação no teste e métricas da P1 (spec 002, US2; FR-007–FR-012; research R6, R7).

- Pareamento guloso por escore com IoU ≥ limiar (uma referência por previsão).
- AP com interpolação de 101 pontos (COCO); mAP@0,5 e mAP@0,5:0,95.
- Precisão, revocação e F1 no limiar de confiança fixado antes do teste.
- Negativos: fração de quadros com ao menos uma detecção acima do limiar e detecções por quadro, por
  tipo de negativo e por origem (próprio × público).
- Estratos por atributos das caixas e das fichas; estrato com menos de ``estrato_minimo`` quadros é
  marcado como descritivo.
- Incerteza: bootstrap de quadros com semente fixa (IC de 95 % por percentis).

Todas as medidas de caixa são aparentes (pixels ou fração da imagem).
"""

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .. import schemas
from ..config import Projeto
from ..divisao import carregar_divisao
from ..erros import ErroValidacao
from ..fichas import carregar_ficha, listar_ids
from ..integridade import sha256_arquivo
from ..negativos import carregar_lista
from .comum import carregar_lote_validado, indice_imagens, item_do_quadro, subconjunto_por_item
from .treino import carregar_registro, pesos_concluidos

LIMIARES_COCO = tuple(round(0.5 + 0.05 * k, 2) for k in range(10))
METRICAS = ("precisao", "revocacao", "f1", "map50", "map50_95")


@dataclass
class QuadroAval:
    id: str
    refs: list[dict]                  # {"xyxy": [...], "tipo_visual": str, "fundida": str}
    prevs: list[tuple[list[float], float]]   # (xyxy, escore)
    largura: int
    altura: int
    origem: str = "proprio"           # "proprio" ou "publico"
    tipo_negativo: str | None = None  # só para quadros sem referência
    estratos: dict = field(default_factory=dict)

    @property
    def negativo(self) -> bool:
        return not self.refs


# ---------------------------------------------------------------- geometria e pareamento

def iou(a: list[float], b: list[float]) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    uniao = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / uniao if uniao > 0 else 0.0


def parear(refs: list[list[float]], prevs: list[tuple[list[float], float]], limiar_iou: float):
    """Pareamento guloso por escore. Devolve (classes por previsão, iou por previsão, índice da
    referência por previsão, referências não pareadas). Classe: "VP" ou "FP"."""
    ordem = sorted(range(len(prevs)), key=lambda k: -prevs[k][1])
    usadas: set[int] = set()
    classes, ious, alvo = [None] * len(prevs), [0.0] * len(prevs), [None] * len(prevs)
    for k in ordem:
        melhor, melhor_iou = None, limiar_iou
        for r, ref in enumerate(refs):
            if r in usadas:
                continue
            v = iou(prevs[k][0], ref)
            if v >= melhor_iou:
                melhor, melhor_iou = r, v
        if melhor is None:
            classes[k] = "FP"
            ious[k] = max((iou(prevs[k][0], ref) for ref in refs), default=0.0)
        else:
            usadas.add(melhor)
            classes[k], ious[k], alvo[k] = "VP", melhor_iou, melhor
    return classes, ious, alvo, [r for r in range(len(refs)) if r not in usadas]


def ap_101(escores: list[float], acertos: list[bool], n_ref: int) -> float | None:
    """AP com interpolação de 101 pontos de revocação (COCO)."""
    if n_ref == 0:
        return None
    if not escores:
        return 0.0
    ordem = np.argsort(-np.asarray(escores), kind="stable")
    tp = np.asarray(acertos, dtype=float)[ordem]
    vp, fp = np.cumsum(tp), np.cumsum(1 - tp)
    rev = vp / n_ref
    prec = vp / np.maximum(vp + fp, np.finfo(float).eps)
    prec = np.maximum.accumulate(prec[::-1])[::-1]  # envelope
    pontos = np.linspace(0, 1, 101)
    idx = np.searchsorted(rev, pontos, side="left")
    return float(np.mean([prec[i] if i < len(prec) else 0.0 for i in idx]))


# ---------------------------------------------------------------- pré-cálculo por quadro

@dataclass
class Precalculo:
    """Por quadro: listas (escore, acerto) para cada limiar de IoU, e contagens no limiar de confiança."""
    por_iou: dict[float, tuple[list[float], list[bool]]]
    n_ref: int
    vp: int
    fp: int
    acima: int              # previsões com escore ≥ limiar de confiança
    refs_encontradas: list[bool]


def precalcular(q: QuadroAval, conf: float, limiar_iou: float) -> Precalculo:
    refs = [r["xyxy"] for r in q.refs]
    por_iou = {}
    for t in sorted(set(LIMIARES_COCO) | {limiar_iou}):
        classes, _, _, _ = parear(refs, q.prevs, t)
        por_iou[t] = ([p[1] for p in q.prevs], [c == "VP" for c in classes])
    acima = [p for p in q.prevs if p[1] >= conf]
    classes, _, alvo, _ = parear(refs, acima, limiar_iou)
    encontradas = [False] * len(refs)
    for a in alvo:
        if a is not None:
            encontradas[a] = True
    return Precalculo(por_iou, len(refs), classes.count("VP"), classes.count("FP"), len(acima), encontradas)


def _razao(a: float, b: float) -> float | None:
    return a / b if b else None


def metricas(pcs: list[Precalculo], limiar_iou: float) -> dict:
    n_ref = sum(p.n_ref for p in pcs)
    vp, fp = sum(p.vp for p in pcs), sum(p.fp for p in pcs)
    prec, rev = _razao(vp, vp + fp), _razao(vp, n_ref)
    f1 = 2 * prec * rev / (prec + rev) if prec is not None and rev is not None and prec + rev > 0 else (
        0.0 if prec is not None and rev is not None else None)

    def ap(t):
        esc = [e for p in pcs for e in p.por_iou[t][0]]
        ace = [a for p in pcs for a in p.por_iou[t][1]]
        return ap_101(esc, ace, n_ref)

    aps = [ap(t) for t in LIMIARES_COCO]
    return {"precisao": prec, "revocacao": rev, "f1": f1, "map50": ap(limiar_iou),
            "map50_95": None if any(a is None for a in aps) else float(np.mean(aps)),
            "vp": vp, "fp": fp, "fn": n_ref - vp, "n_quadros": len(pcs), "n_caixas_ref": n_ref}


def bootstrap(pcs: list[Precalculo], limiar_iou: float, n: int, semente: int) -> dict:
    rng = np.random.default_rng(semente)
    amostras = {m: [] for m in METRICAS}
    for _ in range(n):
        idx = rng.integers(0, len(pcs), len(pcs))
        m = metricas([pcs[i] for i in idx], limiar_iou)
        for k in METRICAS:
            if m[k] is not None:
                amostras[k].append(m[k])
    return {k: ([float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if len(v) >= 0.5 * n else None)
            for k, v in amostras.items()}


def taxa_negativos(quadros: list[QuadroAval], pcs: list[Precalculo], chave) -> dict:
    grupos: dict[str, list[int]] = {}
    for k, q in enumerate(quadros):
        if q.negativo:
            grupos.setdefault(chave(q), []).append(k)
    return {g: {"n": len(ks), "taxa_fp": sum(1 for k in ks if pcs[k].acima) / len(ks),
                "deteccoes_por_imagem": sum(pcs[k].acima for k in ks) / len(ks)}
            for g, ks in sorted(grupos.items())}


def calcular(quadros: list[QuadroAval], cfg_aval: dict) -> dict:
    """Métricas gerais, negativos, estratos e IC95 (sem E/S; testável)."""
    conf, t_iou = float(cfg_aval["limiar_confianca"]), float(cfg_aval["limiar_iou"])
    minimo = int(cfg_aval["estrato_minimo"])
    bs = cfg_aval["bootstrap"]
    pcs = [precalcular(q, conf, t_iou) for q in quadros]
    geral = metricas(pcs, t_iou)
    ic = bootstrap(pcs, t_iou, int(bs["n"]), int(bs["semente"]))
    saida_geral = {k: {"valor": geral[k], "ic95": ic[k]} for k in METRICAS}
    saida_geral.update({k: geral[k] for k in ("vp", "fp", "fn", "n_quadros", "n_caixas_ref")})

    # IC95 da taxa de FP nos negativos (todos), pelo mesmo bootstrap de quadros negativos
    neg_idx = [k for k, q in enumerate(quadros) if q.negativo]
    negativos = {"por_tipo": taxa_negativos(quadros, pcs, lambda q: q.tipo_negativo or "sem_tipo"),
                 "por_origem": taxa_negativos(quadros, pcs, lambda q: q.origem)}
    if neg_idx:
        rng = np.random.default_rng(int(bs["semente"]))
        taxas = [np.mean([bool(pcs[neg_idx[i]].acima) for i in rng.integers(0, len(neg_idx), len(neg_idx))])
                 for _ in range(int(bs["n"]))]
        negativos["geral"] = {"n": len(neg_idx),
                              "taxa_fp": sum(1 for k in neg_idx if pcs[k].acima) / len(neg_idx),
                              "ic95": [float(np.percentile(taxas, 2.5)), float(np.percentile(taxas, 97.5))]}

    estratos: dict[str, dict] = {}
    positivos = [k for k, q in enumerate(quadros) if not q.negativo]
    for chave in sorted({c for k in positivos for c in quadros[k].estratos}):
        valores: dict[str, list[int]] = {}
        for k in positivos:
            valores.setdefault(str(quadros[k].estratos.get(chave, "desconhecido")), []).append(k)
        estratos[chave] = {}
        for v, ks in sorted(valores.items()):
            m = metricas([pcs[k] for k in ks], t_iou)
            estratos[chave][v] = {**{k: m[k] for k in ("precisao", "revocacao", "f1", "map50")},
                                  "n": len(ks), "n_caixas_ref": m["n_caixas_ref"], "descritivo": len(ks) < minimo}
    # tipo visual: por caixa de referência (só revocação faz sentido por caixa)
    por_tipo: dict[str, list[bool]] = {}
    for k in positivos:
        for r, achada in zip(quadros[k].refs, pcs[k].refs_encontradas):
            por_tipo.setdefault(r.get("tipo_visual") or "desconhecido", []).append(achada)
    if por_tipo:
        estratos["tipo_visual"] = {t: {"revocacao": sum(v) / len(v), "n_caixas_ref": len(v),
                                       "descritivo": len(v) < minimo} for t, v in sorted(por_tipo.items())}
    return {"geral": saida_geral, "negativos": negativos, "estratos": estratos, "precalculo": pcs}


# ---------------------------------------------------------------- E/S

def _condicoes(ficha: dict) -> dict:
    cond = ficha.get("condicoes") or []
    cam = ficha.get("camera_estavel")
    if isinstance(cam, dict):
        cam = cam.get("valor")
    return {"iluminacao": "noite" if "noite" in cond else "dia_ou_desconhecida",
            "camera_estavel": {True: "sim", False: "nao"}.get(cam, "desconhecido")}


def proxima_consulta(projeto: Projeto, versao: str) -> int:
    base = projeto.avaliacoes / versao
    feitas = [int(p.name.removeprefix("consulta-")) for p in base.glob("consulta-*") if p.is_dir()]
    return max(feitas, default=0) + 1


def inferir(pesos: Path, caminhos: list[Path], cfgdet: dict) -> list[list[tuple[list[float], float]]]:
    """Previsões (xyxy em pixels da imagem original, escore) para cada caminho, em lotes."""
    import torch

    from . import carregar_yolo

    torch.set_num_threads(int(cfgdet["comum"]["threads"]))
    modelo = carregar_yolo()(str(pesos))
    saida = []
    for i in range(0, len(caminhos), 16):
        res = modelo.predict(source=[str(c) for c in caminhos[i:i + 16]], conf=float(cfgdet["avaliacao"]["escore_minimo"]),
                             imgsz=int(cfgdet["comum"]["imgsz"]), device="cpu", verbose=False, max_det=300)
        for r in res:
            b = r.boxes
            saida.append([([float(x) for x in xyxy], float(s)) for xyxy, s in
                          zip(b.xyxy.tolist(), b.conf.tolist())])
    return saida


def montar_quadros_teste(projeto: Projeto, divisao: dict, lote: dict) -> tuple[list[QuadroAval], dict, list[str]]:
    sub = subconjunto_por_item(divisao)
    imagens = indice_imagens(projeto)
    negativos = {n["id"]: n for n in carregar_lista(projeto)["itens"]}
    fichas = {i: _condicoes(carregar_ficha(projeto, i)) for i in listar_ids(projeto)}
    quadros, caminhos, avisos = [], {}, []
    fora = sorted(q for q in lote["quadros"] if sub.get(item_do_quadro(q)) != "teste")
    if fora:
        avisos.append(f"{len(fora)} quadros do lote fora do teste foram ignorados")
    nao_revisados = 0
    for qid, q in sorted(lote["quadros"].items()):
        item = item_do_quadro(qid)
        if sub.get(item) != "teste":
            continue
        if q["estado"] != "revisado":
            nao_revisados += 1
            continue
        refs = [{"xyxy": [c["px"]["xtl"], c["px"]["ytl"], c["px"]["xbr"], c["px"]["ybr"]],
                 "tipo_visual": c.get("tipo_visual"), "fundida": c.get("fundida")} for c in q["caixas"]]
        if item in negativos:
            origem, tipo = ("proprio" if negativos[item].get("proprio") else "publico"), negativos[item].get("tipo_negativo")
            estr = {}
        else:
            origem, tipo = "proprio", (None if refs else "sem_pluma_proprio")
            estr = {**fichas.get(item, {}), "fundida": "sim" if any(r["fundida"] == "sim" for r in refs) else "nao"}
        quadros.append(QuadroAval(qid, refs, [], q["largura"], q["altura"], origem, tipo, estr))
        caminhos[qid] = imagens[qid].caminho
    if nao_revisados:
        avisos.append(f"{nao_revisados} quadros do teste sem a tag 'revisado' ficaram fora da avaliação")
    teste_total = [i for i, im in imagens.items() if sub.get(im.item) == "teste"]
    faltando = len(set(teste_total) - set(lote["quadros"]))
    if faltando:
        avisos.append(f"{faltando} imagens do teste não estão no lote (ex.: quadros redundantes não anotados)")
    if not quadros:
        raise ErroValidacao("nenhum quadro revisado do teste no lote")
    return quadros, caminhos, avisos


def avisos_de_dominio(quadros: list[QuadroAval]) -> list[str]:
    avisos = []
    pos = [q for q in quadros if not q.negativo]
    origens = sorted({item_do_quadro(q.id) for q in pos})
    if len(origens) == 1:
        avisos.append(f"os {len(pos)} quadros positivos do teste vêm de um único original ({origens[0]}); "
                      "os intervalos são largos e a generalização para outras cenas não é medida")
    if any(q.negativo and q.origem == "publico" for q in quadros):
        avisos.append("negativos públicos (FIgLib) são diurnos, de câmeras fixas na Califórnia; a taxa de "
                      "falsos positivos neles é relatada separada por origem (Princípio VII)")
    return avisos


def avaliar(projeto: Projeto, cfgdet: dict, versao: str, lote_teste: str) -> tuple[dict, Path]:
    reg = carregar_registro(projeto, versao)
    pesos = pesos_concluidos(projeto, versao)
    divisao = carregar_divisao(projeto, reg["divisao"]["versao"])
    lote = carregar_lote_validado(projeto, lote_teste)
    quadros, caminhos, avisos = montar_quadros_teste(projeto, divisao, lote)
    for q, prevs in zip(quadros, inferir(pesos, [caminhos[q.id] for q in quadros], cfgdet)):
        q.prevs = prevs
    cfg_aval = cfgdet["avaliacao"]
    calc = calcular(quadros, cfg_aval)
    n = proxima_consulta(projeto, versao)
    pasta = projeto.avaliacoes / versao / f"consulta-{n}"
    pasta.mkdir(parents=True)
    estratos = calc["estratos"]
    descritivos = sorted(f"{c}={v}" for c, vs in estratos.items() for v, m in vs.items() if m["descritivo"])
    if descritivos:
        avisos.append(f"estratos com menos de {cfg_aval['estrato_minimo']} unidades são descritivos: "
                      + ", ".join(descritivos))
    met = {
        "versao": versao, "consulta": n, "configuracao": reg["configuracao"], "semente": reg["semente"],
        "unidade": "caixas em pixels e fração da imagem (aparente)",
        "divisao": reg["divisao"],
        "lote_teste": {"nome": lote_teste,
                       "sha256": sha256_arquivo(projeto.annotations / lote_teste / "atributos.json")},
        "limiares": {"confianca": cfg_aval["limiar_confianca"], "iou": cfg_aval["limiar_iou"],
                     "escore_minimo_ap": cfg_aval["escore_minimo"], "regra_epoca": cfg_aval["regra_epoca"]},
        "bootstrap": cfg_aval["bootstrap"],
        "geral": calc["geral"], "negativos": calc["negativos"], "estratos": estratos,
        "avisos": avisos_de_dominio(quadros) + avisos,
    }
    problemas = schemas.erros("metricas", met)
    if problemas:
        raise ErroValidacao("métricas inválidas", problemas)
    (pasta / "metricas.json").write_text(json.dumps(met, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    gravar_caixas(pasta / "caixas.csv", quadros, calc["precalculo"], cfg_aval)
    (pasta / "quadros.json").write_text(json.dumps(
        [{"id": q.id, "negativo": q.negativo, "origem": q.origem, "tipo_negativo": q.tipo_negativo,
          "largura": q.largura, "altura": q.altura, "n_ref": len(q.refs), "n_prev_total": len(q.prevs)}
         for q in quadros], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return met, pasta


COLUNAS_CAIXAS = ("quadro", "tipo", "x1_px", "y1_px", "x2_px", "y2_px", "xc_frac", "yc_frac", "w_frac",
                  "h_frac", "escore", "classe", "iou", "tipo_visual", "fundida", "tipo_negativo", "origem")


def gravar_caixas(caminho: Path, quadros: list[QuadroAval], pcs: list[Precalculo], cfg_aval: dict) -> None:
    conf, t_iou = float(cfg_aval["limiar_confianca"]), float(cfg_aval["limiar_iou"])
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLUNAS_CAIXAS)

        def linha(q, tipo, xyxy, escore, classe, v, ref=None):
            x1, y1, x2, y2 = xyxy
            w.writerow([q.id, tipo, *(round(c, 1) for c in xyxy),
                        round((x1 + x2) / 2 / q.largura, 6), round((y1 + y2) / 2 / q.altura, 6),
                        round((x2 - x1) / q.largura, 6), round((y2 - y1) / q.altura, 6),
                        "" if escore is None else round(escore, 4), classe, round(v, 4),
                        (ref or {}).get("tipo_visual") or "", (ref or {}).get("fundida") or "",
                        q.tipo_negativo or "", q.origem])

        for q in quadros:
            acima = [p for p in q.prevs if p[1] >= conf]
            classes, ious, alvo, nao_pareadas = parear([r["xyxy"] for r in q.refs], acima, t_iou)
            for r_idx, ref in enumerate(q.refs):
                pareada = [k for k, a in enumerate(alvo) if a == r_idx]
                linha(q, "ref", ref["xyxy"], None, "VP" if pareada else "FN",
                      ious[pareada[0]] if pareada else 0.0, ref)
            for k, (xyxy, s) in enumerate(acima):
                linha(q, "prev", xyxy, s, classes[k], ious[k], q.refs[alvo[k]] if alvo[k] is not None else None)


def ler_caixas(caminho: Path) -> list[dict]:
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

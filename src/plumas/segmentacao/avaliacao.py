"""Avaliação da segmentação e resposta à P2 (spec 003, US4; FR-019a–FR-022; research R10).

As métricas com referência usam a máscara **automática** (proposta, antes da revisão), união das
propostas do quadro, porque a P2 pergunta quanto a segmentação automática representa a pluma. Pixels
``incerto`` da referência ficam fora. Duas colunas: caixas de referência como prompt (só o segmentador)
e caixas do detector (o pipeline); na segunda, um quadro com referência e sem proposta conta como
máscara vazia (IoU 0) e é listado em ``perdidas``.
"""

import json
from datetime import date

import numpy as np

from .. import schemas
from ..config import Projeto
from ..erros import ErroValidacao
from ..fichas import carregar_ficha, listar_ids
from ..valores import valor_de
from ..registro import agora_utc, iso_utc
from .atributos import _instantes
from .execucao import carregar_execucao, mascara_proposta
from .referencias import carregar_referencias
from .revisao import carregar_revisao, resumo, status_efetivo

METRICAS = ("iou", "precisao", "revocacao")


def metricas_quadro(pred: np.ndarray, ref: np.ndarray, valido: np.ndarray | None = None) -> dict:
    """IoU, precisão e revocação de ``pred`` (bool) contra ``ref`` (0 fundo, 1 pluma, 2 incerto)."""
    v = (ref != 2) if valido is None else valido
    alvo = (ref == 1) & v
    p = pred & v
    vp, fp, fn = int((p & alvo).sum()), int((p & ~alvo).sum()), int((~p & alvo).sum())
    return {"iou": vp / (vp + fp + fn) if (vp + fp + fn) else None,
            "precisao": vp / (vp + fp) if (vp + fp) else None,
            "revocacao": vp / (vp + fn) if (vp + fn) else None}


def _media(vals):
    vals = [v for v in vals if v is not None]
    return float(np.mean(vals)) if vals else None


def bootstrap(por_quadro: dict[str, dict], n: int, semente: int) -> dict:
    ids = sorted(por_quadro)
    saida = {}
    for m in METRICAS:
        vals = [por_quadro[q][m] for q in ids]
        valor = _media(vals)
        if valor is None or len(ids) < 2:
            saida[m] = {"valor": valor, "ic95": None}
            continue
        rng = np.random.default_rng(semente)
        amostras = []
        for _ in range(n):
            x = _media([vals[i] for i in rng.integers(0, len(ids), len(ids))])
            if x is not None:
                amostras.append(x)
        saida[m] = {"valor": valor, "ic95": [float(np.percentile(amostras, 2.5)), float(np.percentile(amostras, 97.5))]}
    return saida


def predicao_por_quadro(projeto: Projeto, execucao: str, propostas: list[dict]) -> dict[str, np.ndarray]:
    saida: dict[str, np.ndarray] = {}
    for p in propostas:
        m = mascara_proposta(projeto, execucao, p)
        saida[p["quadro"]] = saida[p["quadro"]] | m if p["quadro"] in saida else m
    return saida


def coluna(projeto: Projeto, execucao: str, refs: dict[str, dict], cfg_aval: dict) -> dict:
    reg, prop = carregar_execucao(projeto, execucao)
    cobertos = set(reg["quadros"])
    fora = sorted(set(refs) - cobertos)
    if fora:
        raise ErroValidacao(f"a execução '{execucao}' não cobre {len(fora)} quadros com referência (ex.: {fora[0]}); "
                            "segmente esses quadros com a mesma configuração")
    pred = predicao_por_quadro(projeto, execucao, prop["propostas"])
    por_quadro, perdidas = {}, []
    for q, r in sorted(refs.items()):
        if q not in pred:
            perdidas.append(q)
            m = metricas_quadro(np.zeros(r["mascara"].shape, bool), r["mascara"])
            m["iou"] = 0.0 if (r["mascara"] == 1).any() else m["iou"]
        else:
            m = metricas_quadro(pred[q], r["mascara"])
        por_quadro[q] = {k: (None if v is None else round(v, 6)) for k, v in m.items()}
    b = bootstrap(por_quadro, int(cfg_aval["bootstrap"]["n"]), int(cfg_aval["bootstrap"]["semente"]))
    return {"execucao": execucao, "n_quadros": len(por_quadro), "perdidas": perdidas, **b, "por_quadro": por_quadro}


def teto_anotadores(principal: dict[str, dict], dupla: dict[str, dict]) -> dict | None:
    comuns = sorted(set(principal) & set(dupla))
    if not comuns:
        return None
    por_quadro = {}
    for q in comuns:
        a, b = principal[q]["mascara"], dupla[q]["mascara"]
        valido = (a != 2) & (b != 2)
        por_quadro[q] = metricas_quadro(b == 1, a, valido)["iou"]
    vals = [v for v in por_quadro.values() if v is not None]
    return {"n_quadros": len(comuns), "anotadores": sorted({principal[q]["anotador"] for q in comuns}
                                                          | {dupla[q]["anotador"] for q in comuns}),
            "iou": {"valor": float(np.mean(vals)) if vals else None,
                    "min": min(vals) if vals else None, "max": max(vals) if vals else None},
            "por_quadro": por_quadro}


def estabilidade_area(projeto: Projeto, execucao: str) -> dict:
    """Variação relativa da área aparente entre quadros consecutivos de cada original (R10)."""
    reg, prop = carregar_execucao(projeto, execucao)
    instantes = _instantes(projeto)
    area: dict[str, int] = {}
    for q, m in predicao_por_quadro(projeto, execucao, prop["propostas"]).items():
        area[q] = int(m.sum())
    por_original: dict[str, list[str]] = {}
    for q in reg["quadros"]:
        if q in instantes:
            por_original.setdefault(q.rsplit("_f", 1)[0], []).append(q)
    ids = set(listar_ids(projeto))
    saida = {}
    for orig, qs in sorted(por_original.items()):
        qs.sort(key=lambda q: instantes[q])
        if len(qs) < 2:
            continue
        rel = []
        for a, b in zip(qs, qs[1:]):
            A, B = area.get(a, 0), area.get(b, 0)
            if A > 0 and B > 0:
                rel.append(abs(B - A) / ((A + B) / 2))
        camera = "desconhecida"
        if orig in ids:
            v = valor_de(carregar_ficha(projeto, orig).get("camera_estavel"))
            camera = {True: "fixa", False: "movel"}.get(v, "desconhecida")
        saida[orig] = {"n_pares": len(rel), "camera": camera,
                       **({"mediana": float(np.median(rel)), "q1": float(np.percentile(rel, 25)),
                           "q3": float(np.percentile(rel, 75))} if rel else {"mediana": None, "q1": None, "q3": None})}
    return saida


def sem_referencia(propostas: list[dict], revisoes: dict) -> dict:
    grupos: dict[str, list[dict]] = {}
    for p in propostas:
        grupos.setdefault(status_efetivo(revisoes[p["id"]]), []).append(p["metricas"])
    return {st: {"n": len(ms), "componentes_media": float(np.mean([m["componentes"] for m in ms])),
                 "fracao_fora_media": float(np.mean([m["fracao_fora"] for m in ms])),
                 "fracao_imagem_media": float(np.mean([m["fracao_imagem"] for m in ms]))}
            for st, ms in sorted(grupos.items())}


def proxima_consulta(projeto: Projeto, execucao: str) -> int:
    base = projeto.avaliacoes_sam / execucao
    feitas = [int(p.name.removeprefix("consulta-")) for p in base.glob("consulta-*") if p.is_dir()]
    return max(feitas, default=0) + 1


def avaliar(projeto: Projeto, exec_ref: str | None = None, exec_det: str | None = None, ajuste: bool = False):
    """Consulta da P2. Sem máscaras de referência na avaliação (versão sem referências, decisão de
    2026-12-06), as colunas com IoU ficam vazias e a P2 se apoia na revisão, nas métricas sem referência
    e na estabilidade da área."""
    if not exec_ref and not exec_det:
        raise ErroValidacao("informe ao menos uma execução (caixas de referência ou do detector)")
    cfg = None
    if exec_ref:
        reg_ref, _ = carregar_execucao(projeto, exec_ref)
        if reg_ref["fonte"]["tipo"] != "referencia":
            raise ErroValidacao(f"'{exec_ref}' não usa caixas de referência")
        cfg = reg_ref["configuracao"]
    if exec_det:
        reg_det, _ = carregar_execucao(projeto, exec_det)
        if cfg is not None and reg_det["configuracao"] != cfg:
            raise ErroValidacao("as duas execuções usam configurações diferentes; segmente as duas com a mesma")
        if reg_det["fonte"]["tipo"] != "detector":
            raise ErroValidacao(f"'{exec_det}' não usa caixas do detector")
        cfg = reg_det["configuracao"]
    if ajuste and not exec_ref:
        raise ErroValidacao("o ajuste usa uma execução com caixas de referência")
    funcao = "ajuste" if ajuste else "avaliacao"
    fixado = cfg["selecao"]["fixado_em"]
    if not ajuste and not fixado:
        raise ErroValidacao("selecao.fixado_em vazio na configuração das execuções: fixe o critério no ajuste, "
                            "grave a data e segmente de novo antes de consultar a avaliação (FR-020)")
    refs = carregar_referencias(projeto, funcao)
    if not refs and ajuste:
        raise ErroValidacao(f"sem máscaras de referência de '{funcao}'; importe com 'sam importar-referencias'")
    por_fonte = {}
    if refs and exec_ref:
        por_fonte["referencia"] = coluna(projeto, exec_ref, refs, cfg["avaliacao"])
    if refs and exec_det:
        por_fonte["detector"] = coluna(projeto, exec_det, refs, cfg["avaliacao"])
    principal = exec_det or exec_ref
    _, prop = carregar_execucao(projeto, principal)
    rev = carregar_revisao(projeto, principal)
    teto = None if ajuste or not refs else teto_anotadores(refs, carregar_referencias(projeto, "dupla"))
    if refs:
        incerta = float(np.mean([r["fracao_incerta"] for r in refs.values()]))
        avisos = [f"{len(refs)} quadros com referência; intervalos largos",
                  f"fração média de pixels 'incerto' nas referências: {incerta:.3f} (fora das métricas)",
                  "métricas sobre as máscaras automáticas (antes da revisão), união das propostas de cada quadro"]
    else:
        avisos = ["sem máscaras de referência (decisão do grupo de 2026-12-06): IoU, precisão e revocação não "
                  "foram medidos; a P2 avalia a consistência pela revisão humana, pelas métricas sem referência "
                  "e pela estabilidade da área, e não a exatidão do contorno"]
    if not ajuste:
        avisos.append("teste com um único vídeo de pirotecnia noturna, câmera na mão (spec 001)")
        if refs and teto is None:
            avisos.append("sem a anotação em dobro: o teto entre anotadores não foi medido")
    if refs and not exec_det:
        avisos.append("sem a coluna do detector (só caixas de referência)")
    met = {"consulta": None if ajuste else proxima_consulta(projeto, principal), "data": iso_utc(agora_utc()),
           "fixado_em": fixado, "funcao": funcao, "por_fonte": por_fonte, "teto_anotadores": teto,
           "revisao": resumo(prop["propostas"], rev), "sem_referencia": sem_referencia(prop["propostas"], rev),
           "estabilidade_area": estabilidade_area(projeto, principal), "avisos": avisos,
           "configuracao": cfg}
    problemas = schemas.erros("metricas_sam", met)
    if problemas:
        raise ErroValidacao("métricas inválidas", problemas)
    if ajuste:
        caminho = projeto.avaliacoes_sam / exec_ref / f"ajuste_{date.today().strftime('%Y%m%d')}.json"
    else:
        caminho = projeto.avaliacoes_sam / principal / f"consulta-{met['consulta']}" / "metricas.json"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(met, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return met, caminho

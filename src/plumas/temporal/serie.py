"""Série temporal, deslocamento aparente e resumo da P3 (spec 004, US2; FR-008–FR-011; research R7).

Convenções (Princípio III): medidas aparentes na imagem; origem no canto superior esquerdo, x para a
direita e y para baixo. ``Δc_t = c_{t+1} − c_t`` só entre quadros consecutivos associados; nenhum valor
é preenchido em lacunas nem através de quebras. A direção é a "de tela": ``atan2(−Δy, Δx)``, 0° para a
direita, 90° para cima, em (−180°, 180°]. A orientação é periódica de 180°.
"""

import csv
import json
import math
from statistics import median

import numpy as np

from .. import schemas
from ..config import Projeto
from ..erros import ErroValidacao
from ..fichas import carregar_ficha, usos_permitidos
from ..segmentacao.atributos import COLUNAS, CONVENCOES
from ..segmentacao.execucao import carregar_execucao
from ..segmentacao.propagacao import quadros_da_sequencia
from .associacao import associar, trechos
from .mascaras import mascaras_utilizaveis

ATRIBUTOS = [c for c in COLUNAS if c.endswith("_aparente")] + ["componentes", "truncada", "pequena", "fundida",
                                                              "vazamento"]

COLUNAS_SERIE = {"quadro": "id do quadro extraído", "instante_s": "tempo relativo ao início do vídeo (s); sem UTC",
                 "pluma": "trecho contínuo da pluma acompanhada (p1, p2…); vazio em lacunas",
                 **{c: COLUNAS[c] for c in ATRIBUTOS},
                 "lacuna": "motivo da lacuna (pendente, rejeitada, mascara_vazia, objeto_perdido) ou vazio"}

COLUNAS_ASSOCIACOES = {"quadro_a": "quadro t", "quadro_b": "quadro t+1",
                       "iou_mascaras": "IoU das máscaras utilizáveis (fração)",
                       "distancia_centroides_px_aparente": "distância entre centroides (px aparente)",
                       "resultado": "associada, quebra (IoU abaixo do limiar) ou lacuna"}

COLUNAS_DESLOCAMENTOS = {
    "quadro_a": "quadro t", "quadro_b": "quadro t+1", "dt_s": "intervalo real entre os instantes (s)",
    "dx_px_aparente": "Δx do centroide (px aparente; positivo para a direita)",
    "dy_px_aparente": "Δy do centroide (px aparente; positivo para baixo)",
    "modulo_px_aparente": "|Δc| (px aparente)",
    "direcao_graus_tela": "direção de Δc na tela (graus; 0° direita, 90° cima, (−180°, 180°])",
    "modulo_px_s_aparente": "|Δc| ÷ dt (px/s aparente)",
    "darea_px2_aparente": "Δárea (px² aparente)",
    "darea_relativa": "Δárea ÷ média das duas áreas (fração)",
    "dorientacao_graus": "Δorientação periódica de 180°, em (−90°, 90°] (graus)",
    "truncado": "1 se alguma das duas máscaras toca a borda da imagem"}


def delta_orientacao(o1: float, o2: float) -> float:
    d = (o2 - o1) % 180.0
    return d - 180.0 if d > 90.0 else d


def direcao_tela(dx: float, dy: float) -> float:
    a = math.degrees(math.atan2(-dy, dx))
    return 180.0 if a == -180.0 else a


def _quartis(v: list[float]) -> dict | None:
    if not v:
        return None
    q1, q2, q3 = np.percentile(v, [25, 50, 75])
    return {"n": len(v), "mediana": round(float(q2), 6), "q1": round(float(q1), 6), "q3": round(float(q3), 6)}


def _direcao_media(deslocs: list[dict]) -> dict | None:
    ang = [math.radians(d["direcao_graus_tela"]) for d in deslocs if d["modulo_px_aparente"] > 0]
    if not ang:
        return None
    c, s = sum(map(math.cos, ang)) / len(ang), sum(map(math.sin, ang)) / len(ang)
    return {"n": len(ang), "direcao_media_graus_tela": round(math.degrees(math.atan2(s, c)), 6),
            "comprimento_resultante": round(math.hypot(c, s), 6)}


def _num(v: str):
    if v in ("", None):
        return None
    try:
        return int(v)
    except ValueError:
        return float(v)


def limitacoes(projeto: Projeto, original: str) -> list[str]:
    ficha = carregar_ficha(projeto, original)
    _, bloqueios = usos_permitidos(ficha)
    saida = []
    if "P3" in bloqueios:
        saida.append(f"caráter exploratório: '{original}' não cumpre os requisitos da P3 (FR-005 da spec 001: "
                     + "; ".join(bloqueios["P3"]) + "); uso decidido pelo grupo em 2026-12-06")
    if ficha.get("pluma_cortada") is True or "topo_cortado" in (ficha.get("condicoes") or []):
        saida.append("topo da pluma cortado: quando a pluma sai pela borda, a área diminui e o centroide se "
                     "desloca artificialmente; pares com máscara truncada são relatados à parte")
    estavel = ficha.get("camera_estavel")
    if isinstance(estavel, dict) and estavel.get("incerteza"):
        saida.append(f"câmera: {estavel['incerteza']}; o deslocamento aparente mistura o movimento da câmera "
                     "com o da pluma")
    if "duas_plumas" in (ficha.get("condicoes") or []):
        saida.append("duas plumas na cena: só a pluma da caixa de partida é acompanhada; a outra fica fora "
                     "e, onde as duas se sobrepõem, a fronteira da máscara é incerta")
    if ficha.get("inicio_utc") in (None, "desconhecido"):
        saida.append("tempo relativo ao início do vídeo: o horário UTC é desconhecido")
    if ficha.get("autoria") != "grupo":
        saida.append("vídeo de terceiros, com autoria e licença desconhecidas")
    saida.append("medidas aparentes na imagem (px, px², px/s, graus), sem calibração: não são distâncias nem "
                 "velocidades físicas, nem direção de vento (Princípios III e IV)")
    saida.append("máscaras obtidas por propagação em vídeo a partir de uma única caixa e revisadas; a revisão "
                 "não mede a exatidão do contorno")
    return saida


def montar_serie(projeto: Projeto, execucao: str, cfg: dict, permitir_pendentes: bool = False) -> dict:
    reg, _ = carregar_execucao(projeto, execucao)
    if len(reg.get("originais", [])) != 1:
        raise ErroValidacao("a série temporal exige uma execução de uma única sequência")
    original = reg["originais"][0]
    pasta_attr = projeto.atributos / execucao
    if not (pasta_attr / "atributos.csv").exists():
        raise ErroValidacao(f"atributos de '{execucao}' não extraídos; rode 'plumas sam atributos'")
    mascaras, sem = mascaras_utilizaveis(projeto, execucao)
    pendentes = sorted(q for q, m in sem.items() if m == "pendente")
    if pendentes and not permitir_pendentes:
        raise ErroValidacao(f"{len(pendentes)} quadros com propostas pendentes de revisão (ex.: {pendentes[0]}); "
                            "revise ou use --permitir-pendentes para tratá-los como lacunas")
    linhas_attr: dict[str, dict] = {}
    with open(pasta_attr / "atributos.csv", encoding="utf-8") as f:
        for ln in csv.DictReader(f):
            if ln["quadro"] in linhas_attr:
                raise ErroValidacao(f"{ln['quadro']}: mais de uma máscara no quadro; a etapa 004 supõe uma pluma por cena")
            linhas_attr[ln["quadro"]] = ln
    sequencia = quadros_da_sequencia(projeto, original)
    ordem = [q["id"] for q in sequencia if q["id"] in set(reg["quadros"])]
    instante = {q["id"]: float(q["t_s"]) for q in sequencia}
    if set(linhas_attr) != set(mascaras):
        raise ErroValidacao("atributos desatualizados em relação à revisão; rode 'plumas sam atributos' de novo")
    centroides = {q: (float(linhas_attr[q]["centroide_x_px_aparente"]), float(linhas_attr[q]["centroide_y_px_aparente"]))
                  for q in mascaras}
    pares = associar(ordem, mascaras, centroides, float(cfg["associacao"]["iou_minimo"]))
    ids = trechos(ordem, pares, set(mascaras))

    serie = []
    for q in ordem:
        ln = {"quadro": q, "instante_s": instante[q], "pluma": ids.get(q)}
        a = linhas_attr.get(q)
        for c in ATRIBUTOS:
            ln[c] = _num(a[c]) if a else None
        ln["lacuna"] = None if a else sem.get(q, "mascara_vazia")
        serie.append(ln)
    por_q = {ln["quadro"]: ln for ln in serie}

    deslocs = []
    for p in pares:
        if p["resultado"] != "associada":
            continue
        a, b = por_q[p["quadro_a"]], por_q[p["quadro_b"]]
        dt = b["instante_s"] - a["instante_s"]
        if dt <= 0:
            raise ErroValidacao(f"instantes fora de ordem entre {a['quadro']} e {b['quadro']}")
        dx = b["centroide_x_px_aparente"] - a["centroide_x_px_aparente"]
        dy = b["centroide_y_px_aparente"] - a["centroide_y_px_aparente"]
        mod = math.hypot(dx, dy)
        a1, a2 = a["area_px2_aparente"], b["area_px2_aparente"]
        deslocs.append({"quadro_a": a["quadro"], "quadro_b": b["quadro"], "dt_s": round(dt, 6),
                        "dx_px_aparente": round(dx, 6), "dy_px_aparente": round(dy, 6),
                        "modulo_px_aparente": round(mod, 6), "direcao_graus_tela": round(direcao_tela(dx, dy), 6),
                        "modulo_px_s_aparente": round(mod / dt, 6), "darea_px2_aparente": a2 - a1,
                        "darea_relativa": round((a2 - a1) / ((a1 + a2) / 2), 6) if a1 + a2 else None,
                        "dorientacao_graus": round(delta_orientacao(a["orientacao_graus_aparente"],
                                                                    b["orientacao_graus_aparente"]), 6),
                        "truncado": int(bool(a["truncada"]) or bool(b["truncada"]))})

    # lacunas como trechos contíguos
    intervalos = [b - a for a, b in zip([instante[q] for q in ordem], [instante[q] for q in ordem][1:])]
    passo = median(intervalos) if intervalos else 0.0
    lacunas, atual = [], None
    for ln in serie:
        if ln["lacuna"]:
            if atual is None:
                atual = {"inicio": ln["quadro"], "fim": ln["quadro"], "n_quadros": 0, "motivos": set(),
                         "t0": ln["instante_s"]}
            atual["fim"], atual["t1"] = ln["quadro"], ln["instante_s"]
            atual["n_quadros"] += 1
            atual["motivos"].add(ln["lacuna"])
        elif atual is not None:
            lacunas.append(atual)
            atual = None
    if atual is not None:
        lacunas.append(atual)
    lacunas = [{"inicio": l["inicio"], "fim": l["fim"], "n_quadros": l["n_quadros"],
                "duracao_s": round(l["t1"] - l["t0"] + passo, 6), "motivos": sorted(l["motivos"])} for l in lacunas]

    def col(chave, so_inteiros=False):
        return [d[chave] for d in deslocs if d[chave] is not None and (not so_inteiros or not d["truncado"])]

    resumo = {
        "execucao": execucao, "original": original, "n_quadros": len(serie),
        "intervalo_nominal_s": round(passo, 6),
        "cobertura_temporal": round(len(mascaras) / len(serie), 6) if serie else 0.0,
        "n_com_mascara": len(mascaras), "lacunas": lacunas,
        "n_quebras": sum(p["resultado"] == "quebra" for p in pares), "n_trechos": len(set(ids.values())),
        "n_deslocamentos": len(deslocs), "n_deslocamentos_sem_truncada": sum(not d["truncado"] for d in deslocs),
        "iou_minimo": float(cfg["associacao"]["iou_minimo"]),
        "iou_consecutivos": _quartis([p["iou_mascaras"] for p in pares if p["iou_mascaras"] is not None]),
        "modulo_px_aparente": _quartis(col("modulo_px_aparente")),
        "modulo_px_aparente_sem_truncada": _quartis(col("modulo_px_aparente", True)),
        "modulo_px_s_aparente": _quartis(col("modulo_px_s_aparente")),
        "direcao": _direcao_media(deslocs),
        "darea_relativa": _quartis(col("darea_relativa")),
        "dorientacao_abs_graus": _quartis([abs(v) for v in col("dorientacao_graus")]),
        "deslocamento_total_px_aparente": None,
        "limitacoes": limitacoes(projeto, original)}
    com = [ln for ln in serie if not ln["lacuna"]]
    if len(com) >= 2:
        resumo["deslocamento_total_px_aparente"] = {
            "de": com[0]["quadro"], "ate": com[-1]["quadro"],
            "dx": round(com[-1]["centroide_x_px_aparente"] - com[0]["centroide_x_px_aparente"], 6),
            "dy": round(com[-1]["centroide_y_px_aparente"] - com[0]["centroide_y_px_aparente"], 6),
            "nota": "diferença entre o primeiro e o último quadro com máscara, não a soma dos Δc"}
    problemas = schemas.erros("serie_temporal", resumo)
    if problemas:
        raise ErroValidacao("resumo da série inválido", problemas)

    pasta = projeto.temporal / execucao
    pasta.mkdir(parents=True, exist_ok=True)
    arquivos = []
    for nome, colunas, linhas in (("serie.csv", COLUNAS_SERIE, serie), ("associacoes.csv", COLUNAS_ASSOCIACOES, pares),
                                  ("deslocamentos.csv", COLUNAS_DESLOCAMENTOS, deslocs)):
        caminho = pasta / nome
        with open(caminho, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(colunas))
            w.writeheader()
            for ln in linhas:
                w.writerow({k: _fmt(ln.get(k)) for k in colunas})
        arquivos.append(caminho)
    (pasta / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (pasta / "dicionario.json").write_text(json.dumps(
        {"execucao": execucao, "convencoes": CONVENCOES + " A direção de Δc é a de tela: atan2(−Δy, Δx), 0° para "
         "a direita e 90° para cima. Δorientação é periódica de 180°.",
         "serie.csv": COLUNAS_SERIE, "associacoes.csv": COLUNAS_ASSOCIACOES,
         "deslocamentos.csv": COLUNAS_DESLOCAMENTOS}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    arquivos += [pasta / "resumo.json", pasta / "dicionario.json"]
    return {"pasta": pasta, "arquivos": arquivos, "resumo": resumo, "serie": serie, "deslocamentos": deslocs,
            "associacoes": pares}


def _fmt(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, float):
        return round(v, 6)
    return v

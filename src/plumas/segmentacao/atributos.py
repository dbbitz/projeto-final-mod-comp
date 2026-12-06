"""Atributos aparentes das máscaras revisadas (spec 003, US3; FR-015–FR-018; research R11).

Só máscaras com status ``aceita`` ou ``corrigida`` (com a correção importada) geram linha; a máscara
corrigida prevalece. Todo quadro da execução sem linha aparece em ``lacunas.csv`` com o motivo, para a
etapa 004 não interpolar em silêncio (Princípio VII). Todas as medidas são aparentes: pixels ou fração
da imagem, nunca unidades físicas (Princípio III). Coordenadas de imagem são ``(x, y)``; ``(u, v)``
fica reservado ao vento.
"""

import csv
import json
import math

import numpy as np

from ..config import Projeto
from ..erros import IntegridadeViolada
from ..fichas import carregar_ficha, listar_ids, usos_permitidos
from ..integridade import sha256_arquivo
from ..quadros import carregar_manifesto
from .execucao import carregar_execucao, ler_mascara, mascara_proposta
from .propostas import componentes, marcas
from .revisao import carregar_revisao, status_efetivo

CONVENCOES = (
    "Medidas aparentes, sem unidade física (Princípio III). Origem no canto superior esquerdo, x para a "
    "direita e y para baixo; o centro do pixel (coluna c, linha l) é (c + 0,5, l + 0,5). Largura e altura "
    "são as do retângulo alinhado aos eixos que envolve a máscara. A orientação é a do eixo principal pelos "
    "momentos centrais de segunda ordem, em graus no intervalo (−90°, 90°], medida a partir do eixo x; "
    "como y aponta para baixo, ângulo positivo gira no sentido horário na tela. (u, v) é reservado ao "
    "vento do ERA5 e não aparece aqui.")

COLUNAS = {
    "quadro": "id do quadro extraído",
    "original": "id do original (spec 001)",
    "instante_s": "instante do quadro no vídeo (s); vazio para imagens",
    "proposta": "id da proposta (<quadro>-c<k>)",
    "execucao": "execução de segmentação",
    "origem_mascara": "proposta (automática, aceita) ou corrigida (desenhada no CVAT)",
    "status": "status da revisão (aceita ou corrigida)",
    "area_px2_aparente": "área aparente: número de pixels da máscara (px²)",
    "area_fracao_aparente": "área aparente ÷ área do quadro (fração)",
    "largura_px_aparente": "largura aparente do retângulo envolvente (px)",
    "altura_px_aparente": "altura aparente do retângulo envolvente (px)",
    "largura_fracao_aparente": "largura aparente ÷ largura do quadro (fração)",
    "altura_fracao_aparente": "altura aparente ÷ altura do quadro (fração)",
    "razao_aspecto_aparente": "largura ÷ altura aparentes (adimensional)",
    "centroide_x_px_aparente": "x do centroide aparente (px, origem à esquerda)",
    "centroide_y_px_aparente": "y do centroide aparente (px, origem no topo, para baixo)",
    "centroide_x_fracao_aparente": "x do centroide ÷ largura do quadro (fração)",
    "centroide_y_fracao_aparente": "y do centroide ÷ altura do quadro (fração)",
    "orientacao_graus_aparente": "orientação aparente do eixo principal, (−90°, 90°] a partir do eixo x (graus)",
    "componentes": "número de componentes conexas (vizinhança 8)",
    "truncada": "1 se a máscara toca a borda do quadro (área, altura e centroide subestimados)",
    "pequena": "1 se o menor lado da caixa < limiar de pluma pequena",
    "fundida": "1 se a caixa cobre plumas de mais de uma fonte",
    "vazamento": "1 se a fração da máscara fora da caixa passa do limiar",
    "usos_permitidos": "usos permitidos do original pela validação da spec 001, separados por ';'",
}
COLUNAS_LACUNAS = ("quadro", "original", "instante_s", "motivo")


def atributos_mascara(m: np.ndarray) -> dict:
    """Medidas aparentes de uma máscara não vazia (px e graus)."""
    h, w = m.shape
    ys, xs = np.nonzero(m)
    x, y = xs + 0.5, ys + 0.5
    cx, cy = float(x.mean()), float(y.mean())
    mu20, mu02 = float(((x - cx) ** 2).mean()), float(((y - cy) ** 2).mean())
    mu11 = float(((x - cx) * (y - cy)).mean())
    theta = math.degrees(0.5 * math.atan2(2 * mu11, mu20 - mu02))
    if theta <= -90:
        theta += 180
    largura, altura = int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)
    area = int(m.sum())
    return {"area_px2_aparente": area, "area_fracao_aparente": area / (w * h),
            "largura_px_aparente": largura, "altura_px_aparente": altura,
            "largura_fracao_aparente": largura / w, "altura_fracao_aparente": altura / h,
            "razao_aspecto_aparente": largura / altura,
            "centroide_x_px_aparente": cx, "centroide_y_px_aparente": cy,
            "centroide_x_fracao_aparente": cx / w, "centroide_y_fracao_aparente": cy / h,
            "orientacao_graus_aparente": theta, "componentes": componentes(m)}


def _instantes(projeto: Projeto) -> dict[str, float]:
    taxa = float(projeto.config["extracao"]["taxa_quadros"])
    saida = {}
    for id_ in listar_ids(projeto):
        try:
            m = carregar_manifesto(projeto, id_, taxa)
        except Exception:  # noqa: BLE001  (original sem quadros extraídos)
            continue
        saida.update({q["id"]: q["t_s"] for q in m["quadros"]})
    return saida


def _usos(projeto: Projeto, originais: set[str]) -> dict[str, str]:
    ids = set(listar_ids(projeto))
    return {o: (";".join(usos_permitidos(carregar_ficha(projeto, o))[0]) if o in ids else "") for o in originais}


def _fmt(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, float):
        return round(v, 6)
    return "" if v is None else v


def _nao_anotados(projeto: Projeto, reg: dict, instantes: dict) -> list[dict]:
    """Quadros do lote de referência que ficaram fora da execução por não estarem revisados (SC-009)."""
    fonte = reg.get("fonte", {})
    if fonte.get("tipo") != "referencia":
        return []
    arq = projeto.annotations / fonte["nome"].removeprefix("ref-") / "atributos.json"
    if not arq.exists():
        return []
    dados = json.loads(arq.read_text(encoding="utf-8"))
    dentro = set(reg["quadros"])
    return [{"quadro": q, "original": q.rsplit("_f", 1)[0], "instante_s": instantes.get(q), "motivo": "nao_anotado"}
            for q, d in sorted(dados["quadros"].items()) if d["estado"] != "revisado" and q not in dentro]


def extrair(projeto: Projeto, execucao: str) -> dict:
    reg, prop = carregar_execucao(projeto, execucao)
    rev = carregar_revisao(projeto, execucao)
    cfg = reg["configuracao"]
    instantes = _instantes(projeto)
    originais = {p["original"] for p in prop["propostas"]} | set(reg.get("originais", []))
    usos = _usos(projeto, originais)
    original_de = {p["quadro"]: p["original"] for p in prop["propostas"]}
    linhas, com_linha, status_por_quadro = [], set(), {}
    for p in prop["propostas"]:
        st = status_efetivo(rev[p["id"]])
        status_por_quadro.setdefault(p["quadro"], []).append(st)
        if st not in ("aceita", "corrigida"):
            continue
        if st == "corrigida":
            c = rev[p["id"]]["correcao"]
            caminho = projeto.masks / execucao / c["arquivo"]
            if sha256_arquivo(caminho) != c["sha256"]:
                raise IntegridadeViolada(caminho, c["sha256"], sha256_arquivo(caminho))
            m, origem = ler_mascara(caminho), "corrigida"
        else:
            m, origem = mascara_proposta(projeto, execucao, p), "proposta"
        if not m.any():
            status_por_quadro[p["quadro"]][-1] = "vazia"
            continue
        mk = marcas(m, p["caixa_xyxy_px"], cfg["alertas"], "fundida" in p["marcas"], False)
        linhas.append({"quadro": p["quadro"], "original": p["original"], "instante_s": instantes.get(p["quadro"]),
                       "proposta": p["id"], "execucao": execucao, "origem_mascara": origem, "status": st,
                       **atributos_mascara(m), **{k: k in mk for k in ("truncada", "pequena", "fundida", "vazamento")},
                       "usos_permitidos": usos.get(p["original"], "")})
        com_linha.add(p["quadro"])
    motivo_execucao = {lc["quadro"]: lc["motivo"] for lc in prop["lacunas"]}
    lacunas = []
    for q in reg["quadros"]:
        if q in com_linha:
            continue
        sts = status_por_quadro.get(q, [])
        if q in motivo_execucao:
            motivo = motivo_execucao[q]
        elif not sts:
            motivo = "sem_deteccao"
        elif "pendente" in sts:
            motivo = "pendente"
        elif "vazia" in sts and "rejeitada" not in sts:
            motivo = "mascara_vazia"
        else:
            motivo = "rejeitada"
        orig = original_de.get(q) or q.rsplit("_f", 1)[0]
        lacunas.append({"quadro": q, "original": orig, "instante_s": instantes.get(q), "motivo": motivo})
    lacunas += _nao_anotados(projeto, reg, instantes)
    lacunas.sort(key=lambda ln: ln["quadro"])
    pasta = projeto.atributos / execucao
    pasta.mkdir(parents=True, exist_ok=True)
    with open(pasta / "atributos.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(COLUNAS))
        w.writeheader()
        w.writerows({k: _fmt(v) for k, v in ln.items()} for ln in linhas)
    with open(pasta / "lacunas.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(COLUNAS_LACUNAS))
        w.writeheader()
        w.writerows({k: _fmt(v) for k, v in ln.items()} for ln in lacunas)
    (pasta / "dicionario.json").write_text(json.dumps(
        {"execucao": execucao, "convencoes": CONVENCOES, "colunas": COLUNAS,
         "lacunas": {"motivos": {"sem_deteccao": "nenhuma caixa acima do limiar",
                                 "pendente": "proposta ainda não revisada (ou corrigida sem máscara importada)",
                                 "rejeitada": "todas as propostas do quadro rejeitadas",
                                 "mascara_vazia": "máscara revisada sem nenhum pixel",
                                 "objeto_perdido": "a propagação em vídeo não devolveu o objeto (spec 004)",
                                 "nao_anotado": "quadro do lote de referência sem anotação revisada (sem caixa para o SAM)"}}},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pendentes = sum(1 for p in prop["propostas"] if status_efetivo(rev[p["id"]]) == "pendente")
    return {"pasta": pasta, "arquivos": [pasta / "atributos.csv", pasta / "lacunas.csv", pasta / "dicionario.json"],
            "n_linhas": len(linhas), "n_lacunas": len(lacunas), "pendentes": pendentes}

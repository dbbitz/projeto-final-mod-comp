"""Execução da segmentação: fontes de caixas, identificador, segmentação quadro a quadro e
gravação versionada (spec 003, US1; FR-002, FR-003, FR-007a, FR-008, FR-010; research R6, R7).

Versionado em ``data/masks/<execucao>/``: ``execucao.json``, ``propostas.json``, máscaras finais em
PNG de 1 bit e ``revisao.yaml``. As hipóteses e a máscara refinada (antes do pós-processamento) vão
para ``data/derived/sam/<execucao>/intermediarias/``, regeneráveis porque a segmentação é
determinística. Execuções existentes nunca são sobrescritas.
"""

import hashlib
import json
import shutil
import time
from pathlib import Path

import numpy as np
from PIL import Image

from .. import schemas
from ..config import Projeto
from ..detector.comum import hash8, indice_imagens, item_do_quadro, json_canonico, subconjunto_por_item
from ..divisao import carregar_divisao, versoes_existentes
from ..erros import ErroValidacao
from ..integridade import sha256_arquivo
from .propostas import propor
from .revisao import gravar_revisao_inicial

# ---------------------------------------------------------------- fontes de caixas


def divisao_final_recente(projeto: Projeto) -> dict:
    finais = [v for v, _ in versoes_existentes(projeto) if carregar_divisao(projeto, v)["estado"] == "final"]
    if not finais:
        raise ErroValidacao("não há divisão final")
    return carregar_divisao(projeto, finais[-1])


def caixas_detector(projeto: Projeto, versao: str) -> dict:
    """Caixas acima do limiar das previsões versionadas da spec 002 (todos os quadros extraídos)."""
    pasta = projeto.predictions / versao
    arquivos = sorted(pasta.glob("*.json"))
    if not arquivos:
        raise ErroValidacao(f"sem previsões de '{versao}' em {projeto.relativo(pasta)}; rode "
                            "'plumas detector prever'")
    quadros, limiar, divisao, hashes = {}, None, None, {}
    for arq in arquivos:
        d = json.loads(arq.read_text(encoding="utf-8"))
        hashes[d["original"]] = sha256_arquivo(arq)
        limiar, divisao = d["limiar_operacional"], d["divisao"]
        for q in d["quadros"]:
            quadros[q["id"]] = {
                "original": d["original"], "subconjunto": q["subconjunto"],
                "dentro_da_amostra": q["dentro_da_amostra"],
                "caixas": [{"xyxy": c["xyxy_px"], "escore": c["escore"], "fundida": False, "tipo_visual": None}
                           for c in q["caixas"] if c["acima_do_limiar"]]}
    return {"tipo": "detector", "nome": versao, "limiar": limiar, "divisao": divisao,
            "sha256": hashlib.sha256(json_canonico(hashes).encode()).hexdigest(), "quadros": quadros}


def caixas_referencia(projeto: Projeto, lote: str) -> dict:
    """Caixas de um lote de anotação validado (só quadros com a tag ``revisado``)."""
    from ..detector.comum import carregar_lote_validado

    dados = carregar_lote_validado(projeto, lote)
    divisao = divisao_final_recente(projeto)
    sub = subconjunto_por_item(divisao)
    quadros = {}
    for qid, q in sorted(dados["quadros"].items()):
        if q["estado"] != "revisado":
            continue
        s = sub.get(item_do_quadro(qid), "fora_da_divisao")
        quadros[qid] = {
            "original": item_do_quadro(qid), "subconjunto": s, "dentro_da_amostra": s in ("treino", "validacao"),
            "caixas": [{"xyxy": [c["px"]["xtl"], c["px"]["ytl"], c["px"]["xbr"], c["px"]["ybr"]], "escore": None,
                        "fundida": c.get("fundida") == "sim", "tipo_visual": c.get("tipo_visual")}
                       for c in q["caixas"]]}
    if not quadros:
        raise ErroValidacao(f"o lote '{lote}' não tem quadros revisados")
    arq = projeto.annotations / lote / "atributos.json"
    return {"tipo": "referencia", "nome": f"ref-{lote}", "limiar": None, "divisao": divisao["versao"],
            "sha256": sha256_arquivo(arq), "quadros": quadros}


def id_execucao(fonte: dict, cfg: dict, sha_modelo: str, quadros: list[str]) -> str:
    caixas = {q: fonte["quadros"][q]["caixas"] for q in quadros}
    return f"{fonte['nome']}-{hash8({'configuracao': cfg, 'modelo': sha_modelo, 'caixas': caixas})}"


# ---------------------------------------------------------------- E/S de máscaras


def gravar_mascara(m: np.ndarray, caminho: Path) -> str:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.asarray(m, bool)).save(caminho, format="PNG")
    return sha256_arquivo(caminho)


def ler_mascara(caminho: Path) -> np.ndarray:
    with Image.open(caminho) as im:
        return np.asarray(im.convert("L")) > 0


def pasta_execucao(projeto: Projeto, execucao: str) -> Path:
    p = projeto.masks / execucao
    if not (p / "execucao.json").exists():
        raise ErroValidacao(f"execução de segmentação '{execucao}' não encontrada")
    return p


def carregar_execucao(projeto: Projeto, execucao: str) -> tuple[dict, dict]:
    p = pasta_execucao(projeto, execucao)
    return (json.loads((p / "execucao.json").read_text(encoding="utf-8")),
            json.loads((p / "propostas.json").read_text(encoding="utf-8")))


def mascara_proposta(projeto: Projeto, execucao: str, proposta: dict) -> np.ndarray:
    return ler_mascara(projeto.masks / execucao / proposta["mascara"]["arquivo"])


# ---------------------------------------------------------------- segmentar


def segmentar(projeto: Projeto, cfg: dict, fonte: dict, originais: list[str] | None = None,
              segmentador=None) -> dict:
    """Segmenta todas as caixas da fonte (FR-007a) e grava a execução; reaproveita uma existente."""
    from ..detector.comum import ambiente

    quadros = sorted(q for q, d in fonte["quadros"].items() if not originais or d["original"] in originais)
    if not quadros:
        raise ErroValidacao(f"nenhum quadro da fonte '{fonte['nome']}' para os originais {originais}")
    sha_modelo = segmentador.identificador if segmentador is not None else cfg["modelo"]["sha256"]
    execucao = id_execucao(fonte, cfg, sha_modelo, quadros)
    pasta = projeto.masks / execucao
    if (pasta / "execucao.json").exists():
        reg = json.loads((pasta / "execucao.json").read_text(encoding="utf-8"))
        return {**reg, "reutilizada": True}
    if segmentador is None:
        from .modelo import carregar_segmentador

        segmentador = carregar_segmentador(projeto, cfg)
    imagens = indice_imagens(projeto)
    faltando = [q for q in quadros if q not in imagens]
    if faltando:
        raise ErroValidacao(f"{len(faltando)} quadros sem imagem extraída (ex.: {faltando[0]}); rode 'plumas extrair'")
    inter = projeto.sam_derivados / execucao / "intermediarias"
    tmp = pasta.with_name(f".{execucao}.gravando")
    if tmp.exists():
        shutil.rmtree(tmp)
    inicio = time.monotonic()
    propostas, lacunas = [], []
    try:
        (tmp / "mascaras").mkdir(parents=True)
        for qid in quadros:
            d = fonte["quadros"][qid]
            if not d["caixas"]:
                lacunas.append({"quadro": qid, "motivo": "sem_deteccao"})
                continue
            with Image.open(imagens[qid].caminho) as im:
                img = np.asarray(im.convert("RGB"))
            features = segmentador.embedding(img)
            caixas = sorted(d["caixas"], key=lambda c: -(c["escore"] if c["escore"] is not None else 0))
            for k, c in enumerate(caixas):
                pid = f"{qid}-c{k}"
                p = propor(segmentador, features, c["xyxy"], cfg, fundida=c["fundida"])
                arq = f"mascaras/{pid}.png"
                sha = gravar_mascara(p["mascaras"]["final"], tmp / arq)
                for i, h in enumerate(p["mascaras"]["hipoteses"]):
                    gravar_mascara(h, inter / f"{pid}_h{i}.png")
                gravar_mascara(p["mascaras"]["refinada"], inter / f"{pid}_refinada.png")
                propostas.append({
                    "id": pid, "quadro": qid, "original": d["original"], "subconjunto": d["subconjunto"],
                    "dentro_da_amostra": d["dentro_da_amostra"],
                    "caixa_xyxy_px": [round(float(v), 2) for v in c["xyxy"]], "escore_caixa": c["escore"],
                    "tipo_visual": c["tipo_visual"], "largura": int(img.shape[1]), "altura": int(img.shape[0]),
                    **{k2: p[k2] for k2 in ("hipoteses", "escolhida", "maior_escore", "motivo", "metricas", "marcas")},
                    "mascara": {"arquivo": arq, "sha256": sha}})
            del features
        dados = {"execucao": execucao, "propostas": propostas, "lacunas": lacunas}
        problemas = schemas.erros("propostas", dados)
        if problemas:
            raise ErroValidacao("propostas inválidas", problemas)
        (tmp / "propostas.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        threads = int(cfg["threads"])
        reg = {"execucao": execucao, "estado": "concluida",
               "fonte": {k: fonte[k] for k in ("tipo", "nome", "sha256", "limiar", "divisao")},
               "modelo": {"nome": cfg["modelo"]["nome"], "sha256": sha_modelo},
               "configuracao": cfg, "originais": sorted({fonte["quadros"][q]["original"] for q in quadros}),
               "ambiente": ambiente(projeto, threads), "quadros": quadros,
               "n_propostas": len(propostas), "n_lacunas": len(lacunas),
               "duracao_s": round(time.monotonic() - inicio, 1)}
        problemas = schemas.erros("execucao_sam", reg)
        if problemas:
            raise ErroValidacao("registro da execução inválido", problemas)
        (tmp / "execucao.json").write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        gravar_revisao_inicial(tmp, execucao, [p["id"] for p in propostas])
        tmp.rename(pasta)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return {**reg, "reutilizada": False,
            "alertas": sum(1 for p in propostas if set(p["marcas"]) & {"vazia", "vazamento", "criterio_fallback"})}

"""Máscaras de referência para a P2: sorteio dos quadros e importação dos lotes anotados no CVAT
(spec 003, US4; FR-019, FR-019a, FR-020; research R9).

Classes por pixel: 0 = fundo, 1 = pluma, 2 = incerto (franja sem limite objetivo, fora das métricas).
O CVAT exporta uma classe por pixel (a da forma de cima); o guia de anotação manda desenhar
``incerto`` por cima de ``pluma``.
"""

import shutil
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

from .. import schemas
from ..config import Projeto
from ..detector.comum import indice_imagens, subconjunto_por_item
from ..erros import ErroValidacao
from ..integridade import sha256_arquivo
from ..registro import agora_utc, iso_utc
from .execucao import divisao_final_recente
from .revisao import ler_zip_mascaras

FUNCOES = ("ajuste", "avaliacao", "dupla")
SUBCONJUNTOS = {"ajuste": ("treino", "validacao"), "avaliacao": ("teste",), "dupla": ("teste",)}


def caminho_sorteio(projeto: Projeto) -> Path:
    return projeto.mascaras_ref / "sorteio.yaml"


def carregar_sorteio(projeto: Projeto) -> dict:
    p = caminho_sorteio(projeto)
    if not p.exists():
        raise ErroValidacao("sem sorteio dos quadros de referência; rode 'plumas sam importar-referencias --sortear'")
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def sortear(projeto: Projeto, cfg: dict) -> dict:
    """10 quadros de ajuste (treino e validação, sequências diferentes em rodízio), todos os quadros
    do teste do projeto como avaliação e 5 deles para a anotação em dobro."""
    if caminho_sorteio(projeto).exists():
        raise ErroValidacao("o sorteio já existe e não é refeito (os quadros já podem estar anotados)")
    av = cfg["avaliacao"]
    divisao = divisao_final_recente(projeto)
    sub = subconjunto_por_item(divisao)
    imagens = {q: im for q, im in indice_imagens(projeto, so_selecionados=True).items() if im.origem == "projeto"}
    rng = np.random.default_rng(int(av["semente_sorteio"]))
    por_original: dict[str, list[str]] = {}
    for q, im in sorted(imagens.items()):
        if sub.get(im.item) in SUBCONJUNTOS["ajuste"]:
            por_original.setdefault(im.item, []).append(q)
    originais = sorted(por_original)
    rng.shuffle(originais)
    filas = {o: list(rng.permutation(sorted(por_original[o]))) for o in originais}
    ajuste: list[str] = []
    while len(ajuste) < int(av["n_ajuste"]) and any(filas.values()):
        for o in originais:
            if filas[o] and len(ajuste) < int(av["n_ajuste"]):
                ajuste.append(str(filas[o].pop(0)))
    avaliacao = sorted(q for q, im in imagens.items() if sub.get(im.item) == "teste")
    if not avaliacao:
        raise ErroValidacao("nenhum quadro do projeto no teste da divisão final")
    n_dupla = min(int(av["n_dupla"]), len(avaliacao))
    dupla = sorted(str(q) for q in rng.choice(avaliacao, n_dupla, replace=False))
    dados = {"semente": int(av["semente_sorteio"]), "data": iso_utc(agora_utc()), "divisao": divisao["versao"],
             "avisos": ([f"só {len(ajuste)} quadros disponíveis para o ajuste"] if len(ajuste) < int(av["n_ajuste"]) else []),
             "ajuste": sorted(ajuste), "avaliacao": avaliacao, "dupla": dupla}
    caminho_sorteio(projeto).parent.mkdir(parents=True, exist_ok=True)
    caminho_sorteio(projeto).write_text(
        "# Quadros sorteados para as máscaras de referência (spec 003, FR-019a). Não edite: faça o commit\n"
        "# antes de anotar. 'dupla' é anotada por outro integrante, sem ver a primeira referência.\n"
        + yaml.safe_dump(dados, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return dados


def importar_lote(projeto: Projeto, zip_path, lote: str, funcao: str, anotador: str) -> dict:
    if funcao not in FUNCOES:
        raise ErroValidacao(f"função desconhecida: {funcao}")
    sorteio = carregar_sorteio(projeto)
    base = projeto.mascaras_ref / lote
    if base.exists():
        raise ErroValidacao(f"o lote '{lote}' já existe; lotes não são sobrescritos")
    lm, quadros = ler_zip_mascaras(Path(zip_path))
    if "pluma" not in lm:
        raise ErroValidacao("o labelmap do zip não tem o rótulo 'pluma'")
    sub = subconjunto_por_item(divisao_final_recente(projeto))
    imagens = indice_imagens(projeto)
    permitidos = set(sorteio[funcao])
    problemas = []
    for qid in sorted(quadros):
        im = imagens.get(qid)
        if im is None:
            problemas.append(f"{qid}: quadro inexistente")
        elif sub.get(im.item) not in SUBCONJUNTOS[funcao]:
            problemas.append(f"{qid}: está em '{sub.get(im.item)}', mas a função '{funcao}' só aceita "
                             f"{'/'.join(SUBCONJUNTOS[funcao])} (FR-020)")
        elif qid not in permitidos:
            problemas.append(f"{qid}: fora da lista sorteada para '{funcao}' (sorteio.yaml)")
        else:
            with Image.open(im.caminho) as f:
                if (f.height, f.width) != tuple(quadros[qid]["forma"]):
                    problemas.append(f"{qid}: máscara {quadros[qid]['forma']} difere do quadro {(f.height, f.width)}")
    if not quadros:
        problemas.append("o zip não tem máscaras (SegmentationClass/*.png)")
    if problemas:
        raise ErroValidacao(f"lote '{lote}' recusado", problemas)
    tmp = base.with_name(f".{lote}.importando")
    if tmp.exists():
        shutil.rmtree(tmp)
    try:
        tmp.mkdir(parents=True)
        registro = {}
        for qid, d in sorted(quadros.items()):
            arr = np.zeros(d["forma"], np.uint8)
            arr[d["rotulos"]["pluma"]] = 1
            if "incerto" in d["rotulos"]:
                arr[d["rotulos"]["incerto"]] = 2
            Image.fromarray(arr, mode="L").save(tmp / f"{qid}.png")
            registro[qid] = {"arquivo": f"{qid}.png", "sha256": sha256_arquivo(tmp / f"{qid}.png"),
                             "fracao_incerta": round(float((arr == 2).mean()), 6)}
        dados = {"lote": lote, "funcao": funcao, "anotador": anotador, "importado_em": iso_utc(agora_utc()),
                 "origem_zip_sha256": sha256_arquivo(zip_path), "formato": "segmentation_mask_1.1",
                 "classes": {0: "fundo", 1: "pluma", 2: "incerto"}, "quadros": registro}
        problemas = schemas.erros("lote_mascaras", dados)
        if problemas:
            raise ErroValidacao("lote.yaml inválido", problemas)
        (tmp / "lote.yaml").write_text(yaml.safe_dump(dados, allow_unicode=True, sort_keys=False), encoding="utf-8")
        tmp.rename(base)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return dados


def carregar_referencias(projeto: Projeto, funcao: str) -> dict[str, dict]:
    """Referências de uma função: id do quadro → {"mascara" (0/1/2), "lote", "anotador", "fracao_incerta"}."""
    saida = {}
    if not projeto.mascaras_ref.exists():
        return saida
    for lote_yaml in sorted(projeto.mascaras_ref.glob("*/lote.yaml")):
        d = yaml.safe_load(lote_yaml.read_text(encoding="utf-8"))
        if d["funcao"] != funcao:
            continue
        for qid, q in d["quadros"].items():
            caminho = lote_yaml.parent / q["arquivo"]
            if sha256_arquivo(caminho) != q["sha256"]:
                from ..erros import IntegridadeViolada

                raise IntegridadeViolada(caminho, q["sha256"], sha256_arquivo(caminho))
            if qid in saida:
                raise ErroValidacao(f"{qid}: referência '{funcao}' em dois lotes ({saida[qid]['lote']} e {d['lote']})")
            with Image.open(caminho) as im:
                saida[qid] = {"mascara": np.asarray(im), "lote": d["lote"], "anotador": d["anotador"],
                              "fracao_incerta": q["fracao_incerta"]}
    return saida

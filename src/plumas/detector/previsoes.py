"""Previsões versionadas para as etapas seguintes (spec 002, US5; FR-018–FR-020; R12).

Para cada original, ``data/predictions/<versao>/<original>.json`` com todos os quadros extraídos
(inclusive os sem detecção), as caixas em pixels e em fração da imagem (aparentes), o escore, o
subconjunto e a marca ``dentro_da_amostra`` para quadros de treino e validação, que não servem como
avaliação independente. Previsões existentes nunca são sobrescritas.
"""

import json
import shutil
from pathlib import Path

from PIL import Image

from .. import schemas
from ..config import Projeto
from ..divisao import carregar_divisao
from ..erros import ErroValidacao
from .avaliacao import inferir
from .comum import indice_imagens, subconjunto_por_item
from .treino import carregar_registro, pesos_concluidos


def caixa_saida(xyxy: list[float], escore: float, largura: int, altura: int, limiar: float) -> dict:
    x1, y1, x2, y2 = xyxy
    return {"xyxy_px": [round(v, 1) for v in xyxy],
            "xywh_frac": [round((x1 + x2) / 2 / largura, 6), round((y1 + y2) / 2 / altura, 6),
                          round((x2 - x1) / largura, 6), round((y2 - y1) / altura, 6)],
            "escore": round(escore, 4), "acima_do_limiar": escore >= limiar}


def prever(projeto: Projeto, cfgdet: dict, versao: str) -> dict:
    reg = carregar_registro(projeto, versao)
    pesos = pesos_concluidos(projeto, versao)
    pasta = projeto.predictions / versao
    if pasta.exists():
        raise ErroValidacao(f"já há previsões de '{versao}' em {projeto.relativo(pasta)}; previsões não "
                            "são sobrescritas (FR-019)")
    divisao = carregar_divisao(projeto, reg["divisao"]["versao"])
    sub = subconjunto_por_item(divisao)
    imagens = sorted((im for im in indice_imagens(projeto).values() if im.origem == "projeto"),
                     key=lambda im: im.id)
    if not imagens:
        raise ErroValidacao("nenhum quadro extraído; rode 'plumas extrair'")
    limiar = float(cfgdet["avaliacao"]["limiar_confianca"])
    escore_min = float(cfgdet["avaliacao"]["escore_minimo"])
    previsoes = inferir(pesos, [im.caminho for im in imagens], cfgdet)
    por_original: dict[str, list[dict]] = {}
    sem_deteccao = 0
    for im, prevs in zip(imagens, previsoes):
        with Image.open(im.caminho) as f:
            largura, altura = f.size
        s = sub.get(im.item, "fora_da_divisao")
        caixas = [caixa_saida(b, e, largura, altura, limiar) for b, e in sorted(prevs, key=lambda p: -p[1])]
        sem_deteccao += not any(c["acima_do_limiar"] for c in caixas)
        por_original.setdefault(im.item, []).append({
            "id": im.id, "subconjunto": s, "dentro_da_amostra": s in ("treino", "validacao"),
            "largura": largura, "altura": altura, "caixas": caixas})
    tmp = pasta.with_name(f".{versao}.gravando")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    arquivos = []
    try:
        for original, quadros in sorted(por_original.items()):
            dados = {"versao": versao, "original": original, "limiar_operacional": limiar,
                     "escore_minimo": escore_min, "unidade": "aparente (pixels e fração da imagem)",
                     "divisao": divisao["versao"], "quadros": quadros}
            problemas = schemas.erros("previsoes", dados)
            if problemas:
                raise ErroValidacao("previsões inválidas", problemas)
            (tmp / f"{original}.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n",
                                                  encoding="utf-8")
        tmp.rename(pasta)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    arquivos = sorted(pasta.glob("*.json"))
    return {"pasta": pasta, "arquivos": arquivos, "n_quadros": len(imagens), "sem_deteccao": sem_deteccao}


def carregar_previsoes(projeto: Projeto, versao: str, original: str) -> dict:
    p = projeto.predictions / versao / f"{original}.json"
    if not p.exists():
        raise ErroValidacao(f"sem previsões de '{versao}' para '{original}'")
    return json.loads(p.read_text(encoding="utf-8"))

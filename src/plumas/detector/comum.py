"""Utilitários comuns do detector: identificadores, ambiente, índice de imagens e lotes (spec 002)."""

import hashlib
import json
import os
import platform
import re
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from ..anotacao import carregar_lote, validar_dados
from ..config import Projeto
from ..erros import ErroValidacao
from ..fichas import listar_ids
from ..negativos import caminho_local, carregar_lista
from ..quadros import carregar_manifesto, diretorio_quadros
from ..registro import versoes

_SUFIXO_QUADRO = re.compile(r"_f\d{6}$")


def json_canonico(dados) -> str:
    return json.dumps(dados, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def hash8(dados) -> str:
    return hashlib.sha256(json_canonico(dados).encode("utf-8")).hexdigest()[:8]


def id_versao(configuracao: str, semente: int, partes: dict) -> str:
    """``<configuração>-s<semente>-<hash8>`` (research R11)."""
    return f"{configuracao}-s{semente}-{hash8(partes)}"


def item_do_quadro(qid: str) -> str:
    """Item da divisão a que um quadro pertence (o próprio id para negativos e imagens do D-Fire)."""
    return _SUFIXO_QUADRO.sub("", qid) if _SUFIXO_QUADRO.search(qid) else qid


def _cpu() -> str:
    try:
        for linha in Path("/proc/cpuinfo").read_text().splitlines():
            if linha.startswith("model name"):
                return linha.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def ambiente(projeto: Projeto, threads: int) -> dict:
    """Ambiente do treino ou da inferência (FR-004)."""
    import torch

    gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "nenhuma"
    v = versoes(projeto.raiz)
    libs = {}
    for nome in ("torch", "torchvision", "ultralytics", "numpy", "pillow"):
        try:
            libs[nome] = metadata.version(nome)
        except metadata.PackageNotFoundError:
            libs[nome] = None
    return {"cpu": _cpu(), "nucleos_logicos": os.cpu_count(), "gpu": gpu, "threads": threads,
            "python": v["python"], "bibliotecas": libs,
            "git": {"commit": v["git_commit"], "alterado": v["git_sujo"]}}


@dataclass(frozen=True)
class Imagem:
    id: str
    item: str
    caminho: Path
    sha256: str | None
    phash: str | None
    origem: str          # "projeto", "figlib" ou "dfire"


def indice_imagens(projeto: Projeto, so_selecionados: bool = False) -> dict[str, Imagem]:
    """Todas as imagens conhecidas: quadros dos originais, negativos públicos e recorte do D-Fire."""
    taxa = float(projeto.config["extracao"]["taxa_quadros"])
    saida: dict[str, Imagem] = {}
    for id_ in listar_ids(projeto):
        try:
            m = carregar_manifesto(projeto, id_, taxa)
        except ErroValidacao:
            continue
        base = diretorio_quadros(projeto, id_, taxa)
        for q in m["quadros"]:
            if so_selecionados and not q.get("selecionado_para_anotacao", True):
                continue
            saida[q["id"]] = Imagem(q["id"], id_, base / Path(q["arquivo"]).name, q["sha256"],
                                    q["phash"], "projeto")
    for n in carregar_lista(projeto)["itens"]:
        if n.get("revisao") == "descartado":
            continue
        saida[n["id"]] = Imagem(n["id"], n["id"], caminho_local(projeto, n), n.get("sha256"),
                                n.get("phash"), "figlib")
    from ..dfire import itens_recorte, caminho_imagem_dfire

    for it in itens_recorte(projeto):
        saida[it["id"]] = Imagem(it["id"], it["id"], caminho_imagem_dfire(projeto, it), it["sha256"],
                                 it["phash"], "dfire")
    return saida


def subconjunto_por_item(divisao: dict) -> dict[str, str]:
    return {i: g["subconjunto"] for g in divisao["grupos"] for i in g["itens"]}


def carregar_lote_validado(projeto: Projeto, lote: str) -> dict:
    """Lote de anotação sem erros de validação (FR-006); com erros, recusa com a lista."""
    dados = carregar_lote(projeto, lote)
    erros = validar_dados(projeto, dados)
    if erros:
        raise ErroValidacao(f"o lote '{lote}' tem erros de validação; corrija no CVAT e importe "
                            "um novo lote", erros)
    return dados


def mesclar_lotes(projeto: Projeto, lotes: list[str]) -> tuple[dict[str, dict], dict[str, str]]:
    """Quadros de vários lotes; um quadro presente em dois lotes com conteúdo diferente é erro."""
    quadros: dict[str, dict] = {}
    origem: dict[str, str] = {}
    conflitos = []
    for lote in lotes:
        for qid, q in carregar_lote_validado(projeto, lote)["quadros"].items():
            if qid in quadros and quadros[qid] != q:
                conflitos.append(f"{qid}: diferente em '{origem[qid]}' e '{lote}'")
                continue
            quadros[qid] = q
            origem[qid] = lote
    if conflitos:
        raise ErroValidacao("lotes com anotações conflitantes", conflitos)
    return quadros, origem


def linhas_yolo(caixas: list[dict]) -> str:
    """Rótulo YOLO (classe 0 = pluma) a partir das caixas normalizadas de ``atributos.json``."""
    return "".join(f"0 {c['xc']:.6f} {c['yc']:.6f} {c['w']:.6f} {c['h']:.6f}\n" for c in caixas)

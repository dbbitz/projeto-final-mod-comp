"""Propagação da máscara em vídeo com o SAM 2.1 (spec 004, US1; research R1–R4).

A partir da caixa revisada de um quadro (lote de referência), o propagador acompanha o objeto nos
quadros extraídos da mesma sequência (spec 001). As propostas são gravadas no formato das execuções
do SAM da etapa 003 (``data/masks/<execucao>/``), com ``fonte.tipo = propagacao``. Por isso a revisão,
as figuras e os atributos da etapa 003 funcionam sem mudança.

O modelo entra pela interface ``Propagador``; os testes usam um propagador falso.
"""

import json
import shutil
import time
from pathlib import Path
from typing import Protocol

import numpy as np
from PIL import Image

from .. import schemas
from ..config import Projeto
from ..detector.comum import carregar_lote_validado, hash8, item_do_quadro, subconjunto_por_item
from ..erros import ErroValidacao
from ..integridade import sha256_arquivo
from ..quadros import carregar_manifesto, diretorio_quadros
from .execucao import divisao_final_recente, gravar_mascara
from .propostas import marcas, metricas_mascara, pos_processar
from .revisao import gravar_revisao_inicial


class Propagador(Protocol):
    identificador: str

    def iniciar(self, n_quadros: int, caixa_xyxy: list[float]) -> None: ...

    def quadro(self, i: int, rgb: np.ndarray, caminho: Path) -> tuple[np.ndarray, float]:
        """Máscara booleana (H, W) do objeto no quadro ``i`` da ordem de propagação e o escore."""
        ...


# ---------------------------------------------------------------- SAM 2.1 pelo Ultralytics

_CONSTRUTORES = {"sam2.1_t": "build_sam2_t", "sam2.1_s": "build_sam2_s", "sam2.1_b": "build_sam2_b",
                 "sam2.1_l": "build_sam2_l"}


class PropagadorSAM2:
    """Adaptador do ``SAM2VideoPredictor`` do Ultralytics alimentado pelos PNG extraídos (R2).

    O preditor espera um *dataset* de vídeo; aqui ele recebe um objeto mínimo com ``mode``,
    ``frames`` e ``frame``, e um ``batch`` com o quadro atual. O escore devolvido pelo preditor é
    binário (1 se a máscara não está vazia)."""

    def __init__(self, checkpoint: Path, cfg: dict):
        import torch
        from types import SimpleNamespace

        from ultralytics.models.sam import build as construtores
        from ultralytics.models.sam.predict import SAM2VideoPredictor

        from ..detector import desfazer_patches

        if "sam2.1" not in checkpoint.name:
            raise ErroValidacao(f"o nome do checkpoint precisa conter 'sam2.1' ({checkpoint.name})")
        desfazer_patches()
        torch.set_num_threads(int(cfg["threads"]))
        torch.use_deterministic_algorithms(True, warn_only=True)
        modelo = getattr(construtores, _CONSTRUTORES[cfg["modelo"]["arquitetura"]])(str(checkpoint))
        lado = int(cfg["modelo"]["imgsz"])
        pred = SAM2VideoPredictor(overrides=dict(imgsz=lado, device="cpu", save=False, verbose=False, conf=0.0))
        pred.setup_model(model=modelo, verbose=False)
        pred.imgsz = (lado, lado)
        pred._bb_feat_sizes = [[int(x / (pred.stride * i)) for x in pred.imgsz] for i in (1 / 4, 1 / 2, 1)]
        self._pred, self._torch, self._ns = pred, torch, SimpleNamespace
        self.identificador = cfg["modelo"]["sha256"]
        self._caixa = None

    def iniciar(self, n_quadros: int, caixa_xyxy: list[float]) -> None:
        self._pred.dataset = self._ns(mode="video", frames=n_quadros, frame=0)
        self._pred.inference_state = self._pred._init_state(n_quadros)
        self._caixa = [float(v) for v in caixa_xyxy]

    def quadro(self, i: int, rgb: np.ndarray, caminho: Path) -> tuple[np.ndarray, float]:
        pred = self._pred
        bgr = np.ascontiguousarray(rgb[..., ::-1])
        pred.dataset.frame = i
        pred.im = None
        pred.batch = ([str(caminho)], [bgr], [""])
        with self._torch.inference_mode():
            im = pred.preprocess([bgr])
            preds = pred.inference(im, bboxes=[self._caixa] if i == 0 else None)
            res = pred.postprocess(preds, im, [bgr])[0]
        if res.masks is None or len(res.masks.data) == 0:
            return np.zeros(rgb.shape[:2], bool), 0.0
        return res.masks.data[0].cpu().numpy().astype(bool), float(preds[1][0])


def conferir(projeto: Projeto, cfg: dict) -> Path:
    from .modelo import conferir_checkpoint

    return conferir_checkpoint(projeto, cfg)


def baixar(projeto: Projeto, cfg: dict, arquivo=None) -> dict:
    from .modelo import baixar_checkpoint

    return baixar_checkpoint(projeto, cfg, arquivo)


def carregar_propagador(projeto: Projeto, cfg: dict) -> PropagadorSAM2:
    return PropagadorSAM2(conferir(projeto, cfg), cfg)


# ---------------------------------------------------------------- partida e sequência


def fonte_partida(projeto: Projeto, lote: str, quadro: str, caixa: int | None = None) -> dict:
    """Caixa revisada de ``quadro`` no ``lote`` (FR-001)."""
    dados = carregar_lote_validado(projeto, lote)
    q = dados["quadros"].get(quadro)
    if q is None or q["estado"] != "revisado" or not q["caixas"]:
        raise ErroValidacao(f"'{quadro}' não tem caixa revisada no lote '{lote}'")
    if caixa is None and len(q["caixas"]) > 1:
        raise ErroValidacao(f"'{quadro}' tem {len(q['caixas'])} caixas; escolha uma com --caixa")
    c = q["caixas"][caixa or 0]
    return {"quadro": quadro, "lote": lote, "original": item_do_quadro(quadro),
            "caixa_xyxy_px": [round(float(c["px"][k]), 2) for k in ("xtl", "ytl", "xbr", "ybr")],
            "tipo_visual": c.get("tipo_visual"), "fundida": c.get("fundida") == "sim",
            "sha256_lote": sha256_arquivo(projeto.annotations / lote / "atributos.json")}


def quadros_da_sequencia(projeto: Projeto, original: str) -> list[dict]:
    """Quadros extraídos do original, em ordem de tempo, com caminho e hash."""
    taxa = float(projeto.config["extracao"]["taxa_quadros"])
    m = carregar_manifesto(projeto, original, taxa)
    base = diretorio_quadros(projeto, original, taxa)
    saida = [{"id": q["id"], "t_s": q["t_s"], "caminho": base / Path(q["arquivo"]).name, "sha256": q["sha256"]}
             for q in sorted(m["quadros"], key=lambda q: q["t_s"])]
    faltando = [q["id"] for q in saida if not q["caminho"].exists()]
    if faltando:
        raise ErroValidacao(f"{len(faltando)} quadros sem imagem extraída (ex.: {faltando[0]}); rode 'plumas extrair'")
    return saida


def id_execucao(partida: dict, cfg: dict, sha_modelo: str, quadros: list[dict]) -> str:
    chave = {"partida": {k: partida[k] for k in ("quadro", "lote", "caixa_xyxy_px")}, "configuracao": cfg,
             "modelo": sha_modelo, "quadros": [q["sha256"] for q in quadros]}
    return f"prop-{partida['original']}-{hash8(chave)}"


def _caixa_envolvente(m: np.ndarray) -> list[float]:
    ys, xs = np.nonzero(m)
    return [float(xs.min()), float(ys.min()), float(xs.max() + 1), float(ys.max() + 1)]


# ---------------------------------------------------------------- propagar


def propagar(projeto: Projeto, cfg: dict, partida: dict, propagador: Propagador | None = None) -> dict:
    """Propaga a partir da partida nos dois sentidos (FR-001) e grava a execução (FR-002); reaproveita
    uma execução existente com o mesmo id."""
    from ..detector.comum import ambiente

    quadros = quadros_da_sequencia(projeto, partida["original"])
    ids = [q["id"] for q in quadros]
    if partida["quadro"] not in ids:
        raise ErroValidacao(f"o quadro de partida '{partida['quadro']}' não está na sequência")
    sha_modelo = propagador.identificador if propagador is not None else cfg["modelo"]["sha256"]
    execucao = id_execucao(partida, cfg, sha_modelo, quadros)
    pasta = projeto.masks / execucao
    if (pasta / "execucao.json").exists():
        return {**json.loads((pasta / "execucao.json").read_text(encoding="utf-8")), "reutilizada": True}
    if propagador is None:
        propagador = carregar_propagador(projeto, cfg)
    k0 = ids.index(partida["quadro"])
    ordens = [quadros[k0:]]
    if k0 > 0:
        ordens.append(quadros[k0::-1])            # para trás, a partir da própria partida
    brutas: dict[str, tuple[np.ndarray, float]] = {}
    inicio = time.monotonic()
    for ordem in ordens:
        propagador.iniciar(len(ordem), partida["caixa_xyxy_px"])
        for i, q in enumerate(ordem):
            with Image.open(q["caminho"]) as im:
                rgb = np.asarray(im.convert("RGB"))
            m, escore = propagador.quadro(i, rgb, q["caminho"])
            if q["id"] not in brutas:
                brutas[q["id"]] = (np.asarray(m, bool), float(escore))
    sub = subconjunto_por_item(divisao_final_recente(projeto)).get(partida["original"], "fora_da_divisao")
    tmp = pasta.with_name(f".{execucao}.gravando")
    if tmp.exists():
        shutil.rmtree(tmp)
    propostas, lacunas = [], []
    try:
        (tmp / "mascaras").mkdir(parents=True)
        for k, q in enumerate(quadros):
            bruta, escore = brutas[q["id"]]
            if not bruta.any():
                lacunas.append({"quadro": q["id"], "motivo": "objeto_perdido"})
                continue
            caixa = partida["caixa_xyxy_px"] if k == k0 else _caixa_envolvente(bruta)
            final = pos_processar(bruta, caixa, cfg["pos_processamento"])
            if not final.any():
                lacunas.append({"quadro": q["id"], "motivo": "mascara_vazia"})
                continue
            if k != k0:
                caixa = _caixa_envolvente(final)
            met = metricas_mascara(final, caixa)
            pid = f"{q['id']}-c0"
            arq = f"mascaras/{pid}.png"
            sha = gravar_mascara(final, tmp / arq)
            dist = abs(k - k0)
            propostas.append({
                "id": pid, "quadro": q["id"], "original": partida["original"], "subconjunto": sub,
                "dentro_da_amostra": sub in ("treino", "validacao"),
                "caixa_xyxy_px": [round(float(v), 2) for v in caixa], "escore_caixa": None,
                "tipo_visual": partida["tipo_visual"],
                "largura": int(final.shape[1]), "altura": int(final.shape[0]),
                "hipoteses": [{"escore_sam": escore, "area_px": met["area_px"],
                               "cobertura_caixa": met["cobertura_caixa"], "fracao_fora": met["fracao_fora"],
                               "componentes": met["componentes"], "elegivel": True}],
                "escolhida": 0, "maior_escore": 0,
                "motivo": f"propagação a partir de {partida['quadro']} (distância {dist})",
                "metricas": met,
                "marcas": marcas(final, caixa, cfg["alertas"], partida["fundida"], False),
                "mascara": {"arquivo": arq, "sha256": sha},
                "distancia_partida": dist, "escore_presenca": escore})
        dados = {"execucao": execucao, "propostas": propostas, "lacunas": lacunas}
        problemas = schemas.erros("propostas", dados)
        if problemas:
            raise ErroValidacao("propostas inválidas", problemas)
        (tmp / "propostas.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        reg = {"execucao": execucao, "estado": "concluida",
               "fonte": {"tipo": "propagacao", "nome": f"prop-{partida['original']}",
                         "sha256": partida["sha256_lote"], "limiar": None,
                         "divisao": divisao_final_recente(projeto)["versao"],
                         "partida": {k: partida[k] for k in ("quadro", "lote", "caixa_xyxy_px", "sha256_lote")}},
               "modelo": {"nome": cfg["modelo"]["nome"], "sha256": sha_modelo},
               "configuracao": cfg, "originais": [partida["original"]],
               "ambiente": ambiente(projeto, int(cfg["threads"])), "quadros": ids,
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
    return {**reg, "reutilizada": False}

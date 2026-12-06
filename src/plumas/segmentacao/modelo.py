"""Modelo de segmentação: download e conferência do checkpoint e interface ``Segmentador``
(spec 003; research R1, R2, R6).

A lógica de seleção, refinamento e pós-processamento (``propostas.py``) só conversa com a interface
``Segmentador``, o que permite testá-la com um modelo falso (``tests/fakes.py``).
"""

import shutil
import urllib.request
from pathlib import Path
from typing import Callable, Protocol

import numpy as np

from ..config import Projeto
from ..erros import ErroUso, ErroValidacao, IntegridadeViolada
from ..integridade import sha256_arquivo

USER_AGENT = "plumas-projeto-academico/0.1"
LADO_ENTRADA = 1024          # entrada do codificador do SAM
LADO_LOGITS = 256            # máscara de baixa resolução do decodificador


class Segmentador(Protocol):
    """Interface mínima do segmentador.

    ``identificador``: SHA-256 dos pesos (entra no id da execução).
    ``embedding(imagem)``: imagem RGB ``uint8`` (H, W, 3) → objeto opaco de *features*.
    ``decodificar(features, caixa, mascara_entrada, multimask)`` → ``(logits, escores, mascaras)``:
    ``logits`` (k, 256, 256) ``float32``, ``escores`` (k,) e ``mascaras`` (k, H, W) ``bool`` no tamanho
    original; k = 3 com ``multimask`` e 1 sem. ``mascara_entrada`` são *logits* (256, 256) de uma
    decodificação anterior (refinamento).
    """

    identificador: str

    def embedding(self, imagem: np.ndarray): ...

    def decodificar(self, features, caixa: list[float], mascara_entrada: np.ndarray | None = None,
                    multimask: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray]: ...


# ---------------------------------------------------------------- checkpoint

def caminho_checkpoint(projeto: Projeto, cfg: dict) -> Path:
    return projeto.external / "modelos" / cfg["modelo"]["nome"]


def _espaco_livre(pasta: Path) -> int:
    p = Path(pasta).resolve()
    while not p.exists():
        p = p.parent
    return shutil.disk_usage(p).free


def baixar_checkpoint(projeto: Projeto, cfg: dict, arquivo: Path | str | None = None,
                      abrir: Callable = urllib.request.urlopen) -> dict:
    """Baixa (ou copia de ``arquivo``) o checkpoint para ``data/external/modelos/`` e confere o hash.

    Antes de baixar, confere o espaço livre (tamanho + 10 %). Se a configuração ainda não tiver o
    SHA-256, informa o calculado para ser gravado (ErroValidacao)."""
    destino = caminho_checkpoint(projeto, cfg)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if arquivo:
        arquivo = Path(arquivo)
        if not arquivo.is_file():
            raise ErroUso(f"checkpoint não encontrado: {arquivo}")
        if arquivo.resolve() != destino.resolve():
            if _espaco_livre(destino.parent) < arquivo.stat().st_size * 1.1:
                raise ErroUso(f"espaço insuficiente em {destino.parent} para copiar {arquivo}")
            shutil.copy2(arquivo, destino)
    elif not destino.exists():
        req = urllib.request.Request(cfg["modelo"]["url"], headers={"User-Agent": USER_AGENT})
        with abrir(req, timeout=60) as resp:
            tamanho = int(resp.headers.get("Content-Length") or 0)
            livre = _espaco_livre(destino.parent)
            if not tamanho:
                raise ErroUso("o servidor não informou o tamanho; baixe à mão e use --arquivo")
            if livre < tamanho * 1.1:
                raise ErroUso(f"espaço insuficiente em {destino.parent}: {livre / 1e9:.2f} GB livres, "
                              f"{tamanho * 1.1 / 1e9:.2f} GB necessários (checkpoint + 10 %)")
            parcial = destino.with_suffix(destino.suffix + ".parcial")
            try:
                with open(parcial, "wb") as f:
                    shutil.copyfileobj(resp, f, length=1 << 20)
                parcial.replace(destino)
            finally:
                parcial.unlink(missing_ok=True)
    sha = sha256_arquivo(destino)
    esperado = cfg["modelo"]["sha256"]
    if not esperado:
        raise ErroValidacao(f"checkpoint em {projeto.relativo(destino)} com SHA-256 {sha}; grave esse valor "
                            "em modelo.sha256 de configs/segmentacao.yaml e rode de novo")
    if sha != esperado:
        raise IntegridadeViolada(destino, esperado, sha)
    return {"caminho": destino, "sha256": sha, "tamanho": destino.stat().st_size}


def conferir_checkpoint(projeto: Projeto, cfg: dict) -> Path:
    destino = caminho_checkpoint(projeto, cfg)
    if not destino.exists():
        raise ErroValidacao(f"checkpoint ausente ({projeto.relativo(destino)}); rode 'plumas sam baixar'")
    esperado = cfg["modelo"]["sha256"]
    if not esperado:
        raise ErroValidacao("modelo.sha256 vazio em configs/segmentacao.yaml; rode 'plumas sam baixar'")
    sha = sha256_arquivo(destino)
    if sha != esperado:
        raise IntegridadeViolada(destino, esperado, sha)
    return destino


# ---------------------------------------------------------------- SAM ViT-B

class SegmentadorSAM:
    """SAM ViT-B pelos módulos do Ultralytics, chamados diretamente (R2).

    O pré-processamento segue o SAM original: maior lado redimensionado para 1024 px, normalização
    pela média e desvio do modelo e preenchimento com zeros até 1024 × 1024. As máscaras de baixa
    resolução (256 × 256) voltam ao tamanho original por interpolação bilinear e limiar 0 nos *logits*.
    """

    def __init__(self, checkpoint: Path, sha256: str, threads: int):
        import torch

        from ..detector import desfazer_patches
        from ultralytics.models.sam.build import build_sam_vit_b

        desfazer_patches()
        torch.set_num_threads(threads)
        torch.use_deterministic_algorithms(True, warn_only=True)
        modelo = build_sam_vit_b(None)
        with open(checkpoint, "rb") as f:
            estado = torch.load(f, map_location="cpu", weights_only=True)
        if "model" in estado and isinstance(estado["model"], dict):
            estado = estado["model"]
        r = modelo.load_state_dict(estado, strict=False)
        if r.missing_keys or r.unexpected_keys:
            raise ErroValidacao("o checkpoint não corresponde ao SAM ViT-B do Ultralytics",
                                [f"faltando: {k}" for k in r.missing_keys[:10]]
                                + [f"sobrando: {k}" for k in r.unexpected_keys[:10]])
        self.modelo = modelo.eval()
        self.identificador = sha256
        self._torch = torch

    def embedding(self, imagem: np.ndarray):
        torch = self._torch
        import torch.nn.functional as F

        h, w = imagem.shape[:2]
        escala = LADO_ENTRADA / max(h, w)
        nh, nw = int(h * escala + 0.5), int(w * escala + 0.5)
        with torch.inference_mode():
            x = torch.from_numpy(np.ascontiguousarray(imagem)).permute(2, 0, 1)[None].float()
            x = F.interpolate(x, (nh, nw), mode="bilinear", align_corners=False, antialias=True)
            x = (x - self.modelo.pixel_mean) / self.modelo.pixel_std
            x = F.pad(x, (0, LADO_ENTRADA - nw, 0, LADO_ENTRADA - nh))
            features = self.modelo.image_encoder(x)
        return {"features": features, "original": (h, w), "entrada": (nh, nw), "escala": escala}

    def decodificar(self, features, caixa, mascara_entrada=None, multimask=True):
        torch = self._torch
        import torch.nn.functional as F

        m = self.modelo
        with torch.inference_mode():
            caixa_t = torch.tensor([caixa], dtype=torch.float32) * features["escala"]
            masks = None
            if mascara_entrada is not None:
                masks = torch.from_numpy(np.asarray(mascara_entrada, dtype=np.float32))[None, None]
            esparsos, densos = m.prompt_encoder(points=None, boxes=caixa_t, masks=masks)
            logits, escores = m.mask_decoder(image_embeddings=features["features"],
                                             image_pe=m.prompt_encoder.get_dense_pe(),
                                             sparse_prompt_embeddings=esparsos,
                                             dense_prompt_embeddings=densos, multimask_output=multimask)
            logits, escores = logits[0], escores[0]           # (k, 256, 256), (k,)
            (h, w), (nh, nw) = features["original"], features["entrada"]
            grande = F.interpolate(logits[None], (LADO_ENTRADA, LADO_ENTRADA), mode="bilinear",
                                   align_corners=False)[..., :nh, :nw]
            grande = F.interpolate(grande, (h, w), mode="bilinear", align_corners=False)[0]
            mascaras = (grande > m.mask_threshold).numpy()
        return logits.numpy().astype(np.float32), escores.numpy().astype(np.float32), mascaras


def carregar_segmentador(projeto: Projeto, cfg: dict) -> SegmentadorSAM:
    caminho = conferir_checkpoint(projeto, cfg)
    return SegmentadorSAM(caminho, cfg["modelo"]["sha256"], int(cfg["threads"]))

"""Figuras de revisão das propostas e folhas de contatos (spec 003, US2; FR-012).

Por proposta, um painel com o quadro, a caixa (amarelo) e o contorno da máscara final (verde), seguido
de um painel por hipótese: a escolhida em verde e as demais em magenta. Ficam em
``data/derived/sam/<execucao>/figuras/`` (regeneráveis).
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from ..config import Projeto
from ..detector.comum import indice_imagens
from .execucao import carregar_execucao, ler_mascara, mascara_proposta
from .revisao import carregar_revisao

AMARELO, VERDE, MAGENTA, BRANCO, FUNDO = (255, 220, 0), (40, 200, 80), (220, 60, 220), (255, 255, 255), (24, 24, 24)
ALERTAS = {"vazia", "vazamento", "criterio_fallback", "truncada"}
LADO_MIN = 256
MINIATURA = 220


def contorno(m: np.ndarray) -> np.ndarray:
    return m & ~ndimage.binary_erosion(m, border_value=0)


def _escala(img: np.ndarray) -> int:
    return max(1, int(np.ceil(LADO_MIN / max(img.shape[:2]))))


def _ampliar(arr: np.ndarray, k: int) -> np.ndarray:
    return arr.repeat(k, axis=0).repeat(k, axis=1) if k > 1 else arr


def painel_quadro(img: np.ndarray, caixa, final: np.ndarray) -> Image.Image:
    k = _escala(img)
    arr = _ampliar(img.copy(), k)
    arr[contorno(_ampliar(final, k))] = VERDE
    im = Image.fromarray(arr)
    x1, y1, x2, y2 = (v * k for v in caixa)
    ImageDraw.Draw(im).rectangle([x1, y1, x2 - 1, y2 - 1], outline=AMARELO, width=max(1, k))
    return im


def painel_hipotese(img: np.ndarray, m: np.ndarray, escolhida: bool) -> Image.Image:
    k = _escala(img)
    arr = _ampliar(img.astype(np.float32), k)
    mm = _ampliar(m, k)
    cor = np.array(VERDE if escolhida else MAGENTA, np.float32)
    arr[mm] = 0.45 * arr[mm] + 0.55 * cor
    return Image.fromarray(arr.astype(np.uint8))


def figura(img: np.ndarray, p: dict, final: np.ndarray, hipoteses: list[np.ndarray] | None, status: str) -> Image.Image:
    paineis = [painel_quadro(img, p["caixa_xyxy_px"], final)]
    for i, h in enumerate(hipoteses or []):
        paineis.append(painel_hipotese(img, h, i == p["escolhida"]))
    w = sum(pn.width for pn in paineis) + 4 * (len(paineis) + 1)
    h = max(pn.height for pn in paineis) + 44
    out = Image.new("RGB", (w, h), FUNDO)
    x = 4
    for pn in paineis:
        out.paste(pn, (x, 40))
        x += pn.width + 4
    met, d = p["metricas"], ImageDraw.Draw(out)
    d.text((4, 2), f"{p['id']}  [{status}]  escolhida h{p['escolhida']} (maior escore h{p['maior_escore']})", fill=BRANCO)
    d.text((4, 18), f"área {met['area_px']} px² aparente; fora da caixa {met['fracao_fora']:.2f}; "
                    f"componentes {met['componentes']}; marcas: {', '.join(p['marcas']) or '—'}"
                    + ("" if hipoteses else "; hipóteses ausentes"), fill=BRANCO)
    return out


def ordem_folha(propostas: list[dict]) -> list[dict]:
    """Propostas com alerta primeiro; depois pela ordem do quadro."""
    return sorted(propostas, key=lambda p: (not (set(p["marcas"]) & ALERTAS), p["quadro"], p["id"]))


def folha(figs: list[tuple[str, Image.Image]], destino: Path, titulo: str, colunas: int = 5) -> None:
    linhas = max(1, (len(figs) + colunas - 1) // colunas)
    out = Image.new("RGB", (colunas * (MINIATURA + 4) + 4, 24 + linhas * (MINIATURA + 18)), FUNDO)
    d = ImageDraw.Draw(out)
    d.text((6, 4), titulo, fill=BRANCO)
    for k, (rotulo, im) in enumerate(figs):
        m = im.copy()
        m.thumbnail((MINIATURA, MINIATURA))
        x, y = 4 + (k % colunas) * (MINIATURA + 4), 24 + (k // colunas) * (MINIATURA + 18)
        out.paste(m, (x, y))
        d.text((x, y + MINIATURA + 2), rotulo[-28:], fill=BRANCO)
    destino.parent.mkdir(parents=True, exist_ok=True)
    out.save(destino, optimize=True)


def gerar_figuras(projeto: Projeto, execucao: str, so_pendentes: bool = False) -> dict:
    _, prop = carregar_execucao(projeto, execucao)
    rev = carregar_revisao(projeto, execucao)
    imagens = indice_imagens(projeto)
    base = projeto.sam_derivados / execucao
    destino = base / "figuras"
    propostas = [p for p in prop["propostas"] if not so_pendentes or rev[p["id"]]["status"] == "pendente"]
    por_original: dict[str, list] = {}
    n = 0
    for p in ordem_folha(propostas):
        with Image.open(imagens[p["quadro"]].caminho) as im:
            img = np.asarray(im.convert("RGB"))
        final = mascara_proposta(projeto, execucao, p)
        hips = [base / "intermediarias" / f"{p['id']}_h{i}.png" for i in range(len(p["hipoteses"]))]
        hipoteses = [ler_mascara(h) for h in hips] if all(h.exists() for h in hips) else None
        fig = figura(img, p, final, hipoteses, rev[p["id"]]["status"])
        destino.mkdir(parents=True, exist_ok=True)
        fig.save(destino / f"{p['id']}.png", optimize=True)
        n += 1
        por_original.setdefault(p["original"], []).append(
            (f"{'! ' if set(p['marcas']) & ALERTAS else ''}{p['id']}", painel_quadro(img, p["caixa_xyxy_px"], final)))
    for orig, figs in sorted(por_original.items()):
        folha(figs, destino / f"folha_{orig}.png", f"{execucao}: {orig} ({len(figs)} propostas; '!' = alerta)")
    return {"pasta": destino, "n_figuras": n, "n_folhas": len(por_original)}

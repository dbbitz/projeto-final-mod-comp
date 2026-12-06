"""Figuras da P3 (spec 004, US3; FR-012): trajetória do centroide sobre o quadro de partida e séries
de área, orientação e |Δc|. Lacunas e quebras interrompem as linhas: nenhum segmento liga dois
trechos (Princípio V)."""

import csv
import json
from pathlib import Path

from ..config import Projeto
from ..erros import ErroValidacao
from ..segmentacao.execucao import carregar_execucao
from ..segmentacao.propagacao import quadros_da_sequencia


def _num(v):
    return float(v) if v not in ("", None) else None


def segmentos(serie: list[dict], chave: str) -> list[list[dict]]:
    """Trechos contínuos (mesma ``pluma``, sem lacuna) com valor em ``chave``."""
    saida, atual, pluma = [], [], None
    for ln in serie:
        v = _num(ln.get(chave))
        if not ln.get("pluma") or v is None:
            if atual:
                saida.append(atual)
            atual, pluma = [], None
            continue
        if ln["pluma"] != pluma and atual:
            saida.append(atual)
            atual = []
        atual.append(ln)
        pluma = ln["pluma"]
    if atual:
        saida.append(atual)
    return saida


def _ler(caminho: Path) -> list[dict]:
    with open(caminho, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def gerar_figuras(projeto: Projeto, execucao: str) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image

    pasta = projeto.temporal / execucao
    if not (pasta / "serie.csv").exists():
        raise ErroValidacao(f"série de '{execucao}' não montada; rode 'plumas temporal serie'")
    serie = _ler(pasta / "serie.csv")
    deslocs = _ler(pasta / "deslocamentos.csv")
    resumo = json.loads((pasta / "resumo.json").read_text("utf-8"))
    reg, _ = carregar_execucao(projeto, execucao)
    partida = reg["fonte"].get("partida", {}).get("quadro") or serie[0]["quadro"]
    caminhos = {q["id"]: q["caminho"] for q in quadros_da_sequencia(projeto, resumo["original"])}
    saida_dir = projeto.figuras_p3 / execucao
    saida_dir.mkdir(parents=True, exist_ok=True)
    nota = "medidas aparentes na imagem (px); exploratório"
    arquivos = []

    # trajetória do centroide
    with Image.open(caminhos[partida]) as im:
        fundo = im.convert("RGB")
    fig, ax = plt.subplots(figsize=(6, 6.4), dpi=120)
    ax.imshow(fundo)
    t_max = max(float(ln["instante_s"]) for ln in serie) or 1.0
    cmap = plt.get_cmap("viridis")
    for seg in segmentos(serie, "centroide_x_px_aparente"):
        xs = [float(ln["centroide_x_px_aparente"]) for ln in seg]
        ys = [float(ln["centroide_y_px_aparente"]) for ln in seg]
        ax.plot(xs, ys, "-", color="white", lw=1.2, alpha=0.8)
        ax.scatter(xs, ys, c=[float(ln["instante_s"]) / t_max for ln in seg], cmap=cmap, vmin=0, vmax=1,
                   s=14, edgecolors="black", linewidths=0.3, zorder=3)
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(0, t_max))
    fig.colorbar(sm, ax=ax, fraction=0.046, pad=0.02, label="instante relativo (s)")
    ax.set_title(f"Trajetória aparente do centroide — {resumo['original']}\n"
                 f"fundo: {partida}; origem no topo esquerdo, y para baixo", fontsize=9)
    ax.set_xlabel("x (px aparente)")
    ax.set_ylabel("y (px aparente)")
    fig.tight_layout()
    caminho = saida_dir / "trajetoria.png"
    fig.savefig(caminho)
    plt.close(fig)
    arquivos.append(caminho)

    # séries no tempo
    fig, axs = plt.subplots(3, 1, figsize=(7.5, 7.5), dpi=120, sharex=True)
    for ax, chave, rotulo in ((axs[0], "area_px2_aparente", "área (px² aparente)"),
                              (axs[1], "orientacao_graus_aparente", "orientação (graus, aparente)")):
        for seg in segmentos(serie, chave):
            ax.plot([float(ln["instante_s"]) for ln in seg], [float(ln[chave]) for ln in seg], "o-", ms=3, lw=1)
        ax.set_ylabel(rotulo)
        ax.grid(alpha=0.3)
    for ln in serie:
        if ln["lacuna"]:
            for ax in axs:
                ax.axvspan(float(ln["instante_s"]) - 0.25, float(ln["instante_s"]) + 0.25, color="red", alpha=0.15, lw=0)
    inst = {ln["quadro"]: float(ln["instante_s"]) for ln in serie}
    for trunc, cor, rot in ((0, "C0", "pares sem máscara truncada"), (1, "C1", "pares com máscara truncada")):
        sel = [d for d in deslocs if int(d["truncado"]) == trunc]
        if sel:
            axs[2].plot([(inst[d["quadro_a"]] + inst[d["quadro_b"]]) / 2 for d in sel],
                        [float(d["modulo_px_s_aparente"]) for d in sel], "o", ms=3, color=cor, label=rot)
    axs[2].set_ylabel("|Δc| (px/s aparente)")
    axs[2].set_xlabel("instante relativo ao início do vídeo (s); sem horário UTC")
    axs[2].grid(alpha=0.3)
    if deslocs:
        axs[2].legend(fontsize=7)
    axs[0].set_title(f"Séries temporais — {resumo['original']} ({nota}; faixas vermelhas = lacunas)", fontsize=9)
    fig.tight_layout()
    caminho = saida_dir / "series.png"
    fig.savefig(caminho)
    plt.close(fig)
    arquivos.append(caminho)
    return arquivos

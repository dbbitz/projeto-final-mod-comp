"""Figuras de inspeção e observações (spec 002, US3; FR-013–FR-015; Princípio V).

- Uma figura por quadro do teste, com as caixas de referência (verde) e as previstas acima do limiar
  (laranja, com o escore), cada uma com a classe VP, FP ou FN. Ficam em
  ``data/derived/inspecao/<versao>/consulta-<n>/`` (regeneráveis a partir de ``caixas.csv``).
- Folhas de contatos versionadas na pasta da consulta: ``folha_fp_negativos.png`` (negativos com
  falso positivo, agrupados por tipo) e ``folha_fn.png`` (quadros com falso negativo).
- ``observacoes.md``: notas datadas da inspeção, nunca apagadas.
"""

import json
from pathlib import Path

from PIL import Image, ImageDraw

from ..config import Projeto
from ..erros import ErroValidacao
from ..registro import agora_utc, iso_utc
from .avaliacao import ler_caixas
from .comum import indice_imagens

VERDE, LARANJA, VERMELHO, BRANCO = (40, 200, 80), (255, 140, 0), (230, 40, 40), (255, 255, 255)
MINIATURA = 240


def pasta_consulta(projeto: Projeto, versao: str, consulta: int | None) -> Path:
    base = projeto.avaliacoes / versao
    feitas = sorted(int(p.name.removeprefix("consulta-")) for p in base.glob("consulta-*") if p.is_dir())
    if not feitas:
        raise ErroValidacao(f"'{versao}' ainda não foi avaliada; rode 'plumas detector avaliar'")
    n = feitas[-1] if consulta is None else consulta
    if n not in feitas:
        raise ErroValidacao(f"consulta {n} de '{versao}' não existe (existentes: {feitas})")
    return base / f"consulta-{n}"


def desenhar(caminho_img: Path, linhas: list[dict], titulo: str) -> Image.Image:
    im = Image.open(caminho_img).convert("RGB")
    d = ImageDraw.Draw(im)
    esp = max(2, round(max(im.size) / 300))
    for ln in sorted(linhas, key=lambda x: x["tipo"] != "ref"):  # referências por baixo
        caixa = [float(ln[k]) for k in ("x1_px", "y1_px", "x2_px", "y2_px")]
        if ln["tipo"] == "ref":
            cor = VERDE if ln["classe"] == "VP" else VERMELHO
            texto = f"ref {ln['classe']}"
        else:
            cor = LARANJA
            texto = f"{ln['classe']} {float(ln['escore']):.2f}"
        d.rectangle(caixa, outline=cor, width=esp)
        tx, ty = caixa[0] + esp, max(0, caixa[1] - 12 * esp // 2 - 2) if ln["tipo"] == "prev" else caixa[3] - 14
        d.text((tx, ty), texto, fill=cor)
    d.rectangle([0, 0, im.width, 16], fill=(0, 0, 0))
    d.text((4, 2), titulo, fill=BRANCO)
    return im


def folha(figuras: list[tuple[str, Image.Image]], destino: Path, titulo: str, colunas: int = 6) -> None:
    """Folha de contatos com títulos de seção (``figuras``: (seção, imagem já desenhada))."""
    secoes: dict[str, list[Image.Image]] = {}
    for sec, im in figuras:
        secoes.setdefault(sec, []).append(im)
    linhas_alt = 24 + sum(20 + ((len(v) + colunas - 1) // colunas) * (MINIATURA + 4) for v in secoes.values())
    out = Image.new("RGB", (colunas * (MINIATURA + 4) + 4, max(linhas_alt, 60)), (24, 24, 24))
    d = ImageDraw.Draw(out)
    d.text((6, 4), titulo, fill=BRANCO)
    y = 24
    if not secoes:
        d.text((6, y), "nenhum caso", fill=BRANCO)
    for sec, ims in secoes.items():
        d.text((6, y + 2), f"{sec} ({len(ims)})", fill=BRANCO)
        y += 20
        for k, im in enumerate(ims):
            m = im.copy()
            m.thumbnail((MINIATURA, MINIATURA))
            out.paste(m, (4 + (k % colunas) * (MINIATURA + 4), y + (k // colunas) * (MINIATURA + 4)))
        y += ((len(ims) + colunas - 1) // colunas) * (MINIATURA + 4)
    destino.parent.mkdir(parents=True, exist_ok=True)
    out.save(destino, optimize=True)


def registrar_nota(pasta: Path, texto: str) -> Path:
    caminho = pasta / "observacoes.md"
    if not caminho.exists():
        caminho.write_text(f"# Observações da inspeção: {pasta.parent.name}, {pasta.name}\n", encoding="utf-8")
    with open(caminho, "a", encoding="utf-8") as f:
        f.write(f"\n## {iso_utc(agora_utc())}\n\n{texto.strip()}\n")
    return caminho


def inspecionar(projeto: Projeto, versao: str, consulta: int | None = None, nota: str | None = None) -> dict:
    pasta = pasta_consulta(projeto, versao, consulta)
    quadros = json.loads((pasta / "quadros.json").read_text(encoding="utf-8"))
    caixas = ler_caixas(pasta / "caixas.csv")
    por_quadro: dict[str, list[dict]] = {}
    for c in caixas:
        por_quadro.setdefault(c["quadro"], []).append(c)
    imagens = indice_imagens(projeto)
    destino = projeto.derived / "inspecao" / versao / pasta.name
    arquivos, fp_neg, fn = [], [], []
    for q in quadros:
        linhas = por_quadro.get(q["id"], [])
        n_fp = sum(1 for ln in linhas if ln["classe"] == "FP")
        n_fn = sum(1 for ln in linhas if ln["classe"] == "FN")
        titulo = f"{q['id']}  VP={sum(1 for ln in linhas if ln['tipo'] == 'prev' and ln['classe'] == 'VP')} FP={n_fp} FN={n_fn}"
        im = desenhar(imagens[q["id"]].caminho, linhas, titulo)
        caminho = destino / f"{q['id']}.png"
        caminho.parent.mkdir(parents=True, exist_ok=True)
        im.save(caminho, optimize=True)
        arquivos.append(caminho)
        if q["negativo"] and n_fp:
            fp_neg.append((f"{q.get('tipo_negativo') or 'sem_tipo'} / {q['origem']}", im))
        if n_fn:
            fn.append(("falsos negativos", im))
    fp_neg.sort(key=lambda x: x[0])
    f1, f2 = pasta / "folha_fp_negativos.png", pasta / "folha_fn.png"
    folha(fp_neg, f1, f"{versao} {pasta.name}: negativos com falso positivo, por tipo")
    folha(fn, f2, f"{versao} {pasta.name}: quadros com falso negativo")
    arquivos += [f1, f2]
    if nota:
        arquivos.append(registrar_nota(pasta, nota))
    return {"pasta": destino, "arquivos": arquivos, "n_figuras": len(quadros), "n_folhas": 2}

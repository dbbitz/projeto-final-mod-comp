"""Recorte do D-Fire para o treino (spec 002, H4; FR-016, FR-025, FR-026; research R8).

Fluxo:

1. ``baixar``: baixa o zip oficial para ``data/external/dfire/`` depois de conferir o espaço livre,
   ou registra um zip já baixado (``--zip``, por exemplo num disco externo).
2. ``recortar``: sorteia 600 imagens com fumaça e 400 negativas (sem ``PublicDataset*``), extrai só
   essas, converte os rótulos (``smoke`` → ``pluma``; ``fire`` descartado) e remove quase-duplicatas
   do teste, sorteando substitutas. A lista e os hashes ficam em ``data/metadata/dfire_recorte.yaml``
   (versionado); as imagens ficam em ``data/external/dfire/recorte/`` (fora do git).

Com a lista já gravada, ``recortar`` só reextrai os itens listados e confere os hashes, o que permite
refazer o recorte num clone limpo.
"""

import hashlib
import io
import json
import random
import re
import shutil
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Callable

import imagehash
import yaml
from PIL import Image, UnidentifiedImageError

from . import schemas
from .config import Projeto
from .erros import ErroUso, ErroValidacao, IntegridadeViolada
from .integridade import sha256_arquivo
from .registro import agora_utc, iso_utc, registrar_execucao

USER_AGENT = "plumas-projeto-academico/0.1"
CATEGORIAS_FUMACA = ("so_fumaca", "fogo_e_fumaca")
CATEGORIAS_NEGATIVAS = ("nada", "so_fogo")
_EXT_IMAGEM = (".jpg", ".jpeg", ".png")
CABECALHO = (
    "# Recorte do D-Fire para o treino (spec 002, FR-025/FR-026; research R8). Gerado por\n"
    "# 'plumas dfire recortar'; não editar à mão. As imagens ficam em data/external/dfire/ (fora do git).\n"
)


def caminho_lista(projeto: Projeto) -> Path:
    return projeto.metadata / "dfire_recorte.yaml"


def caminho_fonte(projeto: Projeto) -> Path:
    return projeto.dfire / "zip.json"


def carregar_recorte(projeto: Projeto) -> dict | None:
    p = caminho_lista(projeto)
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else None


def itens_recorte(projeto: Projeto) -> list[dict]:
    dados = carregar_recorte(projeto)
    return dados["itens"] if dados else []


def caminho_imagem_dfire(projeto: Projeto, item: dict) -> Path:
    return projeto.dfire / "recorte" / "images" / f"{item['id']}{PurePosixPath(item['arquivo']).suffix.lower()}"


def caminho_rotulo_dfire(projeto: Projeto, item: dict) -> Path:
    return projeto.dfire / "recorte" / "labels" / f"{item['id']}.txt"


def espaco_livre(pasta: Path) -> int:
    p = Path(pasta).resolve()
    while not p.exists():
        p = p.parent
    return shutil.disk_usage(p).free


# ---------------------------------------------------------------- baixar

def baixar(projeto: Projeto, url: str | None = None, destino: Path | None = None,
           abrir: Callable = urllib.request.urlopen, zip_local: Path | None = None) -> dict:
    """Baixa (ou registra) o zip do D-Fire e grava ``zip.json`` com URL, data, tamanho e SHA-256."""
    cfg = projeto.config["dfire"]
    if zip_local:
        zip_local = Path(zip_local).resolve()
        if not zip_local.is_file():
            raise ErroUso(f"zip não encontrado: {zip_local}")
        caminho = zip_local
        url = url or cfg.get("url")
    else:
        url = url or cfg["url"]
        destino = Path(destino) if destino else projeto.dfire
        destino.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with abrir(req, timeout=60) as resp:
            tamanho = int(resp.headers.get("Content-Length") or 0)
            livre = espaco_livre(destino)
            if not tamanho:
                raise ErroUso("o servidor não informou o tamanho do arquivo; baixe o zip à mão e use "
                              "'plumas dfire baixar --zip <arquivo>'")
            if livre < tamanho * 1.1:
                raise ErroUso(f"espaço insuficiente em {destino}: {livre / 1e9:.2f} GB livres, "
                              f"{tamanho * 1.1 / 1e9:.2f} GB necessários (zip + 10 %). Libere espaço ou "
                              "use --destino num disco externo")
            caminho = destino / "D-Fire.zip"
            parcial = caminho.with_suffix(".zip.parcial")
            with open(parcial, "wb") as f:
                shutil.copyfileobj(resp, f, length=1 << 20)
            parcial.replace(caminho)
    try:
        with zipfile.ZipFile(caminho) as z:
            n_membros = len(z.namelist())
    except zipfile.BadZipFile as exc:
        raise ErroValidacao(f"arquivo não é um zip válido: {caminho} ({exc})") from exc
    info = {"url": url, "repositorio": cfg["repositorio"], "licenca": cfg["licenca"],
            "acesso_utc": iso_utc(agora_utc()), "caminho": str(caminho),
            "tamanho": caminho.stat().st_size, "sha256": sha256_arquivo(caminho), "membros": n_membros}
    caminho_fonte(projeto).parent.mkdir(parents=True, exist_ok=True)
    caminho_fonte(projeto).write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return info


# ---------------------------------------------------------------- índice do zip

def _id(stem: str) -> str:
    return "dfire-" + re.sub(r"[^A-Za-z0-9_.-]", "_", stem)


def indexar_zip(z: zipfile.ZipFile) -> dict[str, dict]:
    """Pares imagem/rótulo do zip, por nome-base. Rótulo ausente = imagem sem rótulo (descartada)."""
    imagens: dict[str, str] = {}
    rotulos: dict[str, str] = {}
    for nome in z.namelist():
        p = PurePosixPath(nome)
        if nome.endswith("/") or p.name.startswith("."):
            continue
        if p.suffix.lower() in _EXT_IMAGEM:
            imagens.setdefault(p.stem, nome)
        elif p.suffix.lower() == ".txt" and "labels" in p.parts:
            rotulos.setdefault(p.stem, nome)
    return {stem: {"imagem": img, "rotulo": rotulos.get(stem)} for stem, img in sorted(imagens.items())}


def ler_rotulo(texto: str) -> list[tuple[int, list[str]]]:
    saida = []
    for linha in texto.splitlines():
        partes = linha.split()
        if len(partes) == 5:
            saida.append((int(float(partes[0])), partes[1:]))
    return saida


def conferir_classes(z: zipfile.ZipFile, indice: dict, cfg: dict) -> dict:
    """Confere o mapeamento de classes pelas contagens do README (tolerância de 2 %)."""
    contagem: Counter = Counter()
    for par in indice.values():
        if par["rotulo"]:
            contagem.update(c for c, _ in ler_rotulo(z.read(par["rotulo"]).decode("utf-8", "replace")))
    esperado = cfg.get("caixas_readme")
    if esperado:
        for nome, id_ in cfg["classes"].items():
            obtido = contagem.get(id_, 0)
            if abs(obtido - esperado[nome]) > 0.02 * esperado[nome]:
                raise ErroValidacao(
                    f"mapeamento de classes do D-Fire não confere: id {id_} ('{nome}') tem {obtido} caixas, "
                    f"o README informa {esperado[nome]}. Contagens por id: {dict(sorted(contagem.items()))}")
    return {str(k): v for k, v in sorted(contagem.items())}


def categoria(rotulo: list[tuple[int, list[str]]], classes: dict) -> tuple[str, int, int]:
    n_fumaca = sum(1 for c, _ in rotulo if c == classes["smoke"])
    n_fogo = sum(1 for c, _ in rotulo if c == classes["fire"])
    if n_fumaca and n_fogo:
        return "fogo_e_fumaca", n_fumaca, n_fogo
    if n_fumaca:
        return "so_fumaca", n_fumaca, n_fogo
    if n_fogo:
        return "so_fogo", n_fumaca, n_fogo
    return "nada", n_fumaca, n_fogo


def converter(rotulo: list[tuple[int, list[str]]], classes: dict) -> str:
    """Só ``smoke`` vira ``pluma`` (classe 0); ``fire`` é descartado (FR-025)."""
    return "".join("0 " + " ".join(coords) + "\n" for c, coords in rotulo if c == classes["smoke"])


def cotas(disponiveis: dict[str, int], total: int, categorias: tuple[str, ...]) -> dict[str, int]:
    """Divide ``total`` entre as categorias, proporcional ao disponível (maiores restos)."""
    soma = sum(disponiveis.get(c, 0) for c in categorias)
    if soma < total:
        raise ErroValidacao(f"imagens insuficientes em {categorias}: {soma} disponíveis, {total} pedidas")
    brutas = {c: total * disponiveis.get(c, 0) / soma for c in categorias}
    saida = {c: int(v) for c, v in brutas.items()}
    for c in sorted(categorias, key=lambda c: (-(brutas[c] - saida[c]), c))[: total - sum(saida.values())]:
        saida[c] += 1
    return saida


# ---------------------------------------------------------------- recortar

def phashes_do_teste(projeto: Projeto) -> dict[str, str]:
    """pHash de cada quadro e negativo do teste da divisão final mais recente."""
    from .detector.comum import item_do_quadro
    from .divisao import carregar_divisao, versoes_existentes
    from .duplicatas import coletar_itens

    finais = [v for v, _ in versoes_existentes(projeto) if carregar_divisao(projeto, v)["estado"] == "final"]
    if not finais:
        raise ErroValidacao("não há divisão final; o recorte precisa conhecer o teste (FR-016)")
    d = carregar_divisao(projeto, finais[-1])
    teste = {i for g in d["grupos"] if g["subconjunto"] == "teste" for i in g["itens"]}
    return {it.id: it.phash for it in coletar_itens(projeto, incluir_dfire=False)
            if item_do_quadro(it.id) in teste or it.original in teste}


def _hash_imagem(dados: bytes, hash_size: int) -> tuple[str, str]:
    with Image.open(io.BytesIO(dados)) as im:
        im.load()
        ph = str(imagehash.phash(im.convert("RGB"), hash_size=hash_size))
    return hashlib.sha256(dados).hexdigest(), ph


def recortar(projeto: Projeto, semente: int | None = None, zip_path: Path | None = None,
             teste: dict[str, str] | None = None) -> dict:
    cfg = projeto.config["dfire"]
    fonte = json.loads(caminho_fonte(projeto).read_text(encoding="utf-8")) if caminho_fonte(projeto).exists() else None
    zip_path = Path(zip_path) if zip_path else (Path(fonte["caminho"]) if fonte else None)
    if not zip_path or not zip_path.is_file():
        raise ErroUso("zip do D-Fire não encontrado; rode 'plumas dfire baixar' (ou --zip)")
    existente = carregar_recorte(projeto)
    with zipfile.ZipFile(zip_path) as z:
        if existente:
            return _reextrair(projeto, z, existente)
        return _sortear(projeto, z, zip_path, fonte, cfg,
                        int(cfg["semente"] if semente is None else semente),
                        phashes_do_teste(projeto) if teste is None else teste)


def _gravar_item(projeto: Projeto, item: dict, dados: bytes, rotulo: str) -> None:
    img, lab = caminho_imagem_dfire(projeto, item), caminho_rotulo_dfire(projeto, item)
    img.parent.mkdir(parents=True, exist_ok=True)
    lab.parent.mkdir(parents=True, exist_ok=True)
    img.write_bytes(dados)
    lab.write_text(rotulo, encoding="utf-8")


def _sortear(projeto: Projeto, z: zipfile.ZipFile, zip_path: Path, fonte: dict | None, cfg: dict,
             semente: int, teste: dict[str, str]) -> dict:
    from .duplicatas import hamming

    classes = cfg["classes"]
    limiar = int(projeto.config["quase_duplicatas"]["limiar_hamming"])
    hash_size = int(projeto.config["quase_duplicatas"]["hash_size"])
    indice = indexar_zip(z)
    contagem_classes = conferir_classes(z, indice, cfg)
    removidos, por_cat = [], {c: [] for c in CATEGORIAS_FUMACA + CATEGORIAS_NEGATIVAS}
    rotulos = {}
    for stem, par in indice.items():
        if PurePosixPath(par["imagem"]).name.startswith(cfg["excluir_prefixo"]):
            continue  # terceiros (HPWREN etc.): fora do sorteio, não entram na lista de removidos
        if not par["rotulo"]:
            removidos.append({"id": _id(stem), "motivo": "sem_rotulo", "substituto": None})
            continue
        rot = ler_rotulo(z.read(par["rotulo"]).decode("utf-8", "replace"))
        rotulos[stem] = rot
        por_cat[categoria(rot, classes)[0]].append(stem)
    disponiveis = {c: len(v) for c, v in por_cat.items()}
    alvo = {**cotas(disponiveis, int(cfg["n_fumaca"]), CATEGORIAS_FUMACA),
            **cotas(disponiveis, int(cfg["n_negativos"]), CATEGORIAS_NEGATIVAS)}
    rng = random.Random(semente)
    itens = []
    for cat in CATEGORIAS_FUMACA + CATEGORIAS_NEGATIVAS:
        ordem = sorted(por_cat[cat])
        rng.shuffle(ordem)
        aceitos, ultimo_removido = 0, None
        for stem in ordem:
            if aceitos == alvo[cat]:
                break
            par, id_ = indice[stem], _id(stem)
            if ultimo_removido is not None:
                ultimo_removido["substituto"] = id_
                ultimo_removido = None
            dados = z.read(par["imagem"])
            try:
                sha, ph = _hash_imagem(dados, hash_size)
            except (UnidentifiedImageError, OSError, ValueError):
                removidos.append(ultimo_removido := {"id": id_, "motivo": "ilegivel", "substituto": None})
                continue
            perto = [(t, hamming(ph, p)) for t, p in teste.items() if hamming(ph, p) <= limiar]
            if perto:
                t, d = min(perto, key=lambda x: x[1])
                removidos.append(ultimo_removido := {"id": id_, "motivo": "quase_duplicata_do_teste",
                                                     "teste": t, "d": d, "substituto": None})
                continue
            _, n_fumaca, n_fogo = categoria(rotulos[stem], classes)
            item = {"id": id_, "arquivo": par["imagem"], "sha256": sha, "phash": ph, "categoria": cat,
                    "n_caixas_pluma": n_fumaca, "n_caixas_fogo_descartadas": n_fogo}
            _gravar_item(projeto, item, dados, converter(rotulos[stem], classes))
            itens.append(item)
            aceitos += 1
        if aceitos < alvo[cat]:
            raise ErroValidacao(f"categoria '{cat}': só {aceitos} de {alvo[cat]} imagens aceitas")
    itens.sort(key=lambda i: i["id"])
    contagens = {
        "disponiveis_sem_publicdataset": disponiveis,
        "sorteadas": dict(Counter(i["categoria"] for i in itens)),
        "caixas_pluma": sum(i["n_caixas_pluma"] for i in itens),
        "caixas_fogo_descartadas": sum(i["n_caixas_fogo_descartadas"] for i in itens),
        "negativas_so_fogo": sum(1 for i in itens if i["categoria"] == "so_fogo"),
        "removidos": dict(Counter(r["motivo"] for r in removidos)),
        "caixas_por_id_no_zip": contagem_classes,
    }
    dados = {
        "fonte": {"repositorio": cfg["repositorio"], "url": (fonte or {}).get("url", cfg.get("url")),
                  "licenca": cfg["licenca"], "acesso_utc": (fonte or {}).get("acesso_utc"),
                  "zip": zip_path.name, "sha256_zip": (fonte or {}).get("sha256") or sha256_arquivo(zip_path),
                  "tamanho_zip": zip_path.stat().st_size},
        "sorteio": {"semente": semente, "n_total": int(cfg["n_total"]), "n_fumaca": int(cfg["n_fumaca"]),
                    "n_negativos": int(cfg["n_negativos"]), "cotas": alvo,
                    "excluido_prefixo": cfg["excluir_prefixo"], "classes": classes,
                    "limiar_hamming_teste": limiar},
        "conversao": "smoke → pluma (classe 0); fire descartado; imagem só com fogo = negativo (FR-025)",
        "itens": itens,
        "removidos": [r for r in removidos if r["motivo"] != "sem_rotulo"],
        "sem_rotulo": sum(1 for r in removidos if r["motivo"] == "sem_rotulo"),
        "contagens": contagens,
    }
    problemas = schemas.erros("dfire_recorte", dados)
    if problemas:
        raise ErroValidacao("recorte inválido", problemas)
    caminho_lista(projeto).parent.mkdir(parents=True, exist_ok=True)
    caminho_lista(projeto).write_text(
        CABECALHO + yaml.safe_dump(dados, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    return dados


def _reextrair(projeto: Projeto, z: zipfile.ZipFile, existente: dict) -> dict:
    """Reextrai os itens já listados, conferindo os hashes (clone limpo)."""
    classes = existente["sorteio"]["classes"]
    indice = {par["imagem"]: par for par in indexar_zip(z).values()}
    for item in existente["itens"]:
        par = indice.get(item["arquivo"])
        if not par:
            raise IntegridadeViolada(f"{item['id']}: {item['arquivo']} não está no zip")
        dados = z.read(par["imagem"])
        if hashlib.sha256(dados).hexdigest() != item["sha256"]:
            raise IntegridadeViolada(f"{item['id']}: SHA-256 diverge do registrado")
        rot = ler_rotulo(z.read(par["rotulo"]).decode("utf-8", "replace")) if par["rotulo"] else []
        _gravar_item(projeto, item, dados, converter(rot, classes))
    return existente


# ---------------------------------------------------------------- CLI

def cli_dfire(projeto: Projeto, args) -> int:
    if args.acao == "baixar":
        with registrar_execucao(projeto, "dfire_baixar", vars(args)) as reg:
            info = baixar(projeto, destino=args.destino, zip_local=args.zip)
            reg.adicionar_saida(caminho_fonte(projeto))
        print(f"zip: {info['caminho']} ({info['tamanho'] / 1e9:.2f} GB, {info['membros']} membros)")
        print(f"sha256: {info['sha256']}")
        return 0
    with registrar_execucao(projeto, "dfire_recortar", vars(args), semente=args.semente) as reg:
        dados = recortar(projeto, args.semente, args.zip)
        reg.adicionar_saida(caminho_lista(projeto))
    c = dados["contagens"]
    print(f"recorte: {len(dados['itens'])} imagens → {projeto.relativo(caminho_lista(projeto))}")
    print(f"  por categoria: {c['sorteadas']}")
    print(f"  caixas convertidas em pluma: {c['caixas_pluma']}; caixas de fogo descartadas: "
          f"{c['caixas_fogo_descartadas']}")
    if dados["removidos"]:
        print(f"  removidos e substituídos: {c['removidos']}")
    return 0

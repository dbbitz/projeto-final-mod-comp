"""Fixtures compartilhadas: projeto temporário e mídias sintéticas (T012).

Nada aqui lê ou escreve em ``media/`` ou ``data/`` do repositório real.
"""

import shutil
from pathlib import Path

import av
import numpy as np
import pytest
import yaml
from PIL import Image

RAIZ_REPO = Path(__file__).resolve().parents[1]


def gerar_video(caminho: Path, segundos: float = 3.0, fps: int = 10, largura: int = 64,
                altura: int = 32, rotacao: int = 0, pts_irregulares: list[float] | None = None) -> Path:
    """Gera um vídeo H.264 sintético. Cada quadro tem um padrão distinto (índice codificado).

    ``pts_irregulares``: lista de instantes (s) para simular taxa variável.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    c = av.open(str(caminho), "w")
    s = c.add_stream("libx264", rate=fps)
    s.width, s.height, s.pix_fmt = largura, altura, "yuv420p"
    s.codec_context.options = {"crf": "18", "g": "1", "bf": "0"}
    from fractions import Fraction
    s.codec_context.time_base = Fraction(1, 1000)
    if rotacao:
        s.set_display_rotation(rotacao)
    tempos = pts_irregulares or [i / fps for i in range(int(round(segundos * fps)))]
    rng = np.random.default_rng(0)
    for i, t in enumerate(tempos):
        arr = rng.integers(0, 255, (altura, largura, 3), dtype=np.uint8)
        arr[: altura // 2, : largura // 2] = (i * 37) % 255
        f = av.VideoFrame.from_ndarray(arr, format="rgb24")
        f.pts = int(round(t * 1000))
        f.time_base = Fraction(1, 1000)
        for p in s.encode(f):
            c.mux(p)
    for p in s.encode():
        c.mux(p)
    c.close()
    return caminho


def gerar_jpeg_exif(caminho: Path, largura: int = 80, altura: int = 40, orientacao: int = 6) -> Path:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    arr = np.zeros((altura, largura, 3), np.uint8)
    arr[:, : largura // 2] = 200
    im = Image.fromarray(arr)
    exif = Image.Exif()
    exif[0x0110] = "Camera Teste"
    exif[0x0112] = orientacao
    ifd = exif.get_ifd(0x8769)
    ifd[0x9003] = "2025:02:02 14:15:14"
    ifd[0x9011] = "-03:00"
    im.save(caminho, "JPEG", exif=exif, quality=95)
    return caminho


@pytest.fixture
def projeto_tmp(tmp_path):
    """Raiz de projeto temporária com a configuração do repositório e ``media/`` sintética."""
    (tmp_path / "configs").mkdir()
    shutil.copy(RAIZ_REPO / "configs" / "dados.yaml", tmp_path / "configs" / "dados.yaml")
    eventos = {"eventos": [
        {"id": "evento-a", "descricao": "evento sintético A", "certeza": "confirmado"},
        {"id": "evento-b", "descricao": "evento sintético B", "certeza": "suspeito"},
    ]}
    (tmp_path / "data" / "metadata").mkdir(parents=True)
    (tmp_path / "data" / "metadata" / "eventos.yaml").write_text(
        yaml.safe_dump(eventos, allow_unicode=True), encoding="utf-8")
    gerar_video(tmp_path / "media" / "video.mp4", rotacao=-90)
    gerar_jpeg_exif(tmp_path / "media" / "foto.jpg")
    return tmp_path


def ficha_valida(**alteracoes) -> dict:
    """Ficha completa e válida de um vídeo, para testes de esquema e usos."""
    f = {
        "id": "video-teste",
        "tipo": "video",
        "arquivo": "video-teste/video.mp4",
        "origem_em_media": "media/video.mp4",
        "sha256": "0" * 64,
        "autoria": "grupo",
        "fonte": "integrante do grupo",
        "licenca": "uso do grupo",
        "inicio_utc": {"valor": "2023-02-12T01:07:00Z", "metodo": "relato", "incerteza": "±60 s"},
        "fuso_original": "-03:00",
        "local": {"lat": -23.5, "lon": -46.5, "incerteza_m": 50, "descricao": "teste"},
        "azimute_graus": "desconhecido",
        "inclinacao_graus": "desconhecido",
        "camera": "desconhecido",
        "resolucao": {"largura": 32, "altura": 64},
        "taxa_quadros": 10.0,
        "duracao_s": 3.0,
        "rotacao_graus": -90,
        "condicoes": ["noite"],
        "camera_estavel": False,
        "pluma_cortada": False,
        "posicao_fonte": "desconhecido",
        "evento": "evento-a",
        "sequencia": "seq-1",
        "observacoes": "",
    }
    f.update(alteracoes)
    return f


def catalogar_sintetico(raiz: Path, origem: str, id_: str, **alteracoes) -> dict:
    """Cataloga um arquivo de ``media/`` do projeto temporário e ajusta a ficha (evento válido etc.)."""
    from plumas.catalogo import gravar_ficha
    from plumas.config import carregar_projeto
    from plumas.catalogo import catalogar

    proj = carregar_projeto(raiz)
    ficha, caminho = catalogar(proj, origem, id_)
    ficha.update({"evento": "evento-a", **alteracoes})
    gravar_ficha(caminho, ficha)
    return ficha


# ---------------------------------------------------------------- etapa 002 (detector)

MODELO_BASE = RAIZ_REPO / "data" / "external" / "modelos" / "yolo26n.pt"


def imagem_com_pluma(caminho: Path, caixa: tuple[int, int, int, int] | None, semente: int,
                     tamanho: int = 64) -> Path:
    """Imagem sintética: ruído escuro e, se ``caixa`` (x1, y1, x2, y2), um retângulo claro."""
    rng = np.random.default_rng(semente)
    arr = rng.integers(0, 60, (tamanho, tamanho, 3), dtype=np.uint8)
    if caixa:
        x1, y1, x2, y2 = caixa
        arr[y1:y2, x1:x2] = 230
    caminho.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr).save(caminho)
    return caminho


def config_detector_teste(epocas: int = 2) -> dict:
    """Configuração do repositório reduzida para treinos de segundos (testes ``lento``)."""
    cfg = yaml.safe_load((RAIZ_REPO / "configs" / "detector.yaml").read_text(encoding="utf-8"))
    cfg["comum"].update({"imgsz": 64, "lote": 4, "threads": 2})
    cfg["minimo_quadros_revisados"] = 2
    for c in cfg["configuracoes"].values():
        c["epocas"] = epocas
    return cfg


def conjunto_sintetico(raiz: Path, cid: str = "c-0000abcd", n_treino: int = 6, n_val: int = 2,
                       fontes: tuple[str, ...] = ("projeto",)) -> Path:
    """Conjunto YOLO montado à mão em ``data/derived/yolo/<cid>`` (sem divisão nem lotes)."""
    import json

    pasta = raiz / "data" / "derived" / "yolo" / cid
    ids = {"train": [], "val": []}
    for sub, n in (("train", n_treino), ("val", n_val)):
        for k in range(n):
            qid = f"sint-{sub}_f{k:06d}"
            caixa = (10 + k, 12, 40 + k, 50) if k % 3 else None
            imagem_com_pluma(pasta / "images" / sub / f"{qid}.png", caixa, semente=k + (100 if sub == "val" else 0))
            rot = "" if caixa is None else (
                f"0 {(caixa[0] + caixa[2]) / 128:.6f} {(caixa[1] + caixa[3]) / 128:.6f} "
                f"{(caixa[2] - caixa[0]) / 64:.6f} {(caixa[3] - caixa[1]) / 64:.6f}\n")
            (pasta / "labels" / sub).mkdir(parents=True, exist_ok=True)
            (pasta / "labels" / sub / f"{qid}.txt").write_text(rot)
            ids[sub].append(qid)
    (pasta / "dados.yaml").write_text(yaml.safe_dump(
        {"path": str(pasta), "train": "images/train", "val": "images/val", "names": {0: "pluma"}}))
    (pasta / "manifesto.json").write_text(json.dumps({
        "id": cid, "divisao": {"versao": 1, "sha256": "0" * 64}, "lotes": {}, "fontes": sorted(fontes),
        "contagens": {}, "treino": ids["train"], "validacao": ids["val"], "excluidos": [],
        "verificacao": {"quadros_do_teste": [], "quase_duplicatas_do_teste": []}}))
    return pasta


@pytest.fixture
def projeto_detector(projeto_tmp):
    """Projeto temporário com o modelo base (cópia local) e a configuração reduzida do detector."""
    if not MODELO_BASE.exists():
        pytest.skip("modelo base ausente em data/external/modelos (rode a T006)")
    destino = projeto_tmp / "data" / "external" / "modelos"
    destino.mkdir(parents=True, exist_ok=True)
    shutil.copy(MODELO_BASE, destino / MODELO_BASE.name)
    return projeto_tmp


def projeto_com_divisao(raiz: Path, finalizar: bool = True) -> dict:
    """Vídeo próprio (teste) + três imagens de terceiros (treino/validação), quadros extraídos,
    quase-duplicatas e divisão v1. ``finalizar`` marca a divisão como final direto no YAML (atalho de
    teste: a finalização real exige negativos públicos e a conferência visual do limiar)."""
    from plumas.__main__ import main

    catalogar_sintetico(raiz, "media/video.mp4", "proprio", autoria="grupo", evento="evento-a",
                        sequencia="seq-proprio")
    for nome, cor in (("t1", 30), ("t2", 90), ("t3", 200)):
        Image.effect_noise((96, 64), 60 + cor).convert("RGB").save(raiz / "media" / f"{nome}.jpg", quality=95)
    catalogar_sintetico(raiz, "media/t1.jpg", "terc-1", autoria="terceiros", evento="evento-b")
    catalogar_sintetico(raiz, "media/t2.jpg", "terc-2", autoria="terceiros", evento="evento-b")
    catalogar_sintetico(raiz, "media/t3.jpg", "terc-3", autoria="terceiros", evento="evento-c")
    eventos = raiz / "data/metadata/eventos.yaml"
    dados = yaml.safe_load(eventos.read_text("utf-8"))
    dados["eventos"].append({"id": "evento-c", "descricao": "C", "certeza": "confirmado"})
    eventos.write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")
    for args in (["extrair"], ["deduplicar"], ["dividir"]):
        assert main(["--raiz", str(raiz), *args]) == 0, args
    caminho = raiz / "data/splits/divisao_v1.yaml"
    d = yaml.safe_load(caminho.read_text("utf-8"))
    if finalizar:
        d["estado"] = "final"
        caminho.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return d


def lote_sintetico(raiz: Path, nome: str, quadros: dict) -> Path:
    """Grava ``data/annotations/<nome>/atributos.json``. ``quadros``: id → lista de caixas
    normalizadas (xc, yc, w, h), ``[]`` para negativo revisado, ou ``None`` para não anotado."""
    import json

    from plumas.config import carregar_projeto
    from plumas.detector.comum import indice_imagens
    from PIL import Image as _Im

    imagens = indice_imagens(carregar_projeto(raiz))
    saida = {}
    for qid, caixas in quadros.items():
        with _Im.open(imagens[qid].caminho) as im:
            w, h = im.size
        lista = []
        for xc, yc, bw, bh in caixas or []:
            lista.append({"rotulo": "pluma", "xc": xc, "yc": yc, "w": bw, "h": bh,
                          "px": {"xtl": (xc - bw / 2) * w, "ytl": (yc - bh / 2) * h,
                                 "xbr": (xc + bw / 2) * w, "ybr": (yc + bh / 2) * h},
                          "tipo_visual": "cinza", "fonte": "desconhecida", "fundida": "nao"})
        saida[qid] = {"estado": "nao_anotado" if caixas is None else "revisado", "largura": w,
                      "altura": h, "caixas": lista}
    pasta = raiz / "data/annotations" / nome
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "atributos.json").write_text(json.dumps(
        {"lote": nome, "unidade": "fração da imagem (aparente)", "quadros": saida}, indent=2))
    return pasta


# ---------------------------------------------------------------- etapa 003 (segmentação)

CONFIG_SAM = RAIZ_REPO / "configs" / "segmentacao.yaml"


def previsoes_sinteticas(raiz: Path, versao: str = "projeto-s42-0000abcd", sem_caixa: tuple[str, ...] = ()) -> dict:
    """Arquivos de previsões no formato da spec 002: uma caixa central por quadro, exceto ``sem_caixa``."""
    import json

    from plumas.config import carregar_projeto
    from plumas.detector.comum import indice_imagens

    proj = carregar_projeto(raiz)
    d = yaml.safe_load((raiz / "data/splits/divisao_v1.yaml").read_text("utf-8"))
    sub = {i: g["subconjunto"] for g in d["grupos"] for i in g["itens"]}
    por_original: dict[str, list] = {}
    for qid, im in sorted(indice_imagens(proj).items()):
        if im.origem != "projeto":
            continue
        with Image.open(im.caminho) as f:
            w, h = f.size
        caixas = [] if qid in sem_caixa else [
            {"xyxy_px": [w * 0.2, h * 0.2, w * 0.8, h * 0.8], "xywh_frac": [0.5, 0.5, 0.6, 0.6],
             "escore": 0.8, "acima_do_limiar": True},
            {"xyxy_px": [0, 0, 4, 4], "xywh_frac": [0, 0, 0.1, 0.1], "escore": 0.1, "acima_do_limiar": False}]
        por_original.setdefault(im.item, []).append({
            "id": qid, "subconjunto": sub[im.item], "dentro_da_amostra": sub[im.item] != "teste",
            "largura": w, "altura": h, "caixas": caixas})
    pasta = raiz / "data/predictions" / versao
    pasta.mkdir(parents=True)
    for orig, qs in por_original.items():
        (pasta / f"{orig}.json").write_text(json.dumps({
            "versao": versao, "original": orig, "limiar_operacional": 0.25, "escore_minimo": 0.001,
            "unidade": "aparente", "divisao": 1, "quadros": qs}))
    return por_original


def execucao_sintetica(raiz: Path, cfg: dict | None = None, sem_caixa: tuple[str, ...] = ()) -> str:
    """Projeto com divisão, previsões sintéticas e uma execução de segmentação com o modelo falso."""
    from plumas.config import carregar_projeto
    from plumas.segmentacao.execucao import caixas_detector, segmentar
    from tests.fakes import SegmentadorFalso

    if not (raiz / "data/splits/divisao_v1.yaml").exists():
        projeto_com_divisao(raiz)
    if not (raiz / "data/predictions/projeto-s42-0000abcd").exists():
        previsoes_sinteticas(raiz, sem_caixa=sem_caixa)
    proj = carregar_projeto(raiz)
    cfg = cfg or yaml.safe_load(CONFIG_SAM.read_text("utf-8"))
    return segmentar(proj, cfg, caixas_detector(proj, "projeto-s42-0000abcd"),
                     segmentador=SegmentadorFalso())["execucao"]

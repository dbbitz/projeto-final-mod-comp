"""Extração de quadros rastreáveis (US2; FR-007, FR-008; research R5).

- Tempo de cada quadro = PTS (``frame.time``) relativo ao primeiro quadro decodificado, o que trata
  corretamente vídeos de taxa variável.
- Para uma taxa ``r``, seleciona, para cada ``k``, o primeiro quadro com ``t ≥ k/r``.
- A rotação do metadado é aplicada por transposição exata (sem interpolação) e registrada.
- Os quadros são gravados em PNG sem metadados variáveis, de modo que a extração repetida produz
  bytes idênticos (SC-003).
"""

import json
import math
import shutil
from datetime import datetime, timedelta, timezone
from importlib import metadata
from pathlib import Path

import av
import imagehash
from PIL import Image, ImageOps

from . import schemas
from .config import Projeto
from .erros import ArquivoIlegivel, ErroPlumas, ErroValidacao
from .fichas import carregar_ficha, conferir_original, listar_ids
from .registro import registrar_execucao
from .valores import DESCONHECIDO, eh_estimado, incerteza_de, valor_de

_EPS = 1e-6
_TRANSPOSICAO = {90: Image.Transpose.ROTATE_90, -90: Image.Transpose.ROTATE_270,
                 270: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180,
                 -180: Image.Transpose.ROTATE_180, -270: Image.Transpose.ROTATE_90}


def rotulo_taxa(taxa: float) -> str:
    return f"fps{taxa:g}-png"


def diretorio_quadros(projeto: Projeto, id_: str, taxa: float) -> Path:
    return projeto.frames / id_ / rotulo_taxa(taxa)


def caminho_resumo(projeto: Projeto, id_: str, taxa: float) -> Path:
    return projeto.quadros_meta / f"{id_}_fps{taxa:g}.json"


def selecionar_tempos(tempos: list[float], taxa: float) -> list[int]:
    """Índices dos quadros selecionados: para cada k, o primeiro com t ≥ k/taxa."""
    selecionados, k = [], 0
    for i, t in enumerate(tempos):
        if t + _EPS >= k / taxa:
            selecionados.append(i)
            k = math.floor(t * taxa + _EPS) + 1
    return selecionados


def rotacionar(im: Image.Image, graus: int) -> Image.Image:
    """Rotação anti-horária em múltiplos de 90° (convenção do PyAV e da ficha)."""
    graus = int(graus) % 360
    graus = graus - 360 if graus > 180 else graus
    if graus == 0:
        return im
    if graus not in _TRANSPOSICAO:
        raise ErroValidacao(f"rotação não suportada: {graus}° (apenas múltiplos de 90°)")
    return im.transpose(_TRANSPOSICAO[graus])


def _instante(inicio, t_s: float):
    if inicio is None or inicio == DESCONHECIDO:
        return DESCONHECIDO
    base = datetime.fromisoformat(valor_de(inicio))
    instante = (base + timedelta(seconds=t_s)).astimezone(timezone.utc)
    texto = instante.strftime("%Y-%m-%dT%H:%M:%S.") + f"{instante.microsecond // 1000:03d}Z"
    if eh_estimado(inicio):
        return {"valor": texto, "incerteza": incerteza_de(inicio)}
    return texto


def _versao(nome: str) -> str:
    try:
        return metadata.version(nome)
    except metadata.PackageNotFoundError:
        return "?"


def _gravar_png(im: Image.Image, caminho: Path) -> None:
    im.save(caminho, "PNG", compress_level=6)


def _registro_quadro(id_: str, indice: int, t_s: float, inicio, im: Image.Image, destino: Path,
                     transformacoes: list[dict], hash_size: int) -> dict:
    from .integridade import sha256_arquivo

    _gravar_png(im, destino)
    return {
        "id": f"{id_}_f{indice:06d}",
        "indice": indice,
        "t_s": round(t_s, 6),
        "instante_utc": _instante(inicio, t_s),
        "arquivo": f"{destino.parent.name}/{destino.name}",
        "sha256": sha256_arquivo(destino),
        "phash": str(imagehash.phash(im, hash_size=hash_size)),
        "transformacoes": [{"ordem": i + 1, **t} for i, t in enumerate(transformacoes)],
        "selecionado_para_anotacao": True,
    }


def _selecionar_em_fluxo(quadros, taxa: float):
    """Versão incremental de :func:`selecionar_tempos`: percorre o vídeo sem guardar os quadros na
    memória e devolve (índice, t, quadro) dos selecionados."""
    t0, k = None, 0
    for i, q in enumerate(quadros):
        if q.time is None:
            raise ArquivoIlegivel("quadro sem PTS")
        t0 = q.time if t0 is None else t0
        t = q.time - t0
        if t + _EPS >= k / taxa:
            yield i, t, q
            k = math.floor(t * taxa + _EPS) + 1


def _quadros_video(caminho: Path, ficha: dict, taxa: float, saida: Path, hash_size: int) -> list[dict]:
    rot = int(ficha.get("rotacao_graus") or 0)
    registros = []
    try:
        with av.open(str(caminho)) as c:
            for i, t, quadro in _selecionar_em_fluxo(c.decode(c.streams.video[0]), taxa):
                registros.append(_processar_quadro(ficha, i, t, quadro, rot, saida, hash_size))
    except av.FFmpegError as exc:
        raise ArquivoIlegivel(f"não foi possível decodificar {caminho}: {exc}") from exc
    except ArquivoIlegivel as exc:
        raise ArquivoIlegivel(f"{caminho}: {exc}") from exc
    if not registros:
        raise ArquivoIlegivel(f"vídeo sem quadros: {caminho}")
    return registros


def _processar_quadro(ficha: dict, i: int, t: float, quadro, rot: int, saida: Path,
                      hash_size: int) -> dict:
    im = quadro.to_image()  # RGB 24 bits
    trans = [{"operacao": "decodificar",
              "parametros": {"biblioteca": f"PyAV {_versao('av')}", "formato_pixel": "rgb24"}}]
    if rot % 360:
        im = rotacionar(im, rot)
        trans.append({"operacao": "rotacionar",
                      "parametros": {"graus": rot, "sentido": "anti-horário",
                                     "origem": "metadado de rotação do vídeo"}})
    trans.append({"operacao": "converter_formato", "parametros": {"para": "png"}})
    nome = saida / f"{ficha['id']}_f{i:06d}.png"
    return _registro_quadro(ficha["id"], i, t, ficha.get("inicio_utc"), im, nome, trans, hash_size)


def _quadro_imagem(caminho: Path, ficha: dict, saida: Path, hash_size: int) -> list[dict]:
    try:
        with Image.open(caminho) as bruto:
            bruto.load()
            orientacao = int(bruto.getexif().get(0x0112, 1) or 1)
            im = ImageOps.exif_transpose(bruto).convert("RGB")
            modo = bruto.mode
    except (OSError, ValueError) as exc:
        raise ArquivoIlegivel(f"não foi possível ler {caminho}: {exc}") from exc
    trans = [{"operacao": "decodificar",
              "parametros": {"biblioteca": f"Pillow {_versao('pillow')}", "modo_original": modo}}]
    if orientacao != 1:
        trans.append({"operacao": "rotacionar",
                      "parametros": {"graus": int(ficha.get("rotacao_graus") or 0), "sentido": "anti-horário",
                                     "origem": f"EXIF Orientation={orientacao}",
                                     "espelhada": orientacao in (2, 4, 5, 7)}})
    trans.append({"operacao": "converter_formato", "parametros": {"para": "png", "modo": "RGB"}})
    nome = saida / f"{ficha['id']}_f000000.png"
    return [_registro_quadro(ficha["id"], 0, 0.0, ficha.get("inicio_utc"), im, nome, trans, hash_size)]


def extrair(projeto: Projeto, id_: str, taxa: float, registro=None) -> dict:
    ficha = carregar_ficha(projeto, id_)
    caminho = conferir_original(projeto, ficha)
    if registro:
        registro.adicionar_entrada(caminho)
    hash_size = int(projeto.config["quase_duplicatas"]["hash_size"])
    saida = diretorio_quadros(projeto, id_, taxa)
    if saida.exists():
        shutil.rmtree(saida)  # derivado regenerável; evita quadros antigos de outra execução
    saida.mkdir(parents=True)
    if ficha["tipo"] == "video":
        quadros = _quadros_video(caminho, ficha, taxa, saida, hash_size)
    else:
        quadros = _quadro_imagem(caminho, ficha, saida, hash_size)
    manifesto = {
        "original": id_,
        "original_sha256": ficha["sha256"],
        "config": {"taxa_quadros": taxa, "formato": "png", "hash_size": hash_size},
        "versoes": {"av": _versao("av"), "pillow": _versao("pillow"), "ImageHash": _versao("ImageHash")},
        "quadros": quadros,
    }
    problemas = schemas.erros("manifesto_quadros", manifesto)
    if problemas:
        raise ErroValidacao("manifesto inválido", problemas)
    caminho_manifesto = saida / "manifesto.json"
    caminho_manifesto.write_text(json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
    resumo = {
        "original": id_,
        "original_sha256": ficha["sha256"],
        "taxa_quadros": taxa,
        "diretorio": projeto.relativo(saida),
        "n_quadros": len(quadros),
        "quadros": [{k: q[k] for k in ("id", "t_s", "sha256", "phash")} for q in quadros],
    }
    destino_resumo = caminho_resumo(projeto, id_, taxa)
    destino_resumo.parent.mkdir(parents=True, exist_ok=True)
    destino_resumo.write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if registro:
        registro.adicionar_saida(caminho_manifesto)
        registro.adicionar_saida(destino_resumo)
    return manifesto


def carregar_manifesto(projeto: Projeto, id_: str, taxa: float) -> dict:
    caminho = diretorio_quadros(projeto, id_, taxa) / "manifesto.json"
    if not caminho.exists():
        raise ErroValidacao(f"quadros de '{id_}' a {taxa:g} qps não extraídos; rode 'plumas extrair'")
    return json.loads(caminho.read_text(encoding="utf-8"))


def gravar_manifesto(projeto: Projeto, manifesto: dict) -> None:
    taxa = manifesto["config"]["taxa_quadros"]
    caminho = diretorio_quadros(projeto, manifesto["original"], taxa) / "manifesto.json"
    caminho.write_text(json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cli_extrair(projeto: Projeto, args) -> int:
    taxa = float(args.taxa or projeto.config["extracao"]["taxa_quadros"])
    ids = args.ids or listar_ids(projeto)
    codigo = 0
    with registrar_execucao(projeto, "extrair", {"ids": ids, "taxa": taxa}) as reg:
        for id_ in ids:
            try:
                m = extrair(projeto, id_, taxa, reg)
                print(f"{id_:<14} {len(m['quadros']):>4} quadros → "
                      f"{projeto.relativo(diretorio_quadros(projeto, id_, taxa))}")
            except ErroPlumas as exc:
                import sys
                print(f"{id_:<14} ERRO: {exc}", file=sys.stderr)
                reg.anotar(f"{id_}: {type(exc).__name__}: {exc}")
                codigo = max(codigo, exc.codigo_saida)
    return codigo

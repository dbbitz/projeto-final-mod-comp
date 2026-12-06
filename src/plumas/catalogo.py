"""Catalogação de originais (US1; FR-001–FR-004; research R2, R4).

Copia o arquivo de entrada para ``data/raw/<id>/`` (nunca altera a origem), confere o SHA-256 da cópia e
cria a ficha ``data/metadata/originais/<id>.yaml``. Só preenche automaticamente o que o arquivo informa
de forma confiável (resolução, taxa, duração, rotação, modelo da câmera). Datas e localização gravadas
no arquivo vão para ``observacoes`` como sugestão: o ``creation_time`` de um MP4 reexportado, por
exemplo, é a data da exportação, não da gravação.
"""

import re
import shutil
from pathlib import Path
from typing import Any

import av
import yaml
from PIL import Image

from .config import Projeto
from .erros import ArquivoIlegivel, ErroValidacao
from .integridade import conferir, sha256_arquivo
from .registro import registrar_execucao
from .valores import DESCONHECIDO

PADRAO_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
EXTENSOES_VIDEO = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}

# EXIF Orientation -> rotação em graus anti-horários (convenção do PyAV) e espelhamento horizontal.
ORIENTACAO_EXIF = {1: (0, False), 2: (0, True), 3: (180, False), 4: (180, True),
                   5: (90, True), 6: (-90, False), 7: (-90, True), 8: (90, False)}

ORDEM_CAMPOS = [
    "id", "tipo", "arquivo", "origem_em_media", "sha256", "autoria", "fonte", "licenca", "inicio_utc",
    "fuso_original", "local", "azimute_graus", "inclinacao_graus", "camera", "resolucao",
    "taxa_quadros", "duracao_s", "rotacao_graus", "condicoes", "camera_estavel", "pluma_cortada",
    "posicao_fonte", "evento", "sequencia", "observacoes",
]


def _orientada(largura: int, altura: int, rotacao: int) -> dict:
    if rotacao % 180 != 0:
        largura, altura = altura, largura
    return {"largura": int(largura), "altura": int(altura)}


def _metadados_video(caminho: Path) -> dict[str, Any]:
    try:
        with av.open(str(caminho)) as c:
            v = c.streams.video[0]
            primeiro = next(c.decode(v))
            rotacao = int(round(primeiro.rotation or 0))
            taxa = float(v.average_rate) if v.average_rate else None
            duracao = c.duration / 1e6 if c.duration else (
                float(v.duration * v.time_base) if v.duration else None)
            sugestoes = {k: c.metadata[k] for k in ("creation_time", "location") if k in c.metadata}
            sugestoes.update({f"stream.{k}": v.metadata[k] for k in ("creation_time",) if k in v.metadata})
            return {
                "tipo": "video",
                "resolucao": _orientada(primeiro.width, primeiro.height, rotacao),
                "taxa_quadros": round(taxa, 4) if taxa else None,
                "duracao_s": round(duracao, 4) if duracao is not None else None,
                "rotacao_graus": rotacao,
                "camera": DESCONHECIDO,
                "sugestoes": sugestoes,
            }
    except (av.FFmpegError, StopIteration, IndexError) as exc:
        raise ArquivoIlegivel(f"não foi possível ler o vídeo {caminho}: {exc}") from exc


def _metadados_imagem(caminho: Path) -> dict[str, Any]:
    try:
        with Image.open(caminho) as im:
            im.load()
            exif = im.getexif()
            orientacao = int(exif.get(0x0112, 1) or 1)
            rotacao, espelhada = ORIENTACAO_EXIF.get(orientacao, (0, False))
            ifd = exif.get_ifd(0x8769)
            sugestoes = {}
            for nome, tag in (("DateTimeOriginal", 0x9003), ("OffsetTimeOriginal", 0x9011)):
                if tag in ifd:
                    sugestoes[nome] = str(ifd[tag])
            gps = exif.get_ifd(0x8825)
            if gps:
                sugestoes["GPS"] = {str(k): str(v) for k, v in gps.items()}
            if espelhada:
                sugestoes["espelhamento_exif"] = f"Orientation={orientacao}"
            marca = str(exif.get(0x010F, "")).strip()
            modelo = str(exif.get(0x0110, "")).strip()
            camera = " ".join(p for p in (marca, modelo) if p) or DESCONHECIDO
            return {
                "tipo": "imagem",
                "resolucao": _orientada(im.width, im.height, rotacao),
                "taxa_quadros": None,
                "duracao_s": None,
                "rotacao_graus": rotacao,
                "camera": camera,
                "sugestoes": sugestoes,
            }
    except (OSError, ValueError) as exc:
        raise ArquivoIlegivel(f"não foi possível ler a imagem {caminho}: {exc}") from exc


def ler_metadados_arquivo(caminho: Path | str) -> dict[str, Any]:
    caminho = Path(caminho)
    if caminho.suffix.lower() in EXTENSOES_VIDEO:
        return _metadados_video(caminho)
    return _metadados_imagem(caminho)


def _texto_sugestoes(sugestoes: dict) -> str:
    if not sugestoes:
        return ""
    partes = [f"{k}={v}" for k, v in sugestoes.items()]
    return ("Metadados do arquivo (sugestões; conferir antes de usar como valor): "
            + "; ".join(partes))


def caminho_ficha(projeto: Projeto, id_: str) -> Path:
    return projeto.originais / f"{id_}.yaml"


def gravar_ficha(caminho: Path, ficha: dict) -> None:
    ordenada = {k: ficha[k] for k in ORDEM_CAMPOS if k in ficha}
    ordenada.update({k: v for k, v in ficha.items() if k not in ordenada})
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(
        yaml.safe_dump(ordenada, allow_unicode=True, sort_keys=False, width=100), encoding="utf-8")


def catalogar(projeto: Projeto, origem: Path | str, id_: str) -> tuple[dict, Path]:
    if not PADRAO_ID.match(id_):
        raise ErroValidacao(f"id inválido '{id_}': use letras minúsculas, dígitos e hífens")
    origem = Path(origem)
    if not origem.is_absolute():
        origem = projeto.raiz / origem
    if not origem.is_file():
        raise ErroValidacao(f"arquivo de origem não encontrado: {origem}")
    destino_ficha = caminho_ficha(projeto, id_)
    destino_dir = projeto.raw / id_
    if destino_ficha.exists() or destino_dir.exists():
        raise ErroValidacao(f"o id '{id_}' já está catalogado")
    sha = sha256_arquivo(origem)
    for outra in sorted(projeto.originais.glob("*.yaml")):
        dados = yaml.safe_load(outra.read_text(encoding="utf-8")) or {}
        if dados.get("sha256") == sha:
            raise ErroValidacao(f"este arquivo já está catalogado como '{dados.get('id', outra.stem)}'")

    meta = ler_metadados_arquivo(origem)  # antes de copiar: arquivo ilegível não entra no catálogo

    destino = destino_dir / origem.name
    tmp = destino_dir.with_name(f".{id_}.copiando")
    if tmp.exists():
        shutil.rmtree(tmp)
    try:
        tmp.mkdir(parents=True)
        shutil.copy2(origem, tmp / origem.name)
        conferir(tmp / origem.name, sha)
        tmp.rename(destino_dir)  # o id só aparece em data/raw/ depois da cópia conferida
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise

    ficha = {
        "id": id_,
        "tipo": meta["tipo"],
        "arquivo": f"{id_}/{origem.name}",
        "origem_em_media": projeto.relativo(origem),
        "sha256": sha,
        "autoria": "desconhecida",
        "fonte": DESCONHECIDO,
        "licenca": DESCONHECIDO,
        "inicio_utc": DESCONHECIDO,
        "fuso_original": DESCONHECIDO,
        "local": DESCONHECIDO,
        "azimute_graus": DESCONHECIDO,
        "inclinacao_graus": DESCONHECIDO,
        "camera": meta["camera"],
        "resolucao": meta["resolucao"],
        "taxa_quadros": meta["taxa_quadros"],
        "duracao_s": meta["duracao_s"],
        "rotacao_graus": meta["rotacao_graus"],
        "condicoes": [],
        "camera_estavel": DESCONHECIDO,
        "pluma_cortada": DESCONHECIDO,
        "posicao_fonte": DESCONHECIDO,
        "evento": DESCONHECIDO,
        "sequencia": id_,
        "observacoes": _texto_sugestoes(meta["sugestoes"]),
    }
    gravar_ficha(destino_ficha, ficha)
    return ficha, destino_ficha


def cli_catalogar(projeto: Projeto, args) -> int:
    with registrar_execucao(projeto, "catalogar", {"origem": args.origem, "id": args.id}) as reg:
        origem = Path(args.origem)
        reg.adicionar_entrada(origem if origem.is_absolute() else projeto.raiz / origem)
        ficha, caminho = catalogar(projeto, args.origem, args.id)
        reg.adicionar_saida(projeto.raw / ficha["arquivo"])
        reg.adicionar_saida(caminho)
    desconhecidos = [k for k, v in ficha.items() if v == DESCONHECIDO]
    print(f"{ficha['id']}  sha256={ficha['sha256']}")
    print(f"  ficha: {projeto.relativo(caminho)}")
    print("  campos desconhecidos (preencher à mão se souber): " + ", ".join(desconhecidos))
    return 0

"""Pedido ao ERA5 a partir da ficha do original (spec 005, US1; FR-001, FR-002; research R2).

O pedido é determinístico: mesma ficha e mesma configuração → mesmo arquivo, byte a byte (SC-002).
Nenhum valor é suposto: original sem local ou sem início em UTC é recusado.
"""

import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .. import schemas
from ..config import Projeto
from ..detector.comum import hash8
from ..erros import ErroValidacao
from ..fichas import carregar_ficha
from ..integridade import sha256_arquivo
from ..valores import incerteza_de, valor_de


def _utc(texto: str) -> datetime:
    dt = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ErroValidacao(f"horário sem fuso: {texto}")
    return dt.astimezone(timezone.utc)


def iso(dt: datetime) -> str:
    s = dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return s.replace(".000Z", "Z")


def _segundos(incerteza) -> float:
    if not incerteza:
        return 0.0
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(s|min|h)\b", str(incerteza))
    if not m:
        return 0.0
    n = float(m.group(1).replace(",", "."))
    return n * {"s": 1, "min": 60, "h": 3600}[m.group(2)]


def ponto_e_tempo(ficha: dict) -> dict:
    """Local e instantes do vídeo a partir da ficha; recusa campos desconhecidos (FR-001)."""
    faltando = []
    local = valor_de(ficha.get("local"))
    if not isinstance(local, dict) or local.get("lat") is None or local.get("lon") is None:
        faltando.append("local (lat/lon)")
    inicio = valor_de(ficha.get("inicio_utc"))
    if inicio is None:
        faltando.append("inicio_utc")
    if faltando:
        raise ErroValidacao(f"o original '{ficha.get('id')}' não tem {' nem '.join(faltando)}; o ERA5 exige "
                            "local e horário conhecidos (nenhum valor é suposto)")
    ini = _utc(inicio)
    dur = float(ficha.get("duracao_s") or 0.0)
    return {"ponto": {"lat": float(local["lat"]), "lon": float(local["lon"]),
                      "alt_m": local.get("alt_m"), "incerteza_m": local.get("incerteza_m", "desconhecido")},
            "inicio": ini, "fim": ini + timedelta(seconds=dur),
            "incerteza_s": _segundos(incerteza_de(ficha.get("inicio_utc")))}


def area(lat: float, lon: float, margem: float, grade: float) -> list[float]:
    """[N, O, S, L] com a margem, arredondada para fora na grade."""
    def baixo(x):
        return round(math.floor(round(x / grade, 9)) * grade, 6)

    def cima(x):
        return round(math.ceil(round(x / grade, 9)) * grade, 6)

    return [cima(lat + margem), baixo(lon - margem), baixo(lat - margem), cima(lon + margem)]


def janela(inicio: datetime, fim: datetime, horas: int) -> list[datetime]:
    a = inicio.replace(minute=0, second=0, microsecond=0) - timedelta(hours=horas)
    b = fim.replace(minute=0, second=0, microsecond=0)
    if b < fim:
        b += timedelta(hours=1)
    b += timedelta(hours=horas)
    n = int((b - a).total_seconds() // 3600)
    return [a + timedelta(hours=k) for k in range(n + 1)]


def montar_pedido(projeto: Projeto, original: str, cfg: dict) -> dict:
    ficha = carregar_ficha(projeto, original)
    pt = ponto_e_tempo(ficha)
    hs = janela(pt["inicio"], pt["fim"], int(cfg["janela_horas"]))
    ar = area(pt["ponto"]["lat"], pt["ponto"]["lon"], float(cfg["area_margem_graus"]), float(cfg["grade_graus"]))
    request = {
        "product_type": [cfg["produto"]["product_type"]],
        "variable": list(cfg["variaveis"]),
        "year": sorted({f"{h.year:04d}" for h in hs}),
        "month": sorted({f"{h.month:02d}" for h in hs}),
        "day": sorted({f"{h.day:02d}" for h in hs}),
        "time": sorted({f"{h.hour:02d}:00" for h in hs}),
        "data_format": cfg["formato"], "download_format": "unarchived", "area": ar}
    corpo = {
        "original": original,
        "ficha_sha256": sha256_arquivo(projeto.originais / f"{original}.yaml"),
        "ponto": pt["ponto"], "inicio_utc": iso(pt["inicio"]), "fim_utc": iso(pt["fim"]),
        "incerteza_s": pt["incerteza_s"],
        "janela": {"inicio": iso(hs[0]), "fim": iso(hs[-1]), "horas": [iso(h) for h in hs]},
        "area": ar,
        "cds": {"dataset": cfg["produto"]["nome"], "request": request},
        "produto": {k: cfg["produto"][k] for k in ("nome", "doi", "licenca")},
        "variaveis": {v["curto"]: v["unidade"] for v in cfg["variaveis"].values()}}
    pedido = {"id": f"{original}-{hash8(corpo)}", **corpo}
    problemas = schemas.erros("pedido_era5", pedido)
    if problemas:
        raise ErroValidacao("pedido inválido", problemas)
    return pedido


def caminho_pedido(projeto: Projeto, id_: str) -> Path:
    return projeto.era5 / "pedidos" / f"{id_}.json"


def gravar_pedido(projeto: Projeto, pedido: dict) -> tuple[Path, bool]:
    """Grava o pedido; devolve (caminho, novo). Um pedido existente nunca é regravado."""
    caminho = caminho_pedido(projeto, pedido["id"])
    texto = json.dumps(pedido, ensure_ascii=False, indent=1) + "\n"
    if caminho.exists():
        if caminho.read_text("utf-8") != texto:
            raise ErroValidacao(f"o pedido {pedido['id']} já existe com outro conteúdo")
        return caminho, False
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto, encoding="utf-8")
    return caminho, True


def carregar_pedido(projeto: Projeto, id_: str) -> dict:
    caminho = caminho_pedido(projeto, id_)
    if not caminho.exists():
        raise ErroValidacao(f"pedido não encontrado: {id_} (rode 'plumas era5 pedido')")
    return json.loads(caminho.read_text("utf-8"))


def pedidos_do_original(projeto: Projeto, original: str) -> list[str]:
    pasta = projeto.era5 / "pedidos"
    return sorted(p.stem for p in pasta.glob(f"{original}-*.json")) if pasta.exists() else []

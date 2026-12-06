"""Leitura, conferência e registro do arquivo ERA5 (spec 005, US1; FR-005–FR-007; research R4, R9).

A leitura é tolerante às variantes do CDS: tempo em ``valid_time`` ou ``time``; longitudes de 0 a 360;
latitudes decrescentes; dimensões ``number``/``expver`` de tamanho 1; zip com vários NetCDF. Valores
ausentes viram ``NaN`` e nunca são preenchidos.
"""

import io
import json
import shutil
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .. import schemas
from ..config import Projeto
from ..erros import ErroValidacao, IntegridadeViolada
from ..integridade import sha256_arquivo
from ..registro import agora_utc, iso_utc
from .pedido import _utc

TOL = 1e-6


@dataclass
class DadosERA5:
    tempos: list[datetime]
    lats: np.ndarray                     # crescente
    lons: np.ndarray                     # crescente, em [−180, 180)
    variaveis: dict[str, np.ndarray] = field(default_factory=dict)   # curto → (tempo, lat, lon)
    expver: list[str] = field(default_factory=list)

    def indice_tempo(self) -> dict[datetime, int]:
        return {t: i for i, t in enumerate(self.tempos)}


def _ler_dataset(ds, dados: DadosERA5 | None) -> DadosERA5:
    import netCDF4

    nome_t = "valid_time" if "valid_time" in ds.variables else ("time" if "time" in ds.variables else None)
    if nome_t is None:
        raise ErroValidacao("arquivo ERA5 sem variável de tempo (valid_time ou time)")
    vt = ds.variables[nome_t]
    tempos = [datetime(d.year, d.month, d.day, d.hour, d.minute, d.second, tzinfo=timezone.utc)
              for d in netCDF4.num2date(vt[:], vt.units, getattr(vt, "calendar", "standard"),
                                        only_use_cftime_datetimes=False, only_use_python_datetimes=True)]
    lats = np.asarray(ds.variables["latitude"][:], float)
    lons = np.asarray(ds.variables["longitude"][:], float)
    lons = np.where(lons >= 180.0, lons - 360.0, lons)
    ordem_lat, ordem_lon, ordem_t = np.argsort(lats), np.argsort(lons), np.argsort([t.timestamp() for t in tempos])
    expver = []
    if "expver" in ds.variables:
        expver = sorted({str(x) for x in np.atleast_1d(ds.variables["expver"][:])})
    if dados is None:
        dados = DadosERA5([tempos[i] for i in ordem_t], lats[ordem_lat], lons[ordem_lon], {}, expver)
    else:
        if [tempos[i] for i in ordem_t] != dados.tempos or not np.allclose(lats[ordem_lat], dados.lats) \
                or not np.allclose(lons[ordem_lon], dados.lons):
            raise ErroValidacao("os arquivos do zip têm grades ou tempos diferentes")
        dados.expver = sorted(set(dados.expver) | set(expver))
    coords = {nome_t, "latitude", "longitude", "expver", "number"}
    for nome, var in ds.variables.items():
        if nome in coords or var.ndim < 3:
            continue
        dims = list(var.dimensions)
        x = np.ma.filled(np.ma.asarray(var[:], dtype=float), np.nan)
        for k in [i for i, d in enumerate(dims) if d not in (nome_t, "latitude", "longitude")][::-1]:
            if x.shape[k] != 1:
                raise ErroValidacao(f"{nome}: dimensão extra '{dims[k]}' com mais de um valor")
            x = np.take(x, 0, axis=k)
            dims.pop(k)
        x = np.transpose(x, [dims.index(nome_t), dims.index("latitude"), dims.index("longitude")])
        dados.variaveis[nome] = x[ordem_t][:, ordem_lat][:, :, ordem_lon]
    return dados


def ler(caminho: Path) -> DadosERA5:
    import netCDF4

    caminho = Path(caminho)
    dados = None
    if zipfile.is_zipfile(caminho):
        with zipfile.ZipFile(caminho) as z:
            membros = sorted(n for n in z.namelist() if n.endswith(".nc"))
            if not membros:
                raise ErroValidacao("zip do ERA5 sem arquivos .nc")
            for n in membros:
                with netCDF4.Dataset(n, memory=z.read(n)) as ds:
                    dados = _ler_dataset(ds, dados)
        return dados
    try:
        with netCDF4.Dataset(caminho) as ds:
            return _ler_dataset(ds, None)
    except OSError as exc:
        raise ErroValidacao(f"não foi possível ler {caminho.name} como NetCDF ({exc})") from exc


def conferir(dados: DadosERA5, pedido: dict) -> list[str]:
    """Problemas do arquivo em relação ao pedido (lista vazia = confere)."""
    problemas = []
    faltando = sorted(set(pedido["variaveis"]) - set(dados.variaveis))
    if faltando:
        problemas.append(f"variáveis faltando: {', '.join(faltando)}")
    tempos = set(dados.tempos)
    horas = [_utc(h) for h in pedido["janela"]["horas"]]
    sem = [h for h in horas if h not in tempos]
    if sem:
        problemas.append(f"{len(sem)} horas da janela faltando (ex.: {sem[0].isoformat()})")
    n, w, s, e = pedido["area"]
    if dados.lats.min() > s + TOL or dados.lats.max() < n - TOL or dados.lons.min() > w + TOL or dados.lons.max() < e - TOL:
        problemas.append(f"área do arquivo [{dados.lats.max()}, {dados.lons.min()}, {dados.lats.min()}, "
                         f"{dados.lons.max()}] não cobre a do pedido {pedido['area']}")
    if len(dados.expver) > 1:
        problemas.append(f"expver com mais de um valor ({', '.join(dados.expver)}): mistura dados preliminares")
    return problemas


def caminho_registro(projeto: Projeto, pedido_id: str) -> Path:
    return projeto.raw_era5 / f"{pedido_id}.registro.json"


def carregar_registro(projeto: Projeto, pedido_id: str) -> dict:
    c = caminho_registro(projeto, pedido_id)
    if not c.exists():
        raise ErroValidacao(f"o pedido {pedido_id} não tem arquivo registrado; rode 'plumas era5 baixar' ou "
                            "'plumas era5 registrar' (veja docs/ERA5_CDS.md)")
    return json.loads(c.read_text("utf-8"))


def arquivo_conferido(projeto: Projeto, pedido_id: str) -> tuple[Path, dict]:
    """Caminho do arquivo registrado, com o SHA-256 conferido (Princípio I)."""
    reg = carregar_registro(projeto, pedido_id)
    caminho = projeto.raiz / reg["arquivo"]
    if not caminho.exists():
        raise ErroValidacao(f"arquivo registrado não encontrado: {reg['arquivo']}")
    sha = sha256_arquivo(caminho)
    if sha != reg["sha256"]:
        raise IntegridadeViolada(caminho, reg["sha256"], sha)
    return caminho, reg


def registrar(projeto: Projeto, cfg: dict, pedido: dict, origem: Path, obtido_por: str,
              servico: str | None = None) -> tuple[dict, bool]:
    """Confere ``origem`` contra o pedido e registra uma cópia imutável. Devolve (registro, novo)."""
    origem = Path(origem)
    sha = sha256_arquivo(origem)
    c_reg = caminho_registro(projeto, pedido["id"])
    if c_reg.exists():
        reg = json.loads(c_reg.read_text("utf-8"))
        if reg["sha256"] == sha:
            return reg, False
        raise ErroValidacao(f"divergência: o pedido {pedido['id']} já tem um arquivo registrado com outro conteúdo",
                            [f"registrado: {reg['sha256']}", f"novo: {sha}"])
    dados = ler(origem)
    problemas = conferir(dados, pedido)
    if problemas:
        raise ErroValidacao(f"o arquivo não confere com o pedido {pedido['id']}", problemas)
    tamanho = origem.stat().st_size
    versionado = tamanho <= float(cfg["limite_versionar_mb"]) * 1e6
    sufixo = ".zip" if zipfile.is_zipfile(origem) else ".nc"
    destino = (projeto.raw_era5 if versionado else projeto.external_era5) / f"{pedido['id']}{sufixo}"
    if destino.exists() and sha256_arquivo(destino) != sha:
        raise ErroValidacao(f"{projeto.relativo(destino)} já existe com outro conteúdo; nada foi sobrescrito")
    destino.parent.mkdir(parents=True, exist_ok=True)
    if origem.resolve() != destino.resolve():
        shutil.copyfile(origem, destino)
    reg = {"pedido": pedido["id"], "arquivo": projeto.relativo(destino), "sha256": sha, "tamanho": tamanho,
           "obtido_por": obtido_por, "obtido_em": iso_utc(agora_utc()), "servico": servico,
           "versionado": versionado,
           "conferencia": {"ok": True, "variaveis": sorted(dados.variaveis), "horas": len(dados.tempos),
                           "area": [float(dados.lats.max()), float(dados.lons.min()), float(dados.lats.min()),
                                    float(dados.lons.max())],
                           "expver": dados.expver, "problemas": []}}
    problemas = schemas.erros("registro_era5", reg)
    if problemas:
        raise ErroValidacao("registro inválido", problemas)
    c_reg.parent.mkdir(parents=True, exist_ok=True)
    c_reg.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return reg, True

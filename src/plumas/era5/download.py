"""Download pelo Copernicus CDS (spec 005, US1; FR-003; research R3).

Credenciais ficam fora do repositório: ``~/.cdsapirc`` (ou ``CDSAPI_URL``/``CDSAPI_KEY``). Este módulo
só verifica se elas existem; nunca lê, copia ou registra o conteúdo. O cliente é injetável, e os
testes usam um falso, sem rede.
"""

import os
from pathlib import Path

from ..config import Projeto
from ..erros import ErroValidacao
from .arquivo import caminho_registro, registrar

SERVICO = "cds.climate.copernicus.eu"
GUIA = "docs/ERA5_CDS.md"


def arquivo_credenciais() -> Path:
    return Path(os.environ.get("CDSAPI_RC") or Path.home() / ".cdsapirc")


def credenciais_disponiveis() -> bool:
    if os.environ.get("CDSAPI_URL") and os.environ.get("CDSAPI_KEY"):
        return True
    return arquivo_credenciais().is_file()


def _cliente_cds():
    import cdsapi

    return cdsapi.Client(quiet=True, progress=False)


def baixar(projeto: Projeto, cfg: dict, pedido: dict, cliente=None) -> tuple[dict, bool]:
    """Baixa o arquivo do pedido e o registra (``obtido_por: cds``); devolve (registro, novo)."""
    import json

    c_reg = caminho_registro(projeto, pedido["id"])
    if c_reg.exists():
        return json.loads(c_reg.read_text("utf-8")), False
    if cliente is None:
        if not credenciais_disponiveis():
            raise ErroValidacao(f"credenciais do CDS não encontradas ({arquivo_credenciais()} ou CDSAPI_URL/"
                                f"CDSAPI_KEY); siga o passo a passo em {GUIA}")
        cliente = _cliente_cds()
    tmp = projeto.raw_era5 / f".{pedido['id']}.baixando"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    try:
        try:
            cliente.retrieve(pedido["cds"]["dataset"], pedido["cds"]["request"], str(tmp))
        except Exception as exc:          # erros do CDS: licença não aceita, chave inválida, fila etc.
            raise ErroValidacao(f"o CDS recusou o pedido {pedido['id']}: {str(exc)[:500]} (veja {GUIA})") from exc
        if not tmp.exists() or tmp.stat().st_size == 0:
            raise ErroValidacao("o CDS não devolveu arquivo")
        return registrar(projeto, cfg, pedido, tmp, "cds", SERVICO)
    finally:
        tmp.unlink(missing_ok=True)

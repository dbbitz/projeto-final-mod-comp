"""Fichas de metadados: carga, validação e usos permitidos (US1; FR-002–FR-006)."""

import json
from pathlib import Path

import yaml

from . import schemas
from .config import Projeto
from .erros import ErroValidacao, IntegridadeViolada
from .integridade import conferir
from .registro import agora_utc, iso_utc, registrar_execucao
from .valores import DESCONHECIDO, eh_conhecido, valor_de

USOS = ("teste_positivo", "treino_validacao", "P3", "P4")


def listar_ids(projeto: Projeto) -> list[str]:
    return sorted(p.stem for p in projeto.originais.glob("*.yaml"))


def carregar_ficha(projeto: Projeto, id_: str) -> dict:
    caminho = projeto.originais / f"{id_}.yaml"
    if not caminho.exists():
        raise ErroValidacao(f"ficha não encontrada: {id_}")
    return yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}


def carregar_eventos(projeto: Projeto) -> dict[str, dict]:
    if not projeto.eventos.exists():
        return {}
    dados = yaml.safe_load(projeto.eventos.read_text(encoding="utf-8")) or {}
    return {e["id"]: e for e in dados.get("eventos", [])}


def erros_esquema(ficha: dict) -> list[str]:
    return schemas.erros("ficha_original", ficha)


def caminho_original(projeto: Projeto, ficha: dict) -> Path:
    return projeto.raw / ficha["arquivo"]


def conferir_original(projeto: Projeto, ficha: dict) -> Path:
    """Confere o SHA-256 do original antes de qualquer processamento (FR-002)."""
    caminho = caminho_original(projeto, ficha)
    if not caminho.is_file():
        raise IntegridadeViolada(caminho, ficha.get("sha256", "?"), "arquivo ausente")
    conferir(caminho, ficha["sha256"])
    return caminho


def usos_permitidos(ficha: dict) -> tuple[list[str], dict[str, list[str]]]:
    """Calcula os usos permitidos e, para cada uso bloqueado, os motivos (FR-005)."""
    bloqueios: dict[str, list[str]] = {}
    video = ficha.get("tipo") == "video"
    grupo = ficha.get("autoria") == "grupo"

    b = []
    if not grupo:
        b.append(f"autoria = {ficha.get('autoria')} (o teste exige material do grupo)")
    if not video:
        b.append("tipo = imagem (positivos do teste vêm do vídeo próprio)")
    if b:
        bloqueios["teste_positivo"] = b

    if grupo:
        bloqueios["treino_validacao"] = ["autoria = grupo (reservado ao teste)"]

    b = []
    if not video:
        b.append("tipo = imagem (P3 exige vídeo)")
    estavel = ficha.get("camera_estavel")
    if valor_de(estavel) is not True:
        b.append(f"camera_estavel = {_mostrar(estavel)}")
    cortada = ficha.get("pluma_cortada")
    if valor_de(cortada) is not False:
        b.append(f"pluma_cortada = {_mostrar(cortada)}")
    if b:
        bloqueios["P3"] = b

    b = ["P3 bloqueada"] if "P3" in bloqueios else []
    for campo in ("inicio_utc", "local", "azimute_graus"):
        if not eh_conhecido(ficha.get(campo)):
            b.append(f"{campo} = desconhecido")
    if b:
        bloqueios["P4"] = b

    usos = [u for u in USOS if u not in bloqueios]
    return usos, bloqueios


def _mostrar(v) -> str:
    v = valor_de(v)
    if v is None:
        return DESCONHECIDO
    return str(v).lower() if isinstance(v, bool) else str(v)


def campos_desconhecidos(ficha: dict) -> list[str]:
    saida = [k for k, v in ficha.items() if v == DESCONHECIDO]
    local = ficha.get("local")
    if isinstance(local, dict) and local.get("incerteza_m") == DESCONHECIDO:
        saida.append("local.incerteza_m")
    return saida


def validar_original(projeto: Projeto, id_: str, eventos: dict) -> dict:
    ficha = carregar_ficha(projeto, id_)
    erros = erros_esquema(ficha)
    if ficha.get("id") != id_:
        erros.append(f"id: '{ficha.get('id')}' difere do nome do arquivo '{id_}.yaml'")
    evento = ficha.get("evento")
    if evento not in eventos:
        erros.append(f"evento: '{evento}' não existe em data/metadata/eventos.yaml")
    integridade = "ok"
    try:
        conferir_original(projeto, ficha)
    except IntegridadeViolada as exc:
        integridade = f"violada: {exc}"
    except KeyError:
        integridade = "sem sha256/arquivo na ficha"
    usos, bloqueios = usos_permitidos(ficha) if not erros else ([], {})
    return {
        "id": id_,
        "valida": not erros,
        "erros": erros,
        "integridade": integridade,
        "autoria": ficha.get("autoria"),
        "usos": usos,
        "bloqueios": bloqueios,
        "desconhecidos": campos_desconhecidos(ficha),
    }


def validar_catalogo(projeto: Projeto, ids: list[str] | None = None) -> tuple[dict, int]:
    eventos = carregar_eventos(projeto)
    ids = ids or listar_ids(projeto)
    itens = [validar_original(projeto, i, eventos) for i in ids]
    codigo = 0
    for it in itens:
        if it["integridade"] != "ok":
            codigo = max(codigo, 3)
        if not it["valida"]:
            codigo = max(codigo, 2)
    relatorio = {"gerado_em": iso_utc(agora_utc()), "originais": itens}
    return relatorio, codigo


def cli_validar(projeto: Projeto, args) -> int:
    with registrar_execucao(projeto, "validar", {"ids": args.ids}) as reg:
        relatorio, codigo = validar_catalogo(projeto, args.ids)
        destino = projeto.metadata / "relatorio_validacao.json"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        reg.adicionar_saida(destino)
        reg.anotar(f"código de saída {codigo}")
    for it in relatorio["originais"]:
        estado = "ok" if it["valida"] and it["integridade"] == "ok" else "PROBLEMA"
        print(f"{it['id']:<14} [{estado}] autoria={it['autoria']}  usos={', '.join(it['usos']) or '—'}")
        for uso, motivos in it["bloqueios"].items():
            print(f"    bloqueado {uso}: {'; '.join(motivos)}")
        if it["desconhecidos"]:
            print(f"    desconhecidos: {', '.join(it['desconhecidos'])}")
        for e in it["erros"]:
            print(f"    ERRO {e}")
        if it["integridade"] != "ok":
            import sys
            print(f"    INTEGRIDADE {it['id']}: {it['integridade']}", file=sys.stderr)
    print(f"relatório: {projeto.relativo(destino)}")
    return codigo

"""Treino do detector com o Ultralytics (spec 002, US1; FR-001–FR-006; research R3–R5, R11).

Cada treino gera uma versão de pesos em ``experiments/modelos/<versao>/`` com ``pesos.pt`` (última
época, sem o estado do otimizador), ``registro.json``, ``config.yaml`` e ``metricas_validacao.csv``.
As saídas brutas do Ultralytics ficam em ``data/derived/treinos/<versao>/`` (fora do git).
"""

import csv
import json
import shutil
import time
from pathlib import Path

import yaml

from .. import schemas
from ..config import Projeto
from ..erros import ErroValidacao, IntegridadeViolada
from ..integridade import sha256_arquivo
from .comum import ambiente, id_versao
from .montagem import carregar_conjunto


def caminho_versao(projeto: Projeto, versao: str) -> Path:
    return projeto.modelos / versao


def carregar_registro(projeto: Projeto, versao: str) -> dict:
    p = caminho_versao(projeto, versao) / "registro.json"
    if not p.exists():
        raise ErroValidacao(f"versão de pesos '{versao}' não encontrada")
    return json.loads(p.read_text(encoding="utf-8"))


def pesos_concluidos(projeto: Projeto, versao: str) -> Path:
    reg = carregar_registro(projeto, versao)
    if reg["estado"] != "concluido":
        raise ErroValidacao(f"a versão '{versao}' está '{reg['estado']}'; só versões concluídas servem")
    caminho = caminho_versao(projeto, versao) / reg["pesos"]["arquivo"]
    if sha256_arquivo(caminho) != reg["pesos"]["sha256"]:
        raise IntegridadeViolada(f"pesos de '{versao}' diferem do hash registrado")
    return caminho


def resolver_partida(projeto: Projeto, cfgdet: dict, configuracao: str,
                     partida: str | None) -> tuple[Path, dict]:
    """Arquivo de pesos de partida e sua descrição (cadeia rastreável de versões)."""
    esperado = cfgdet["configuracoes"][configuracao]["partida"]
    if esperado == "modelo_base":
        if partida:
            raise ErroValidacao(f"'{configuracao}' parte do modelo base; não aceita --partida")
        mb = cfgdet["modelo_base"]
        caminho = projeto.external / "modelos" / mb["nome"]
        if not caminho.exists():
            raise ErroValidacao(f"modelo base ausente: {caminho} (baixe de {mb.get('url')})")
        if sha256_arquivo(caminho) != mb["sha256"]:
            raise IntegridadeViolada(f"modelo base {caminho} difere do SHA-256 da configuração")
        return caminho, {"tipo": "modelo_base", "nome": mb["nome"], "sha256": mb["sha256"]}
    if not partida:
        raise ErroValidacao(f"'{configuracao}' exige --partida com uma versão '{esperado}' concluída")
    reg = carregar_registro(projeto, partida)
    if reg["configuracao"] != esperado:
        raise ErroValidacao(f"a partida de '{configuracao}' deve ser '{esperado}', não '{reg['configuracao']}'")
    caminho = pesos_concluidos(projeto, partida)
    return caminho, {"tipo": "versao", "nome": partida, "sha256": reg["pesos"]["sha256"]}


def argumentos_treino(cfgdet: dict, configuracao: str, semente: int) -> dict:
    """Argumentos do ``YOLO.train`` derivados da configuração (sem caminhos)."""
    c, conf = cfgdet["comum"], cfgdet["configuracoes"][configuracao]
    epocas = int(conf["epocas"])
    return {
        "epochs": epocas, "imgsz": int(c["imgsz"]), "batch": int(c["lote"]),
        "optimizer": c["otimizador"], "lr0": float(c["lr0"]), "momentum": float(c["momentum"]),
        "workers": int(c["workers"]), "seed": int(semente), "deterministic": bool(c["deterministic"]),
        "patience": epocas + 1,      # sem parada antecipada: vale a última época (FR-009, R6)
        "close_mosaic": 0, "amp": False, "device": "cpu", "plots": False, "val": True,
        "cache": False, "verbose": False, "save_period": -1,
        **{k: float(v) for k, v in c["aumento"].items()},
    }


def _metricas_csv(origem: Path, destino: Path) -> tuple[int, dict]:
    if not origem.exists():
        return 0, {}
    with open(origem, newline="", encoding="utf-8") as f:
        linhas = [{k.strip(): v.strip() for k, v in r.items()} for r in csv.DictReader(f)]
    with open(destino, "w", newline="", encoding="utf-8") as f:
        if linhas:
            w = csv.DictWriter(f, fieldnames=list(linhas[0]))
            w.writeheader()
            w.writerows(linhas)
    ultima = {k: float(v) for k, v in linhas[-1].items() if k.startswith("metrics/")} if linhas else {}
    return len(linhas), ultima


def treinar(projeto: Projeto, cfgdet: dict, configuracao: str, conjunto: str, semente: int,
            partida: str | None = None) -> dict:
    if configuracao not in cfgdet["configuracoes"]:
        raise ErroValidacao(f"configuração desconhecida: {configuracao}")
    manifesto, pasta_conjunto = carregar_conjunto(projeto, conjunto)
    fontes_cfg = sorted(cfgdet["configuracoes"][configuracao]["fontes"])
    if manifesto["fontes"] != fontes_cfg:
        raise ErroValidacao(f"'{configuracao}' usa as fontes {fontes_cfg}, mas o conjunto '{conjunto}' "
                            f"tem {manifesto['fontes']}")
    caminho_partida, desc_partida = resolver_partida(projeto, cfgdet, configuracao, partida)
    args = argumentos_treino(cfgdet, configuracao, semente)
    threads = int(cfgdet["comum"]["threads"])
    versao = id_versao(configuracao, semente, {
        "args": args, "threads": threads, "conjunto": conjunto, "partida": desc_partida["sha256"],
        "modelo_base": cfgdet["modelo_base"]})
    destino = caminho_versao(projeto, versao)
    if destino.exists():
        raise ErroValidacao(f"a versão '{versao}' já existe; versões não são sobrescritas (FR-019)")
    destino.mkdir(parents=True)
    registro = {
        "versao": versao, "estado": "em_treino", "configuracao": configuracao, "semente": semente,
        "partida": desc_partida, "conjunto": conjunto, "divisao": manifesto["divisao"],
        "lotes": manifesto["lotes"], "contagens": manifesto["contagens"],
        "excluidos": manifesto["excluidos"], "config_efetiva": args, "ambiente": ambiente(projeto, threads),
    }
    caminho_reg = destino / "registro.json"

    def gravar():
        problemas = schemas.erros("registro_treino", registro)
        if problemas:
            raise ErroValidacao("registro de treino inválido", problemas)
        caminho_reg.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    gravar()
    (destino / "config.yaml").write_text(yaml.safe_dump(
        {"configuracao": configuracao, "semente": semente, "detector": cfgdet}, allow_unicode=True,
        sort_keys=False), encoding="utf-8")
    inicio = time.monotonic()
    try:
        import torch

        from . import carregar_yolo

        torch.set_num_threads(threads)
        modelo = carregar_yolo()(str(caminho_partida))
        modelo.train(data=str(pasta_conjunto / "dados.yaml"), project=str(projeto.treinos.resolve()),
                     name=versao, exist_ok=False, **args)
        trainer = modelo.trainer
        save_dir = Path(trainer.save_dir)
        ultimo = save_dir / "weights" / "last.pt"
        if not ultimo.exists():
            raise ErroValidacao(f"o treino não gerou {ultimo}")
        shutil.copy2(ultimo, destino / "pesos.pt")
        n_epocas, ultima = _metricas_csv(save_dir / "results.csv", destino / "metricas_validacao.csv")
        registro["config_efetiva"] = {k: (v if isinstance(v, (int, float, bool, str, type(None))) else str(v))
                                      for k, v in vars(trainer.args).items()}
        registro.update({
            "estado": "concluido", "duracao_s": round(time.monotonic() - inicio, 1),
            "epocas_concluidas": n_epocas, "metricas_validacao_ultima_epoca": ultima,
            "pesos": {"arquivo": "pesos.pt", "sha256": sha256_arquivo(destino / "pesos.pt")},
            "saida_bruta": projeto.relativo(save_dir),
        })
        gravar()
    except BaseException as exc:
        registro.update({"estado": "falhou", "duracao_s": round(time.monotonic() - inicio, 1),
                         "erro": f"{type(exc).__name__}: {exc}"})
        gravar()
        raise
    return registro

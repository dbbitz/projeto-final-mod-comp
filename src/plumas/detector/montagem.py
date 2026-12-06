"""Montagem do conjunto YOLO a partir da divisão e dos lotes de anotação (spec 002, US1; R10).

O conjunto fica em ``data/derived/yolo/<id>/`` com ``images/{train,val}``, ``labels/{train,val}``,
``dados.yaml`` (formato do Ultralytics) e ``manifesto.json``. O id é o hash da lista de
(quadro, subconjunto, SHA-256 da imagem, SHA-256 do rótulo): o mesmo conteúdo dá o mesmo id, mesmo em
outra versão da divisão (FR-023).
"""

import hashlib
import json
import shutil
from pathlib import Path

import yaml

from ..config import Projeto
from ..dfire import caminho_rotulo_dfire, itens_recorte
from ..divisao import carregar_divisao
from ..duplicatas import hamming
from ..erros import ErroValidacao, IntegridadeViolada
from ..fichas import listar_ids
from ..integridade import sha256_arquivo
from .comum import Imagem, hash8, indice_imagens, linhas_yolo, mesclar_lotes, subconjunto_por_item

PASTA = {"treino": "train", "validacao": "val"}


def _sha_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def selecionar(projeto: Projeto, divisao: dict, quadros_lote: dict[str, dict], fontes: list[str],
               imagens: dict[str, Imagem]) -> tuple[list[dict], list[dict]]:
    """(incluídos, excluídos) a partir da divisão, dos lotes e das fontes pedidas."""
    sub = subconjunto_por_item(divisao)
    originais = set(listar_ids(projeto))
    incluidos, excluidos = [], []
    if "projeto" in fontes:
        for img in sorted(imagens.values(), key=lambda i: i.id):
            if img.origem != "projeto" or img.item not in originais:
                continue
            s = sub.get(img.item)
            if s not in PASTA:
                continue
            q = quadros_lote.get(img.id)
            if q is None:
                excluidos.append({"id": img.id, "motivo": "sem_anotacao"})
            elif q["estado"] != "revisado":
                excluidos.append({"id": img.id, "motivo": "nao_revisado"})
            else:
                incluidos.append({"id": img.id, "item": img.item, "subconjunto": s, "origem": "projeto",
                                  "rotulo": linhas_yolo(q["caixas"])})
    if "dfire" in fontes:
        for it in itens_recorte(projeto):
            s = sub.get(it["id"])
            if s is None:
                excluidos.append({"id": it["id"], "motivo": "fora_da_divisao"})
                continue
            if s not in PASTA:
                raise ErroValidacao(f"{it['id']}: imagem do D-Fire no subconjunto '{s}' (só treino/validação)")
            rot = caminho_rotulo_dfire(projeto, it)
            if not rot.exists():
                raise ErroValidacao(f"{it['id']}: rótulo convertido ausente; rode 'plumas dfire recortar'")
            incluidos.append({"id": it["id"], "item": it["id"], "subconjunto": s, "origem": "dfire",
                              "rotulo": rot.read_text(encoding="utf-8")})
    return incluidos, excluidos


def verificar_vazamento(incluidos: list[dict], divisao: dict, imagens: dict[str, Imagem],
                        limiar: int) -> dict:
    """Quadros do teste e quase-duplicatas de quadros do teste entre os incluídos (SC-003)."""
    sub = subconjunto_por_item(divisao)
    teste = {i: im.phash for i, im in imagens.items() if sub.get(im.item) == "teste" and im.phash}
    do_teste, quase = [], []
    for inc in incluidos:
        if sub.get(inc["item"]) == "teste":
            do_teste.append(inc["id"])
            continue
        ph = imagens[inc["id"]].phash
        perto = sorted((hamming(ph, p), t) for t, p in teste.items() if hamming(ph, p) <= limiar)
        if perto:
            quase.append(f"{inc['id']} × {perto[0][1]} (d={perto[0][0]})")
    return {"quadros_do_teste": do_teste, "quase_duplicatas_do_teste": quase}


def id_conjunto(incluidos: list[dict], imagens: dict[str, Imagem]) -> str:
    chave = sorted([i["id"], i["subconjunto"], imagens[i["id"]].sha256, _sha_texto(i["rotulo"])]
                   for i in incluidos)
    return f"c-{hash8(chave)}"


def montar(projeto: Projeto, cfgdet: dict, versao_divisao: int, lotes: list[str],
           fontes: list[str]) -> dict:
    divisao = carregar_divisao(projeto, versao_divisao)
    if divisao["estado"] != "final":
        raise ErroValidacao(f"a divisão v{divisao['versao']} é provisória; o treino exige uma divisão "
                            "final (FR-006)")
    fontes = sorted(set(fontes))
    if not set(fontes) <= {"projeto", "dfire"}:
        raise ErroValidacao(f"fontes desconhecidas: {fontes}")
    if "projeto" in fontes and not lotes:
        raise ErroValidacao("a fonte 'projeto' exige ao menos um lote de anotação (--lotes)")
    quadros_lote, origem_lote = mesclar_lotes(projeto, lotes) if lotes else ({}, {})
    imagens = indice_imagens(projeto, so_selecionados=True)
    incluidos, excluidos = selecionar(projeto, divisao, quadros_lote, fontes, imagens)

    limiar = int(projeto.config["quase_duplicatas"]["limiar_hamming"])
    verificacao = verificar_vazamento(incluidos, divisao, imagens, limiar)
    if verificacao["quadros_do_teste"] or verificacao["quase_duplicatas_do_teste"]:
        raise ErroValidacao("conjunto recusado: vazamento do teste (SC-003)",
                            verificacao["quadros_do_teste"] + verificacao["quase_duplicatas_do_teste"])
    minimo = int(cfgdet["minimo_quadros_revisados"])
    n_projeto = sum(1 for i in incluidos if i["origem"] == "projeto")
    if "projeto" in fontes and n_projeto < minimo:
        raise ErroValidacao(f"só {n_projeto} quadros revisados do projeto; o mínimo é {minimo} (FR-006)")
    for s in PASTA:
        if not any(i["subconjunto"] == s for i in incluidos):
            raise ErroValidacao(f"o subconjunto '{s}' ficou vazio; o treino precisa de treino e validação")

    cid = id_conjunto(incluidos, imagens)
    pasta = projeto.yolo / cid
    contagens = {s: {"quadros": sum(1 for i in incluidos if i["subconjunto"] == s),
                     "caixas": sum(i["rotulo"].count("\n") for i in incluidos if i["subconjunto"] == s),
                     "negativos": sum(1 for i in incluidos if i["subconjunto"] == s and not i["rotulo"])}
                 for s in PASTA}
    manifesto = {
        "id": cid,
        "divisao": {"versao": divisao["versao"],
                    "sha256": sha256_arquivo(projeto.splits / f"divisao_v{divisao['versao']}.yaml")},
        "lotes": {lote: sha256_arquivo(projeto.annotations / lote / "atributos.json") for lote in lotes},
        "fontes": fontes,
        "contagens": contagens,
        "treino": sorted(i["id"] for i in incluidos if i["subconjunto"] == "treino"),
        "validacao": sorted(i["id"] for i in incluidos if i["subconjunto"] == "validacao"),
        "excluidos": excluidos,
        "verificacao": verificacao,
    }
    if (pasta / "manifesto.json").exists():
        manifesto["reutilizado"] = True
        return manifesto
    tmp = pasta.with_name(f".{cid}.montando")
    if tmp.exists():
        shutil.rmtree(tmp)
    try:
        for i in incluidos:
            img = imagens[i["id"]]
            if img.sha256 and sha256_arquivo(img.caminho) != img.sha256:
                raise IntegridadeViolada(f"{i['id']}: imagem difere do hash registrado ({img.caminho})")
            d_img = tmp / "images" / PASTA[i["subconjunto"]]
            d_lab = tmp / "labels" / PASTA[i["subconjunto"]]
            d_img.mkdir(parents=True, exist_ok=True)
            d_lab.mkdir(parents=True, exist_ok=True)
            shutil.copy2(img.caminho, d_img / f"{i['id']}{img.caminho.suffix.lower()}")
            (d_lab / f"{i['id']}.txt").write_text(i["rotulo"], encoding="utf-8")
        (tmp / "dados.yaml").write_text(yaml.safe_dump(
            {"path": str(pasta.resolve()), "train": "images/train", "val": "images/val",
             "names": {0: "pluma"}}, allow_unicode=True, sort_keys=False), encoding="utf-8")
        (tmp / "manifesto.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
        tmp.rename(pasta)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    manifesto["reutilizado"] = False
    return manifesto


def carregar_conjunto(projeto: Projeto, cid: str) -> tuple[dict, Path]:
    pasta = projeto.yolo / cid
    if not (pasta / "manifesto.json").exists():
        raise ErroValidacao(f"conjunto '{cid}' não encontrado; rode 'plumas detector montar'")
    return json.loads((pasta / "manifesto.json").read_text(encoding="utf-8")), pasta

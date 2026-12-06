"""Negativos públicos do FIgLib para o teste (clarificação 1; FR-012, FR-019; research R8).

Lista versionada em ``data/metadata/negativos_publicos.yaml``; arquivos baixados em
``data/external/figlib/<sequência>/`` (fora do git: a licença CC BY-NC 4.0 não permite redistribuir o
recorte como conjunto de dados; o repositório guarda só a lista, os hashes e este código).

Atribuição obrigatória: "Data courtesy of HPWREN, University of California San Diego"
(https://www.hpwren.ucsd.edu/) e Dewangan et al. (2022), Remote Sensing 14(4):1007.
"""

import http.client
import re
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Callable

import imagehash
import yaml
from PIL import Image

from . import schemas
from .config import Projeto
from .erros import ErroValidacao
from .integridade import sha256_arquivo
from .registro import registrar_execucao

PADRAO_NOME = re.compile(r"^(?P<epoch>\d+)_(?P<desloc>[+-]\d+)\.jpe?g$", re.IGNORECASE)
USER_AGENT = "plumas-projeto-academico/0.1 (+urllib)"
TIPOS = ("nuvem", "neblina", "nevoa_seca", "poeira", "reflexo", "ceu_claro")


def caminho_lista(projeto: Projeto) -> Path:
    return projeto.metadata / "negativos_publicos.yaml"


def interpretar_nome(nome: str) -> tuple[int, int]:
    """``1720453551_-02400.jpg`` → (1720453551, -2400): epoch e deslocamento (s) até a pluma visível."""
    m = PADRAO_NOME.match(Path(nome).name)
    if not m:
        raise ErroValidacao(f"nome fora do padrão do FIgLib: {nome}")
    return int(m["epoch"]), int(m["desloc"])


def carregar_lista(projeto: Projeto) -> dict:
    caminho = caminho_lista(projeto)
    if not caminho.exists():
        return {"itens": []}
    dados = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    dados.setdefault("itens", [])
    return dados


CABECALHO_LISTA = (
    "# Negativos públicos para o teste (spec 001, clarificação 1; research R8).\n"
    "# Só a lista e os hashes são versionados; os arquivos ficam em data/external/ (fora do git).\n"
)


def gravar_lista(projeto: Projeto, dados: dict) -> None:
    """Grava a lista sempre no mesmo formato, para que regravar o mesmo conteúdo dê os mesmos bytes."""
    caminho_lista(projeto).parent.mkdir(parents=True, exist_ok=True)
    caminho_lista(projeto).write_text(
        CABECALHO_LISTA + yaml.safe_dump(dados, allow_unicode=True, sort_keys=False, width=120),
        encoding="utf-8")


def validar_selecao(dados: dict, cfg: dict) -> list[str]:
    """Regras de seleção de R8: deslocamento, espaçamento e quantidade por sequência."""
    problemas = schemas.erros("negativos_publicos", dados)
    por_seq: dict[str, list[tuple[int, str]]] = defaultdict(list)
    ids = set()
    for it in dados.get("itens", []):
        if it.get("revisao") == "descartado":
            continue
        if it["id"] in ids:
            problemas.append(f"{it['id']}: id repetido")
        ids.add(it["id"])
        try:
            epoch, desloc = interpretar_nome(it["url"].rsplit("/", 1)[-1])
        except ErroValidacao as exc:
            problemas.append(f"{it['id']}: {exc}")
            continue
        if desloc != it.get("deslocamento_s"):
            problemas.append(f"{it['id']}: deslocamento_s ({it.get('deslocamento_s')}) difere do nome ({desloc})")
        if desloc > cfg["deslocamento_max_s"]:
            problemas.append(f"{it['id']}: deslocamento {desloc} s > {cfg['deslocamento_max_s']} s "
                             "(muito perto da pluma visível)")
        por_seq[it["sequencia"]].append((epoch, it["id"]))
    for seq, lista in por_seq.items():
        if len(lista) > cfg["por_sequencia"]:
            problemas.append(f"{seq}: {len(lista)} quadros (máximo {cfg['por_sequencia']})")
        lista.sort()
        for (e1, i1), (e2, i2) in zip(lista, lista[1:]):
            if e2 - e1 < cfg["espacamento_min_s"]:
                problemas.append(f"{i1} e {i2}: {e2 - e1} s de distância (mínimo {cfg['espacamento_min_s']} s)")
    return problemas


def caminho_local(projeto: Projeto, item: dict) -> Path:
    return projeto.external / "figlib" / item["sequencia"] / item["url"].rsplit("/", 1)[-1]


def _baixar_url(url: str, destino: Path, abrir: Callable = urllib.request.urlopen) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(destino.suffix + ".parcial")
    with abrir(req, timeout=60) as resp, open(tmp, "wb") as f:
        while bloco := resp.read(1 << 16):
            f.write(bloco)
    tmp.replace(destino)


def baixar(projeto: Projeto, abrir: Callable = urllib.request.urlopen, registro=None) -> list[str]:
    """Baixa os itens, confere ou grava o SHA-256 e calcula o pHash. Devolve problemas encontrados."""
    dados = carregar_lista(projeto)
    problemas = validar_selecao(dados, projeto.config["negativos_publicos"])
    if problemas:
        raise ErroValidacao("seleção de negativos públicos inválida", problemas)
    hash_size = int(projeto.config["quase_duplicatas"]["hash_size"])
    falhas = []
    try:
        for it in dados["itens"]:
            if it.get("revisao") == "descartado":
                continue
            destino = caminho_local(projeto, it)
            try:
                if not destino.exists():
                    _baixar_url(it["url"], destino, abrir)
                sha = sha256_arquivo(destino)
                if it.get("sha256") and it["sha256"] != sha:
                    falhas.append(f"{it['id']}: SHA-256 diverge do registrado "
                                  f"(esperado {it['sha256']}, obtido {sha})")
                    continue
                with Image.open(destino) as im:
                    ph = str(imagehash.phash(im.convert("RGB"), hash_size=hash_size))
            except (OSError, ValueError, http.client.HTTPException) as exc:
                # OSError cobre falhas de rede e imagens ilegíveis (UnidentifiedImageError)
                falhas.append(f"{it['id']}: {type(exc).__name__}: {exc}")
                continue
            it["sha256"], it["phash"] = sha, ph
            if registro:
                registro.adicionar_saida(destino)
    finally:
        gravar_lista(projeto, dados)  # preserva os hashes já calculados mesmo se algo escapar
    return falhas


def revisar(projeto: Projeto, id_: str, estado: str, tipo: str | None) -> dict:
    dados = carregar_lista(projeto)
    item = next((i for i in dados["itens"] if i["id"] == id_), None)
    if item is None:
        raise ErroValidacao(f"negativo não encontrado: {id_}")
    if estado == "revisado_sem_fumaca" and not tipo:
        raise ErroValidacao("informe --tipo ao marcar um negativo como revisado (FR-019)")
    if estado == "revisado_sem_fumaca" and not item.get("sha256"):
        raise ErroValidacao(f"{id_} ainda não foi baixado; rode 'negativos-publicos baixar'")
    item["revisao"] = estado
    if tipo:
        item["tipo_negativo"] = tipo
    gravar_lista(projeto, dados)
    return item


def itens_hash_negativos(projeto: Projeto):
    """Itens com pHash para a deduplicação (só os baixados e não descartados)."""
    from .duplicatas import ItemHash

    saida = []
    for it in carregar_lista(projeto)["itens"]:
        if it.get("phash") and it.get("revisao") != "descartado":
            saida.append(ItemHash(it["id"], it["id"], it["sequencia"], it["phash"],
                                  caminho_local(projeto, it)))
    return saida


def negativos_aprovados(projeto: Projeto) -> list[dict]:
    return [i for i in carregar_lista(projeto)["itens"] if i.get("revisao") == "revisado_sem_fumaca"]


def cli_negativos(projeto: Projeto, args) -> int:
    with registrar_execucao(projeto, f"negativos-{args.acao}", vars(args)) as reg:
        if args.acao == "baixar":
            falhas = baixar(projeto, registro=reg)
            reg.adicionar_saida(caminho_lista(projeto))
            n = len(carregar_lista(projeto)["itens"])
            print(f"{n - len(falhas)} de {n} negativos disponíveis em {projeto.relativo(projeto.external / 'figlib')}")
            for f in falhas:
                print(f"  FALHA {f}")
            return 4 if falhas else 0
        item = revisar(projeto, args.id, args.estado, args.tipo)
        reg.adicionar_saida(caminho_lista(projeto))
        print(f"{item['id']}: {item['revisao']} ({item.get('tipo_negativo') or '—'})")
    return 0

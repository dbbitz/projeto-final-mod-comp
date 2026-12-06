"""Anotação no CVAT: preparar, importar e validar (US4; FR-016–FR-019, FR-023; research R10).

Fluxo: ``preparar`` copia os quadros de um subconjunto da divisão para uma pasta de envio, com o nome
igual ao id do quadro, e gera a configuração de rótulos do CVAT. A exportação deve ser feita no formato
"CVAT for images 1.1" (XML), que preserva atributos e a tag ``revisado``. ``importar`` converte o XML
em rótulos YOLO (um ``.txt`` por quadro revisado; vazio para negativo) e ``atributos.json``.
"""

import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

from . import schemas
from .config import Projeto
from .divisao import carregar_divisao
from .erros import ErroValidacao
from .fichas import listar_ids
from .negativos import caminho_local, carregar_lista
from .quadros import carregar_manifesto, diretorio_quadros
from .registro import registrar_execucao

ROTULO = "pluma"
TAG_REVISADO = "revisado"
ATRIBUTOS = {
    "tipo_visual": ("escura", "cinza", "branca", "vapor", "translucida"),
    "fonte": ("chamine", "queimada", "incendio", "veiculo", "navio", "industrial", "pirotecnia",
              "outra", "desconhecida"),
    "fundida": ("nao", "sim"),
}


def configuracao_rotulos() -> list[dict]:
    """Rótulos no formato "Raw" do construtor de rótulos do CVAT."""
    return [
        {"name": ROTULO, "type": "rectangle", "attributes": [
            {"name": nome, "mutable": False, "input_type": "select", "default_value": valores[0],
             "values": list(valores)} for nome, valores in ATRIBUTOS.items()]},
        {"name": TAG_REVISADO, "type": "tag", "attributes": []},
    ]


def _taxa(projeto: Projeto) -> float:
    return float(projeto.config["extracao"]["taxa_quadros"])


def quadros_conhecidos(projeto: Projeto) -> tuple[set[str], set[str]]:
    """(ids de quadros dos originais, ids de negativos públicos)."""
    quadros = set()
    for id_ in listar_ids(projeto):
        try:
            quadros |= {q["id"] for q in carregar_manifesto(projeto, id_, _taxa(projeto))["quadros"]}
        except ErroValidacao:
            continue
    negativos = {n["id"] for n in carregar_lista(projeto)["itens"]}
    return quadros, negativos


def preparar(projeto: Projeto, versao: int, subconjunto: str | None) -> dict:
    from .duplicatas import carregar_relatorio_atual

    divisao = carregar_divisao(projeto, versao)
    carregar_relatorio_atual(projeto)  # garante que as marcas de redundância estão em dia
    negativos = {n["id"]: n for n in carregar_lista(projeto)["itens"]}
    nome = f"v{versao}_{subconjunto or 'todos'}"
    envio = projeto.derived / "cvat" / nome
    if envio.exists():
        shutil.rmtree(envio)
    envio.mkdir(parents=True)
    lista = []
    for g in divisao["grupos"]:
        if subconjunto and g["subconjunto"] != subconjunto:
            continue
        for item in g["itens"]:
            if item in negativos:
                origem = caminho_local(projeto, negativos[item])
                destino = envio / f"{item}{origem.suffix.lower()}"
                shutil.copy2(origem, destino)
                lista.append({"quadro": item, "subconjunto": g["subconjunto"], "tipo": "negativo_publico"})
                continue
            m = carregar_manifesto(projeto, item, _taxa(projeto))
            base = diretorio_quadros(projeto, item, _taxa(projeto))
            for q in m["quadros"]:
                if q["selecionado_para_anotacao"]:
                    shutil.copy2(base / Path(q["arquivo"]).name, envio / f"{q['id']}.png")
                    lista.append({"quadro": q["id"], "subconjunto": g["subconjunto"], "tipo": "original"})
    saida = projeto.annotations / "preparo" / nome
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "lista.json").write_text(json.dumps(
        {"divisao": versao, "subconjunto": subconjunto, "pasta_envio": projeto.relativo(envio),
         "n_quadros": len(lista), "quadros": lista}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (saida / "labels_cvat.json").write_text(
        json.dumps(configuracao_rotulos(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"envio": envio, "saida": saida, "n": len(lista), "estado": divisao["estado"]}


def _ler_xml(caminho: Path) -> dict:
    try:
        raiz = ET.parse(caminho).getroot()
    except ET.ParseError as exc:
        raise ErroValidacao(f"XML inválido: {exc}") from exc
    quadros = {}
    for img in raiz.iter("image"):
        qid = Path(img.get("name", "")).stem
        w, h = int(float(img.get("width"))), int(float(img.get("height")))
        revisado = any(t.get("label") == TAG_REVISADO for t in img.iter("tag"))
        caixas = []
        for b in img.iter("box"):
            xtl, ytl, xbr, ybr = (float(b.get(k)) for k in ("xtl", "ytl", "xbr", "ybr"))
            attrs = {a.get("name"): (a.text or "").strip() for a in b.iter("attribute")}
            caixas.append({
                "rotulo": b.get("label"),
                "xc": round((xtl + xbr) / 2 / w, 6), "yc": round((ytl + ybr) / 2 / h, 6),
                "w": round((xbr - xtl) / w, 6), "h": round((ybr - ytl) / h, 6),
                "px": {"xtl": xtl, "ytl": ytl, "xbr": xbr, "ybr": ybr},
                **{nome: attrs.get(nome) for nome in ATRIBUTOS},
            })
        quadros[qid] = {"estado": "revisado" if revisado else "nao_anotado", "largura": w, "altura": h,
                        "caixas": caixas}
    return quadros


def importar(projeto: Projeto, xml: Path | str, lote: str) -> Path:
    """Importa o XML num lote novo. Os rótulos YOLO só são gerados se o lote passar na validação;
    com erros, o lote guarda o XML e ``atributos.json`` (para inspeção) e nenhum ``labels/``.
    O lote é montado numa pasta temporária e só aparece com o nome final se tudo der certo."""
    xml = Path(xml)
    quadros = _ler_xml(xml)
    base = projeto.annotations / lote
    if base.exists():
        raise ErroValidacao(f"o lote '{lote}' já existe; use outro nome (lotes não são sobrescritos)")
    dados = {"lote": lote, "unidade": "fração da imagem (aparente)", "quadros": quadros}
    problemas = schemas.erros("anotacao", dados)
    if problemas:
        raise ErroValidacao("atributos.json inválido", problemas)
    erros = validar_dados(projeto, dados)
    tmp = base.with_name(f".{lote}.importando")
    if tmp.exists():
        shutil.rmtree(tmp)
    try:
        tmp.mkdir(parents=True)
        shutil.copy2(xml, tmp / "cvat_export.xml")
        (tmp / "atributos.json").write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
        if not erros:
            (tmp / "labels").mkdir()
            for qid, q in quadros.items():
                if q["estado"] != "revisado":
                    continue  # não anotado não gera rótulo: só um negativo revisado tem .txt vazio
                linhas = [f"0 {c['xc']:.6f} {c['yc']:.6f} {c['w']:.6f} {c['h']:.6f}" for c in q["caixas"]]
                (tmp / "labels" / f"{qid}.txt").write_text("".join(l + "\n" for l in linhas),
                                                           encoding="utf-8")
        tmp.rename(base)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return base


def carregar_lote(projeto: Projeto, lote: str) -> dict:
    caminho = projeto.annotations / lote / "atributos.json"
    if not caminho.exists():
        raise ErroValidacao(f"lote não encontrado: {lote}")
    return json.loads(caminho.read_text(encoding="utf-8"))


def validar(projeto: Projeto, lote: str) -> list[str]:
    """Erros de conteúdo do lote (US4, cenário 1; data-model, Anotação)."""
    return validar_dados(projeto, carregar_lote(projeto, lote))


def validar_dados(projeto: Projeto, dados: dict) -> list[str]:
    quadros_ok, negativos = quadros_conhecidos(projeto)
    erros = []
    for qid, q in sorted(dados["quadros"].items()):
        if qid not in quadros_ok and qid not in negativos:
            erros.append(f"{qid}: quadro inexistente nos manifestos e na lista de negativos")
            continue
        if qid in negativos and q["estado"] == "revisado" and q["caixas"]:
            erros.append(f"{qid}: negativo revisado com {len(q['caixas'])} caixa(s)")
            continue
        for k, c in enumerate(q["caixas"]):
            rotulo = f"{qid} caixa {k}"
            if c["rotulo"] != ROTULO:
                erros.append(f"{rotulo}: rótulo '{c['rotulo']}' (só '{ROTULO}' é aceito)")
                continue
            p = c["px"]
            if p["xbr"] <= p["xtl"] or p["ybr"] <= p["ytl"]:
                erros.append(f"{rotulo}: largura ou altura ≤ 0")
                continue
            if p["xtl"] < 0 or p["ytl"] < 0 or p["xbr"] > q["largura"] or p["ybr"] > q["altura"]:
                erros.append(f"{rotulo}: caixa fora da imagem ({p})")
                continue
            invalidos = [f"{n}='{c[n]}'" for n, vals in ATRIBUTOS.items() if c[n] not in vals]
            if invalidos:
                erros.append(f"{rotulo}: atributo fora da lista ({', '.join(invalidos)})")
    return erros


def cli_anotacao(projeto: Projeto, args) -> int:
    with registrar_execucao(projeto, f"anotacao-{args.acao}", vars(args)) as reg:
        if args.acao == "preparar":
            r = preparar(projeto, args.divisao, args.subconjunto)
            reg.adicionar_saida(r["saida"] / "lista.json")
            print(f"{r['n']} quadros copiados para {projeto.relativo(r['envio'])}")
            print(f"rótulos do CVAT: {projeto.relativo(r['saida'] / 'labels_cvat.json')}")
            print('exporte do CVAT no formato "CVAT for images 1.1"')
            if r["estado"] != "final":
                print(f"ATENÇÃO: a divisão v{args.divisao} é provisória; a lista pode mudar até ela ser finalizada")
            return 0
        if args.acao == "importar":
            base = importar(projeto, args.xml, args.lote)
            reg.adicionar_entrada(args.xml)
            reg.adicionar_saida(base / "atributos.json")
            print(f"lote importado em {projeto.relativo(base)}")
        erros = validar(projeto, args.lote)
        for e in erros:
            print(f"  ERRO {e}")
        print(f"lote '{args.lote}': {len(erros)} erro(s)")
        reg.anotar(f"{len(erros)} erros de validação")
        return 2 if erros else 0

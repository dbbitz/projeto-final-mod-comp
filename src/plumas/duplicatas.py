"""Quase-duplicatas por pHash (FR-009, FR-010; research R6).

Compara todos os pares entre os quadros extraídos e os negativos públicos baixados. Pares com distância
de Hamming ≤ limiar são gravados em ``data/metadata/quase_duplicatas.json`` e usados pela divisão para
manter juntos itens quase idênticos. Dentro de uma mesma sequência, quadros redundantes são marcados
com ``selecionado_para_anotacao = false`` (sem apagar nada).
"""

import json
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from .config import Projeto
from .erros import ErroValidacao
from .fichas import carregar_ficha, listar_ids
from .quadros import carregar_manifesto, diretorio_quadros, gravar_manifesto
from .registro import agora_utc, iso_utc, registrar_execucao


@dataclass(frozen=True)
class ItemHash:
    id: str            # id do quadro ou do negativo
    original: str      # original (ou negativo) a que pertence
    sequencia: str
    phash: str
    arquivo: Path


def hamming(a: str, b: str) -> int:
    return (int(a, 16) ^ int(b, 16)).bit_count()


def pares_quase_identicos(itens: list[ItemHash], limiar: int) -> list[dict]:
    saida = []
    for i, a in enumerate(itens):
        for b in itens[i + 1:]:
            d = hamming(a.phash, b.phash)
            if d <= limiar:
                saida.append({"a": a.id, "b": b.id, "d": d, "mesma_sequencia": a.sequencia == b.sequencia})
    return saida


def caminho_relatorio(projeto: Projeto) -> Path:
    return projeto.metadata / "quase_duplicatas.json"


def taxa_padrao(projeto: Projeto) -> float:
    return float(projeto.config["extracao"]["taxa_quadros"])


def coletar_itens(projeto: Projeto, incluir_dfire: bool = True) -> list[ItemHash]:
    from .negativos import itens_hash_negativos

    taxa = taxa_padrao(projeto)
    itens = []
    for id_ in listar_ids(projeto):
        ficha = carregar_ficha(projeto, id_)
        m = carregar_manifesto(projeto, id_, taxa)
        base = diretorio_quadros(projeto, id_, taxa)
        for q in m["quadros"]:
            itens.append(ItemHash(q["id"], id_, ficha["sequencia"], q["phash"],
                                  base / Path(q["arquivo"]).name))
    itens += itens_hash_negativos(projeto)
    if incluir_dfire:
        from .dfire import caminho_imagem_dfire, itens_recorte

        itens += [ItemHash(i["id"], i["id"], f"dfire:{i['id']}", i["phash"], caminho_imagem_dfire(projeto, i))
                  for i in itens_recorte(projeto)]
    return itens


def marcar_redundantes(projeto: Projeto, limiar: int) -> int:
    """Marca quadros redundantes de uma mesma sequência; mantém o primeiro de cada cadeia (FR-010)."""
    taxa = taxa_padrao(projeto)
    total = 0
    for id_ in listar_ids(projeto):
        m = carregar_manifesto(projeto, id_, taxa)
        mantidos: list[dict] = []
        for q in m["quadros"]:
            parecido = next((k for k in mantidos if hamming(k["phash"], q["phash"]) <= limiar), None)
            if parecido is None:
                q["selecionado_para_anotacao"] = True
                q.pop("motivo_exclusao", None)
                mantidos.append(q)
            else:
                q["selecionado_para_anotacao"] = False
                q["motivo_exclusao"] = (f"quase-duplicata de {parecido['id']} "
                                        f"(d={hamming(parecido['phash'], q['phash'])})")
                total += 1
        gravar_manifesto(projeto, m)
    return total


def folha_contatos(itens: list[ItemHash], faixa: tuple[int, int], destino: Path,
                   max_pares: int = 40, altura: int = 140) -> int:
    """Gera uma imagem com pares de distância dentro da faixa, lado a lado, para conferência visual."""
    por_id = {i.id: i for i in itens}
    candidatos = []
    for i, a in enumerate(itens):
        for b in itens[i + 1:]:
            d = hamming(a.phash, b.phash)
            if faixa[0] <= d <= faixa[1]:
                candidatos.append((d, a.id, b.id))
    candidatos.sort()
    if len(candidatos) > max_pares:  # amostra espalhada por todas as distâncias
        passo = len(candidatos) / max_pares
        candidatos = [candidatos[int(k * passo)] for k in range(max_pares)]
    linhas = []
    for d, ia, ib in candidatos:
        miniaturas = []
        for iid in (ia, ib):
            with Image.open(por_id[iid].arquivo) as im:
                im = im.convert("RGB")
                im.thumbnail((altura * 2, altura))
                miniaturas.append(im.copy())
        largura = sum(m.width for m in miniaturas) + 30
        linha = Image.new("RGB", (max(largura, 520), altura + 22), "white")
        x = 0
        for m in miniaturas:
            linha.paste(m, (x, 22))
            x += m.width + 30
        ImageDraw.Draw(linha).text((4, 4), f"d={d}  {ia}  x  {ib}", fill="black")  # ASCII: a fonte padrão do Pillow não tem "×"
        linhas.append(linha)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if not linhas:
        Image.new("RGB", (520, 40), "white").save(destino)
        return 0
    folha = Image.new("RGB", (max(l.width for l in linhas), sum(l.height for l in linhas)), "white")
    y = 0
    for l in linhas:
        folha.paste(l, (0, y))
        y += l.height
    folha.save(destino)
    return len(linhas)


def registrar_redundantes(projeto: Projeto) -> None:
    """Guarda no relatório quais quadros ficaram marcados como redundantes (para detectar reextração)."""
    taxa = taxa_padrao(projeto)
    rel = carregar_relatorio(projeto)
    rel["redundantes"] = sorted(q["id"] for id_ in listar_ids(projeto)
                                for q in carregar_manifesto(projeto, id_, taxa)["quadros"]
                                if not q["selecionado_para_anotacao"])
    caminho_relatorio(projeto).write_text(json.dumps(rel, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")


def carregar_relatorio(projeto: Projeto) -> dict:
    caminho = caminho_relatorio(projeto)
    if not caminho.exists():
        raise ErroValidacao("quase-duplicatas não calculadas; rode 'plumas deduplicar'")
    return json.loads(caminho.read_text(encoding="utf-8"))


def carregar_relatorio_atual(projeto: Projeto) -> dict:
    """Relatório de quase-duplicatas, recusado se não cobrir exatamente os itens atuais.

    Evita usar pares calculados antes de uma nova extração, catalogação ou mudança de negativos, e
    garante que as marcas de redundância dos manifestos ainda valem.
    """
    rel = carregar_relatorio(projeto)
    atuais = sorted(i.id for i in coletar_itens(projeto))
    if rel.get("itens") != atuais:
        raise ErroValidacao("relatório de quase-duplicatas desatualizado (os quadros ou negativos "
                            "mudaram); rode 'plumas deduplicar' de novo")
    taxa = taxa_padrao(projeto)
    marcados = {q["id"] for id_ in listar_ids(projeto)
                for q in carregar_manifesto(projeto, id_, taxa)["quadros"]
                if not q["selecionado_para_anotacao"]}
    if rel.get("redundantes") is not None and sorted(marcados) != rel["redundantes"]:
        raise ErroValidacao("marcas de redundância dos manifestos não conferem com o relatório "
                            "(quadros reextraídos?); rode 'plumas deduplicar' de novo")
    return rel


def deduplicar(projeto: Projeto, limiar: int) -> dict:
    itens = coletar_itens(projeto)
    pares = pares_quase_identicos(itens, limiar)
    anterior = {}
    if caminho_relatorio(projeto).exists():
        anterior = json.loads(caminho_relatorio(projeto).read_text(encoding="utf-8"))
    mesmos_itens = anterior.get("itens") == sorted(i.id for i in itens)
    conferencia = (anterior.get("conferencia_visual")
                   if anterior.get("limiar_hamming") == limiar and mesmos_itens else None)
    relatorio = {
        "algoritmo": "phash",
        "hash_size": int(projeto.config["quase_duplicatas"]["hash_size"]),
        "limiar_hamming": limiar,
        "n_itens": len(itens),
        "itens": sorted(i.id for i in itens),
        "pares": pares,
        "conferencia_visual": conferencia,
    }
    caminho_relatorio(projeto).write_text(
        json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return relatorio


def confirmar_limiar(projeto: Projeto, limiar: int, observacao: str) -> None:
    rel = carregar_relatorio(projeto)
    if rel["limiar_hamming"] != limiar:
        raise ErroValidacao(f"o relatório usa limiar {rel['limiar_hamming']}, não {limiar}; "
                            "rode 'plumas deduplicar' de novo")
    rel["conferencia_visual"] = {"confirmada": True, "observacao": observacao,
                                 "em": iso_utc(agora_utc())}
    caminho_relatorio(projeto).write_text(json.dumps(rel, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")


def cli_deduplicar(projeto: Projeto, args) -> int:
    cfg = projeto.config["quase_duplicatas"]
    limiar = int(args.limiar if args.limiar is not None else cfg["limiar_hamming"])
    with registrar_execucao(projeto, "deduplicar", vars(args)) as reg:
        if args.confirmar_limiar:
            confirmar_limiar(projeto, limiar, args.confirmar_limiar)
            reg.adicionar_saida(caminho_relatorio(projeto))
            print(f"conferência visual do limiar {limiar} registrada")
            return 0
        rel = deduplicar(projeto, limiar)
        redundantes = marcar_redundantes(projeto, limiar)
        registrar_redundantes(projeto)
        reg.adicionar_saida(caminho_relatorio(projeto))
        entre = sum(1 for p in rel["pares"] if not p["mesma_sequencia"])
        print(f"{rel['n_itens']} itens; {len(rel['pares'])} pares com d ≤ {limiar} "
              f"({entre} entre sequências diferentes); {redundantes} quadros marcados como redundantes")
        if args.folha_contatos:
            destino = projeto.derived / "dedup" / "folha_contatos.png"
            n = folha_contatos(coletar_itens(projeto), tuple(cfg["faixa_folha_contatos"]), destino)
            print(f"folha de contatos com {n} pares: {projeto.relativo(destino)}")
        if not rel["conferencia_visual"]:
            print("pendente: conferência visual do limiar (FR-009) com --confirmar-limiar")
    return 0

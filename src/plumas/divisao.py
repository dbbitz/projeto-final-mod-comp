"""Divisão agrupada sem vazamento (US3; FR-011–FR-015; research R7).

Unidade de divisão: o grupo formado pela união de itens ligados por evento, sequência ou par quase
idêntico (union-find). Itens são originais (pelas fichas) e negativos públicos aprovados.

- Teste: grupos com vídeo próprio (uso ``teste_positivo``) e grupos de negativos públicos revisados.
- Treino/validação: demais grupos, sorteados com semente fixa buscando 80/20 em número de grupos.
- Um grupo que misture material reservado ao teste com material de terceiros é recusado: colocá-lo
  no teste violaria o FR-012, e fora do teste haveria vazamento.
- Uma divisão ``final`` nunca é regravada (FR-015); versões novas exigem justificativa.
"""

import random
from collections import defaultdict
from pathlib import Path

import yaml

from . import schemas
from .config import Projeto
from .duplicatas import carregar_relatorio_atual
from .erros import ErroValidacao
from .fichas import carregar_ficha, listar_ids, usos_permitidos, validar_catalogo
from .negativos import carregar_lista
from .quadros import carregar_manifesto
from .registro import registrar_execucao

SUBCONJUNTOS = ("treino", "validacao", "teste")


class UniaoBusca:
    def __init__(self):
        self.pai: dict[str, str] = {}
        self.motivos: dict[str, list[str]] = defaultdict(list)

    def adicionar(self, x: str) -> None:
        self.pai.setdefault(x, x)

    def achar(self, x: str) -> str:
        self.adicionar(x)
        while self.pai[x] != x:
            self.pai[x] = self.pai[self.pai[x]]
            x = self.pai[x]
        return x

    def unir(self, a: str, b: str, motivo: str) -> None:
        ra, rb = self.achar(a), self.achar(b)
        if ra != rb:
            self.pai[max(ra, rb)] = min(ra, rb)
        self.motivos[a].append(motivo)

    def grupos(self) -> list[dict]:
        membros: dict[str, list[str]] = defaultdict(list)
        for x in self.pai:
            membros[self.achar(x)].append(x)
        saida = []
        for itens in membros.values():
            itens.sort()
            ligacoes = sorted({m for i in itens for m in self.motivos.get(i, [])})
            saida.append({"id": f"g-{itens[0]}", "itens": itens, "ligacoes": ligacoes})
        return sorted(saida, key=lambda g: g["id"])


def coletar(projeto: Projeto) -> dict:
    """Itens da divisão, mapa quadro→item e pares quase idênticos."""
    taxa = float(projeto.config["extracao"]["taxa_quadros"])
    relatorio, codigo = validar_catalogo(projeto)
    if codigo:
        problemas = [f"{o['id']}: {e}" for o in relatorio["originais"] for e in o["erros"]]
        problemas += [f"{o['id']}: integridade {o['integridade']}" for o in relatorio["originais"]
                      if o["integridade"] != "ok"]
        raise ErroValidacao("divisão recusada: catálogo inválido (rode 'plumas validar')", problemas)
    itens: dict[str, dict] = {}
    quadro_item: dict[str, str] = {}
    sem_uso = []
    for id_ in listar_ids(projeto):
        ficha = carregar_ficha(projeto, id_)
        usos, _ = usos_permitidos(ficha)
        if "teste_positivo" not in usos and "treino_validacao" not in usos:
            sem_uso.append(f"{id_}: autoria={ficha['autoria']}, tipo={ficha['tipo']} "
                           "(nem positivo do teste nem treino/validação)")
        itens[id_] = {"tipo": "original", "evento": ficha["evento"], "sequencia": ficha["sequencia"],
                      "reservado_teste": "teste_positivo" in usos, "autoria": ficha["autoria"]}
        for q in carregar_manifesto(projeto, id_, taxa)["quadros"]:
            quadro_item[q["id"]] = id_
    pendentes = 0
    for neg in carregar_lista(projeto)["itens"]:
        if neg.get("revisao") == "revisado_sem_fumaca":
            itens[neg["id"]] = {"tipo": "negativo_publico", "evento": None,
                                "sequencia": f"figlib:{neg['sequencia']}", "reservado_teste": True,
                                "autoria": "terceiros"}
            quadro_item[neg["id"]] = neg["id"]
        elif neg.get("revisao") == "pendente":
            pendentes += 1
    from .dfire import itens_recorte

    for it in itens_recorte(projeto):  # recorte do D-Fire (spec 002): só treino/validação
        itens[it["id"]] = {"tipo": "publico_treino", "evento": None, "sequencia": f"dfire:{it['id']}",
                           "reservado_teste": False, "autoria": "terceiros"}
        quadro_item[it["id"]] = it["id"]
    if sem_uso:
        raise ErroValidacao("divisão recusada: originais sem subconjunto permitido (FR-012)", sem_uso)
    rel = carregar_relatorio_atual(projeto)
    pares = [p for p in rel["pares"] if p["a"] in quadro_item and p["b"] in quadro_item]
    return {"itens": itens, "quadro_item": quadro_item, "pares": pares, "relatorio_dup": rel,
            "negativos_pendentes": pendentes}


def agrupar(itens: dict[str, dict], quadro_item: dict[str, str], pares: list[dict]) -> list[dict]:
    uf = UniaoBusca()
    por_evento: dict[str, list[str]] = defaultdict(list)
    por_seq: dict[str, list[str]] = defaultdict(list)
    for id_, it in sorted(itens.items()):
        uf.adicionar(id_)
        if it["evento"]:
            por_evento[it["evento"]].append(id_)
        por_seq[it["sequencia"]].append(id_)
    for ev, ids in por_evento.items():
        for outro in ids[1:]:
            uf.unir(ids[0], outro, f"evento: {ev}")
    for seq, ids in por_seq.items():
        for outro in ids[1:]:
            uf.unir(ids[0], outro, f"sequencia: {seq}")
    for p in pares:
        a, b = quadro_item[p["a"]], quadro_item[p["b"]]
        if a != b:
            uf.unir(a, b, f"quase_duplicata: {p['a']} × {p['b']} (d={p['d']})")
    return uf.grupos()


def atribuir(grupos: list[dict], itens: dict[str, dict], semente: int,
             proporcao: tuple[float, float]) -> list[dict]:
    conflitos = []
    restantes = []
    for g in grupos:
        reservados = [i for i in g["itens"] if itens[i]["reservado_teste"]]
        if reservados and len(reservados) != len(g["itens"]):
            outros = [i for i in g["itens"] if not itens[i]["reservado_teste"]]
            conflitos.append(f"{g['id']}: {reservados} (reservado ao teste) ligado a {outros} "
                             f"por {g['ligacoes']}")
        elif reservados:
            g["subconjunto"] = "teste"
        else:
            restantes.append(g)
    if conflitos:
        raise ErroValidacao("divisão recusada: grupo mistura teste e treino/validação", conflitos)
    _sortear(restantes, semente, proporcao)
    return sorted(grupos, key=lambda g: (SUBCONJUNTOS.index(g["subconjunto"]), g["id"]))


def _sortear(restantes: list[dict], semente: int, proporcao: tuple[float, float]) -> None:
    """Sorteia treino/validação entre grupos, buscando a proporção em número de grupos."""
    rng = random.Random(semente)
    ordem = sorted(restantes, key=lambda g: g["id"])
    rng.shuffle(ordem)
    n_val = round(len(ordem) * proporcao[1] / sum(proporcao)) if len(ordem) >= 2 else 0
    n_val = max(n_val, 1) if len(ordem) >= 2 else n_val
    for k, g in enumerate(ordem):
        g["subconjunto"] = "validacao" if k < n_val else "treino"


def herdar(grupos: list[dict], itens: dict[str, dict], anterior: dict, semente: int,
           proporcao: tuple[float, float]) -> list[dict]:
    """Mantém o subconjunto dos grupos da versão final ``anterior`` e sorteia só os grupos novos
    (spec 002, FR-023; research R9). O teste tem de ficar idêntico ao da versão anterior."""
    if anterior["estado"] != "final":
        raise ErroValidacao(f"só se herda de uma divisão final; a v{anterior['versao']} é provisória")
    sub_antigo = {i: g["subconjunto"] for g in anterior["grupos"] for i in g["itens"]}
    conflitos, novos = [], []
    for g in grupos:
        antigos = {sub_antigo[i] for i in g["itens"] if i in sub_antigo}
        recem = [i for i in g["itens"] if i not in sub_antigo]
        if len(antigos) > 1:
            conflitos.append(f"{g['id']}: junta grupos da v{anterior['versao']} em {sorted(antigos)} "
                             f"por {g['ligacoes']}")
        elif antigos:
            sub = antigos.pop()
            reservados = [i for i in g["itens"] if itens[i]["reservado_teste"]]
            if sub == "teste" and recem:
                conflitos.append(f"{g['id']}: itens novos {recem} ligados ao teste por {g['ligacoes']}")
            elif sub != "teste" and reservados:
                conflitos.append(f"{g['id']}: {reservados} (reservado ao teste) ligado a grupo de {sub} "
                                 f"por {g['ligacoes']}")
            g["subconjunto"] = sub
        elif any(itens[i]["reservado_teste"] for i in g["itens"]):
            conflitos.append(f"{g['id']}: item novo reservado ao teste mudaria o teste (FR-023)")
        else:
            novos.append(g)
    if conflitos:
        raise ErroValidacao("divisão recusada: a herança da versão anterior não se mantém", conflitos)
    _sortear(novos, semente, proporcao)
    teste_antigo = {i for i, s in sub_antigo.items() if s == "teste"}
    teste_novo = {i for g in grupos if g["subconjunto"] == "teste" for i in g["itens"]}
    if teste_antigo != teste_novo:
        raise ErroValidacao(f"divisão recusada: o teste mudou em relação à v{anterior['versao']} (FR-023)",
                            [f"saíram: {sorted(teste_antigo - teste_novo)}",
                             f"entraram: {sorted(teste_novo - teste_antigo)}"])
    return sorted(grupos, key=lambda g: (SUBCONJUNTOS.index(g["subconjunto"]), g["id"]))


def verificar(grupos: list[dict], quadro_item: dict[str, str], pares: list[dict],
              itens: dict[str, dict]) -> dict:
    """Confere que nenhum item, evento, sequência ou par quase idêntico cruza subconjuntos (FR-014)."""
    sub_item: dict[str, set] = defaultdict(set)
    for g in grupos:
        for i in g["itens"]:
            sub_item[i].add(g["subconjunto"])
    cruzados = [f"item {i} em {sorted(s)}" for i, s in sorted(sub_item.items()) if len(s) > 1]
    for chave in ("evento", "sequencia"):
        sub_chave: dict[str, set] = defaultdict(set)
        for i, it in itens.items():
            if it[chave] and i in sub_item:
                sub_chave[it[chave]] |= sub_item[i]
        cruzados += [f"{chave} {k} em {sorted(s)}" for k, s in sorted(sub_chave.items()) if len(s) > 1]
    pares_cruzados = []
    for p in pares:
        sa = sub_item.get(quadro_item.get(p["a"]), set())
        sb = sub_item.get(quadro_item.get(p["b"]), set())
        if sa and sb and sa != sb:
            pares_cruzados.append(f"{p['a']} ({'/'.join(sorted(sa))}) × {p['b']} "
                                  f"({'/'.join(sorted(sb))}), d={p['d']}")
    return {"grupos_cruzados": cruzados, "pares_quase_identicos_cruzados": pares_cruzados}


def contagens(grupos: list[dict], proporcao: tuple[float, float]) -> dict:
    c = {s: {"grupos": 0, "itens": 0} for s in SUBCONJUNTOS}
    for g in grupos:
        c[g["subconjunto"]]["grupos"] += 1
        c[g["subconjunto"]]["itens"] += len(g["itens"])
    tv = c["treino"]["grupos"] + c["validacao"]["grupos"]
    alvo = proporcao[0] / sum(proporcao)
    if tv:
        frac = c["treino"]["grupos"] / tv
        c["desvio_80_20"] = (f"{c['treino']['grupos']}/{tv} = {frac:.2f} dos grupos em treino "
                             f"(alvo {alvo:.2f}; desvio {frac - alvo:+.2f})")
    else:
        c["desvio_80_20"] = "sem grupos de treino/validação"
    return c


def versoes_existentes(projeto: Projeto) -> list[tuple[int, Path]]:
    saida = []
    for p in projeto.splits.glob("divisao_v*.yaml"):
        try:
            saida.append((int(p.stem.removeprefix("divisao_v")), p))
        except ValueError:
            continue
    return sorted(saida)


def carregar_divisao(projeto: Projeto, versao: int | None = None) -> dict:
    versoes = versoes_existentes(projeto)
    if not versoes:
        raise ErroValidacao("nenhuma divisão encontrada; rode 'plumas dividir'")
    if versao is None:
        caminho = versoes[-1][1]
    elif versao in dict(versoes):
        caminho = dict(versoes)[versao]
    else:
        raise ErroValidacao(f"divisão v{versao} não existe; existentes: "
                            + ", ".join(f"v{v}" for v, _ in versoes))
    return yaml.safe_load(caminho.read_text(encoding="utf-8"))


def gerar(projeto: Projeto, semente: int | None = None, finalizar: bool = False,
          justificativa: str | None = None, herdar_de: int | None = None) -> tuple[dict, Path]:
    cfg = projeto.config["divisao"]
    semente = int(cfg["semente"] if semente is None else semente)
    proporcao = tuple(cfg["proporcao_treino_validacao"])
    dados = coletar(projeto)
    agrupados = agrupar(dados["itens"], dados["quadro_item"], dados["pares"])
    if herdar_de is not None:
        grupos = herdar(agrupados, dados["itens"], carregar_divisao(projeto, herdar_de), semente, proporcao)
    else:
        grupos = atribuir(agrupados, dados["itens"], semente, proporcao)
    verificacao = verificar(grupos, dados["quadro_item"], dados["pares"], dados["itens"])
    if verificacao["grupos_cruzados"] or verificacao["pares_quase_identicos_cruzados"]:
        raise ErroValidacao("divisão recusada: vazamento entre subconjuntos",
                            verificacao["grupos_cruzados"] + verificacao["pares_quase_identicos_cruzados"])

    teste = [g for g in grupos if g["subconjunto"] == "teste"]
    pendencias = []
    if not any(dados["itens"][i]["tipo"] == "original" for g in teste for i in g["itens"]):
        pendencias.append("sem_positivo_proprio_no_teste")
    if not any(dados["itens"][i]["tipo"] == "negativo_publico" for g in teste for i in g["itens"]):
        pendencias.append("sem_negativos_no_teste")
    if not (dados["relatorio_dup"].get("conferencia_visual") or {}).get("confirmada"):
        pendencias.append("limiar_phash_nao_conferido")
    if dados["negativos_pendentes"]:
        pendencias.append(f"negativos_pendentes_de_revisao: {dados['negativos_pendentes']}")
    if dados["relatorio_dup"]["limiar_hamming"] != projeto.config["quase_duplicatas"]["limiar_hamming"]:
        pendencias.append("quase_duplicatas_com_limiar_diferente_da_config")

    versoes = versoes_existentes(projeto)
    ultima = yaml.safe_load(versoes[-1][1].read_text(encoding="utf-8")) if versoes else None
    if ultima and ultima["estado"] == "provisoria":
        versao = ultima["versao"]  # provisória pode ser regerada
        justificativa = justificativa or ultima.get("justificativa")
    else:
        versao = (ultima["versao"] + 1) if ultima else 1
    if versao >= 2 and not justificativa:
        raise ErroValidacao(f"a versão {versao} exige --justificativa (FR-015): "
                            f"a v{versao - 1} é final e não pode ser alterada")
    if finalizar and pendencias:
        raise ErroValidacao("a divisão não pode ser finalizada", pendencias)

    divisao = {
        "versao": versao,
        "estado": "final" if finalizar else "provisoria",
        "semente": semente,
        "config": {"divisao": cfg, "quase_duplicatas": projeto.config["quase_duplicatas"],
                   "extracao": projeto.config["extracao"]},
        "justificativa": justificativa,
        **({"herdada_de": herdar_de} if herdar_de is not None else {}),
        "grupos": grupos,
        "contagens": contagens(grupos, proporcao),
        "verificacao": verificacao,
        "pendencias": pendencias,
    }
    problemas = schemas.erros("divisao", divisao)
    if problemas:
        raise ErroValidacao("divisão inválida", problemas)
    caminho = projeto.splits / f"divisao_v{versao}.yaml"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    cabecalho = ("# Divisão gerada por 'plumas dividir' (specs/001-dados). Não editar à mão.\n"
                 "# Data, versões e commit da geração: experiments/runs/*_dividir.json\n")
    caminho.write_text(cabecalho + yaml.safe_dump(divisao, allow_unicode=True, sort_keys=False, width=110),
                       encoding="utf-8")
    return divisao, caminho


def cli_dividir(projeto: Projeto, args) -> int:
    with registrar_execucao(projeto, "dividir", vars(args), semente=args.semente) as reg:
        divisao, caminho = gerar(projeto, args.semente, args.finalizar, args.justificativa,
                                 getattr(args, "herdar", None))
        reg.adicionar_saida(caminho)
    c = divisao["contagens"]
    print(f"divisão v{divisao['versao']} ({divisao['estado']}): {projeto.relativo(caminho)}")
    for s in SUBCONJUNTOS:
        nomes = [", ".join(g["itens"]) for g in divisao["grupos"] if g["subconjunto"] == s]
        print(f"  {s:<9} {c[s]['grupos']} grupos, {c[s]['itens']} itens: {' | '.join(nomes) or '—'}")
    print(f"  {c['desvio_80_20']}")
    print("  verificação de vazamento: ok")
    if divisao["pendencias"]:
        print("  pendências para finalizar: " + "; ".join(divisao["pendencias"]))
    return 0

"""Relatório da P1 a partir das avaliações registradas (spec 002; FR-011, FR-027, SC-009; R12).

Agrupa as consultas ao teste por configuração, mostra cada semente, a média e a amplitude
(mínimo–máximo), e compara as configurações ``projeto`` e ``dfire_ajuste``: uma diferença de médias
menor que a maior amplitude entre sementes é relatada como inconclusiva.
"""

import json
from datetime import date
from pathlib import Path

from .config import Projeto
from .erros import ErroValidacao
from .registro import registrar_execucao

METRICAS = (("precisao", "Precisão"), ("revocacao", "Revocação"), ("f1", "F1"), ("map50", "mAP@0,5"),
            ("map50_95", "mAP@0,5:0,95"))
COMPARACAO = ("projeto", "dfire_ajuste")
ATRIBUICOES = (
    "Negativos do teste: Data courtesy of HPWREN, University of California San Diego "
    "(https://www.hpwren.ucsd.edu/); FIgLib, Dewangan et al. (2022), *Remote Sensing* 14(4):1007 "
    "(CC BY-NC 4.0).",
    "Recorte de treino: D-Fire, Venâncio et al. (2022), *Neural Computing and Applications* "
    "(CC0 1.0; https://github.com/gaia-solutions-on-demand/DFireDataset).",
    "Detector: Ultralytics YOLO26 (AGPL-3.0).",
)


def coletar(projeto: Projeto, consultas: dict[str, int] | None = None) -> list[dict]:
    """Uma consulta por versão concluída: a indicada em ``consultas`` ou a primeira (FR-012)."""
    saida = []
    for reg_p in sorted(projeto.modelos.glob("*/registro.json")):
        reg = json.loads(reg_p.read_text(encoding="utf-8"))
        if reg["estado"] != "concluido":
            continue
        base = projeto.avaliacoes / reg["versao"]
        feitas = sorted(int(p.name.removeprefix("consulta-")) for p in base.glob("consulta-*"))
        if not feitas:
            continue
        n = (consultas or {}).get(reg["versao"], feitas[0])
        if n not in feitas:
            raise ErroValidacao(f"{reg['versao']}: consulta {n} não existe (existentes: {feitas})")
        met = json.loads((base / f"consulta-{n}" / "metricas.json").read_text(encoding="utf-8"))
        saida.append({"registro": reg, "metricas": met, "consulta": n, "n_consultas": len(feitas)})
    return saida


def resumo(avaliacoes: list[dict]) -> dict[str, dict]:
    por_conf: dict[str, list[dict]] = {}
    for a in avaliacoes:
        por_conf.setdefault(a["registro"]["configuracao"], []).append(a)
    saida = {}
    for conf, lista in sorted(por_conf.items()):
        lista.sort(key=lambda a: a["registro"]["semente"])
        m = {}
        for k, _ in METRICAS:
            vals = [a["metricas"]["geral"][k]["valor"] for a in lista]
            vals = [v for v in vals if v is not None]
            m[k] = ({"media": sum(vals) / len(vals), "min": min(vals), "max": max(vals),
                     "amplitude": max(vals) - min(vals)} if vals else None)
        taxas = [a["metricas"]["negativos"].get("geral", {}).get("taxa_fp") for a in lista]
        taxas = [t for t in taxas if t is not None]
        m["taxa_fp_negativos"] = ({"media": sum(taxas) / len(taxas), "min": min(taxas), "max": max(taxas),
                                   "amplitude": max(taxas) - min(taxas)} if taxas else None)
        saida[conf] = {"avaliacoes": lista, "metricas": m}
    return saida


def comparar(res: dict[str, dict]) -> dict[str, dict] | None:
    a, b = COMPARACAO
    if a not in res or b not in res:
        return None
    saida = {}
    for k in [m for m, _ in METRICAS] + ["taxa_fp_negativos"]:
        ma, mb = res[a]["metricas"][k], res[b]["metricas"][k]
        if ma is None or mb is None:
            saida[k] = None
            continue
        dif = mb["media"] - ma["media"]
        amp = max(ma["amplitude"], mb["amplitude"])
        saida[k] = {"diferenca": dif, "maior_amplitude": amp,
                    "conclusao": "inconclusiva" if abs(dif) <= amp else (f"{b} maior" if dif > 0 else f"{a} maior")}
    return saida


def _f(v) -> str:
    return "—" if v is None else f"{v:.3f}".replace(".", ",")


def _ic(x: dict) -> str:
    ic = x.get("ic95")
    return f"{_f(x['valor'])} ({_f(ic[0])}–{_f(ic[1])})" if ic else _f(x["valor"])


def gerar_markdown(res: dict[str, dict], comp: dict | None) -> str:
    linhas = [f"# Relatório da P1: detector de plumas ({date.today().isoformat()})", "",
              "Gerado por `plumas relatorio p1` a partir de `experiments/avaliacoes/`. Métricas só do "
              "conjunto de teste; limiar de confiança e época fixados antes de qualquer consulta (FR-009). "
              "Caixas e áreas são medidas aparentes (pixels ou fração da imagem).", ""]
    linhas += ["## Por semente", "", "| Configuração | Semente | Versão | Consulta | "
               + " | ".join(n for _, n in METRICAS) + " | FP nos negativos |",
               "|---|---|---|---|" + "---|" * len(METRICAS) + "---|"]
    for conf, r in res.items():
        for a in r["avaliacoes"]:
            g, neg = a["metricas"]["geral"], a["metricas"]["negativos"].get("geral", {})
            consulta = f"{a['consulta']} de {a['n_consultas']}"
            linhas.append(f"| {conf} | {a['registro']['semente']} | `{a['registro']['versao']}` | {consulta} | "
                          + " | ".join(_ic(g[k]) for k, _ in METRICAS)
                          + f" | {_f(neg.get('taxa_fp'))} |")
    linhas += ["", "## Média e amplitude entre sementes (FR-027)", "",
               "| Configuração | " + " | ".join(n for _, n in METRICAS) + " | FP nos negativos |",
               "|---|" + "---|" * (len(METRICAS) + 1)]
    for conf, r in res.items():
        cel = []
        for k in [m for m, _ in METRICAS] + ["taxa_fp_negativos"]:
            m = r["metricas"][k]
            cel.append("—" if m is None else f"{_f(m['media'])} [{_f(m['min'])}–{_f(m['max'])}]")
        linhas.append(f"| {conf} | " + " | ".join(cel) + " |")
    if comp:
        linhas += ["", f"## Comparação: {COMPARACAO[1]} − {COMPARACAO[0]} (SC-009)", "",
                   "| Métrica | Diferença de médias | Maior amplitude | Conclusão |", "|---|---|---|---|"]
        nomes = dict(METRICAS) | {"taxa_fp_negativos": "FP nos negativos"}
        for k, c in comp.items():
            if c:
                linhas.append(f"| {nomes[k]} | {_f(c['diferenca'])} | {_f(c['maior_amplitude'])} | {c['conclusao']} |")
        linhas += ["", "Diferenças menores ou iguais à maior amplitude entre sementes são inconclusivas."]
    linhas += ["", "## Falsos positivos nos negativos, por tipo e origem", ""]
    for conf, r in res.items():
        for a in r["avaliacoes"]:
            neg = a["metricas"]["negativos"]
            partes = [f"{t}: {_f(v['taxa_fp'])} (n={v['n']})" for t, v in neg["por_tipo"].items()]
            partes += [f"origem {o}: {_f(v['taxa_fp'])} (n={v['n']})" for o, v in neg["por_origem"].items()]
            linhas.append(f"- `{a['registro']['versao']}`: " + "; ".join(partes))
    linhas += ["", "## Estratos (descritivos quando n < mínimo)", ""]
    for conf, r in res.items():
        a = r["avaliacoes"][0]
        for chave, vals in a["metricas"]["estratos"].items():
            partes = [f"{v}: revocação {_f(m.get('revocacao'))} (n={m.get('n', m.get('n_caixas_ref'))}"
                      f"{', descritivo' if m['descritivo'] else ''})" for v, m in vals.items()]
            linhas.append(f"- {conf}, {chave}: " + "; ".join(partes))
    avisos = sorted({av for r in res.values() for a in r["avaliacoes"] for av in a["metricas"]["avisos"]})
    linhas += ["", "## Limitações (Princípio VII)", ""] + [f"- {a}" for a in avisos]
    linhas += ["", "## Atribuições", ""] + [f"- {a}" for a in ATRIBUICOES] + [""]
    return "\n".join(linhas)


def gerar(projeto: Projeto, consultas: dict[str, int] | None = None) -> tuple[Path, dict]:
    avaliacoes = coletar(projeto, consultas)
    if not avaliacoes:
        raise ErroValidacao("nenhuma avaliação registrada; rode 'plumas detector avaliar'")
    res = resumo(avaliacoes)
    comp = comparar(res)
    projeto.relatorios.mkdir(parents=True, exist_ok=True)
    caminho = projeto.relatorios / f"p1_{date.today().strftime('%Y%m%d')}.md"
    caminho.write_text(gerar_markdown(res, comp), encoding="utf-8")
    return caminho, {"configuracoes": {c: r["metricas"] for c, r in res.items()}, "comparacao": comp}


def cli_relatorio(projeto: Projeto, args) -> int:
    consultas = {}
    for c in args.consultas:
        versao, _, n = c.rpartition(":")
        if not versao or not n.isdigit():
            raise ErroValidacao(f"formato inválido em --consultas: '{c}' (use VERSAO:N)")
        consultas[versao] = int(n)
    with registrar_execucao(projeto, "relatorio_p1", vars(args)) as reg:
        caminho, dados = gerar(projeto, consultas)
        reg.adicionar_saida(caminho)
    print(f"relatório P1: {projeto.relativo(caminho)}")
    for conf, m in dados["configuracoes"].items():
        if m["map50"]:
            print(f"  {conf}: mAP@0,5 médio {m['map50']['media']:.3f} [{m['map50']['min']:.3f}–{m['map50']['max']:.3f}]")
    if dados["comparacao"] and dados["comparacao"]["map50"]:
        print(f"  comparação mAP@0,5: {dados['comparacao']['map50']['conclusao']}")
    return 0

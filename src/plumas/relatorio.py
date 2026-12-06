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


# ---------------------------------------------------------------- P2 (spec 003)

def consultas_p2(projeto: Projeto) -> list[tuple[Path, dict]]:
    saida = []
    for p in sorted(projeto.avaliacoes_sam.glob("*/consulta-*/metricas.json")):
        saida.append((p, json.loads(p.read_text(encoding="utf-8"))))
    return sorted(saida, key=lambda x: x[1]["data"])


def _ic_p2(m: dict) -> str:
    ic = m.get("ic95")
    return f"{_f(m['valor'])} ({_f(ic[0])}–{_f(ic[1])})" if ic else _f(m["valor"])


def markdown_p2(met: dict, caminho_met: str, todas: list[tuple[str, dict]]) -> str:
    ln = [f"# Relatório da P2: segmentação com SAM ({date.today().isoformat()})", "",
          "Gerado por `plumas relatorio p2`. A P2 pergunta se a segmentação com SAM, usando as caixas como "
          "prompt, representa de forma consistente a forma visível da pluma. Medidas aparentes (pixels ou "
          "fração da imagem); pixels `incerto` das referências ficam fora das métricas.", "",
          f"Consulta {met['consulta']} à avaliação (`{caminho_met}`), critério fixado em {met['fixado_em']}.", "",
          "## Métricas com referência (máscaras automáticas, antes da revisão)", ""]
    if not met["por_fonte"]:
        ln.append("Não medidas: o grupo decidiu, em 2026-12-06, não anotar máscaras de referência. A P2 responde "
                  "sobre a **consistência** da segmentação (revisão, métricas sem referência e estabilidade), "
                  "não sobre a exatidão do contorno.")
    else:
        ln += ["| Caixas usadas como prompt | Execução | Quadros | Perdidas | IoU | Precisão | Revocação |",
               "|---|---|---|---|---|---|---|"]
        nomes = {"referencia": "referência (só o segmentador)", "detector": "detector (pipeline)"}
        for fonte, m in met["por_fonte"].items():
            ln.append(f"| {nomes.get(fonte, fonte)} | `{m['execucao']}` | {m['n_quadros']} | {len(m['perdidas'])} | "
                      f"{_ic_p2(m['iou'])} | {_ic_p2(m['precisao'])} | {_ic_p2(m['revocacao'])} |")
        ln += ["", "Na coluna do detector, um quadro com pluma de referência e sem caixa conta como máscara vazia (IoU 0)."]
    t = met.get("teto_anotadores")
    ln += ["", "## Teto entre anotadores", ""]
    if not met["por_fonte"]:
        ln.append("Não se aplica (sem referências).")
    elif t:
        ln.append(f"IoU entre {' e '.join(t['anotadores'])} em {t['n_quadros']} quadros: média {_f(t['iou']['valor'])} "
                  f"(mín. {_f(t['iou']['min'])}, máx. {_f(t['iou']['max'])}). Um IoU do segmentador perto desse "
                  "valor está no limite da concordância humana.")
    else:
        ln.append("Não medido (sem a anotação em dobro).")
    r = met["revisao"]
    ln += ["", "## Revisão das máscaras", "", "| Status | Propostas | Proporção |", "|---|---|---|"]
    for st, n in r["contagens"].items():
        ln.append(f"| {st} | {n} | {_f(r['proporcoes'][st])} |")
    ln += ["", "## Métricas sem referência, por status", "",
           "| Status | n | Componentes (média) | Fração fora da caixa | Fração da imagem |", "|---|---|---|---|---|"]
    for st, m in met["sem_referencia"].items():
        ln.append(f"| {st} | {m['n']} | {_f(m['componentes_media'])} | {_f(m['fracao_fora_media'])} | "
                  f"{_f(m['fracao_imagem_media'])} |")
    ln += ["", "## Estabilidade da área aparente entre quadros consecutivos", "",
           "Variação relativa |A₂ − A₁| ÷ média, por original.", "",
           "| Original | Câmera | Pares | Mediana | Q1 | Q3 |", "|---|---|---|---|---|---|"]
    for orig, e in met["estabilidade_area"].items():
        ln.append(f"| {orig} | {e['camera']} | {e['n_pares']} | {_f(e['mediana'])} | {_f(e['q1'])} | {_f(e['q3'])} |")
    ln += ["", "Com câmera móvel, a variação mistura o movimento da câmera com a da pluma.", "",
           "## Limitações (Princípio VII)", ""] + [f"- {a}" for a in met["avisos"]]
    ln += ["", "## Consultas à avaliação registradas", ""]
    ln += [f"- `{c}`: consulta {m['consulta']} em {m['data']}" for c, m in todas]
    ln += ["", "## Atribuições", "", "- Segmentador: SAM ViT-B, Kirillov et al. (2023), checkpoint oficial (Apache-2.0), "
           "executado pelo Ultralytics (AGPL-3.0).", ""]
    return "\n".join(ln)


def gerar_p2(projeto: Projeto, consulta: int | None = None) -> tuple[Path, dict]:
    todas = consultas_p2(projeto)
    escolhidas = [x for x in todas if consulta is None or x[1]["consulta"] == consulta]
    if not escolhidas:
        raise ErroValidacao("nenhuma consulta à avaliação da P2 registrada" if consulta is None
                            else f"consulta {consulta} da P2 não existe")
    caminho_met, met = escolhidas[-1]
    projeto.relatorios.mkdir(parents=True, exist_ok=True)
    caminho = projeto.relatorios / f"p2_{date.today().strftime('%Y%m%d')}.md"
    caminho.write_text(markdown_p2(met, projeto.relativo(caminho_met),
                                   [(projeto.relativo(p), m) for p, m in todas]), encoding="utf-8")
    return caminho, met


# ---------------------------------------------------------------- P3 (spec 004)


def _q(x: dict | None, casas: int = 3) -> str:
    if not x:
        return "—"
    fmt = lambda v: f"{v:.{casas}f}".replace(".", ",")
    return f"{fmt(x['mediana'])} [Q1 {fmt(x['q1'])}, Q3 {fmt(x['q3'])}] (n = {x['n']})"


def _f1(v: float) -> str:
    return f"{v:.1f}".replace(".", ",")


def execucoes_com_serie(projeto: Projeto) -> list[str]:
    if not projeto.temporal.exists():
        return []
    return sorted((p.parent.name for p in projeto.temporal.glob("*/resumo.json")),
                  key=lambda e: (projeto.temporal / e / "resumo.json").stat().st_mtime)


def markdown_p3(projeto: Projeto, execucao: str, r: dict, comp: dict | None, figuras: list[str]) -> str:
    L = [f"# Relatório P3 — variação temporal aparente da pluma ({r['original']})", "",
         f"Gerado em {date.today().isoformat()} a partir de `{projeto.relativo(projeto.temporal / execucao)}` "
         f"(execução de propagação `{execucao}`).", "",
         "> **Caráter exploratório.** Todas as medidas são **aparentes**, na imagem (px, px², px/s, graus), "
         "sem calibração. Não são distâncias, velocidades físicas nem direção de vento.", "",
         "## Pergunta", "",
         "P3: como a área, a orientação e o centroide aparentes da pluma variam ao longo do vídeo?", "",
         "## Cobertura e lacunas", "",
         f"- Quadros: {r['n_quadros']} (intervalo nominal {str(r['intervalo_nominal_s']).replace('.', ',')} s; "
         "tempo relativo ao início do vídeo, sem horário UTC).",
         f"- Com máscara utilizável (aceita ou corrigida): {r['n_com_mascara']}; cobertura temporal "
         f"{r['cobertura_temporal']:.1%}".replace(".", ",") + ".",
         f"- Lacunas: {len(r['lacunas'])}; quebras de associação (IoU < {str(r['iou_minimo']).replace('.', ',')}): "
         f"{r['n_quebras']}; trechos contínuos: {r['n_trechos']}.", ""]
    if r["lacunas"]:
        L += ["| Início | Fim | Quadros | Duração (s) | Motivos |", "|---|---|---|---|---|"]
        L += [f"| {l['inicio']} | {l['fim']} | {l['n_quadros']} | {str(l['duracao_s']).replace('.', ',')} | "
              f"{', '.join(l['motivos'])} |" for l in r["lacunas"]]
        L.append("")
    L += ["Nenhum valor é interpolado nas lacunas, e nenhum deslocamento atravessa lacuna ou quebra.", "",
          "## Variação entre quadros consecutivos associados", "",
          "Mediana [quartis] dos pares consecutivos associados.", "",
          "| Grandeza | Mediana [Q1, Q3] |", "|---|---|",
          f"| IoU entre máscaras consecutivas | {_q(r.get('iou_consecutivos'))} |",
          f"| \\|Δc\\| (px aparente) | {_q(r['modulo_px_aparente'], 2)} |",
          f"| \\|Δc\\| sem pares com máscara truncada (px aparente) | {_q(r.get('modulo_px_aparente_sem_truncada'), 2)} |",
          f"| \\|Δc\\| ÷ Δt (px/s aparente) | {_q(r['modulo_px_s_aparente'], 2)} |",
          f"| Δárea relativa (fração) | {_q(r['darea_relativa'])} |",
          f"| \\|Δorientação\\| (graus, periódica de 180°) | {_q(r['dorientacao_abs_graus'], 2)} |", ""]
    d = r.get("direcao")
    if d:
        L += [f"Direção média de Δc na tela (0° direita, 90° cima): {d['direcao_media_graus_tela']:.0f}°, "
              f"com comprimento resultante {d['comprimento_resultante']:.2f} (1 = todos na mesma direção; "
              f"perto de 0 = direções dispersas).".replace(".", ",", 1), ""]
    tot = r.get("deslocamento_total_px_aparente")
    if tot:
        L += [f"Deslocamento do centroide entre o primeiro e o último quadro com máscara ({tot['de']} → {tot['ate']}): "
              f"Δx = {_f1(tot['dx'])} px, Δy = {_f1(tot['dy'])} px (aparentes; y para baixo).", ""]
    L += ["## Concordância com a segmentação quadro a quadro", ""]
    if comp:
        L += [f"Comparação com `{comp['execucao_quadro_a_quadro']}` (SAM ViT-B com a caixa de referência). "
              "Nenhum dos dois métodos é referência: é concordância, não exatidão.", "",
              "| Quadro | IoU | Fração da propagada fora da outra | Área propagada (px²) | Área quadro a quadro (px²) |",
              "|---|---|---|---|---|"]
        L += [f"| {q} | {_f(m['iou'])} | {_f(m['fracao_fora'])} | {m['area_propagada']} | {m['area_quadro_a_quadro']} |"
              for q, m in comp["quadros"].items()]
        L.append("")
    else:
        L += ["Não realizada (`plumas temporal comparar`).", ""]
    if figuras:
        L += ["## Figuras", ""] + [f"![{Path(f).stem}]({f})" for f in figuras] + [""]
    L += ["## Limitações", ""] + [f"- {x}" for x in r["limitacoes"]] + [
        "- Sem ERA5 nesta etapa: a compatibilidade com o vento é a P4 (etapa 005), e nenhuma direção aqui é "
        "direção de vento.", ""]
    return "\n".join(L)


def gerar_p3(projeto: Projeto, execucao: str | None = None) -> tuple[Path, dict]:
    todas = execucoes_com_serie(projeto)
    if not todas:
        raise ErroValidacao("nenhuma série temporal montada; rode 'plumas temporal serie'")
    execucao = execucao or todas[-1]
    if execucao not in todas:
        raise ErroValidacao(f"a execução '{execucao}' não tem série temporal")
    pasta = projeto.temporal / execucao
    r = json.loads((pasta / "resumo.json").read_text("utf-8"))
    comp = json.loads((pasta / "comparacao.json").read_text("utf-8")) if (pasta / "comparacao.json").exists() else None
    projeto.relatorios.mkdir(parents=True, exist_ok=True)
    figs = sorted((projeto.figuras_p3 / execucao).glob("*.png")) if (projeto.figuras_p3 / execucao).exists() else []
    rel = [str(f.relative_to(projeto.relatorios)) for f in figs]
    caminho = projeto.relatorios / f"p3_{date.today().strftime('%Y%m%d')}.md"
    caminho.write_text(markdown_p3(projeto, execucao, r, comp, rel), encoding="utf-8")
    return caminho, r


# ---------------------------------------------------------------- P4 e contexto do ERA5 (spec 005)


def _n(v, casas=1, sufixo=""):
    return "—" if v is None else f"{v:.{casas}f}".replace(".", ",") + sufixo


def markdown_p4(projeto: Projeto, cfg: dict, pedido: dict | None, reg: dict | None, ctx: dict | None,
                linhas: list[dict], p4s: list[dict]) -> str:
    L = ["# Relatório P4 — ERA5: contexto meteorológico e compatibilidade de direções", "",
         f"Gerado em {date.today().isoformat()}.", "",
         "> Três grandezas distintas: (i) o **deslocamento aparente** na imagem (px); (ii) o **vento do ERA5**, "
         "em escala de grade (m s⁻¹); (iii) uma trajetória de modelo físico (não usada). Compatibilidade de "
         "direções é **associação**, nunca causalidade.", "",
         "## Estado da P4", ""]
    if not p4s:
        L += ["Nenhuma avaliação registrada (`plumas era5 p4`).", ""]
    for d in p4s:
        if d["estado"] == "nao_testavel":
            L += [f"**{d['original']}: não testável.** Motivos:", ""] + [f"- {m}" for m in d["motivos"]] + [""]
        else:
            r = d["resumo"]
            L += [f"**{d['original']}: testável** (série `{d['execucao_temporal']}`, pedido `{d['pedido']}`, "
                  f"azimute {d['azimute_graus']:g}°, {d['metodo_vento']}).", "",
                  f"- compatíveis: {r['n_compativel']}; incompatíveis: "
                  f"{r['n_incompativel']}; indeterminados: {r['n_indeterminado']}",
                  f"- fração de compatíveis entre os determinados: {_n(r['fracao_compativel'], 2)}; "
                  f"fração com sinal lateral concordante: {_n(r['fracao_sinal_concordante'], 2)}", ""]
    lim = cfg["p4"]
    L += [f"Limiares fixados em {lim.get('fixado_em')}, antes de qualquer comparação real: diferença angular ≤ "
          f"{lim['limiar_graus']}°, |Δx| ≥ {lim['dx_minimo_px']} px, calmaria < {_n(lim['calmaria_m_s'])} m s⁻¹, "
          f"vento a {lim['nivel_vento']}. Só o lado do deslocamento (Δx) entra: Δx > 0 → azimute + 90°; "
          "Δx < 0 → azimute − 90°.", "",
          "## Pedido ao ERA5", ""]
    if pedido is None:
        L += ["Nenhum pedido gravado (`plumas era5 pedido`).", ""]
    else:
        L += [f"- Pedido `{pedido['id']}` para `{pedido['original']}`: ponto ({pedido['ponto']['lat']}, "
              f"{pedido['ponto']['lon']}), altitude {pedido['ponto'].get('alt_m')} m.",
              f"- Vídeo: {pedido['inicio_utc']} a {pedido['fim_utc']} (UTC; incerteza ±{pedido['incerteza_s']:g} s).",
              f"- Produto: {pedido['produto']['nome']} (doi:{pedido['produto']['doi']}; {pedido['produto']['licenca']}); "
              f"grade de {_n(cfg['grade_graus'], 2)}°, horária.",
              f"- Variáveis: " + ", ".join(f"`{k}` ({u})" for k, u in pedido["variaveis"].items()) + ".",
              f"- Área [N, O, S, L]: {pedido['area']}; janela {pedido['janela']['inicio']} a {pedido['janela']['fim']} "
              f"({len(pedido['janela']['horas'])} horas).", ""]
        if reg is None:
            L += ["**Contexto pendente**: o arquivo ainda não foi baixado. Siga `docs/ERA5_CDS.md` e rode "
                  f"`plumas era5 baixar --pedido {pedido['id']}` e `plumas era5 contexto --pedido {pedido['id']}`.", ""]
        else:
            L += [f"- Arquivo: `{reg['arquivo']}` ({reg['tamanho']} bytes, SHA-256 `{reg['sha256']}`), obtido por "
                  f"{reg['obtido_por']} em {reg['obtido_em']}.", ""]
    if ctx:
        L += ["## Contexto meteorológico no meio do vídeo", "",
              f"Instante: {ctx['instante_meio_utc']} (interpolação linear no tempo).", "",
              "| Método espacial | Vento 10 m | De onde vem (10 m) | Vento 100 m | De onde vem (100 m) | Temp. 2 m | Relevo do modelo | Local − modelo |",
              "|---|---|---|---|---|---|---|---|"]
        for m, x in ctx["meio_do_video"].items():
            L.append(f"| {m} | {_n(x['vel10_m_s'])} m s⁻¹ | {_n(x['dir_de10_graus'], 0)}° | {_n(x['vel100_m_s'])} m s⁻¹ | "
                     f"{_n(x['dir_de100_graus'], 0)}° | {_n(x['t2m_c'])} °C | {_n(x['relevo_modelo_m'], 0)} m | "
                     f"{_n(x['dif_altitude_m'], 0)} m |")
        dm, inc, cel = ctx["diferenca_entre_metodos"], ctx["variacao_na_incerteza_do_horario"], ctx["amplitude_entre_as_4_celulas"]
        L += ["", f"- Diferença entre os métodos (100 m): {_n(dm['vel100_m_s'], 2)} m s⁻¹ e {_n(dm['dir100_graus'], 1)}°.",
              f"- Variação dentro da incerteza do horário (100 m): {_n(inc['vel100_m_s'], 2)} m s⁻¹ e {_n(inc['dir100_graus'], 1)}°.",
              f"- Amplitude entre as 4 células vizinhas (100 m): {_n(cel['vel100_m_s'], 2)} m s⁻¹ e {_n(cel['dir100_graus'], 1)}°.", "",
              "### Janela de horas (bilinear)", "",
              "| Hora (UTC) | Vento 10 m | De onde vem | Vento 100 m | De onde vem | Temp. 2 m |", "|---|---|---|---|---|---|"]
        for ln in linhas:
            if ln["tipo_instante"] == "hora" and ln["metodo_espacial"] == "bilinear":
                f = lambda c: float(ln[c]) if ln[c] != "" else None
                L.append(f"| {ln['instante_utc']} | {_n(f('vel10_m_s'))} m s⁻¹ | {_n(f('dir_de10_graus'), 0)}° | "
                         f"{_n(f('vel100_m_s'))} m s⁻¹ | {_n(f('dir_de100_graus'), 0)}° | {_n(f('t2m_c'))} °C |")
        L += ["", "Direção meteorológica: de onde o vento vem, 0° = norte, sentido horário. Convenção do ERA5: "
              "u positivo = para leste; v positivo = para norte.", ""]
    L += ["## Limitações", ""]
    lims = (ctx["limitacoes"] if ctx else []) + (p4s[0]["limitacoes"] if p4s else [])
    L += [f"- {x}" for x in dict.fromkeys(lims)] + [
        "- O contexto do `fogos-arena` descreve o vento em escala de grade na hora dos fogos; ele **não** responde "
        "à P4, que é não testável com os dados atuais.", "",
        "## Citação e licença", "",
        f"- {cfg['produto']['citacao']}", f"- {cfg['produto']['atribuicao']}",
        f"- Licença do conjunto: {cfg['produto']['licenca']}.", ""]
    return "\n".join(L)


def gerar_p4(projeto: Projeto, pedido_id: str | None = None) -> tuple[Path, dict]:
    import csv as _csv

    from .config import carregar_config_era5

    cfg = carregar_config_era5(projeto)
    pasta_ped = projeto.era5 / "pedidos"
    ids = sorted((c.stem for c in pasta_ped.glob("*.json")), key=lambda i: (pasta_ped / f"{i}.json").stat().st_mtime) \
        if pasta_ped.exists() else []
    if pedido_id and pedido_id not in ids:
        raise ErroValidacao(f"pedido não encontrado: {pedido_id}")
    pedido_id = pedido_id or (ids[-1] if ids else None)
    pedido = json.loads((pasta_ped / f"{pedido_id}.json").read_text("utf-8")) if pedido_id else None
    c_reg = projeto.raw_era5 / f"{pedido_id}.registro.json"
    reg = json.loads(c_reg.read_text("utf-8")) if pedido_id and c_reg.exists() else None
    pasta_ctx = projeto.era5 / str(pedido_id)
    ctx, linhas = None, []
    if reg and (pasta_ctx / "resumo.json").exists():
        ctx = json.loads((pasta_ctx / "resumo.json").read_text("utf-8"))
        with open(pasta_ctx / "contexto.csv", encoding="utf-8") as f:
            linhas = list(_csv.DictReader(f))
    p4s = [json.loads(c.read_text("utf-8")) for c in sorted((projeto.era5 / "p4").glob("*.json"))] \
        if (projeto.era5 / "p4").exists() else []
    if pedido is None and not p4s:
        raise ErroValidacao("nada a relatar: rode 'plumas era5 pedido' e 'plumas era5 p4'")
    projeto.relatorios.mkdir(parents=True, exist_ok=True)
    caminho = projeto.relatorios / f"p4_{date.today().strftime('%Y%m%d')}.md"
    caminho.write_text(markdown_p4(projeto, cfg, pedido, reg, ctx, linhas, p4s), encoding="utf-8")
    return caminho, {"pedido": pedido_id, "contexto": ctx is not None, "p4": [d["estado"] for d in p4s]}


def cli_relatorio(projeto: Projeto, args) -> int:
    if args.acao == "p4":
        with registrar_execucao(projeto, "relatorio_p4", vars(args)) as reg:
            caminho, r = gerar_p4(projeto, args.pedido)
            reg.adicionar_saida(caminho)
        print(f"relatório P4: {projeto.relativo(caminho)} (pedido {r['pedido']}; contexto "
              f"{'incluído' if r['contexto'] else 'pendente do download'}; P4: {', '.join(r['p4']) or '—'})")
        return 0
    if args.acao == "p3":
        with registrar_execucao(projeto, "relatorio_p3", vars(args)) as reg:
            caminho, r = gerar_p3(projeto, args.execucao)
            reg.adicionar_saida(caminho)
        print(f"relatório P3: {projeto.relativo(caminho)} ({r['execucao']}; cobertura {r['cobertura_temporal']:.0%})")
        return 0
    if args.acao == "p2":
        with registrar_execucao(projeto, "relatorio_p2", vars(args)) as reg:
            caminho, met = gerar_p2(projeto, args.consulta)
            reg.adicionar_saida(caminho)
        print(f"relatório P2: {projeto.relativo(caminho)} (consulta {met['consulta']})")
        for fonte, m in met["por_fonte"].items():
            print(f"  caixas {fonte}: IoU médio {_f(m['iou']['valor'])}")
        return 0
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

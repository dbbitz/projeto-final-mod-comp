"""Subcomando ``plumas detector`` (spec 002; contracts/cli.md)."""

from ..config import Projeto, carregar_config_detector
from ..erros import ErroValidacao
from ..registro import registrar_execucao


def _montar(projeto: Projeto, cfg: dict, args) -> int:
    from .montagem import montar

    fontes = [f.strip() for f in args.fontes.split(",") if f.strip()]
    with registrar_execucao(projeto, "detector_montar", vars(args)) as reg:
        m = montar(projeto, cfg, args.divisao, args.lotes, fontes)
        reg.anotar(f"conjunto {m['id']} ({'reutilizado' if m['reutilizado'] else 'novo'})")
    print(f"conjunto {m['id']}{' (já existia, reutilizado)' if m['reutilizado'] else ''}: "
          f"divisão v{m['divisao']['versao']}, fontes {', '.join(m['fontes'])}")
    for s, c in m["contagens"].items():
        print(f"  {s:<9} {c['quadros']} quadros, {c['caixas']} caixas, {c['negativos']} sem pluma")
    if m["excluidos"]:
        from collections import Counter

        print(f"  excluídos: {dict(Counter(e['motivo'] for e in m['excluidos']))}")
    print("  verificação de vazamento do teste: ok")
    return 0


def _treinar(projeto: Projeto, cfg: dict, args) -> int:
    from .treino import treinar

    conf = cfg["configuracoes"].get(args.configuracao)
    if conf is None:
        raise ErroValidacao(f"configuração desconhecida: {args.configuracao}; "
                            f"existentes: {', '.join(cfg['configuracoes'])}")
    sementes = [args.semente] if args.semente is not None else conf["sementes"]
    for s in sementes:
        with registrar_execucao(projeto, "detector_treinar", {**vars(args), "semente": s}, semente=s) as reg:
            r = treinar(projeto, cfg, args.configuracao, args.conjunto, s, args.partida)
            reg.adicionar_saida(projeto.modelos / r["versao"] / "pesos.pt")
            reg.adicionar_saida(projeto.modelos / r["versao"] / "registro.json")
        m = r.get("metricas_validacao_ultima_epoca", {})
        print(f"{r['versao']}: {r['epocas_concluidas']} épocas em {r['duracao_s'] / 60:.1f} min; validação "
              f"mAP50 = {m.get('metrics/mAP50(B)', float('nan')):.3f}")
    return 0


def _avaliar(projeto: Projeto, cfg: dict, args) -> int:
    from .avaliacao import avaliar

    with registrar_execucao(projeto, "detector_avaliar", vars(args)) as reg:
        met, pasta = avaliar(projeto, cfg, args.versao, args.lote_teste)
        reg.adicionar_saida(pasta / "metricas.json")
        reg.adicionar_saida(pasta / "caixas.csv")
    g = met["geral"]
    print(f"{args.versao}, consulta {met['consulta']} ao teste → {projeto.relativo(pasta)}")
    for k in ("precisao", "revocacao", "f1", "map50", "map50_95"):
        v, ic = g[k]["valor"], g[k].get("ic95")
        txt = "—" if v is None else f"{v:.3f}"
        if ic and None not in ic:
            txt += f" (IC95 {ic[0]:.3f}–{ic[1]:.3f})"
        print(f"  {k:<10} {txt}")
    for tipo, n in sorted(met["negativos"]["por_tipo"].items()):
        print(f"  FP em negativos '{tipo}': {n['taxa_fp']:.2f} dos {n['n']} quadros")
    for aviso in met["avisos"]:
        print(f"  aviso: {aviso}")
    return 0


def _inspecionar(projeto: Projeto, cfg: dict, args) -> int:
    from .figuras import inspecionar

    with registrar_execucao(projeto, "detector_inspecionar", vars(args)) as reg:
        r = inspecionar(projeto, args.versao, args.consulta, args.nota)
        for p in r["arquivos"]:
            reg.adicionar_saida(p)
    print(f"{r['n_figuras']} figuras e {r['n_folhas']} folhas em {projeto.relativo(r['pasta'])}")
    if args.nota:
        print("  observação registrada em observacoes.md")
    return 0


def _prever(projeto: Projeto, cfg: dict, args) -> int:
    from .previsoes import prever

    with registrar_execucao(projeto, "detector_prever", vars(args)) as reg:
        r = prever(projeto, cfg, args.versao)
        for p in r["arquivos"]:
            reg.adicionar_saida(p)
    print(f"previsões de {args.versao}: {r['n_quadros']} quadros ({r['sem_deteccao']} sem detecção acima "
          f"do limiar) em {projeto.relativo(r['pasta'])}")
    return 0


_ACOES = {"montar": _montar, "treinar": _treinar, "avaliar": _avaliar, "inspecionar": _inspecionar,
          "prever": _prever}


def cli_detector(projeto: Projeto, args) -> int:
    cfg = carregar_config_detector(projeto)
    return _ACOES[args.acao](projeto, cfg, args)

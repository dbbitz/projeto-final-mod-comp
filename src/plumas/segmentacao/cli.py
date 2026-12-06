"""Subcomando ``plumas sam`` (spec 003; contracts/cli.md)."""

from ..config import Projeto, carregar_config_segmentacao
from ..erros import ErroUso
from ..registro import registrar_execucao


def _baixar(projeto: Projeto, cfg: dict, args) -> int:
    from .modelo import baixar_checkpoint

    with registrar_execucao(projeto, "sam_baixar", vars(args)) as reg:
        info = baixar_checkpoint(projeto, cfg, args.arquivo)
        reg.adicionar_saida(info["caminho"])
    print(f"checkpoint {projeto.relativo(info['caminho'])}: {info['tamanho'] / 1e6:.0f} MB, "
          f"SHA-256 {info['sha256']} (confere com a configuração)")
    return 0


def _segmentar(projeto: Projeto, cfg: dict, args) -> int:
    from .execucao import caixas_detector, caixas_referencia, segmentar

    if bool(args.detector) == bool(args.referencia):
        raise ErroUso("indique exatamente uma fonte de caixas: --detector <versao> ou --referencia <lote>")
    fonte = caixas_detector(projeto, args.detector) if args.detector else caixas_referencia(projeto, args.referencia)
    with registrar_execucao(projeto, "sam_segmentar", vars(args)) as reg:
        r = segmentar(projeto, cfg, fonte, args.originais)
        reg.adicionar_saida(projeto.masks / r["execucao"] / "propostas.json")
        reg.anotar(f"execução {r['execucao']} ({'reaproveitada' if r['reutilizada'] else 'nova'})")
    if r["reutilizada"]:
        print(f"execução {r['execucao']} já existe (mesmas caixas, configuração e modelo); nada refeito")
    else:
        print(f"execução {r['execucao']}: {r['n_propostas']} propostas, {r['n_lacunas']} lacunas, "
              f"{r['alertas']} com alerta, {r['duracao_s'] / 60:.1f} min")
    print(f"  revise em {projeto.relativo(projeto.masks / r['execucao'] / 'revisao.yaml')}")
    return 0


def _figuras(projeto: Projeto, cfg: dict, args) -> int:
    from .figuras import gerar_figuras

    r = gerar_figuras(projeto, args.execucao, so_pendentes=args.so_pendentes)
    print(f"{r['n_figuras']} figuras e {r['n_folhas']} folhas de contatos em {projeto.relativo(r['pasta'])}")
    return 0


def _revisar(projeto: Projeto, cfg: dict, args) -> int:
    from .execucao import carregar_execucao
    from .revisao import aplicar_revisao, resumo

    with registrar_execucao(projeto, "sam_revisar", vars(args)) as reg:
        r = aplicar_revisao(projeto, args.execucao, args.revisor)
        reg.adicionar_saida(projeto.masks / args.execucao / "revisao.yaml")
    _, prop = carregar_execucao(projeto, args.execucao)
    s = resumo(prop["propostas"], r["revisoes"])
    print(f"{len(r['mudadas'])} propostas com status novo; {s['n']} no total")
    for st, n in s["contagens"].items():
        print(f"  {st:<10} {n:>4} ({(s['proporcoes'][st] or 0) * 100:.0f} %)")
    if s["corrigida_sem_mascara"]:
        print(f"  {s['corrigida_sem_mascara']} marcadas 'corrigida' ainda sem máscara importada (contam como pendentes)")
    return 0


def _exportar(projeto: Projeto, cfg: dict, args) -> int:
    from .revisao import exportar_cvat

    destino, n = exportar_cvat(projeto, args.execucao, args.status)
    print(f"{n} máscaras exportadas para {projeto.relativo(destino)} (Segmentation mask 1.1)")
    return 0


def _importar_correcoes(projeto: Projeto, cfg: dict, args) -> int:
    from .revisao import importar_correcoes

    with registrar_execucao(projeto, "sam_importar_correcoes", vars(args)) as reg:
        r = importar_correcoes(projeto, args.execucao, args.zip, args.revisor)
        reg.adicionar_entrada(args.zip)
    print(f"{len(r['importadas'])} correções importadas")
    for rec in r["recusadas"]:
        print(f"  recusada: {rec}")
    return 0 if not r["recusadas"] else 2


def _importar_referencias(projeto: Projeto, cfg: dict, args) -> int:
    from .referencias import importar_lote, sortear

    if args.sortear:
        with registrar_execucao(projeto, "sam_sortear_referencias", vars(args)) as reg:
            s = sortear(projeto, cfg)
            reg.adicionar_saida(projeto.mascaras_ref / "sorteio.yaml")
        print(f"sorteio gravado: {len(s['ajuste'])} quadros de ajuste, {len(s['avaliacao'])} de avaliação, "
              f"{len(s['dupla'])} da dupla; faça o commit antes de anotar")
        return 0
    if not (args.zip and args.lote and args.funcao and args.anotador):
        raise ErroUso("informe --zip, --lote, --funcao e --anotador (ou use --sortear)")
    with registrar_execucao(projeto, "sam_importar_referencias", vars(args)) as reg:
        dados = importar_lote(projeto, args.zip, args.lote, args.funcao, args.anotador)
        reg.adicionar_entrada(args.zip)
    print(f"lote {args.lote} ({args.funcao}): {len(dados['quadros'])} máscaras de referência importadas")
    return 0


def _atributos(projeto: Projeto, cfg: dict, args) -> int:
    from .atributos import extrair

    with registrar_execucao(projeto, "sam_atributos", vars(args)) as reg:
        r = extrair(projeto, args.execucao)
        for p in r["arquivos"]:
            reg.adicionar_saida(p)
    print(f"{r['n_linhas']} linhas de atributos e {r['n_lacunas']} lacunas em "
          f"{projeto.relativo(r['pasta'])}")
    if r["pendentes"]:
        print(f"  {r['pendentes']} propostas ainda pendentes de revisão (não geram atributos)")
    return 0


def _avaliar(projeto: Projeto, cfg: dict, args) -> int:
    from .avaliacao import avaliar

    with registrar_execucao(projeto, "sam_avaliar", vars(args)) as reg:
        met, caminho = avaliar(projeto, args.referencia, args.detector, ajuste=args.ajuste)
        reg.adicionar_saida(caminho)
    rotulo = "ajuste (sem consulta numerada)" if args.ajuste else f"consulta {met['consulta']} à avaliação"
    print(f"{rotulo} → {projeto.relativo(caminho)}")
    for fonte, m in met["por_fonte"].items():
        ic = m["iou"].get("ic95")
        txt = "—" if m["iou"]["valor"] is None else f"{m['iou']['valor']:.3f}"
        if ic:
            txt += f" (IC95 {ic[0]:.3f}–{ic[1]:.3f})"
        print(f"  caixas {fonte:<10} IoU {txt}, {m['n_quadros']} quadros, {len(m['perdidas'])} perdidas")
    if met["teto_anotadores"]:
        print(f"  teto entre anotadores: IoU {met['teto_anotadores']['iou']['valor']:.3f}")
    return 0


_ACOES = {"baixar": _baixar, "segmentar": _segmentar, "figuras": _figuras, "revisar": _revisar,
          "exportar-cvat": _exportar, "importar-correcoes": _importar_correcoes,
          "importar-referencias": _importar_referencias, "atributos": _atributos, "avaliar": _avaliar}


def cli_sam(projeto: Projeto, args) -> int:
    cfg = carregar_config_segmentacao(projeto)
    return _ACOES[args.acao](projeto, cfg, args)

"""Subcomando ``plumas temporal`` (spec 004; contracts/cli.md)."""

from ..config import Projeto, carregar_config_temporal
from ..registro import registrar_execucao


def _baixar(projeto: Projeto, cfg: dict, args) -> int:
    from ..segmentacao.propagacao import baixar

    with registrar_execucao(projeto, "temporal_baixar", vars(args)) as reg:
        info = baixar(projeto, cfg, args.arquivo)
        reg.adicionar_saida(info["caminho"])
    print(f"checkpoint {projeto.relativo(info['caminho'])}: {info['tamanho'] / 1e6:.0f} MB, "
          f"SHA-256 {info['sha256']} (confere com a configuração)")
    return 0


def _propagar(projeto: Projeto, cfg: dict, args) -> int:
    from ..segmentacao.propagacao import fonte_partida, propagar

    partida = fonte_partida(projeto, args.lote, args.partida, args.caixa)
    with registrar_execucao(projeto, "temporal_propagar", vars(args)) as reg:
        r = propagar(projeto, cfg, partida)
        reg.adicionar_saida(projeto.masks / r["execucao"] / "propostas.json")
        reg.anotar(f"execução {r['execucao']} ({'reaproveitada' if r['reutilizada'] else 'nova'})")
    if r["reutilizada"]:
        print(f"execução {r['execucao']} já existe (mesma partida, configuração, modelo e quadros); nada refeito")
        return 0
    print(f"execução {r['execucao']}: {r['n_propostas']} propostas, {r['n_lacunas']} lacunas, "
          f"{r['duracao_s'] / 60:.1f} min")
    print(f"  revise em data/masks/{r['execucao']}/revisao.yaml (sam figuras / sam revisar / sam atributos)")
    return 0


def _comparar(projeto: Projeto, cfg: dict, args) -> int:
    from .comparacao import comparar

    with registrar_execucao(projeto, "temporal_comparar", vars(args)) as reg:
        r, caminho = comparar(projeto, args.execucao, args.quadro_a_quadro)
        reg.adicionar_saida(caminho)
    for q, m in r["quadros"].items():
        print(f"  {q}: IoU {m['iou']:.3f}, fração fora {m['fracao_fora']:.3f}, "
              f"áreas {m['area_propagada']} / {m['area_quadro_a_quadro']} px²")
    print(f"concordância entre métodos → {projeto.relativo(caminho)}")
    return 0


def _serie(projeto: Projeto, cfg: dict, args) -> int:
    from .serie import montar_serie

    with registrar_execucao(projeto, "temporal_serie", vars(args)) as reg:
        r = montar_serie(projeto, args.execucao, cfg, args.permitir_pendentes)
        for p in r["arquivos"]:
            reg.adicionar_saida(p)
    s = r["resumo"]
    print(f"série de {s['n_quadros']} quadros em {projeto.relativo(r['pasta'])}: cobertura "
          f"{s['cobertura_temporal']:.0%}, {len(s['lacunas'])} lacunas, {s['n_quebras']} quebras, "
          f"{s['n_deslocamentos']} deslocamentos")
    return 0


def _figuras(projeto: Projeto, cfg: dict, args) -> int:
    from .figuras import gerar_figuras

    with registrar_execucao(projeto, "temporal_figuras", vars(args)) as reg:
        arquivos = gerar_figuras(projeto, args.execucao)
        for p in arquivos:
            reg.adicionar_saida(p)
    print(f"{len(arquivos)} figuras em {projeto.relativo(projeto.figuras_p3)}")
    return 0


_ACOES = {"baixar": _baixar, "propagar": _propagar, "comparar": _comparar, "serie": _serie,
          "figuras": _figuras}


def cli_temporal(projeto: Projeto, args) -> int:
    return _ACOES[args.acao](projeto, carregar_config_temporal(projeto), args)

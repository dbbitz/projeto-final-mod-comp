"""Subcomando ``plumas era5`` (spec 005; contracts/cli.md)."""

from ..config import Projeto, carregar_config_era5
from ..registro import registrar_execucao


def _pedido(projeto: Projeto, cfg: dict, args) -> int:
    from .pedido import gravar_pedido, montar_pedido

    with registrar_execucao(projeto, "era5_pedido", vars(args)) as reg:
        ped = montar_pedido(projeto, args.original, cfg)
        caminho, novo = gravar_pedido(projeto, ped)
        reg.adicionar_saida(caminho)
    print(f"pedido {ped['id']} ({'novo' if novo else 'já existia, igual'}) → {projeto.relativo(caminho)}")
    print(f"  área [N, O, S, L] = {ped['area']}; horas {ped['janela']['inicio']} a {ped['janela']['fim']} "
          f"({len(ped['janela']['horas'])}); variáveis {', '.join(ped['variaveis'])}")
    return 0


def _baixar(projeto: Projeto, cfg: dict, args) -> int:
    from .download import baixar
    from .pedido import carregar_pedido

    ped = carregar_pedido(projeto, args.pedido)
    with registrar_execucao(projeto, "era5_baixar", vars(args)) as reg:
        r, novo = baixar(projeto, cfg, ped)
        reg.adicionar_saida(projeto.raiz / r["arquivo"])
    print(f"{'baixado e registrado' if novo else 'já registrado; nada feito'}: {r['arquivo']} "
          f"({r['tamanho'] / 1e3:.0f} kB, SHA-256 {r['sha256'][:12]}…)")
    return 0


def _registrar(projeto: Projeto, cfg: dict, args) -> int:
    from .arquivo import registrar
    from .pedido import carregar_pedido

    ped = carregar_pedido(projeto, args.pedido)
    with registrar_execucao(projeto, "era5_registrar", vars(args)) as reg:
        r, novo = registrar(projeto, cfg, ped, args.arquivo, "manual")
        reg.adicionar_saida(projeto.raiz / r["arquivo"])
    print(f"{'registrado' if novo else 'já registrado; nada feito'}: {r['arquivo']} (SHA-256 {r['sha256'][:12]}…)")
    return 0


def _contexto(projeto: Projeto, cfg: dict, args) -> int:
    from .contexto import extrair_contexto

    with registrar_execucao(projeto, "era5_contexto", vars(args)) as reg:
        r = extrair_contexto(projeto, args.pedido, cfg)
        for p in r["arquivos"]:
            reg.adicionar_saida(p)
    res = r["resumo"]
    print(f"contexto em {projeto.relativo(r['pasta'])} (meio do vídeo: {res['instante_meio_utc']})")
    for m, x in res["meio_do_video"].items():
        def f(v, fmt="{:.1f}"):
            return "—" if v is None else fmt.format(v)
        print(f"  {m:12s} vento 10 m: {f(x['vel10_m_s'])} m s⁻¹ de {f(x['dir_de10_graus'], '{:.0f}')}°; "
              f"100 m: {f(x['vel100_m_s'])} m s⁻¹ de {f(x['dir_de100_graus'], '{:.0f}')}°; "
              f"t2m {f(x['t2m_c'])} °C")
    print("  (escala de grade; não é o vento no local da câmera)")
    return 0


def _p4(projeto: Projeto, cfg: dict, args) -> int:
    from .p4 import avaliar_p4

    with registrar_execucao(projeto, "era5_p4", vars(args)) as reg:
        caminho, d = avaliar_p4(projeto, args.original, cfg, args.execucao, args.pedido)
        reg.adicionar_saida(caminho)
    if d["estado"] == "nao_testavel":
        print(f"P4 não testável para '{args.original}':")
        for m in d["motivos"]:
            print(f"  - {m}")
    else:
        r = d["resumo"]
        print(f"P4 '{args.original}': {r['n_compativel']} compatíveis, {r['n_incompativel']} incompatíveis, "
              f"{r['n_indeterminado']} indeterminados (associação, não causalidade)")
    print(f"→ {projeto.relativo(caminho)}")
    return 0


_ACOES = {"pedido": _pedido, "baixar": _baixar, "registrar": _registrar, "contexto": _contexto, "p4": _p4}


def cli_era5(projeto: Projeto, args) -> int:
    return _ACOES[args.acao](projeto, carregar_config_era5(projeto), args)

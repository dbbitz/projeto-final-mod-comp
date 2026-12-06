"""CLI ``python -m plumas`` (contracts/cli.md).

Cada subcomando é implementado em ``plumas.cli_<nome>`` ou no módulo correspondente e importado sob
demanda, para que um subcomando com problema não impeça os demais.
"""

import argparse
import importlib
import sys

from .config import carregar_projeto
from .erros import ErroPlumas

# subcomando -> (módulo, função). A função recebe (projeto, args) e devolve o código de saída.
_DESPACHO = {
    "catalogar": ("plumas.catalogo", "cli_catalogar"),
    "validar": ("plumas.fichas", "cli_validar"),
    "extrair": ("plumas.quadros", "cli_extrair"),
    "deduplicar": ("plumas.duplicatas", "cli_deduplicar"),
    "negativos-publicos": ("plumas.negativos", "cli_negativos"),
    "dividir": ("plumas.divisao", "cli_dividir"),
    "anotacao": ("plumas.anotacao", "cli_anotacao"),
    "p5": ("plumas.p5", "cli_p5"),
    # etapa 002: "detector" e "relatorio" importam o PyTorch só quando chamados
    "dfire": ("plumas.dfire", "cli_dfire"),
    "detector": ("plumas.detector.cli", "cli_detector"),
    "relatorio": ("plumas.relatorio", "cli_relatorio"),
}


def montar_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="plumas", description="Dados, divisão e detector do projeto de plumas (etapas 001 e 002)."
    )
    p.add_argument("--raiz", help="raiz do repositório (padrão: diretório atual ou $PLUMAS_RAIZ)")
    p.add_argument("--config", help="arquivo de configuração (padrão: configs/dados.yaml)")
    sub = p.add_subparsers(dest="comando", required=True, metavar="<subcomando>")

    s = sub.add_parser("catalogar", help="copia um original para data/raw/ e cria a ficha")
    s.add_argument("origem", help="arquivo de entrada (ex.: media/video-fogos.MP4)")
    s.add_argument("--id", required=True, help="identificador (slug) do original")

    s = sub.add_parser("validar", help="valida fichas, confere hashes e calcula usos permitidos")
    s.add_argument("--id", action="append", dest="ids", help="restringe a um original (repetível)")

    s = sub.add_parser("extrair", help="extrai quadros rastreáveis")
    s.add_argument("--id", action="append", dest="ids")
    s.add_argument("--taxa", type=float, help="quadros por segundo (padrão: config)")

    s = sub.add_parser("deduplicar", help="pHash, pares quase idênticos e folha de contatos")
    s.add_argument("--limiar", type=int, help="distância de Hamming máxima (padrão: config)")
    s.add_argument("--folha-contatos", action="store_true")
    s.add_argument("--confirmar-limiar", metavar="OBSERVACAO",
                   help="registra a conferência visual do limiar (FR-009)")

    s = sub.add_parser("negativos-publicos", help="negativos públicos (FIgLib) para o teste")
    ss = s.add_subparsers(dest="acao", required=True)
    ss.add_parser("baixar")
    r = ss.add_parser("revisar")
    r.add_argument("--id", required=True)
    r.add_argument("--estado", required=True, choices=["revisado_sem_fumaca", "descartado", "pendente"])
    r.add_argument("--tipo", choices=["nuvem", "neblina", "nevoa_seca", "poeira", "reflexo", "ceu_claro"])

    s = sub.add_parser("dividir", help="gera a divisão agrupada e verifica vazamento")
    s.add_argument("--semente", type=int)
    s.add_argument("--finalizar", action="store_true")
    s.add_argument("--justificativa", help="obrigatória a partir da versão 2")
    s.add_argument("--herdar", type=int, metavar="V",
                   help="mantém os subconjuntos da versão final V e sorteia só os grupos novos (spec 002)")

    s = sub.add_parser("anotacao", help="preparar, importar e validar anotações do CVAT")
    ss = s.add_subparsers(dest="acao", required=True)
    a = ss.add_parser("preparar")
    a.add_argument("--divisao", type=int, required=True)
    a.add_argument("--subconjunto", choices=["treino", "validacao", "teste"])
    a = ss.add_parser("importar")
    a.add_argument("xml")
    a.add_argument("--lote", required=True)
    a = ss.add_parser("validar")
    a.add_argument("--lote", required=True)

    s = sub.add_parser("p5", help="aplica o critério de pluma pequena (FR-021)")
    s.add_argument("--lote", required=True)

    s = sub.add_parser("dfire", help="recorte do D-Fire para o treino (spec 002)")
    ss = s.add_subparsers(dest="acao", required=True)
    a = ss.add_parser("baixar", help="baixa o zip oficial (confere o espaço) ou registra um zip local")
    a.add_argument("--destino", help="pasta de download (padrão: data/external/dfire)")
    a.add_argument("--zip", help="zip já baixado (ex.: num disco externo)")
    a = ss.add_parser("recortar", help="sorteia, extrai e converte as 1.000 imagens")
    a.add_argument("--semente", type=int)
    a.add_argument("--zip", help="zip a usar (padrão: o registrado por 'baixar')")

    s = sub.add_parser("detector", help="treino, avaliação, inspeção e previsões (spec 002)")
    ss = s.add_subparsers(dest="acao", required=True)
    a = ss.add_parser("montar", help="monta o conjunto YOLO a partir da divisão e dos lotes")
    a.add_argument("--divisao", type=int, required=True)
    a.add_argument("--lotes", nargs="*", default=[], help="lotes de anotação de treino e validação")
    a.add_argument("--fontes", default="projeto", help="projeto, dfire ou projeto,dfire")
    a = ss.add_parser("treinar")
    a.add_argument("--configuracao", required=True)
    a.add_argument("--conjunto", required=True)
    a.add_argument("--semente", type=int, help="padrão: todas as sementes da configuração")
    a.add_argument("--partida", help="versão de pesos de partida (exigida por dfire_ajuste)")
    a = ss.add_parser("avaliar")
    a.add_argument("--versao", required=True)
    a.add_argument("--lote-teste", required=True)
    a = ss.add_parser("inspecionar")
    a.add_argument("--versao", required=True)
    a.add_argument("--consulta", type=int, help="padrão: a última")
    a.add_argument("--nota", help="acrescenta uma observação datada (FR-015)")
    a = ss.add_parser("prever")
    a.add_argument("--versao", required=True)

    s = sub.add_parser("relatorio", help="relatórios de resultados (spec 002)")
    ss = s.add_subparsers(dest="acao", required=True)
    a = ss.add_parser("p1", help="relatório da P1 a partir das avaliações registradas")
    a.add_argument("--consultas", nargs="*", default=[], metavar="VERSAO:N")
    return p


def main(argv: list[str] | None = None) -> int:
    args = montar_parser().parse_args(argv)
    try:
        projeto = carregar_projeto(args.raiz, args.config)
        modulo, funcao = _DESPACHO[args.comando]
        try:
            fn = getattr(importlib.import_module(modulo), funcao)
        except (ImportError, AttributeError) as exc:
            print(f"erro: subcomando '{args.comando}' ainda não implementado ({exc})", file=sys.stderr)
            return 1
        return int(fn(projeto, args) or 0)
    except ErroPlumas as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return exc.codigo_saida


if __name__ == "__main__":
    sys.exit(main())

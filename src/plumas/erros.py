"""Exceções do pacote, cada uma ligada a um código de saída da CLI (contracts/cli.md)."""

from pathlib import Path


class ErroPlumas(Exception):
    """Base de todos os erros do pacote."""

    codigo_saida = 1


class ErroUso(ErroPlumas):
    """Uso incorreto da CLI ou configuração inválida."""

    codigo_saida = 1


class ErroValidacao(ErroPlumas):
    """Ficha, anotação ou divisão inválida."""

    codigo_saida = 2

    def __init__(self, mensagem: str, problemas: list[str] | None = None):
        super().__init__(mensagem)
        self.problemas = problemas or []

    def __str__(self) -> str:
        base = super().__str__()
        if not self.problemas:
            return base
        return base + "\n" + "\n".join(f"  - {p}" for p in self.problemas)


class IntegridadeViolada(ErroPlumas):
    """O SHA-256 de um original não confere com o registrado (FR-002)."""

    codigo_saida = 3

    def __init__(self, caminho: Path | str, esperado: str | None = None, obtido: str | None = None):
        """``IntegridadeViolada(caminho, esperado, obtido)`` ou ``IntegridadeViolada(mensagem)``."""
        if esperado is None and obtido is None:
            super().__init__(str(caminho))
            self.caminho = None
        else:
            super().__init__(f"integridade violada em {caminho}: esperado {esperado}, obtido {obtido}")
            self.caminho = Path(caminho)
        self.esperado = esperado
        self.obtido = obtido


class ArquivoIlegivel(ErroPlumas):
    """Arquivo que não pôde ser lido ou decodificado."""

    codigo_saida = 4

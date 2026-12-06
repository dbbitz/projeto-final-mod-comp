"""Convenção de valores de metadados (FR-004; data-model, "Convenção para valores desconhecidos").

Um campo pode conter:
- um valor conhecido (qualquer valor que não seja as formas abaixo);
- um valor estimado: ``{"valor": ..., "metodo": "...", "incerteza": "..."}``;
- o literal ``"desconhecido"``.
"""

from typing import Any

DESCONHECIDO = "desconhecido"
_CHAVES_ESTIMADO = {"valor", "metodo", "incerteza"}


def eh_desconhecido(v: Any) -> bool:
    return v == DESCONHECIDO


def eh_estimado(v: Any) -> bool:
    """Verdadeiro se ``v`` é um valor estimado completo (com método e incerteza não vazios)."""
    if not isinstance(v, dict) or set(v) != _CHAVES_ESTIMADO:
        return False
    return all(v[k] not in (None, "") for k in ("metodo", "incerteza")) and v["valor"] is not None


def eh_conhecido(v: Any) -> bool:
    """Verdadeiro para valor conhecido ou estimado (isto é, utilizável), falso para desconhecido."""
    return v is not None and not eh_desconhecido(v)


def valor_de(v: Any) -> Any:
    """Extrai o valor bruto: o próprio valor, o ``valor`` de uma estimativa ou ``None`` se desconhecido."""
    if v is None or eh_desconhecido(v):
        return None
    if eh_estimado(v):
        return v["valor"]
    return v


def incerteza_de(v: Any) -> str | None:
    return v["incerteza"] if eh_estimado(v) else None

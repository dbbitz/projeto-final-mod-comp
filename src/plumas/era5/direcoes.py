"""Velocidade e direções do vento e diferença angular (spec 005, R6).

Convenção do ERA5 (catálogo do CDS; docs/BASE_CONHECIMENTO.md §2.8): ``u`` positivo = vento soprando
para leste, ``v`` positivo = soprando para norte. Logo ``(u, v)`` aponta para onde o vento vai.
Direções em graus [0, 360), a partir do norte, no sentido horário.
"""

import math


def velocidade(u: float, v: float) -> float:
    return math.hypot(u, v)


def _norm(a: float) -> float:
    a = math.degrees(a) % 360.0
    return 0.0 if math.isclose(a, 360.0) else a


def direcao_para(u: float, v: float) -> float:
    """Direção para onde o vento vai: atan2(u, v)."""
    return _norm(math.atan2(u, v))


def direcao_de(u: float, v: float) -> float:
    """Direção meteorológica (de onde o vento vem): atan2(−u, −v)."""
    return _norm(math.atan2(-u, -v))


def calmo(u: float, v: float, limiar: float) -> bool:
    return velocidade(u, v) < limiar


def diferenca_angular(a: float, b: float) -> float:
    """Menor diferença entre duas direções, em [0, 180]."""
    return abs(((a - b + 180.0) % 360.0) - 180.0)

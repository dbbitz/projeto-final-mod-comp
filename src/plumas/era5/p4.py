"""P4: compatibilidade da direção do deslocamento aparente com o vento do ERA5 (spec 005, US3;
FR-013–FR-017; research R7, R8).

Só a componente lateral do deslocamento (Δx, perpendicular à linha de visada) é observável sem
calibração: Δx > 0 (para a direita) → direção azimute + 90°; Δx < 0 → azimute − 90°. Δy, que mistura
subida e profundidade, não entra, e |Δx| nunca vira velocidade (Princípio III). Compatibilidade é
evidência de associação, nunca de causalidade (Princípio IV).

Originais que não cumprem a regra da spec 001 (FR-005) recebem o estado "não testável", com os
motivos; nada é calculado com valores supostos.
"""

import csv
import json
import math
from datetime import timedelta
from pathlib import Path

from .. import schemas
from ..config import Projeto
from ..erros import ErroValidacao
from ..fichas import carregar_ficha, usos_permitidos
from ..valores import valor_de
from .direcoes import calmo, diferenca_angular, direcao_para, velocidade

INTERPRETACAO = ("compatibilidade é evidência de associação possível entre a direção lateral do deslocamento "
                 "aparente e a direção do vento em escala de grade; não prova causalidade (guia §9)")

LIMITACOES = [
    "só a componente lateral do deslocamento (perpendicular à linha de visada) é observável; o componente ao "
    "longo da visada e a subida da fumaça ficam fora",
    "supõe câmera sem rolagem (horizonte horizontal) e pluma perto do plano perpendicular à visada",
    "o vento do ERA5 está em escala de grade (~31 km) e no nível escolhido (10 m ou 100 m), não na altura e no "
    "local exatos da fumaça",
    "intervalos consecutivos não são independentes: a fração de compatíveis não tem intervalo de confiança",
    "deslocamento aparente (px), vento do ERA5 (m s⁻¹) e trajetória de modelo físico são grandezas distintas",
]


def series_do_original(projeto: Projeto, original: str) -> list[str]:
    if not projeto.temporal.exists():
        return []
    saida = []
    for r in sorted(projeto.temporal.glob("*/resumo.json")):
        if json.loads(r.read_text("utf-8")).get("original") == original:
            saida.append(r.parent.name)
    return saida


def elegibilidade(projeto: Projeto, original: str, execucao: str | None = None) -> list[str]:
    """Motivos pelos quais a P4 não é testável (lista vazia = testável)."""
    ficha = carregar_ficha(projeto, original)
    _, bloqueios = usos_permitidos(ficha)
    motivos = [f"P3 bloqueada ({'; '.join(bloqueios.get('P3', []))})" if m == "P3 bloqueada" else m
               for m in bloqueios.get("P4", [])]
    if not motivos and valor_de(ficha.get("camera_estavel")) is not True:
        motivos.append("câmera não estável")
    series = series_do_original(projeto, original)
    if execucao is not None and execucao not in series:
        motivos.append(f"a execução '{execucao}' não tem série temporal deste original")
    elif not series:
        motivos.append("sem série temporal revisada (etapa 004)")
    return motivos


def direcao_lateral(azimute: float, dx: float) -> float:
    return (azimute + (90.0 if dx > 0 else -90.0)) % 360.0


def comparar(intervalos: list[dict], vento, azimute: float, p4: dict) -> tuple[list[dict], dict]:
    """``intervalos``: dicts com ``quadro_a``, ``quadro_b``, ``instante_utc`` e ``dx_px_aparente``;
    ``vento(instante_utc) -> (u, v)`` em m s⁻¹ no nível escolhido."""
    saida = []
    for it in intervalos:
        dx = float(it["dx_px_aparente"])
        r = {**it, "direcao_lateral_graus": None, "direcao_vento_para_graus": None, "velocidade_m_s": None,
             "diferenca_graus": None, "sinal_concordante": None, "resultado": "indeterminado",
             "motivo_indeterminado": None}
        try:
            u, v = vento(it["instante_utc"])
        except ErroValidacao:
            r["motivo_indeterminado"] = "fora da janela do ERA5"
            saida.append(r)
            continue
        if not (math.isfinite(u) and math.isfinite(v)):
            r["motivo_indeterminado"] = "vento ausente no arquivo"
            saida.append(r)
            continue
        r["velocidade_m_s"] = round(velocidade(u, v), 6)
        if abs(dx) < float(p4["dx_minimo_px"]) or dx == 0:
            r["motivo_indeterminado"] = f"|Δx| < {p4['dx_minimo_px']} px"
        elif calmo(u, v, float(p4["calmaria_m_s"])):
            r["motivo_indeterminado"] = f"vento calmo (< {p4['calmaria_m_s']} m s⁻¹)"
        else:
            lat = direcao_lateral(azimute, dx)
            dv = direcao_para(u, v)
            dif = diferenca_angular(lat, dv)
            direita = math.radians(azimute + 90.0)
            comp_lateral = u * math.sin(direita) + v * math.cos(direita)
            r.update(direcao_lateral_graus=round(lat, 4), direcao_vento_para_graus=round(dv, 4),
                     diferenca_graus=round(dif, 4), sinal_concordante=bool((dx > 0) == (comp_lateral > 0)),
                     resultado="compativel" if dif <= float(p4["limiar_graus"]) else "incompativel")
        saida.append(r)
    n = {k: sum(x["resultado"] == k for x in saida) for k in ("compativel", "incompativel", "indeterminado")}
    det = n["compativel"] + n["incompativel"]
    sinais = [x["sinal_concordante"] for x in saida if x["sinal_concordante"] is not None]
    resumo = {"n_compativel": n["compativel"], "n_incompativel": n["incompativel"],
              "n_indeterminado": n["indeterminado"],
              "fracao_compativel": round(n["compativel"] / det, 6) if det else None,
              "fracao_sinal_concordante": round(sum(sinais) / len(sinais), 6) if sinais else None}
    return saida, resumo


def _intervalos_da_serie(projeto: Projeto, execucao: str, inicio_utc) -> list[dict]:
    from .pedido import iso

    pasta = projeto.temporal / execucao
    with open(pasta / "serie.csv", encoding="utf-8") as f:
        inst = {ln["quadro"]: float(ln["instante_s"]) for ln in csv.DictReader(f)}
    with open(pasta / "deslocamentos.csv", encoding="utf-8") as f:
        desl = list(csv.DictReader(f))
    return [{"quadro_a": d["quadro_a"], "quadro_b": d["quadro_b"],
             "instante_utc": iso(inicio_utc + timedelta(seconds=(inst[d["quadro_a"]] + inst[d["quadro_b"]]) / 2)),
             "dx_px_aparente": float(d["dx_px_aparente"])} for d in desl]


def avaliar_p4(projeto: Projeto, original: str, cfg: dict, execucao: str | None = None,
               pedido_id: str | None = None) -> tuple[Path, dict]:
    p4 = cfg["p4"]
    if not p4.get("fixado_em"):
        raise ErroValidacao("os limiares da P4 precisam estar fixados (p4.fixado_em em configs/era5.yaml) antes "
                            "de qualquer comparação (FR-016)")
    motivos = elegibilidade(projeto, original, execucao)
    dados = {"original": original, "estado": "nao_testavel" if motivos else "testavel", "motivos": motivos,
             "limiares": dict(p4), "limitacoes": LIMITACOES, "interpretacao": INTERPRETACAO}
    if not motivos:
        from .arquivo import arquivo_conferido, ler
        from .contexto import bilinear, valores
        from .pedido import _utc, carregar_pedido, pedidos_do_original

        if execucao is None:
            raise ErroValidacao("a P4 é testável para este original: informe --execucao (série da etapa 004)")
        pedido_id = pedido_id or (pedidos_do_original(projeto, original) or [None])[-1]
        if pedido_id is None:
            raise ErroValidacao(f"sem pedido ERA5 para '{original}'; rode 'plumas era5 pedido'")
        pedido = carregar_pedido(projeto, pedido_id)
        caminho, _ = arquivo_conferido(projeto, pedido_id)
        d = ler(caminho)
        nos, pesos = bilinear(d, pedido["ponto"]["lat"], pedido["ponto"]["lon"])
        nivel = p4["nivel_vento"].removesuffix("m")

        def vento(instante):
            x = valores(d, _utc(instante), "linear", nos, pesos)
            return x[f"u{nivel}"], x[f"v{nivel}"]

        azimute = float(valor_de(carregar_ficha(projeto, original)["azimute_graus"]))
        intervalos, resumo = comparar(_intervalos_da_serie(projeto, execucao, _utc(pedido["inicio_utc"])),
                                      vento, azimute, p4)
        dados |= {"pedido": pedido_id, "execucao_temporal": execucao, "azimute_graus": azimute,
                  "metodo_vento": f"bilinear + linear no tempo, nível {p4['nivel_vento']}",
                  "intervalos": intervalos, "resumo": resumo}
    problemas = schemas.erros("p4", dados)
    if problemas:
        raise ErroValidacao("resultado da P4 inválido", problemas)
    caminho = projeto.era5 / "p4" / f"{original}.json"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return caminho, dados

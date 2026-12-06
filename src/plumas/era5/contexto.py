"""Contexto meteorológico no local e no instante do vídeo (spec 005, US2; FR-008–FR-012; research R5).

Dois métodos espaciais lado a lado: célula mais próxima (distância de grande círculo) e bilinear nas
quatro células vizinhas. No tempo: hora mais próxima ou interpolação linear entre as horas vizinhas.
As direções são calculadas depois de interpolar ``u`` e ``v`` (FR-010). Valores ausentes viram lacuna.

O vento do ERA5 está em escala de grade: não é o vento no local da câmera (Princípio VII).
"""

import csv
import json
import math
from datetime import datetime, timedelta

import numpy as np

from .. import schemas
from ..config import Projeto
from ..erros import ErroValidacao
from .arquivo import DadosERA5, arquivo_conferido, ler
from .direcoes import calmo, diferenca_angular, direcao_de, direcao_para, velocidade
from .pedido import _utc, carregar_pedido, iso

G = 9.80665
RAIO_KM = 6371.0
NIVEIS = ("10", "100")

COLUNAS = {
    "instante_utc": "instante em UTC (ISO 8601)",
    "tipo_instante": "hora (hora cheia da janela), video_meio, video_inicio_menos_incerteza ou video_fim_mais_incerteza",
    "metodo_espacial": "mais_proxima (nó de menor distância de grande círculo) ou bilinear (4 nós vizinhos, pesos em lat/lon)",
    "metodo_temporal": "hora_exata, mais_proxima (hora cheia mais próxima) ou linear (entre as horas vizinhas)",
    "celulas": "nós da grade usados (lat/lon, graus), separados por ';'",
    "pesos": "pesos da bilinear, na ordem de 'celulas'",
    "distancia_km": "distância do local ao nó mais próximo (km, grande círculo)",
    "u10_m_s": "componente u do vento a 10 m (m s⁻¹; positivo = para leste)",
    "v10_m_s": "componente v do vento a 10 m (m s⁻¹; positivo = para norte)",
    "u100_m_s": "componente u do vento a 100 m (m s⁻¹; positivo = para leste)",
    "v100_m_s": "componente v do vento a 100 m (m s⁻¹; positivo = para norte)",
    "vel10_m_s": "velocidade do vento a 10 m = √(u² + v²) (m s⁻¹)",
    "vel100_m_s": "velocidade do vento a 100 m = √(u² + v²) (m s⁻¹)",
    "dir_para10_graus": "direção para onde o vento a 10 m vai = atan2(u, v), 0° = norte, sentido horário (graus); vazia em calmaria",
    "dir_de10_graus": "direção meteorológica (de onde vem) a 10 m = atan2(−u, −v) (graus); vazia em calmaria",
    "dir_para100_graus": "direção para onde o vento a 100 m vai = atan2(u, v) (graus); vazia em calmaria",
    "dir_de100_graus": "direção meteorológica (de onde vem) a 100 m = atan2(−u, −v) (graus); vazia em calmaria",
    "t2m_k": "temperatura do ar a 2 m (K)",
    "t2m_c": "temperatura do ar a 2 m (°C) = K − 273,15",
    "relevo_modelo_m": "altitude do relevo do modelo = geopotencial da superfície ÷ 9,80665 (m)",
    "dif_altitude_m": "altitude do local (ficha) − relevo do modelo (m)",
    "lacuna": "motivo, se algum valor faltar no arquivo (nunca preenchido)",
}

CONVENCOES = ("ERA5: u positivo = vento soprando para leste; v positivo = soprando para norte; o vetor (u, v) "
              "aponta para onde o vento vai. Direções em graus a partir do norte, no sentido horário, em [0, 360). "
              "As direções são calculadas depois de interpolar u e v; nunca se interpola a direção.")


def limitacoes(pedido: dict) -> list[str]:
    alt = pedido["ponto"].get("alt_m")
    return [
        "escala de grade: o ERA5 tem resolução de ~31 km (distribuído em 0,25°); representa condições médias da "
        "célula, não o microambiente do local da câmera",
        "nível do vento: 10 m e 100 m acima do relevo do modelo; a fumaça pode estar em outra altura",
        "relevo e edificações representados só em média na célula"
        + (f"; o local está a {alt} m de altitude (ver dif_altitude_m)" if alt is not None else ""),
        f"horário: incerteza de ±{pedido['incerteza_s']:g} s no início do vídeo; o efeito é medido nas pontas "
        "(início − incerteza e fim + incerteza)",
        "o vento do ERA5 é uma grandeza distinta do deslocamento aparente na imagem e de qualquer trajetória de "
        "modelo físico; compatibilidade de direções é associação, não causalidade",
    ]


def distancia_km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * RAIO_KM * math.asin(math.sqrt(a))


def mais_proxima(d: DadosERA5, lat: float, lon: float) -> tuple[list[tuple[int, int]], list[float], float]:
    melhor = min(((distancia_km(lat, lon, float(la), float(lo)), j, k)
                  for j, la in enumerate(d.lats) for k, lo in enumerate(d.lons)))
    return [(melhor[1], melhor[2])], [1.0], melhor[0]


def bilinear(d: DadosERA5, lat: float, lon: float) -> tuple[list[tuple[int, int]], list[float]]:
    j = int(np.searchsorted(d.lats, lat, side="right")) - 1
    k = int(np.searchsorted(d.lons, lon, side="right")) - 1
    if j < 0 or k < 0 or j >= len(d.lats) - 1 and not math.isclose(lat, d.lats[-1]) \
            or k >= len(d.lons) - 1 and not math.isclose(lon, d.lons[-1]):
        raise ErroValidacao(f"o ponto ({lat}, {lon}) está fora da grade do arquivo")
    j, k = min(j, len(d.lats) - 2), min(k, len(d.lons) - 2)
    ty = (lat - d.lats[j]) / (d.lats[j + 1] - d.lats[j])
    tx = (lon - d.lons[k]) / (d.lons[k + 1] - d.lons[k])
    nos = [(j, k), (j, k + 1), (j + 1, k), (j + 1, k + 1)]
    pesos = [(1 - ty) * (1 - tx), (1 - ty) * tx, ty * (1 - tx), ty * tx]
    return nos, [float(w) for w in pesos]


def _espacial(d: DadosERA5, var: str, i: int, nos, pesos) -> float:
    return float(sum(w * d.variaveis[var][i, j, k] for (j, k), w in zip(nos, pesos)))


def pesos_tempo(d: DadosERA5, t: datetime, metodo: str) -> list[tuple[int, float]]:
    idx = d.indice_tempo()
    if t in idx:
        return [(idx[t], 1.0)]
    antes = [x for x in d.tempos if x < t]
    depois = [x for x in d.tempos if x > t]
    if not antes or not depois:
        raise ErroValidacao(f"o instante {iso(t)} está fora das horas do arquivo")
    t0, t1 = antes[-1], depois[0]
    if t1 - t0 != timedelta(hours=1):
        raise ErroValidacao(f"horas vizinhas de {iso(t)} não são consecutivas no arquivo")
    f = (t - t0).total_seconds() / (t1 - t0).total_seconds()
    if metodo == "mais_proxima":
        return [(idx[t0], 1.0)] if f <= 0.5 else [(idx[t1], 1.0)]
    return [(idx[t0], 1.0 - f), (idx[t1], f)]


def valores(d: DadosERA5, t: datetime, metodo_t: str, nos, pesos) -> dict[str, float]:
    pt = pesos_tempo(d, t, metodo_t)
    return {v: sum(w * _espacial(d, v, i, nos, pesos) for i, w in pt) for v in d.variaveis}


def _linha(pedido, d, t, tipo, m_esp, m_t, lat, lon, calmaria) -> dict:
    if m_esp == "mais_proxima":
        nos, pesos, dist = mais_proxima(d, lat, lon)
    else:
        nos, pesos = bilinear(d, lat, lon)
        dist = mais_proxima(d, lat, lon)[2]
    x = valores(d, t, m_t, nos, pesos)
    ln = {"instante_utc": iso(t), "tipo_instante": tipo, "metodo_espacial": m_esp, "metodo_temporal": m_t,
          "celulas": ";".join(f"{d.lats[j]:.2f}/{d.lons[k]:.2f}" for j, k in nos),
          "pesos": ";".join(f"{w:.6f}" for w in pesos), "distancia_km": round(dist, 3)}
    faltando = [v for v in ("u10", "v10", "u100", "v100", "t2m", "z") if v not in x or not math.isfinite(x[v])]
    for n in NIVEIS:
        u, v = x.get(f"u{n}", math.nan), x.get(f"v{n}", math.nan)
        ok = math.isfinite(u) and math.isfinite(v)
        ln[f"u{n}_m_s"], ln[f"v{n}_m_s"] = (round(u, 6), round(v, 6)) if ok else (None, None)
        ln[f"vel{n}_m_s"] = round(velocidade(u, v), 6) if ok else None
        definida = ok and not calmo(u, v, calmaria)
        ln[f"dir_para{n}_graus"] = round(direcao_para(u, v), 4) if definida else None
        ln[f"dir_de{n}_graus"] = round(direcao_de(u, v), 4) if definida else None
    t2m = x.get("t2m", math.nan)
    ln["t2m_k"] = round(t2m, 4) if math.isfinite(t2m) else None
    ln["t2m_c"] = round(t2m - 273.15, 4) if math.isfinite(t2m) else None
    z = x.get("z", math.nan)
    ln["relevo_modelo_m"] = round(z / G, 2) if math.isfinite(z) else None
    alt = pedido["ponto"].get("alt_m")
    ln["dif_altitude_m"] = round(float(alt) - ln["relevo_modelo_m"], 2) \
        if isinstance(alt, (int, float)) and ln["relevo_modelo_m"] is not None else None
    ln["lacuna"] = ("ausentes: " + ", ".join(faltando)) if faltando else None
    return ln


def montar_linhas(d: DadosERA5, pedido: dict, calmaria: float) -> list[dict]:
    lat, lon = pedido["ponto"]["lat"], pedido["ponto"]["lon"]
    ini, fim = _utc(pedido["inicio_utc"]), _utc(pedido["fim_utc"])
    inc = timedelta(seconds=float(pedido["incerteza_s"]))
    linhas = []
    for h in pedido["janela"]["horas"]:
        for m in ("mais_proxima", "bilinear"):
            linhas.append(_linha(pedido, d, _utc(h), "hora", m, "hora_exata", lat, lon, calmaria))
    instantes = (("video_meio", ini + (fim - ini) / 2), ("video_inicio_menos_incerteza", ini - inc),
                 ("video_fim_mais_incerteza", fim + inc))
    for tipo, t in instantes:
        for m in ("mais_proxima", "bilinear"):
            for mt in ("mais_proxima", "linear"):
                linhas.append(_linha(pedido, d, t, tipo, m, mt, lat, lon, calmaria))
    return linhas


def _sel(linhas, tipo, m_esp, m_t):
    return next(ln for ln in linhas if ln["tipo_instante"] == tipo and ln["metodo_espacial"] == m_esp
                and ln["metodo_temporal"] == m_t)


def _dif_dir(a, b):
    return None if a is None or b is None else round(diferenca_angular(a, b), 4)


def _dif(a, b):
    return None if a is None or b is None else round(abs(a - b), 6)


def resumir(d: DadosERA5, pedido: dict, linhas: list[dict], reg: dict, calmaria: float) -> dict:
    campos = ("u10_m_s", "v10_m_s", "vel10_m_s", "dir_de10_graus", "dir_para10_graus", "u100_m_s", "v100_m_s",
              "vel100_m_s", "dir_de100_graus", "dir_para100_graus", "t2m_c", "relevo_modelo_m", "dif_altitude_m")
    meio = {m: {c: _sel(linhas, "video_meio", m, "linear")[c] for c in campos} for m in ("mais_proxima", "bilinear")}
    a, b = meio["mais_proxima"], meio["bilinear"]
    entre_metodos = {f"vel{n}_m_s": _dif(a[f"vel{n}_m_s"], b[f"vel{n}_m_s"]) for n in NIVEIS}
    entre_metodos |= {f"dir{n}_graus": _dif_dir(a[f"dir_para{n}_graus"], b[f"dir_para{n}_graus"]) for n in NIVEIS}
    pontas = [_sel(linhas, t, "bilinear", "linear") for t in
              ("video_inicio_menos_incerteza", "video_meio", "video_fim_mais_incerteza")]
    incerteza = {}
    for n in NIVEIS:
        vs = [p[f"vel{n}_m_s"] for p in pontas if p[f"vel{n}_m_s"] is not None]
        ds = [p[f"dir_para{n}_graus"] for p in pontas if p[f"dir_para{n}_graus"] is not None]
        incerteza[f"vel{n}_m_s"] = round(max(vs) - min(vs), 6) if len(vs) > 1 else None
        incerteza[f"dir{n}_graus"] = round(max(diferenca_angular(x, y) for x in ds for y in ds), 4) if len(ds) > 1 else None
    nos, _ = bilinear(d, pedido["ponto"]["lat"], pedido["ponto"]["lon"])
    i = pesos_tempo(d, _utc(_sel(linhas, "video_meio", "bilinear", "mais_proxima")["instante_utc"]), "mais_proxima")[0][0]
    celulas = {}
    for n in NIVEIS:
        us = [float(d.variaveis[f"u{n}"][i, j, k]) for j, k in nos]
        vs = [float(d.variaveis[f"v{n}"][i, j, k]) for j, k in nos]
        vel = [velocidade(u, v) for u, v in zip(us, vs)]
        dirs = [direcao_para(u, v) for u, v in zip(us, vs) if not calmo(u, v, calmaria)]
        celulas[f"vel{n}_m_s"] = round(max(vel) - min(vel), 6)
        celulas[f"dir{n}_graus"] = round(max(diferenca_angular(x, y) for x in dirs for y in dirs), 4) if len(dirs) > 1 else None
    return {"pedido": pedido["id"], "original": pedido["original"], "arquivo_sha256": reg["sha256"],
            "ponto": pedido["ponto"], "instante_meio_utc": _sel(linhas, "video_meio", "bilinear", "linear")["instante_utc"],
            "meio_do_video": meio, "diferenca_entre_metodos": entre_metodos,
            "variacao_na_incerteza_do_horario": incerteza, "amplitude_entre_as_4_celulas": celulas,
            "calmaria_m_s": calmaria, "convencoes": CONVENCOES, "limitacoes": limitacoes(pedido)}


def _fmt(v):
    return "" if v is None else v


def extrair_contexto(projeto: Projeto, pedido_id: str, cfg: dict) -> dict:
    pedido = carregar_pedido(projeto, pedido_id)
    caminho, reg = arquivo_conferido(projeto, pedido_id)
    d = ler(caminho)
    calmaria = float(cfg["p4"]["calmaria_m_s"])
    linhas = montar_linhas(d, pedido, calmaria)
    resumo = resumir(d, pedido, linhas, reg, calmaria)
    problemas = schemas.erros("contexto_era5", resumo)
    if problemas:
        raise ErroValidacao("resumo do contexto inválido", problemas)
    pasta = projeto.era5 / pedido_id
    pasta.mkdir(parents=True, exist_ok=True)
    with open(pasta / "contexto.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(COLUNAS))
        w.writeheader()
        for ln in linhas:
            w.writerow({k: _fmt(ln[k]) for k in COLUNAS})
    (pasta / "dicionario.json").write_text(json.dumps(
        {"pedido": pedido_id, "produto": pedido["produto"], "convencoes": CONVENCOES,
         "limitacoes": limitacoes(pedido), "colunas": COLUNAS}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (pasta / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"pasta": pasta, "linhas": linhas, "resumo": resumo,
            "arquivos": [pasta / "contexto.csv", pasta / "dicionario.json", pasta / "resumo.json"]}

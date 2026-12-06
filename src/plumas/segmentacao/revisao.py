"""Revisão das propostas de máscara (spec 003, US2; FR-011, FR-013; research R8).

O revisor edita ``data/masks/<execucao>/revisao.yaml`` (status, motivo, nota). ``aplicar_revisao``
valida o arquivo, carimba revisor e data nas propostas que mudaram e guarda o estado anterior no
histórico. O último estado carimbado fica em ``revisao_registrada.json`` (gerido pelo programa), o que
permite saber o que o revisor mudou desde a última aplicação.
"""

import json
from collections import Counter
from pathlib import Path

import yaml

from .. import schemas
from ..config import Projeto
from ..erros import ErroValidacao
from ..registro import agora_utc, iso_utc

STATUS = ("pendente", "aceita", "corrigida", "rejeitada")
MOTIVOS = ("nao_e_pluma", "mascara_inutilizavel", "outro")
CABECALHO = """\
# Revisão das propostas de máscara (spec 003, FR-011). Veja docs/GUIA_ANOTACAO.md (revisão de máscaras).
# Troque 'status' e, se rejeitar, 'motivo'; 'nota' é livre. Depois rode:
#   uv run python -m plumas sam revisar --execucao <id> --revisor <nome>
# status: pendente | aceita | corrigida | rejeitada
# motivo (só rejeitada): nao_e_pluma | mascara_inutilizavel | outro
# 'corrigida' exige a máscara corrigida (sam exportar-cvat → CVAT → sam importar-correcoes).
# revisor, data, correcao e historico são preenchidos pelo programa: não edite.
"""


def _estado_vazio() -> dict:
    return {"status": "pendente", "motivo": None, "nota": None, "revisor": None, "data": None,
            "correcao": None, "historico": []}


def _gravar(pasta: Path, execucao: str, revisoes: dict) -> None:
    dados = {"execucao": execucao, "propostas": revisoes}
    problemas = schemas.erros("revisao", dados)
    if problemas:
        raise ErroValidacao("revisão inválida", problemas)
    texto = CABECALHO + yaml.safe_dump(dados, allow_unicode=True, sort_keys=False, width=110)
    tmp = pasta / ".revisao.yaml.tmp"
    tmp.write_text(texto, encoding="utf-8")
    tmp.replace(pasta / "revisao.yaml")
    (pasta / "revisao_registrada.json").write_text(json.dumps(revisoes, ensure_ascii=False, indent=1) + "\n",
                                                   encoding="utf-8")


def gravar_revisao_inicial(pasta: Path, execucao: str, ids: list[str]) -> None:
    _gravar(pasta, execucao, {i: _estado_vazio() for i in ids})


def carregar_revisao(projeto: Projeto, execucao: str) -> dict[str, dict]:
    """Último estado aplicado (carimbado) de cada proposta."""
    p = projeto.masks / execucao / "revisao_registrada.json"
    if not p.exists():
        raise ErroValidacao(f"execução '{execucao}' sem revisão registrada")
    return json.loads(p.read_text(encoding="utf-8"))


def status_efetivo(r: dict) -> str:
    """``corrigida`` sem máscara importada ainda não vale como revisada."""
    if r["status"] == "corrigida" and not r.get("correcao"):
        return "pendente"
    return r["status"]


def _validar_edicao(editado: dict, conhecidos: set[str]) -> list[str]:
    problemas = []
    props = editado.get("propostas")
    if not isinstance(props, dict):
        return ["'propostas' ausente ou malformado"]
    for pid in sorted(set(props) - conhecidos):
        problemas.append(f"{pid}: proposta desconhecida")
    for pid in sorted(conhecidos - set(props)):
        problemas.append(f"{pid}: proposta removida do arquivo")
    for pid, r in sorted(props.items()):
        if not isinstance(r, dict):
            problemas.append(f"{pid}: entrada malformada")
            continue
        st, mot = r.get("status"), r.get("motivo")
        if st not in STATUS:
            problemas.append(f"{pid}: status '{st}' desconhecido (use {', '.join(STATUS)})")
        elif st == "rejeitada" and mot not in MOTIVOS:
            problemas.append(f"{pid}: rejeitada exige motivo ({', '.join(MOTIVOS)}), recebido '{mot}'")
        elif st != "rejeitada" and mot is not None:
            problemas.append(f"{pid}: motivo só vale para 'rejeitada'")
    return problemas


def aplicar_revisao(projeto: Projeto, execucao: str, revisor: str, agora=None) -> dict:
    pasta = projeto.masks / execucao
    registrada = carregar_revisao(projeto, execucao)
    try:
        editado = yaml.safe_load((pasta / "revisao.yaml").read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ErroValidacao(f"revisao.yaml não é YAML válido: {exc}") from exc
    problemas = _validar_edicao(editado, set(registrada))
    if problemas:
        raise ErroValidacao("revisao.yaml com problemas; nada foi gravado", problemas)
    data = iso_utc(agora or agora_utc())
    mudadas = []
    for pid, antes in registrada.items():
        novo = editado["propostas"][pid]
        chave = (novo.get("status"), novo.get("motivo"), novo.get("nota"))
        if chave == (antes["status"], antes["motivo"], antes["nota"]):
            continue
        historico = antes["historico"] + [{k: antes[k] for k in ("status", "motivo", "nota", "revisor", "data")}]
        registrada[pid] = {**antes, "status": chave[0], "motivo": chave[1], "nota": chave[2],
                           "revisor": revisor, "data": data, "historico": historico}
        mudadas.append(pid)
    _gravar(pasta, execucao, registrada)
    return {"mudadas": mudadas, "revisoes": registrada}


def registrar_correcao(projeto: Projeto, execucao: str, pid: str, arquivo: str, sha: str, revisor: str,
                       agora=None) -> None:
    pasta = projeto.masks / execucao
    registrada = carregar_revisao(projeto, execucao)
    antes = registrada[pid]
    historico = antes["historico"] + [{k: antes[k] for k in ("status", "motivo", "nota", "revisor", "data")}]
    registrada[pid] = {**antes, "status": "corrigida", "motivo": None, "revisor": revisor,
                       "data": iso_utc(agora or agora_utc()), "correcao": {"arquivo": arquivo, "sha256": sha},
                       "historico": historico}
    _gravar(pasta, execucao, registrada)


def resumo(propostas: list[dict], revisoes: dict) -> dict:
    """Contagens e proporções por status (efetivo), original, subconjunto e tipo visual (P2)."""
    def contar(chave):
        grupos: dict[str, Counter] = {}
        for p in propostas:
            grupos.setdefault(str(chave(p)), Counter())[status_efetivo(revisoes[p["id"]])] += 1
        return {g: dict(c) for g, c in sorted(grupos.items())}

    total = Counter(status_efetivo(revisoes[p["id"]]) for p in propostas)
    n = sum(total.values())
    sem_mascara = sum(1 for p in propostas if revisoes[p["id"]]["status"] == "corrigida"
                      and not revisoes[p["id"]].get("correcao"))
    return {"n": n, "contagens": {s: total.get(s, 0) for s in STATUS},
            "proporcoes": {s: (total.get(s, 0) / n if n else None) for s in STATUS},
            "corrigida_sem_mascara": sem_mascara,
            "por_original": contar(lambda p: p["original"]),
            "por_subconjunto": contar(lambda p: p["subconjunto"]),
            "por_tipo_visual": contar(lambda p: p.get("tipo_visual") or "desconhecido")}


# ---------------------------------------------------------------- CVAT (Segmentation mask 1.1)

COR_FUNDO = (0, 0, 0)
CORES_ROTULOS = {"pluma": (250, 50, 83), "incerto": (51, 221, 255)}


def cor_instancia(k: int) -> tuple[int, int, int]:
    """Cor distinta e determinística para a instância k (nunca preta)."""
    return ((37 * (k + 1)) % 200 + 40, (91 * (k + 1)) % 200 + 40, (53 * (k + 1)) % 200 + 40)


def labelmap(rotulos: dict[str, tuple[int, int, int]]) -> str:
    linhas = ["# label:color_rgb:parts:actions", "background:0,0,0::"]
    linhas += [f"{n}:{c[0]},{c[1]},{c[2]}::" for n, c in rotulos.items()]
    return "\n".join(linhas) + "\n"


def ler_labelmap(texto: str) -> dict[str, tuple[int, int, int]]:
    saida = {}
    for linha in texto.splitlines():
        if not linha.strip() or linha.startswith("#"):
            continue
        nome, cor = linha.split(":")[:2]
        saida[nome] = tuple(int(v) for v in cor.split(","))
    return saida


def escrever_zip_mascaras(destino: Path, por_quadro: dict[str, list], rotulos: dict, imagens: dict | None = None) -> None:
    """``por_quadro``: id → lista de (rótulo, máscara bool). Grava o zip no formato do CVAT."""
    import io
    import zipfile

    import numpy as np
    from PIL import Image

    def png(arr) -> bytes:
        b = io.BytesIO()
        Image.fromarray(arr).save(b, format="PNG")
        return b.getvalue()

    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("labelmap.txt", labelmap(rotulos))
        z.writestr("ImageSets/Segmentation/default.txt", "".join(f"{q}\n" for q in sorted(por_quadro)))
        for qid, itens in sorted(por_quadro.items()):
            h, w = itens[0][1].shape
            classe = np.zeros((h, w, 3), np.uint8)
            objeto = np.zeros((h, w, 3), np.uint8)
            for k, (rot, m) in enumerate(itens):
                classe[m] = rotulos[rot]
                objeto[m] = cor_instancia(k)
            z.writestr(f"SegmentationClass/{qid}.png", png(classe))
            z.writestr(f"SegmentationObject/{qid}.png", png(objeto))
            if imagens and qid in imagens:
                z.write(imagens[qid], f"imagens/{qid}{Path(imagens[qid]).suffix}")


def ler_zip_mascaras(caminho: Path) -> tuple[dict[str, tuple], dict[str, dict]]:
    """Devolve (labelmap, por quadro: {"classe": rótulo por pixel (H, W) de str|None via índices,
    "instancias": lista de (rótulo, máscara)})."""
    import io
    import zipfile

    import numpy as np
    from PIL import Image

    try:
        z = zipfile.ZipFile(caminho)
    except (OSError, zipfile.BadZipFile) as exc:
        raise ErroValidacao(f"zip inválido: {caminho} ({exc})") from exc
    with z:
        nomes = z.namelist()
        lm_nome = next((n for n in nomes if n.endswith("labelmap.txt")), None)
        if lm_nome is None:
            raise ErroValidacao("zip sem labelmap.txt: exporte no formato 'Segmentation mask 1.1' do CVAT")
        lm = ler_labelmap(z.read(lm_nome).decode("utf-8"))
        saida = {}
        for n in nomes:
            if "/SegmentationClass/" not in f"/{n}" or not n.endswith(".png"):
                continue
            qid = Path(n).stem
            with Image.open(io.BytesIO(z.read(n))) as im:
                classe = np.asarray(im.convert("RGB"))
            rotulos = {r: np.all(classe == np.array(c, np.uint8), axis=-1) for r, c in lm.items() if r != "background"}
            obj_nome = n.replace("SegmentationClass", "SegmentationObject")
            instancias = []
            if obj_nome in nomes:
                with Image.open(io.BytesIO(z.read(obj_nome))) as im:
                    obj = np.asarray(im.convert("RGB"))
                cores = np.unique(obj.reshape(-1, 3), axis=0)
                for cor in cores:
                    if not cor.any():
                        continue
                    m = np.all(obj == cor, axis=-1)
                    for r, mr in rotulos.items():
                        if (m & mr).any():
                            instancias.append((r, m & mr))
            else:
                instancias = [(r, mr) for r, mr in rotulos.items() if mr.any()]
            saida[qid] = {"rotulos": rotulos, "instancias": instancias, "forma": classe.shape[:2]}
    return lm, saida


def exportar_cvat(projeto: Projeto, execucao: str, status: str = "corrigida") -> tuple[Path, int]:
    from ..detector.comum import indice_imagens
    from .execucao import carregar_execucao, mascara_proposta

    _, prop = carregar_execucao(projeto, execucao)
    rev = carregar_revisao(projeto, execucao)
    escolhidas = [p for p in prop["propostas"] if status == "todas" or rev[p["id"]]["status"] == status]
    if not escolhidas:
        raise ErroValidacao(f"nenhuma proposta com status '{status}' em {execucao}")
    por_quadro: dict[str, list] = {}
    for p in escolhidas:
        por_quadro.setdefault(p["quadro"], []).append(("pluma", mascara_proposta(projeto, execucao, p)))
    imagens = {q: im.caminho for q, im in indice_imagens(projeto).items() if q in por_quadro}
    destino = projeto.sam_derivados / execucao / "cvat" / f"{execucao}-{status}.zip"
    escrever_zip_mascaras(destino, por_quadro, {"pluma": CORES_ROTULOS["pluma"]}, imagens)
    return destino, len(escolhidas)


def _iou(a, b) -> float:
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 0.0


def importar_correcoes(projeto: Projeto, execucao: str, zip_path: Path | str, revisor: str) -> dict:
    """Casa cada máscara do zip com a proposta do mesmo quadro de maior sobreposição (R8)."""
    from .execucao import carregar_execucao, gravar_mascara, mascara_proposta

    _, prop = carregar_execucao(projeto, execucao)
    _, quadros = ler_zip_mascaras(Path(zip_path))
    por_quadro: dict[str, list[dict]] = {}
    for p in prop["propostas"]:
        por_quadro.setdefault(p["quadro"], []).append(p)
    recusadas, casamentos = [], {}
    for qid, d in sorted(quadros.items()):
        insts = [m for r, m in d["instancias"] if r == "pluma" and m.any()]
        if not insts:
            continue
        if qid not in por_quadro:
            recusadas.append(f"{qid}: quadro sem proposta nesta execução")
            continue
        props = por_quadro[qid]
        mascaras = {p["id"]: mascara_proposta(projeto, execucao, p) for p in props}
        if any(m.shape != insts[0].shape for m in mascaras.values()):
            recusadas.append(f"{qid}: tamanho da máscara difere do quadro")
            continue
        for k, inst in enumerate(insts):
            ious = sorted(((_iou(inst, m), pid) for pid, m in mascaras.items()), reverse=True)
            if not ious or ious[0][0] == 0:
                recusadas.append(f"{qid} instância {k}: não sobrepõe nenhuma proposta")
            elif len(ious) > 1 and ious[1][0] == ious[0][0]:
                recusadas.append(f"{qid} instância {k}: casamento ambíguo ({ious[0][1]} e {ious[1][1]})")
            elif ious[0][1] in casamentos:
                recusadas.append(f"{qid} instância {k}: {ious[0][1]} já recebeu outra correção")
                casamentos[ious[0][1]] = None
            else:
                casamentos[ious[0][1]] = inst
    importadas = []
    for pid, m in sorted(casamentos.items()):
        if m is None:
            continue
        arq = f"correcoes/{pid}.png"
        sha = gravar_mascara(m, projeto.masks / execucao / arq)
        registrar_correcao(projeto, execucao, pid, arq, sha, revisor)
        importadas.append(pid)
    return {"importadas": importadas, "recusadas": recusadas}

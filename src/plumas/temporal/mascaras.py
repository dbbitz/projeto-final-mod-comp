"""Máscaras utilizáveis de uma execução: propostas aceitas ou corrigidas (spec 003, FR-013)."""

import numpy as np

from ..config import Projeto
from ..erros import IntegridadeViolada
from ..integridade import sha256_arquivo
from ..segmentacao.execucao import carregar_execucao, ler_mascara, mascara_proposta
from ..segmentacao.revisao import carregar_revisao, status_efetivo


def mascaras_utilizaveis(projeto: Projeto, execucao: str) -> tuple[dict[str, np.ndarray], dict[str, str]]:
    """(quadro → máscara, união das propostas utilizáveis; quadro → status de quem não tem máscara)."""
    _, prop = carregar_execucao(projeto, execucao)
    rev = carregar_revisao(projeto, execucao)
    mascaras: dict[str, np.ndarray] = {}
    status: dict[str, list[str]] = {}
    for p in prop["propostas"]:
        st = status_efetivo(rev[p["id"]])
        status.setdefault(p["quadro"], []).append(st)
        if st == "corrigida":
            c = rev[p["id"]]["correcao"]
            caminho = projeto.masks / execucao / c["arquivo"]
            if sha256_arquivo(caminho) != c["sha256"]:
                raise IntegridadeViolada(caminho, c["sha256"], sha256_arquivo(caminho))
            m = ler_mascara(caminho)
        elif st == "aceita":
            m = mascara_proposta(projeto, execucao, p)
        else:
            continue
        if m.any():
            mascaras[p["quadro"]] = mascaras[p["quadro"]] | m if p["quadro"] in mascaras else m
    sem = {}
    for q, sts in status.items():
        if q not in mascaras:
            sem[q] = "pendente" if "pendente" in sts else ("rejeitada" if "rejeitada" in sts else "mascara_vazia")
    for lc in prop["lacunas"]:
        sem.setdefault(lc["quadro"], lc["motivo"])
    return mascaras, sem


def iou(a: np.ndarray, b: np.ndarray) -> float:
    uniao = int((a | b).sum())
    return float((a & b).sum()) / uniao if uniao else 0.0

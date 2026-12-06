"""Revisão das propostas (T017; FR-011)."""

import datetime as dt

import pytest
import yaml

from plumas.config import carregar_projeto
from plumas.erros import ErroValidacao
from plumas.segmentacao.execucao import carregar_execucao
from plumas.segmentacao.revisao import aplicar_revisao, carregar_revisao, resumo
from tests.conftest import execucao_sintetica


def _editar(raiz, ex, alteracoes):
    p = raiz / "data/masks" / ex / "revisao.yaml"
    d = yaml.safe_load(p.read_text())
    for pid, campos in alteracoes.items():
        d["propostas"][pid].update(campos)
    p.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False))


@pytest.fixture
def ex(projeto_tmp):
    return execucao_sintetica(projeto_tmp)


def test_status_invalido_ou_rejeitada_sem_motivo_nao_grava(projeto_tmp, ex):
    proj = carregar_projeto(projeto_tmp)
    ids = sorted(carregar_revisao(proj, ex))
    antes = (projeto_tmp / "data/masks" / ex / "revisao_registrada.json").read_text()
    _editar(projeto_tmp, ex, {ids[0]: {"status": "boa"}, ids[1]: {"status": "rejeitada"}})
    with pytest.raises(ErroValidacao) as e:
        aplicar_revisao(proj, ex, "integrante-a")
    assert "boa" in str(e.value) and "exige motivo" in str(e.value)
    assert (projeto_tmp / "data/masks" / ex / "revisao_registrada.json").read_text() == antes


def test_carimbo_historico_e_resumo(projeto_tmp, ex):
    proj = carregar_projeto(projeto_tmp)
    ids = sorted(carregar_revisao(proj, ex))
    t1 = dt.datetime(2026, 12, 10, 12, tzinfo=dt.timezone.utc)
    _editar(projeto_tmp, ex, {ids[0]: {"status": "aceita"},
                              ids[1]: {"status": "rejeitada", "motivo": "nao_e_pluma"},
                              ids[2]: {"status": "corrigida"}})
    r = aplicar_revisao(proj, ex, "integrante-a", agora=t1)
    assert sorted(r["mudadas"]) == ids[:3]
    rev = carregar_revisao(proj, ex)
    assert rev[ids[0]]["revisor"] == "integrante-a" and rev[ids[0]]["data"].startswith("2026-12-10T12")
    assert rev[ids[0]]["historico"][-1]["status"] == "pendente"
    # sem mudança: não carimba de novo
    r2 = aplicar_revisao(proj, ex, "integrante-b", agora=t1 + dt.timedelta(days=1))
    assert r2["mudadas"] == [] and carregar_revisao(proj, ex)[ids[0]]["revisor"] == "integrante-a"
    # mudar de novo guarda o anterior
    _editar(projeto_tmp, ex, {ids[0]: {"status": "rejeitada", "motivo": "outro", "nota": "reflexo"}})
    aplicar_revisao(proj, ex, "integrante-b")
    h = carregar_revisao(proj, ex)[ids[0]]["historico"]
    assert [x["status"] for x in h] == ["pendente", "aceita"] and h[-1]["revisor"] == "integrante-a"

    _, prop = carregar_execucao(proj, ex)
    s = resumo(prop["propostas"], carregar_revisao(proj, ex))
    assert s["contagens"]["rejeitada"] == 2 and s["contagens"]["aceita"] == 0
    assert s["corrigida_sem_mascara"] == 1 and s["contagens"]["corrigida"] == 0   # conta como pendente
    assert s["contagens"]["pendente"] == s["n"] - 2
    assert set(s["por_subconjunto"]) <= {"treino", "validacao", "teste"} and "desconhecido" in s["por_tipo_visual"]


def test_proposta_removida_do_arquivo_e_recusada(projeto_tmp, ex):
    proj = carregar_projeto(projeto_tmp)
    p = projeto_tmp / "data/masks" / ex / "revisao.yaml"
    d = yaml.safe_load(p.read_text())
    d["propostas"].pop(sorted(d["propostas"])[0])
    p.write_text(yaml.safe_dump(d))
    with pytest.raises(ErroValidacao, match="nada foi gravado"):
        aplicar_revisao(proj, ex, "x")

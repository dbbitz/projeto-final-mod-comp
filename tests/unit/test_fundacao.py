"""Testes das bases: integridade, registro de execução e convenção de valores (T011)."""

import json

import pytest

from plumas.config import Projeto, carregar_config
from plumas.erros import ErroUso, IntegridadeViolada
from plumas.integridade import conferir, sha256_arquivo
from plumas.registro import registrar_execucao
from plumas.valores import DESCONHECIDO, eh_conhecido, eh_estimado, valor_de


def test_sha256_conhecido(tmp_path):
    f = tmp_path / "a.txt"
    f.write_bytes(b"abc")
    assert sha256_arquivo(f) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_integridade_violada_ao_alterar_um_byte(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(b"\x00" * 100)
    h = sha256_arquivo(f)
    conferir(f, h)
    f.write_bytes(b"\x00" * 99 + b"\x01")
    with pytest.raises(IntegridadeViolada) as e:
        conferir(f, h)
    assert e.value.caminho == f


def test_registro_grava_status_erro(tmp_path):
    proj = Projeto(raiz=tmp_path, config={"x": 1})
    with pytest.raises(RuntimeError):
        with registrar_execucao(proj, "teste", {"a": 1}, semente=7):
            raise RuntimeError("falhou")
    arquivos = list((tmp_path / "experiments" / "runs").glob("*_teste.json"))
    assert len(arquivos) == 1
    dados = json.loads(arquivos[0].read_text(encoding="utf-8"))
    assert dados["status"] == "erro"
    assert dados["semente"] == 7
    assert "falhou" in dados["erro"]
    assert dados["versoes"]["python"]


def test_registro_ok_com_entradas_e_saidas(tmp_path):
    proj = Projeto(raiz=tmp_path, config={})
    entrada = tmp_path / "e.txt"
    entrada.write_text("e")
    with registrar_execucao(proj, "teste") as reg:
        reg.adicionar_entrada(entrada)
    dados = json.loads(reg.caminho.read_text(encoding="utf-8"))
    assert dados["status"] == "ok"
    assert dados["entradas"] == [{"caminho": "e.txt", "sha256": sha256_arquivo(entrada)}]


def test_valores():
    assert not eh_conhecido(DESCONHECIDO)
    assert eh_conhecido(3)
    est = {"valor": "2023-02-12T01:07:00Z", "metodo": "relato", "incerteza": "±60 s"}
    assert eh_estimado(est) and eh_conhecido(est)
    assert valor_de(est) == "2023-02-12T01:07:00Z"
    assert not eh_estimado({"valor": 1, "metodo": "x"})
    assert not eh_estimado({"valor": 1, "metodo": "x", "incerteza": ""})
    assert valor_de(DESCONHECIDO) is None


def test_config_incompleta(tmp_path):
    c = tmp_path / "c.yaml"
    c.write_text("extracao: {taxa_quadros: 2}\n")
    with pytest.raises(ErroUso):
        carregar_config(c)


def test_config_do_repositorio_valida():
    cfg = carregar_config("configs/dados.yaml")
    assert cfg["quase_duplicatas"]["limiar_hamming"] == 6

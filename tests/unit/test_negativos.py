"""Negativos públicos: nome, regras de seleção e download verificado (T031; research R8)."""

import pytest
import yaml
from PIL import Image

from plumas.config import carregar_projeto
from plumas.erros import ErroValidacao
from plumas.negativos import baixar, carregar_lista, interpretar_nome, revisar, validar_selecao

CFG = {"deslocamento_max_s": -600, "espacamento_min_s": 300, "por_sequencia": 5}


def item(seq, nome, **kw):
    epoch, desloc = nome.split("_")
    return {"id": f"figlib-{seq}_{epoch}", "sequencia": seq,
            "url": f"https://exemplo.invalido/{seq}/{nome}", "deslocamento_s": int(desloc.split(".")[0]),
            "revisao": "pendente", "proprio": False, **kw}


def test_interpretar_nome():
    assert interpretar_nome("1720453551_-02400.jpg") == (1720453551, -2400)
    assert interpretar_nome("x/1720455951_+00000.jpg") == (1720455951, 0)
    with pytest.raises(ErroValidacao):
        interpretar_nome("foto.jpg")


def test_selecao_recusa_perto_da_pluma_e_espacamento():
    dados = {"itens": [item("s1", "1000_-02400.jpg"), item("s1", "1100_-02300.jpg"),
                       item("s2", "5000_-00300.jpg")]}
    problemas = " ".join(validar_selecao(dados, CFG))
    assert "100 s de distância" in problemas
    assert "-300 s > -600 s" in problemas


def test_selecao_valida():
    dados = {"itens": [item("s1", "1000_-02400.jpg"), item("s1", "1400_-02000.jpg")]}
    assert validar_selecao(dados, CFG) == []


def test_selecao_limita_por_sequencia():
    dados = {"itens": [item("s1", f"{1000 + 400 * k}_-0{3000 - 400 * k}.jpg") for k in range(6)]}
    assert any("máximo 5" in p for p in validar_selecao(dados, CFG))


def test_download_local_confere_hash_e_revisao(projeto_tmp, tmp_path):
    origem = tmp_path / "remoto" / "s1" / "1000_-02400.jpg"
    origem.parent.mkdir(parents=True)
    Image.new("RGB", (64, 48), (120, 160, 200)).save(origem)
    it = item("s1", "1000_-02400.jpg")
    it["url"] = origem.as_uri()
    lista = projeto_tmp / "data/metadata/negativos_publicos.yaml"
    lista.write_text(yaml.safe_dump({"itens": [it]}), encoding="utf-8")
    proj = carregar_projeto(projeto_tmp)
    assert baixar(proj) == []
    salvo = carregar_lista(proj)["itens"][0]
    assert len(salvo["sha256"]) == 64 and salvo["phash"]
    assert (projeto_tmp / "data/external/figlib/s1/1000_-02400.jpg").exists()
    # hash registrado divergente → falha
    salvo["sha256"] = "0" * 64
    lista.write_text(yaml.safe_dump({"itens": [salvo]}), encoding="utf-8")
    assert "diverge" in baixar(proj)[0]
    # revisão exige tipo
    salvo["sha256"] = None
    lista.write_text(yaml.safe_dump({"itens": [salvo]}), encoding="utf-8")
    baixar(proj)
    with pytest.raises(ErroValidacao):
        revisar(proj, salvo["id"], "revisado_sem_fumaca", None)
    assert revisar(proj, salvo["id"], "revisado_sem_fumaca", "nuvem")["tipo_negativo"] == "nuvem"


def test_imagem_corrompida_nao_perde_hashes_dos_outros(projeto_tmp, tmp_path):
    remoto = tmp_path / "remoto"
    remoto.mkdir()
    Image.new("RGB", (64, 48), (10, 20, 30)).save(remoto / "1000_-02400.jpg")
    (remoto / "1400_-02000.jpg").write_bytes(b"isto nao e um jpeg")
    itens = []
    for nome in ("1000_-02400.jpg", "1400_-02000.jpg"):
        it = item("s1", nome)
        it["url"] = (remoto / nome).as_uri()
        itens.append(it)
    (projeto_tmp / "data/metadata/negativos_publicos.yaml").write_text(
        yaml.safe_dump({"itens": itens}), encoding="utf-8")
    proj = carregar_projeto(projeto_tmp)
    falhas = baixar(proj)
    assert len(falhas) == 1 and "figlib-s1_1400" in falhas[0]
    salvos = carregar_lista(proj)["itens"]
    assert salvos[0]["sha256"] and not salvos[1].get("sha256")

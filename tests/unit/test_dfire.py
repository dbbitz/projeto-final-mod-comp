"""Recorte do D-Fire (T029; FR-016, FR-025, FR-026; research R8). Zip sintético."""

import io
import zipfile

import imagehash
import numpy as np
import pytest
import yaml
from PIL import Image

from plumas.config import carregar_projeto
from plumas.dfire import baixar, caminho_imagem_dfire, caminho_rotulo_dfire, cotas, recortar
from plumas.erros import ErroUso, ErroValidacao
from plumas.integridade import sha256_arquivo

SMOKE, FIRE = "0 0.5 0.5 0.2 0.2", "1 0.3 0.3 0.1 0.1"


def _jpeg(semente: int) -> bytes:
    rng = np.random.default_rng(semente)
    blocos = rng.integers(0, 255, (8, 8, 3), dtype=np.uint8)
    im = Image.fromarray(blocos).resize((96, 96), Image.NEAREST)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=95)
    return b.getvalue()


def _phash(dados: bytes) -> str:
    return str(imagehash.phash(Image.open(io.BytesIO(dados)).convert("RGB"), hash_size=8))


def zip_sintetico(caminho, n=(4, 2, 2, 3), publicdataset=2):
    """``n`` = (só fumaça, fogo e fumaça, só fogo, nada)."""
    rotulos = {"so_fumaca": SMOKE + "\n", "fogo_e_fumaca": SMOKE + "\n" + FIRE + "\n", "so_fogo": FIRE + "\n", "nada": ""}
    imagens, s = {}, 0
    with zipfile.ZipFile(caminho, "w") as z:
        for (cat, rot), k in zip(rotulos.items(), n):
            for i in range(k):
                nome = f"{cat}_{i:02d}"
                s += 1
                imagens[nome] = _jpeg(s)
                z.writestr(f"D-Fire/train/images/{nome}.jpg", imagens[nome])
                z.writestr(f"D-Fire/train/labels/{nome}.txt", rot)
        for i in range(publicdataset):
            s += 1
            z.writestr(f"D-Fire/train/images/PublicDataset_{i}.jpg", _jpeg(s))
            z.writestr(f"D-Fire/train/labels/PublicDataset_{i}.txt", SMOKE + "\n")
    return imagens


def _projeto(raiz, **dfire):
    cfg = {"n_total": 6, "n_fumaca": 4, "n_negativos": 2, "caixas_readme": None, **dfire}
    return carregar_projeto(raiz, sobrescritas={"dfire": cfg})


def test_sorteio_conversao_e_publicdataset(projeto_tmp):
    zip_sintetico(projeto_tmp / "dfire.zip")
    proj = _projeto(projeto_tmp)
    dados = recortar(proj, zip_path=projeto_tmp / "dfire.zip", teste={})
    itens = dados["itens"]
    assert len(itens) == 6
    assert not any("PublicDataset" in i["arquivo"] for i in itens)
    cats = [i["categoria"] for i in itens]
    assert sum(c in ("so_fumaca", "fogo_e_fumaca") for c in cats) == 4
    assert sum(c in ("so_fogo", "nada") for c in cats) == 2
    for i in itens:
        rot = caminho_rotulo_dfire(proj, i).read_text()
        linhas = rot.splitlines()
        assert len(linhas) == i["n_caixas_pluma"] and all(l.startswith("0 ") for l in linhas)
        assert FIRE.split(" ", 1)[1] not in rot  # caixas de fogo descartadas
        assert sha256_arquivo(caminho_imagem_dfire(proj, i)) == i["sha256"]
    c = dados["contagens"]
    assert c["caixas_pluma"] == sum(i["n_caixas_pluma"] for i in itens)
    assert c["caixas_fogo_descartadas"] == sum(i["n_caixas_fogo_descartadas"] for i in itens)


def test_mesma_semente_mesma_lista(projeto_tmp, tmp_path):
    zip_sintetico(projeto_tmp / "dfire.zip")
    a = recortar(_projeto(projeto_tmp), zip_path=projeto_tmp / "dfire.zip", teste={})["itens"]
    outro = tmp_path / "outro"
    (outro / "configs").mkdir(parents=True)
    (outro / "configs/dados.yaml").write_text((projeto_tmp / "configs/dados.yaml").read_text())
    b = recortar(_projeto(outro), zip_path=projeto_tmp / "dfire.zip", teste={})["itens"]
    assert [i["id"] for i in a] == [i["id"] for i in b]


def test_quase_duplicata_do_teste_e_substituida(projeto_tmp, tmp_path):
    imagens = zip_sintetico(projeto_tmp / "dfire.zip", n=(5, 0, 2, 3))
    # sem teste, uma imagem "só fumaça" é sorteada; com o teste igual a ela, sai e entra a quinta
    sem_teste = recortar(_projeto(projeto_tmp), zip_path=projeto_tmp / "dfire.zip", teste={})
    alvo = next(i["id"] for i in sem_teste["itens"] if i["categoria"] == "so_fumaca")
    outro = tmp_path / "outro"
    (outro / "configs").mkdir(parents=True)
    (outro / "configs/dados.yaml").write_text((projeto_tmp / "configs/dados.yaml").read_text())
    teste = {"t0": _phash(imagens[alvo.removeprefix("dfire-")])}
    dados = recortar(_projeto(outro), zip_path=projeto_tmp / "dfire.zip", teste=teste)
    ids = {i["id"] for i in dados["itens"]}
    assert alvo not in ids and len(dados["itens"]) == 6
    rem = [r for r in dados["removidos"] if r["motivo"] == "quase_duplicata_do_teste"]
    assert rem and rem[0]["id"] == alvo and rem[0]["teste"] == "t0" and rem[0]["substituto"] in ids


def test_reextrai_com_lista_existente(projeto_tmp):
    zip_sintetico(projeto_tmp / "dfire.zip")
    proj = _projeto(projeto_tmp)
    a = recortar(proj, zip_path=projeto_tmp / "dfire.zip", teste={})
    import shutil
    shutil.rmtree(proj.dfire / "recorte")
    b = recortar(proj, zip_path=projeto_tmp / "dfire.zip", teste={})
    assert a["itens"] == b["itens"]
    assert all(sha256_arquivo(caminho_imagem_dfire(proj, i)) == i["sha256"] for i in b["itens"])


def test_mapeamento_de_classes_conferido_pelo_readme(projeto_tmp):
    zip_sintetico(projeto_tmp / "dfire.zip")
    proj = _projeto(projeto_tmp, caixas_readme={"smoke": 1000, "fire": 2000})
    with pytest.raises(ErroValidacao, match="mapeamento de classes"):
        recortar(proj, zip_path=projeto_tmp / "dfire.zip", teste={})


def test_cotas_proporcionais():
    assert cotas({"so_fumaca": 5867, "fogo_e_fumaca": 4658}, 600, ("so_fumaca", "fogo_e_fumaca")) == \
        {"so_fumaca": 334, "fogo_e_fumaca": 266}
    with pytest.raises(ErroValidacao):
        cotas({"nada": 1}, 5, ("nada", "so_fogo"))


class _Resposta(io.BytesIO):
    def __init__(self, tamanho):
        super().__init__(b"")
        self.headers = {"Content-Length": str(tamanho)}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_espaco_insuficiente_para_antes_de_baixar(projeto_tmp):
    proj = _projeto(projeto_tmp)
    with pytest.raises(ErroUso, match="espaço insuficiente"):
        baixar(proj, url="https://exemplo.invalido/D-Fire.zip", abrir=lambda req, timeout: _Resposta(10**15))
    assert not list(proj.dfire.glob("*.parcial"))


def test_zip_local_registrado(projeto_tmp):
    zip_sintetico(projeto_tmp / "dfire.zip")
    info = baixar(_projeto(projeto_tmp), zip_local=projeto_tmp / "dfire.zip")
    assert info["sha256"] == sha256_arquivo(projeto_tmp / "dfire.zip") and info["membros"] > 0

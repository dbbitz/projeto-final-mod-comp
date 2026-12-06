"""Divisão: recusa de vazamento, estados e imutabilidade (T030; US3, cenários 1–3; FR-014, FR-015)."""

import yaml
from PIL import Image

from plumas.__main__ import main
from plumas.config import carregar_projeto
from plumas.negativos import carregar_lista, gravar_lista
from tests.conftest import catalogar_sintetico, gerar_jpeg_exif


def _r(raiz, *args):
    return main(["--raiz", str(raiz), *args])


def _preparar(raiz):
    """Vídeo próprio + duas imagens de terceiros do mesmo evento + uma de outro evento."""
    catalogar_sintetico(raiz, "media/video.mp4", "proprio", autoria="grupo", evento="evento-a",
                        sequencia="seq-proprio")
    for nome, cor in (("t1", 30), ("t2", 90), ("t3", 200)):
        arr = Image.effect_noise((96, 64), 60 + cor).convert("RGB")
        arr.save(raiz / "media" / f"{nome}.jpg", quality=95)
    catalogar_sintetico(raiz, "media/t1.jpg", "terc-1", autoria="terceiros", evento="evento-b")
    catalogar_sintetico(raiz, "media/t2.jpg", "terc-2", autoria="terceiros", evento="evento-b")
    catalogar_sintetico(raiz, "media/t3.jpg", "terc-3", autoria="terceiros", evento="evento-c")
    eventos = raiz / "data/metadata/eventos.yaml"
    dados = yaml.safe_load(eventos.read_text("utf-8"))
    dados["eventos"].append({"id": "evento-c", "descricao": "C", "certeza": "confirmado"})
    eventos.write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")


def _divisao(raiz, v=1):
    return yaml.safe_load((raiz / f"data/splits/divisao_v{v}.yaml").read_text("utf-8"))


def test_mesmo_evento_fica_junto_e_divisao_provisoria(projeto_tmp):
    _preparar(projeto_tmp)
    assert _r(projeto_tmp, "extrair") == 0
    assert _r(projeto_tmp, "deduplicar") == 0
    assert _r(projeto_tmp, "dividir") == 0
    d = _divisao(projeto_tmp)
    grupos = {tuple(g["itens"]): g["subconjunto"] for g in d["grupos"]}
    assert grupos[("terc-1", "terc-2")] in ("treino", "validacao")
    assert grupos[("proprio",)] == "teste"
    assert d["estado"] == "provisoria"
    assert "sem_negativos_no_teste" in d["pendencias"]
    assert "limiar_phash_nao_conferido" in d["pendencias"]
    assert _r(projeto_tmp, "dividir", "--finalizar") == 2


def test_sem_positivo_proprio_teste_nao_e_preenchido(projeto_tmp):
    catalogar_sintetico(projeto_tmp, "media/foto.jpg", "terc", autoria="terceiros")
    assert _r(projeto_tmp, "extrair") == 0 and _r(projeto_tmp, "deduplicar") == 0
    assert _r(projeto_tmp, "dividir") == 0
    d = _divisao(projeto_tmp)
    assert all(g["subconjunto"] != "teste" for g in d["grupos"])
    assert "sem_positivo_proprio_no_teste" in d["pendencias"]


def test_quase_duplicata_entre_teste_e_terceiros_e_recusada(projeto_tmp, capsys):
    catalogar_sintetico(projeto_tmp, "media/video.mp4", "proprio", autoria="grupo")
    assert _r(projeto_tmp, "extrair") == 0
    quadro = projeto_tmp / "data/derived/frames/proprio/fps2-png/proprio_f000000.png"
    Image.open(quadro).save(projeto_tmp / "media" / "copia.jpg", quality=90)  # recompressão
    catalogar_sintetico(projeto_tmp, "media/copia.jpg", "copia", autoria="terceiros",
                        evento="evento-b", sequencia="outra")
    assert _r(projeto_tmp, "extrair") == 0 and _r(projeto_tmp, "deduplicar") == 0
    capsys.readouterr()
    assert _r(projeto_tmp, "dividir") == 2
    err = capsys.readouterr().err
    assert "proprio_f000000" in err and "copia_f000000" in err
    assert not (projeto_tmp / "data/splits/divisao_v1.yaml").exists()


def test_divisao_final_e_imutavel(projeto_tmp, tmp_path):
    _preparar(projeto_tmp)
    remoto = tmp_path / "remoto" / "1000_-02400.jpg"
    remoto.parent.mkdir(parents=True)
    gerar_jpeg_exif(remoto, orientacao=1)
    proj = carregar_projeto(projeto_tmp)
    gravar_lista(proj, {"itens": [{"id": "figlib-s1_1000", "sequencia": "s1", "url": remoto.as_uri(),
                                   "deslocamento_s": -2400, "revisao": "pendente", "proprio": False}]})
    assert _r(projeto_tmp, "negativos-publicos", "baixar") == 0
    assert _r(projeto_tmp, "negativos-publicos", "revisar", "--id", "figlib-s1_1000",
              "--estado", "revisado_sem_fumaca", "--tipo", "ceu_claro") == 0
    assert _r(projeto_tmp, "extrair") == 0 and _r(projeto_tmp, "deduplicar") == 0
    assert _r(projeto_tmp, "deduplicar", "--confirmar-limiar", "conferido em teste") == 0
    assert _r(projeto_tmp, "dividir", "--finalizar") == 0
    d1 = (projeto_tmp / "data/splits/divisao_v1.yaml").read_text("utf-8")
    assert _divisao(projeto_tmp)["estado"] == "final"
    assert any(g["subconjunto"] == "teste" and g["itens"] == ["figlib-s1_1000"]
               for g in _divisao(projeto_tmp)["grupos"])
    # nova execução não regrava a v1 e exige justificativa para a v2
    assert _r(projeto_tmp, "dividir") == 2
    assert (projeto_tmp / "data/splits/divisao_v1.yaml").read_text("utf-8") == d1
    assert _r(projeto_tmp, "dividir", "--justificativa", "teste de versão nova") == 0
    assert _divisao(projeto_tmp, 2)["versao"] == 2
    assert (projeto_tmp / "data/splits/divisao_v1.yaml").read_text("utf-8") == d1


def test_divisao_reprodutivel(projeto_tmp):
    _preparar(projeto_tmp)
    assert _r(projeto_tmp, "extrair") == 0 and _r(projeto_tmp, "deduplicar") == 0
    assert _r(projeto_tmp, "dividir") == 0
    d1 = (projeto_tmp / "data/splits/divisao_v1.yaml").read_text("utf-8")
    assert _r(projeto_tmp, "dividir") == 0
    assert (projeto_tmp / "data/splits/divisao_v1.yaml").read_text("utf-8") == d1


def test_relatorio_desatualizado_e_recusado(projeto_tmp):
    _preparar(projeto_tmp)
    assert _r(projeto_tmp, "extrair") == 0 and _r(projeto_tmp, "deduplicar") == 0
    assert _r(projeto_tmp, "extrair") == 0  # reextração desfaz marcas de redundância
    assert _r(projeto_tmp, "dividir") in (0, 2)
    catalogar_sintetico(projeto_tmp, "media/foto.jpg", "nova", autoria="terceiros", evento="evento-c")
    assert _r(projeto_tmp, "extrair", "--id", "nova") == 0
    assert _r(projeto_tmp, "dividir") == 2  # pares calculados sem o novo original
    assert _r(projeto_tmp, "deduplicar") == 0 and _r(projeto_tmp, "dividir") == 0


def test_imagem_do_grupo_nao_vai_para_treino(projeto_tmp, capsys):
    catalogar_sintetico(projeto_tmp, "media/foto.jpg", "foto-grupo", autoria="grupo")
    assert _r(projeto_tmp, "extrair") == 0 and _r(projeto_tmp, "deduplicar") == 0
    capsys.readouterr()
    assert _r(projeto_tmp, "dividir") == 2
    assert "foto-grupo" in capsys.readouterr().err


def test_ficha_invalida_bloqueia_divisao(projeto_tmp):
    _preparar(projeto_tmp)
    assert _r(projeto_tmp, "extrair") == 0 and _r(projeto_tmp, "deduplicar") == 0
    f = projeto_tmp / "data/metadata/originais/terc-1.yaml"
    ficha = yaml.safe_load(f.read_text("utf-8"))
    ficha["autoria"] = "Grupo"
    f.write_text(yaml.safe_dump(ficha, allow_unicode=True), encoding="utf-8")
    assert _r(projeto_tmp, "dividir") == 2


def test_versao_inexistente_sem_traceback(projeto_tmp):
    _preparar(projeto_tmp)
    assert _r(projeto_tmp, "extrair") == 0 and _r(projeto_tmp, "deduplicar") == 0
    assert _r(projeto_tmp, "dividir") == 0
    assert _r(projeto_tmp, "anotacao", "preparar", "--divisao", "7") == 2

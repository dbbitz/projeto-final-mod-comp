"""Detector de plumas (spec 002).

Este subpacote é o único que importa o Ultralytics e o PyTorch, sempre por :func:`carregar_yolo`.

Proteções aplicadas antes de qualquer importação do Ultralytics:

- ``YOLO_OFFLINE=1``: o pacote não envia eventos de uso nem consulta a rede para baixar pesos;
  nenhum dado do projeto sai da máquina.
- ``YOLO_AUTOINSTALL=False``: o pacote não instala dependências com o ``pip`` por conta própria.
- O Ultralytics troca o ``PIL.Image.open`` do processo inteiro por uma versão que, diante de uma imagem
  ilegível, tenta instalar o ``pi-heif`` e levanta ``ModuleNotFoundError`` em vez de
  ``UnidentifiedImageError``. :func:`carregar_yolo` desfaz essa troca, para que o tratamento de imagens
  corrompidas do resto do pacote continue valendo.
"""

import os

os.environ.setdefault("YOLO_OFFLINE", "1")
os.environ.setdefault("YOLO_AUTOINSTALL", "False")
os.environ.setdefault("YOLO_VERBOSE", "False")


def desfazer_patches() -> None:
    """Restaura o ``PIL.Image.open`` original se o Ultralytics o tiver trocado."""
    import sys

    patches = sys.modules.get("ultralytics.utils.patches")
    if patches is not None:
        from PIL import Image

        Image.open = patches._image_open


def carregar_yolo():
    """Classe ``YOLO`` do Ultralytics, importada com as proteções acima."""
    from ultralytics import YOLO

    desfazer_patches()
    return YOLO

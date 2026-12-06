"""Segmentação de plumas com SAM e atributos aparentes (spec 003).

Como ``plumas.detector``, este subpacote é o único lugar (além do detector) que importa o PyTorch e o
Ultralytics. Importar ``plumas.detector`` aplica as proteções (sem telemetria, sem instalação
automática) antes de qualquer importação do Ultralytics; ver ``plumas.detector.__init__``.
"""

from .. import detector as _protecoes  # noqa: F401  (define YOLO_OFFLINE e YOLO_AUTOINSTALL)

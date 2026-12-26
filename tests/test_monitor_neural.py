"""Monitor neural: leve de desenhar e com botão próprio para fechar."""
import time

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QImage, QMouseEvent

from tests.test_30_bugs import mundo  # noqa: F401


def test_quadro_leve_e_fecha_pelo_botao(mundo):
    b = mundo.b
    b.floats.open("neural")
    m = b.floats.windows["neural"]
    m.timer.stop()
    img = QImage(m.size(), QImage.Format_ARGB32_Premultiplied)
    tempos = []
    for _ in range(25):
        b.forcar_impulso("POKE")
        mundo.rodar(0.1)
        inicio = time.perf_counter()
        m.render(img)
        tempos.append(time.perf_counter() - inicio)
    assert sorted(tempos)[12] < 0.045, sorted(tempos)[12]
    assert not m.testAttribute(Qt.WA_TranslucentBackground)

    centro = m._btn_fechar.center()
    m.mousePressEvent(QMouseEvent(QMouseEvent.MouseButtonPress, centro, QPointF(m.mapToGlobal(centro.toPoint())),
                                  Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    assert not m.isVisible() and "neural" not in b.floats.opened

"""Monitor neural: mostra tudo (rede, entradas, motores, estado) e fecha pelo próprio botão."""
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QImage, QMouseEvent

from tests.test_30_bugs import mundo  # noqa: F401


def test_painel_completo_e_fecha_pelo_botao(mundo):
    b = mundo.b
    b.floats.open("neural")
    m = b.floats.windows["neural"]
    m.timer.stop()
    desenhadas = []
    for nome in ("_rede_viva", "_panel", "_impulsos", "_rosto"):
        original = getattr(m, nome)
        setattr(m, nome, lambda *a, f=original, n=nome: (desenhadas.append(n), f(*a))[1])
    b.forcar_impulso("POKE")
    mundo.rodar(0.3)
    m.render(QImage(m.size(), QImage.Format_ARGB32_Premultiplied))
    assert {"_rede_viva", "_panel", "_impulsos", "_rosto"} <= set(desenhadas)
    assert not m.testAttribute(Qt.WA_TranslucentBackground)

    centro = m._btn_fechar.center()
    m.mousePressEvent(QMouseEvent(QMouseEvent.MouseButtonPress, centro, QPointF(m.mapToGlobal(centro.toPoint())),
                                  Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    assert not m.isVisible() and "neural" not in b.floats.opened

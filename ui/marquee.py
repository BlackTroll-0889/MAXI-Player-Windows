from PyQt6.QtWidgets import QLabel
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QPainter

class MarqueeLabel(QLabel):
    def __init__(self, text=""):
        super().__init__(text)
        self._offset = 0
        self._dir = 1
        self._pause = 20
        self._t = QTimer(self)
        self._t.timeout.connect(self._step)
        self._t.start(40)

    def setText(self, text):
        super().setText(text)
        self._offset = 0
        self._dir = 1
        self._pause = 25
        self.update()

    def _step(self):
        tw = self.fontMetrics().horizontalAdvance(self.text())
        if tw <= self.width() - 6:
            if self._offset != 0:
                self._offset = 0
                self.update()
            return
        if self._pause > 0:
            self._pause -= 1
            return
        max_off = tw - self.width() + 12
        self._offset += self._dir * 2
        if self._offset >= max_off:
            self._offset = max_off
            self._dir = -1
            self._pause = 25
        elif self._offset <= 0:
            self._offset = 0
            self._dir = 1
            self._pause = 25
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        p.setFont(self.font())
        y = (self.height() + self.fontMetrics().ascent() - self.fontMetrics().descent()) // 2
        p.drawText(-self._offset + 3, y, self.text())

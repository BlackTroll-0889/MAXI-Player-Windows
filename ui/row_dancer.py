from PyQt6.QtWidgets import QWidget, QListWidget
from PyQt6.QtCore import Qt, QTimer, QRectF, QEvent
from PyQt6.QtGui import QPainter, QColor, QPen, QLinearGradient

class _WindowBorderOverlay(QWidget):
    def __init__(self, parent_win, dancer):
        super().__init__(parent_win)
        self.dancer = dancer
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(parent_win.rect())
        parent_win.installEventFilter(self)
        self.show()
        self.raise_()

    def eventFilter(self, obj, e):
        if obj is self.parent() and e.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self.setGeometry(self.parent().rect())
            self.raise_()
        return super().eventFilter(obj, e)

    def paintEvent(self, e):
        p = QPainter(self)
        self.dancer.paint_overlay(p, self.rect())
        p.end()

class PlaylistRowDancer(QWidget):
    def __init__(self, playlist_widget: QListWidget):
        super().__init__(playlist_widget.viewport())
        self.playlist = playlist_widget
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(playlist_widget.viewport().rect())
        playlist_widget.viewport().installEventFilter(self)
        self.show()
        self.raise_()

        self.mode = "dark"
        self.accent_color = QColor("#00f2fe")
        self.secondary_color = QColor("#ff007f")

        self.enabled = True
        self.is_playing = False
        self.bass = 0.0
        self.mid = 0.0
        self.high = 0.0
        self.pulse = 0.0
        self.grad_shift = 0.0

        self.win_overlay = None
        win = playlist_widget.window()
        if win is not None:
            self.win_overlay = _WindowBorderOverlay(win, self)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    def eventFilter(self, obj, e):
        if obj is self.playlist.viewport() and e.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self.setGeometry(obj.rect())
            self.raise_()
        return super().eventFilter(obj, e)

    def paintEvent(self, e):
        p = QPainter(self)
        self.paint_overlay(p, self.rect())
        p.end()

    def _repaint_all(self):
        self.setGeometry(self.playlist.viewport().rect())
        self.raise_()
        self.update()
        if self.win_overlay is not None:
            self.win_overlay.setGeometry(self.win_overlay.parent().rect())
            self.win_overlay.raise_()
            self.win_overlay.update()

    def set_theme(self, mode: str, accent: str = "#00f2fe", secondary: str = ""):
        self.mode = mode
        self.accent_color = QColor(accent)
        if secondary:
            self.secondary_color = QColor(secondary)
        else:
            h, s, v, a = self.accent_color.getHsv()
            shift_h = (h + 32) % 360 if h >= 0 else 200
            self.secondary_color = QColor.fromHsv(shift_h, max(140, s), min(255, v + 30), a)
        self._repaint_all()

    def feed_audio(self, bass: float, mid: float = 0.0, high: float = 0.0, raw_bars=None):
        rb = max(0.0, min(1.0, bass))
        rm = max(0.0, min(1.0, mid))
        rh = max(0.0, min(1.0, high))
        if rb > 0.02:
            self.is_playing = True
        if rb > self.bass + 0.06:
            self.pulse = min(1.0, rb * 1.15)
        self.bass = self.bass * 0.55 + rb * 0.45
        self.mid = self.mid * 0.65 + rm * 0.35
        self.high = self.high * 0.65 + rh * 0.35

    def on_track_started(self, track_idx: int, title: str = "", uri: str = ""):
        self.is_playing = (track_idx >= 0)
        self._repaint_all()

    def on_pause_toggled(self, paused: bool):
        self.is_playing = not paused
        self._repaint_all()

    def on_stopped(self):
        self.is_playing = False
        self.bass = self.mid = self.high = self.pulse = 0.0
        self._repaint_all()

    def hide_immediately(self):
        self.on_stopped()

    def _tick(self):
        if not self.is_playing:
            if self.pulse > 0.01 or self.bass > 0.01:
                self.pulse *= 0.85
                self.bass *= 0.85
                self._repaint_all()
            return
        self.pulse *= 0.86
        self.grad_shift = (self.grad_shift + 0.008 + self.bass * 0.025) % 1.0
        self._repaint_all()

    def paint_overlay(self, p: QPainter, vp_rect):
        if not self.enabled or (not self.is_playing and self.pulse < 0.02):
            return
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        energy = max(self.bass, self.pulse)
        w, h = float(vp_rect.width()), float(vp_rect.height())
        if w < 10 or h < 10:
            p.restore()
            return

        grad = QLinearGradient(0, 0, w, h)
        c1 = QColor(self.accent_color)
        c2 = QColor(self.secondary_color)
        c1.setAlpha(int(130 + energy * 125))
        c2.setAlpha(int(110 + self.high * 145))

        s = self.grad_shift
        grad.setColorAt(0.0, c1)
        grad.setColorAt(max(0.01, min(0.99, s)), c2)
        grad.setColorAt(1.0, c1)

        glow_col = QColor(self.accent_color)
        glow_col.setAlpha(int((55 + energy * 105) if self.mode == "light" else (35 + energy * 95)))
        glow_w = 4.0 + energy * 10.0
        p.setPen(QPen(glow_col, glow_w))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(glow_w * 0.5, glow_w * 0.5, w - glow_w, h - glow_w), 6.0, 6.0)

        border_w = 2.0 + energy * 3.2
        p.setPen(QPen(grad, border_w))
        p.drawRoundedRect(QRectF(border_w * 0.5, border_w * 0.5, w - border_w, h - border_w), 6.0, 6.0)
        p.restore()

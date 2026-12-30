from PyQt6.QtWidgets import QWidget, QListWidget
from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QPainter, QColor, QPen, QLinearGradient

class PlaylistRowDancer(QWidget):
    def __init__(self, playlist_widget: QListWidget):
        super().__init__(playlist_widget.viewport())
        self.playlist = playlist_widget
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()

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

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    def set_theme(self, mode: str, accent: str = "#00f2fe", secondary: str = ""):
        self.mode = mode
        self.accent_color = QColor(accent)
        if secondary:
            self.secondary_color = QColor(secondary)
        else:
            # Автоматично підбираємо гармонійний другий відтінок із вашої теми!
            h, s, v, a = self.accent_color.getHsv()
            shift_h = (h + 32) % 360 if h >= 0 else 200
            self.secondary_color = QColor.fromHsv(shift_h, max(140, s), min(255, v + 30), a)
        self.playlist.viewport().update(); (self.playlist.window().update() if self.playlist.window() else None)

    def feed_audio(self, bass: float, mid: float = 0.0, high: float = 0.0, raw_bars=None):
        rb = max(0.0, min(1.0, bass))
        if rb > 0.02:
            self.is_playing = True
        rm = max(0.0, min(1.0, mid))
        rh = max(0.0, min(1.0, high))

        if rb > self.bass + 0.06:
            self.pulse = min(1.0, rb * 1.15)

        self.bass = self.bass * 0.55 + rb * 0.45
        self.mid = self.mid * 0.65 + rm * 0.35
        self.high = self.high * 0.65 + rh * 0.35

    def on_track_started(self, track_idx: int, title: str = "", uri: str = ""):
        self.is_playing = (track_idx >= 0)
        self.playlist.viewport().update(); (self.playlist.window().update() if self.playlist.window() else None)

    def on_pause_toggled(self, paused: bool):
        self.is_playing = not paused
        self.playlist.viewport().update(); (self.playlist.window().update() if self.playlist.window() else None)

    def on_stopped(self):
        self.is_playing = False
        self.bass = self.mid = self.high = self.pulse = 0.0
        self.playlist.viewport().update(); (self.playlist.window().update() if self.playlist.window() else None)

    def hide_immediately(self):
        self.on_stopped()

    def _tick(self):
        if not self.is_playing:
            if self.pulse > 0.01 or self.bass > 0.01:
                self.pulse *= 0.85
                self.bass *= 0.85
                self.playlist.viewport().update(); (self.playlist.window().update() if self.playlist.window() else None)
            return

        self.pulse *= 0.86
        self.grad_shift = (self.grad_shift + 0.008 + self.bass * 0.025) % 1.0
        self.playlist.viewport().update(); (self.playlist.window().update() if self.playlist.window() else None)

    def paint_overlay(self, p: QPainter, vp_rect):
        if not self.enabled or (not self.is_playing and self.pulse < 0.02):
            return

        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        energy = max(self.bass, self.pulse)
        w, h = float(vp_rect.width()), float(vp_rect.height())

        # Градієнт по межах списку, що переливається під музику
        grad = QLinearGradient(0, 0, w, h)
        c1 = QColor(self.accent_color)
        c2 = QColor(self.secondary_color)
        c1.setAlpha(int(120 + energy * 135))
        c2.setAlpha(int(100 + self.high * 155))

        s = self.grad_shift
        grad.setColorAt(0.0, c1)
        grad.setColorAt(max(0.01, min(0.99, s)), c2)
        grad.setColorAt(1.0, c1)

        # М`яке зовнішнє світіння (glow) по краях списку
        glow_col = QColor(self.accent_color)
        glow_col.setAlpha(int((45 + energy * 105) if self.mode == "light" else (25 + energy * 90)))
        glow_w = 4.0 + energy * 10.0
        p.setPen(QPen(glow_col, glow_w))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(glow_w * 0.5, glow_w * 0.5, w - glow_w, h - glow_w), 6.0, 6.0)

        # Основна чітка пульсуюча рамка по периметру списку
        border_w = 1.8 + energy * 3.2
        p.setPen(QPen(grad, border_w))
        p.drawRoundedRect(QRectF(border_w * 0.5, border_w * 0.5, w - border_w, h - border_w), 6.0, 6.0)

        p.restore()

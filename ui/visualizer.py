import os
import threading
import array
import math
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QPainter, QColor, QLinearGradient

class SpectrumWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(38)
        self.num_bars = 44
        self.bars = [2.0] * self.num_bars
        self.peaks = [2.0] * self.num_bars
        self.peak_hold = [0] * self.num_bars
        self.targets = [2.0] * self.num_bars
        self.active = False
        self.accent = QColor("#ff8800")

        self._running = True
        self._thread = threading.Thread(target=self._audio_loop, daemon=True)
        self._thread.start()

        self.t = QTimer(self)
        self.t.timeout.connect(self._step)
        self.t.start(16)

    def set_active(self, state):
        self.active = bool(state)

    def _audio_loop(self):
        n_samples = 512
        window = [0.5 * (1.0 - math.cos((2.0 * math.pi * i) / (n_samples - 1))) for i in range(n_samples)]
        agc_max = 0.25

        while self._running:
            try:
                import pyaudiowpatch as pyaudio
                p = pyaudio.PyAudio()
                wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
                default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
                if not default_speakers["isLoopbackDevice"]:
                    for loopback in p.get_loopback_device_info_generator():
                        if default_speakers["name"] in loopback["name"]:
                            default_speakers = loopback
                            break

                rate = int(default_speakers["defaultSampleRate"])
                channels = int(default_speakers["maxInputChannels"])
                freqs = [55.0 * ((14000.0 / 55.0) ** (i / (self.num_bars - 1))) for i in range(self.num_bars)]
                coeffs = [2.0 * math.cos((2.0 * math.pi * int(0.5 + (n_samples * f) / rate)) / n_samples) for f in freqs]

                stream = p.open(
                    format=pyaudio.paInt16,
                    channels=channels,
                    rate=rate,
                    frames_per_buffer=n_samples,
                    input=True,
                    input_device_index=default_speakers["index"]
                )

                while self._running:
                    raw = stream.read(n_samples, exception_on_overflow=False)
                    arr = array.array("h")
                    arr.frombytes(raw)
                    # Беремо моно-зріз із багатоканального буфера
                    samples = [arr[i] / 32768.0 for i in range(0, len(arr), max(1, channels))][:n_samples]
                    if len(samples) < n_samples:
                        continue

                    rms = math.sqrt(sum(s * s for s in samples) / n_samples)
                    if rms < 0.0003:
                        self.targets = [2.0] * self.num_bars
                        continue

                    win_samples = [samples[i] * window[i] for i in range(n_samples)]
                    raw_mags = []
                    for i, coeff in enumerate(coeffs):
                        q1 = 0.0
                        q2 = 0.0
                        for x in win_samples:
                            q0 = coeff * q1 - q2 + x
                            q2 = q1
                            q1 = q0
                        mag = math.sqrt(max(0.0, q1 * q1 + q2 * q2 - q1 * q2 * coeff))
                        curve = 1.25 if i < 8 else (1.0 + (i / self.num_bars) * 2.4)
                        raw_mags.append(mag * curve)

                    frame_peak = max(raw_mags) if raw_mags else 0.25
                    agc_max = frame_peak if frame_peak > agc_max else max(0.08, agc_max * 0.98 + frame_peak * 0.02)

                    max_h = float(self.height() - 4)
                    self.targets = [
                        2.0 + (min(1.0, m / (agc_max * 0.8)) ** 0.65) * (max_h - 2.0)
                        for m in raw_mags
                    ]

                stream.stop_stream()
                stream.close()
                p.terminate()
            except Exception:
                self.targets = [2.0] * self.num_bars
                threading.Event().wait(1.0)

    def _step(self):
        for i in range(self.num_bars):
            target = self.targets[i]
            if target > self.bars[i]:
                self.bars[i] = self.bars[i] * 0.18 + target * 0.82
            else:
                self.bars[i] = self.bars[i] * 0.65 + target * 0.35

            if self.bars[i] >= self.peaks[i]:
                self.peaks[i] = self.bars[i]
                self.peak_hold[i] = 12
            else:
                if self.peak_hold[i] > 0:
                    self.peak_hold[i] -= 1
                else:
                    self.peaks[i] = max(2.0, self.peaks[i] - 0.9)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        step = self.width() / self.num_bars
        w = max(2, int(step) - 2)
        h_total = self.height()

        grad = QLinearGradient(0, h_total, 0, 0)
        grad.setColorAt(0.0, self.accent.darker(120))
        grad.setColorAt(0.65, self.accent)
        grad.setColorAt(1.0, self.accent.lighter(165))
        peak_color = self.accent.lighter(180)

        for i, h in enumerate(self.bars):
            bh = int(h)
            x = int(i * step) + 1
            p.fillRect(x, h_total - bh, w, bh, grad)
            if self.peaks[i] > 3.5:
                py = int(h_total - self.peaks[i] - 2)
                p.fillRect(x, max(0, py), w, 2, peak_color)

    def closeEvent(self, e):
        self._running = False
        super().closeEvent(e)

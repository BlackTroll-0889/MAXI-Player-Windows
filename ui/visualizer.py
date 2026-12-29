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

        self._lock = threading.Lock()
        self._running = True
        self._thread = threading.Thread(target=self._audio_loop, daemon=True)
        self._thread.start()

        self.t = QTimer(self)
        self.t.timeout.connect(self._step)
        self.t.start(16)

    def set_active(self, state):
        self.active = bool(state)

    def _audio_loop(self):
        n_samples = 1024  # 21.3 мс при 48 кГц: повний період 55 Гц без мерехтіння
        window = [0.5 * (1.0 - math.cos((2.0 * math.pi * i) / (n_samples - 1))) for i in range(n_samples)]
        agc_max = 0.25

        while self._running:
            p = None
            stream = None
            try:
                import pyaudiowpatch as pyaudio
                p = pyaudio.PyAudio()
                wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
                default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
                if not default_speakers["isLoopbackDevice"]:
                    for loopback in p.get_loopback_device_info_generator():
                        if True:
                            default_speakers = loopback
                            break

                rate = int(default_speakers["defaultSampleRate"])
                channels = int(default_speakers["maxInputChannels"])

                # Точний дробовий розрахунок частот без колізії цілих бінів k
                freqs = [55.0 * ((14000.0 / 55.0) ** (i / (self.num_bars - 1))) for i in range(self.num_bars)]
                coeffs = [2.0 * math.cos((2.0 * math.pi * f) / rate) for f in freqs]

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
                    if not self.active:
                        with self._lock:
                            self.targets = [2.0] * self.num_bars
                        continue

                    arr = array.array("h")
                    arr.frombytes(raw)
                    samples = [arr[i] / 32768.0 for i in range(0, len(arr), max(1, channels))][:n_samples]
                    if len(samples) < n_samples:
                        continue

                    rms = math.sqrt(sum(s * s for s in samples) / n_samples)
                    if rms < 0.0003:
                        with self._lock:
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
                        curve = 1.15 if i < 8 else (1.0 + (i / self.num_bars) * 2.2)
                        raw_mags.append(mag * curve)

                    frame_peak = max(raw_mags) if raw_mags else 0.25
                    agc_max = frame_peak if frame_peak > agc_max else max(0.08, agc_max * 0.985 + frame_peak * 0.015)

                    max_h = float(self.height() - 4)
                    new_targets = [
                        2.0 + (min(1.0, m / (agc_max * 0.85)) ** 0.65) * (max_h - 2.0)
                        for m in raw_mags
                    ]
                    with self._lock:
                        self.targets = new_targets

            except Exception:
                with self._lock:
                    self.targets = [2.0] * self.num_bars
                threading.Event().wait(1.0)
            finally:
                try:
                    if stream is not None:
                        stream.stop_stream()
                        stream.close()
                except Exception:
                    pass
                try:
                    if p is not None:
                        p.terminate()
                except Exception:
                    pass

    def _step(self):
        with self._lock:
            current_targets = list(self.targets)

        for i in range(self.num_bars):
            target = current_targets[i] if self.active else 2.0
            if target > self.bars[i]:
                self.bars[i] = self.bars[i] * 0.22 + target * 0.78
            else:
                self.bars[i] = self.bars[i] * 0.68 + target * 0.32

            if self.bars[i] >= self.peaks[i]:
                self.peaks[i] = self.bars[i]
                self.peak_hold[i] = 12
            else:
                if self.peak_hold[i] > 0:
                    self.peak_hold[i] -= 1
                else:
                    self.peaks[i] = max(2.0, self.peaks[i] - 0.9)
        if self.active:
            mh = float(max(10, self.height() - 4))
            b = min(1.0, sum(self.bars[:8]) / (8.0 * mh))
            m = min(1.0, sum(self.bars[8:24]) / (16.0 * mh))
            h = min(1.0, sum(self.bars[24:]) / (20.0 * mh))
        else:
            b = m = h = 0.0
        if getattr(self, "on_spectrum", None):
            self.on_spectrum(b, m, h)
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

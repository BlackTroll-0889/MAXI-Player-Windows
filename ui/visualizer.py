import os
import threading
import array
import math
import time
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
        self.on_spectrum = None
        self._has_real_audio = False

        self._lock = threading.Lock()
        self._running = True
        self._thread = threading.Thread(target=self._audio_loop, daemon=True)
        self._thread.start()

        self.t = QTimer(self)
        self.t.timeout.connect(self._step)
        self.t.start(16)

    def set_active(self, state):
        self.active = bool(state)

    def _open_loopback_stream(self, p, pyaudio, n_samples):
        candidates = []
        try:
            candidates.append(p.get_default_wasapi_loopback())
        except Exception:
            pass
        try:
            for lb in p.get_loopback_device_info_generator():
                if lb not in candidates:
                    candidates.append(lb)
        except Exception:
            pass

        for dev in candidates:
            base_rate = int(dev.get("defaultSampleRate", 48000)) or 48000
            max_ch = max(1, int(dev.get("maxInputChannels", 2)))
            for ch in ([2, max_ch] if max_ch != 2 else [2]):
                for rate in ([base_rate, 48000, 44100]):
                    try:
                        st = p.open(
                            format=pyaudio.paInt16,
                            channels=ch,
                            rate=rate,
                            frames_per_buffer=n_samples,
                            input=True,
                            input_device_index=dev["index"]
                        )
                        return st, rate, ch
                    except Exception:
                        continue
        raise RuntimeError("No working WASAPI loopback stream")

    def _audio_loop(self):
        n_samples = 1024
        window = [0.5 * (1.0 - math.cos((2.0 * math.pi * i) / (n_samples - 1))) for i in range(n_samples)]
        agc_max = 0.22

        while self._running:
            p = None
            stream = None
            try:
                import pyaudiowpatch as pyaudio
                p = pyaudio.PyAudio()
                stream, rate, channels = self._open_loopback_stream(p, pyaudio, n_samples)

                freqs = [55.0 * ((14000.0 / 55.0) ** (i / (self.num_bars - 1))) for i in range(self.num_bars)]
                coeffs = [2.0 * math.cos((2.0 * math.pi * f) / rate) for f in freqs]
                self._has_real_audio = True

                while self._running:
                    raw = stream.read(n_samples, exception_on_overflow=False)
                    if not self.active:
                        with self._lock:
                            self.targets = [2.0] * self.num_bars
                        continue

                    arr = array.array("h")
                    arr.frombytes(raw)
                    samples = [arr[i] / 32768.0 for i in range(0, len(arr), channels)][:n_samples]
                    if len(samples) < n_samples:
                        continue

                    rms = math.sqrt(sum(s * s for s in samples) / n_samples)
                    if rms < 0.00015:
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
                        curve = 1.25 if i < 8 else (1.0 + (i / self.num_bars) * 2.2)
                        raw_mags.append(mag * curve)

                    frame_peak = max(raw_mags) if raw_mags else 0.22
                    agc_max = frame_peak if frame_peak > agc_max else max(0.05, agc_max * 0.985 + frame_peak * 0.015)

                    max_h = float(self.height() - 4)
                    new_targets = [
                        2.0 + (min(1.0, m / (agc_max * 0.85)) ** 0.65) * (max_h - 2.0)
                        for m in raw_mags
                    ]
                    with self._lock:
                        self.targets = new_targets

            except Exception:
                self._has_real_audio = False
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
        max_h = float(max(10, self.height() - 4))
        if self.active and not self._has_real_audio:
            now = time.monotonic()
            beat = 0.5 + 0.5 * math.sin(now * 6.8)
            current_targets = [
                2.0 + max_h * min(1.0, (0.22 + 0.72 * beat * abs(math.sin(now * (2.7 + i * 0.19) + i * 0.42))) * math.exp(-i * 0.022))
                for i in range(self.num_bars)
            ]
        else:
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
            bass = min(1.0, sum(self.bars[:8]) / (8.0 * max_h))
            mid = min(1.0, sum(self.bars[8:24]) / (16.0 * max_h))
            high = min(1.0, sum(self.bars[24:]) / (20.0 * max_h))
        else:
            bass = mid = high = 0.0

        w = self.window()
        if callable(self.on_spectrum):
            self.on_spectrum(bass, mid, high)
        elif w is not None and hasattr(w, "row_dancer"):
            w.row_dancer.is_playing = self.active
            w.row_dancer.feed_audio(bass, mid, high)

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

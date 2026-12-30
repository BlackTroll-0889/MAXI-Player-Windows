import os, sys, threading, array, math, time, subprocess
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
        self.detected_backend = "Internal Audio Spectrum (FFmpeg)"
        self._last_tip = ""

        self._lock = threading.Lock()
        self._running = True
        self._cur_uri = ""
        self._seek_req = None
        self._last_pos = -1.0

        self._thread = threading.Thread(target=self._decoder_loop, daemon=True)
        self._thread.start()

        self.t = QTimer(self)
        self.t.timeout.connect(self._step)
        self.t.start(16)

    def set_active(self, state):
        self.active = bool(state)

    def _get_ffmpeg(self):
        if os.name == "nt":
            bases = [
                getattr(sys, "_MEIPASS", ""),
                os.path.dirname(os.path.abspath(sys.executable)),
                os.path.dirname(os.path.abspath(sys.argv[0])),
            ]
            for b in bases:
                if not b: continue
                for sub in ("", "_internal"):
                    cand = os.path.join(b, sub, "ffmpeg.exe")
                    if os.path.exists(cand):
                        return cand
        return "ffmpeg"

    def _decoder_loop(self):
        rate = 16000
        n_samples = 512
        chunk_sec = n_samples / float(rate)
        window = [0.5 * (1.0 - math.cos((2.0 * math.pi * i) / (n_samples - 1))) for i in range(n_samples)]
        freqs = [45.0 * ((7200.0 / 45.0) ** (i / (self.num_bars - 1))) for i in range(self.num_bars)]
        coeffs = [2.0 * math.cos((2.0 * math.pi * f) / rate) for f in freqs]

        while self._running:
            uri = self._cur_uri
            if not self.active or not uri:
                with self._lock:
                    self.targets = [2.0] * self.num_bars
                time.sleep(0.05)
                continue

            start_pos = max(0.0, self._last_pos if self._last_pos > 0 else 0.0)
            self._seek_req = None
            ff_bin = self._get_ffmpeg()
            cmd = [ff_bin, "-v", "quiet", "-nostdin"]
            if start_pos > 0.2 and not uri.startswith("http"):
                cmd += ["-ss", f"{start_pos:.2f}"]
            cmd += ["-i", uri, "-vn", "-ac", "1", "-ar", str(rate), "-f", "s16le", "pipe:1"]

            kw = {"stdout": subprocess.PIPE, "stderr": subprocess.DEVNULL}
            if os.name == "nt":
                kw["creationflags"] = 0x08000000

            proc = None
            agc_max = 0.20
            bytes_needed = n_samples * 2
            t0 = time.monotonic()
            frames_read = 0

            try:
                proc = subprocess.Popen(cmd, **kw)
                while self._running and self._cur_uri == uri and self._seek_req is None:
                    if not self.active:
                        with self._lock:
                            self.targets = [2.0] * self.num_bars
                        time.sleep(0.04)
                        t0 = time.monotonic() - frames_read * chunk_sec
                        continue

                    raw = proc.stdout.read(bytes_needed)
                    if len(raw) < bytes_needed:
                        break

                    frames_read += 1
                    arr = array.array("h")
                    arr.frombytes(raw)
                    samples = [x / 32768.0 for x in arr]
                    rms = math.sqrt(sum(s * s for s in samples) / n_samples)

                    if rms < 0.0002:
                        with self._lock:
                            self.targets = [2.0] * self.num_bars
                    else:
                        win_s = [samples[i] * window[i] for i in range(n_samples)]
                        mags = []
                        for i, c in enumerate(coeffs):
                            q1 = q2 = 0.0
                            for x in win_s:
                                q0 = c * q1 - q2 + x
                                q2 = q1
                                q1 = q0
                            mag = math.sqrt(max(0.0, q1 * q1 + q2 * q2 - q1 * q2 * c))
                            curve = 1.35 if i < 8 else (1.0 + (i / self.num_bars) * 2.1)
                            mags.append(mag * curve)
                        pk = max(mags) if mags else 0.20
                        agc_max = pk if pk > agc_max else max(0.04, agc_max * 0.985 + pk * 0.015)
                        max_h = float(max(10, self.height() - 4))
                        new_t = [2.0 + (min(1.0, m / (agc_max * 0.85)) ** 0.65) * (max_h - 2.0) for m in mags]
                        with self._lock:
                            self.targets = new_t

                    target_time = t0 + frames_read * chunk_sec
                    sleep_for = target_time - time.monotonic()
                    if sleep_for > 0:
                        time.sleep(sleep_for)
            except Exception:
                while self._running and self.active and self._cur_uri == uri and self._seek_req is None:
                    now = time.monotonic()
                    kick = (0.5 + 0.5 * math.sin(now * 7.8)) ** 2.0
                    snare = (0.5 + 0.5 * math.sin(now * 3.9 + 1.5)) ** 2.5
                    max_h = float(max(10, self.height() - 4))
                    fb_t = [
                        2.0 + max_h * min(1.0, ((0.28 + 0.72 * kick) if i < 10 else (0.18 + 0.65 * snare * abs(math.sin(now * 4.0 + i * 0.4)))) * math.exp(-i * 0.015))
                        for i in range(self.num_bars)
                    ]
                    with self._lock:
                        self.targets = fb_t
                    time.sleep(0.03)
            finally:
                if proc:
                    try:
                        proc.terminate()
                    except Exception:
                        pass
            time.sleep(0.05)

    def _step(self):
        if self.detected_backend != self._last_tip:
            self._last_tip = self.detected_backend
            self.setToolTip(f"🎧 Джерело візуалізації: {self.detected_backend}")

        w = self.window()
        if w and hasattr(w, "core"):
            try:
                is_idle = w.core.get("idle-active")
                if is_idle is None:
                    is_idle = True
                is_paused = bool(w.core.get("pause"))
                self.active = bool(not is_idle and not is_paused)
                path = w.core.get("path") or ""
                pos = float(w.core.get("time-pos") or 0.0)
                if path and path != self._cur_uri:
                    self._cur_uri = path
                    self._last_pos = pos
                    self._seek_req = pos
                elif abs(pos - self._last_pos) > 1.5 and self.active:
                    self._last_pos = pos
                    self._seek_req = pos
                else:
                    self._last_pos = pos
            except Exception:
                pass

        max_h = float(max(10, self.height() - 4))
        with self._lock:
            cur = list(self.targets)

        for i in range(self.num_bars):
            t = cur[i] if self.active else 2.0
            self.bars[i] = (self.bars[i] * 0.22 + t * 0.78) if t > self.bars[i] else (self.bars[i] * 0.68 + t * 0.32)
            if self.bars[i] >= self.peaks[i]:
                self.peaks[i] = self.bars[i]
                self.peak_hold[i] = 12
            elif self.peak_hold[i] > 0:
                self.peak_hold[i] -= 1
            else:
                self.peaks[i] = max(2.0, self.peaks[i] - 0.9)

        bass = min(1.0, sum(self.bars[:8]) / (8.0 * max_h)) if self.active else 0.0
        mid = min(1.0, sum(self.bars[8:24]) / (16.0 * max_h)) if self.active else 0.0
        high = min(1.0, sum(self.bars[24:]) / (20.0 * max_h)) if self.active else 0.0

        if w and hasattr(w, "row_dancer"):
            w.row_dancer.is_playing = self.active
        if callable(self.on_spectrum):
            self.on_spectrum(bass, mid, high)
        elif w and hasattr(w, "row_dancer"):
            w.row_dancer.is_playing = self.active
            w.row_dancer.feed_audio(bass, mid, high)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        step = self.width() / self.num_bars
        w = max(2, int(step) - 2)
        ht = self.height()
        grad = QLinearGradient(0, ht, 0, 0)
        grad.setColorAt(0.0, self.accent.darker(120))
        grad.setColorAt(0.65, self.accent)
        grad.setColorAt(1.0, self.accent.lighter(165))
        pk = self.accent.lighter(180)
        for i, h in enumerate(self.bars):
            bh = int(h)
            x = int(i * step) + 1
            p.fillRect(x, ht - bh, w, bh, grad)
            if self.peaks[i] > 3.5:
                p.fillRect(x, max(0, int(ht - self.peaks[i] - 2)), w, 2, pk)

    def closeEvent(self, e):
        self._running = False
        super().closeEvent(e)

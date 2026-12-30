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
        self._has_real_audio = False
        self.detected_backend = "Автовизначення звуку..."
        self.setToolTip(self.detected_backend)

        self._lock = threading.Lock()
        self._running = True
        self._thread = threading.Thread(target=self._auto_loop, daemon=True)
        self._thread.start()

        self.t = QTimer(self)
        self.t.timeout.connect(self._step)
        self.t.start(16)

    def set_active(self, state):
        self.active = bool(state)

    def _find_linux_monitor(self):
        try:
            out = subprocess.check_output(["pactl", "list", "short", "sources"], text=True, stderr=subprocess.DEVNULL)
            mons = [l.split()[1] for l in out.splitlines() if ".monitor" in l and len(l.split()) >= 2]
            for l in out.splitlines():
                if ".monitor" in l and "RUNNING" in l:
                    return l.split()[1]
            return mons[0] if mons else None
        except Exception:
            return None

    def _run_linux_parec(self, n_samples, window):
        mon = self._find_linux_monitor()
        if not mon:
            return False
        rate = 48000
        freqs = [55.0 * ((14000.0 / 55.0) ** (i / (self.num_bars - 1))) for i in range(self.num_bars)]
        coeffs = [2.0 * math.cos((2.0 * math.pi * f) / rate) for f in freqs]
        agc_max = 0.22
        proc = subprocess.Popen(
            ["parec", "-d", mon, "--format=s16le", "--rate=48000", "--channels=1", "--latency-msec=20"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
        )
        self.detected_backend = f"Linux PipeWire/Pulse: {mon} (48 kHz)"
        self._has_real_audio = True
        bytes_needed = n_samples * 2
        try:
            while self._running:
                raw = proc.stdout.read(bytes_needed)
                if len(raw) < bytes_needed:
                    break
                if not self.active:
                    with self._lock: self.targets = [2.0] * self.num_bars
                    continue
                arr = array.array("h"); arr.frombytes(raw)
                samples = [x / 32768.0 for x in arr]
                agc_max = self._process_frame(samples, window, coeffs, agc_max)
        finally:
            self._has_real_audio = False
            try: proc.terminate()
            except Exception: pass
        return True

    def _process_frame(self, samples, window, coeffs, agc_max):
        n_samples = len(samples)
        rms = math.sqrt(sum(s * s for s in samples) / max(1, n_samples))
        if rms < 0.00015:
            with self._lock: self.targets = [2.0] * self.num_bars
            return agc_max
        win_samples = [samples[i] * window[i] for i in range(n_samples)]
        raw_mags = []
        for i, coeff in enumerate(coeffs):
            q1 = q2 = 0.0
            for x in win_samples:
                q0 = coeff * q1 - q2 + x; q2 = q1; q1 = q0
            mag = math.sqrt(max(0.0, q1 * q1 + q2 * q2 - q1 * q2 * coeff))
            curve = 1.25 if i < 8 else (1.0 + (i / self.num_bars) * 2.2)
            raw_mags.append(mag * curve)
        frame_peak = max(raw_mags) if raw_mags else 0.22
        agc_max = frame_peak if frame_peak > agc_max else max(0.05, agc_max * 0.985 + frame_peak * 0.015)
        max_h = float(self.height() - 4)
        new_targets = [2.0 + (min(1.0, m / (agc_max * 0.85)) ** 0.65) * (max_h - 2.0) for m in raw_mags]
        with self._lock: self.targets = new_targets
        return agc_max

    def _auto_loop(self):
        n_samples = 1024
        window = [0.5 * (1.0 - math.cos((2.0 * math.pi * i) / (n_samples - 1))) for i in range(n_samples)]
        agc_max = 0.22
        while self._running:
            if sys.platform.startswith("linux") and self._run_linux_parec(n_samples, window):
                threading.Event().wait(0.5)
                continue
            p = stream = None
            try:
                try:
                    import pyaudiowpatch as pyaudio
                    tag = "WASAPI Loopback"
                except ImportError:
                    import pyaudio
                    tag = "PyAudio Capture"
                p = pyaudio.PyAudio()
                cands = []
                try: cands.append(p.get_default_wasapi_loopback())
                except Exception: pass
                try:
                    for lb in p.get_loopback_device_info_generator():
                        if not any(c.get("index") == lb.get("index") for c in cands): cands.append(lb)
                except Exception: pass
                try:
                    for idx in range(p.get_device_count()):
                        inf = p.get_device_info_by_index(idx)
                        nm = inf.get("name", "").lower()
                        if inf.get("maxInputChannels", 0) > 0 and any(k in nm for k in ("loopback", "stereo mix", "стерео", "what u hear", "pulse", "pipewire", "monitor")):
                            if not any(c.get("index") == idx for c in cands): cands.append(inf)
                except Exception: pass
                chosen, rate, channels = None, 48000, 2
                for dev in cands:
                    b_rate = int(dev.get("defaultSampleRate", 48000)) or 48000
                    m_ch = max(1, int(dev.get("maxInputChannels", 2)))
                    for ch in ([2, m_ch] if m_ch != 2 else [2]):
                        for r in list(dict.fromkeys([b_rate, 48000, 44100])):
                            try:
                                st = p.open(format=pyaudio.paInt16, channels=ch, rate=r, frames_per_buffer=n_samples, input=True, input_device_index=dev["index"])
                                stream, rate, channels, chosen = st, r, ch, dev
                                break
                            except Exception: continue
                        if chosen: break
                    if chosen: break
                if not stream or not chosen: raise RuntimeError("No capture device")
                self.detected_backend = f"{tag}: {chosen.get('name', 'Audio')} ({rate} Hz)"
                freqs = [55.0 * ((14000.0 / 55.0) ** (i / (self.num_bars - 1))) for i in range(self.num_bars)]
                coeffs = [2.0 * math.cos((2.0 * math.pi * f) / rate) for f in freqs]
                self._has_real_audio = True
                silent = 0
                while self._running:
                    raw = stream.read(n_samples, exception_on_overflow=False)
                    if not self.active:
                        silent = 0
                        with self._lock: self.targets = [2.0] * self.num_bars
                        continue
                    arr2 = array.array("h"); arr2.frombytes(raw)
                    samples = [arr2[i] / 32768.0 for i in range(0, len(arr2), channels)][:n_samples]
                    if len(samples) < n_samples: continue
                    if math.sqrt(sum(s * s for s in samples) / n_samples) < 0.00015:
                        silent += 1
                        if silent > 25:
                            self._has_real_audio = False
                            self.detected_backend = "Auto-DSP Spectrum"
                        if silent > 95 and len(cands) > 1: break
                        with self._lock: self.targets = [2.0] * self.num_bars
                        continue
                    silent = 0
                    agc_max = self._process_frame(samples, window, coeffs, agc_max)
            except Exception:
                self._has_real_audio = False
                self.detected_backend = "Auto-DSP Spectrum (Fallback)"
                threading.Event().wait(1.2)
            finally:
                try:
                    if stream: stream.stop_stream(); stream.close()
                    if p: p.terminate()
                except Exception: pass

    def _step(self):
        if getattr(self, "_last_tip", "") != self.detected_backend:
            self._last_tip = self.detected_backend
            self.setToolTip(f"🎧 Джерело візуалізації: {self.detected_backend}")
        max_h = float(max(10, self.height() - 4))
        if self.active and not self._has_real_audio:
            now = time.monotonic()
            beat = 0.5 + 0.5 * math.sin(now * 6.8)
            cur = [2.0 + max_h * min(1.0, (0.22 + 0.72 * beat * abs(math.sin(now * (2.7 + i * 0.19) + i * 0.42))) * math.exp(-i * 0.022)) for i in range(self.num_bars)]
        else:
            with self._lock: cur = list(self.targets)
        for i in range(self.num_bars):
            t = cur[i] if self.active else 2.0
            self.bars[i] = (self.bars[i] * 0.22 + t * 0.78) if t > self.bars[i] else (self.bars[i] * 0.68 + t * 0.32)
            if self.bars[i] >= self.peaks[i]:
                self.peaks[i] = self.bars[i]; self.peak_hold[i] = 12
            elif self.peak_hold[i] > 0: self.peak_hold[i] -= 1
            else: self.peaks[i] = max(2.0, self.peaks[i] - 0.9)
        bass = min(1.0, sum(self.bars[:8]) / (8.0 * max_h)) if self.active else 0.0
        mid = min(1.0, sum(self.bars[8:24]) / (16.0 * max_h)) if self.active else 0.0
        high = min(1.0, sum(self.bars[24:]) / (20.0 * max_h)) if self.active else 0.0
        w = self.window()
        if callable(self.on_spectrum): self.on_spectrum(bass, mid, high)
        elif w and hasattr(w, "row_dancer"):
            w.row_dancer.is_playing = self.active; w.row_dancer.feed_audio(bass, mid, high)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self); step = self.width() / self.num_bars; w = max(2, int(step) - 2); ht = self.height()
        grad = QLinearGradient(0, ht, 0, 0)
        grad.setColorAt(0.0, self.accent.darker(120)); grad.setColorAt(0.65, self.accent); grad.setColorAt(1.0, self.accent.lighter(165))
        pk = self.accent.lighter(180)
        for i, h in enumerate(self.bars):
            bh = int(h); x = int(i * step) + 1
            p.fillRect(x, ht - bh, w, bh, grad)
            if self.peaks[i] > 3.5: p.fillRect(x, max(0, int(ht - self.peaks[i] - 2)), w, 2, pk)

    def closeEvent(self, e):
        self._running = False; super().closeEvent(e)

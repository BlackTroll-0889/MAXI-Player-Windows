import math, wave, struct, subprocess, tempfile, os

class DancerSFX:
    def __init__(self):
        self.enabled = True
        self.tmp_dir = tempfile.gettempdir()
        self.snd_pop = os.path.join(self.tmp_dir, "maxi_dancer_pop.wav")
        self.snd_knock = os.path.join(self.tmp_dir, "maxi_dancer_knock.wav")
        self.snd_run = os.path.join(self.tmp_dir, "maxi_dancer_run.wav")
        self._build_sounds()

    def _write_wav(self, path, samples, rate=22050):
        try:
            with wave.open(path, "w") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(rate)
                data = b"".join(struct.pack("<h", max(-32767, min(32767, int(s * 32767)))) for s in samples)
                f.writeframes(data)
        except Exception:
            pass

    def _build_sounds(self):
        rate = 22050
        # 1. Веселий "вжух-поп" при вистрибуванні на пісню
        pop = []
        for i in range(int(rate * 0.14)):
            t = i / rate
            freq = 320 + (t / 0.14) * 580
            env = math.sin((t / 0.14) * math.pi) * 0.22
            pop.append(math.sin(2 * math.pi * freq * t) * env)
        self._write_wav(self.snd_pop, pop, rate)

        # 2. Подвійний стук по склу на паузі ("тук-тук")
        knock = []
        for beat in (0.0, 0.16):
            for i in range(int(rate * 0.16)):
                t = i / rate
                if t < 0.05:
                    env = math.exp(-t * 85) * 0.35
                    knock.append(math.sin(2 * math.pi * 190 * t) * env)
                else:
                    knock.append(0.0)
        self._write_wav(self.snd_knock, knock, rate)

        # 3. Кумедний швидкий тупіт кросівок на Stop (затихає вліво)
        run = []
        steps = 9
        step_len = int(rate * 0.11)
        for s in range(steps):
            fade = (1.0 - s / steps) * 0.26
            pitch = 140 + (s % 2) * 35
            for i in range(step_len):
                t = i / rate
                env = math.exp(-t * 55) * fade if t < 0.045 else 0.0
                run.append(math.sin(2 * math.pi * pitch * t) * env)
        self._write_wav(self.snd_run, run, rate)

    def _play(self, path):
        if not self.enabled or not os.path.exists(path):
            return
        try:
            subprocess.Popen(["paplay", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def play_pop(self): self._play(self.snd_pop)
    def play_knock(self): self._play(self.snd_knock)
    def play_run(self): self._play(self.snd_run)

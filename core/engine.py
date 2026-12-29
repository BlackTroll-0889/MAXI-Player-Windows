import os, sys, locale
if hasattr(sys, "_MEIPASS"):
    os.environ["LD_LIBRARY_PATH"] = sys._MEIPASS + ":" + os.environ.get("LD_LIBRARY_PATH", "")
    os.environ["PATH"] = sys._MEIPASS + ":" + os.environ.get("PATH", "")
locale.setlocale(locale.LC_NUMERIC, "C")
import mpv

class MpvCore:
    def __init__(self):
        locale.setlocale(locale.LC_NUMERIC, "C")
        self.player = mpv.MPV(vid="no", idle="yes", volume=80, input_default_bindings=False)
        self.player["ytdl"] = "yes"
        self.player["ytdl-format"] = "bestaudio/best"
        self.player["stream-lavf-o"] = "reconnect=1,reconnect_streamed=1,reconnect_at_eof=1,reconnect_delay_max=5"

    def cmd(self, raw):
        parts = raw.strip().split(" ", 1)
        if parts[0] == "loadfile" and len(parts) > 1:
            uri = parts[1].replace(" replace", "").strip().strip("\"")
            self.player.play(uri)
        elif parts[0] == "stop":
            self.player.stop()
        elif parts[0] == "quit":
            self.player.terminate()

    def get(self, prop):
        try:
            return getattr(self.player, prop.replace("-", "_").replace("/", "_"))
        except Exception:
            return None

    def set(self, prop, val):
        try:
            if prop == "pause":
                self.player.pause = (val is True or val == "yes")
            elif prop == "time-pos":
                self.player.time_pos = float(val)
            else:
                setattr(self.player, prop.replace("-", "_"), val)
        except Exception:
            pass

    def get_metadata(self):
        m = self.get("metadata")
        return m if isinstance(m, dict) else {}

    def apply_dsp(self, bands, bal=0.0, norm=False, bass=0, reverb=0, low=0, high=0, crystal=25, stereo=15):
        if len(bands) >= 32:
            freqs = [20, 25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630,
                     800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000, 18000, 20000]
            w_oct = 0.35
        else:
            freqs = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
            w_oct = 1.0

        peak_boost = max([0.0] + [float(g) for g in bands]) + max(0.0, float(bass) * 0.4) + max(0.0, float(low) * 0.3) + max(0.0, float(high) * 0.3)
        preamp = -min(10.0, peak_boost * 0.5)

        af = []
        if preamp < -0.2:
            af.append(f"volume={preamp:.1f}dB")

        af.extend([f"equalizer=f={f}:width_type=o:w={w_oct}:g={g}" for f, g in zip(freqs, bands) if g != 0])
        if bass > 0: af.append(f"bass=g={bass}:f=85")
        if low != 0: af.append(f"lowshelf=g={low}:f=120:w=0.7")
        if high != 0: af.append(f"highshelf=g={high}:f=8000:w=0.7")
        if crystal > 0:
            pres = round((crystal / 100.0) * 3.5, 1)
            air = round((crystal / 100.0) * 4.5, 1)
            af.append(f"equalizer=f=3500:width_type=o:w=1.2:g={pres}")
            af.append(f"highshelf=g={air}:f=11000:w=0.7")
        if stereo > 0:
            s_val = round(1.0 + (stereo / 100.0) * 0.6, 2)
            af.append(f"extrastereo=m={s_val}")
        if reverb > 0: af.append(f"aecho=0.8:0.85:{reverb}:0.35")
        if bal != 0.0:
            l, r = min(1.0, 1.0 - bal), min(1.0, 1.0 + bal)
            af.append(f"pan=stereo|c0={l:.2f}*c0|c1={r:.2f}*c1")
        if norm:
            af.append("dynaudnorm=f=150:g=15")

        self.set("af", ",".join(af))

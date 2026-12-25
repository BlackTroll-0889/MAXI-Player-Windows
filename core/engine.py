import os, sys, locale
if hasattr(sys, "_MEIPASS"):
    sep = ";" if os.name == "nt" else ":"
    os.environ["PATH"] = sys._MEIPASS + sep + os.environ.get("PATH", "")
    if os.name != "nt":
        os.environ["LD_LIBRARY_PATH"] = sys._MEIPASS + ":" + os.environ.get("LD_LIBRARY_PATH", "")
else:
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sep = ";" if os.name == "nt" else ":"
    os.environ["PATH"] = base_dir + sep + os.environ.get("PATH", "")

try:
    locale.setlocale(locale.LC_NUMERIC, 'C')
except Exception:
    pass
import mpv

class MpvCore:
    def __init__(self):
        try:
            locale.setlocale(locale.LC_NUMERIC, 'C')
        except Exception:
            pass
        self.player = mpv.MPV(vid="no", idle="yes", volume=80, input_default_bindings=False)
        self.player["stream-lavf-o"] = "reconnect=1,reconnect_streamed=1,reconnect_at_eof=1,reconnect_delay_max=5"

    def cmd(self, raw):
        parts = raw.strip().split(" ", 1)
        if parts[0] == "loadfile" and len(parts) > 1:
            uri = parts[1].replace(" replace", "").strip().strip('"')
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

    def apply_dsp(self, bands, bal=0.0, norm=False, bass=0, reverb=0, low=0, high=0):
        freqs = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
        af = [f"equalizer=f={f}:width_type=o:w=1.0:g={g}" for f, g in zip(freqs, bands) if g != 0]
        if bass > 0: af.append(f"bass=g={bass}:f=85")
        if low != 0: af.append(f"lowshelf=g={low}:f=120:w=0.7")
        if high != 0: af.append(f"highshelf=g={high}:f=8000:w=0.7")
        if reverb > 0: af.append(f"aecho=0.8:0.85:{reverb}:0.35")
        if bal != 0.0:
            l, r = min(1.0, 1.0 - bal), min(1.0, 1.0 + bal)
            af.append(f"pan=stereo|c0={l:.2f}*c0|c1={r:.2f}*c1")
        if norm: af.append("dynaudnorm")
        if af: af.append("alimiter=limit=0.95")
        self.set("af", ",".join(af) if af else "")

    def stop_proc(self):
        try:
            self.player.terminate()
        except Exception:
            pass

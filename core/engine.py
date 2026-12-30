import os, locale, subprocess, tempfile, shutil, mpv
from PyQt6.QtCore import QObject, pyqtSignal

def _detect_ytdl_options():
    home = os.path.expanduser("~")
    cfg_dir = os.path.join(home, ".config", "maxi-player") if os.name != "nt" else os.path.join(os.getenv("APPDATA", home), "MaxiPlayer")
    cookie_txt = os.path.join(cfg_dir, "cookies.txt")
    
    def _fmt(d):
        return ",".join(f"{k}=%{len(str(v))}%{v}" if v else f"{k}=" for k, v in d.items())

    opts = {"no-playlist": "", "force-ipv4": ""}
    if shutil.which("deno"):
        opts["js-runtimes"] = "deno"
    elif shutil.which("node"):
        opts["js-runtimes"] = "node"

    if os.path.exists(cookie_txt):
        opts["cookies"] = cookie_txt
        return _fmt(opts)

    candidates = []
    if os.name == "nt":
        local_app = os.getenv("LOCALAPPDATA", "")
        roaming_app = os.getenv("APPDATA", "")
        candidates = [
            ("chrome", os.path.join(local_app, "Google", "Chrome", "User Data")),
            ("edge", os.path.join(local_app, "Microsoft", "Edge", "User Data")),
            ("brave", os.path.join(local_app, "BraveSoftware", "Brave-Browser", "User Data")),
            ("firefox", os.path.join(roaming_app, "Mozilla", "Firefox", "Profiles")),
        ]
    else:
        candidates = [
            ("chromium", os.path.join(home, ".var", "app", "org.chromium.Chromium", "config", "chromium")),
            ("chrome", os.path.join(home, ".var", "app", "com.google.Chrome", "config", "google-chrome")),
            ("firefox", os.path.join(home, ".var", "app", "org.mozilla.firefox", ".mozilla", "firefox")),
            ("chromium", os.path.join(home, ".config", "chromium")),
            ("chrome", os.path.join(home, ".config", "google-chrome")),
            ("brave", os.path.join(home, ".config", "BraveSoftware", "Brave-Browser")),
            ("firefox", os.path.join(home, ".mozilla", "firefox")),
        ]

    for browser, path in candidates:
        if path and os.path.exists(path):
            # У Flatpak або пісочниці база може бути зашифрована; додаємо резервний клієнт tv/web
            opts["extractor-args"] = "youtube:player_client=tv,web_embedded"
            return _fmt(opts)

    # Якщо жодного браузера не знайдено — працюємо в автономному режимі без cookies
    opts["extractor-args"] = "youtube:player_client=tv,web_embedded"
    return _fmt(opts)

class MpvCore(QObject):
    track_changed = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        locale.setlocale(locale.LC_NUMERIC, "C")
        ytdl_bin = "/usr/bin/yt-dlp" if (os.name != "nt" and os.path.exists("/usr/bin/yt-dlp")) else (shutil.which("yt-dlp") or "yt-dlp")
        
        self.player = mpv.MPV(
            vid="no",
            idle="yes",
            volume=80,
            input_default_bindings=False,
            ytdl=True,
            ytdl_format="bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best",
            script_opts=f"ytdl_hook-ytdl_path={ytdl_bin}",
            ytdl_raw_options=_detect_ytdl_options(),
            log_handler=lambda level, prefix, text: print(f"[MPV {level}] {prefix}: {text.strip()}") if level in ("error", "warn") else None
        )
        self.player["stream-lavf-o"] = "reconnect=1,reconnect_streamed=1,reconnect_at_eof=1,reconnect_delay_max=5"
        self.rec_proc = None
        self.ab_a = None
        self.ab_b = None

    def cmd(self, command_str):
        try:
            parts = command_str.split(" ", 1)
            if parts[0] == "loadfile" and len(parts) > 1:
                arg = parts[1].strip()
                mode = "replace"
                if arg.endswith(" replace"):
                    arg = arg[:-8].strip()
                elif arg.endswith(" append"):
                    arg = arg[:-7].strip()
                    mode = "append"
                if arg.startswith('"') and arg.endswith('"'):
                    arg = arg[1:-1]
                self.player.loadfile(arg, mode)
            elif parts[0] == "seek" and len(parts) > 1:
                self.player.seek(float(parts[1]), reference="relative")
            elif parts[0] == "stop":
                self.player.stop()
            elif parts[0] == "quit":
                self.player.terminate()
        except Exception as e:
            self.error_occurred.emit(str(e))

    def set(self, prop, val):
        try:
            if prop == "pause":
                self.player.pause = (val == "yes" or val is True)
            elif prop == "volume":
                self.player.volume = float(val)
            elif prop == "time-pos":
                self.player.time_pos = float(val)
            elif prop == "speed":
                self.player.speed = float(val)
            elif prop == "af":
                self.player.af = str(val)
        except Exception:
            pass

    def get(self, prop, default=None):
        try:
            val = getattr(self.player, prop.replace("-", "_"), default)
            return default if val is None else val
        except Exception:
            return default

    def apply_dsp(self, bands, bal=0.0, norm=False, bass=0, reverb=0, low=0, high=0, crystal=0, stereo=0):
        freqs = [31, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000,
                 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 14000, 16000, 18000, 20000, 22000]
        flt = []
        for f, g in zip(freqs, bands):
            if abs(g) > 0.1:
                flt.append(f"equalizer=f={f}:t=q:w=1.4:g={g:.1f}")
        if bass > 0:
            flt.append(f"bass=g={bass * 0.12:.1f}:f=90")
        if low != 0:
            flt.append(f"equalizer=f=120:t=q:w=0.9:g={low * 0.12:.1f}")
        if high != 0:
            flt.append(f"treble=g={high * 0.12:.1f}:f=8000")
        if crystal > 0:
            flt.append(f"treble=g={crystal * 0.08:.1f}:f=12000")
        if stereo > 0:
            flt.append(f"extrastereo=m={1.0 + stereo * 0.008:.2f}")
        if reverb > 0:
            flt.append(f"aecho=0.8:0.88:{int(20 + reverb * 0.6)}:{reverb * 0.003:.2f}")
        if abs(bal) > 0.01:
            l_g = min(1.0, 1.0 - bal)
            r_g = min(1.0, 1.0 + bal)
            flt.append(f"pan=stereo|c0={l_g:.2f}*c0|c1={r_g:.2f}*c1")
        if norm:
            flt.append("dynaudnorm=f=150:g=15")
        self.set("af", ",".join(flt) if flt else "")

    def start_record(self, uri, out_path):
        self.stop_record()
        try:
            self.rec_proc = subprocess.Popen(
                ["ffmpeg", "-y", "-i", uri, "-c:a", "libmp3lame", "-b:a", "192k", out_path],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            return True
        except Exception:
            return False

    def stop_record(self):
        if self.rec_proc:
            try:
                self.rec_proc.terminate()
            except Exception:
                pass
            self.rec_proc = None

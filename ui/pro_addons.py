import os, re, json, zipfile, threading, urllib.request, urllib.parse
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFileDialog, QMessageBox
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject

CACHE_DIR = os.path.expanduser("~/.cache/maxi_player_covers")

class CoverFetcher(QObject):
    cover_ready = pyqtSignal(str, str)  # uri, local_img_path

    def fetch_async(self, uri: str, title: str):
        os.makedirs(CACHE_DIR, exist_ok=True)
        clean = re.sub(r"\.[a-zA-Z0-9]{2,5}$", "", title)
        clean = re.sub(r"[\(\[].*?[\)\]]", "", clean).strip()
        if not clean or len(clean) < 3:
            return
        cache_file = os.path.join(CACHE_DIR, f"{abs(hash(clean))}.jpg")
        if os.path.exists(cache_file) and os.path.getsize(cache_file) > 500:
            self.cover_ready.emit(uri, cache_file)
            return

        def worker():
            try:
                q = urllib.parse.quote(clean)
                url = f"https://itunes.apple.com/search?term={q}&media=music&limit=1"
                req = urllib.request.Request(url, headers={"User-Agent": "MAXI Player/2.0"})
                with urllib.request.urlopen(req, timeout=4) as r:
                    data = json.loads(r.read().decode("utf-8", "ignore"))
                results = data.get("results", [])
                if results:
                    art_url = results[0].get("artworkUrl100", "").replace("100x100bb", "300x300bb")
                    if art_url:
                        urllib.request.urlretrieve(art_url, cache_file)
                        if os.path.exists(cache_file) and os.path.getsize(cache_file) > 500:
                            self.cover_ready.emit(uri, cache_file)
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

class SoftFader:
    def __init__(self, player):
        self.p = player
        self.tmr = QTimer(player)
        self.tmr.setInterval(25)
        self.tmr.timeout.connect(self._step)
        self.target = 80
        self.cur = 80
        self.on_done = None

    def fade_to(self, target_vol: int, start_vol: int = None, callback=None):
        self.tmr.stop()
        self.target = int(target_vol)
        self.cur = int(start_vol if start_vol is not None else self.p.vol.value())
        self.on_done = callback
        if self.cur == self.target:
            self.p.core.set("volume", self.target)
            if callback: callback()
            return
        self.p.core.set("volume", self.cur)
        self.tmr.start()

    def _step(self):
        diff = self.target - self.cur
        if abs(diff) <= 6:
            self.cur = self.target
            self.p.core.set("volume", self.cur)
            self.tmr.stop()
            cb, self.on_done = self.on_done, None
            if cb: cb()
        else:
            self.cur += 6 if diff > 0 else -6
            self.p.core.set("volume", self.cur)

class ProfileBackupDialog(QDialog):
    def __init__(self, parent_player):
        super().__init__(parent_player)
        self.p = parent_player
        self.setWindowTitle("💾 Профілі та Резервне копіювання (.zip)")
        self.resize(480, 250)
        lay = QVBoxLayout(self)

        info = QLabel(
            "<b>Повний бекап вашого MAXI Player:</b><br>"
            "• Усі вкладки плейлистів та розділ «⭐ Улюблені»<br>"
            "• Налаштування 32-смугового студійного еквалайзера та власні пресети<br>"
            "• Вибрана тема, мова, закладки та стан пульсуючої рамки"
        )
        info.setWordWrap(True)
        lay.addWidget(info)

        row = QHBoxLayout()
        b_exp = QPushButton("📤 Експортувати профіль у .ZIP")
        b_exp.setMinimumHeight(42)
        b_exp.clicked.connect(self._export_zip)
        row.addWidget(b_exp)

        b_imp = QPushButton("📥 Відновити профіль із .ZIP")
        b_imp.setMinimumHeight(42)
        b_imp.clicked.connect(self._import_zip)
        row.addWidget(b_imp)
        lay.addLayout(row)

        bot = QHBoxLayout()
        bot.addStretch(1)
        b_ok = QPushButton("✅ Закрити")
        b_ok.clicked.connect(self.accept)
        bot.addWidget(b_ok)
        lay.addLayout(bot)

    def _export_zip(self):
        self.p.save_state()
        default_name = os.path.expanduser("~/maxi_player_profile_backup.zip")
        path, _ = QFileDialog.getSaveFileName(self, "Зберегти бекап профілю", default_name, "ZIP Archive (*.zip)", options=QFileDialog.Option.DontUseNativeDialog)
        if not path: return
        if not path.endswith(".zip"): path += ".zip"
        try:
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
                for cfg_f in [self.p.state_file, os.path.expanduser("~/.config/maxi_player_dsp32.json"), os.path.expanduser("~/.config/maxi_player_pulse.json")]:
                    if os.path.exists(cfg_f):
                        zf.write(cfg_f, arcname=os.path.basename(cfg_f))
            QMessageBox.information(self, "✅ Успішно", f"Профіль збережено у файл:\n{path}")
        except Exception as e:
            QMessageBox.warning(self, "Помилка", str(e))

    def _import_zip(self):
        path, _ = QFileDialog.getOpenFileName(self, "Відновити профіль із ZIP", os.path.expanduser("~"), "ZIP Archive (*.zip)", options=QFileDialog.Option.DontUseNativeDialog)
        if not path or not os.path.exists(path): return
        try:
            cfg_dir = os.path.dirname(self.p.state_file)
            os.makedirs(cfg_dir, exist_ok=True)
            with zipfile.ZipFile(path, "r") as zf:
                for name in zf.namelist():
                    if name.endswith(".json"):
                        target = self.p.state_file if name == os.path.basename(self.p.state_file) else os.path.join(os.path.expanduser("~/.config"), name)
                        with open(target, "wb") as out:
                            out.write(zf.read(name))
            self.p._init_studio_dsp()
            self.p.load_state()
            self.p.load_skin(self.p.cfg.get("skin", "dark_orange"))
            self.p.apply_studio_dsp()
            self.p.refresh_list()
            QMessageBox.information(self, "✅ Відновлено", "Усі плейлисти, улюблені, еквалайзер та налаштування успішно відновлено!")
        except Exception as e:
            QMessageBox.warning(self, "Помилка", str(e))

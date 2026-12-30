import os, re, json, urllib.request, urllib.parse
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QTextEdit, QPushButton, QLabel, QListWidget, QListWidgetItem, QHBoxLayout

class LyricsDialog(QDialog):
    def __init__(self, track_title, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"🎤 Текст пісні: {track_title}")
        self.setFixedSize(440, 420)
        l = QVBoxLayout(self)
        clean = re.sub(r'\.(mp3|flac|ogg|wav|m4a|opus|aac|wma)$', '', track_title, flags=re.I)
        clean = re.sub(r'^\d+[\.\-\s]+', '', clean).strip()
        self.lbl = QLabel(f"Пошук тексту для: {clean}...")
        l.addWidget(self.lbl)
        self.txt = QTextEdit()
        self.txt.setReadOnly(True)
        self.txt.setStyleSheet("font-size: 13px; line-height: 1.4;")
        l.addWidget(self.txt)
        try:
            url = "https://lrclib.net/api/search?q=" + urllib.parse.quote(clean)
            req = urllib.request.Request(url, headers={"User-Agent": "MAXI Player/1.0"})
            data = json.loads(urllib.request.urlopen(req, timeout=8).read().decode())
            if data and isinstance(data, list):
                lyrics = data[0].get("plainLyrics") or data[0].get("syncedLyrics") or "Текст відсутній."
                self.lbl.setText(f"✅ {data[0].get('artistName', '')} — {data[0].get('trackName', clean)}")
                self.txt.setPlainText(lyrics)
            else:
                self.lbl.setText("❌ Текст пісні не знайдено в базі.")
        except Exception:
            self.lbl.setText("⚠️ Немає з'єднання з сервером текстів.")

class BookmarksDialog(QDialog):
    def __init__(self, bookmarks, on_jump, on_add, on_del, parent=None):
        super().__init__(parent)
        self.bms, self.on_jump, self.on_add, self.on_del = bookmarks, on_jump, on_add, on_del
        self.setWindowTitle("🔖 Закладки (Bookmarks)")
        self.setFixedSize(420, 300)
        l = QVBoxLayout(self)
        self.lw = QListWidget()
        self._reload()
        self.lw.itemDoubleClicked.connect(self._jump)
        l.addWidget(self.lw)
        row = QHBoxLayout()
        b1 = QPushButton("➕ Зберегти поточну секунду"); b1.clicked.connect(self._add); row.addWidget(b1)
        b2 = QPushButton("🗑️ Видалити"); b2.clicked.connect(self._del); row.addWidget(b2)
        l.addLayout(row)

    def _reload(self):
        self.lw.clear()
        for i, b in enumerate(self.bms):
            sec = int(b["pos"])
            it = QListWidgetItem(f"[{sec//60:02d}:{sec%60:02d}] {b['title']}")
            it.setData(256, i)
            self.lw.addItem(it)

    def _jump(self, it):
        self.on_jump(self.bms[it.data(256)])
        self.accept()

    def _add(self):
        self.on_add()
        self._reload()

    def _del(self):
        if self.lw.currentItem():
            self.on_del(self.lw.currentItem().data(256))
            self._reload()

def parse_cue(cue_path):
    tracks = []
    base_dir = os.path.dirname(cue_path)
    audio_file, cur_title, cur_perf = "", "", ""
    for line in open(cue_path, encoding="utf-8", errors="ignore"):
        line = line.strip()
        if line.startswith("FILE "):
            m = re.search(r'"([^"]+)"', line)
            if m: audio_file = os.path.join(base_dir, m.group(1))
        elif line.startswith("PERFORMER "):
            m = re.search(r'"([^"]+)"', line)
            if m: cur_perf = m.group(1)
        elif line.startswith("TITLE "):
            m = re.search(r'"([^"]+)"', line)
            if m: cur_title = m.group(1)
        elif line.startswith("INDEX 01 ") and audio_file:
            parts = line.split()[-1].split(":")
            if len(parts) == 3:
                sec = int(parts[0]) * 60 + int(parts[1]) + int(parts[2]) / 75.0
                label = f"{cur_perf} - {cur_title}" if cur_perf else cur_title
                tracks.append({"title": f"💿 {label}", "uri": audio_file, "start": sec})
    return tracks

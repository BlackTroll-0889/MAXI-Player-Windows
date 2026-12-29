import os, json
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QListWidget, QListWidgetItem, QApplication
)
from PyQt6.QtCore import Qt

HIST_FILE = os.path.expanduser("~/.config/maxi_player_url_history.json")

class UniversalUrlDialog(QDialog):
    def __init__(self, parent_player):
        super().__init__(parent_player)
        self.p = parent_player
        self.setWindowTitle("🌐 Відкрити посилання / потік (Усі формати)")
        self.resize(560, 380)

        lay = QVBoxLayout(self)
        lay.setSpacing(8)

        info = QLabel(
            "<b>Підтримуються всі типи посилань:</b><br>"
            "• <b>Платформи (yt-dlp):</b> YouTube (відео, ефіри, плейлисти), SoundCloud, Bandcamp, Twitch, Vimeo, Mixcloud<br>"
            "• <b>Радіо та потоки:</b> HTTP/HTTPS, Icecast, Shoutcast, HLS (.m3u8), DASH (.mpd), PLS, XSPF, RTSP, RTMP<br>"
            "• <b>Прямі файли та мережа:</b> MP3, FLAC, Opus, OGG, AAC, WAV, MP4, WebM, MKV, FTP, SFTP, WebDAV"
        )
        info.setWordWrap(True)
        lay.addWidget(info)

        row_in = QHBoxLayout()
        self.ed_url = QLineEdit()
        self.ed_url.setPlaceholderText("Вставте будь-яке посилання (https://..., rtsp://..., m3u8, YouTube, SoundCloud)...")
        self.ed_url.returnPressed.connect(self._play_now)
        row_in.addWidget(self.ed_url, 1)

        b_paste = QPushButton("📋 Вставити")
        b_paste.clicked.connect(lambda: self.ed_url.setText(QApplication.clipboard().text().strip()))
        row_in.addWidget(b_paste)
        lay.addLayout(row_in)

        self.ed_title = QLineEdit()
        self.ed_title.setPlaceholderText("Назва в плейлисті (необов'язково — підтягнеться автоматично)")
        lay.addWidget(self.ed_title)

        # Автопідстановка з буфера обміну, якщо там уже скопійовано посилання
        clip = QApplication.clipboard().text().strip()
        if any(clip.startswith(p) for p in ("http://", "https://", "rtsp://", "rtmp://", "udp://", "rtp://", "mms://", "ftp://", "sftp://")):
            self.ed_url.setText(clip)

        lay.addWidget(QLabel("<b>Історія останніх посилань (подвійний клік для запуску):</b>"))
        self.lw = QListWidget()
        self.lw.itemDoubleClicked.connect(self._pick_hist)
        lay.addWidget(self.lw, 1)

        bot = QHBoxLayout()
        b_add = QPushButton("➕ Додати в список")
        b_add.clicked.connect(lambda: self._submit(autoplay=False))
        bot.addWidget(b_add)

        b_play = QPushButton("▶ Відтворити зараз")
        b_play.setDefault(True)
        b_play.clicked.connect(self._play_now)
        bot.addWidget(b_play, 1)

        b_close = QPushButton("Закрити")
        b_close.clicked.connect(self.reject)
        bot.addWidget(b_close)
        lay.addLayout(bot)

        self._load_hist()

    def _load_hist(self):
        self.hist = []
        try:
            if os.path.exists(HIST_FILE):
                self.hist = json.load(open(HIST_FILE, "r", encoding="utf-8"))
        except Exception:
            self.hist = []
        self.lw.clear()
        for item in self.hist[:30]:
            it = QListWidgetItem(f"{item.get('title', item.get('url'))}  —  {item.get('url')}")
            it.setData(Qt.ItemDataRole.UserRole, item)
            self.lw.addItem(it)

    def _save_hist(self, title: str, url: str):
        self.hist = [x for x in self.hist if x.get("url") != url]
        self.hist.insert(0, {"title": title, "url": url})
        try:
            os.makedirs(os.path.dirname(HIST_FILE), exist_ok=True)
            with open(HIST_FILE, "w", encoding="utf-8") as f:
                json.dump(self.hist[:30], f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _pick_hist(self, item):
        d = item.data(Qt.ItemDataRole.UserRole)
        if d:
            self.ed_url.setText(d.get("url", ""))
            self.ed_title.setText(d.get("title", ""))
            self._play_now()

    def _play_now(self):
        self._submit(autoplay=True)

    def _submit(self, autoplay: bool):
        url = self.ed_url.text().strip()
        if not url:
            return
        if "://" not in url and not url.startswith("file:"):
            url = "https://" + url
        title = self.ed_title.text().strip() or url.split("/")[-1].split("?")[0] or url
        if len(title) > 65:
            title = title[:62] + "..."

        self._save_hist(title, url)
        tracks = self.p.playlists.setdefault(self.p.cur_tab, [])
        idx = len(tracks)
        tracks.append({"title": f"🌐 {title}", "uri": url})
        self.p.refresh_list()
        self.p.save_state()
        if autoplay:
            self.p.play_idx(idx)
        self.accept()

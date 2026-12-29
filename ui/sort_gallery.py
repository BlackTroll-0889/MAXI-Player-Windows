import os, random
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
    QGridLayout, QLabel, QMessageBox
)
from PyQt6.QtCore import Qt

class SortGalleryDialog(QDialog):
    def __init__(self, parent_player):
        super().__init__(parent_player)
        self.p = parent_player
        self.setWindowTitle("🔤 Сортування списку відтворення")
        self.resize(540, 420)

        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        hdr = QLabel("<b>Оберіть спосіб сортування поточної вкладки:</b>")
        lay.addWidget(hdr)

        grid = QGridLayout()
        grid.setSpacing(8)

        ac = getattr(self.p, "accent", "#ff8800")
        methods = [
            ("🔤 За назвою (А → Я)", "Алфавітний порядок за назвою треку", "az"),
            ("🔠 За назвою (Я → А)", "Зворотний алфавітний порядок", "za"),
            ("💿 За форматом (FLAC, MP3...)", "Групування за розширенням файлу", "ext"),
            ("📦 За розміром (Великі зверху)", "Спочатку важкі файли (FLAC/WAV)", "size_desc"),
            ("🕒 За датою файлу (Нові зверху)", "Свіжі треки на початку списку", "date_desc"),
            ("📁 За папкою / альбомом", "Впорядкування за шляхом на диску", "folder"),
            ("🔄 Перевернути список (Реверс)", "Поміняти порядок пісень навпаки", "reverse"),
            ("🎲 Перемішати випадково", "Повністю перетасувати список", "shuffle"),
            ("🧹 Видалити дублікати", "Прибрати однакові треки у вкладці", "dedup"),
        ]

        for idx, (title, desc, key) in enumerate(methods):
            btn = QPushButton(f"{title}\n{desc}")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(62)
            btn.setStyleSheet(
                f"QPushButton{{border:1px solid #444;border-radius:8px;text-align:left;padding:6px 12px;font-size:12px;font-weight:bold;}}"
                f"QPushButton:hover{{border:2px solid {ac};}}"
            )
            btn.clicked.connect(lambda _, k=key: self._apply_sort(k))
            grid.addWidget(btn, idx // 2, idx % 2)

        lay.addLayout(grid, 1)

        bot = QHBoxLayout()
        self.lbl_status = QLabel(f"Треків у вкладці: {len(self.p.playlists.get(self.p.cur_tab, []))}")
        bot.addWidget(self.lbl_status)
        bot.addStretch(1)
        b_ok = QPushButton("✅ Готово")
        b_ok.setMinimumWidth(110)
        b_ok.clicked.connect(self.accept)
        bot.addWidget(b_ok)
        lay.addLayout(bot)

    def _apply_sort(self, mode: str):
        tracks = self.p.playlists.get(self.p.cur_tab, [])
        if not tracks:
            return
        cur_uri = tracks[self.p.cur_idx].get("uri") if 0 <= self.p.cur_idx < len(tracks) else None

        if mode == "az":
            tracks.sort(key=lambda x: x.get("title", "").lower())
        elif mode == "za":
            tracks.sort(key=lambda x: x.get("title", "").lower(), reverse=True)
        elif mode == "ext":
            tracks.sort(key=lambda x: (os.path.splitext(x.get("uri", ""))[1].lower(), x.get("title", "").lower()))
        elif mode == "size_desc":
            tracks.sort(key=lambda x: os.path.getsize(x["uri"]) if os.path.isfile(x.get("uri", "")) else -1, reverse=True)
        elif mode == "date_desc":
            tracks.sort(key=lambda x: os.path.getmtime(x["uri"]) if os.path.isfile(x.get("uri", "")) else -1, reverse=True)
        elif mode == "folder":
            tracks.sort(key=lambda x: (os.path.dirname(x.get("uri", "")).lower(), x.get("title", "").lower()))
        elif mode == "reverse":
            tracks.reverse()
        elif mode == "shuffle":
            random.shuffle(tracks)
        elif mode == "dedup":
            seen = set()
            unique = []
            for t in tracks:
                u = t.get("uri")
                if u not in seen:
                    seen.add(u)
                    unique.append(t)
            tracks[:] = unique

        if cur_uri:
            for i, t in enumerate(tracks):
                if t.get("uri") == cur_uri:
                    self.p.cur_idx = i
                    break

        self.p.refresh_list()
        self.p.save_state()
        self.lbl_status.setText(f"✅ Відсортовано! Треків у списку: {len(tracks)}")

import os, json
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QScrollArea, QWidget, QGridLayout, QLabel, QFrame, QMessageBox
)
from PyQt6.QtCore import Qt

class ThemeGalleryDialog(QDialog):
    def __init__(self, parent_player):
        super().__init__(parent_player)
        self.p = parent_player
        self.setWindowTitle("🎨 Галерея тем MAXI Player")
        self.resize(650, 470)
        self.cur_filter = "all"
        self.themes = self._load_all()

        root = QVBoxLayout(self)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍 Пошук теми...")
        self.search.textChanged.connect(self._rebuild)
        top.addWidget(self.search, 1)

        self.btns = {}
        for k, t in [("all", "Усі"), ("dark", "Темні"), ("color", "Кольорові"), ("light", "Світлі")]:
            b = QPushButton(t)
            b.setCheckable(True)
            b.setChecked(k == "all")
            b.clicked.connect(lambda _, x=k: self._set_filter(x))
            self.btns[k] = b
            top.addWidget(b)
        root.addLayout(top)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.host = QWidget()
        self.grid = QGridLayout(self.host)
        self.grid.setSpacing(8)
        self.scroll.setWidget(self.host)
        root.addWidget(self.scroll, 1)

        bot = QHBoxLayout()
        self.lbl = QLabel("")
        bot.addWidget(self.lbl)
        bot.addStretch(1)
        self.b_del = QPushButton("🗑️ Видалити"); self.b_del.clicked.connect(self._del_custom); bot.addWidget(self.b_del); b_new = QPushButton("➕ Створити свою")
        b_new.clicked.connect(self._open_creator)
        bot.addWidget(b_new)
        ok = QPushButton("✅ Готово")
        ok.clicked.connect(self.accept)
        bot.addWidget(ok)
        root.addLayout(bot)
        self._rebuild()

    def _load_all(self):
        res = []
        for td in [os.path.join(self.p.base_dir, "themes"), os.path.join(os.path.expanduser("~"), ".maxi_player_themes")]:
          if os.path.isdir(td):
            for f in sorted(os.listdir(td)):
                if f.endswith(".json"):
                    try:
                        res.append((f[:-5], json.load(open(os.path.join(td, f), encoding="utf-8"))))
                    except Exception:
                        pass
        return res

    def _set_filter(self, k):
        self.cur_filter = k
        for x, b in self.btns.items():
            b.setChecked(x == k)
        self._rebuild()

    def _match(self, slug, title):
        if self.cur_filter == "light": return slug.startswith("white_") or "світла" in title.lower()
        if self.cur_filter == "dark": return slug.startswith(("black_", "dark_", "pro_")) and not slug.startswith("white_")
        if self.cur_filter == "color": return slug.startswith(("color_", "acid_", "cyber_", "matrix_", "retro_", "ruby_"))
        return True

    def _rebuild(self):
        while self.grid.count():
            it = self.grid.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        q = self.search.text().strip().lower()
        act = self.p.cfg.get("skin", "dark_orange"); ud = os.path.join(os.path.expanduser("~"), ".maxi_player_themes"); self.b_del.setEnabled(os.path.isfile(os.path.join(ud, f"{act}.json")))
        n = 0
        for slug, d in self.themes:
            title = d.get("name", slug)
            if not self._match(slug, title): continue
            if q and q not in title.lower() and q not in slug.lower(): continue
            ac, bg, fg = d.get("accent", "#ff8800"), d.get("bg_panel", "#14171c"), d.get("text_main", "#fff")
            bdr = f"3px solid {ac}" if slug == act else f"1px solid {d.get('border', '#444')}"
            card = QPushButton()
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setFixedHeight(60)
            card.setStyleSheet(f"QPushButton{{background:{bg};color:{fg};border:{bdr};border-radius:8px;}} QPushButton:hover{{border:2px solid {ac};}}")
            rl = QHBoxLayout(card)
            rl.setContentsMargins(10, 4, 10, 4)
            dot = QLabel("●")
            dot.setStyleSheet(f"color:{ac};font-size:20px;background:transparent;border:none;")
            lb = QLabel(title + ("  ✓" if slug == act else ""))
            lb.setWordWrap(True)
            lb.setStyleSheet(f"color:{fg};font-size:12px;font-weight:bold;background:transparent;border:none;")
            rl.addWidget(dot)
            rl.addWidget(lb, 1)
            card.clicked.connect(lambda _, s=slug: self._pick(s))
            self.grid.addWidget(card, n // 2, n % 2)
            n += 1
        self.lbl.setText(f"Знайдено тем: {n} із {len(self.themes)}")

    def _del_custom(self):
        slug = self.p.cfg.get("skin", "")
        ud = os.path.join(os.path.expanduser("~"), ".maxi_player_themes")
        jf = os.path.join(ud, f"{slug}.json")
        if not os.path.isfile(jf): return
        if QMessageBox.question(self, "Видалення теми", f"Видалити власну тему «{slug}»?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes: return
        try:
            bg = json.load(open(jf, encoding="utf-8")).get("bg_image", "")
            if bg and os.path.isfile(os.path.join(ud, bg)): os.remove(os.path.join(ud, bg))
        except Exception: pass
        os.remove(jf)
        self.themes = self._load_all()
        self.p.load_skin("dark_orange")
        self._rebuild()

    def _open_creator(self):
        from ui.theme_creator import CustomThemeEditorDialog
        if CustomThemeEditorDialog(self.p).exec():
            self.themes = self._load_all()
            self._rebuild()

    def _pick(self, slug):
        self.p.load_skin(slug)
        self._rebuild()

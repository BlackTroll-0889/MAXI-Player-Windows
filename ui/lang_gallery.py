from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QScrollArea, QWidget, QGridLayout, QLabel, QFrame
)
from PyQt6.QtCore import Qt

class LanguageGalleryDialog(QDialog):
    def __init__(self, parent_player):
        super().__init__(parent_player)
        self.p = parent_player
        self.setWindowTitle("🌐 Вибір мови / Select Language")
        self.resize(520, 420)
        self.langs = list(self.p.LANGS.items())

        root = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍 Пошук мови / Search language...")
        self.search.textChanged.connect(self._rebuild)
        root.addWidget(self.search)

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
        ok = QPushButton("✅ Готово / OK")
        ok.clicked.connect(self.accept)
        bot.addWidget(ok)
        root.addLayout(bot)
        self._rebuild()

    def _rebuild(self):
        while self.grid.count():
            it = self.grid.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        q = self.search.text().strip().lower()
        cur = self.p.cfg.get("lang", "UA")
        ac = getattr(self.p, "accent", "#ff8800")
        n = 0
        for code, info in self.langs:
            name = info[0] if isinstance(info, (list, tuple)) else str(info)
            if q and q not in name.lower() and q not in code.lower():
                continue
            is_act = (code == cur)
            bdr = f"2px solid {ac}" if is_act else "1px solid #444"
            card = QPushButton(f"{name}" + ("  ✓" if is_act else ""))
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setFixedHeight(48)
            card.setStyleSheet(
                f"QPushButton{{border:{bdr};border-radius:8px;text-align:left;padding:6px 12px;font-size:13px;font-weight:bold;}}"
                f"QPushButton:hover{{border:2px solid {ac};}}"
            )
            card.clicked.connect(lambda _, c=code: self._pick(c))
            self.grid.addWidget(card, n // 2, n % 2)
            n += 1
        self.lbl.setText(f"Доступно мов: {n} із {len(self.langs)}")

    def _pick(self, code):
        self.p.set_lang(code)
        self._rebuild()

from PyQt6.QtWidgets import QDialog, QVBoxLayout, QListWidget, QListWidgetItem, QPushButton, QLabel

STATIONS = [
    ("🇺🇦 NRJ Ukraine (Радіо Енержі — 128k)", "http://radiogroup.com.ua"),
    ("🇺🇦 NRJ Ukraine (Радіо Енержі — HQ 320k)", "http://radiogroup.com.ua"),
    ("🇺🇦 Happy Radio (Хепі Радіо)", "https://happyradioua.com"),
    ("🇺🇦 Українське Радіо (Суспільне)", "http://nrcu.gov.ua"),
    ("🇺🇦 Радіо Промінь (Українська музика)", "http://nrcu.gov.ua"),
    ("🇺🇦 Радіо Культура", "http://nrcu.gov.ua"),
    ("🎧 SomaFM — Groove Salad (Ambient / Chill)", "http://somafm.com"),
    ("🌆 SomaFM — DEF CON Radio (Cyberpunk)", "http://somafm.com"),
    ("🎸 SomaFM — Metal Detector (Heavy / Rock)", "http://somafm.com"),
    ("🎹 SomaFM — Fluid (Lo-Fi / Hip-Hop)", "http://somafm.com"),
    ("⚡ Bassdrive — Drum & Bass Worldwide", "http://bassdrive.co"),
]

class RadioCatalogDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.selected = None
        self.setWindowTitle("📡 Каталог радіостанцій MAXI Player")
        self.setFixedSize(430, 330)
        l = QVBoxLayout(self)
        l.addWidget(QLabel("Оберіть станцію (подвійний клік — додати в плейлист):"))
        self.lw = QListWidget()
        for name, url in STATIONS:
            it = QListWidgetItem(name)
            it.setData(256, (name, url))
            self.lw.addItem(it)
        self.lw.itemDoubleClicked.connect(self._pick)
        l.addWidget(self.lw)
        btn = QPushButton("➕ Додати вибрану станцію в плейлист")
        btn.clicked.connect(self._pick)
        l.addWidget(btn)

    def _pick(self, _=None):
        if self.lw.currentItem():
            self.selected = self.lw.currentItem().data(256)
            self.accept()

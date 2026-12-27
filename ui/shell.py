from PyQt6.QtCore import pyqtSignal
import sys
import os, json, random
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QSlider, QTabWidget, QListWidget, QFileDialog, QListWidgetItem, QFrame,
    QLineEdit, QInputDialog, QComboBox, QSystemTrayIcon, QMenu, QMessageBox,
    QDialog, QCheckBox, QFormLayout, QSizePolicy
)
from PyQt6.QtCore import Qt, QPoint, QTimer
from PyQt6.QtGui import QPalette, QColor, QIcon, QKeySequence, QShortcut, QColor
from core.engine import MpvCore
from core.mpris import MediaBridge
from ui.visualizer import SpectrumWidget
from ui.marquee import MarqueeLabel
from ui.converter import AudioConverterDialog
from ui.extras import extract_cover, export_m3u, import_m3u
from ui.radio_catalog import RadioCatalogDialog
from ui.pro_features import LyricsDialog, BookmarksDialog, parse_cue
import subprocess
import time

PRESETS = {
    "Flat (Рівний)": [0] * 10,
    "💥 БАХ-БАХ (Subwoofer Extreme)": [12, 11, 9, 5, -2, -2, 2, 5, 8, 10],
    "🔊 Mega Bass (Важкий бас)": [10, 9, 7, 3, 0, -1, 0, 2, 3, 4],
    "⚡ Full Bass & Treble": [7, 6, 3, -2, -3, -1, 2, 5, 7, 8],
    "🎧 Club / House": [6, 5, 2, 0, 0, -1, 1, 3, 5, 6],
    "🚀 Techno / Rave": [8, 7, 4, 0, -2, 0, 2, 4, 6, 7],
    "⚡ Drum & Bass": [9, 8, 5, 1, -2, 0, 2, 5, 7, 8],
    "🌀 Dubstep / Trap": [11, 9, 6, 1, -3, -1, 1, 4, 6, 7],
    "🌌 Trance": [6, 5, 2, -1, 0, 2, 4, 5, 6, 7],
    "🎤 Hip-Hop / Rap": [7, 6, 3, 1, -1, -1, 1, 2, 4, 5],
    "🎸 Rock": [5, 4, 2, -1, -2, 0, 2, 4, 5, 5],
    "🤘 Heavy Metal": [6, 5, 2, -2, -3, 0, 3, 5, 6, 6],
    "🎵 Pop": [-1, 1, 3, 4, 3, 0, -1, -1, 1, 2],
    "💃 Dance": [6, 4, 2, 0, 0, -2, -2, 0, 4, 5],
    "🎷 Jazz": [3, 2, 1, 2, -1, -1, 0, 2, 3, 4],
    "🎻 Classical": [0, 0, 0, 0, 0, 0, -2, -2, -2, -4],
    "🎶 Blues": [3, 3, 2, 1, -1, 0, 1, 2, 2, 3],
    "🌴 Reggae": [5, 4, 1, -2, 0, 2, 3, 2, 1, 1],
    "🎙️ Vocal (Голос)": [-2, -1, 0, 3, 5, 5, 4, 1, 0, -1],
    "🪕 Acoustic": [3, 2, 1, 1, 2, 1, 2, 3, 4, 3],
}

class PlaylistHandle(QLabel):
    def __init__(self, target_list, main_win):
        super().__init__("═══ ↕ ═══")
        self.t, self.w, self._y = target_list, main_win, None
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(16)
        self.setCursor(Qt.CursorShape.SizeVerCursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._y = e.globalPosition().toPoint().y()
            self._h = self.t.height()

    def mouseMoveEvent(self, e):
        if self._y is not None and (e.buttons() & Qt.MouseButton.LeftButton):
            dy = e.globalPosition().toPoint().y() - self._y
            self.t.setFixedHeight(max(0, min(750, self._h + dy)))
            self.w.adjustSize()

    def mouseReleaseEvent(self, e):
        self._y = None

class SettingsDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.p = parent
        self.setWindowTitle("Налаштування MAXI Player")
        self.setFixedSize(380, 310)
        layout = QVBoxLayout(self)
        tabs = QTabWidget()

        t1 = QWidget(); f1 = QFormLayout(t1)
        self.cb_tray = QCheckBox("Згортати в трей при закритті (X)")
        self.cb_tray.setChecked(self.p.cfg.get("close_to_tray", False))
        self.cb_auto = QCheckBox("Продовжувати останній трек при старті")
        self.cb_auto.setChecked(self.p.cfg.get("autoplay", False))
        self.cb_top = QCheckBox("Поверх усіх вікон")
        self.cb_top.setChecked(bool(self.p.windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
        f1.addRow(self.cb_tray); f1.addRow(self.cb_auto); f1.addRow(self.cb_top)
        tabs.addTab(t1, "Загальні")

        t2 = QWidget(); f2 = QFormLayout(t2)
        self.cb_ao = QComboBox(); self.cb_ao.addItems(["auto", "pipewire", "pulse", "alsa"])
        self.cb_ao.setCurrentText(self.p.cfg.get("ao", "auto"))
        self.cb_norm = QCheckBox("Нормалізація гучності (Auto-Gain)")
        self.cb_norm.setChecked(self.p.cfg.get("normalize", False))
        f2.addRow("Аудіовихід:", self.cb_ao); f2.addRow(self.cb_norm)
        tabs.addTab(t2, "Звук")

        t3 = QWidget(); f3 = QFormLayout(t3)
        self.cb_skin = QComboBox()
        td = os.path.join(self.p.base_dir, "themes")
        if os.path.isdir(td):
            self.cb_skin.addItems([f[:-5] for f in sorted(os.listdir(td)) if f.endswith(".json")])
        self.cb_skin.setCurrentText(self.p.cfg.get("skin", "dark_orange"))
        self.cb_skin.currentTextChanged.connect(self.p.load_skin)
        f3.addRow("Тема (Скін):", self.cb_skin)
        tabs.addTab(t3, "Вигляд")

        layout.addWidget(tabs)
        b_ok = QPushButton("Зберегти"); b_ok.clicked.connect(self.save)
        layout.addWidget(b_ok)

    def save(self):
        self.p.cfg["close_to_tray"] = self.cb_tray.isChecked()
        self.p.cfg["autoplay"] = self.cb_auto.isChecked()
        self.p.cfg["ao"] = self.cb_ao.currentText()
        self.p.cfg["normalize"] = self.cb_norm.isChecked()
        self.p.cfg["skin"] = self.cb_skin.currentText()
        if self.p.cfg["ao"] != "auto": self.p.core.set("ao", self.p.cfg["ao"])
        self.p.update_dsp()
        if bool(self.p.windowFlags() & Qt.WindowType.WindowStaysOnTopHint) != self.cb_top.isChecked():
            self.p.toggle_ontop()
        self.p.save_state(); self.accept()

class HoverBox(QFrame):
    def __init__(self, on_enter, on_leave):
        super().__init__()
        self._on_enter, self._on_leave = on_enter, on_leave
    def enterEvent(self, e):
        self._on_enter()
        super().enterEvent(e)
    def leaveEvent(self, e):
        self._on_leave()
        super().leaveEvent(e)

class ThemeTabBar(QWidget):
    currentChanged = pyqtSignal(int)
    tabCloseRequested = pyqtSignal(int)
    def __init__(self, parent=None):
        super().__init__(parent)
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(3)
        self._tabs = []
        self._cur = 0
        self._close_color = "#111111"
    def addTab(self, *args):
        self._tabs.append(args[-1])
        self._rebuild()
        return len(self._tabs) - 1
    def count(self): return len(self._tabs)
    def currentIndex(self): return self._cur
    def tabText(self, i): return self._tabs[i] if 0 <= i < len(self._tabs) else ""
    def setTabText(self, i, text):
        if 0 <= i < len(self._tabs):
            self._tabs[i] = text
            self._rebuild()
    def removeTab(self, i):
        if 0 <= i < len(self._tabs):
            self._tabs.pop(i)
            self._cur = max(0, min(self._cur, len(self._tabs) - 1))
            self._rebuild()
    def setCurrentIndex(self, i):
        if 0 <= i < len(self._tabs):
            self._cur = i
            self._rebuild()
            self.currentChanged.emit(i)
    def setTabsClosable(self, _): pass
    def setDocumentMode(self, _): pass
    def tabBar(self): return self
    def setDrawBase(self, _): pass
    def _rebuild(self):
        while self._lay.count():
            it = self._lay.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        for i, title in enumerate(self._tabs):
            row = QHBoxLayout(); row.setContentsMargins(0, 0, 0, 0); row.setSpacing(0)
            b = QPushButton(f"{title}   ✕")
            b.setCheckable(True)
            b.setChecked(i == self._cur)
            b.setToolTip("ЛКМ — відкрити вкладку | СКМ або ПКМ — закрити вкладку")
            b.clicked.connect(lambda _, idx=i: self.setCurrentIndex(idx))
            b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda _, idx=i: self.tabCloseRequested.emit(idx))
            self._lay.addWidget(b)
        self._lay.addStretch(1)

class CustomAimpShell(QWidget):
    def __init__(self, theme_path):
        super().__init__()
        self.base_dir = getattr(sys, '_MEIPASS', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.state_file = os.path.expanduser("~/.config/my_aimp_state.json")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setWindowTitle("MAXI Player")
        self.setAcceptDrops(True)
        self.setFixedWidth(560)
        self._drag = QPoint()
        self.core = MpvCore()
        self.playlists = {"Основний": []}
        self.queue = []
        self.rep_mode = 1  # 0: без повтору, 1: повтор списку, 2: повтор 1 пісні
        self.cur_tab, self.cur_idx, self.sleep_ticks = "Основний", -1, 0
        self.ab_a = self.ab_b = None
        self.is_shade = False
        self.user_stopped = False
        self.bookmarks = []
        self.accent = "#ff8800"
        self.cfg = {"skin": "dark_orange", "ao": "auto", "close_to_tray": False, "autoplay": False, "normalize": False}
        self._build_ui()
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self.toggle_p)
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self, self.del_selected)
        QShortcut(QKeySequence("Q"), self, self.toggle_queue_selected)
        QShortcut(QKeySequence("Ctrl+Q"), self, self.clear_queue)
        QShortcut(QKeySequence(Qt.Key.Key_MediaPlay), self, self.toggle_p)
        QShortcut(QKeySequence(Qt.Key.Key_MediaTogglePlayPause), self, self.toggle_p)
        QShortcut(QKeySequence(Qt.Key.Key_MediaNext), self, self.next_t)
        QShortcut(QKeySequence(Qt.Key.Key_MediaPrevious), self, self.prev_t)
        QShortcut(QKeySequence(Qt.Key.Key_MediaStop), self, self.stop_t)
        self.mpris = MediaBridge(self)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(6)

        hdr = QHBoxLayout()
        self.btn_menu = QPushButton("☰ Меню")
        self._build_menu()
        hdr.addWidget(self.btn_menu)
        self.lbl_logo = QLabel("⚡ MAXI Player")
        hdr.addWidget(self.lbl_logo)
        hdr.addStretch()
        for t, tip, fn in [("◫", "Міні-режим (згорнути в смужку)", self.toggle_shade), ("⚙", "Налаштування", lambda: SettingsDialog(self).exec()), ("⌖", "Поверх вікон", self.toggle_ontop), ("⏾", "Таймер сну", self.set_sleep), ("ℹ", "Теги ID3", self.show_tags), ("👥", "Про нас — Black Troll AI", self.show_about_us), ("—", "У трей", self.hide), ("✕", "Вихід", self.on_close)]:
            b = QPushButton(t); b.setToolTip(tip); b.setFixedSize(22, 20); b.clicked.connect(fn)
            if t == "⌖": self.btn_top = b; b.setCheckable(True)
            hdr.addWidget(b)
        root.addLayout(hdr)

        box = HoverBox(lambda: (self._cover_timer.stop(), self.lbl_cover.setVisible(True)), lambda: self.lbl_cover.setVisible(False)); box.setObjectName("box"); box.setFixedHeight(118)
        box_h = QHBoxLayout(box); box_h.setContentsMargins(6, 5, 6, 5); box_h.setSpacing(6)
        self.lbl_cover = QLabel(); self.lbl_cover.setFixedSize(76, 76); self.lbl_cover.setStyleSheet("border: 1px solid #333; border-radius: 5px;")
        self.lbl_cover.setVisible(False)
        self._cover_timer = QTimer(self); self._cover_timer.setSingleShot(True)
        self._cover_timer.timeout.connect(lambda: self.lbl_cover.setVisible(False))
        
        
        box_h.addWidget(self.lbl_cover)
        bl = QVBoxLayout(); bl.setContentsMargins(0, 0, 0, 0); box_h.addLayout(bl, 1)
        r1 = QHBoxLayout()
        self.lbl_track = MarqueeLabel("Оберіть пісню зі списку нижче або додайте папку")
        self.lbl_track.setMinimumHeight(22)
        self.lbl_time = QLabel("00:00 / 00:00")
        self.lbl_time.setStyleSheet("font-size: 14px; font-weight: bold;")
        r1.addWidget(self.lbl_track, 1); r1.addWidget(self.lbl_time)
        bl.addLayout(r1)
        self.lbl_info = QLabel("Формат: -- | Бітрейт: -- | Темп: 100% | Баланс: 0%")
        bl.addWidget(self.lbl_info)
        self.spec = SpectrumWidget(); bl.addWidget(self.spec)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.sliderReleased.connect(lambda: self.core.set("time-pos", self.seek.value()))
        bl.addWidget(self.seek)
        root.addWidget(box)

        ctrl = QHBoxLayout(); ctrl.setSpacing(3)
        tips_ctrl = {
            "⏮": "Попередній трек (повернутися назад)",
            "▶/⏸": "Відтворити або поставити на паузу (Пробіл)",
            "⏹": "Зупинити відтворення з плавним затуханням",
            "⏭": "Наступний трек"
        }
        for t, fn in [("⏮", self.prev_t), ("▶/⏸", self.toggle_p), ("⏹", self.stop_t), ("⏭", self.next_t)]:
            b = QPushButton(t); b.setToolTip(tips_ctrl[t]); b.clicked.connect(fn); ctrl.addWidget(b)
            if t == "⏭": self.btn_next = b
        self.btn_shuf = QPushButton("⇄"); self.btn_shuf.setCheckable(True)
        self.btn_rep = QPushButton("↻ Список")
        self.btn_rep.setCheckable(True)
        self.btn_rep.setChecked(True)
        self.btn_rep.clicked.connect(self.cycle_repeat)
        self.btn_ab = QPushButton("A-B"); self.btn_ab.clicked.connect(self.toggle_ab)
        self.btn_eq = QPushButton("EQ / DSP"); self.btn_eq.setCheckable(True)
        self.btn_eq.toggled.connect(lambda c: (self.eq_box.setVisible(c), self.adjustSize()))
        self.btn_rec = QPushButton("● REC"); self.btn_rec.setCheckable(True); self.btn_rec.setToolTip("Записати потік/радіо у файл"); self.btn_rec.toggled.connect(self.toggle_rec); ctrl.addWidget(self.btn_rec)
        
        ctrl.addWidget(self.btn_shuf); ctrl.addWidget(self.btn_rep); ctrl.addWidget(self.btn_ab); ctrl.addWidget(self.btn_eq)
        self.vol = QSlider(Qt.Orientation.Horizontal); self.vol.setRange(0, 100); self.vol.setValue(80); self.vol.setFixedWidth(65)
        self.vol.valueChanged.connect(lambda v: self.core.set("volume", v)); ctrl.addWidget(self.vol)
        self.btn_shuf.setToolTip("Випадковий порядок відтворення (Shuffle)")
        self.btn_rep.setToolTip("Режим повтору: Список → 1 трек → Вимкнено")
        self.btn_ab.setToolTip("Повтор відрізка A-B: 1-й клік — старт A, 2-й — кінець B, 3-й — скинути")
        self.btn_eq.setToolTip("Відкрити або сховати 10-смуговий еквалайзер, Бас та Ехо")
        self.vol.setToolTip("Регулятор гучності (0% – 100%)")
        self.seek.setToolTip("Перемотування треку (потягніть повзунок)")
        self.btn_menu.setToolTip("Головне меню: теми, радіо, YouTube, плейлисти, налаштування")
        root.addLayout(ctrl)

        self.eq_box = QFrame(); self.eq_box.setObjectName("box"); self.eq_box.setVisible(False)
        eql = QVBoxLayout(self.eq_box); eh = QHBoxLayout()
        eh.addWidget(QLabel("Пресет:")); self.cb_pre = QComboBox(); self.cb_pre.addItems(PRESETS.keys())
        self.cb_pre.currentTextChanged.connect(self.apply_preset); eh.addWidget(self.cb_pre)
        b_save_pre = QPushButton("💾 Свій")
        b_save_pre.setToolTip("Зберегти поточні налаштування еквалайзера як власний пресет")
        b_save_pre.clicked.connect(self.save_custom_preset)
        eh.addWidget(b_save_pre)
        eh.addWidget(QLabel("Баланс:")); self.sl_bal = QSlider(Qt.Orientation.Horizontal); self.sl_bal.setRange(-100, 100); self.sl_bal.setFixedWidth(60)
        self.sl_bal.valueChanged.connect(self.update_dsp); eh.addWidget(self.sl_bal)
        eh.addWidget(QLabel("Темп:")); self.sl_spd = QSlider(Qt.Orientation.Horizontal); self.sl_spd.setRange(50, 150); self.sl_spd.setValue(100); self.sl_spd.setFixedWidth(60)
        self.sl_spd.valueChanged.connect(lambda v: self.core.set("speed", f"{v/100:.2f}")); eh.addWidget(self.sl_spd)
        eh.addWidget(QLabel("Бас:")); self.sl_bass = QSlider(Qt.Orientation.Horizontal); self.sl_bass.setRange(0, 15); self.sl_bass.setFixedWidth(45); self.sl_bass.valueChanged.connect(self.update_dsp); eh.addWidget(self.sl_bass)
        eh.addWidget(QLabel("Ехо:")); self.sl_rev = QSlider(Qt.Orientation.Horizontal); self.sl_rev.setRange(0, 120); self.sl_rev.setFixedWidth(45); self.sl_rev.valueChanged.connect(self.update_dsp); eh.addWidget(self.sl_rev)
        br = QPushButton("Скинути"); br.clicked.connect(self.reset_dsp); eh.addWidget(br)
        eql.addLayout(eh); tone = QHBoxLayout()
        tone.addWidget(QLabel("Низькі (Low):"))
        self.sl_low = QSlider(Qt.Orientation.Horizontal); self.sl_low.setRange(-12, 15); self.sl_low.setValue(0)
        self.sl_low.valueChanged.connect(self.update_dsp); tone.addWidget(self.sl_low)
        tone.addWidget(QLabel("Високі (High):"))
        self.sl_high = QSlider(Qt.Orientation.Horizontal); self.sl_high.setRange(-12, 15); self.sl_high.setValue(0)
        self.sl_high.valueChanged.connect(self.update_dsp); tone.addWidget(self.sl_high)
        eql.addLayout(tone)
        bands = QHBoxLayout(); self.eq_sliders = []
        for f in ["31", "62", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"]:
            c = QVBoxLayout(); s = QSlider(Qt.Orientation.Vertical); s.setRange(-12, 12); s.setFixedHeight(65); s.valueChanged.connect(self.update_dsp)
            l = QLabel(f); l.setAlignment(Qt.AlignmentFlag.AlignCenter); c.addWidget(s, 0, Qt.AlignmentFlag.AlignHCenter); c.addWidget(l); bands.addLayout(c); self.eq_sliders.append(s)
        eql.addLayout(bands); root.addWidget(self.eq_box)



        self.tabs = ThemeTabBar(); self.tabs.setTabsClosable(True); self.tabs.setFixedHeight(32)
        self.tabs.tabCloseRequested.connect(self.close_tab); self.tabs.currentChanged.connect(self._tab_changed)
        root.addWidget(self.tabs)

        self.pl_view = QListWidget(); self.pl_view.setFixedHeight(260)
        self.pl_view.itemDoubleClicked.connect(lambda it: self.play_idx(it.data(Qt.ItemDataRole.UserRole)))
        self.pl_view.itemActivated.connect(lambda it: self.play_idx(it.data(Qt.ItemDataRole.UserRole)))
        self.pl_view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.pl_view.customContextMenuRequested.connect(self._pl_menu)
        self.pl_view.viewport().installEventFilter(self)
        root.addWidget(self.pl_view)
        self.pl_handle = PlaylistHandle(self.pl_view, self)
        root.addWidget(self.pl_handle)
        self.lbl_stats = QLabel("Треків: 0 | Розмір: 0.0 МБ | Черга: 0")
        self.lbl_stats.setStyleSheet("font-size: 11px; opacity: 0.8;")
        root.addWidget(self.lbl_stats)

        srow = QHBoxLayout(); srow.setSpacing(3)
        self.search = QLineEdit(); self.search.setPlaceholderText("🔍 Пошук у списку пісень...")
        self.search.textChanged.connect(self.refresh_list); srow.addWidget(self.search, 1)
        for t, fn in [("＋ Файли", self.add_files), ("▤ Папка", self.add_dir), ("◈ Радіо", self.add_radio), ("＋ Таб", self.new_tab), ("🎤 Текст", self.open_lyrics), ("✕", self.clear_tab)]:
            b = QPushButton(t); b.clicked.connect(fn); srow.addWidget(b)
        root.addLayout(srow)
        root.addLayout(srow)

        icon_p = os.path.expanduser("~/.local/share/icons/my-aimp.svg")
        icon = QIcon(icon_p) if os.path.exists(icon_p) else QIcon.fromTheme("multimedia-player")
        self.setWindowIcon(icon); self.tray = QSystemTrayIcon(icon, self); tm = QMenu()
        tm.addAction("Показати / Сховати", lambda: self.setVisible(not self.isVisible()))
        tm.addAction("Пауза / Пуск", self.toggle_p); tm.addAction("Наступний", self.next_t); tm.addAction("Вихід", self.quit_app)
        self.tray.setContextMenu(tm); self.tray.show()

        self.load_state(); self.load_skin(self.cfg.get("skin", "dark_orange"))
        self.timer = QTimer(self); self.timer.timeout.connect(self._tick); self.timer.start(350)

    def _build_menu(self):
        m = QMenu(self)
        m.addAction("📂 Додати файли...", self.add_files); m.addAction("📁 Додати папку...", self.add_dir)
        m.addAction("📡 Каталог радіостанцій...", self.open_radio_catalog)
        m.addAction("▶ YouTube / SoundCloud URL...", self.add_youtube)
        m.addAction("📻 Інтернет-радіо (URL)...", self.add_radio)
        m.addAction("🎤 Текст пісні (Lyrics)...", self.open_lyrics)
        m.addAction("🔖 Закладки (Bookmarks)...", self.open_bookmarks)
        m.addAction("💾 Зберегти плейлист (.m3u8)...", self.save_m3u)
        m.addAction("📂 Відкрити плейлист (.m3u8)...", self.load_m3u)
        ms = m.addMenu("🎨 Теми / Скіни")
        td = os.path.join(self.base_dir, "themes")
        if os.path.isdir(td):
            for f in sorted(os.listdir(td)):
                if f.endswith(".json"): sn = f[:-5]; ms.addAction(sn, lambda c=False, n=sn: self.load_skin(n))
        self.lang_menu = m.addMenu("🌐 Мова / Language")
        for _c, (_n, *_) in self.LANGS.items():
            self.lang_menu.addAction(_n, lambda chk=False, c=_c: self.set_lang(c))
        m.addAction("⚙️ Налаштування...", lambda: SettingsDialog(self).exec())
        m.addAction("🧹 Очистити список", self.clear_tab); m.addAction("❌ Вихід", self.quit_app)
        self.btn_menu.setMenu(m)
        m.addSeparator()

        m.addAction("👥 Про нас", self.show_about_us)

    def _pl_menu(self, pos):
        it = self.pl_view.itemAt(pos)
        if not it: return
        self.pl_view.setCurrentItem(it)
        m = QMenu(self)
        idx = it.data(Qt.ItemDataRole.UserRole)
        m.addAction("▶ Відтворити зараз", lambda: self.play_idx(idx))
        m.addAction("🔢 Промаркувати / зняти номер у черзі (Q)", lambda: self.toggle_queue_idx(idx))
        if self.queue: m.addAction("🧹 Скинути всі номери черги (Ctrl+Q)", self.clear_queue)
        m.addAction("🗑️ Видалити зі списку (Del)", self.del_selected)
        m.addAction("ℹ️ Теги ID3", self.show_tags)
        m.addAction("✏️ Редагувати назву / теги...", lambda: self.edit_track(idx))
        m.addAction("🔄 Конвертувати формат (MP3/FLAC)...", lambda: AudioConverterDialog(self.playlists[self.cur_tab][it.data(Qt.ItemDataRole.UserRole)]["uri"], self).exec())
        m.addAction("🔤 Сортувати список А-Я", self.sort_pl)
        m.exec(self.pl_view.mapToGlobal(pos))

    def _tab_changed(self, i):
        if i >= 0: self.cur_tab = self.tabs.tabText(i).split(" (")[0]; self.refresh_list()

    def _create_tab(self, name):
        self.tabs.addTab(QWidget(), name)

    def refresh_list(self):
        idx = self.tabs.currentIndex()
        if idx < 0: return
        self.cur_tab = self.tabs.tabText(idx).split(" (")[0]
        q = self.search.text().lower().strip(); self.pl_view.clear()
        items = self.playlists.get(self.cur_tab, [])
        self.tabs.setTabText(idx, f"{self.cur_tab} ({len(items)})")
        total_mb = sum(os.path.getsize(x["uri"]) for x in items if os.path.isfile(x["uri"])) / (1024 * 1024)
        if hasattr(self, "btn_next"):
            if self.queue:
                self.btn_next.setToolTip(f"Далі за чергою [#1]: {self.queue[0]['title']}")
            elif self.btn_shuf.isChecked() and items:
                self.btn_next.setToolTip("Далі: випадковий трек зі списку")
            elif items and self.cur_idx >= 0:
                nxt_i = (self.cur_idx + 1) % len(items)
                if self.cur_idx + 1 < len(items) or self.rep_mode == 1:
                    self.btn_next.setToolTip(f"Далі гратиме: {items[nxt_i]['title']}")
                else:
                    self.btn_next.setToolTip("Кінець списку (повтор вимкнено)")
        if hasattr(self, "lbl_stats"): self.lbl_stats.setText(f"Треків: {len(items)} | Розмір: {total_mb:.1f} МБ | У черзі: {len(self.queue)}")
        for i, it in enumerate(items):
            if not q or q in it["title"].lower():
                q_uris = [x["uri"] for x in self.queue]
                q_tag = f"  ⬅ [#{q_uris.index(it['uri'])+1} У ЧЕРЗІ]" if it["uri"] in q_uris else ""
                li = QListWidgetItem(f"{'▶ ' if i == self.cur_idx else f'{i+1}. '}{it['title']}{q_tag}")
                li.setData(Qt.ItemDataRole.UserRole, i)
                if i == self.cur_idx: li.setForeground(QColor(self.accent))
                self.pl_view.addItem(li)

    def new_tab(self):
        name, ok = QInputDialog.getText(self, "Нова вкладка", "Назва:", text=f"Плейлист {self.tabs.count()+1}")
        if ok and name.strip(): self.playlists[name.strip()] = []; self._create_tab(name.strip()); self.tabs.setCurrentIndex(self.tabs.count() - 1)

    def _update_tab_close_btns(self, fg_color):
        pass

    def close_tab(self, idx):
        if self.tabs.count() > 1: self.playlists.pop(self.tabs.tabText(idx).split(" (")[0], None); self.tabs.removeTab(idx)

    def add_files(self):
        sd = os.path.expanduser("~/Музика") if os.path.exists(os.path.expanduser("~/Музика")) else os.path.expanduser("~")
        files, _ = QFileDialog.getOpenFileNames(self, "Аудіофайли", sd, "Audio & CUE (*.mp3 *.flac *.ogg *.wav *.m4a *.opus *.aac *.wma *.cue)", options=QFileDialog.Option.DontUseNativeDialog)
        for f in files:
            if f.lower().endswith(".cue"): self.playlists.setdefault(self.cur_tab, []).extend(parse_cue(f))
            else: self.playlists.setdefault(self.cur_tab, []).append({"title": os.path.basename(f), "uri": f})
        self.refresh_list()
        if files and self.cur_idx < 0: self.play_idx(0)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        if not e.mimeData().hasUrls():
            return
        exts = (".mp3", ".flac", ".ogg", ".wav", ".m4a", ".opus", ".aac", ".wma", ".webm")
        added = 0
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if not p or not os.path.exists(p):
                continue
            if os.path.isdir(p):
                for r, _, names in os.walk(p):
                    for n in sorted(names):
                        if n.lower().endswith(exts):
                            self.playlists.setdefault(self.cur_tab, []).append({"title": n, "uri": os.path.join(r, n)})
                            added += 1
            elif p.lower().endswith(".cue"):
                tracks = parse_cue(p)
                self.playlists.setdefault(self.cur_tab, []).extend(tracks)
                added += len(tracks)
            elif p.lower().endswith((".m3u8", ".m3u")):
                tracks = import_m3u(p)
                self.playlists.setdefault(self.cur_tab, []).extend(tracks)
                added += len(tracks)
            elif p.lower().endswith(exts):
                self.playlists.setdefault(self.cur_tab, []).append({"title": os.path.basename(p), "uri": p})
                added += 1
        if added:
            self.refresh_list()
            if self.cur_idx < 0:
                self.play_idx(0)
        e.acceptProposedAction()
    def add_dir(self):
        sd = os.path.expanduser("~/Музика") if os.path.exists(os.path.expanduser("~/Музика")) else os.path.expanduser("~")
        d = QFileDialog.getExistingDirectory(self, "Папка з музикою", sd, QFileDialog.Option.ShowDirsOnly | QFileDialog.Option.DontUseNativeDialog)
        if not d: return
        exts = (".mp3", ".flac", ".ogg", ".wav", ".m4a", ".opus", ".aac", ".wma", ".webm")
        added = 0
        for r, _, names in os.walk(d):
            for n in sorted(names):
                if n.lower().endswith(exts): self.playlists.setdefault(self.cur_tab, []).append({"title": n, "uri": os.path.join(r, n)}); added += 1
        self.refresh_list()
        if added and self.cur_idx < 0: self.play_idx(0)

    def toggle_shade(self):
        self.is_shade = not self.is_shade
        for w in [self.eq_box, self.search, self.tabs, self.pl_view, self.pl_handle, self.lbl_stats]:
            w.setVisible(not self.is_shade)
        if self.is_shade: self.eq_box.setVisible(False)
        self.adjustSize()

    def open_radio_catalog(self):
        dlg = RadioCatalogDialog(self)
        if dlg.exec() and dlg.selected:
            name, url = dlg.selected
            self.playlists.setdefault(self.cur_tab, []).append({"title": name, "uri": url})
            self.refresh_list()
            if self.cur_idx < 0: self.play_idx(len(self.playlists[self.cur_tab]) - 1)

    def add_radio(self):
        url, ok = QInputDialog.getText(self, "Інтернет-радіо", "URL потоку:")
        if ok and url.strip(): self.playlists.setdefault(self.cur_tab, []).append({"title": f"📻 {url.strip()}", "uri": url.strip()}); self.refresh_list()

    def sort_pl(self):
        self.playlists[self.cur_tab].sort(key=lambda x: x["title"].lower())
        self.refresh_list()

    def del_selected(self):
        if self.pl_view.currentItem():
            i = self.pl_view.currentItem().data(Qt.ItemDataRole.UserRole); self.playlists[self.cur_tab].pop(i)
            if i == self.cur_idx: self.cur_idx = -1
            elif i < self.cur_idx: self.cur_idx -= 1
            self.refresh_list()

    def clear_tab(self):
        self.stop_t(); self.cur_idx = -1; self.playlists[self.cur_tab] = []; self.refresh_list()

    def play_idx(self, idx):
        try:
            self._play_idx_safe(idx)
        except Exception as e:
            print("Помилка відтворення:", e)

    def _play_idx_safe(self, idx):
        items = self.playlists.get(self.cur_tab, [])
        if 0 <= idx < len(items):
            self.cur_idx = idx; self.ab_a = self.ab_b = None; self.btn_ab.setText("A-B")
            p = items[idx]["uri"].replace('"', '\\"')
            self.user_stopped = False; self.core.cmd(f'loadfile "{p}" replace'); self.core.set("pause", "no")
            if "start" in items[idx]: QTimer.singleShot(250, lambda st=items[idx]["start"]: self.core.set("time-pos", st))
            self.tray.showMessage("MAXI Player", "▶ Зараз грає: " + items[idx]["title"], self.tray.icon(), 3000)
            self.lbl_track.setText(items[idx]["title"]); self.tray.setToolTip(f"MAXI Player: {items[idx]['title']}"); self.lbl_cover.setPixmap(extract_cover(items[idx]["uri"], self.accent)); self.lbl_cover.setVisible(True); (self._cover_timer.start(3500) if hasattr(self, "_cover_timer") else None); self.spec.set_active(True); self.refresh_list()

    def toggle_p(self):
        if self.cur_idx < 0 and self.playlists.get(self.cur_tab):
            self.play_idx(0)
            return
        p = self.core.get("pause")
        paused = p is True or p == "yes"
        self.core.set("pause", False if paused else True)
        self.spec.set_active(paused)

    def _fade_out(self):
        v = self.vol.value()
        for step in range(v, -1, -max(1, v // 6)):
            self.core.set("volume", step)
            time.sleep(0.025)
        self.core.set("volume", v)

    def stop_t(self):
        self.user_stopped = True
        self._fade_out()
        self.core.cmd("stop"); self.spec.set_active(False); self.lbl_time.setText("00:00 / 00:00"); self.seek.setValue(0)

    def cycle_repeat(self):
        self.rep_mode = (self.rep_mode + 1) % 3
        labels = ["↻ Вимк", "↻ Список", "↻ 1 трек"]
        self.btn_rep.setText(labels[self.rep_mode])
        self.btn_rep.setChecked(self.rep_mode > 0)

    def shuffle_list(self):
        items = self.playlists.get(self.cur_tab, [])
        if len(items) > 1:
            random.shuffle(items)
            self.cur_idx = -1
            self.refresh_list()

    def eventFilter(self, obj, e):
        if obj is self.pl_view.viewport() and e.type() == e.Type.MouseButtonPress and e.button() == Qt.MouseButton.MiddleButton:
            it = self.pl_view.itemAt(e.position().toPoint())
            if it:
                self.toggle_queue_idx(it.data(Qt.ItemDataRole.UserRole))
                return True
        return super().eventFilter(obj, e)

    def toggle_queue_selected(self):
        if self.pl_view.currentItem():
            self.toggle_queue_idx(self.pl_view.currentItem().data(Qt.ItemDataRole.UserRole))

    def toggle_queue_idx(self, idx):
        items = self.playlists.get(self.cur_tab, [])
        if 0 <= idx < len(items):
            tr = items[idx]
            existing = [i for i, x in enumerate(self.queue) if x["uri"] == tr["uri"]]
            if existing:
                self.queue.pop(existing[0])
            else:
                self.queue.append(tr)
            self.refresh_list()

    def clear_queue(self):
        self.queue.clear()
        self.refresh_list()

    def add_to_queue(self, idx):
        items = self.playlists.get(self.cur_tab, [])
        if 0 <= idx < len(items):
            self.queue.append(items[idx])
            self.refresh_list()

    def copy_to_tab(self, idx, target_tab):
        items = self.playlists.get(self.cur_tab, [])
        if 0 <= idx < len(items):
            self.playlists.setdefault(target_tab, []).append(dict(items[idx]))
            self.refresh_list()

    def next_t(self):
        if self.queue:
            nxt = self.queue.pop(0)
            p = nxt["uri"].replace('"', '\"')
            self.user_stopped = False; self.core.cmd(f'loadfile "{p}" replace'); self.core.set("pause", "no")
            self.lbl_track.setText(f"[Черга] {nxt['title']}"); self.spec.set_active(True); self.refresh_list()
            return
        items = self.playlists.get(self.cur_tab, [])
        if not items: return
        if self.btn_shuf.isChecked():
            self.play_idx(random.randrange(len(items)))
        elif self.cur_idx + 1 < len(items):
            self.play_idx(self.cur_idx + 1)
        elif self.rep_mode == 1:
            self.play_idx(0)
        else:
            self.stop_t()

    def prev_t(self):
        items = self.playlists.get(self.cur_tab, [])
        if items: self.play_idx((self.cur_idx - 1) % len(items))

    def toggle_ab(self):
        pos = self.core.get("time-pos")
        if not pos: return
        cur = float(pos)
        if self.ab_a is None: self.ab_a = cur; self.btn_ab.setText("A-?")
        elif self.ab_b is None and cur > self.ab_a + 0.5: self.ab_b = cur; self.btn_ab.setText("A-B ✓")
        else: self.ab_a = self.ab_b = None; self.btn_ab.setText("A-B")

    def toggle_ontop(self):
        on = bool(self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, not on); self.btn_top.setChecked(not on); self.show()

    def on_close(self):
        self.hide() if self.cfg.get("close_to_tray", False) else self.quit_app()

    def set_sleep(self):
        m, ok = QInputDialog.getInt(self, "Таймер сну", "Хвилин:", 15, 0, 240)
        if ok: self.sleep_ticks = int(m * 60 / 0.35)


    LANGS = {
        "UA": ("🇺🇦 Українська", "☰ Меню", "🔍 Пошук треку...", "🎛 Еквалайзер", "📻 Радіо", "➕ Додати", "📑 Списки", "🌐 Мова"),
        "EN": ("🇬🇧 English", "☰ Menu", "🔍 Search track...", "🎛 Equalizer", "📻 Radio", "➕ Add", "📑 Playlists", "🌐 Language"),
        "RO": ("🇷🇴 Română", "☰ Meniu", "🔍 Caută piesă...", "🎛 Egalizator", "📻 Radio", "➕ Adaugă", "📑 Liste", "🌐 Limbă"),
        "PL": ("🇵🇱 Polski", "☰ Menu", "🔍 Szukaj utworu...", "🎛 Korektor", "📻 Radio", "➕ Dodaj", "📑 Listy", "🌐 Język"),
        "DE": ("🇩🇪 Deutsch", "☰ Menü", "🔍 Titel suchen...", "🎛 Equalizer", "📻 Radio", "➕ Hinzufügen", "📑 Listen", "🌐 Sprache"),
        "FR": ("🇫🇷 Français", "☰ Menu", "🔍 Rechercher...", "🎛 Égaliseur", "📻 Radio", "➕ Ajouter", "📑 Listes", "🌐 Langue"),
        "ES": ("🇪🇸 Español", "☰ Menú", "🔍 Buscar pista...", "🎛 Ecualizador", "📻 Radio", "➕ Añadir", "📑 Listas", "🌐 Idioma"),
    }

    def set_lang(self, code):
        self.lang = code
        _, m_txt, s_txt, eq_txt, rad_txt, add_txt, pl_txt, l_lbl = self.LANGS.get(code, self.LANGS["UA"])
        self.btn_menu.setText(m_txt)
        if hasattr(self, "ed_search"): self.ed_search.setPlaceholderText(s_txt)
        if hasattr(self, "btn_eq"): self.btn_eq.setText(eq_txt)
        if hasattr(self, "btn_rad"): self.btn_rad.setText(rad_txt)
        if hasattr(self, "btn_add"): self.btn_add.setText(add_txt)
        if hasattr(self, "btn_pl"): self.btn_pl.setText(pl_txt)
        if hasattr(self, "lang_menu"): self.lang_menu.setTitle(l_lbl)

    def show_about_us(self):
        msg = (
            "⚡ MAXI Player — Black Troll AI Edition\n"
            "Реліз: v1.0 | Дата випуску: 23.12.2026\n\n"
            "🖤 Про нас — Black Troll AI:\n"
            "Ми — незалежна команда ентузіастів та ШІ-розробників Black Troll AI, "
            "яка створює швидкі, стильні та зручні нативні програми для Linux.\n\n"
            "💛 Чому важливі донати: Редактор та розробники працюють і розвивають "
            "проєкт виключно за ваші донати — це головне джерело нашої праці, "
            "натхнення та виходу нових безкоштовних оновлень.\n\n"
            "📧 Пошта: bastionsecc@proton.me\n"
            "💳 IBAN: UA653052990262066400945419489"
        )
        box = QMessageBox(self)
        box.setWindowTitle("Про нас — Black Troll AI")
        box.setText(msg)
        b_iban = box.addButton("💳 Скопіювати IBAN", QMessageBox.ButtonRole.ActionRole)
        b_mail = box.addButton("📋 Скопіювати пошту", QMessageBox.ButtonRole.ActionRole)
        box.addButton("Закрити", QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if box.clickedButton() == b_iban:
            QApplication.clipboard().setText("UA653052990262066400945419489")
        elif box.clickedButton() == b_mail:
            QApplication.clipboard().setText("bastionsecc@proton.me")

    def show_tags(self):
        meta = self.core.get_metadata()
        QMessageBox.information(self, "Теги ID3", "\n".join(f"{k}: {v}" for k, v in meta.items()) if meta else "Теги відсутні.")

    def apply_preset(self, name):
        vals = PRESETS.get(name, [0]*10)
        for sl, v in zip(self.eq_sliders, vals):
            sl.blockSignals(True); sl.setValue(v); sl.blockSignals(False)
        if "БАХ-БАХ" in name:
            self.sl_bass.setValue(8)
            self.sl_low.setValue(6)
            self.sl_high.setValue(4)
        else:
            self.sl_bass.setValue(0)
            self.sl_low.setValue(0)
            self.sl_high.setValue(0)
        self.update_dsp()

    def save_custom_preset(self):
        name, ok = QInputDialog.getText(self, "Свій пресет еквалайзера", "Введіть назву вашого пресета:")
        if ok and name.strip():
            title = f"⭐ {name.strip()}"
            vals = [s.value() for s in self.eq_sliders]
            PRESETS[title] = vals
            self.cfg.setdefault("custom_presets", {})[title] = vals
            if self.cb_pre.findText(title) == -1:
                self.cb_pre.addItem(title)
            self.cb_pre.setCurrentText(title)
            self.save_state()

    def update_dsp(self):
        self.core.apply_dsp([s.value() for s in self.eq_sliders], self.sl_bal.value() / 100.0, self.cfg.get("normalize", False), self.sl_bass.value(), self.sl_rev.value())

    def reset_dsp(self):
        self.sl_bal.setValue(0); self.sl_spd.setValue(100); self.sl_bass.setValue(0); self.sl_rev.setValue(0); self.cb_pre.setCurrentIndex(0); self.apply_preset(self.cb_pre.currentText())

    def load_skin(self, name):
        path = os.path.join(self.base_dir, "themes", f"{name}.json")
        if not os.path.exists(path): return
        self.cfg["skin"] = name
        t = json.load(open(path, encoding="utf-8"))
        ac, bd, btn = t["accent"], t.get("border", "#333"), t.get("btn_bg", "#20242b")
        self.accent = ac; self.spec.accent.setNamedColor(ac)
        self.lbl_logo.setStyleSheet(f"color: {ac}; font-weight: bold; font-size: 13px;")
        self.lbl_track.setStyleSheet(f"color: {ac}; font-weight: bold; font-size: 13px;")
        self._update_tab_close_btns(t.get("fg_btn", "#ffffff"))
        if self.cur_idx < 0: self.lbl_cover.setPixmap(extract_cover("", ac))
        self.pl_handle.setStyleSheet(f"color: {ac}; background: {t['bg_panel']}; border: 1px solid {bd}; border-radius: 3px; font-weight: bold;")
        self.pl_view.setStyleSheet(f"QListWidget {{ background: {t['bg_panel']}; color: {t['text_main']}; font-size: 13px; border: 1px solid {ac}; border-radius: 5px; }} QListWidget::item {{ padding: 7px 10px; border-bottom: 1px solid {bd}; }} QListWidget::item:selected {{ background: {ac}; color: {'#ffffff' if name.startswith('white_') else '#000000'}; font-weight: bold; }}")
        self.setStyleSheet(f"QWidget {{ background: {t['bg_main']}; color: {t['text_main']}; font-family: sans-serif; font-size: 12px; }} QFrame#box {{ background: {t['bg_panel']}; border: 1px solid {bd}; border-radius: 7px; }} QPushButton, QComboBox, QLineEdit {{ background: {btn}; color: {'#111111' if name.startswith('white_') else '#ffffff'}; border: 1px solid {bd}; border-radius: 4px; padding: 2px 5px; font-size: 10px; font-weight: bold; min-height: 18px; }} QToolTip {{ background: {t['bg_panel']}; color: {ac}; border: 1px solid {ac}; padding: 4px 7px; font-size: 11px; font-weight: bold; }} QPushButton:hover, QPushButton:checked {{ background: {ac}; color: {'#ffffff' if name.startswith('white_') else '#000000'}; border: 1px solid {ac}; }}")
        self.refresh_list()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton: self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.MouseButton.LeftButton: self.move(e.globalPosition().toPoint() - self._drag)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls(): e.acceptProposedAction()

    def dropEvent(self, e):
        exts = (".mp3", ".flac", ".ogg", ".wav", ".m4a", ".opus", ".aac", ".wma")
        added = 0
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if os.path.isfile(p) and p.lower().endswith(exts): self.playlists.setdefault(self.cur_tab, []).append({"title": os.path.basename(p), "uri": p}); added += 1
            elif os.path.isdir(p):
                for r, _, names in os.walk(p):
                    for n in sorted(names):
                        if n.lower().endswith(exts): self.playlists.setdefault(self.cur_tab, []).append({"title": n, "uri": os.path.join(r, n)}); added += 1
        if added:
            self.refresh_list()
            if self.cur_idx < 0: self.play_idx(0)

    def _tick(self):
        if self.sleep_ticks > 0:
            self.sleep_ticks -= 1
            if self.sleep_ticks == 0: self.stop_t()
        pos, dur = self.core.get("time-pos"), self.core.get("duration")
        codec = (self.core.get("audio-codec-name") or "--").upper()
        rate = self.core.get("audio-params/samplerate") or "--"
        br = self.core.get("audio-bitrate")
        kbps = f"{int(float(br))//1000} kbps" if br else "-- kbps"
        if pos and dur:
            fpos = float(pos)
            if self.ab_a is not None and self.ab_b is not None and fpos >= self.ab_b: self.core.set("time-pos", self.ab_a)
            p, d = int(fpos), int(float(dur))
            self.lbl_time.setText(f"{p//60:02d}:{p%60:02d} / {d//60:02d}:{d%60:02d}")
            self.lbl_info.setText(f"{codec} | {kbps} | {rate} Hz | Темп: {self.sl_spd.value()}% | Баланс: {self.sl_bal.value()}%")
            if not self.seek.isSliderDown(): self.seek.setRange(0, max(1, d)); self.seek.setValue(p)
        elif self.core.get("idle-active") in (True, "yes") and self.cur_idx >= 0 and not self.user_stopped:
            self.play_idx(self.cur_idx) if self.rep_mode == 2 else self.next_t()

    def add_youtube(self):
        url, ok = QInputDialog.getText(self, "YouTube / SoundCloud", "Вставте посилання на відео або трек:")
        if ok and url.strip():
            self.playlists.setdefault(self.cur_tab, []).append({"title": f"▶ YT: {url.strip()}", "uri": url.strip()})
            self.refresh_list()
            self.play_idx(len(self.playlists[self.cur_tab]) - 1)

    def open_lyrics(self):
        if self.cur_idx >= 0:
            LyricsDialog(self.playlists[self.cur_tab][self.cur_idx]["title"], self).exec()

    def open_bookmarks(self):
        def add_bm():
            pos = self.core.get("time-pos")
            if pos and self.cur_idx >= 0:
                tr = self.playlists[self.cur_tab][self.cur_idx]
                self.bookmarks.append({"title": tr["title"], "uri": tr["uri"], "pos": float(pos), "tab": self.cur_tab, "idx": self.cur_idx})
        def jump_bm(bm):
            p = bm["uri"].replace('"', '\"')
            self.user_stopped = False; self.core.cmd(f'loadfile "{p}" replace'); self.core.set("pause", "no")
            self.lbl_track.setText(bm["title"]); self.spec.set_active(True)
            QTimer.singleShot(300, lambda: self.core.set("time-pos", bm["pos"]))
        def del_bm(i):
            self.bookmarks.pop(i)
        BookmarksDialog(self.bookmarks, jump_bm, add_bm, del_bm, self).exec()

    def save_m3u(self):
        p, _ = QFileDialog.getSaveFileName(self, "Зберегти плейлист", os.path.expanduser("~/playlist.m3u8"), "Playlist (*.m3u8 *.m3u)", options=QFileDialog.Option.DontUseNativeDialog)
        if p: export_m3u(p, self.playlists.get(self.cur_tab, []))

    def load_m3u(self):
        p, _ = QFileDialog.getOpenFileName(self, "Відкрити плейлист", os.path.expanduser("~"), "Playlist (*.m3u8 *.m3u)", options=QFileDialog.Option.DontUseNativeDialog)
        if p:
            tracks = import_m3u(p)
            self.playlists.setdefault(self.cur_tab, []).extend(tracks)
            self.refresh_list()

    def toggle_rec(self, checked):
        if checked and self.cur_idx >= 0:
            os.makedirs(os.path.expanduser("~/Музика/Записи_MAXI_Player"), exist_ok=True)
            out = os.path.expanduser(f"~/Музика/Записи_MAXI_Player/rec_{int(time.time())}.mp3").replace('"', '\"')
            self.core.set("stream-record", out)
            self.btn_rec.setText("⏹ REC...")
        else:
            self.core.set("stream-record", "")
            self.btn_rec.setChecked(False)
            self.btn_rec.setText("● REC")

    def edit_track(self, idx):
        items = self.playlists.get(self.cur_tab, [])
        if not (0 <= idx < len(items)): return
        new_name, ok = QInputDialog.getText(self, "Редактор назви", "Нова назва пісні:", text=items[idx]["title"])
        if ok and new_name.strip():
            items[idx]["title"] = new_name.strip()
            if idx == self.cur_idx: self.lbl_track.setText(new_name.strip())
            self.refresh_list()

    def load_state(self):
        last_idx = -1
        if os.path.exists(self.state_file):
            try:
                st = json.load(open(self.state_file, encoding="utf-8"))
                if isinstance(st.get("playlists"), dict) and st["playlists"]: self.playlists.update(st["playlists"])
                self.cfg.update(st.get("cfg", {}));
                for k, v in self.cfg.get("custom_presets", {}).items():
                    PRESETS[k] = v
                    if self.cb_pre.findText(k) == -1: self.cb_pre.addItem(k)
                self.bookmarks = st.get("bookmarks", []); self.vol.setValue(st.get("vol", 80))
                self.sl_bal.setValue(st.get("bal", 0)); self.sl_spd.setValue(st.get("spd", 100))
                for s_sl, v in zip(self.eq_sliders, st.get("eq", [0]*10)):
                    s_sl.blockSignals(True); s_sl.setValue(v); s_sl.blockSignals(False)
                self.update_dsp(); last_idx = st.get("last_idx", -1)
            except Exception: pass
        res_dirs = [getattr(sys, "_MEIPASS", ""), os.path.dirname(sys.executable), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
        for tab_title, fname in [("🇺🇦 Радіо Україна", "radio_ukraine.m3u8"), ("🌍 Радіо Світ", "radio_world.m3u8")]:
            if not self.playlists.get(tab_title):
                for d in res_dirs:
                    fp = os.path.join(d, fname) if d else ""
                    if fp and os.path.exists(fp):
                        tracks = import_m3u(fp)
                        if tracks:
                            self.playlists[tab_title] = tracks
                        break
        for name in self.playlists: self._create_tab(name)
        if self.tabs.count() > 0:
            self.cur_tab = self.tabs.tabText(0).split(" (")[0]
            self.refresh_list()
        if self.cfg.get("autoplay", False) and last_idx >= 0: self.play_idx(last_idx)


    def save_state(self):
        os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
        json.dump({"playlists": self.playlists, "vol": self.vol.value(), "bal": self.sl_bal.value(), "spd": self.sl_spd.value(), "eq": [s_sl.value() for s_sl in self.eq_sliders], "last_idx": self.cur_idx, "cfg": self.cfg}, open(self.state_file, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    def quit_app(self):
        self.save_state(); self.core.stop_proc(); QApplication.quit()

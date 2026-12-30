import re
from ui.row_dancer import PlaylistRowDancer
from PyQt6.QtCore import pyqtSignal
import sys
import os, json, random
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QSlider, QStyle, QStyleOptionSlider, QTabWidget, QListWidget, QFileDialog, QListWidgetItem, QFrame,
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

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if getattr(self, "_bg_label", None) and getattr(self, "_bg_raw_px", None):
            self._bg_label.setGeometry(0, 0, self.width(), self.height())
            self._bg_label.setPixmap(self._bg_raw_px.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
            self._bg_label.lower()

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



        layout.addWidget(tabs)
        b_ok = QPushButton("Зберегти"); b_ok.clicked.connect(self.save)
        layout.addWidget(b_ok)

    def save(self):
        self.p.cfg["close_to_tray"] = self.cb_tray.isChecked()
        self.p.cfg["autoplay"] = self.cb_auto.isChecked()
        self.p.cfg["ao"] = self.cb_ao.currentText()
        self.p.cfg["normalize"] = self.cb_norm.isChecked()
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

class ClickableSeekSlider(QSlider):
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            w = max(1, self.width() - 12)
            ratio = max(0.0, min(1.0, (e.position().x() - 6.0) / w))
            val = int(self.minimum() + ratio * (self.maximum() - self.minimum()))
            self.setValue(val)
            self.sliderReleased.emit()
            e.accept()
            return
        super().mousePressEvent(e)

class ClickSlider(QSlider):
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            opt = QStyleOptionSlider()
            self.initStyleOption(opt)
            gr = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderGroove, self)
            sr = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderHandle, self)
            if self.orientation() == Qt.Orientation.Horizontal:
                slider_length = sr.width()
                slider_min = gr.x()
                slider_max = gr.right() - slider_length + 1
                pos = e.position().toPoint().x() - slider_length // 2
            else:
                slider_length = sr.height()
                slider_min = gr.y()
                slider_max = gr.bottom() - slider_length + 1
                pos = e.position().toPoint().y() - slider_length // 2
            val = QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), pos - slider_min, slider_max - slider_min, opt.upsideDown)
            self.setValue(val)
            self.sliderMoved.emit(val)
            self.sliderReleased.emit()
            e.accept()
            return
        super().mousePressEvent(e)

class MaxiPlayerShell(QWidget):
    def __init__(self, theme_path):
        super().__init__()
        self.base_dir = getattr(sys, '_MEIPASS', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.state_file = os.path.expanduser("~/.config/maxi_player_state.json")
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
        QShortcut(QKeySequence("Q"), self.pl_view, self.toggle_queue_selected, context=Qt.ShortcutContext.WidgetShortcut)
        QShortcut(QKeySequence("Ctrl+Q"), self, self.clear_queue)
        QShortcut(QKeySequence(Qt.Key.Key_MediaPlay), self, self.toggle_p)
        QShortcut(QKeySequence(Qt.Key.Key_MediaTogglePlayPause), self, self.toggle_p)
        QShortcut(QKeySequence(Qt.Key.Key_MediaNext), self, self.next_t)
        QShortcut(QKeySequence(Qt.Key.Key_MediaPrevious), self, self.prev_t)
        QShortcut(QKeySequence(Qt.Key.Key_MediaStop), self, self.stop_t)
        QShortcut(QKeySequence("Ctrl+U"), self, self.open_universal_url)
        self.mpris = MediaBridge(self)
        from ui.pro_addons import CoverFetcher
        self.cover_fetcher = CoverFetcher(self)
        self.cover_fetcher.cover_ready.connect(self._on_online_cover)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(6)

        hdr = QHBoxLayout(); self.hdr_layout = hdr
        self.btn_menu = QPushButton("☰ Меню")
        self._build_menu()
        hdr.addWidget(self.btn_menu)
        self.lbl_app_ico = QLabel()
        self.lbl_app_ico.setFixedSize(20, 20)
        try:
            from ui.theme_icons import build_themed_app_icon
            self.lbl_app_ico.setPixmap(build_themed_app_icon(getattr(self, "accent", "#ff8800")).pixmap(20, 20))
        except Exception:
            pass
        hdr.addWidget(self.lbl_app_ico)
        self.lbl_logo = QLabel("⚡ MAXI Player")
        hdr.addWidget(self.lbl_logo)
        self.hdr_stretch = hdr.addStretch()
        self.hdr_btns = {}
        for t, tip, fn in [("◫", "Режим вікна (Повний / Без списку / Міні)", self.toggle_shade), ("⚙", "Налаштування", lambda: SettingsDialog(self).exec()), ("⌖", "Поверх вікон", self.toggle_ontop), ("⏾", "Таймер сну", self.set_sleep), ("ℹ", "Теги ID3", self.show_tags), ("👥", "Про нас — Black Troll AI", self.show_about_us), ("—", "У трей", self.hide), ("✕", "Вихід", self.on_close)]:
            b = QPushButton(t); b.setToolTip(tip); b.setFixedSize(22, 20); b.clicked.connect(fn)
            if t == "⌖": self.btn_top = b; b.setCheckable(True)
            self.hdr_btns[t] = b
            hdr.addWidget(b)
        root.addLayout(hdr)

        box = HoverBox(lambda: (self._cover_timer.stop(), self.lbl_cover.setVisible(True)), lambda: self.lbl_cover.setVisible(False)); box.setObjectName("box"); box.setFixedHeight(124)
        box_v = QVBoxLayout(box); box_v.setContentsMargins(6, 5, 6, 4); box_v.setSpacing(3)

        # 1. Верхні рядки (назва треку, час, бітрейт) — закріплені на всю ширину, ніколи не зсуваються
        self.r1_box = QWidget(); r1 = QHBoxLayout(self.r1_box); r1.setContentsMargins(0, 0, 0, 0)
        self.lbl_track = MarqueeLabel("Оберіть пісню зі списку нижче або додайте папку")
        self.lbl_track.setMinimumHeight(22)
        self.lbl_time = QLabel("00:00 / 00:00")
        self.lbl_time.setStyleSheet("font-size: 14px; font-weight: bold;")
        r1.addWidget(self.lbl_track, 1); r1.addWidget(self.lbl_time)
        box_v.addWidget(self.r1_box)

        self.lbl_info = QLabel("Формат: -- | Бітрейт: -- | Темп: 100% | Баланс: 0%")
        box_v.addWidget(self.lbl_info)

        # 2. Середній рядок: обкладинка альбому зліва + стовпці візуалізації справа (коли альбом згортається, стовпці розширюються на весь простір!)
        mid_h = QHBoxLayout(); mid_h.setContentsMargins(0, 0, 0, 0); mid_h.setSpacing(6)
        self.lbl_cover = QLabel(); self.lbl_cover.setFixedSize(44, 44); self.lbl_cover.setStyleSheet("border: 1px solid #333; border-radius: 4px;")
        self.lbl_cover.setVisible(False)
        self._cover_timer = QTimer(self); self._cover_timer.setSingleShot(True)
        self._cover_timer.timeout.connect(lambda: self.lbl_cover.setVisible(False))
        mid_h.addWidget(self.lbl_cover)

        self.spec = SpectrumWidget(); self.spec.on_spectrum = lambda b, m, h: self.row_dancer.feed_audio(b, m, h); self.spec.setMinimumHeight(44); mid_h.addWidget(self.spec, 1)
        box_v.addLayout(mid_h, 1)

        # 3. Нижня шкала перемотування — жорстко закріплена на місці на всю ширину!
        self.seek = ClickableSeekSlider(Qt.Orientation.Horizontal)
        self.seek.setFixedHeight(22)
        self.seek.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.seek.setCursor(Qt.CursorShape.PointingHandCursor)
        self.seek.sliderReleased.connect(lambda: self.core.set("time-pos", self.seek.value()))
        box_v.addWidget(self.seek)
        self.box = box
        root.addWidget(box)

        ctrl = QHBoxLayout(); ctrl.setSpacing(4); self.ctrl_layout = ctrl
        tips_ctrl = {
            "⏮": "Попередній трек (повернутися назад)",
            "▶/⏸": "Відтворити або поставити на паузу (Пробіл)",
            "⏹": "Зупинити відтворення з плавним затуханням",
            "⏭": "Наступний трек"
        }
        for t, fn in [("⏮", self.prev_t), ("▶/⏸", self.toggle_p), ("⏹", self.stop_t), ("⏭", self.next_t)]:
            b = QPushButton(t); b.setToolTip(tips_ctrl[t]); b.clicked.connect(fn); ctrl.addWidget(b)
            if t == "⏭": self.btn_next = b
        self.btn_shuf = QPushButton("🔀"); self.btn_shuf.setCheckable(True)
        self.btn_rep = QPushButton("↻ Список")
        self.btn_rep.setCheckable(True)
        self.btn_rep.setChecked(True)
        self.btn_rep.clicked.connect(self.cycle_repeat)
        self.btn_ab = QPushButton("A-B"); self.btn_ab.clicked.connect(self.toggle_ab)
        self.btn_rec = QPushButton("● REC"); self.btn_rec.setCheckable(True); self.btn_rec.setToolTip("Записати потік/радіо у файл"); self.btn_rec.toggled.connect(self.toggle_rec); ctrl.addWidget(self.btn_rec)
        
        ctrl.addWidget(self.btn_shuf); ctrl.addWidget(self.btn_rep); ctrl.addWidget(self.btn_ab)
        self.vol = QSlider(Qt.Orientation.Horizontal); self.vol.setRange(0, 100); self.vol.setValue(80); self.vol.setFixedWidth(65)
        self.vol.valueChanged.connect(lambda v: self.core.set("volume", v)); ctrl.addWidget(self.vol)
        self.btn_shuf.setToolTip("Випадковий порядок відтворення (Shuffle)")
        self.btn_rep.setToolTip("Режим повтору: Список → 1 трек → Вимкнено")
        self.btn_ab.setToolTip("Повтор відрізка A-B: 1-й клік — старт A, 2-й — кінець B, 3-й — скинути")
        self.vol.setToolTip("Регулятор гучності (0% – 100%)")
        self.seek.setToolTip("Перемотування треку (потягніть повзунок)")
        self.btn_menu.setToolTip("Головне меню: теми, радіо, YouTube, плейлисти, налаштування")
        root.addLayout(ctrl)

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
        self.row_dancer = PlaylistRowDancer(self.pl_view); self.row_dancer.enabled = self._load_pulse_state(); self.spec.dancer = self.row_dancer
        self.installEventFilter(self)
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

        icon_p = os.path.expanduser("~/.local/share/icons/maxi-player.svg")
        icon = QIcon(icon_p) if os.path.exists(icon_p) else QIcon.fromTheme("multimedia-player")
        self.setWindowIcon(icon); self.tray = QSystemTrayIcon(icon, self); tm = QMenu()
        tm.addAction("Показати / Сховати", lambda: self.setVisible(not self.isVisible()))
        self.tray_now = tm.addAction("🎵 MAXI Player")
        self.tray_now.setEnabled(False)
        tm.addSeparator()
        tm.addAction("⏯️ Пуск / Пауза", self.toggle_p)
        tm.addAction("⏭️ Наступний трек", self.next_t)
        tm.addAction("⏮️ Попередній трек", self.prev_t)
        tm.addAction("⭐ В Улюблені", lambda: self.toggle_favorite_track(self.playlists[self.cur_tab][self.cur_idx]) if 0 <= self.cur_idx < len(self.playlists.get(self.cur_tab, [])) else None)
        tm.addSeparator()
        tm.addAction("🔊 Гучність +10%", lambda: self.vol.setValue(min(100, self.vol.value() + 10)))
        tm.addAction("🔉 Гучність -10%", lambda: self.vol.setValue(max(0, self.vol.value() - 10)))
        tm.addSeparator()
        tm.addAction("❌ Повний вихід", self.quit_app)
        self.tray.setContextMenu(tm); self.tray.activated.connect(lambda r: (self.showNormal(), self.activateWindow()) if not self.isVisible() else self.hide()); self.tray.show()

        self._init_studio_dsp(); self.load_state(); self.apply_studio_dsp(); self.load_skin(self.cfg.get("skin", "dark_orange"))
        self.timer = QTimer(self); self.timer.timeout.connect(self._tick); self.timer.start(350)

    def _pulse_cfg_path(self):
        import os
        p = os.path.expanduser("~/.config/maxi_player_pulse.json")
        return p

    def _load_pulse_state(self) -> bool:
        try:
            with open(self._pulse_cfg_path(), "r") as f:
                return bool(json.load(f).get("enabled", True))
        except Exception:
            return True

    def toggle_pulse_border(self, state: bool):
        st = bool(state)
        if hasattr(self, "row_dancer"):
            self.row_dancer.enabled = st
            self.pl_view.viewport().update()
            self.update()
        try:
            import os
            os.makedirs(os.path.dirname(self._pulse_cfg_path()), exist_ok=True)
            with open(self._pulse_cfg_path(), "w") as f:
                json.dump({"enabled": st}, f)
        except Exception:
            pass

    def _style_menu_icons(self, menu: QMenu):
        import re
        from ui.theme_icons import build_menu_icon
        ac = getattr(self, "accent", "#ff8800")
        rules = [
            ("відтворити", "play"), ("папк", "folder"), ("файл", "file"), ("радіо", "radio"),
            ("youtube", "play"), ("текст", "file"), ("улюблен", "fav"), ("закладк", "fav"),
            ("зберегти", "zip"), ("відкрити", "folder"), ("еквалайзер", "eq"), ("теми", "theme"),
            ("мова", "lang"), ("рамка", "pulse"), ("профіл", "zip"), ("налаштування", "settings"),
            ("сортування", "sort"), ("очистити", "del"), ("видалити", "del"), ("вихід", "del"),
            ("інформація", "info"), ("інтервал", "ab"), ("таймер", "time"), ("часом", "time"),
            ("поширити", "share"), ("конвертувати", "eq"), ("редагувати", "file"), ("черз", "sort")
        ]
        for act in menu.actions():
            txt = act.text()
            if not txt or act.isSeparator():
                continue
            clean = re.sub(r"^[^\wА-Яа-яІіЇїЄєҐґA-Za-z0-9]+\s*", "", txt).strip()
            if not clean:
                continue
            low = clean.lower()
            kind = "dot"
            for kw, k in rules:
                if kw in low:
                    kind = k
                    break
            act.setText(clean)
            act.setIcon(build_menu_icon(kind, ac))

    def _build_menu(self):
        m = QMenu(self)
        m.addAction("📂 Додати файли...", self.add_files); m.addAction("📁 Додати папку...", self.add_dir)
        m.addAction("📡 Каталог радіостанцій...", self.open_radio_catalog)
        m.addAction("🌐 Відкрити посилання / потік (Ctrl+U)...", self.open_universal_url)
        m.addAction("▶ YouTube / SoundCloud URL...", self.add_youtube)
        m.addAction("📻 Інтернет-радіо (URL)...", self.add_radio)
        m.addAction("🎤 Текст пісні (Lyrics)...", self.open_lyrics)
        m.addAction("⭐ Улюблені...", self.open_favorites_dialog)
        m.addAction("🔖 Закладки (Bookmarks)...", self.open_bookmarks)
        m.addAction("💾 Зберегти плейлист (.m3u8)...", self.save_m3u)
        m.addAction("📂 Відкрити плейлист (.m3u8)...", self.load_m3u)
        m.addAction("🎛️ Студійний еквалайзер (32 смуги)...", self.open_studio_eq)
        m.addAction("🎨 Теми / Скіни...", self.open_theme_gallery)
        m.addAction("🌐 Мова / Language...", self.open_lang_gallery)
        act_pulse = m.addAction("✨ Пульсуюча рамка")
        act_pulse.setCheckable(True)
        _st = self._load_pulse_state(); act_pulse.setChecked(_st); (setattr(self.row_dancer, "enabled", _st) if hasattr(self, "row_dancer") else None)
        act_pulse.toggled.connect(self.toggle_pulse_border)
        m.addAction("💾 Профілі та бекап (.zip)...", self.open_profile_backup)
        m.addAction("⚙️ Налаштування...", lambda: SettingsDialog(self).exec())
        m.addAction("🔤 Сортування списку...", self.open_sort_gallery)
        m.addAction("🧹 Очистити список", self.clear_tab); m.addAction("❌ Вихід", self.quit_app)
        self.main_menu = m
        self._style_menu_icons(m)
        self.btn_menu.setMenu(m)
        m.addSeparator()

        m.addAction("👥 Про нас", self.show_about_us)

    def _ensure_fav_tab(self):
        fav_name = "⭐ Улюблені"
        self.playlists.setdefault(fav_name, [])
        for i in range(self.tabs.count()):
            if self.tabs.tabText(i).split(" (")[0] == fav_name:
                return i
        return self.tabs.addTab(fav_name)

    def toggle_favorite_track(self, tr: dict):
        fav_name = "⭐ Улюблені"
        favs = self.playlists.setdefault(fav_name, [])
        uri = tr.get("uri")
        exists = [i for i, x in enumerate(favs) if x.get("uri") == uri]
        if exists:
            for i in reversed(exists):
                favs.pop(i)
        else:
            self._ensure_fav_tab()
            favs.append({"title": tr.get("title", "Без назви"), "uri": uri})
        self.refresh_list()
        self.save_state()

    def open_favorites_dialog(self):
        fav_name = "⭐ Улюблені"
        favs = self.playlists.setdefault(fav_name, [])
        dlg = QDialog(self)
        dlg.setWindowTitle("⭐ Улюблені пісні")
        dlg.resize(520, 400)
        lay = QVBoxLayout(dlg)

        top = QHBoxLayout()
        lw = QListWidget()

        def reload_favs():
            lw.clear()
            for i, tr in enumerate(favs):
                it = QListWidgetItem(f"{i+1}. {tr.get('title', '')}")
                it.setData(Qt.ItemDataRole.UserRole, i)
                lw.addItem(it)

        b_add_cur = QPushButton("➕ Додати поточний трек")
        def add_cur():
            if 0 <= self.cur_idx < len(self.playlists.get(self.cur_tab, [])):
                tr = self.playlists[self.cur_tab][self.cur_idx]
                if not any(x.get("uri") == tr.get("uri") for x in favs):
                    self.toggle_favorite_track(tr)
                    reload_favs()
        b_add_cur.clicked.connect(add_cur)
        top.addWidget(b_add_cur)

        b_tab = QPushButton("📂 Відкрити у вкладці")
        def open_tab():
            idx = self._ensure_fav_tab()
            self.tabs.setCurrentIndex(idx)
            dlg.accept()
        b_tab.clicked.connect(open_tab)
        top.addWidget(b_tab)
        lay.addLayout(top)
        lay.addWidget(lw, 1)

        def play_fav(item):
            i = item.data(Qt.ItemDataRole.UserRole)
            idx_tab = self._ensure_fav_tab()
            self.tabs.setCurrentIndex(idx_tab)
            self.play_idx(i)

        lw.itemDoubleClicked.connect(play_fav)

        bot = QHBoxLayout()
        b_del = QPushButton("🗑️ Прибрати вибране")
        def del_fav():
            row = lw.currentRow()
            if 0 <= row < len(favs):
                favs.pop(row)
                self.refresh_list()
                self.save_state()
                reload_favs()
        b_del.clicked.connect(del_fav)
        bot.addWidget(b_del)
        bot.addStretch(1)
        b_ok = QPushButton("✅ Готово")
        b_ok.clicked.connect(dlg.accept)
        bot.addWidget(b_ok)
        lay.addLayout(bot)

        reload_favs()
        dlg.exec()

    def _pl_menu(self, pos):
        it = self.pl_view.itemAt(pos)
        if not it: return
        self.pl_view.setCurrentItem(it)
        m = QMenu(self)
        idx = it.data(Qt.ItemDataRole.UserRole)
        m.addAction("▶ Відтворити зараз", lambda: self.play_idx(idx))
        _tr = self.playlists[self.cur_tab][idx]
        _is_fav = any(x.get("uri") == _tr.get("uri") for x in self.playlists.get("⭐ Улюблені", []))
        m.addAction("💔 Прибрати з Улюблених" if _is_fav else "⭐ Додати в Улюблені", lambda: self.toggle_favorite_track(_tr))
        m.addAction("🔢 Промаркувати / зняти номер у черзі (Q)", lambda: self.toggle_queue_idx(idx))
        if self.queue: m.addAction("🧹 Скинути всі номери черги (Ctrl+Q)", self.clear_queue)
        m.addAction("🗑️ Видалити зі списку (Del)", self.del_selected)
        from ui.track_tools import show_track_details, open_ab_dialog, schedule_track_play, share_track
        m.addAction("📊 Інформація про трек...", lambda: show_track_details(self, idx))
        m.addAction("🔁 Інтервал A → B (за часом)...", lambda: open_ab_dialog(self, idx))
        m.addAction("⏰ Запустити пісню за часом...", lambda: schedule_track_play(self, idx))
        m.addAction("📤 Поширити пісню...", lambda: share_track(self, idx))
        m.addAction("✏️ Редагувати назву / теги...", lambda: self.edit_track(idx))
        m.addAction("🔄 Конвертувати формат (MP3/FLAC)...", lambda: AudioConverterDialog(self.playlists[self.cur_tab][it.data(Qt.ItemDataRole.UserRole)]["uri"], self).exec())
        m.addAction("🔤 Сортування списку...", self.open_sort_gallery)
        self._style_menu_icons(m)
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
        if self.tabs.count() > 1:
            tab_name = self.tabs.tabText(idx).split(" (")[0]
            if tab_name == self.cur_tab:
                self.cur_idx = -1
            self.playlists.pop(tab_name, None)
            self.tabs.removeTab(idx)

    def add_files(self):
        sd = os.path.expanduser("~/Музика") if os.path.exists(os.path.expanduser("~/Музика")) else os.path.expanduser("~")
        files, _ = QFileDialog.getOpenFileNames(self, "Аудіофайли", sd, "Audio & CUE (*.mp3 *.flac *.ogg *.wav *.m4a *.opus *.aac *.wma *.cue)", options=QFileDialog.Option.DontUseNativeDialog)
        for f in files:
            if f.lower().endswith(".cue"): self.playlists.setdefault(self.cur_tab, []).extend(parse_cue(f))
            else: self.playlists.setdefault(self.cur_tab, []).append({"title": os.path.basename(f), "uri": f})
        self.refresh_list()
        if files and self.cur_idx < 0: self.play_idx(0)

    def add_dir(self):
        sd = os.path.expanduser("~/Музика") if os.path.exists(os.path.expanduser("~/Музика")) else os.path.expanduser("~")
        d = QFileDialog.getExistingDirectory(self, "Папка з музикою", sd, QFileDialog.Option.ShowDirsOnly | QFileDialog.Option.DontUseNativeDialog)
        if not d: return
        exts = (".mp3", ".flac", ".ogg", ".wav", ".m4a", ".opus", ".aac", ".wma", ".webm")
        start_idx = len(self.playlists.get(self.cur_tab, []))
        added = 0
        for r, _, names in os.walk(d):
            for n in sorted(names):
                if n.lower().endswith(exts): self.playlists.setdefault(self.cur_tab, []).append({"title": n, "uri": os.path.join(r, n)}); added += 1
        self.refresh_list()
        if added > 0: self.play_idx(start_idx)

    def toggle_shade(self):
        # 0 = повний плеєр, 1 = без списку, 2 = рівна міні-смужка (без переміщення віджетів!)
        self.shade_mode = (getattr(self, "shade_mode", 0) + 1) % 3
        self.is_shade = (self.shade_mode > 0)
        is_micro = (self.shade_mode == 2)

        # Список пісень показуємо тільки в режимі 0
        for w in [self.search, self.tabs, self.pl_view, self.pl_handle, self.lbl_stats]:
            w.setVisible(self.shade_mode == 0)

        # У режимі 2: у шапці лишаємо тільки іконку плеєра, логотип або назву, і кнопки — ◫ ✕
        self.btn_menu.setVisible(not is_micro)
        for k, b in getattr(self, "hdr_btns", {}).items():
            b.setVisible(True if not is_micro else (k in ("—", "◫", "✕")))

        self.lbl_info.setVisible(not is_micro)
        self.lbl_time.setVisible(not is_micro)
        for btn in [self.btn_rec, self.btn_shuf, self.btn_rep, self.btn_ab, self.vol]:
            btn.setVisible(not is_micro)

        if is_micro:
            self.lbl_cover.setVisible(False)
            self.spec.setMinimumHeight(16)
            self.spec.setMaximumHeight(16)
            self.seek.setFixedHeight(18)
            self.box.setFixedHeight(64)
        else:
            self.spec.setMinimumHeight(44)
            self.spec.setMaximumHeight(16777215)
            self.seek.setFixedHeight(22)
            self.box.setFixedHeight(124)

        self.setMinimumHeight(0)
        self.setMaximumHeight(16777215)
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
            subprocess.Popen(["notify-send", "-a", "MAXI Player", "▶ Зараз грає", items[idx]["title"]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.lbl_track.setText(items[idx]["title"]); self.tray.setToolTip(f"MAXI Player: {items[idx]['title']}"); self.lbl_cover.setPixmap(extract_cover(items[idx]["uri"], self.accent)); self.cover_fetcher.fetch_async(items[idx]["uri"], items[idx]["title"]); self.lbl_cover.setVisible(True); (self._cover_timer.start(3500) if hasattr(self, "_cover_timer") else None); self.spec.set_active(True); self.refresh_list(); self.row_dancer.on_track_started(idx, items[idx].get("title", ""), items[idx].get("uri", ""))

    def toggle_p(self):
        if self.cur_idx < 0 and self.playlists.get(self.cur_tab):
            self.play_idx(0)
            return
        p = self.core.get("pause")
        paused = p is True or p == "yes"
        self.core.set("pause", False if paused else True)
        self.spec.set_active(paused); self.row_dancer.on_pause_toggled(not paused)

    def _fade_out(self):
        v = self.vol.value()
        for step in range(v, -1, -max(1, v // 6)):
            self.core.set("volume", step)
            time.sleep(0.025)
        self.core.set("volume", v)

    def stop_t(self):
        self.user_stopped = True
        self._fade_out()
        self.core.cmd("stop"); self.spec.set_active(False); self.lbl_time.setText("00:00 / 00:00"); self.seek.setValue(0); self.row_dancer.on_stopped()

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
        if obj is self and e.type() == e.Type.Paint and hasattr(self, "row_dancer"):
            res = super().eventFilter(obj, e)
            from PyQt6.QtGui import QPainter
            pt = QPainter(self)
            self.row_dancer.paint_overlay(pt, self.rect())
            pt.end()
            return res
        if obj is self.pl_view.viewport() and e.type() == e.Type.Paint and hasattr(self, "row_dancer"):
            res = super().eventFilter(obj, e)
            from PyQt6.QtGui import QPainter
            pt = QPainter(obj)
            self.row_dancer.paint_overlay(pt, obj.rect())
            pt.end()
            return res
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
            subprocess.Popen(["notify-send", "-a", "MAXI Player", "▶ За чергою", nxt["title"]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.lbl_track.setText(f"[Черга] {nxt['title']}")
            self.lbl_cover.setPixmap(extract_cover(nxt["uri"], self.accent)); self.lbl_cover.setVisible(True)
            if hasattr(self, "_cover_timer"): self._cover_timer.start(3500)
            if hasattr(self, "cover_fetcher"): self.cover_fetcher.fetch_async(nxt["uri"], nxt["title"])
            self.spec.set_active(True); self.refresh_list(); self.row_dancer.on_track_started(0, nxt.get("title", ""), nxt.get("uri", ""))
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

    def _on_online_cover(self, uri: str, img_path: str):
        items = self.playlists.get(self.cur_tab, [])
        if 0 <= self.cur_idx < len(items) and items[self.cur_idx].get("uri") == uri:
            from PyQt6.QtGui import QPixmap
            px = QPixmap(img_path)
            if not px.isNull():
                self.lbl_cover.setPixmap(px.scaled(44, 44, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                self.lbl_cover.setVisible(True)
                if hasattr(self, "_cover_timer"): self._cover_timer.start(4500)

    def open_profile_backup(self):
        from ui.pro_addons import ProfileBackupDialog
        ProfileBackupDialog(self).exec()

    def open_external_paths(self, paths):
        exts = (".mp3", ".flac", ".ogg", ".oga", ".opus", ".wav", ".m4a", ".m4b", ".aac", ".wma", ".alac", ".aiff", ".aif", ".ape", ".wv", ".tta", ".dsf", ".dff", ".ac3", ".dts", ".mp2", ".mka", ".webm", ".mp4", ".mkv", ".avi", ".mov")
        start_idx = len(self.playlists.get(self.cur_tab, []))
        added = 0
        for p in paths:
            if os.path.isdir(p):
                for r, _, names in os.walk(p):
                    for n in sorted(names):
                        if n.lower().endswith(exts):
                            self.playlists.setdefault(self.cur_tab, []).append({"title": n, "uri": os.path.join(r, n)}); added += 1
            elif os.path.isfile(p):
                if p.lower().endswith(".cue"):
                    self.playlists.setdefault(self.cur_tab, []).extend(parse_cue(p)); added += 1
                elif p.lower().endswith((".m3u", ".m3u8")):
                    self.playlists.setdefault(self.cur_tab, []).extend(import_m3u(p)); added += 1
                else:
                    self.playlists.setdefault(self.cur_tab, []).append({"title": os.path.basename(p), "uri": p}); added += 1
        if added > 0:
            self.refresh_list(); self.play_idx(start_idx)

    def closeEvent(self, event):
        if self.cfg.get("close_to_tray", False):
            event.ignore(); self.hide()
        else:
            event.accept(); self.quit_app()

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
        self.cfg["lang"] = code
        self.save_state()
        _, m_txt, s_txt, eq_txt, rad_txt, add_txt, pl_txt, l_lbl = self.LANGS.get(code, self.LANGS["UA"])
        self.btn_menu.setText(m_txt)
        if hasattr(self, "search"): self.search.setPlaceholderText(s_txt)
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


    def update_dsp(self):
        self.apply_studio_dsp()

    def reset_dsp(self):
        pass

    def _init_studio_dsp(self):
        import os
        p = os.path.expanduser("~/.config/maxi_player_dsp32.json")
        default = {"bands": [0]*32, "bass": 0, "low": 0, "high": 0, "reverb": 0, "bal": 0, "speed": 100, "crystal": 30, "stereo": 20, "preset": "Flat (Студійний нуль)", "custom_presets": {}}
        try:
            with open(p, "r", encoding="utf-8") as f:
                default.update(json.load(f))
        except Exception:
            pass
        self.dsp_state = default

    def apply_studio_dsp(self):
        import os
        st = getattr(self, "dsp_state", None)
        if not st: return
        self.core.apply_dsp(st["bands"], st["bal"] / 100.0, self.cfg.get("normalize", False), st["bass"], st["reverb"], st["low"], st["high"], st.get("crystal", 30), st.get("stereo", 20))
        self.core.set("speed", st["speed"] / 100.0)
        try:
            p = os.path.expanduser("~/.config/maxi_player_dsp32.json")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                json.dump(st, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def open_studio_eq(self):
        from ui.studio_eq import StudioEqDialog
        StudioEqDialog(self).exec()

    def open_lang_gallery(self):
        from ui.lang_gallery import LanguageGalleryDialog
        LanguageGalleryDialog(self).exec()

    def open_universal_url(self):
        from ui.url_opener import UniversalUrlDialog
        UniversalUrlDialog(self).exec()

    def open_sort_gallery(self):
        from ui.sort_gallery import SortGalleryDialog
        SortGalleryDialog(self).exec()

    def open_theme_gallery(self):
        from ui.theme_gallery import ThemeGalleryDialog
        ThemeGalleryDialog(self).exec()

    def load_skin(self, name):
        clean_name = os.path.splitext(os.path.basename(str(name)))[0] if name else "dark_orange"
        cand_paths = [
            str(name) if str(name).endswith(".json") and os.path.exists(str(name)) else "",
            os.path.join(os.path.expanduser("~"), ".maxi_player_themes", f"{clean_name}.json"),
            os.path.join(getattr(sys, "_MEIPASS", ""), "themes", f"{clean_name}.json"),
            os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "_internal", "themes", f"{clean_name}.json"),
            os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "themes", f"{clean_name}.json"),
            os.path.join(self.base_dir, "themes", f"{clean_name}.json"),
        ]
        path = next((p for p in cand_paths if p and os.path.exists(p)), "")
        if not path:
            return
        self.cfg["skin"] = clean_name
        if hasattr(self, "timer"):
            try:
                self.save_state()
            except Exception:
                pass
        t = json.load(open(path, encoding="utf-8"))
        ac, bd, btn = t["accent"], t.get("border", "#333"), t.get("btn_bg", "#20242b")
        self.setWindowOpacity(float(t.get("opacity", 1.0)))
        bg_rel = t.get("bg_image", "")
        if bg_rel:
            cand = os.path.expanduser(bg_rel)
            bg_full = next((p.replace("\\", "/") for p in [cand, os.path.join(os.path.expanduser("~"), ".maxi_player_themes", bg_rel), os.path.join(getattr(sys, "_MEIPASS", ""), "themes", bg_rel), os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "_internal", "themes", bg_rel), os.path.join(self.base_dir, "themes", bg_rel)] if p and os.path.isfile(p)), "")
        else:
            bg_full = ""
        has_bg = bool(bg_full and os.path.isfile(bg_full))
        if not hasattr(self, "_bg_label"):
            self._bg_label = QLabel(self)
            self._bg_label.setScaledContents(False)
            self._bg_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self._bg_label.lower()
        if has_bg:
            from PyQt6.QtGui import QPixmap
            px = QPixmap(bg_full)
            has_bg = not px.isNull()
            if has_bg:
                self._bg_raw_px = px
                self._bg_label.setGeometry(0, 0, self.width(), self.height())
                self._bg_label.setPixmap(px.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
                self._bg_label.lower()
                self._bg_label.show()
        if not has_bg:
            self._bg_raw_px = None
            self._bg_label.hide()
        panel_bg = re.sub(r"rgba\(([^,]+,[^,]+,[^,]+),\s*255\)", r"rgba(\1, 165)", t["bg_panel"]) if has_bg else t["bg_panel"]
        self.accent = ac; self.spec.accent.setNamedColor(ac); self.row_dancer.set_theme("light" if name.startswith("white_") else "dark", ac)
        self.lbl_logo.setStyleSheet(f"color: {ac}; font-weight: bold; font-size: 13px;")
        self.lbl_track.setStyleSheet(f"color: {ac}; font-weight: bold; font-size: 13px;")
        self._update_tab_close_btns(t.get("fg_btn", "#ffffff"))
        if self.cur_idx < 0: self.lbl_cover.setPixmap(extract_cover("", ac))
        self.pl_handle.setStyleSheet(f"color: {ac}; background: {panel_bg}; border: 1px solid {bd}; border-radius: 3px; font-weight: bold;")
        fg_sel = "#ffffff" if name.startswith("white_") else "#000000"
        fg_btn = "#111111" if name.startswith("white_") else "#ffffff"
        self.pl_view.setStyleSheet(f"QListWidget {{ background: {panel_bg}; color: {t['text_main']}; font-size: 13px; border: 1px solid {ac}; border-radius: 5px; }} QListWidget::item {{ padding: 7px 10px; border-bottom: 1px solid {bd}; }} QListWidget::item:selected {{ background: {ac}; color: {fg_sel}; font-weight: bold; }}")
        bg_css = "QWidget { background: transparent; " if has_bg else f"QWidget {{ background: {t['bg_main']}; "
        self.setStyleSheet(bg_css + f" color: {t['text_main']}; font-family: sans-serif; font-size: 12px; }} QFrame#box {{ background: {panel_bg}; border: 1px solid {bd}; border-radius: 7px; }} QPushButton, QComboBox, QLineEdit {{ background: {btn}; color: {fg_btn}; border: 1px solid {bd}; border-radius: 4px; padding: 2px 5px; font-size: 10px; font-weight: bold; min-height: 18px; }} QToolTip {{ background: {panel_bg}; color: {ac}; border: 1px solid {ac}; padding: 4px 7px; font-size: 11px; font-weight: bold; }} QPushButton:hover, QPushButton:checked {{ background: {ac}; color: {fg_sel}; border: 1px solid {ac}; }}")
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
            spd = self.dsp_state.get("speed", 100) if hasattr(self, "dsp_state") else 100
            bal = self.dsp_state.get("bal", 0) if hasattr(self, "dsp_state") else 0
            self.lbl_info.setText(f"{codec} | {kbps} | {rate} Hz | Темп: {spd}% | Баланс: {bal}%")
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
        if checked and (self.cur_idx >= 0 or self.spec.active):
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
                self.bookmarks = st.get("bookmarks", []); self.vol.setValue(st.get("vol", 80))
                self.apply_studio_dsp(); self.set_lang(self.cfg.get("lang", "UA")); last_idx = st.get("last_idx", -1)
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
        data = {
            "playlists": self.playlists,
            "vol": self.vol.value(),
            "bookmarks": self.bookmarks,
            "last_idx": self.cur_idx,
            "cfg": self.cfg
        }
        with open(self.state_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def quit_app(self):
        self.save_state(); self.core.cmd("quit"); QApplication.quit()

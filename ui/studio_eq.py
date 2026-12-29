import os, json
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QSlider, QPushButton,
    QComboBox, QFrame, QInputDialog, QScrollArea, QWidget
)
from PyQt6.QtCore import Qt

BAND_LABELS = [
    "20", "25", "31", "40", "50", "63", "80", "100", "125", "160", "200", "250",
    "315", "400", "500", "630", "800", "1k", "1.2k", "1.6k", "2k", "2.5k", "3.1k",
    "4k", "5k", "6.3k", "8k", "10k", "12k", "16k", "18k", "20k"
]

STUDIO_PRESETS = {
    "Flat (Студійний нуль)": [0]*32,
    "🔥 БАХ-БАХ (Мега-сабвуфер)": [12,11,10,9,8,6,4,2,1,0,-1,-2,-2,-1,0,0,1,1,2,2,3,3,4,4,5,6,6,7,7,8,8,8],
    "🎧 Club / Dance": [8,7,7,6,5,4,3,2,0,-1,-2,-2,-1,0,0,1,1,2,2,3,4,4,5,5,6,6,7,7,6,5,4,3],
    "⚡ Techno / Rave": [10,9,8,7,6,5,3,1,-1,-2,-3,-2,-1,0,1,2,2,3,3,4,4,5,5,6,6,7,7,6,5,4,3,2],
    "🌌 Trance / Uplifting": [7,7,6,5,4,3,2,1,0,-1,-2,-2,-1,0,1,2,3,4,4,5,5,6,6,7,7,8,8,7,6,5,4,3],
    "🏠 Deep House": [9,8,8,7,6,5,4,2,1,0,-1,-1,0,0,1,1,2,2,2,3,3,4,4,5,5,5,6,5,4,3,2,2],
    "🥁 Drum & Bass / Jungle": [11,10,9,8,7,5,3,1,-1,-2,-3,-2,-1,0,0,1,1,2,2,3,4,4,5,6,6,7,7,7,6,5,4,3],
    "🔊 Dubstep / Bass Music": [12,12,11,10,8,6,3,1,-2,-3,-4,-3,-2,-1,0,1,2,3,4,4,5,5,6,6,7,7,6,5,4,3,2,2],
    "🎤 Hip-Hop / Rap": [10,9,8,7,6,5,3,2,0,-1,-2,-2,-1,0,1,2,3,3,3,2,2,3,3,4,4,5,5,6,5,4,3,2],
    "💎 Trap / 808 Sub": [12,11,10,9,7,5,3,1,-1,-2,-3,-3,-2,-1,0,0,1,2,2,3,3,4,4,5,6,6,7,7,6,5,4,3],
    "📻 Pop / Modern Radio": [4,4,3,3,2,2,1,1,0,0,-1,-1,0,1,2,2,3,3,3,3,2,2,3,3,4,4,5,5,4,3,2,2],
    "🎸 Rock / Stadium": [6,5,5,4,3,2,1,0,-1,-2,-3,-3,-2,-1,0,1,2,3,4,4,5,5,5,4,4,5,6,6,5,4,3,2],
    "🤘 Heavy Metal / Hardcore": [7,6,6,5,4,3,2,0,-2,-3,-4,-4,-3,-2,-1,0,1,2,3,4,5,5,6,6,6,7,7,6,5,4,3,2],
    "🎷 Jazz / Warm Tube": [4,4,3,3,2,2,1,1,0,0,1,1,2,2,3,2,1,1,0,0,1,1,2,2,3,4,4,5,4,3,2,2],
    "🎺 Blues / Vintage": [3,3,2,2,2,1,1,0,0,1,2,2,3,3,3,2,1,0,0,1,1,2,2,3,3,3,2,2,1,1,0,0],
    "🎻 Classical / Symphony": [5,5,4,4,3,2,1,1,0,0,-1,-1,-1,0,0,0,1,1,2,2,2,3,3,4,4,5,5,6,6,5,4,3],
    "🎙️ Vocal / Podcast": [-5,-5,-4,-4,-3,-2,-1,0,0,1,2,3,4,5,6,6,6,5,5,4,4,3,3,2,2,1,0,-1,-2,-3,-4,-4],
    "☕ Lo-Fi / Chillhop": [5,5,4,4,3,3,2,2,1,1,0,0,1,1,2,2,1,1,0,0,-1,-1,-2,-2,-3,-3,-4,-4,-5,-5,-6,-6],
    "🌿 Ambient / Meditation": [6,6,5,5,4,3,2,1,0,-1,-2,-2,-1,0,1,1,2,2,3,3,4,4,5,5,6,6,6,5,4,3,2,2],
    "🌴 Reggae / Dub": [9,9,8,7,6,5,4,3,1,0,-1,-1,0,0,1,1,2,2,2,1,1,2,2,3,3,4,4,4,3,2,2,1],
    "🕺 Disco / Funk 80s": [6,6,5,5,4,3,2,1,0,-1,-1,0,0,1,1,2,2,3,3,3,2,2,3,4,4,5,5,6,5,4,3,2],
    "🪕 Acoustic / Unplugged": [3,3,3,2,2,1,1,0,0,0,1,1,2,2,3,3,2,2,1,1,2,2,3,3,4,4,5,5,4,3,2,2],
    "🎬 Cinema / Epic Soundtrack": [8,8,7,6,5,4,3,2,1,0,-1,-1,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,6,5,4,3],
    "🏟️ Live Concert Hall": [5,5,4,4,3,2,1,1,0,-1,-1,0,0,1,2,2,3,3,3,3,3,4,4,5,5,6,6,6,5,4,3,2],
    "💎 Hi-Fi Crystal Mastering": [4,4,3,3,2,1,1,0,0,-1,-1,-1,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,7,6,5],
}

class StudioEqDialog(QDialog):
    def __init__(self, parent_player):
        super().__init__(parent_player)
        self.p = parent_player
        self.setWindowTitle("🎛️ 32-смуговий студійний еквалайзер та DSP")
        self.resize(880, 430)

        st = self.p.dsp_state
        root = QVBoxLayout(self)
        root.setSpacing(10)

        # Верхня панель пресетів
        top = QHBoxLayout()
        top.addWidget(QLabel("<b>Студійний пресет:</b>"))
        self.cb_pre = QComboBox()
        self.cb_pre.setMinimumWidth(220)
        self._reload_presets_box()
        self.cb_pre.setCurrentText(st.get("preset", "Flat (Студійний нуль)"))
        self.cb_pre.currentTextChanged.connect(self._on_preset)
        top.addWidget(self.cb_pre)

        b_save = QPushButton("💾 Зберегти свій")
        b_save.clicked.connect(self._save_preset)
        top.addWidget(b_save)

        b_reset = QPushButton("↺ Скинути (0 дБ)")
        b_reset.clicked.connect(self._reset_all)
        top.addWidget(b_reset)
        top.addStretch(1)
        root.addLayout(top)

        # 32-смуговий блок фейдерів
        eq_box = QFrame()
        eq_box.setObjectName("box")
        eq_l = QHBoxLayout(eq_box)
        eq_l.setContentsMargins(8, 10, 8, 8)
        eq_l.setSpacing(3)

        self.sliders = []
        self.val_labels = []
        bands = st.get("bands", [0]*32)
        if len(bands) != 32: bands = [0]*32

        for i, freq_txt in enumerate(BAND_LABELS):
            col = QVBoxLayout()
            col.setSpacing(2)
            v_lbl = QLabel(f"{bands[i]:+d}" if bands[i] != 0 else "0")
            v_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            v_lbl.setStyleSheet("font-size: 9px; font-weight: bold;")

            sl = QSlider(Qt.Orientation.Vertical)
            sl.setRange(-15, 15)
            sl.setValue(int(bands[i]))
            sl.setFixedHeight(175)
            sl.setCursor(Qt.CursorShape.PointingHandCursor)
            sl.valueChanged.connect(lambda val, idx=i: self._on_band(idx, val))

            f_lbl = QLabel(freq_txt)
            f_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            f_lbl.setStyleSheet("font-size: 9px; opacity: 0.85;")

            col.addWidget(v_lbl)
            col.addWidget(sl, 0, Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(f_lbl)
            eq_l.addLayout(col)
            self.sliders.append(sl)
            self.val_labels.append(v_lbl)

        root.addWidget(eq_box, 1)

        # Нижня панель студійних DSP-регуляторів
        dsp_box = QFrame()
        dsp_box.setObjectName("box")
        dl = QHBoxLayout(dsp_box)

        def make_knob(title, mn, mx, val, cb):
            box = QVBoxLayout()
            lb = QLabel(f"{title}: {val}")
            lb.setStyleSheet("font-size: 11px; font-weight: bold;")
            s = QSlider(Qt.Orientation.Horizontal)
            s.setRange(mn, mx)
            s.setValue(val)
            s.valueChanged.connect(lambda v: (lb.setText(f"{title}: {v}"), cb(v)))
            box.addWidget(lb)
            box.addWidget(s)
            dl.addLayout(box)
            return s

        self.s_bass = make_knob("Sub-Bass (дБ)", 0, 15, st.get("bass", 0), lambda v: self._upd_dsp("bass", v))
        self.s_low = make_knob("Низькі (Low)", -12, 12, st.get("low", 0), lambda v: self._upd_dsp("low", v))
        self.s_high = make_knob("Високі (High)", -12, 12, st.get("high", 0), lambda v: self._upd_dsp("high", v))
        self.s_rev = make_knob("Простір (Reverb)", 0, 100, st.get("reverb", 0), lambda v: self._upd_dsp("reverb", v))
        self.s_bal = make_knob("Баланс L/R", -100, 100, st.get("bal", 0), lambda v: self._upd_dsp("bal", v))
        self.s_cry = make_knob("Чіткість (%)", 0, 100, st.get("crystal", 30), lambda v: self._upd_dsp("crystal", v))
        self.s_ste = make_knob("Сцена (%)", 0, 100, st.get("stereo", 20), lambda v: self._upd_dsp("stereo", v))
        self.s_spd = make_knob("Темп (%)", 50, 150, st.get("speed", 100), lambda v: self._upd_dsp("speed", v))
        root.addWidget(dsp_box)

        bot = QHBoxLayout()
        bot.addStretch(1)
        b_ok = QPushButton("✅ Готово")
        b_ok.setMinimumWidth(120)
        b_ok.clicked.connect(self.accept)
        bot.addWidget(b_ok)
        root.addLayout(bot)

    def _reload_presets_box(self):
        self.cb_pre.blockSignals(True)
        self.cb_pre.clear()
        self.cb_pre.addItems(STUDIO_PRESETS.keys())
        for k in self.p.dsp_state.get("custom_presets", {}).keys():
            self.cb_pre.addItem(k)
        self.cb_pre.blockSignals(False)

    def _on_band(self, idx, val):
        self.val_labels[idx].setText(f"{val:+d}" if val != 0 else "0")
        self.p.dsp_state["bands"][idx] = val
        self.p.apply_studio_dsp()

    def _upd_dsp(self, key, val):
        self.p.dsp_state[key] = val
        self.p.apply_studio_dsp()

    def _on_preset(self, name):
        vals = STUDIO_PRESETS.get(name) or self.p.dsp_state.get("custom_presets", {}).get(name)
        if not vals: return
        self.p.dsp_state["preset"] = name
        for i, (sl, v) in enumerate(zip(self.sliders, vals)):
            sl.blockSignals(True); sl.setValue(v); sl.blockSignals(False)
            self.val_labels[i].setText(f"{v:+d}" if v != 0 else "0")
            self.p.dsp_state["bands"][i] = v
        if "БАХ-БАХ" in name:
            self.s_bass.setValue(8); self.s_low.setValue(6); self.s_high.setValue(4)
        self.p.apply_studio_dsp()

    def _save_preset(self):
        name, ok = QInputDialog.getText(self, "Свій студійний пресет", "Введіть назву пресета:")
        if ok and name.strip():
            title = f"⭐ {name.strip()}"
            self.p.dsp_state.setdefault("custom_presets", {})[title] = [s.value() for s in self.sliders]
            self.p.dsp_state["preset"] = title
            self._reload_presets_box()
            self.cb_pre.setCurrentText(title)
            self.p.apply_studio_dsp()

    def _reset_all(self):
        self.cb_pre.setCurrentText("Flat (Студійний нуль)")
        for i, sl in enumerate(self.sliders):
            sl.blockSignals(True); sl.setValue(0); sl.blockSignals(False)
            self.val_labels[i].setText("0")
            self.p.dsp_state["bands"][i] = 0
        self.s_bass.setValue(0); self.s_low.setValue(0); self.s_high.setValue(0)
        self.s_rev.setValue(0); self.s_bal.setValue(0); self.s_cry.setValue(30); self.s_ste.setValue(20); self.s_spd.setValue(100)
        self.p.apply_studio_dsp()

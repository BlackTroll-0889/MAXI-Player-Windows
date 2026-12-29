import os, json, shutil
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QSlider, QColorDialog, QFileDialog, QFormLayout, QMessageBox
)
from PyQt6.QtGui import QColor
from PyQt6.QtCore import Qt

class CustomThemeEditorDialog(QDialog):
    def __init__(self, parent_player):
        super().__init__(parent_player)
        self.p = parent_player
        self.setWindowTitle("🎨 Створити власну тему / скін")
        self.resize(480, 410)

        self.colors = {
            "accent": "#00f2fe",
            "bg_main": "#10141d",
            "bg_panel": "#0b0e14",
            "text_main": "#f0f4ff",
            "border": "#2a3548",
            "btn_bg": "#1a2232",
        }
        self.bg_image = ""

        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.ed_name = QLineEdit("Моя авторська тема")
        form.addRow("Назва теми:", self.ed_name)

        self.color_btns = {}
        labels = [
            ("accent", "Акцентний колір (рамка, шкала, іконки):"),
            ("bg_main", "Основний колір фону вікна:"),
            ("bg_panel", "Колір списку пісень та панелей:"),
            ("text_main", "Колір тексту:"),
            ("border", "Колір контурів і розділювачів:"),
            ("btn_bg", "Колір кнопок:"),
        ]
        for key, title in labels:
            btn = QPushButton(self.colors[key])
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._paint_btn(btn, self.colors[key])
            btn.clicked.connect(lambda _, k=key: self._pick_color(k))
            self.color_btns[key] = btn
            form.addRow(title, btn)

        # Прозорість вікна
        op_row = QHBoxLayout()
        self.sl_opacity = QSlider(Qt.Orientation.Horizontal)
        self.sl_opacity.setRange(40, 100)
        self.sl_opacity.setValue(100)
        self.lbl_op = QLabel("100%")
        self.sl_opacity.valueChanged.connect(lambda v: (self.lbl_op.setText(f"{v}%"), self.p.setWindowOpacity(v / 100.0)))
        op_row.addWidget(self.sl_opacity, 1)
        op_row.addWidget(self.lbl_op)
        form.addRow("Прозорість плеєра:", op_row)

        # Прозорість панелей поверх фото
        pan_row = QHBoxLayout()
        self.sl_panel_alpha = QSlider(Qt.Orientation.Horizontal)
        self.sl_panel_alpha.setRange(25, 100)
        self.sl_panel_alpha.setValue(85)
        self.lbl_pa = QLabel("85%")
        self.sl_panel_alpha.valueChanged.connect(lambda v: self.lbl_pa.setText(f"{v}%"))
        pan_row.addWidget(self.sl_panel_alpha, 1)
        pan_row.addWidget(self.lbl_pa)
        form.addRow("Прозорість списку поверх фото:", pan_row)

        # Вибір фото / картинки на фон
        img_row = QHBoxLayout()
        self.lbl_img = QLabel("Без фонового фото")
        b_img = QPushButton("🖼️ Обрати фото...")
        b_img.clicked.connect(self._pick_image)
        b_clr_img = QPushButton("✕")
        b_clr_img.setFixedWidth(28)
        b_clr_img.clicked.connect(self._clear_image)
        img_row.addWidget(self.lbl_img, 1)
        img_row.addWidget(b_img)
        img_row.addWidget(b_clr_img)
        form.addRow("Картинка / фото на фон:", img_row)

        lay.addLayout(form, 1)

        bot = QHBoxLayout()
        b_del = QPushButton("🗑️ Видалити цю тему")
        b_del.clicked.connect(self._delete_theme)
        ud = os.path.join(os.path.expanduser("~"), ".maxi_player_themes")
        cur_slug = self.p.cfg.get("skin", "")
        b_del.setVisible(os.path.isfile(os.path.join(ud, f"{cur_slug}.json")))
                b_save = QPushButton("💾 Зберегти та застосувати тему")
        b_save.setMinimumHeight(38)
        b_save.clicked.connect(self._save_theme)
        bot.addWidget(b_save, 1)

        b_cancel = QPushButton("Скасувати")
        b_cancel.clicked.connect(self.reject)
        bot.addWidget(b_cancel)
        lay.addLayout(bot)

    def _paint_btn(self, btn, hex_col):
        c = QColor(hex_col)
        fg = "#000000" if c.lightness() > 140 else "#ffffff"
        btn.setText(hex_col.upper())
        btn.setStyleSheet(f"background:{hex_col}; color:{fg}; border:1px solid #666; border-radius:6px; padding:4px 10px; font-weight:bold;")

    def _pick_color(self, key):
        col = QColorDialog.getColor(QColor(self.colors[key]), self, "Оберіть колір")
        if col.isValid():
            self.colors[key] = col.name()
            self._paint_btn(self.color_btns[key], col.name())

    def _pick_image(self):
        sd = os.path.expanduser("~/Зображення") if os.path.exists(os.path.expanduser("~/Зображення")) else os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(self, "Оберіть фото або картинку", sd, "Images (*.png *.jpg *.jpeg *.webp *.bmp)", options=QFileDialog.Option.DontUseNativeDialog)
        if path and os.path.isfile(path):
            self.bg_image = path
            self.lbl_img.setText(os.path.basename(path))

    def _clear_image(self):
        self.bg_image = ""
        self.lbl_img.setText("Без фонового фото")

    def _delete_theme(self):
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
        self.p.load_skin("dark_orange")
        self.accept()

    def _save_theme(self):
        title = self.ed_name.text().strip() or "Моя тема"
        slug = "custom_" + "".join(ch if ch.isalnum() else "_" for ch in title.lower()).strip("_")
        if len(slug) < 8:
            slug = f"custom_theme_{abs(hash(title)) % 10000}"

        themes_dir = os.path.join(os.path.expanduser("~"), ".maxi_player_themes")
        os.makedirs(themes_dir, exist_ok=True)

        saved_img_rel = ""
        if self.bg_image and os.path.isfile(self.bg_image):
            bg_dir = os.path.join(themes_dir, "backgrounds")
            os.makedirs(bg_dir, exist_ok=True)
            ext = os.path.splitext(self.bg_image)[1].lower() or ".jpg"
            dst = os.path.join(bg_dir, f"{slug}{ext}")
            shutil.copy2(self.bg_image, dst)
            saved_img_rel = os.path.join("backgrounds", f"{slug}{ext}")

        # Формуємо напівпрозорий колір панелі, щоб крізь неї було видно фонове фото
        pc = QColor(self.colors["bg_panel"])
        alpha_val = int((self.sl_panel_alpha.value() / 100.0) * 255)
        panel_rgba = f"rgba({pc.red()}, {pc.green()}, {pc.blue()}, {alpha_val})"

        data = {
            "name": f"⭐ {title}",
            "accent": self.colors["accent"],
            "text_main": self.colors["text_main"],
            "border": self.colors["border"],
            "bg_main": self.colors["bg_main"],
            "bg_panel": panel_rgba,
            "btn_bg": self.colors["btn_bg"],
            "opacity": self.sl_opacity.value() / 100.0,
            "bg_image": saved_img_rel,
        }

        out_path = os.path.join(themes_dir, f"{slug}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        self.p.load_skin(slug)
        self.accept()

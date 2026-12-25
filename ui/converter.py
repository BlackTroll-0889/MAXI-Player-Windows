import os, subprocess
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QComboBox, QPushButton, QMessageBox

class AudioConverterDialog(QDialog):
    def __init__(self, src_path, parent=None):
        super().__init__(parent)
        self.src = src_path
        self.setWindowTitle("Аудіоконвертер MAXI Player")
        self.setFixedSize(360, 180)
        l = QVBoxLayout(self)
        l.addWidget(QLabel(f"Файл: {os.path.basename(src_path)}"))
        l.addWidget(QLabel("Цільовий формат:"))
        self.cb_fmt = QComboBox()
        self.cb_fmt.addItems(["mp3 (320 kbps)", "flac (Lossless)", "ogg (Vorbis Q8)", "wav (PCM 16-bit)"])
        l.addWidget(self.cb_fmt)
        btn = QPushButton("⚡ Конвертувати поруч із оригіналом")
        btn.clicked.connect(self.convert)
        l.addWidget(btn)

    def convert(self):
        fmt = self.cb_fmt.currentText().split()[0]
        out = os.path.splitext(self.src)[0] + f"_converted.{fmt}"
        args = {"mp3": ["-b:a", "320k"], "flac": [], "ogg": ["-q:a", "8"], "wav": []}[fmt]
        res = subprocess.run(["ffmpeg", "-y", "-i", self.src, *args, out], capture_output=True)
        if res.returncode == 0:
            QMessageBox.information(self, "Готово", f"Збережено:\n{out}")
            self.accept()
        else:
            QMessageBox.warning(self, "Помилка", "Переконайтесь, що встановлено ffmpeg (sudo pacman -S ffmpeg)")

import os, sys, locale

base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
os.chdir(base)
os.environ["PATH"] = base + os.pathsep + os.environ.get("PATH", "")
if hasattr(os, "add_dll_directory") and os.path.isdir(base):
    os.add_dll_directory(base)

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon
from ui.shell import CustomAimpShell

app = QApplication(sys.argv)
app.setStyle("Fusion")
locale.setlocale(locale.LC_NUMERIC, 'C')

icon_p = os.path.expanduser("~/.local/share/icons/maxi-player-v2.svg")
if os.path.exists(icon_p):
    app.setWindowIcon(QIcon(icon_p))

win = CustomAimpShell(os.path.join(base, "themes", "dark_orange.json"))
win.show()
sys.exit(app.exec())

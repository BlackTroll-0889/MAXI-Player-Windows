import os, subprocess
from PyQt6.QtGui import QPixmap, QPainter, QColor, QFont
from PyQt6.QtCore import Qt

def extract_cover(uri, accent="#ff8800"):
    try:
        tmp = "/tmp/my_maks_cover.jpg"
        if os.path.exists(tmp): os.remove(tmp)
        if os.path.isfile(uri):
            subprocess.run(
                ["ffmpeg", "-y", "-i", uri, "-an", "-vcodec", "mjpeg", "-frames:v", "1", tmp],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            if os.path.exists(tmp) and os.path.getsize(tmp) > 100:
                return QPixmap(tmp).scaled(76, 76, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    except Exception:
        pass
    pm = QPixmap(76, 76)
    pm.fill(QColor("#101318"))
    p = QPainter(pm)
    p.setPen(QColor(accent))
    p.setFont(QFont("sans-serif", 22, QFont.Weight.Bold))
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, "⚡")
    p.end()
    return pm

def export_m3u(path, items):
    with open(path, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for it in items:
            f.write(f"#EXTINF:-1,{it['title']}\n{it['uri']}\n")

def import_m3u(path):
    res = []
    if not os.path.exists(path): return res
    title = None
    for line in open(path, encoding="utf-8", errors="ignore"):
        line = line.strip()
        if not line: continue
        if line.startswith("#EXTINF:"):
            title = line.split(",", 1)[-1].strip()
        elif not line.startswith("#"):
            res.append({"title": title or os.path.basename(line), "uri": line})
            title = None
    return res

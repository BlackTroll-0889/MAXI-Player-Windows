import os
from PyQt6.QtGui import QPixmap, QPainter, QColor, QIcon, QPen, QLinearGradient, QPainterPath
from PyQt6.QtCore import Qt, QRectF, QPointF

def build_themed_app_icon(accent_hex: str = "#ff8800", bg_hex: str = "#0f1218") -> QIcon:
    pix = QPixmap(128, 128)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    ac = QColor(accent_hex)
    bg = QColor(bg_hex)
    h, s, v, a = ac.getHsv()
    ac2 = QColor.fromHsv((h + 28) % 360 if h >= 0 else 200, max(160, s), min(255, v + 25), a)

    grad = QLinearGradient(0, 0, 128, 128)
    grad.setColorAt(0.0, ac)
    grad.setColorAt(1.0, ac2)

    p.setBrush(bg)
    p.setPen(QPen(grad, 6.0))
    p.drawRoundedRect(QRectF(8, 8, 112, 112), 26, 26)

    for i, bh in enumerate([36, 62, 78, 52, 42]):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad if i % 2 == 0 else ac)
        p.drawRoundedRect(QRectF(26 + i * 16.5, 100 - bh, 10.5, bh), 5.0, 5.0)
    p.end()
    return QIcon(pix)

def build_menu_icon(kind: str, accent_hex: str = "#ff8800") -> QIcon:
    pix = QPixmap(24, 24)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    ac = QColor(accent_hex)
    pen = QPen(ac, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if kind == "play":
        path = QPainterPath()
        path.moveTo(7, 5); path.lineTo(19, 12); path.lineTo(7, 19); path.closeSubpath()
        p.setBrush(ac); p.drawPath(path)
    elif kind == "folder":
        p.drawRoundedRect(QRectF(3, 6, 18, 13), 2.5, 2.5)
        p.drawLine(3, 9, 11, 9); p.drawLine(10, 6, 12, 9)
    elif kind == "file":
        p.drawRoundedRect(QRectF(5, 3, 14, 18), 2, 2)
        p.drawLine(9, 9, 15, 9); p.drawLine(9, 13, 15, 13)
    elif kind == "radio":
        p.drawEllipse(QPointF(12, 12), 2.5, 2.5)
        p.drawArc(QRectF(7, 7, 10, 10), 45*16, 90*16)
        p.drawArc(QRectF(7, 7, 10, 10), 225*16, 90*16)
        p.drawArc(QRectF(3, 3, 18, 18), 45*16, 90*16)
        p.drawArc(QRectF(3, 3, 18, 18), 225*16, 90*16)
    elif kind == "eq":
        for x, y1, y2 in [(6, 5, 19), (12, 9, 19), (18, 4, 19)]:
            p.drawLine(x, y1, x, y2)
            p.setBrush(ac); p.drawEllipse(QPointF(x, y1 + 3), 2.2, 2.2); p.setBrush(Qt.BrushStyle.NoBrush)
    elif kind == "theme":
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        for dx, dy in [(-3, -3), (3, -3), (-3, 3), (3, 3)]:
            p.setBrush(ac); p.drawEllipse(QPointF(12 + dx, 12 + dy), 1.5, 1.5)
    elif kind == "lang":
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        p.drawEllipse(QPointF(12, 12), 4.0, 8.5)
        p.drawLine(4, 12, 20, 12)
    elif kind == "fav":
        path = QPainterPath()
        pts = [(12,3),(14.8,8.8),(21,9.6),(16.5,14),(17.6,20.2),(12,17.2),(6.4,20.2),(7.5,14),(3,9.6),(9.2,8.8)]
        path.moveTo(*pts[0])
        for pt in pts[1:]: path.lineTo(*pt)
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "pulse":
        p.drawRoundedRect(QRectF(4, 4, 16, 16), 3.5, 3.5)
        p.drawRoundedRect(QRectF(8, 8, 8, 8), 1.5, 1.5)
    elif kind == "sort":
        p.drawLine(7, 5, 7, 19); p.drawLine(4, 8, 7, 5); p.drawLine(10, 8, 7, 5)
        p.drawLine(17, 5, 17, 19); p.drawLine(14, 16, 17, 19); p.drawLine(20, 16, 17, 19)
    elif kind == "info":
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        p.drawLine(12, 11, 12, 16); p.drawPoint(12, 8)
    elif kind == "ab":
        p.drawRoundedRect(QRectF(4, 6, 16, 12), 4, 4)
        p.drawLine(9, 12, 15, 12)
    elif kind == "time":
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        p.drawLine(12, 7, 12, 12); p.drawLine(12, 12, 16, 14)
    elif kind == "share":
        p.drawEllipse(QPointF(17, 6), 2.3, 2.3)
        p.drawEllipse(QPointF(7, 12), 2.3, 2.3)
        p.drawEllipse(QPointF(17, 18), 2.3, 2.3)
        p.drawLine(9, 11, 15, 7); p.drawLine(9, 13, 15, 17)
    elif kind == "zip":
        p.drawRoundedRect(QRectF(5, 4, 14, 16), 2.5, 2.5)
        p.drawLine(12, 4, 12, 14); p.drawLine(9, 11, 12, 14); p.drawLine(15, 11, 12, 14)
    elif kind == "settings":
        p.drawEllipse(QPointF(12, 12), 4.0, 4.0)
        p.drawEllipse(QPointF(12, 12), 8.0, 8.0)
    elif kind == "del":
        p.drawLine(6, 7, 18, 7); p.drawRoundedRect(QRectF(7, 7, 10, 12), 1.5, 1.5)
        p.drawLine(10, 4, 14, 4)
    else:
        p.drawEllipse(QPointF(12, 12), 4.0, 4.0)

    p.end()
    return QIcon(pix)

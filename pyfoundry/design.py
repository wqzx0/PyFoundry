"""Shared visual language for the desktop application."""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QPushButton

LINES = {
    "brand": [[(12, 2), (22, 7), (12, 12), (2, 7), (12, 2)], [(2, 12), (12, 17), (22, 12)],
              [(2, 17), (12, 22), (22, 17)]],
    "build": [[(12, 2), (21, 7), (21, 17), (12, 22), (3, 17), (3, 7), (12, 2)],
              [(3, 7), (12, 12), (21, 7)], [(12, 12), (12, 22)]],
    "history": [[(2, 4), (2, 10), (8, 10)], [(2, 10), (5, 5), (10, 3), (16, 4),
                (20, 8), (21, 14), (18, 19), (12, 21), (6, 19), (4, 16)], [(12, 7), (12, 12), (16, 14)]],
    "settings": [[(3, 7), (9, 7)], [(13, 7), (21, 7)], [(3, 17), (14, 17)], [(18, 17), (21, 17)]],
    "folder": [[(2, 5), (9, 5), (12, 8), (22, 8), (22, 20), (2, 20), (2, 5)]],
    "plus": [[(12, 4), (12, 20)], [(4, 12), (20, 12)]],
    "copy": [[(8, 8), (21, 8), (21, 21), (8, 21), (8, 8)], [(3, 16), (3, 3), (16, 3)]],
    "save": [[(4, 3), (16, 3), (21, 8), (21, 21), (4, 21), (4, 3)],
             [(8, 3), (8, 9), (15, 9), (15, 3)], [(8, 21), (8, 14), (17, 14), (17, 21)]],
    "upload": [[(12, 16), (12, 3)], [(6, 9), (12, 3), (18, 9)], [(3, 15), (3, 21), (21, 21), (21, 15)]],
    "play": [[(6, 4), (20, 12), (6, 20), (6, 4)]],
    "stop": [[(5, 5), (19, 5), (19, 19), (5, 19), (5, 5)]],
    "close": [[(5, 5), (19, 19)], [(19, 5), (5, 19)]],
    "file": [[(5, 2), (14, 2), (20, 8), (20, 22), (5, 22), (5, 2)],
             [(14, 2), (14, 8), (20, 8)], [(9, 13), (16, 13)], [(9, 17), (14, 17)]],
}


@lru_cache
def icon(key, color="#E4E4E7"):
    pixmap = QPixmap(72, 72)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(3, 3)
    painter.setPen(QPen(QColor(color), 1.65, Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    for points in LINES[key]:
        painter.drawPolyline(QPolygonF([QPointF(*point) for point in points]))
    if key == "settings":
        painter.drawEllipse(QPointF(11, 7), 2, 2)
        painter.drawEllipse(QPointF(16, 17), 2, 2)
    painter.end()
    return QIcon(pixmap)


def button(text, action, symbol=None, style=""):
    widget = QPushButton(text)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.setObjectName(style)
    if symbol:
        widget.setIcon(icon(symbol, "#101012" if style == "primary" else "#E4E4E7"))
    widget.clicked.connect(action)
    return widget


def theme(app):
    for path in Path(__file__).with_name("fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(path))
    app.setFont(QFont("Geist", 10))
    app.setWindowIcon(icon("brand"))
    app.setStyle("Fusion")
    app.setStyleSheet("""
        QWidget { background: #09090B; color: #FFFFFF; font-size: 13px; }
        QLabel, QCheckBox { background: transparent; }
        QLabel#muted { color: #A1A1AA; font-size: 12px; }
        QLabel#title { font-size: 26px; font-weight: 650; }
        QLabel#brand { font-size: 20px; font-weight: 650; }
        QLabel#heading { font-size: 15px; font-weight: 600; }
        QLabel#mono, QPlainTextEdit, QLineEdit#command { font-family: "Geist Mono"; font-size: 12px; }
        QFrame#sidebar { background: #111113; border-right: 1px solid #27272A; }
        QFrame#card, QFrame#drop { background: #18181B; border: 1px solid #27272A; border-radius: 12px; }
        QFrame#drop { border: 1px dashed #52525B; }
        QFrame#drop[active="true"] { border-color: white; background: #27272A; }
        QPushButton, QLineEdit, QListWidget, QPlainTextEdit {
            background: #111113; border: 1px solid #343438; border-radius: 7px; padding: 7px 10px;
            selection-background-color: #49494F; selection-color: white;
        }
        QPushButton { font-weight: 500; background: #222225; min-height: 18px; }
        QPushButton:hover { background: #303034; border-color: #52525B; }
        QPushButton:pressed { background: #3F3F46; }
        QPushButton:disabled, QLineEdit:disabled { color: #71717A; border-color: #27272A; }
        QPushButton:focus, QLineEdit:focus, QListWidget:focus { border-color: #A1A1AA; }
        QPushButton#primary { background: white; color: #09090B; font-weight: 650; padding: 9px 18px; }
        QPushButton#primary:hover { background: #E4E4E7; }
        QPushButton#primary:disabled { background: #3F3F46; color: #A1A1AA; }
        QPushButton#nav { text-align: left; background: transparent; border: 1px solid transparent;
            color: #A1A1AA; padding: 11px 14px; }
        QPushButton#nav:checked, QPushButton#nav:hover { color: white; background: #27272A; }
        QPushButton#segment { color: #A1A1AA; background: #111113; }
        QPushButton#segment:checked { color: white; background: #343438; border-color: #52525B; }
        QListWidget::item { padding: 6px; border-radius: 4px; }
        QListWidget::item:hover { background: #27272A; }
        QScrollBar:vertical { width: 7px; background: transparent; }
        QScrollBar:horizontal { height: 7px; background: transparent; }
        QScrollBar::handle { background: #3F3F46; border-radius: 3px; min-height: 25px; min-width: 25px; }
        QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
        QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
        QToolTip { color: white; background: #18181B; border: 1px solid #3F3F46; padding: 6px; }
    """)

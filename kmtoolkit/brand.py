"""KM artwork in a 64-unit coordinate system. Render each Windows size separately."""
from PySide6.QtCore import Qt, QPointF, QBuffer, QIODevice
from PySide6.QtGui import QPixmap,QPainter,QColor,QPolygonF,QIcon
import struct

SIZES=(16,20,24,32,40,48,64,96,128,256)

def mark(size):
    image=QPixmap(size,size)
    image.fill(Qt.transparent)
    p=QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size/64,size/64)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#171a22"))
    p.drawRoundedRect(0,0,64,64,13,13)
    def shape(color,*points):
        p.setBrush(QColor(color))
        p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in points]))
    shape("#ff374b",(10,17),(17,17),(15,29),(26,17),(35,17),(21,32),(30,47),(21,47),(14,35),(12,47),(5,47))
    shape("#f7f9ff",(36,17),(43,17),(46,30),(54,17),(61,17),(56,47),(49,47),(52,31),(44,43),(40,31),(37,47),(30,47))
    p.end()
    return image

def icon():
    i=QIcon()
    for n in SIZES:i.addPixmap(mark(n))
    return i

def write_icon(path):
    header=struct.pack("<HHH",0,1,len(SIZES))
    data=b""
    for n in SIZES:
        buf=QBuffer()
        buf.open(QIODevice.WriteOnly)
        assert mark(n).save(buf,"PNG")
        png=bytes(buf.data())
        header+=struct.pack("<BBBBHHII",n%256,n%256,0,0,1,32,len(png),6+16*len(SIZES)+len(data))
        data+=png
    path.write_bytes(header+data)

STYLE="""
QWidget {color:#f4f6fa;background:#101217;font:14px "Segoe UI","DejaVu Sans"}
QLabel {background:transparent}
QLabel#title {font-size:30px;font-weight:700;letter-spacing:-1px}
QLabel#heading {font-size:18px;font-weight:600}
QLabel#muted {color:#aeb7c8}
QLabel#accent {color:#ff6371;font-size:12px;font-weight:bold;letter-spacing:1px}
QFrame#panel {background:#191c23;border:1px solid #303540;border-radius:14px}
QPushButton,QComboBox {background:#222630;border:1px solid #373c48;border-radius:8px;padding:10px 13px;font-weight:600}
QPushButton:hover,QPushButton:focus {background:#313641;border-color:#ff6875}
QPushButton#main {background:#ce2037;border-color:#e93549;color:white}
QPushButton#main:hover,QPushButton#main:focus {background:#e32c43;border-color:white}
QPushButton:disabled,QPushButton#main:disabled {color:#88909c;background:#222630;border-color:#303540}
QCheckBox {spacing:9px;padding:5px 0}
QCheckBox::indicator {width:16px;height:16px;border:2px solid #969fb2;border-radius:5px;background:#20252d}
QCheckBox::indicator:checked {background:#e12c45;border:2px solid #ff9ca7}
QCheckBox::indicator:focus {border-color:white}
QProgressBar {height:7px;border:0;background:#303540;border-radius:3px}
QProgressBar::chunk {background:#fa4055;border-radius:3px}
QPlainTextEdit,QLineEdit {background:#15181e;border:1px solid #393f4a;border-radius:6px;padding:6px}
"""

def label(text,style="",wrap=False):
    from PySide6.QtWidgets import QLabel
    w=QLabel()
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(style)
    w.setWordWrap(wrap)
    w.setText(text)
    return w

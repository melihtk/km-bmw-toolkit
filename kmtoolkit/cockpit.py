"""Lightweight Qt graphics for the offline desktop. No timers at rest."""
import sys
from .limits import tooltip
from PySide6.QtCore import Qt, QRectF, QPointF, QVariantAnimation, QEasingCurve, QAbstractTableModel
from PySide6.QtGui import (QPainter, QColor, QPen, QPainterPath, QLinearGradient,
                           QRadialGradient, QIcon, QPixmap, QFont)
from PySide6.QtWidgets import QWidget, QPushButton, QSizePolicy, QListWidget

ACCENT = '#ff3949'
COLORS = {'FEHLT':'#ff8087','OFFEN':'#b7c5db','MEHRDEUTIG':'#efbc65','VORHANDEN':'#68d7ae'}
STYLE = """
QWidget {font:13px 'Segoe UI','Inter','DejaVu Sans'; color:#f6f6f8; background:transparent}
QWidget#root,QWidget#canvas,QScrollArea {background:#0d0e11;border:0}
QFrame#rail {background:#131418;border-right:1px solid #292b31}
QFrame#panel {background:#16171c;border:1px solid #2b2d34;border-radius:11px}
QLabel#brand {font-size:21px;font-weight:800;letter-spacing:-1px}
QLabel#title {font-size:32px;font-weight:750;letter-spacing:-1px}
QLabel#hint,QCheckBox {color:#abb0bb;font-size:12px}
QLabel#caption {color:#969ba7;font-size:11px;font-weight:650;letter-spacing:1.4px}
QLabel#code {font:12px 'Consolas','DejaVu Sans Mono'; color:#a1a6b2}
QLabel#badge {color:#d0d4dd;background:#202228;border:1px solid #393c45;border-radius:12px;padding:4px 11px;font-size:11px;font-weight:600}
QLabel#status {font-size:13px;color:#d1d5df}
QLabel#heading {font-size:17px;font-weight:700}
QLabel#counter {font-size:13px;font-weight:600}
QPushButton,QComboBox,QLineEdit {border-radius:7px;padding:7px 12px;background:#202127;border:1px solid #34363e}
QPushButton {font-weight:600}
QPushButton:hover,QComboBox:hover,QLineEdit:hover {background:#2c2e35;border-color:#50525d}
QPushButton:focus,QComboBox:focus,QLineEdit:focus,QTableView:focus {border:1px solid #ff646f}
QPushButton:pressed {background:#3e2229}
QPushButton:disabled,QComboBox:disabled,QLineEdit:disabled {color:#858996;background:#191a1f;border-color:#2a2b32}
QPushButton#primary {background:#d91930;color:white;border:1px solid #f93549;padding:8px 20px}
QPushButton#primary:hover {background:#ef243d}
QPushButton#primary:pressed {background:#ae1325}
QPushButton#primary:disabled {background:#402029;color:#ca9299;border-color:#50252e}
QPushButton#quiet {text-align:left;background:transparent;border-color:transparent;color:#c6cad2;padding:8px}
QPushButton#quiet:hover,QPushButton#quiet:focus {background:#23252b;border-color:#555864}
QPushButton#quiet:disabled {color:#7c828e}
QListWidget {outline:0;border:1px solid transparent}
QListWidget::item:selected:focus {border:1px solid #a04450}
QListWidget::item {padding:8px 10px;border-radius:7px;margin:2px;color:#c3c6d0}
QListWidget::item:hover {background:#202227}
QListWidget::item:selected {background:#391c24;color:#fff;font-weight:700}
QTabWidget::pane {border:1px solid #2b2d34;border-radius:7px;background:#15161a}
QTabBar::tab {padding:10px 13px;color:#adb2bd;font-weight:600;border-bottom:2px solid transparent}
QTabBar::tab:selected {color:white;border-bottom:2px solid #ff3949}
QTabBar::tab:hover {color:white;background:#1c1d23}
QPlainTextEdit {border:0;padding:10px;font:13px 'Consolas','DejaVu Sans Mono';selection-background-color:#793343}
QTableView {outline:0;border:1px solid transparent;selection-background-color:#332129;alternate-background-color:#191a20}
QTableView::item {padding-left:7px;border-bottom:1px solid #24262e}
QHeaderView::section {background:#21232a;color:#bdc2cd;border:0;padding:7px 10px;font-size:12px;font-weight:600}
QScrollBar:vertical {background:#14151a;width:9px}
QScrollBar::handle:vertical {background:#484c56;border-radius:4px;min-height:28px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QComboBox QAbstractItemView,QToolTip,QMessageBox,QFileDialog {background:#22232a;color:white;selection-background-color:#883142}
QCheckBox::indicator {height:14px;width:14px;border:1px solid #737780;border-radius:4px}
QCheckBox::indicator:checked {background:#f03648;border:3px solid #742635}
"""

def motion(widget, setter, duration):
    anim = QVariantAnimation(widget)
    anim.setDuration(duration)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim.valueChanged.connect(setter)
    return anim


def icon(kind):
    pix = QPixmap(44,44)
    pix.fill(Qt.GlobalColor.transparent)
    pix.setDevicePixelRatio(2)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor('#c4c8d2'),1.45))
    if kind == 'SWE':
        p.drawPolyline([QPointF(x,y) for x,y in [(2,17),(2,5),(8,5),(10,7),(20,7),(20,17),(2,17)]])
    elif kind in ('TAL','SVT','Log'):
        p.drawRoundedRect(QRectF(4,2,14,18),2,2)
        for i in range(3):
            p.drawLine(7,7+i*4,12 if i==2 else 15,7+i*4)
    else:
        p.drawRoundedRect(QRectF(2,4,18,12),2,2)
        p.drawLine(7,19,15,19)
        p.drawLine(5,13,17,13)
    p.end()
    return QIcon(pix)


class Source(QPushButton):
    def __init__(self,key,title,description):
        super().__init__()
        self.key, self.description, self.path = key, description, None
        self.setText(title)
        self.setAccessibleName(title+" wählen")
        self.glyph = icon(key)
        self.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
        self.setFixedHeight(75)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.amount = 0.
        self.reduced = False
        self.anim = motion(self,self.set_amount,145)

    def set_amount(self,val):
        self.amount = val
        self.update()

    def animate(self,end):
        self.anim.stop()
        if self.reduced:
            self.set_amount(end)
        else:
            self.anim.setStartValue(self.amount)
            self.anim.setEndValue(end)
            self.anim.start()

    def enterEvent(self,event):
        self.animate(1.)
        super().enterEvent(event)

    def leaveEvent(self,event):
        self.animate(0.)
        super().leaveEvent(event)

    def bind(self,path):
        self.path = path
        self.setToolTip(tooltip(path) if path else self.description)
        self.setAccessibleDescription(self.toolTip())
        self.update()

    def paintEvent(self,event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        a = self.amount
        bg = QColor(25+int(17*a),26+int(6*a),31+int(7*a))
        p.setBrush(bg if not self.isDown() else QColor('#471e28'))
        p.setPen(QPen(QColor(ACCENT if self.hasFocus() or a>.6 else '#373943'),1.2))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),9,9)
        self.glyph.paint(p,14,13,20,20)
        font = self.font()
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.setPen(QColor('#fafafa'))
        p.drawText(42,28,self.text())
        p.setPen(QPen(QColor(ACCENT if self.path or a>.3 else '#acb1bb'),1.6))
        x = self.width()-21
        p.drawLine(x-5,23,x+5,23)
        if not self.path:
            p.drawLine(x,18,x,28)
        else:
            p.drawLine(x+1,19,x+5,23)
            p.drawLine(x+1,27,x+5,23)
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.Normal)
        p.setFont(font)
        p.setPen(QColor('#e2e4eb' if self.path else '#a3a8b4'))
        desc = self.path.name if self.path else self.description
        p.drawText(15,55,p.fontMetrics().elidedText(desc,Qt.TextElideMode.ElideMiddle,self.width()-30))
        p.end()


class Coupe(QWidget):
    """A decorative line drawing. The small one-shot glint follows profile changes."""
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(105)
        self.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Expanding)
        self.phase = 1.
        self.anim = motion(self,self.set_phase,440)
        self.anim.setStartValue(0.)
        self.anim.setEndValue(1.)

    def set_phase(self,value):
        self.phase=value
        self.update()

    def play(self,stop=False):
        self.anim.stop()
        if stop:
            self.set_phase(1.)
        else:
            self.anim.start()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f=min(self.width()/460,self.height()/132)
        p.translate(self.width()-460*f,(self.height()-132*f)/2)
        p.scale(f,f)
        glow=QRadialGradient(315,84,176)
        glow.setColorAt(0,QColor('#59222a'))
        glow.setColorAt(1,QColor(32,12,18,0))
        p.fillRect(QRectF(0,0,460,132),glow)
        for n in range(17):
            p.setPen(QColor(254,70,82,13+n))
            p.drawLine(190+n*15,9,115+n*15,121)
        grad=QLinearGradient(0,24,0,104)
        for t,c in [(0,'#595b65'),(.24,'#23262c'),(.45,'#474951'),(.52,'#202127'),(1,'#0d0e10')]:
            grad.setColorAt(t,QColor(c))
        def path(points,color,width=1,fill=None):
            a=QPainterPath(QPointF(*points[0]))
            for pt in points[1:]:
                if len(pt)==2:
                    a.lineTo(*pt)
                else:
                    a.cubicTo(*pt)
            if fill:
                p.fillPath(a,fill)
            p.setPen(QPen(QColor(color),width))
            p.drawPath(a)
        path([(8,107),(440,107)],'#76242e',1)
        path([(45,98),(45,84),(52,78),(55,55),(91,51),(130,39,147,20,198,20),
              (245,18,271,41,299,52),(339,54,383,59,409,73),(421,78),(426,98),
              (396,101),(380,101),(378,53,311,53,311,101),(169,101),
              (169,53,102,53,101,101),(45,98)],'#737581',1,grad)
        path([(110,53),(146,34,168,21,207,25),(238,26,265,42,284,53),(110,53)],'#93959f',1,QColor('#0d1016'))
        path([(190,24),(179,54),(188,54),(196,24)],'#272931',1,QColor('#33363f'))
        path([(67,63),(142,62,253,56,374,65)],'#babac1',1)
        path([(185,55),(180,81),(187,93),(283,91),(288,57)],'#101113',1)
        path([(202,66),(217,65)],'#92949d',2)
        path([(173,97),(307,95)],'#c13948',1.5)
        path([(18,58),(72,58),(85,64),(53,64)],'#fa3046',2)
        path([(386,71),(396,78),(416,78)],'#e8ecf4',2)
        path([(402,92),(424,88)],'#6c707b',2)
        for x in (135,346):
            p.setBrush(QColor('#0a0b0e'))
            for size,c in [(28,'#373942'),(21,'#868791'),(17,'#33353e'),(5,'#bb3441')]:
                p.setPen(QPen(QColor(c),1.4))
                p.drawEllipse(QPointF(x,87),size,size)
            p.save()
            p.translate(x,87)
            for _ in range(10):
                p.rotate(36)
                p.setPen(QPen(QColor('#656872'),2))
                p.drawLine(5,0,19,4)
            p.restore()
        if self.phase < 1:
            x=-55+580*self.phase
            flare=QRadialGradient(x,60,54)
            flare.setColorAt(0,QColor(255,70,76,118))
            flare.setColorAt(1,QColor(255,70,76,0))
            p.fillRect(QRectF(0,0,460,132),flare)
        p.end()


class FileModel(QAbstractTableModel):
    titles = ("Dateiname","Befund","Quelle","Andere Versionen")

    def __init__(self,parent):
        super().__init__(parent)
        self.rows = []

    def select(self,rows):
        self.beginResetModel()
        self.rows=rows
        self.endResetModel()

    def rowCount(self,parent=None):
        return len(self.rows)

    def columnCount(self,parent=None):
        return len(self.titles)

    def headerData(self,s,orientation,role):
        if role == Qt.ItemDataRole.DisplayRole and orientation==Qt.Orientation.Horizontal:
            return self.titles[s]

    def data(self,index,role):
        if not index.isValid():
            return
        r=self.rows[index.row()]
        col=index.column()
        if role == Qt.ItemDataRole.ForegroundRole and col==1:
            return QColor(COLORS[r["status"]])
        if role == Qt.ItemDataRole.FontRole and col==0:
            return QFont("Consolas" if sys.platform=="win32" else "DejaVu Sans Mono",10)
        if role in (Qt.ItemDataRole.DisplayRole,Qt.ItemDataRole.ToolTipRole):
            sources=list(dict.fromkeys(o["source"]+(" Z. "+str(o["line"]) if o["source"]=="Log" else "") for o in r["origins"]))
            versions=r["other_versions"]
            if role == Qt.ItemDataRole.DisplayRole:
                versions=[v.rsplit(".",1)[-1] for v in versions]
            cell = (r["filename"],r["status"].capitalize(),", ".join(sources),
                    ", ".join(versions) or "—")[col]
            return tooltip(cell) if role==Qt.ItemDataRole.ToolTipRole else cell




class ProfileList(QListWidget):
    def __init__(self):
        super().__init__()
        self.reduced=False
        self.marker=QWidget(self.viewport())
        self.marker.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.marker.setStyleSheet("background:#ff3949;border-radius:2px")
        self.marker.setFixedSize(4,26)
        self.slide=motion(self,lambda y:self.marker.move(2,round(y)),185)
        self.currentRowChanged.connect(self.position_marker)
        self.verticalScrollBar().valueChanged.connect(lambda *_:self.position_marker(instant=True))

    def position_marker(self,*_,instant=False):
        item=self.currentItem()
        if not item:
            return
        target=self.visualItemRect(item).center().y()-13
        self.slide.stop()
        if instant or self.reduced or not self.isVisible():
            self.marker.move(2,target)
        else:
            self.slide.setStartValue(float(self.marker.y()))
            self.slide.setEndValue(float(target))
            self.slide.start()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.position_marker(instant=True)

    def showEvent(self,event):
        super().showEvent(event)
        self.position_marker(instant=True)

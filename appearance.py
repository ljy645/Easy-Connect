"""Window chrome, preferences and colors for both native and owner-drawn widgets."""
from PySide6.QtCore import Qt,QEvent,QObject,QSize,QRectF,QPointF,QTimer
from PySide6.QtGui import QFont,QFontDatabase,QPainter,QPen,QPalette,QIcon,QColor
from PySide6.QtWidgets import (QApplication,QFrame,QWidget,QLabel,QHBoxLayout,
                               QVBoxLayout,QPushButton,QAbstractButton,QSizePolicy)
from desktop import segments,symbol
from engine import read_json,write_json

DEFAULTS={"theme":"system","close":"tray","motion":"yes","refresh":"1","start":"window",
          "remember":"yes","glass":"blur"}
OPTIONS={
    "theme":{"system":"跟随系统","light":"浅色","dark":"深色"},
    "close":{"tray":"收起到托盘","quit":"退出程序"},
    "motion":{"yes":"平滑","no":"即时"},
    "refresh":{"1":"1 秒","2":"2 秒","5":"5 秒"},
    "start":{"window":"显示窗口","tray":"仅托盘"},
    "remember":{"yes":"记住","no":"默认"},
    "glass":{"mica":"云母","blur":"磨砂","off":"纯色"}
}


def preferences(path):
    obj=read_json(path,{})
    return {k:obj[k] if obj.get(k) in OPTIONS[k] else default for k,default in DEFAULTS.items()}


def is_dark():
    return bool(QApplication.instance().property("ecDark"))


INK={
    "#667185":"#a5b2c6","#687386":"#a6b2c7","#182334":"#f0f4fb","#6a7587":"#a2aec0",
    "#c2cad6":"#77849a","#2067d4":"#76b9ff","#078064":"#54d6b2","#8350c0":"#c7a1ff",
    "#b62b40":"#ff8f9a","#087b67":"#5bd6be","#356fc8":"#82b7ff","#9ca6b5":"#8996ae",
    "#35435b":"#e0e8f5","#788496":"#a6b4c7","#eff1f5":"#181d27","#dce1e9":"#121721",
    "#ffffff":"#394456","#daf7e9":"#164638","#dfebff":"#1c406a","#ffe4e7":"#582c3a",
    "#31415a":"#ecf2ff","#097354":"#76e3bf","#155dcb":"#87c5ff","#555f70":"#b3bed1",
    "#f5f8ff":"#2a3446","#edf0f5":"#343c4c","#078060":"#5cd9b1","#205ccc":"#83bbff",
    "#235ed4":"#8abdff","#75849d":"#a2aec0","#c63741":"#ff8c99"
}


def ink(value):
    return QColor(INK.get(value,value) if is_dark() else value)


def interface_font(size=14,bold=False):
    f=QFont()
    f.setFamilies(["Source Han Sans SC","Microsoft YaHei UI","Noto Sans SC","Segoe UI"])
    f.setPixelSize(size)
    f.setWeight(QFont.Medium if bold else QFont.Normal)
    f.setHintingPreference(QFont.PreferNoHinting)
    f.setStyleStrategy(QFont.PreferAntialias|QFont.NoSubpixelAntialias|QFont.ContextFontMerging)
    return f


def update_theme(app,theme,style):
    dark=(theme=="dark" or theme=="system" and app.styleHints().colorScheme()==Qt.ColorScheme.Dark)
    app.setProperty("ecDark",dark)
    app.setFont(interface_font())
    p=QPalette()
    for role,light,night in [
        ("Window","#f4f6fa","#141821"),("WindowText","#202637","#edf1fa"),
        ("Base","#ffffff","#202633"),("AlternateBase","#f5f8fc","#252d3b"),
        ("Text","#182334","#eff4fb"),("Button","#ffffff","#2c3342"),
        ("ButtonText","#202637","#eff4fb"),("PlaceholderText","#748299","#94a1b6"),
        ("ToolTipBase","#172030","#303b50"),("ToolTipText","#ffffff","#f3f6ff"),
        ("Highlight","#176ce0","#23569a"),("HighlightedText","#ffffff","#ffffff"),
        ("Light","#fafbff","#333b4b"),("Dark","#9aa5b6","#141821")]:
        p.setColor(getattr(QPalette.ColorRole,role),QColor(night if dark else light))
    app.setPalette(p)
    from shellfx import EXTRA,EXTRA_NIGHT
    app.setStyleSheet(style+BASE+(NIGHT if dark else "")+EXTRA+(EXTRA_NIGHT if dark else ""))
    return dark


BASE="""
* { font-family: "Source Han Sans SC","Microsoft YaHei UI","Noto Sans SC"; }
QLabel#wordmark {font-family:"Segoe UI Variable Display","Segoe UI";font-size:19px;font-weight:650;letter-spacing:-0.45px;}
QLabel#big { font-family:"Source Han Sans SC","Microsoft YaHei UI";font-size:25px;font-weight:600; }
QLabel#category {font-size:12px;font-weight:500;color:#677286;padding-left:10px;}
QLabel#hint { font-size:13px; color:#647087; }
QLabel#ok,QLabel#warn { font-size:13px;font-weight:500; }
QFrame#chrome { background:#f6f7fa;border-bottom:1px solid #dee4ee; }
QFrame#chrome QPushButton#sideToggle {border:0;background:transparent;padding:0;border-radius:7px;}
QFrame#chrome QPushButton#sideToggle:hover {background:#e5eaf3;}
QPushButton#choice:checked {font-weight:500;color:#155dbe;}
QPushButton#choice:focus{border:1px solid transparent;}
QPushButton#choice:checked:focus{border:1px solid #dfe4ec;}
QPushButton#sectionNav {padding:9px 12px;font-size:14px;min-height:23px;}
QPushButton#sectionNav:checked {font-weight:500;}
QPushButton#choice {font-size:13px;}
QPushButton#primary, QPushButton#run {font-weight:500;}
QLabel#pref {font-weight:500;font-size:14px;}
QLabel#note {font-size:12px;color:#68758a;}
QFrame#divider { background:#eaeef4;border:none; }
QLabel#section { font-size:16px;font-weight:500; }
QPushButton#ghost {font-size:13px;}
QMenu {padding:6px;border:1px solid #dae2ee;border-radius:8px;}
QMenu::item {padding:7px 20px;border-radius:5px;}
QMenu::item:selected{background:#e8f2ff;color:#125bc4;}
QToolTip {font-family:"Microsoft YaHei UI";font-size:13px;}
"""
NIGHT="""
* {color:#e9eef8;}
QFrame#chrome, QMainWindow, QDialog, QMessageBox, QWidget#main {background:#151922;}
QFrame#chrome {border-bottom:1px solid #2c3342;}
QFrame#side {background:qlineargradient(x1:0,y1:0,x2:0.85,y2:1,stop:0 #202c43,stop:0.64 #1b2232,stop:1 #242438);border-right:1px solid #30394a;}
QFrame#card,QFrame#listBox {background:#202633;border:1px solid #323b4c;}
QLabel#big,QLabel#section,QLabel#title,QLabel#pref {color:#f1f5fd;}
QLabel#hint,QLabel#category,QLabel#note,QLabel#sub {color:#a9b6ce;}
QLabel#ok{color:#60d9b5;} QLabel#warn{color:#ffbe77;} QLabel#blue{color:#84bfff;}
QFrame#divider {background:#343d4e;}
QPushButton,QComboBox,QLineEdit {background:#2a3242;border:1px solid #3a4559;color:#e7edf9;}
QPushButton:hover,QComboBox:hover,QLineEdit:focus {background:#303d55;color:#f4f8ff;border-color:#55719c;}
QPushButton:disabled, QPushButton#link:disabled, QPushButton#primary:disabled, QPushButton#run:disabled {color:#8c9ab2;background:#282f3c;border-color:#353d4e;}
QPushButton#sectionNav,QPushButton#ghost {color:#dae4f6;background:transparent;}
QPushButton#sectionNav:hover,QPushButton#ghost:hover,QFrame#chrome QPushButton#sideToggle:hover{background:#30394f;}
QPushButton#sectionNav:checked {background:#314566;color:#d9ecff;}
QFrame#segments {background:#262d3d;}
QPushButton#choice {background:transparent;color:#b9c4d8;}
QPushButton#choice:hover{background:#323d51;}
QPushButton#choice:checked,QPushButton#choice:checked:focus {background:#3c4b64;color:#eef5ff;border-color:#475978;}
QPushButton#choice:pressed {background:#485a76;}
QPushButton#link {color:#80b8ff;background:transparent;}
QPushButton#link:hover{background:#324361;}
QPushButton#run[running="true"]{background:#462632;color:#ffabb5;}
QPushButton#run[running="true"]:hover{background:#602e3c;}
QPushButton#run,QPushButton#primary {background:#246bdf;color:white;}
QPushButton#run:hover,QPushButton#primary:hover{background:#3279e9;}
QPushButton#add,QLineEdit#query {background:#272e3d;border-color:#343f53;}
QPushButton#add:hover,QLineEdit#query:focus {background:#2a3951;border-color:#537eb9;}
QPushButton#add:disabled{background:#242b3b;}
QTableWidget {background:#202633;selection-background-color:#2c4569;selection-color:#eff6ff;}
QHeaderView::section {background:#293143;color:#b6c6dc;}
QTableWidget::item {border-bottom:1px solid #30394a;}
QMenu,QListView,QComboBox QAbstractItemView {background:#232b3a;color:#e8effc;border-color:#374256;selection-background-color:#354a6b;selection-color:white;}
QMenu::item:selected {background:#344968;color:#f1f6ff;}
QScrollBar::handle:vertical {background:#4a586d;}
QToolTip {color:#f2f6ff;background:#343f53;}
"""


class CaptionButton(QAbstractButton):
    def __init__(self,kind,cb):
        super().__init__()
        self.kind=kind
        self.setFixedSize(45,35)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(cb)
        self.setAttribute(Qt.WA_Hover)
        self.describe()

    def describe(self):
        name={"min":"最小化","max":"还原" if self.window().isMaximized() else "最大化","close":"关闭"}[self.kind]
        self.setAccessibleName(name)
        self.setToolTip(name)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        hovered=self.underMouse() or self.isDown()
        close=self.kind=="close"
        if hovered:
            fill=QColor("#cd344f" if close else "#384356" if is_dark() else "#e1e6ef")
            p.setBrush(fill.darker(110) if self.isDown() else fill)
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(2,1,41,33),8,8)
        p.setPen(QPen(QColor("#ffffff" if close and hovered else "#d6dfef" if is_dark() else "#394354"),1.35,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        if self.kind=="min":
            p.drawLine(QPointF(17,18),QPointF(28,18))
        elif self.kind=="max":
            if self.window().isMaximized():
                p.drawPolyline([QPointF(20,14),QPointF(20,11),QPointF(29,11),QPointF(29,20),QPointF(26,20)])
                p.drawRoundedRect(QRectF(17,14,9,9),1,1)
            else:
                p.drawRoundedRect(QRectF(17,12,11,11),1.5,1.5)
        else:
            p.drawLine(QPointF(17.5,12.5),QPointF(27.5,22.5))
            p.drawLine(QPointF(17.5,22.5),QPointF(27.5,12.5))
        p.end()


class SidebarButton(QPushButton):
    progress=1.0

    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width()/2,self.height()/2)
        scale=.90 if self.isDown() else 1-.08*4*self.progress*(1-self.progress)
        p.scale(scale,scale)
        color=QColor("#b2c5e4" if is_dark() else "#596c85")
        p.setPen(QPen(color,1.5,Qt.SolidLine,Qt.RoundCap))
        p.drawRoundedRect(QRectF(-8,-6.8,16,13.6),2.6,2.6)
        p.setClipRect(QRectF(-7.3,-6.1,14.6,12.2))
        x=-8+5.7*self.progress
        p.setOpacity(self.progress)
        p.drawLine(QPointF(x,-6.4),QPointF(x,6.4))
        for y in (-2.4,.4):
            p.drawPoint(QPointF(x-2.85,y))
        p.end()


class Chrome(QFrame):
    def __init__(self,window,pix):
        super().__init__(window)
        self.host=window
        self.setObjectName("chrome")
        self.setFixedHeight(53)
        line=QHBoxLayout(self)
        line.setContentsMargins(20,0,9,0)
        line.setSpacing(1)
        logo=QLabel()
        logo.setPixmap(QIcon(pix).pixmap(QSize(29,29),self.devicePixelRatioF()))
        brand=QLabel("Easy Connect")
        brand.setObjectName("wordmark")
        for w in (brand,logo):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        line.addWidget(logo)
        line.addSpacing(9)
        line.addWidget(brand)
        line.addSpacing(23)
        self.toggle=SidebarButton()
        self.toggle.setObjectName("sideToggle")
        self.toggle.setFixedSize(31,31)
        self.toggle.setCursor(Qt.PointingHandCursor)
        self.toggle.setToolTip("收起侧栏   Ctrl+B")
        self.toggle.setAccessibleName("切换侧栏")
        self.toggle.clicked.connect(window.toggle_sidebar)
        line.addWidget(self.toggle)
        line.addStretch()
        self.online=QLabel("正在连接…")
        self.online.setAttribute(Qt.WA_TransparentForMouseEvents)
        line.addWidget(self.online)
        line.addSpacing(20)
        bar=QFrame()
        bar.setObjectName("divider")
        bar.setFixedSize(1,18)
        line.addWidget(bar)
        line.addSpacing(9)
        self.minimize=CaptionButton("min",window.showMinimized)
        self.maximize=CaptionButton("max",self.change_size)
        self.cross=CaptionButton("close",window.close)
        for w in (self.minimize,self.maximize,self.cross):
            line.addWidget(w)

    def change_size(self):
        self.host.showNormal() if self.host.isMaximized() else self.host.showMaximized()
        self.maximize.describe()

    def mouseDoubleClickEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.change_size()
            e.accept()

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.host.windowHandle().startSystemMove()
            e.accept()


class Edge(QWidget):
    """Keep system edge-resizing, including on high-DPI and multi-monitor desktops."""
    def __init__(self,host,edges):
        super().__init__(host)
        self.edges=edges
        h=bool(edges & (Qt.LeftEdge|Qt.RightEdge))
        v=bool(edges & (Qt.TopEdge|Qt.BottomEdge))
        same=bool(edges&Qt.LeftEdge)==bool(edges&Qt.TopEdge)
        self.setCursor((Qt.SizeFDiagCursor if same else Qt.SizeBDiagCursor) if h and v else
                       Qt.SizeHorCursor if h else Qt.SizeVerCursor)

    def position(self):
        w,h=self.window().width(),self.window().height()
        size=5
        x=0 if self.edges&Qt.LeftEdge else w-size if self.edges&Qt.RightEdge else size
        y=0 if self.edges&Qt.TopEdge else h-size if self.edges&Qt.BottomEdge else size
        self.setGeometry(x,y,size if x!=size else w-size*2,size if y!=size else h-size*2)
        self.setVisible(not self.window().isMaximized())
        self.raise_()

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.window().windowHandle().startSystemResize(self.edges)
            e.accept()


def edges(host):
    return [Edge(host,e) for e in (Qt.LeftEdge,Qt.RightEdge,Qt.TopEdge,Qt.BottomEdge,
            Qt.TopEdge|Qt.LeftEdge,Qt.TopEdge|Qt.RightEdge,Qt.BottomEdge|Qt.LeftEdge,
            Qt.BottomEdge|Qt.RightEdge)]


def settings_page(win):
    from shellfx import Selection
    page=win.page()
    title=QLabel("设置")
    title.setObjectName("big")
    page.addWidget(title)
    win.settings_buttons={}
    for heading,items in [
        ("外观与操作",[("theme","主题","跟随 Windows，或单独选择明暗外观"),
                       ("glass","窗口材质","磨砂让标题栏和侧栏微透，需开启系统透明效果"),
                       ("motion","滚动与动画","控制最小化与还原、滚轮缓动和分流切换动画"),
                       ("refresh","刷新间隔","同时影响速率采样和子进程检测")]),
        ("窗口与托盘",[("close","点击关闭按钮","收起到托盘后，分流和监测继续运行"),
                       ("start","打开程序时","再次打开程序可唤回主窗口"),
                       ("remember","窗口大小","下次打开时沿用上次的窗口尺寸")])]:
        card=QFrame()
        card.setObjectName("card")
        col=QVBoxLayout(card)
        col.setContentsMargins(22,16,22,14)
        col.setSpacing(5)
        h=QLabel(heading)
        h.setObjectName("section")
        h.setFixedHeight(28)
        col.addWidget(h)
        for i,(key,text,desc) in enumerate(items):
            if i:
                sep=QFrame()
                sep.setObjectName("divider")
                sep.setFixedHeight(1)
                col.addWidget(sep)
            holder=QWidget()
            holder.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
            row=QHBoxLayout(holder)
            row.setContentsMargins(0,0,0,0)
            words=QVBoxLayout()
            words.setSpacing(1)
            words.setAlignment(Qt.AlignVCenter)
            for t,n in ((text,"pref"),(desc,"note")):
                lab=QLabel(t)
                lab.setObjectName(n)
                words.addWidget(lab)
            row.addLayout(words,1)
            control,opts=segments(OPTIONS[key],win,lambda v,k=key:win.choose_pref(k,v),
                                  86 if len(OPTIONS[key])==3 else 101,text)
            control.setProperty("sliding",True)
            control.selection=Selection(control,opts.values(),"tabSelection")
            opts[win.prefs[key]].setChecked(True)
            win.settings_buttons[key]=opts
            row.addWidget(control)
            col.addWidget(holder,1)
        card.setMaximumHeight(355 if len(items)==4 else 280)
        page.addWidget(card,len(items))
    page.addStretch()
    below=QHBoxLayout()
    hint=QLabel("Easy Connect   4.11    ·    设置会自动保存在当前 Windows 用户下")
    hint.setObjectName("note")
    below.addWidget(hint)
    below.addStretch()
    reset=QPushButton("恢复默认偏好")
    reset.setObjectName("link")
    reset.clicked.connect(win.reset_prefs)
    below.addWidget(reset)
    page.addLayout(below)

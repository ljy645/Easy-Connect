import os
import sys
import time
import ssl
import socket
import ipaddress
from pathlib import Path
import psutil
from PySide6.QtCore import Qt, QTimer, QThread, Signal, QSize, QRectF, QPointF, QLockFile
from PySide6.QtGui import QIcon, QPixmap, QColor, QPainter, QPen, QLinearGradient, QPainterPath, QFont
from PySide6.QtWidgets import (
    QApplication, QWidget, QMainWindow, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QComboBox, QLineEdit,
    QStackedWidget, QDialog, QFileDialog, QMessageBox, QMenu, QSystemTrayIcon, QCompleter)
from diagnostics import Diagnostics, lookup_egress
from shellfx import material,Selection,SidebarClip,supported,window_motion,custom_frame,frame_padding
from engine import (ACTIONS, TYPES, MODES, STORE, compile_rules, Controller, normalize, action_title,
                    Problem, read_json, write_json)

from PySide6.QtCore import QEvent
from PySide6.QtNetwork import QLocalServer,QLocalSocket
from appearance import (preferences,DEFAULTS,settings_page,update_theme,Chrome,edges,ink)

from PySide6.QtGui import QShortcut, QKeySequence
from desktop import CHOICES, NAMES, discover, segments, symbol
from routing import Traffic, processes, inherited, expand, sample
from applist import AppList, Item, Glide

STYLE = """
* { font-family:"Segoe UI Variable Text","HarmonyOS Sans SC","Microsoft YaHei UI"; font-size: 14px; color:#1b2c47; }
QMainWindow, QDialog, QWidget#main { background:#f4f7fb; }
QLabel { background:transparent; }
QFrame#card { background:white; border:1px solid #dfe6ef; border-radius:14px; }
QFrame#top { background:white; border-bottom:1px solid #e0e6f0; }
QFrame#hero { background:#e9f2ff; border:1px solid #d6e5fc; border-radius:14px; }
QLabel#brand { font-family:"Segoe UI";font-weight:700;font-size:21px;letter-spacing:-0.6px; }
QLabel#title { font-size:22px; font-weight:700; }
QLabel#section { font-size:16px; font-weight:700; }
QLabel#hint { font-size:13px; color:#61738e; }
QLabel#blue { font-size:13px; color:#1858b6;font-weight:600; }
QLabel#ok { color:#08795d; font-size:13px; font-weight:600; }
QLabel#warn { color:#a35b09; font-size:13px; font-weight:600; }
QPushButton, QComboBox, QLineEdit { background:#fff; border:1px solid #d4dfec; border-radius:7px; padding:7px 13px; min-height:20px; }
QPushButton:hover, QComboBox:hover, QLineEdit:focus { background:#f5faff; border-color:#81a6eb; color:#1c59c5; }
QPushButton:pressed { background:#e7f0ff; }
QPushButton#primary { background:#215fe0; color:white; border:1px solid #215fe0; font-weight:600; padding:8px 20px; }
QPushButton#primary:hover { background:#174ec1; }
QPushButton#nav { border:none; font-weight:600; color:#58708d; padding:8px 18px; }
QPushButton#nav:checked { color:#1d5cd4; background:#e9f2ff; }
QPushButton#link { background:transparent; border:none; padding:4px 8px; color:#245dca; font-size:13px; }
QPushButton#link:hover { background:#edf4ff; }
QPushButton:disabled, QPushButton#link:disabled, QPushButton#primary:disabled { background:#edf1f7; color:#98a6bb; border-color:#e1e9f1; }
QComboBox { padding-right:19px; }
QComboBox QAbstractItemView, QListView, QMenu { background:white; selection-background-color:#e6efff; selection-color:#1d5cd4; padding:4px; }
QTableWidget { background:white; border:0px; outline:none; selection-background-color:#edf4ff; selection-color:#1a3764; }
QTableWidget::item { border-bottom:1px solid #edf1f6; padding:0px 10px; }
QHeaderView::section { background:#f5f8fc; border:0px; color:#61728b; font-size:13px; padding:9px 10px; font-weight:500; }
QScrollBar:vertical { width:9px; background:#f7f9fc; }
QScrollBar::handle:vertical { background:#c9d4e5; border-radius:4px; min-height:30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0;}
QToolTip {color:white; background:#21375a; padding:6px; border:none;}

QMainWindow, QDialog, QWidget#main { background:#f6f7fa; }
* { color:#1e2128; }
QFrame#side {
    background:qlineargradient(x1:0,y1:0,x2:0.6,y2:1,stop:0 #e1edfe,stop:0.52 #eaeefa,stop:1 #e6e5f6);
    border-right:1px solid #dcdfe9;
}
QLabel#wordmark { font-family:"Segoe UI Variable Display";font-weight:650;font-size:19px;letter-spacing:-0.48px; }
QLabel#category { color:#636b7a;font-size:12px;font-weight:600; }
QLabel#big { font-family:"HarmonyOS Sans SC","Microsoft YaHei UI";font-size:26px; font-weight:650; color:#16171b; }
QLabel#appTitle {font-family:"Segoe UI","Microsoft YaHei UI";font-weight:600;font-size:15px;}
QLabel#sub { font-size:12px; color:#6a707c; }
QLabel#hint { font-size:13px;color:#626877; }
QLabel#ok { color:#087559; }
QFrame#card,QFrame#listBox { border:1px solid #e3e5ea; background:white; border-radius:17px; }
QPushButton#sectionNav { border:0px; text-align:left; background:transparent; padding:9px 11px; border-radius:11px; font-size:15px; }
QPushButton#sectionNav:hover,QPushButton#ghost:hover { background:rgba(255,255,255,105); }
QPushButton#sectionNav:checked { background:rgba(255,255,255,219);color:#144fa8;font-weight:600; }
QPushButton#ghost { background:transparent;color:#4f5c73; border:none; font-size:13px; }
QPushButton#run, QPushButton#primary { border:none; border-radius:19px; font-size:15px; font-weight:600; background:#086de3; color:white; padding:0px; }
QPushButton#primary { min-height:36px; padding:0px 21px; border-radius:18px; font-size:14px; }
QPushButton#run:hover,QPushButton#primary:hover { background:#035ac6; }
QPushButton#run:pressed,QPushButton#primary:pressed { background:#114b98; }
QPushButton#run[running="true"] { color:#ad3037;background:#fbe3e5; }
QPushButton#run[running="true"]:hover { background:#f5ced1; }
QPushButton#run:disabled,QPushButton#primary:disabled {background:#e2e6ef;color:#737b8a;}
QFrame#segments { background:#edeef2; border-radius:10px; }
QPushButton#choice { background:transparent; border-radius:8px; border:1px solid transparent; font-size:13px; padding:0; color:#4e5564; }
QPushButton#choice:hover {background:#e1e4eb;}
QPushButton#choice:checked {background:#fff; border:1px solid #dfe1e6; font-weight:600; color:#1f242d;}
QPushButton#choice[action="PROXY"]:checked {color:#065bc5;background:#fff;}
QPushButton#choice[action="DIRECT"]:checked {color:#067450;background:#fff;}
QPushButton#choice[action="REJECT"]:checked {color:#b82838;background:#fff;}
QPushButton#choice:disabled {color:#777e8a;}
QPushButton#choice:pressed, QPushButton#sectionNav:pressed {background:#d3d9e3;}
QPushButton#choice:focus,QPushButton#sectionNav:focus,QPushButton#run:focus {border:1px solid #4499fc;}
QLineEdit#query { background:#e9ebf0;border:1px solid #e3e5ec;border-radius:11px; padding:1px 6px; font-size:13px; selection-background-color:#1574dc; }
QLineEdit#query:focus {background:white;border-color:#207eed;}
QPushButton#add { background:white;border:1px solid #dfe3eb;border-radius:11px; padding:0px;}
QPushButton#add:hover {background:#e4edff;}
QPushButton#add:disabled {background:#eaeef4;}
QScrollArea, QWidget#appContent { background:transparent; border:none; }
QFrame#appRow { background:transparent; border-bottom:1px solid #edeef2; }
QFrame#appRow:hover { background:#f8faff; }
QScrollBar:vertical { width:8px; background:transparent; }
QScrollBar::handle:vertical {background:#d1d4db;border-radius:4px;}

"""


def mark():
    pic = QPixmap(256, 256)
    pic.fill(Qt.transparent)
    p = QPainter(pic)
    p.setRenderHint(QPainter.Antialiasing)
    grad = QLinearGradient(0, 0, 240, 240)
    grad.setColorAt(0, QColor("#3988ff"))
    grad.setColorAt(1, QColor("#1743c7"))
    p.setPen(Qt.NoPen)
    p.setBrush(grad)
    p.drawRoundedRect(QRectF(1, 1, 254, 254), 62, 62)
    p.setPen(QPen(QColor("white"), 18, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    line = QPainterPath(QPointF(58, 128))
    line.lineTo(91, 128)
    line.cubicTo(144, 128, 112, 62, 179, 62)
    p.drawPath(line)
    line = QPainterPath(QPointF(91, 128))
    line.cubicTo(144, 128, 112, 194, 179, 194)
    p.drawPath(line)
    p.setPen(Qt.NoPen)
    for x, y, color in [(59,128,"white"),(190,62,"#67f0cd"),(190,194,"white")]:
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(x,y), 24, 24)
    p.end()
    return pic


def box(parent=None, horizontal=False, margin=0, spacing=12):
    b = (QHBoxLayout if horizontal else QVBoxLayout)(parent)
    b.setContentsMargins(*([margin]*4 if isinstance(margin,int) else margin))
    b.setSpacing(spacing)
    return b


def panel(layout, name="card", horizontal=False, margin=20, stretch=0):
    frame = QFrame()
    frame.setObjectName(name)
    layout.addWidget(frame, stretch)
    return box(frame, horizontal, margin)


def label(text, style=""):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(style)
    return w


def button(text, fn, style=""):
    w = QPushButton(text)
    w.setObjectName(style)
    w.setCursor(Qt.PointingHandCursor)
    w.clicked.connect(fn)
    return w


def badge(w, text, good):
    w.setText(text)
    w.setObjectName("ok" if good else "warn")
    w.style().unpolish(w)
    w.style().polish(w)


def table(headers, sizes):
    w = QTableWidget(0,len(headers))
    Glide(w)
    w.setHorizontalHeaderLabels(headers)
    w.verticalHeader().hide()
    w.verticalHeader().setDefaultSectionSize(46)
    w.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    w.horizontalHeader().setHighlightSections(False)
    w.setShowGrid(False)
    w.setSelectionBehavior(QAbstractItemView.SelectRows)
    w.setSelectionMode(QAbstractItemView.SingleSelection)
    w.setEditTriggers(QAbstractItemView.NoEditTriggers)
    for i, size in enumerate(sizes):
        if size:
            w.setColumnWidth(i,size)
        else:
            w.horizontalHeader().setSectionResizeMode(i,QHeaderView.Stretch)
    return w


def cell(t, r, c, text, color="", tip=None):
    item = QTableWidgetItem(text)
    item.setToolTip(tip or text)
    if color:
        item.setForeground(ink(color))
    t.setItem(r, c, item)


class Editor(QDialog):
    def __init__(self, parent, row, edit):
        super().__init__(parent)
        self.setWindowTitle("编辑规则" if edit else "添加规则")
        self.setMinimumWidth(490)
        layout = box(self, margin=24)
        layout.addWidget(label("指定网络出口", "title"))
        self.kind, self.action = QComboBox(), QComboBox()
        for k,v in TYPES.items():
            self.kind.addItem(v, k)
        for k,v in ACTIONS.items():
            self.action.addItem(v, k)
        self.kind.setCurrentIndex(self.kind.findData(row[0]))
        self.action.setCurrentIndex(self.action.findData(row[2]))
        layout.addWidget(self.kind)
        line = box(horizontal=True)
        layout.addLayout(line)
        self.value = QLineEdit(row[1])
        self.choose = button("选择程序…", self.browse)
        self.choose.setAutoDefault(False)
        line.addWidget(self.value,1)
        line.addWidget(self.choose)
        self.hint = label("", "hint")
        layout.addWidget(self.hint)
        layout.addWidget(label("网络策略","section"))
        layout.addWidget(self.action)
        note = label("阻止仅对 Clash 接管的新连接有效，不能替代系统防火墙。","hint")
        layout.addWidget(note)
        self.error = label("", "warn")
        layout.addWidget(self.error)
        bottom = box(horizontal=True)
        layout.addLayout(bottom)
        bottom.addStretch()
        bottom.addWidget(button("取消", self.reject))
        save = button("保存规则", self.commit,"primary")
        save.setDefault(True)
        bottom.addWidget(save)
        apps = sorted({p.info['name'] for p in psutil.process_iter(['name'], ad_value='')
                       if (p.info['name'] or '').lower().endswith('.exe')},key=str.lower)
        self.completer = QCompleter(apps, self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchContains)
        self.kind.currentIndexChanged.connect(lambda _: self.update_kind())
        self.update_kind(False)
        self.value.setFocus()

    def update_kind(self, clear=True):
        if clear is not False:
            self.value.clear()
        i = self.kind.currentIndex()
        self.value.setPlaceholderText(["输入进程名，或从正在运行的程序中选择","example.com 或粘贴网址","192.168.1.1 或 192.168.1.0/24"][i])
        self.value.setCompleter(self.completer if not i else None)
        self.choose.setVisible(not i)
        self.hint.setText(["按 .exe 文件名匹配所有同名进程，子进程需单独添加。",
                           "匹配此域名及其子域名，网址路径会被忽略。",
                           "支持 IPv4、IPv6 和 CIDR 网段。"][i])

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择应用", "", "Windows 程序 (*.exe)")
        if path:
            self.value.setText(Path(path).name)

    def commit(self):
        try:
            k = self.kind.currentData()
            self.result_row = [k, normalize(k, self.value.text()), self.action.currentData()]
            self.accept()
        except Problem as e:
            self.error.setText(str(e))


class Job(QThread):
    result = Signal(object, str)

    def __init__(self, fn, parent):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            self.result.emit(self.fn(), "")
        except Problem as e:
            self.result.emit(None, str(e))
        except ssl.SSLError:
            self.result.emit(None, "TLS 握手或证书验证失败，请检查域名和代理。")
        except (socket.timeout, TimeoutError):
            self.result.emit(None, "连接超时，请检查网络和策略。")
        except Exception as e:
            self.result.emit(None, "操作失败（" + type(e).__name__ + "），请检查 Clash Verge 和本地文件权限。")


def rate(n):
    if n < 1024:
        return f"{n:.0f} B/s"
    if n < 1024**2:
        return f"{n/1024:.1f} KB/s"
    return f"{n/1024**2:.1f} MB/s"


class Window(QMainWindow):
    def __init__(self, controller=None, store=STORE):
        super().__init__()
        self.controller = controller or Controller()
        self.setWindowFlag(Qt.FramelessWindowHint,True)
        self.explicit_quit=False
        self.pref_path=store/"settings.json"
        self.size_path=store/"size.json"
        self.prefs=preferences(self.pref_path)
        self.path = store / "policy.json"
        data = read_json(self.path,{})
        self.rows = data.get("rows", [])
        # Legacy drafts with GLOBAL or pinned nodes use the default Clash proxy group.
        for row in self.rows:
            if row[2] == "GLOBAL" or row[2].startswith("PROXY:"):
                row[2] = "PROXY"
        self.snap = None
        self.job = None
        self.pending = False
        self.previous = {}
        self.last = time.monotonic()
        self.connections = []
        self.filter = "main"
        self.catalog = {}
        self.traffic = {}
        self.favorite_file=store/"favorites.json"
        self.favorites=read_json(self.favorite_file,None)
        self.tasks={}
        self.children={}
        self.allow_sync=store==STORE
        self.needs_sync=False
        self.retry_at=0
        self.shown = []
        self.saved = [r[:] for r in self.rows]
        self.active = False
        self.post_job = None
        self.closing = False
        self.egress = {}
        self.egress_key = None
        self.egress_at = 0
        self.egress_job = None
        self.setObjectName("shell")
        if supported():
            self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Easy Connect")
        self.setMinimumSize(1000,625)
        bounds=QApplication.primaryScreen().availableGeometry()
        size=read_json(self.size_path,[1170,878]) if self.prefs["remember"]=="yes" else [1170,878]
        self.resize(min(size[0],bounds.width()-34),min(size[1],bounds.height()-56))
        main = QWidget()
        main.setObjectName("main")
        self.setCentralWidget(main)
        outer=box(main,spacing=0)
        self.chrome=Chrome(self,mark())
        outer.addWidget(self.chrome)
        self.online=self.chrome.online
        root=box(horizontal=True,spacing=0)
        outer.addLayout(root,1)
        self.sidebar_clip=SidebarClip(self.chrome.toggle)
        root.addWidget(self.sidebar_clip)
        self.sidebar=self.sidebar_clip.panel
        side=box(self.sidebar,margin=(15,22,15,16))
        self.nav = []
        self.pages = QStackedWidget()
        for i,(title,icon,color) in enumerate([("应用分流","apps","#097ef8"),("实时连接","pulse","#18a482"),
                    ("网络诊断","check","#f28d2a"),("高级规则","tune","#8270df"),("设置","settings","#677993")]):
            if i==4:
                side.addStretch()
            if i==0 or i==2:
                side.addWidget(label("网络" if i==0 else "工具","category"))
            b = button("  "+title,lambda _,n=i:self.show_page(n),"sectionNav")
            b.setIcon(symbol(icon,"white",color))
            b.setIconSize(QSize(26,26))
            b.setCheckable(True)
            side.addWidget(b)
            self.nav.append(b)
        self.nav_selection=Selection(self.sidebar,self.nav)
        self.tray_button = button("  收起到托盘",self.hide_tray,"ghost")
        side.addWidget(self.tray_button)
        right=panel(root,"content",False,0,1)
        right.setSpacing(0)
        right.addWidget(self.pages,1)
        self.status = label("点星标管理常用应用。出口和速率包含已继承策略的子进程。","hint")
        self.status.setWordWrap(True)
        self.status.setContentsMargins(30,0,30,17)
        right.addWidget(self.status)
        self.apps_page()
        self.monitor_page()
        self.health_page()
        self.policy_page()
        settings_page(self)
        self.show_page(0)
        self.keys=[]
        for key,fn in [("Ctrl+F",self.focus_search),("Ctrl+1",lambda:self.show_page(0)),
                       ("Ctrl+2",lambda:self.show_page(1)),("Ctrl+3",lambda:self.show_page(2)),
                       ("Ctrl+4",lambda:self.show_page(3)),("Ctrl+B",self.toggle_sidebar),
                       ("Ctrl+,",lambda:self.show_page(4)),("Ctrl+5",lambda:self.show_page(4)),
                       ("F5",lambda:(self.poll(),self.refresh_egress(True)))]:
            k=QShortcut(QKeySequence(key),self)
            k.activated.connect(fn)
            self.keys.append(k)

        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray.setToolTip("Easy Connect")
        self.tray.activated.connect(lambda why: self.reveal() if why in (QSystemTrayIcon.Trigger,QSystemTrayIcon.DoubleClick) else None)
        menu = QMenu(self)
        menu.addAction("打开 Easy Connect", self.reveal)
        menu.addAction("设置",self.open_settings)
        menu.addSeparator()
        menu.addAction("退出（保留运行规则）", self.quit_app)
        self.tray.setContextMenu(menu)
        self.tray.show()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.grips=edges(self)
        self.apply_prefs()
        QApplication.styleHints().colorSchemeChanged.connect(self.system_changed)
        self.timer.start()
        self.poll()

    def show_page(self, i):
        self.status.setVisible(i not in (2,4))
        self.nav_selection.follow(self.nav[i])
        self.pages.setCurrentIndex(i)
        for j, b in enumerate(self.nav):
            b.setChecked(i==j)
        if i==1:
            self.render_connections()

    def page(self):
        page = QWidget()
        self.pages.addWidget(page)
        return box(page, margin=(29,19,29,15), spacing=17)

    def toggle_sidebar(self):
        self.sidebar_clip.set_expanded(not self.sidebar_clip.expanded)

    def focus_search(self):
        if self.pages.currentIndex()==1:
            field=self.search
        else:
            self.show_page(0)
            field=self.find
        field.setFocus()
        field.selectAll()

    def apps_page(self):
        base=self.page()
        title=box(horizontal=True)
        base.addLayout(title)
        lead=box(spacing=6)
        lead.addWidget(label("应用分流","big"))
        self.intro=label("正在检查 Clash Verge…","hint")
        self.intro.setWordWrap(True)
        lead.addWidget(self.intro)
        title.addLayout(lead,1)
        self.apply_btn=button("启动",self.toggle,"run")
        self.apply_btn.setFixedSize(111,42)
        self.apply_btn.setIconSize(QSize(19,19))
        title.addWidget(self.apply_btn)
        toolbar=box(horizontal=True,spacing=10)
        base.addLayout(toolbar)
        self.filters,self.tabs=segments({"main":"常用","all":"全部","set":"已分配"},self,self.set_filter,68)
        self.filters.setProperty("sliding",True)
        self.tab_selection=Selection(self.filters,self.tabs.values(),"tabSelection")
        self.tabs["main"].setChecked(True)
        toolbar.addWidget(self.filters)
        toolbar.addStretch()
        self.find=QLineEdit()
        self.find.setObjectName("query")
        self.find.setPlaceholderText("搜索应用或进程")
        self.find.setClearButtonEnabled(True)
        self.find.addAction(symbol("search","#737884"),QLineEdit.LeadingPosition)
        self.find.textChanged.connect(self.render_apps)
        self.find.setFixedSize(208,35)
        toolbar.addWidget(self.find)
        self.extra=button("",lambda:self.editor("PROCESS-NAME"),"add")
        self.extra.setIcon(symbol("add","#1266d6"))
        self.extra.setIconSize(QSize(21,21))
        self.extra.setFixedSize(35,35)
        self.extra.setAccessibleName("手动添加应用")
        self.extra.setToolTip("手动选择 .exe 文件")
        toolbar.addWidget(self.extra)
        block=panel(base,"listBox",False,(1,2,1,7),stretch=1)
        block.setSpacing(0)
        self.scroller=AppList(self.route,self.favorite)
        block.addWidget(self.scroller.heading)
        self.empty=label("正在读取应用…","hint")
        self.empty.setAlignment(Qt.AlignCenter)
        block.addWidget(self.empty,1)
        block.addWidget(self.scroller,1)

    def favorite(self,item):
        if self.favorites is None:
            self.favorites={}
        updated=dict(self.favorites)
        if item.key in updated:
            del updated[item.key]
        else:
            updated[item.key]=item.name
        try:
            write_json(self.favorite_file,updated)
        except OSError:
            self.status.setText("无法保存常用列表，请检查本地目录。")
            return
        self.favorites=updated
        self.render_apps()
        if item.key in self.shown and self.prefs["motion"]=="yes":
            self.scroller.pulse_star(item.key)
        self.status.setText(f"{item.name} 已加入常用。" if item.key in updated else
                            f"{item.name} 已从常用移除，分流方式保持不变。")


    def toggle(self):
        self.change(self.active)

    def set_filter(self, value):
        self.scroller.glide.motion.stop()
        self.filter=value
        self.find.clear()
        self.scroller.verticalScrollBar().setValue(0)
        self.render_apps()

    def default_group(self):
        groups = self.snap["groups"] if self.snap else []
        return groups[0] if groups else ""

    def refresh_egress(self, force=False):
        if not self.allow_sync or self.closing or self.egress_job or not self.snap:
            return
        port = self.snap["st"].get("mixed-port", 0)
        if not isinstance(port, int) or port <= 0:
            return
        key = (port, self.snap["st"].get("mode"), self.snap.get("active_node", ""))
        if not force and key == self.egress_key and time.monotonic() - self.egress_at < 300:
            return
        job = Job(lambda: lookup_egress(port), self)
        self.egress_job = job
        def done(data, _):
            if data:
                self.egress.update(data)
                self.egress_key = key
                self.egress_at = time.monotonic()
                self.render_apps()
                if self.pages.currentIndex() == 1:
                    self.render_connections()
        def cleanup():
            job.deleteLater()
            if self.egress_job is job:
                self.egress_job = None
            if self.closing and not self.job:
                self.close()
        job.result.connect(done)
        job.finished.connect(cleanup)
        job.start()

    def egress_for(self, route, action=""):
        d = self.egress.get("direct")
        p = self.egress.get("proxy")
        if route == "代理" or (route in ("空闲", "未运行") and action == "PROXY"):
            return (p["label"], [f"代理出口 · {p['label']}"]) if p else ("", [])
        if route == "直连" or (route in ("空闲", "未运行") and action == "DIRECT"):
            return (d["label"], [f"直连出口 · {d['label']}"]) if d else ("", [])
        if route == "混合":
            details = []
            if d:
                details.append(f"直连出口 · {d['label']}")
            if p:
                details.append(f"代理出口 · {p['label']}")
            if d and p:
                short = f"{d['country'] or d['ip']} / {p['country'] or p['ip']}"
            else:
                one = p or d
                short = one["label"] if one else ""
            return short, details
        return "", []

    def route(self, name, key):
        if not self.active or self.pending:
            self.render_apps()
            return
        idx=next((i for i,(k,v,_) in enumerate(self.rows)
                  if k=="PROCESS-NAME" and v.casefold()==name.casefold()),None)
        if key=="AUTO":
            if idx is None:
                return
            self.rows.pop(idx)
        elif idx is None:
            self.rows.append(["PROCESS-NAME",name,key])
        elif self.rows[idx][2]==key:
            return
        else:
            self.rows[idx]=["PROCESS-NAME",name,key]
        self.change(False, f"{name} 已切换为{CHOICES[key]}，新连接生效。")

    def render_apps(self):
        query=self.find.text().strip().casefold()
        rules={v.casefold():(v,a) for k,v,a in self.rows if k=="PROCESS-NAME"}
        data=self.catalog.copy()
        for key,(name,_) in rules.items():
            data.setdefault(key,(name,"",True))
        if self.favorites is None and self.catalog:
            self.favorites={k:d[0] for k,d in data.items() if d[2] or k in rules}
            if self.allow_sync:
                try:
                    write_json(self.favorite_file,self.favorites)
                except OSError:
                    self.status.setText("常用列表尚未写入本机。")
        favorites=self.favorites or {}
        for key,name in favorites.items():
            data.setdefault(key,(name,"",False))
        related={}
        for path,parent,action in self.children.values():
            related.setdefault(parent,[]).append(Path(path).name)
        keys=[]
        for key,(name,path,common) in data.items():
            if query:
                if query not in key and query not in NAMES.get(key[:-4],"").casefold():
                    continue
            elif self.filter=="set" and key not in rules:
                continue
            elif self.filter=="main" and key not in favorites:
                continue
            keys.append(key)
        keys.sort(key=lambda k:NAMES.get(k[:-4],k).casefold())
        entries=[]
        for k in keys:
            name,path,_=data[k]
            action=rules.get(k,("","AUTO"))[1]
            note=""
            tips=[name]
            if k in related:
                note=f"含 {len(related[k])} 个子进程"
                tips+=["已继承分流，出口与速率包含以下子进程",*sorted(related[k])]
            if path.casefold() in self.children and k not in rules:
                _,parent,inherited_action=self.children[path.casefold()]
                note="跟随主程序"
                tips+=["继承自 "+parent+" · "+action_title(inherited_action)+"，单独指定可覆盖继承。"]
            traffic=self.traffic.get(k,Traffic())
            if traffic.nodes:
                tips.append("实际代理节点 · "+"、".join(sorted(traffic.nodes)))
                if len(traffic.nodes)>1:
                    note=f"{len(traffic.nodes)} 个代理节点"
                elif not note or k in related:
                    note=next(iter(traffic.nodes))
            route_state=traffic.label if (k in self.catalog or traffic.count) else "未运行"
            egress_text,egress_tips=self.egress_for(route_state,action)
            if egress_text:
                note=egress_text
                tips+=egress_tips
            if action=="PROXY" and self.default_group():
                tips.append("跟随 Clash 代理 · "+self.default_group())
            tips.append(f"{traffic.count} 条当前连接 · 空闲表示未观测到连接")
            entries.append(Item(name,path,action,k in favorites,k in self.catalog,traffic,note,"\n".join(tips)))
        self.shown=keys
        # While an edit is pending lock input without dimming the entire list.
        self.scroller.set_rows(entries,self.active and not self.pending,active=self.active)
        self.scroller.setVisible(bool(keys))
        self.empty.setVisible(not keys)
        self.empty.setText("请先打开 Clash Verge Rev 并选好订阅，然后开启虚拟网卡 TUN。\n连接成功后，点右上角「启动」即可分流。" if not self.snap and not self.catalog else
                          "没有匹配的进程，可点右上角 ＋ 选择程序。" if query else
                          "还没有单独分配的应用。" if self.filter=="set" else
                          "在「全部」中点星标，将应用添加到常用。" if self.catalog else "正在查找应用…")

    def sync_children(self,s):
        self.needs_sync=False
        self.children={}
        if not self.active:
            return
        desired=inherited(self.tasks,self.rows)
        saved=s["session"].get("rules",[])
        applied={v.split(",")[1].casefold() for v in saved if v.startswith("PROCESS-PATH,")}
        self.children={p:v for p,v in desired.items() if p in applied}
        if not self.allow_sync or self.pending or self.closing or time.monotonic()<self.retry_at:
            return
        try:
            group=self.default_group()
            manual=compile_rules(self.rows,group)
            if manual!=[v for v in saved if not v.startswith("PROCESS-PATH,")]:
                return
            desired_paths={v.split(",")[1].casefold():v
                           for v in compile_rules(expand(self.rows,desired),group)
                           if v.startswith("PROCESS-PATH,")}
            saved_paths={v.split(",")[1].casefold():v
                         for v in saved if v.startswith("PROCESS-PATH,")}
            if any(saved_paths.get(p)!=r for p,r in desired_paths.items()):
                self.needs_sync=True
        except Problem:
            return


    def policy_page(self):
        layout=self.page()
        layout.addWidget(label("高级规则","big"))
        layout.addWidget(label("自定义规则从上往下匹配。将网站移到应用上方，可优先使用网站规则。","hint"))

        card = panel(layout, stretch=1)
        line = box(horizontal=True)
        card.addLayout(line)
        self.count = label("优先规则","section")
        line.addWidget(self.count)
        line.addStretch()
        line.addWidget(button("＋  添加网站", lambda: self.editor("DOMAIN-SUFFIX")))
        line.addWidget(button("＋  添加应用", lambda: self.editor("PROCESS-NAME")))
        self.grid = table(["顺序", "目标", "类型", "网络策略", "来源"],[66,0,112,135,105])
        self.grid.cellDoubleClicked.connect(lambda r,c: self.edit(r))
        self.grid.itemSelectionChanged.connect(self.selection)
        card.addWidget(self.grid,1)
        foot = box(horizontal=True, spacing=7)
        card.addLayout(foot)
        self.note = label("从上到下首次匹配生效，未命中时沿用订阅。","hint")
        foot.addWidget(self.note)
        foot.addStretch()
        self.tools = []
        for name, cb in [("上移", lambda: self.move(-1)),("下移",lambda:self.move(1)),
                         ("编辑",lambda:self.edit(self.grid.currentRow())),("删除",self.remove)]:
            w = button(name, cb, "link")
            foot.addWidget(w)
            self.tools.append(w)
        self.changers = [
            line.itemAt(line.count()-1).widget(),line.itemAt(line.count()-2).widget()]

    def monitor_page(self):
        layout = self.page()
        card = panel(layout,stretch=1)
        line = box(horizontal=True)
        card.addLayout(line)
        self.total = label("当前连接","section")
        line.addWidget(self.total)
        line.addStretch()
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索应用、域名或 IP")
        self.search.setFixedWidth(260)
        self.search.textChanged.connect(self.render_connections)
        line.addWidget(self.search)
        self.pause = button("暂停刷新",self.toggle_pause)
        self.pause.setCheckable(True)
        line.addWidget(self.pause)
        self.monitor = table(["应用","目标地址","出口","出口 IP","命中规则","下载","上传"],[120,0,56,162,92,82,82])
        self.monitor.cellDoubleClicked.connect(lambda r,c: self.from_connection(c==0))
        card.addWidget(self.monitor,1)
        row = box(horizontal=True)
        card.addLayout(row)
        row.addWidget(label("仅显示 Clash 接管的连接。","hint"))
        row.addStretch()
        row.addWidget(button("为应用设规则", lambda: self.from_connection(True)))
        row.addWidget(button("为目标设规则", lambda: self.from_connection(False)))

    def health_page(self):
        self.diagnostics=Diagnostics(self,self.path.with_name("websites.json"))
        self.pages.addWidget(self.diagnostics)
        self.tests=self.diagnostics.tests
        self.test_btn=self.diagnostics.all_btn

    def toggle_pause(self):
        self.pause.setText("继续刷新" if self.pause.isChecked() else "暂停刷新")
        self.render_connections()

    def from_connection(self, app):
        r = self.monitor.currentRow()
        if r < 0:
            QMessageBox.information(self,"实时连接","请先选择一条连接。")
            return
        value = self.monitor.item(r,0 if app else 1).text()
        if value == "—":
            QMessageBox.information(self,"实时连接","此信息不可用，请选择另一条连接。")
            return
        kind = "PROCESS-NAME" if app else "DOMAIN-SUFFIX"
        if not app:
            try:
                ipaddress.ip_address(value)
                kind = "IP-CIDR"
            except ValueError:
                pass
        self.editor(kind, value)

    def editor(self, kind, value="", idx=None):
        if self.pending:
            return
        d = Editor(self, self.rows[idx] if idx is not None else [kind,value,"DIRECT"], idx is not None)
        if not d.exec():
            return
        row = d.result_row
        for i, old in enumerate(self.rows):
            if i != idx and old[0] == row[0] and old[1].casefold() == row[1].casefold():
                if idx is not None:
                    QMessageBox.information(self,"已有规则","该目标已存在，请直接编辑对应规则。")
                    return
                if QMessageBox.question(self,"已有规则","是否替换该目标的原有策略？") != QMessageBox.Yes:
                    return
                idx = i
                break
        if idx is None:
            self.rows.append(row)
            idx = len(self.rows)-1
        else:
            self.rows[idx] = row
        if row[0]=="PROCESS-NAME" and self.pages.currentIndex()==0:
            self.find.clear()
            self.tabs["main"].setChecked(True)
            self.set_filter("main")
        else:
            self.show_page(3)
        self.save()
        self.grid.selectRow(idx)
        if row[0]=="PROCESS-NAME" and self.pages.currentIndex()==0:
            if row[1].casefold() not in (self.favorites or {}):
                self.favorite(Item(row[1],"",row[2],False,False,Traffic()))

    def save(self):
        if self.active:
            self.change(False,"已更新规则，新连接生效。")
        else:
            self.commit_local()
            self.status.setText("已保存，请在应用分流页点击启动。")
            self.render_policy()

    def edit(self, idx):
        if 0 <= idx < len(self.rows):
            self.editor("",idx=idx)

    def remove(self):
        idx = self.grid.currentRow()
        if 0 <= idx < len(self.rows):
            self.rows.pop(idx)
            self.save()

    def move(self, step):
        idx = self.grid.currentRow()
        new = idx + step
        if 0 <= idx < len(self.rows) and 0 <= new < len(self.rows):
            self.rows.insert(new,self.rows.pop(idx))
            self.save()
            self.grid.selectRow(new)

    def selection(self):
        r = self.grid.currentRow()
        for i,w in enumerate(self.tools):
            w.setEnabled(not self.pending and 0 <= r < len(self.rows) and (i != 0 or r > 0) and (i != 1 or r+1 < len(self.rows)))

    def render_policy(self):
        s = self.snap
        st = s["st"] if s else {}
        rules = s["session"].get("rules", []) if s else []
        mode = st.get("mode")
        self.active=bool(s and s["session"] and mode=="rule" and st.get("find-process-mode")=="always" and st.get("tun",{}).get("enable"))
        tun=bool(st.get("tun",{}).get("enable"))
        running=self.active and tun
        self.online.setText("●  TUN 已开启" if tun else ("TUN 未开启" if s else "Clash 未连接"))
        badge(self.online,self.online.text(),tun)
        if s:
            if not tun:
                self.intro.setText("请先在 Clash Verge 开启虚拟网卡 TUN。")
            elif self.active:
                self.intro.setText(f"正在分流    ·    {len(self.children)} 个子进程跟随主程序    ·    每 {self.prefs['refresh']} 秒刷新")
            else:
                self.intro.setText("点击启动，按 Clash 规则自动分流，再为应用单独选择。")
        self.apply_btn.setText("  停止" if self.active else "  启动")
        self.apply_btn.setIcon(symbol("stop","#ffabb5" if QApplication.instance().property("ecDark") else "#ad3037") if self.active else symbol("power","white"))
        self.apply_btn.setProperty("running",self.active)
        self.apply_btn.style().unpolish(self.apply_btn)
        self.apply_btn.style().polish(self.apply_btn)
        self.apply_btn.setEnabled(bool(s and (tun or self.active) and not self.pending))
        self.diagnostics.set_port(st.get("mixed-port",0))
        self.extra.setEnabled(bool(running and not self.pending))
        self.extra.setToolTip("手动选择 .exe 文件" if running else "启动后可添加应用")
        for w in self.changers:
            w.setEnabled(not self.pending)
        self.render_apps()

        self.count.setText(f"优先规则  ·  {len(self.rows)}")
        rows = [(v, TYPES[k], action_title(a), "自定义") for k,v,a in self.rows]
        if s:
            for rule in s["live"][len(rules):]:
                key = rule["payload"]
                if key in s["cn"] or (key=="private_domain" and rule["proxy"]=="DIRECT"):
                    rows.append(({"cn_domain":"中国大陆域名","cn_ip":"中国大陆 IP","private_domain":"局域网域名"}.get(key,key),
                                 "订阅规则集", "本地直连", "订阅摘要"))
                elif rule["type"].lower()=="match":
                    rows.append(("其余未匹配流量", "默认策略", ACTIONS.get(rule["proxy"],rule["proxy"]), "订阅摘要"))
        selected = self.grid.currentRow()
        self.grid.setRowCount(len(rows))
        for i, fields in enumerate(rows):
            cell(self.grid,i,0,f"{i+1:02d}" if i<len(self.rows) else "—","#75849d")
            for j,text in enumerate(fields,1):
                color = ""
                if j==3:
                    color = {"本地直连":"#078060","阻止连接":"#c63741"}.get(text,"#205ccc")
                elif j==4:
                    color = "#235ed4" if i<len(self.rows) else "#75849d"
                cell(self.grid,i,j,text,color)
        if selected>=0 and selected<len(rows):
            self.grid.selectRow(selected)
        self.selection()
        self.note.setText("自定义规则优先，订阅仅展示部分规则。" if self.rows else "可直接启用订阅规则，也可添加应用或网站例外。")

    def render_connections(self):
        if self.pause.isChecked():
            return
        search = self.search.text().lower().strip()
        data = [x for x in self.connections if search in x[1]]
        self.total.setText(f"当前连接  ·  {len(data)}")
        t = self.monitor
        sel = t.currentRow()
        key = t.item(sel,0).data(Qt.UserRole) if sel>=0 and t.item(sel,0) else None
        t.clearSelection()
        t.setCurrentCell(-1,-1)
        t.setRowCount(len(data))
        for i,(ident,_,values,tips) in enumerate(data):
            for j,v in enumerate(values):
                color = ("#078060" if v=="直连" else "#205ccc") if j==2 else ""
                cell(t,i,j,v,color,tips[j] if j<len(tips) else "")
            t.item(i,0).setData(Qt.UserRole,ident)
            if ident == key:
                t.selectRow(i)

    def handle(self, s, err):
        first = not self.snap
        old = self.snap
        self.snap = s
        if err:
            badge(self.online,"●  未连接",False)
            self.intro.setText(err)
            self.connections = []
            self.traffic={}
            self.children={}
            self.needs_sync=False
            for w in self.tests:
                badge(w,"未连接",False)
            self.render_connections()
            self.render_policy()
            return
        st = s["st"]
        self.tasks=s["tasks"]
        self.catalog=s["catalog"]
        self.active=bool(s["session"] and st["mode"]=="rule" and st.get("find-process-mode")=="always"
                         and st.get("tun",{}).get("enable"))
        was=self.children
        self.sync_children(s)
        now=s.get("sample_time",time.monotonic())
        self.previous,self.traffic,details=sample(s["connections"],self.previous,now-self.last,
                                                   self.children,s.get("direct_names",()))
        self.last=now
        diff=first or was!=self.children or any(old[k]!=s[k] for k in ("profile","session","cn")) or old["st"]!=st
        if diff:
            self.render_policy()
        else:
            self.render_apps()

        if old and old["session"] and not s["session"] and not self.pending:
            self.status.setText("Clash 已重新加载，请点击启动以恢复分配。")
        mode = st["mode"]
        tun = st.get("tun",{}).get("enable")
        tests = [(True, f"已连接  ·  混合端口 {st.get('mixed-port',0)}  ·  {len(s['live'])} 条规则"),
                 (tun, "已开启" if tun else "已关闭，部分程序可能不经过 Clash"),
                 (mode=="rule", MODES.get(mode,mode)+("模式" if mode=="rule" else "模式，分流规则未启用")),
                 (s["cn"], "已加载  ·  "+ " / ".join(s["cn"]) if s["cn"] else "未识别常见国内规则，请核对订阅"),
                 (st.get("find-process-mode")=="always","始终识别" if st.get("find-process-mode")=="always" else "按内核设置识别，部分进程名可能为空")]
        for w,(ok,text) in zip(self.tests,tests):
            badge(w,text,bool(ok))
        self.connections = []
        for x,app,route,speeds in details:
            m=x["metadata"]
            ident=x["id"]
            host=m.get("host") or m.get("sniffHost") or m.get("destinationIP") or "—"
            chain=x.get("chains") or []
            rates=[rate(v) for v in speeds]
            egress_text,_=self.egress_for(route)
            info = [app,host,route,egress_text or "—",x.get("rule") or "—",*rates]
            detail = [m.get("processPath"),host+"  "+str(m.get("destinationIP",""))+":"+str(m.get("destinationPort","")),
                      " → ".join(reversed(chain)),egress_text or "—",x.get("rulePayload")]
            self.connections.append((ident,(" ".join(info)+" "+str(m.get("destinationIP"))).lower(),info,detail))
        if self.pages.currentIndex()==1:
            self.render_connections()
        self.refresh_egress()

    def start_job(self, fn, callback):
        self.job = Job(fn,self)
        self.job.result.connect(callback)
        self.job.finished.connect(self.finished)
        self.job.start()

    def finished(self):
        self.job.deleteLater()
        self.job = None
        if self.post_job:
            fn,self.post_job=self.post_job,None
            fn()
        elif self.closing:
            if not self.egress_job:
                self.close()
        elif self.needs_sync and not self.pending and self.active:
            self.needs_sync=False
            self.change(False,"已自动更新子进程分流。",automatic=True)
        elif self.pending:
            self.pending = False
            self.render_policy()
            self.poll()

    def poll(self, after_change=False):
        if self.job or self.closing:
            return
        def snapshot():
            s=self.controller.snapshot()
            s["sample_time"]=time.monotonic()
            s["tasks"]=processes()
            s["catalog"]=discover(s["connections"],s["tasks"])
            return s
        def finish_snapshot(s,err):
            self.handle(s,err)
            if after_change:
                self.pending=False
                self.render_policy()
        self.start_job(snapshot,finish_snapshot)

    def commit_local(self):
        self.saved=[r[:] for r in self.rows]
        try:
            write_json(self.path, {"rows":self.rows})
        except OSError:
            self.status.setText("无法保存到本机，关闭后可能丢失本次选择。")

    def undo_edit(self):
        self.rows=[r[:] for r in self.saved]

    def change(self, restore, message="", automatic=False):
        if self.pending or not self.snap:
            self.undo_edit()
            self.render_policy()
            return
        s=self.snap
        group=self.default_group()
        rows=expand(self.rows,inherited(self.tasks,self.rows))
        self.needs_sync=False
        self.pending=True
        self.status.setText("正在恢复原设置…" if restore else "正在切换连接…")
        self.render_policy()

        def run():
            def work():
                self.controller.change(rows,group,s["profile"],restore,s["st"]["mode"],
                                       require_tun=not restore, require_session=s["session"].get("after") if automatic else None)
            def done(_,err):
                if err:
                    self.undo_edit()
                    self.status.setText(err)
                    if automatic:
                        self.retry_at=time.monotonic()+30
                    else:
                        QMessageBox.warning(self,"未完成切换",err)
                else:
                    self.status.setText("已停止分流，已恢复启动前的设置。" if restore else
                                        message or "已启动。选择连接方式后自动保存，对新连接生效。")
                    if not restore and not automatic:
                        self.commit_local()
                    if not self.closing:
                        self.post_job=lambda:self.poll(after_change=True)
            self.start_job(work,done)
        if self.job:
            self.post_job=run
        else:
            run()


    def nativeEvent(self,event_type,message):
        if event_type==b"windows_generic_MSG" and custom_frame(message):
            return True,0
        return super().nativeEvent(event_type,message)

    def sync_frame(self):
        main=self.centralWidget()
        if main is None or self.isMinimized():
            return
        padding=(0,0,0,0)
        if self.isMaximized() and not self.isFullScreen():
            padding=frame_padding(self.geometry(),self.screen().availableGeometry())
        main.layout().setContentsMargins(*padding)

    def moveEvent(self,event):
        super().moveEvent(event)
        if self.isMaximized():
            self.sync_frame()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.sync_frame()
        if not self.isMaximized() and not self.isMinimized():
            self.restored_size=event.size()
        for edge in getattr(self,"grips",[]):
            edge.position()

    def changeEvent(self,event):
        super().changeEvent(event)
        if event.type()==QEvent.WindowStateChange and hasattr(self,"chrome"):
            self.sync_frame()
            QTimer.singleShot(0,self.sync_frame)
            self.chrome.maximize.describe()
            for edge in getattr(self,"grips",[]):
                edge.position()

    def choose_pref(self,key,value):
        if self.prefs[key]!=value:
            self.prefs[key]=value
            self.apply_prefs()
            self.save_prefs()

    def reset_prefs(self):
        self.prefs=DEFAULTS.copy()
        for k,v in self.prefs.items():
            self.settings_buttons[k][v].setChecked(True)
        self.apply_prefs()
        self.save_prefs()

    def save_prefs(self):
        try:
            write_json(self.pref_path,self.prefs)
        except OSError:
            self.status.setText("无法保存偏好设置，请检查设置目录的权限。")

    def apply_prefs(self):
        self.timer.setInterval(int(self.prefs["refresh"])*1000)
        QApplication.instance().setProperty("ecMotion",self.prefs["motion"]=="yes")
        if self.prefs["motion"]=="no":
            self.sidebar_clip.set_expanded(self.sidebar_clip.expanded)
            for selection in self.findChildren(Selection):
                if selection.selected:
                    selection.follow(selection.selected)
        window_motion(self,self.prefs["motion"]=="yes")
        self.set_theme()
        self.chrome.cross.setToolTip("收起到托盘" if self.prefs["close"]=="tray" else "退出程序")
        self.render_policy()

    def system_changed(self,*_):
        if self.prefs["theme"]=="system":
            QTimer.singleShot(0,self.set_theme)

    def set_theme(self):
        night=update_theme(QApplication.instance(),self.prefs["theme"],STYLE)
        self.chrome.toggle.update()
        self.extra.setIcon(symbol("add","#98c6ff" if night else "#1266d6"))
        self.tray_button.setIcon(symbol("tray","#b2c5e4" if night else "#526176"))
        self.diagnostics.restyle()
        material(self)
        self.scroller.viewport().update()
        self.scroller.heading.viewport().update()
        self.render_connections()
        self.render_policy()

    def hide_tray(self):
        if QSystemTrayIcon.isSystemTrayAvailable() and self.tray.isVisible():
            self.hide()
        else:
            self.showMinimized()

    def reveal(self):
        if self.isMinimized():
            self.showMaximized() if self.isMaximized() else self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()
        self.poll()

    def open_settings(self):
        self.reveal()
        self.show_page(4)

    def quit_app(self):
        self.explicit_quit=True
        self.close()

    def closeEvent(self,event):
        if self.prefs["remember"]=="yes" and not self.isMinimized():
            rect=getattr(self,"restored_size",self.normalGeometry().size()) if self.isMaximized() else self.size()
            if rect.isValid():
                try:
                    write_json(self.size_path,[rect.width(),rect.height()])
                except OSError:
                    pass
        if (not self.explicit_quit and self.prefs["close"]=="tray"
                and QSystemTrayIcon.isSystemTrayAvailable() and self.tray.isVisible()):
            event.ignore()
            self.hide_tray()
            return
        if self.job or self.egress_job:
            event.ignore()
            self.timer.stop()
            self.closing=True
        else:
            self.timer.stop()
            self.diagnostics.shutdown()
            self.tray.hide()
            event.accept()
            if self.allow_sync:
                QApplication.instance().quit()



def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    update_theme(app,"system",STYLE)
    app.setWindowIcon(QIcon(mark()))
    if "--check" in sys.argv:
        # Read-only verification of the packaged adapter and UI dependencies.
        try:
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                w=Window(store=Path(tmp))
                w.setAttribute(Qt.WA_DontShowOnScreen)
                w.show()
                w.timer.stop()
                while w.job:
                    app.processEvents()
                    time.sleep(.015)
                good=w.snap and w.snap["live"] and w.shown and not w.grab().isNull()
                w.quit_app()
                return 0 if good else 2
        except Exception:
            return 1
    STORE.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(STORE / "running.lock"))
    lock.setStaleLockTime(0)
    from hashlib import sha256
    channel="EasyConnect-"+sha256(str(STORE).casefold().encode()).hexdigest()[:20]
    if not lock.tryLock(0):
        sock=QLocalSocket()
        sock.connectToServer(channel)
        if sock.waitForConnected(1500):
            sock.disconnectFromServer()
        else:
            QMessageBox.information(None,"Easy Connect","程序正在运行，请从任务栏或系统托盘打开。")
        return
    try:
        w = Window()
    except Exception:
        QMessageBox.critical(None,"Easy Connect","启动失败，请检查本地设置目录：" + str(STORE))
        return
    server=QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)
    def wake():
        while server.hasPendingConnections():
            server.nextPendingConnection().deleteLater()
        w.reveal()
    server.newConnection.connect(wake)
    server.listen(channel)
    if w.prefs["start"]!="tray" or not QSystemTrayIcon.isSystemTrayAvailable():
        w.show()
    result=app.exec()
    server.close()
    lock.unlock()
    return result


if __name__=="__main__":
    sys.exit(main())

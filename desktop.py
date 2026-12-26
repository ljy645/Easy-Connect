"""Windows process discovery and compact, keyboard-accessible app routing controls."""
from routing import INTERNAL
from functools import lru_cache
from pathlib import Path
import win32gui
import win32process
import win32file
from PySide6.QtCore import Qt, QSize, QRectF
from PySide6.QtGui import QPixmap, QImage, QIcon, QPainter, QColor, QFont
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QFrame, QLabel, QPushButton, QButtonGroup, QVBoxLayout,
                               QHBoxLayout, QWidget, QSizePolicy)

CHOICES = {"AUTO":"智能", "DIRECT":"直连", "PROXY":"代理", "REJECT":"阻止"}
HELP = {"AUTO":"交给 Clash 订阅自动分流", "DIRECT":"从本地网络连接",
        "PROXY":"走 Clash 当前选择的代理",
        "REJECT":"阻止 Clash 接管的新连接"}
NAMES = {
    "uv4":"Keil µVision","weixin":"微信","wechat":"微信","qq":"QQ","dingtalk":"钉钉","feishu":"飞书",
    "wxwork":"企业微信","chrome":"Google Chrome","msedge":"Microsoft Edge",
    "firefox":"Firefox","chatgpt":"ChatGPT","codex":"Codex","lceda-pro":"嘉立创 EDA",
    "code":"Visual Studio Code","devenv":"Visual Studio","steam":"Steam",
    "antigravity":"Antigravity","claude":"Claude","discord":"Discord",
    "telegram":"Telegram","cursor":"Cursor","explorer":"文件资源管理器",
    "msedgewebview2":"Edge WebView2","windowsterminal":"Windows Terminal",
    "powershell":"Windows PowerShell","pwsh":"PowerShell","bilibili":"哔哩哔哩",
    "spotify":"Spotify","outlook":"Outlook","wps":"WPS Office","python":"Python",
    "onedrive":"OneDrive","thunder":"迅雷","baidunetdisk":"百度网盘"}
OTHER = {"explorer","msedgewebview2","pwsh","powershell","python","systemsettings",
         "applicationframehost","textinputhost","nvidia overlay","ashotplugctrl",
         "asmonitorcontrol","shellexperiencehost","startmenuexperiencehost","searchhost"}
def discover(connections,tasks):
    visible = set()
    def visit(w, _):
        try:
            if win32gui.IsWindowVisible(w) and win32gui.GetWindowTextLength(w) and not win32gui.GetWindow(w,4):
                visible.add(win32process.GetWindowThreadProcessId(w)[1])
        except Exception:
            pass
    win32gui.EnumWindows(visit,None)
    apps = {}
    def add(name,path="",front=False):
        key = name.casefold()
        if not key.endswith(".exe") or key in INTERNAL or "," in key:
            return
        prev = apps.get(key)
        stem = key[:-4]
        common = stem not in OTHER and (front or stem in NAMES or key=="哔哩哔哩.exe")
        apps[key] = (name,path or (prev[1] if prev else ""),bool(common or (prev and prev[2])))
    for pid,task in tasks.items():
        add(task.name,task.path,pid in visible)
    for x in connections:
        m = x["metadata"]
        path = m.get("processPath") or ""
        name = m.get("process") or Path(path).name
        if name:
            add(name,path)
    return apps


ART = {
    "sidebar":'<rect x="2.5" y="4" width="19" height="16" rx="3"/><path d="M9 4v16M5.5 8h.5M5.5 11h.5"/>',
    "settings":'<path d="m9 4 1-2h4l1 2 2 1 2-.2 2.3 3.7-1.5 2v3l1.5 2-2.3 3.7-2-.2-2 1-1 2h-4l-1-2-2-1-2 .2-2.3-3.7 1.5-2v-3l-1.5-2L5 4.8l2 .2z"/><circle cx="12" cy="12" r="3.4"/>',
    "apps":'<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
    "pulse":'<path d="M2 12h5l3-9 4 18 3-9h5"/>',
    "check":'<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
    "tune":'<path d="M3 7h3m5 0h10M3 17h10m5 0h3"/><circle cx="8.5" cy="7" r="2.5"/><circle cx="15.5" cy="17" r="2.5"/>',
    "power":'<path d="M12 2v10M6.5 5.5a9 9 0 1 0 11 0"/>',
    "search":'<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
    "tray":'<path d="M3 12v6a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-6M12 15V3m-5 7 5 5 5-5"/>',
    "add":'<path d="M12 5v14M5 12h14"/>',
    "stop":'<rect x="5" y="5" width="14" height="14" rx="3" fill="currentColor" />',
    "wifi":'<path d="M2 8q10-9 20 0M5.5 12q6.5-6 13 0M9 16q3-3 6 0"/><circle cx="12" cy="19.5" r="0.7"/>'
}


@lru_cache(maxsize=30)
def symbol(key, ink="#526176", tile=""):
    pix = QPixmap(96,96)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    if tile:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(tile))
        p.drawRoundedRect(QRectF(1,1,94,94),25,25)
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{ink}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
           + ART[key].replace("currentColor",ink) + '</svg>')
    QSvgRenderer(svg.encode()).render(p,QRectF(14,14,68,68) if tile else QRectF(0,0,96,96))
    p.end()
    return QIcon(pix)


@lru_cache(maxsize=384)
def app_icon(name,path):
    # Only read icon resources from local drives. Never execute the selected file.
    if path and len(path)>3 and path[1:3]==":\\" and path.lower().endswith(".exe"):
        try:
            if win32file.GetDriveType(path[:3])==3:
                large,small = win32gui.ExtractIconEx(path,0,1)
                try:
                    if large:
                        img = QImage.fromHICON(large[0])
                        if not img.isNull():
                            return QIcon(QPixmap.fromImage(img))
                finally:
                    for h in large+small:
                        win32gui.DestroyIcon(h)
        except Exception:
            pass
    pix = QPixmap(96,96)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    colors=["#4078cb","#537888","#237d78","#645fc5","#9c548b","#566887"]
    p.setBrush(QColor(colors[sum(map(ord,name))%len(colors)]))
    p.drawRoundedRect(QRectF(1,1,94,94),24,24)
    p.setPen(Qt.white)
    f = QFont("Microsoft YaHei UI")
    f.setBold(True)
    f.setPixelSize(50)
    p.setFont(f)
    p.drawText(pix.rect(),Qt.AlignCenter,name[0].upper())
    p.end()
    return QIcon(pix)


def segments(options, parent, callback, width=64, pref=""):
    frame = QFrame(parent)
    frame.setObjectName("segments")
    layout = QHBoxLayout(frame)
    layout.setContentsMargins(3,3,3,3)
    layout.setSpacing(0)
    group = QButtonGroup(frame)
    buttons = {}
    for key,text in options.items():
        b = QPushButton(text)
        b.setObjectName("choice")
        b.setProperty("action",key)
        b.setCheckable(True)
        b.setAccessibleName(pref+text)
        if key in HELP:
            b.setToolTip(HELP[key])
        b.setFixedSize(width,29)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda _,k=key:callback(k))
        group.addButton(b)
        layout.addWidget(b)
        buttons[key] = b
    frame.setFixedSize(width*len(options)+6,35)
    return frame,buttons

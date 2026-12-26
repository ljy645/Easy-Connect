"""OS-composited frame and a short, event-driven sidebar selection animation."""
import ctypes
from ctypes import wintypes
import win32con
import win32gui
import sys
import winreg
from PySide6.QtCore import Qt,QEvent,QPropertyAnimation,QEasingCurve,QTimer,QRect,QVariantAnimation
from PySide6.QtWidgets import QFrame,QApplication
from appearance import is_dark

EXTRA="""
QFrame#tabSelection {background:#fff;border:1px solid #dfe4ec;border-radius:8px;}
QFrame#segments[sliding="true"] QPushButton#choice:checked,
QFrame#segments[sliding="true"] QPushButton#choice:checked:focus {
    background:transparent;border-color:transparent;
}
QFrame#content {background:#f6f7fa;}
QLabel#category {font-size:13px;font-weight:600; color:#63728a;}
QPushButton#sectionNav,QPushButton#sectionNav:focus,QPushButton#sectionNav:checked {
    font-family:"Source Han Sans SC","Microsoft YaHei UI"; font-size:16px; font-weight:500;
    background:transparent;border:0;padding:10px 12px;min-height:26px;
}
QPushButton#sectionNav:checked {font-weight:600;color:#134e9e;}
QPushButton#sectionNav:hover:!checked {background:rgba(255,255,255,115);}
QPushButton#sectionNav:pressed {background:rgba(115,152,221,42);}
QFrame#navSelection {background:rgba(255,255,255,229);border:1px solid rgba(107,141,189,34);border-radius:13px;}
QPushButton#site {min-height:129px;max-height:129px;background:#f1f5fb;border:1px solid #e8edf6;border-radius:14px;padding:0;}
QPushButton#site:hover {background:#e8f1ff;border-color:#95b9f4;}
QPushButton#site:pressed {background:#dcecff;}
QPushButton#diagTool {background:#edf4ff;border:0;color:#225fb4;padding:7px 10px;border-radius:10px;font-weight:500;}
QPushButton#diagTool:hover {background:#deebff;}
QPushButton#diagTool:disabled{background:#edf0f5;color:#8794a7;}
QLabel#siteTime {color:#687991;font-size:13px;font-weight:500;}
QLabel#siteTime[state="good"]{color:#008167;}
QLabel#siteTime[state="mid"]{color:#a96007;}
QLabel#siteTime[state="bad"]{color:#c0394e;}
QCheckBox {spacing:8px;font-size:13px;}
QCheckBox::indicator {width:14px;height:14px;border:1px solid #8799b4;border-radius:5px;}
QCheckBox::indicator:checked {background:#1671e9;border:2px solid #86bafc;width:12px;height:12px;}
"""
EXTRA_NIGHT="""
QFrame#tabSelection {background:#3c4b64;border-color:#475978;}
QFrame#content {background:#151922;}
QLabel#category {color:#acbbd4;}
QFrame#navSelection {background:rgba(67,107,169,116);border-color:rgba(129,175,245,34);}
QPushButton#sectionNav {color:#e2ecfe;}
QPushButton#sectionNav:checked {color:#f5f9ff;}
QPushButton#sectionNav:hover:!checked {background:rgba(129,158,213,34);}
QPushButton#site {background:#293348;border:1px solid #303d54;}
QPushButton#site:hover {background:#2e405b;border-color:#5574a3;}
QPushButton#site:pressed {background:#344a6e;}
QPushButton#diagTool {background:#293d58;color:#a0caff;}
QPushButton#diagTool:hover {background:#34557c;}
QPushButton#diagTool:disabled{background:#29303e;color:#8392a8;}
QLabel#siteTime {color:#b3c2db;}
QLabel#siteTime[state="good"]{color:#5ce1ba;}
QLabel#siteTime[state="mid"]{color:#ffc266;}
QLabel#siteTime[state="bad"]{color:#ff8793;}
"""


class SidebarClip(QFrame):
    """Translate a fixed-width panel inside a clip so captions never wrap."""
    extent=216

    def __init__(self,toggle):
        super().__init__()
        self.panel=QFrame(self)
        self.panel.setObjectName("side")
        self.toggle=toggle
        self.expanded=True
        self.motion=QVariantAnimation(self)
        self.motion.setEasingCurve(QEasingCurve.InOutCubic)
        self.motion.valueChanged.connect(self.place)
        self.setFixedWidth(self.extent)
        self.place(self.extent)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.panel.setGeometry(self.width()-self.extent,0,self.extent,self.height())

    def place(self,width):
        self.setFixedWidth(width)
        self.panel.setVisible(width>0)
        self.toggle.progress=width/self.extent
        self.toggle.update()

    def set_expanded(self,expanded):
        self.expanded=expanded
        self.motion.stop()
        end=self.extent if expanded else 0
        self.toggle.setToolTip(("收起侧栏" if expanded else "展开侧栏")+"   Ctrl+B")
        focus=QApplication.focusWidget()
        if not expanded and focus and self.panel.isAncestorOf(focus):
            self.toggle.setFocus()
        if not self.isVisible() or self.width()==end or not QApplication.instance().property("ecMotion"):
            self.place(end)
            return
        self.motion.setDuration(round(105+125*abs(end-self.width())/self.extent))
        self.motion.setStartValue(self.width())
        self.motion.setEndValue(end)
        self.motion.start()


class Selection(QFrame):
    def __init__(self,parent,buttons,name="navSelection"):
        super().__init__(parent)
        self.setObjectName(name)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.motion=QPropertyAnimation(self,b"geometry",self)
        self.motion.setDuration(180 if name=="tabSelection" else 205)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.selected=None
        self.lower()
        for b in buttons:
            b.installEventFilter(self)
            if name=="tabSelection":
                b.toggled.connect(lambda checked,target=b:self.follow(target) if checked else None)

    def follow(self,target):
        rect=target.geometry()
        animate=bool(self.selected and self.isVisible() and target!=self.selected and
                     QApplication.instance().property("ecMotion") is not False)
        self.selected=target
        self.motion.stop()
        if animate:
            self.motion.setStartValue(self.geometry())
            self.motion.setEndValue(rect)
            self.motion.start()
        else:
            self.setGeometry(rect)

    def eventFilter(self,obj,event):
        if obj==self.selected and event.type() in (QEvent.Move,QEvent.Resize,QEvent.Show):
            self.motion.stop()
            self.setGeometry(obj.geometry())
        return False


def window_motion(w, enabled):
    """Keep the Windows caption style for DWM transitions, with Qt drawing the title."""
    hwnd=int(w.winId())
    style=win32gui.GetWindowLong(hwnd,win32con.GWL_STYLE)
    if style & win32con.WS_CAPTION != win32con.WS_CAPTION:
        win32gui.SetWindowLong(hwnd,win32con.GWL_STYLE,style|win32con.WS_CAPTION)
        flags=(win32con.SWP_FRAMECHANGED|win32con.SWP_NOMOVE|win32con.SWP_NOSIZE|
               win32con.SWP_NOZORDER|win32con.SWP_NOACTIVATE)
        win32gui.SetWindowPos(hwnd,0,0,0,0,0,flags)
    # DWMWA_TRANSITIONS_FORCEDISABLED applies to this window only.
    disabled=wintypes.BOOL(not enabled)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd),3,ctypes.byref(disabled),ctypes.sizeof(disabled))


def custom_frame(message):
    msg=wintypes.MSG.from_address(int(message))
    # A layered window needs the entire native surface for Qt's backing store.
    # Insetting the client rect here can leave the pre-maximize image frozen.
    return msg.message==win32con.WM_NCCALCSIZE


def frame_padding(rect,work):
    """Only inset the part of a maximized frame outside the screen work area."""
    if not rect.contains(work):
        return (0,0,0,0)
    return (work.left()-rect.left(),work.top()-rect.top(),
            rect.right()-work.right(),rect.bottom()-work.bottom())


def supported():
    return sys.platform=="win32" and sys.getwindowsversion().build>=22621


def transparency():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return bool(winreg.QueryValueEx(key,"EnableTransparency")[0])
    except OSError:
        return True


def acrylic(hwnd,enabled,dark):
    # Windows 11 WCA_ACCENT_POLICY. A near-clear tint lets the compositor
    # blur the background. The Qt chrome provides the final tint.
    class Policy(ctypes.Structure):
        _fields_=[("state",ctypes.c_int),("flags",ctypes.c_int),
                  ("tint",ctypes.c_uint),("animation",ctypes.c_int)]
    class Data(ctypes.Structure):
        _fields_=[("key",ctypes.c_int),("data",ctypes.c_void_p),("size",ctypes.c_size_t)]
    policy=Policy(4 if enabled else 0,2,0x011e1810 if dark else 0x01fff9f3,0)
    data=Data(19,ctypes.addressof(policy),ctypes.sizeof(policy))
    try:
        return bool(ctypes.windll.user32.SetWindowCompositionAttribute(hwnd,ctypes.byref(data)))
    except (AttributeError,OSError):
        return False


def material(w):
    # No software blur or capture loop. Windows provides the underlay when available.
    dark=is_dark()
    effect=w.prefs.get("glass","mica")
    glass=frosted=False
    if supported():
        try:
            dwm=ctypes.windll.dwmapi
            hwnd=ctypes.c_void_p(int(w.winId()))
            def attr(key,value):
                val=ctypes.c_int(value)
                return dwm.DwmSetWindowAttribute(hwnd,key,ctypes.byref(val),ctypes.sizeof(val))==0
            attr(20,int(dark))
            attr(33,2)
            mode={"mica":2,"blur":3,"off":1}[effect] if transparency() else 1
            def backdrop(value):
                margins=(ctypes.c_int*4)(*([-1]*4 if value!=1 else [0]*4))
                ok=dwm.DwmExtendFrameIntoClientArea(hwnd,ctypes.byref(margins))==0
                return attr(38,value) and ok
            if getattr(w,"frosted",False):
                acrylic(hwnd,False,dark)
            if mode==3 and backdrop(1):
                frosted=acrylic(hwnd,True,dark)
            glass=frosted or (backdrop(mode) and mode!=1)
        except (AttributeError,OSError):
            glass=False
    w.frosted=frosted
    w.glass_active=glass
    if glass:
        alpha=(108 if dark else 84) if frosted else 185
        surface="24,31,46" if dark else "235,242,253"
        top="21,27,40" if dark else "244,248,255"
        border="rgba(165,190,224,40)" if dark else "rgba(102,134,170,50)"
        w.setStyleSheet(f"""
            QMainWindow#shell, QWidget#main {{background:transparent;}}
            QFrame#side {{background:rgba({surface},{alpha});border-right:1px solid {border};}}
            QFrame#chrome {{background:rgba({top},{alpha});border-bottom:1px solid {border};}}
        """)
    else:
        w.setStyleSheet("")
    w.update()
    return glass

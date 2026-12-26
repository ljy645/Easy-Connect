"""A single painted, virtualized list. Only visible rows request icons or paint."""
from dataclasses import dataclass
from functools import lru_cache
from PySide6.QtCore import (Qt,QRect,QSize,QAbstractListModel,QEvent,QObject,
                            QPropertyAnimation,QVariantAnimation,QEasingCurve,QAbstractAnimation)
from PySide6.QtGui import QColor,QFont,QFontMetrics,QPainter,QPainterPath,QPen
from PySide6.QtWidgets import (QListView,QStyledItemDelegate,QAbstractItemView,
                               QStyle,QToolTip,QMenu,QApplication)
from appearance import ink,interface_font
from desktop import NAMES,CHOICES,HELP,app_icon

KEYS=list(CHOICES)
COLORS=["#31415a","#097354","#155dcb","#b62b40"]
TINTS=["#ffffff","#daf7e9","#dfebff","#ffe4e7"]
ROUTES={"代理":"#2067d4","直连":"#078064","混合":"#8350c0","阻止":"#b62b40"}


def speed(n):
    if n<1024:
        return f"{n:.0f} B/s"
    for unit in ("KB/s","MB/s","GB/s"):
        n/=1024
        if n<1024 or unit=="GB/s":
            return f"{n:.1f} {unit}"


@lru_cache(maxsize=24)
def font(size,bold=False,cjk=False):
    if cjk:
        return interface_font(size,bold)
    f=QFont()
    f.setFamilies(["Segoe UI Variable Text","Segoe UI","HarmonyOS Sans SC","Microsoft YaHei UI"])
    f.setPixelSize(size)
    f.setWeight(QFont.DemiBold if bold else QFont.Normal)
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


class Glide(QObject):
    def __init__(self,view):
        super().__init__(view)
        self.view=view
        if isinstance(view,QAbstractItemView):
            view.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.bar=view.verticalScrollBar()
        self.motion=QPropertyAnimation(self.bar,b"value",self)
        self.motion.setDuration(210)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.bar.sliderPressed.connect(self.motion.stop)
        view.viewport().installEventFilter(self)
        view.glide=self

    def scroll(self,delta):
        v=self.bar.value()
        end=v
        if self.motion.state()==QAbstractAnimation.Running:
            prev=self.motion.endValue()
            if (prev-v)*delta>0:
                end=prev
            self.motion.stop()
        target=max(0,min(self.bar.maximum(),round(end+delta)))
        if QApplication.instance().property("ecMotion") is False:
            self.bar.setValue(target)
            return
        if target!=v:
            self.motion.setStartValue(v)
            self.motion.setEndValue(target)
            self.motion.start()

    def eventFilter(self,obj,e):
        if e.type()==QEvent.Wheel:
            if e.pixelDelta().y():
                self.motion.stop()
                self.bar.setValue(self.bar.value()-e.pixelDelta().y())
                return True
            if e.angleDelta().y():
                self.scroll(-e.angleDelta().y()/120*115)
                e.accept()
                return True
        return False


@dataclass
class Item:
    name:str
    path:str
    action:str
    favorite:bool
    online:bool
    traffic:object
    note:str=""
    tooltip:str=""

    @property
    def key(self):
        return self.name.casefold()

    @property
    def title(self):
        return NAMES.get(self.key[:-4],self.name[:-4])


class Items(QAbstractListModel):
    def __init__(self,parent):
        super().__init__(parent)
        self.rows=[]

    def rowCount(self,parent=None):
        return 0 if parent and parent.isValid() else len(self.rows)

    def data(self,index,role):
        if index.isValid() and 0<=index.row()<len(self.rows):
            row=self.rows[index.row()]
            if role==Qt.DisplayRole:
                return row.title
            if role==Qt.AccessibleTextRole:
                return f"{row.title}，{row.traffic.label}，下载 {speed(row.traffic.down)}，上传 {speed(row.traffic.up)}，策略 {CHOICES[row.action]}"


def columns(w):
    # Keep the action strip from jumping at breakpoints during sidebar motion.
    sw=max(54,min(65,round(54+(w-720)/18)))
    x=w-19-sw*4
    return x-292,x-118,x,sw


class Heading(QListView):
    # Overridden paint only, no items or focus.
    def __init__(self,view):
        super().__init__()
        self.view=view
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedHeight(36)
        self.setStyleSheet("border:0; background:transparent; padding:0;")
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

    def paintEvent(self,event):
        p=QPainter(self.viewport())
        p.setFont(font(13,True,True))
        p.setPen(ink("#667185"))
        a,b,c,d=columns(self.view.viewport().width())
        for x,text in [(51,"应用"),(a,"实际出口"),(b,"实时速率"),(c+8,"分流方式")]:
            p.drawText(QRect(x,1,110,34),Qt.AlignVCenter|Qt.AlignLeft,text)
        p.end()


class Painter(QStyledItemDelegate):
    def __init__(self,view):
        super().__init__(view)
        self.view=view
        self.star=QPainterPath()
        for i,(x,y) in enumerate([(0,-9),(2.8,-3.1),(9,-2.4),(4.5,2),(5.6,8),
                                  (0,5),(-5.6,8),(-4.5,2),(-9,-2.4),(-2.8,-3.1)]):
            (self.star.lineTo if i else self.star.moveTo)(x,y)
        self.star.closeSubpath()

    def sizeHint(self,opt,index):
        return QSize(100,74)

    def paint(self,p,opt,index):
        if index.row()>=len(self.view.data_set.rows):
            return
        item=self.view.data_set.rows[index.row()]
        r=opt.rect
        p.save()
        p.translate(r.topLeft())
        p.setClipRect(0,0,r.width(),r.height())
        w=r.width()
        a,b,c,sw=columns(w)
        p.setRenderHint(QPainter.Antialiasing)
        if opt.state & QStyle.State_MouseOver or (opt.state & QStyle.State_HasFocus and self.view.keyboard):
            p.fillRect(0,0,w,74,ink("#f5f8ff"))
        p.fillRect(50,73,w-66,1,ink("#edf0f5"))

        def text(x,y,width,h,value,size=13,color="#687386",bold=False,center=False):
            f=font(size,bold,not value.isascii())
            p.setFont(f)
            p.setPen(ink(color))
            if not center:
                value=QFontMetrics(f).elidedText(value,Qt.ElideRight,max(width,5))
            p.drawText(QRect(x,y,width,h),Qt.AlignCenter if center else Qt.AlignVCenter|Qt.AlignLeft,value)

        def pill(rect,radius,color):
            p.setPen(Qt.NoPen)
            p.setBrush(ink(color))
            p.drawRoundedRect(rect,radius,radius)

        p.save()
        p.translate(25,36)
        if self.view.star_key==item.key:
            p.scale(self.view.star_scale,self.view.star_scale)
        p.setPen(QPen(ink("#df9a10" if item.favorite else "#a4adbd"),1.4,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        p.setBrush(ink("#ffbf37") if item.favorite else Qt.NoBrush)
        p.drawPath(self.star)
        p.restore()
        app_icon(item.name,item.path).paint(p,QRect(50,19,36,36))
        text(99,14,a-109,24,item.title,16,"#182334",True)
        text(99,38,a-109,21,item.name,12)
        route=item.traffic.label if item.online or item.traffic.count else "未运行"
        route_color=ROUTES.get(route,"#6a7587")
        pill(QRect(a,33,8,8),4,route_color if route in ROUTES else "#c2cad6")
        text(a+15,20 if item.note else 25,b-a-20,23,route,13,route_color,True)
        if item.note:
            text(a,41,b-a-8,18,item.note,11,"#cd8024" if len(item.traffic.nodes)>1 else "#687386")
        for i,n in enumerate([item.traffic.down,item.traffic.up]):
            y=16+i*21
            arrow="↑" if i else "↓"
            color=("#356fc8" if i else "#087b67") if n else "#9ca6b5"
            if n and (item.key,i) in self.view.moving_arrows:
                direction=-1 if i else 1
                shift=round(self.view.rate_progress*20)*direction
                p.save()
                p.setClipRect(QRect(b,y,17,20),Qt.IntersectClip)
                text(b,y+shift,17,20,arrow,15,color,True)
                text(b,y+shift-direction*20,17,20,arrow,15,color,True)
                p.restore()
            else:
                text(b,y,17,20,arrow,15,color,True)
            text(b+19,y,c-b-24,20,speed(n),13,"#35435b" if n else "#788496")
        if not self.view.active:
            p.setOpacity(.64)
        pill(QRect(c-3,19,sw*4+6,36),11,"#eff1f5")
        selected=KEYS.index(item.action)
        actual=self.view.animated.get(item.key,selected)
        pill(QRect(c+round(actual*sw),23,sw,30),8,"#dce1e9")
        pill(QRect(c+round(actual*sw),22,sw,30),8,TINTS[selected])
        for j,k in enumerate(KEYS):
            text(c+sw*j,22,sw,30,CHOICES[k],13,COLORS[j] if j==selected else "#555f70",j==selected,True)
        p.restore()


class AppList(QListView):
    def __init__(self,route,favorite):
        super().__init__()
        self.route=route
        self.favorite=favorite
        self.data_set=Items(self)
        self.setModel(self.data_set)
        self.setObjectName("routingList")
        self.setStyleSheet("QListView#routingList{background:transparent;border:none;outline:none;padding:0px;}")
        self.setUniformItemSizes(True)
        self.setItemDelegate(Painter(self))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setSelectionMode(QAbstractItemView.NoSelection)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.running=False
        self.active=False
        self.moving_arrows=set()
        self.rate_progress=1.
        self.rate_motion=QVariantAnimation(self)
        self.rate_motion.setDuration(300)
        self.rate_motion.setStartValue(0.)
        self.rate_motion.setEndValue(1.)
        self.rate_motion.setEasingCurve(QEasingCurve.InOutSine)
        self.rate_motion.valueChanged.connect(self.rate_step)
        self.rate_motion.finished.connect(self.moving_arrows.clear)
        self.keyboard=False
        self.animated={}
        self.motion=QVariantAnimation(self)
        self.motion.setDuration(165)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.motion.valueChanged.connect(self.step)
        self.motion.finished.connect(self.animated.clear)
        self.changed_key=""
        self.star_key=""
        self.star_scale=1.
        self.star_motion=QVariantAnimation(self)
        self.star_motion.setDuration(190)
        self.star_motion.setStartValue(.82)
        self.star_motion.setKeyValueAt(.45,1.14)
        self.star_motion.setEndValue(1.)
        self.star_motion.setEasingCurve(QEasingCurve.InOutSine)
        self.star_motion.valueChanged.connect(self.star_step)
        self.pressed_target=None
        self.heading=Heading(self)
        self.verticalScrollBar().rangeChanged.connect(self.heading.update)
        Glide(self)

    def step(self,value):
        self.animated[self.changed_key]=value
        self.viewport().update()

    def star_step(self,value):
        self.star_scale=value
        self.viewport().update(8,0,34,self.viewport().height())

    def pulse_star(self,key):
        self.star_motion.stop()
        self.star_key=key
        self.star_motion.start()

    def rate_step(self,progress):
        self.rate_progress=progress
        view=self.viewport()
        b=columns(view.width())[1]
        view.update(b,0,17,view.height())

    def update_rates(self,rows):
        old_rows=self.data_set.rows
        if not self.isVisible() or QApplication.instance().property("ecMotion") is False:
            self.rate_motion.stop()
            self.moving_arrows.clear()
            return
        changes=set()
        first=max(0,self.indexAt(self.viewport().rect().topLeft()).row())
        for i in range(first,min(len(rows),len(old_rows),first+self.viewport().height()//74+2)):
            row,old=rows[i],old_rows[i]
            if row.key!=old.key or row.traffic is old.traffic:
                continue
            for j,value in enumerate((row.traffic.down,row.traffic.up)):
                if value>=.5:
                    changes.add((row.key,j))
        if changes:
            self.rate_motion.stop()
            self.moving_arrows.clear()
            self.moving_arrows.update(changes)
            self.rate_progress=0.
            self.rate_motion.start()

    def set_rows(self,rows,running,active=None):
        self.running=running
        self.active=running if active is None else active
        self.update_rates(rows)
        model=self.data_set
        if [r.key for r in rows]!=[r.key for r in model.rows]:
            scroll=self.verticalScrollBar().value()
            selected=self.currentIndex().row()
            self.glide.motion.stop()
            model.beginResetModel()
            model.rows=rows
            model.endResetModel()
            self.doItemsLayout()
            if selected>=0 and rows:
                self.setCurrentIndex(model.index(min(selected,len(rows)-1)))
            self.verticalScrollBar().setValue(scroll)
        else:
            model.rows=rows
        self.viewport().update()

    def locate(self,pos):
        index=self.indexAt(pos)
        if not index.isValid():
            return None,None
        item=self.data_set.rows[index.row()]
        a,b,x,sw=columns(self.visualRect(index).width())
        if pos.x()<48:
            return item,"star"
        if x<=pos.x()<x+4*sw and abs(self.visualRect(index).center().y()-pos.y())<22:
            return item,KEYS[(pos.x()-x)//sw]
        return item,None

    def mouseMoveEvent(self,e):
        item,key=self.locate(e.pos())
        self.viewport().setCursor(Qt.PointingHandCursor if key=="star" or (self.running and key) else Qt.ArrowCursor)
        super().mouseMoveEvent(e)

    def viewportEvent(self,e):
        if e.type()==QEvent.ToolTip:
            item,k=self.locate(e.pos())
            if item:
                tip=("从常用移除" if item.favorite else "添加到常用") if k=="star" else (
                    HELP[k] if k and self.running else "请先启动分流" if k else item.tooltip or item.name)
                QToolTip.showText(e.globalPos(),tip,self)
                return True
        return super().viewportEvent(e)

    def mousePressEvent(self,e):
        self.keyboard=False
        item,key=self.locate(e.pos())
        self.pressed_target=(item.key,key) if item and key else None
        super().mousePressEvent(e)

    def mouseReleaseEvent(self,e):
        super().mouseReleaseEvent(e)
        item,key=self.locate(e.pos())
        if item and key and self.pressed_target==(item.key,key) and e.button()==Qt.LeftButton:
            self.choose(item,key)
        self.pressed_target=None

    def choose(self,item,key):
        if key=="star":
            self.favorite(item)
        elif self.running:
            if key!=item.action and QApplication.instance().property("ecMotion") is not False:
                self.motion.stop()
                self.animated.clear()
                self.changed_key=item.key
                self.motion.setStartValue(float(KEYS.index(item.action)))
                self.motion.setEndValue(float(KEYS.index(key)))
                self.motion.start()
            self.route(item.name,key)

    def keyPressEvent(self,e):
        self.keyboard=True
        if self.currentIndex().isValid():
            item=self.data_set.rows[self.currentIndex().row()]
            if e.key() in (Qt.Key_F,Qt.Key_Space):
                self.choose(item,"star")
                return
            if Qt.Key_1<=e.key()<=Qt.Key_4 and not e.modifiers():
                self.choose(item,KEYS[e.key()-Qt.Key_1])
                return
        super().keyPressEvent(e)

    def contextMenuEvent(self,e):
        item,_=self.locate(e.pos())
        if item:
            menu=QMenu(self)
            star=menu.addAction("从常用移除" if item.favorite else "添加到常用")
            if menu.exec(e.globalPos())==star:
                self.favorite(item)

"""Asynchronous, opt-in tests. Only ever connect via Clash's local mixed port."""
import http.client
import json
import ipaddress
import maxminddb
import ssl
import time
import zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

from PySide6.QtCore import Qt,QTimer,Signal,QSize,QRectF,QVariantAnimation,QEasingCurve
from PySide6.QtGui import QPixmap,QPainter,QIcon,QColor,QPainterPath
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QWidget,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,QScrollArea,
    QInputDialog,QMenu,QMessageBox,QLabel,QPushButton,QSizePolicy)
from engine import normalize,read_json,write_json,Problem,get_profile,HOME
from routing import route_label
from desktop import ART,symbol
from appearance import is_dark
from site_icons import ICONS
from applist import Glide

DEFAULT_SITES={
    "www.apple.com": ("Apple","apple","#242b39"),
    "github.com": ("GitHub","github","#1d2534"),
    "www.google.com": ("Google","google","#4185f4"),
    "www.youtube.com": ("YouTube","youtube","#ff2439"),
    "www.bilibili.com": ("哔哩哔哩","bilibili","#f3739a"),
}
ART.update({
    "test":'<path d="M3 18a10 10 0 1 1 18 0M12 14l5-6M5 11l1.5.8M12 5v2M19 11l-1.5.8"/><circle cx="12" cy="15" r="2"/>',
    "pin":'<path d="M12 22c3-4 8-8 8-13a8 8 0 0 0-16 0c0 5 5 9 8 13z"/><circle cx="12" cy="9" r="2.8"/>',
    "refresh":'<path d="M20 5v6h-6M20 11a8 8 0 1 0-1.6 6.2"/>',
    "eye":'<path d="M2 12Q12 -3 22 12Q12 27 2 12Z"/><circle cx="12" cy="12" r="3"/>',
    "hide":'<path d="M3 3l18 18M6 7l-4 5q6 8 14 6M10 5q7-1 12 7l-3 4"/>',
    "world":'<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>'
})


@lru_cache(maxsize=1)
def ssl_context():
    return ssl.create_default_context()


def tunnel(host,port):
    if not isinstance(port,int) or not 1<=port<=65535:
        raise Problem("请检查 Clash 混合端口")
    c=http.client.HTTPSConnection("127.0.0.1",port,timeout=6,context=ssl_context())
    c.set_tunnel(host,443)
    return c


def measure(host,port):
    host=normalize("DOMAIN-SUFFIX",host)
    c=tunnel(host,port)
    try:
        start=time.perf_counter()
        c.connect()
        return max(1,round((time.perf_counter()-start)*1000))
    finally:
        c.close()


def ip_fields(obj):
    ip=str(ipaddress.ip_address(obj["ip"]))
    def field(key):
        text=" ".join(str(obj.get(key) or "").split())
        return text[:120] if text else "—"
    loc=list(dict.fromkeys(field(k) for k in ("city","region") if field(k)!="—"))
    prefix,_,name=field("org").partition(" ")
    has_asn=prefix.startswith("AS") and prefix[2:].isdigit()
    org=(name or "—") if has_asn else field("org")
    coords=""
    try:
        lat,lon=map(float,field("loc").split(","))
        if -90<=lat<=90 and -180<=lon<=180:
            coords=f"{lon:.2f}, {lat:.2f}"
    except ValueError:
        pass
    return {"ip":ip,"code":field("country").upper(),"location":", ".join(loc) or "—",
            "org":org,"isp":field("isp") if obj.get("isp") else org,"coords":coords,"zone":field("timezone"),
            "asn":prefix if has_asn else "—"}


COUNTRY_NAMES={
    "CN":"中国","HK":"中国香港","TW":"中国台湾","MO":"中国澳门","US":"美国","JP":"日本",
    "SG":"新加坡","KR":"韩国","GB":"英国","DE":"德国","FR":"法国","NL":"荷兰","CA":"加拿大",
    "AU":"澳大利亚","RU":"俄罗斯","IN":"印度","TR":"土耳其","BR":"巴西","CH":"瑞士","SE":"瑞典",
    "NO":"挪威","FI":"芬兰","IT":"意大利","ES":"西班牙","PL":"波兰","IE":"爱尔兰","AT":"奥地利",
    "BE":"比利时","DK":"丹麦","PT":"葡萄牙","CZ":"捷克","UA":"乌克兰","AE":"阿联酋","TH":"泰国",
    "VN":"越南","MY":"马来西亚","PH":"菲律宾","ID":"印度尼西亚","NZ":"新西兰","ZA":"南非",
    "MX":"墨西哥","AR":"阿根廷","CL":"智利","IL":"以色列","LU":"卢森堡",
}


def country_name(code):
    code=(code or "").strip().upper()
    if not code or code=="—":
        return ""
    return COUNTRY_NAMES.get(code,code)


def format_egress(country,ip):
    return f"{country} {ip}" if country else ip


def check_path(c,host,expected):
    """Match this particular CONNECT tunnel while the TLS socket is still open."""
    c.connect()
    src=c.sock.getsockname()[1]
    api=get_profile(HOME)[2]
    matches=[]
    for conn in api.call("connections").get("connections") or []:
        m=conn["metadata"]
        if (str(m.get("sourcePort"))==str(src) and m.get("host")==host
                and m.get("sourceIP") in ("127.0.0.1","::1","::ffff:127.0.0.1")):
            matches.append(conn)
    if len(matches)!=1 or not matches[0].get("chains"):
        raise Problem("未能核实出口")
    proxies=api.call("proxies")["proxies"]
    direct={n for n,v in proxies.items() if v.get("type")=="Direct"}
    actual=route_label(matches[0],direct)
    if actual!=expected:
        raise Problem("实际走"+actual+"，请检查分流")


def lookup(port,verify=False):
    c=tunnel("ipinfo.io",port)
    try:
        if verify:
            check_path(c,"ipinfo.io","代理")
        c.request("GET","/json",headers={"Host":"ipinfo.io","User-Agent":"EasyConnect/4.1 (Windows)",
                                             "Accept":"application/json","Connection":"close"})
        r=c.getresponse()
        if r.status!=200:
            raise Problem(f"IPinfo 暂不可用（{r.status}）")
        return ip_fields(json.loads(r.read(32768)))
    finally:
        c.close()


@lru_cache(maxsize=4)
def city_index(code):
    if not (len(code)==2 and code.isascii() and code.isalpha()):
        return {}
    with zipfile.ZipFile(Path(__file__).with_name("cities.zip")) as db:
        return json.loads(db.read(code+".json"))


def local_details(ip,code,city):
    details={}
    try:
        with maxminddb.open_database(str(HOME/"ASN.mmdb"),mode=maxminddb.MODE_MMAP) as db:
            network=db.get(ip) or {}
            number=network.get("autonomous_system_number")
            if number:
                details["asn"]=f"AS{number}"
            if network.get("autonomous_system_organization"):
                details["org"]=network["autonomous_system_organization"]
    except (OSError,ValueError,RuntimeError):
        pass
    try:
        point=city_index(code).get(city.casefold())
        if point:
            zone,lon,lat=point
            details.update(zone=zone,coords=f"{lon:.2f}, {lat:.2f}")
    except (OSError,KeyError,ValueError,zipfile.BadZipFile):
        pass
    return details


def direct_fields(data,details=False):
    ip=str(ipaddress.ip_address(data["ip"]))
    parts=[s.strip() if isinstance(s,str) else "" for s in (data.get("location") or [])]
    country=parts[0] if parts else ""
    code=next((k for k,v in COUNTRY_NAMES.items() if country==v),"")
    if country in ("中国大陆","中华人民共和国"):
        code="CN"
    location=" · ".join(dict.fromkeys(x for x in parts[1:4] if x)) or "—"
    result={"ip":ip,"country":country,"code":code,"location":location,
            "isp":(parts[4] if len(parts)>4 else "") or "—","label":format_egress(country,ip)}
    if details:
        city=parts[2] if len(parts)>2 else ""
        if not city and len(parts)>1 and parts[1] in ("北京","天津","上海","重庆","北京市","天津市","上海市","重庆市"):
            city=parts[1]
        result.update(local_details(ip,code,city))
    return result


def lookup_direct(port,details=False):
    c=tunnel("myip.ipip.net",port)
    try:
        check_path(c,"myip.ipip.net","直连")
        c.request("GET","/json",headers={"Host":"myip.ipip.net","User-Agent":"EasyConnect/4.5 (Windows)",
                                             "Accept":"application/json","Connection":"close"})
        r=c.getresponse()
        if r.status!=200:
            raise Problem(f"直连 IP 查询不可用（{r.status}）")
        data=json.loads(r.read(32768)).get("data") or {}
        return direct_fields(data,details)
    finally:
        c.close()


def lookup_egress(port):
    result={}
    try:
        info=lookup(port)
        country=country_name(info["code"])
        result["proxy"]={"ip":info["ip"],"country":country,"location":info["location"],
                         "label":format_egress(country,info["ip"])}
    except Exception:
        pass
    try:
        result["direct"]=lookup_direct(port)
    except Exception:
        pass
    return result


@lru_cache(maxsize=24)
def brand(slug,color,night):
    if not slug:
        return symbol("world","#7bb7ff" if night else "#336ada")
    if night and slug in ("apple","github"):
        color="#eef4ff"
    if slug=="google":
        shapes=('<path fill="#4285F4" d="M22.6 12.25c0-.75-.07-1.47-.19-2.16H12v4.09h5.94a5.1 5.1 0 0 1-2.2 3.34v2.65h3.55c2.08-1.93 3.31-4.77 3.31-7.92Z"/>'
                '<path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.29-2.83l-3.55-2.65c-.97.66-2.21 1.05-3.74 1.05a6.6 6.6 0 0 1-6.2-4.57H2.15v2.8A11 11 0 0 0 12 23Z"/>'
                '<path fill="#FBBC05" d="M5.8 14a6.63 6.63 0 0 1 0-4V7.2H2.15a11.05 11.05 0 0 0 0 9.6Z"/>'
                '<path fill="#EA4335" d="M12 5.43c1.62 0 3.06.56 4.2 1.64l3.14-3.14A10.55 10.55 0 0 0 12 1a11 11 0 0 0-9.85 6.2L5.8 10A6.6 6.6 0 0 1 12 5.43Z"/>')
    else:
        shapes=('<rect fill="white" x="7" y="7" width="10" height="10"/>' if slug=="youtube" else "")
        shapes+=f'<path fill="{color}" d="{ICONS[slug]}"/>'
    pix=QPixmap(96,96)
    pix.fill(Qt.transparent)
    p=QPainter(pix)
    QSvgRenderer(('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'+shapes+'</svg>').encode()).render(p)
    p.end()
    return QIcon(pix)


def text(value,name="hint"):
    label=QLabel(value)
    label.setObjectName(name)
    label.setTextFormat(Qt.PlainText)
    return label


def tool(title,fn,tip=""):
    b=QPushButton(title)
    b.setCursor(Qt.PointingHandCursor)
    b.setObjectName("diagTool")
    b.setIconSize(QSize(18,18))
    b.setAccessibleName(tip or title)
    b.setToolTip(tip or title)
    b.clicked.connect(fn)
    return b


class Tile(QPushButton):
    def __init__(self,host,panel):
        super().__init__()
        self.host=host
        self.setObjectName("site")
        self.setFixedHeight(131)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(host+"\n单击测速，右键管理")
        title,self.slug,self.color=DEFAULT_SITES.get(host,(host.removeprefix("www."),"",""))
        self.setAccessibleName(title+" 网站测试")
        col=QVBoxLayout(self)
        col.setContentsMargins(5,13,5,11)
        col.setSpacing(4)
        self.icon=text("")
        self.name=text(title,"pref")
        self.name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.result=text("点击测试","siteTime")
        for w in [self.icon,self.name,self.result]:
            w.setAlignment(Qt.AlignCenter)
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
            col.addWidget(w)
        self.clicked.connect(lambda:panel.run_site(host))
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda pos:panel.site_menu(host,self.mapToGlobal(pos)))
        self.restyle()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.name.setText(self.name.fontMetrics().elidedText(self.accessibleName().removesuffix(" 网站测试"),
                                                            Qt.ElideMiddle,max(40,self.width()-14)))

    def restyle(self):
        self.icon.setPixmap(brand(self.slug,self.color,is_dark()).pixmap(QSize(34,34),self.devicePixelRatioF()))

    def display(self,value,err=""):
        state="wait"
        if err:
            value=err
            state="bad"
        elif isinstance(value,int):
            state="good" if value<300 else "mid" if value<900 else "bad"
            value=f"{value} ms"
        self.result.setText(value)
        self.result.setProperty("state",state)
        self.result.style().unpolish(self.result)
        self.result.style().polish(self.result)


@lru_cache(maxsize=12)
def flag_icon(code):
    if len(code)!=2 or not code.isascii() or not code.isalpha():
        return symbol("world","#2787ec")
    try:
        with zipfile.ZipFile(Path(__file__).with_name("flags.zip")) as flags:
            svg=QSvgRenderer(flags.read(code.lower()+".svg"))
        if not svg.isValid():
            return symbol("world","#2787ec")
    except (OSError,KeyError,zipfile.BadZipFile):
        return symbol("world","#2787ec")
    pix=QPixmap(112,84)
    pix.fill(Qt.transparent)
    painter=QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    path=QPainterPath()
    path.addRoundedRect(QRectF(0,0,112,84),12,12)
    painter.setClipPath(path)
    svg.render(painter)
    painter.end()
    return QIcon(pix)


class RefreshSwitch(QPushButton):
    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setAccessibleName("每 300 秒自动刷新")
        self.setStyleSheet("padding:0;min-height:0;border:0;")
        self.setFixedSize(38,24)
        self.setChecked(True)
        self.position=1.
        self.slide=QVariantAnimation(self)
        self.slide.setDuration(155)
        self.slide.setEasingCurve(QEasingCurve.OutCubic)
        self.slide.valueChanged.connect(self.place)
        self.toggled.connect(self.move_thumb)

    def place(self,value):
        self.position=value
        self.update()

    def move_thumb(self,checked):
        self.slide.stop()
        if self.window().prefs["motion"]=="no":
            self.place(float(checked))
            return
        self.slide.setStartValue(self.position)
        self.slide.setEndValue(float(checked))
        self.slide.start()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(1 if self.isEnabled() else .45)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#48536b" if is_dark() else "#c1cbd9"))
        p.drawRoundedRect(QRectF(3,6,32,12),6,6)
        p.setOpacity(self.position*(1 if self.isEnabled() else .45))
        p.setBrush(QColor("#205a91" if is_dark() else "#86bafa"))
        p.drawRoundedRect(QRectF(3,6,32,12),6,6)
        p.setOpacity(1 if self.isEnabled() else .45)
        p.setBrush(QColor("#1886ec" if self.isChecked() else "#e2e8f4" if is_dark() else "#748198"))
        p.drawEllipse(QRectF(2+16*self.position,3,18,18))
        p.end()


class ExitColumn(QWidget):
    def __init__(self,title,source):
        super().__init__()
        self.address=""
        self.title=title
        self.setToolTip("数据来源 · "+source+"，未提供的字段显示为 —")
        grid=QGridLayout(self)
        grid.setContentsMargins(2,4,2,4)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(1,1)
        header=QHBoxLayout()
        header.setSpacing(7)
        self.dot=text("●","note")
        header.addWidget(self.dot)
        header.addWidget(text(title,"section"))
        header.addStretch()
        self.flag=text("")
        header.addWidget(self.flag)
        self.country=text("待查询","pref")
        header.addWidget(self.country)
        grid.addLayout(header,0,0,1,2)
        grid.addWidget(text("IP 地址"),1,0)
        line=QHBoxLayout()
        line.setSpacing(5)
        self.address_label=text("••••••••••","pref")
        self.address_label.setStyleSheet("font-family:'Segoe UI';font-size:14px;")
        self.address_label.setWordWrap(True)
        self.eye=tool("",self.toggle_ip,"显示或隐藏"+title+" IP")
        self.eye.setFixedSize(26,26)
        self.eye.setEnabled(False)
        line.addWidget(self.address_label)
        line.addWidget(self.eye)
        line.addStretch()
        grid.addLayout(line,1,1)
        self.info={}
        for i,(key,name) in enumerate([("isp","服务商"),("org","组织"),("location","位置"),
                                       ("asn","自治域"),("zone","时区"),("coords","经纬度")],2):
            grid.addWidget(text(name),i,0)
            label=text("—","pref")
            label.setWordWrap(True)
            label.setMinimumWidth(0)
            label.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            grid.addWidget(label,i,1)
            self.info[key]=label
        if title=="代理":
            self.info["isp"].setToolTip("IPinfo 未单独返回服务商时，显示自治系统所属组织。")
        else:
            for key in ("org","asn"):
                self.info[key].setToolTip("根据直连公网 IP 在 Clash 本地 ASN 数据库中查询")
            for key in ("zone","coords"):
                self.info[key].setToolTip("GeoNames 城市参考数据，坐标为经度、纬度，仅代表城市位置")

    def restyle(self,style):
        color=("#69adff" if is_dark() else "#146ed2") if self.title=="代理" else ("#50d7b4" if is_dark() else "#008167")
        self.dot.setStyleSheet("color:"+color)
        self.eye.setStyleSheet(style)
        self.update_eye()

    def update_eye(self):
        visible=self.address and self.address_label.text()==self.address
        self.eye.setIcon(symbol("hide" if visible else "eye","#eef4ff" if is_dark() else "#31415a"))

    def mask(self):
        self.address_label.setText("••••••••••" if self.address else "—")
        self.update_eye()

    def toggle_ip(self):
        if self.address and self.address_label.text()!=self.address:
            self.address_label.setText(self.address)
            self.update_eye()
        else:
            self.mask()

    def display(self,data=None,error=""):
        data=data or {}
        self.address=data.get("ip","")
        self.mask()
        self.eye.setEnabled(bool(self.address))
        code=data.get("code","")
        self.flag.setVisible(bool(code))
        if code:
            self.flag.setPixmap(flag_icon(code).pixmap(QSize(26,20),self.devicePixelRatioF()))
        self.country.setText(error or code or data.get("country") or "—")
        self.country.setToolTip(error or data.get("country") or country_name(code))
        for k,w in self.info.items():
            w.setText(data.get(k) or "—")


class Diagnostics(QScrollArea):
    completed=Signal(str,object,str)

    def __init__(self,window,path):
        super().__init__()
        self.host=window
        self.path=path
        self.sites=read_json(path,list(DEFAULT_SITES))
        self.tiles={}
        self.pending=set()
        self.pool=ThreadPoolExecutor(max_workers=5,thread_name_prefix="website")
        self.completed.connect(self.finish,Qt.QueuedConnection)
        self.closed=False
        self.ip_jobs={}
        self.port=0
        self.setWidgetResizable(True)
        Glide(self)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        base=QWidget()
        base.setObjectName("diagnostics")
        self.setWidget(base)
        self.setStyleSheet("QWidget#diagnostics{background:transparent;}")
        self.viewport().setAutoFillBackground(False)
        col=QVBoxLayout(base)
        col.setContentsMargins(29,19,29,20)
        col.setSpacing(16)
        col.addWidget(text("网络诊断","big"))
        def section(art,color,title):
            panel=QFrame()
            panel.setObjectName("card")
            body=QVBoxLayout(panel)
            body.setContentsMargins(21,15,21,16)
            body.setSpacing(13)
            line=QHBoxLayout()
            line.setSpacing(10)
            icon=text("")
            icon.setPixmap(symbol(art,"white",color).pixmap(QSize(32,32),self.devicePixelRatioF()))
            line.addWidget(icon)
            line.addWidget(text(title,"section"))
            line.addStretch()
            body.addLayout(line)
            col.addWidget(panel)
            return body,line

        top,line=section("test","#0875e1","网站测试")
        self.all_btn=tool(" 全部测试",self.run_all)
        self.plus=tool("",self.add_site,"添加网站")
        self.plus.setFixedWidth(36)
        line.addWidget(self.all_btn)
        line.addWidget(self.plus)
        self.grid=QGridLayout()
        self.grid.setSpacing(11)
        top.addLayout(self.grid)
        self.help=text("通过 Clash 测量 HTTPS 握手用时。点击卡片单独测试，右键可设为直连或移除。","note")
        self.help.setWordWrap(True)
        top.addWidget(self.help)
        ip,line=section("pin","#203c60","IP 信息")
        self.pin=line.itemAt(0).widget()
        ip.setSpacing(8)
        ip.setContentsMargins(17,6,17,6)
        def divider():
            rule=QFrame()
            rule.setObjectName("divider")
            rule.setFixedHeight(1)
            ip.addWidget(rule)
        divider()
        self.last=text("尚未查询","note")
        line.addWidget(self.last)
        self.reload=tool("",self.run_ip,"刷新代理与直连出口")
        self.reload.setFixedSize(34,34)
        self.reload.setObjectName("ipAction")
        line.addWidget(self.reload)
        area=QHBoxLayout()
        area.setSpacing(18)
        ip.addLayout(area)
        self.proxy=ExitColumn("代理","IPinfo")
        self.direct=ExitColumn("直连","IPIP、Clash 本地 ASN 与 GeoNames 城市索引")
        self.exits={"ip":self.proxy,"direct_ip":self.direct}
        area.addWidget(self.proxy,1)
        rule=QFrame()
        rule.setObjectName("divider")
        rule.setFixedWidth(1)
        area.addWidget(rule)
        area.addWidget(self.direct,1)
        divider()
        bar=QHBoxLayout()
        self.auto=RefreshSwitch()
        self.auto.setCursor(Qt.PointingHandCursor)
        self.auto.toggled.connect(self.schedule)
        self.clock=QTimer(self)
        self.clock.setInterval(300000)
        self.clock.timeout.connect(self.run_ip)
        self.next_query=0.
        bar.addWidget(self.auto)
        bar.addWidget(text("自动刷新: 300s","note"))
        bar.addStretch()
        bar.addWidget(text("代理 · IPinfo     直连 · IPIP + 本地数据","note"))
        ip.addLayout(bar)
        bottom,line=section("check","#129876","连接检查")
        self.tests=[]
        group=QGridLayout()
        group.setVerticalSpacing(9)
        group.setHorizontalSpacing(25)
        for i,title in enumerate(["Clash Verge 内核","虚拟网卡 TUN","运行模式","国内直连规则","应用识别"]):
            group.addWidget(text(title),i,0)
            result=text("等待读取…")
            result.setWordWrap(True)
            group.addWidget(result,i,1)
            self.tests.append(result)
        group.setColumnStretch(1,1)
        bottom.addLayout(group)
        col.addStretch()
        self.rebuild()
        self.restyle()
        self.set_port(0)

    def rebuild(self):
        for k in list(self.tiles):
            if k not in self.sites:
                w=self.tiles.pop(k)
                self.grid.removeWidget(w)
                w.hide()
                w.deleteLater()
        columns=min(6,max(1,len(self.sites)))
        for i,h in enumerate(self.sites):
            if h not in self.tiles:
                self.tiles[h]=Tile(h,self)
            self.grid.addWidget(self.tiles[h],i//columns,i%columns)
        for i in range(6):
            self.grid.setColumnStretch(i,int(i<columns))
        self.set_port(self.port)

    def save_sites(self,sites):
        try:
            write_json(self.path,sites)
        except OSError:
            QMessageBox.warning(self,"网络诊断","无法保存网站列表。")
            return
        self.sites=sites
        self.rebuild()

    def add_site(self):
        value,ok=QInputDialog.getText(self,"添加网站","输入域名或粘贴网址，仅保存域名并测试 443 端口。")
        if not ok:
            return
        try:
            h=normalize("DOMAIN-SUFFIX",value)
            if h in self.sites:
                raise Problem("此网站已在列表中。")
        except Problem as e:
            QMessageBox.information(self,"添加网站",str(e))
            return
        self.save_sites([*self.sites,h])

    def site_menu(self,h,pos):
        menu=QMenu(self)
        direct=menu.addAction("设置为直连")
        remove=menu.addAction("移除网站")
        remove.setEnabled(len(self.sites)>1 and h not in self.pending)
        restore=menu.addAction("恢复默认网站")
        restore.setEnabled(not self.pending)
        chosen=menu.exec(pos)
        if chosen==direct:
            self.host.editor("DOMAIN-SUFFIX",h)
        elif chosen==remove:
            self.save_sites([x for x in self.sites if x!=h])
        elif chosen==restore:
            self.save_sites(list(DEFAULT_SITES))

    def restyle(self):
        color="#93bfff" if is_dark() else "#2266bd"
        self.pin.setPixmap(symbol("pin","#178eff","#243651" if is_dark() else "#e2efff").pixmap(QSize(38,38),self.devicePixelRatioF()))
        self.reload.setIconSize(QSize(21,21))
        self.reload.setStyleSheet("QPushButton{border:none;background:transparent;padding:0;border-radius:7px;} QPushButton:hover{background:rgba(95,150,240,40);}")
        for column in self.exits.values():
            column.restyle(self.reload.styleSheet())
        for w,key in [(self.all_btn,"test"),(self.plus,"add"),(self.reload,"refresh")]:
            w.setIcon(symbol(key,("#eef4ff" if is_dark() else "#31415a") if w is self.reload else color))
        for w in self.tiles.values():
            w.restyle()

    def ip_pending(self):
        return any(key in self.pending for key in self.exits)

    def set_port(self,port):
        changed=port!=self.port
        self.port=port
        self.all_btn.setEnabled(bool(port and not any(k in self.pending for k in self.tiles)))
        for k,w in self.tiles.items():
            w.setEnabled(bool(port and k not in self.pending))
        self.reload.setEnabled(bool(port and not self.ip_pending()))
        self.auto.setEnabled(bool(port))
        if changed:
            for column in self.exits.values():
                column.display(error="待查询" if port else "未连接")
            self.next_query=0.
            self.arm_refresh()

    def run_all(self):
        for h in self.sites:
            self.run_site(h)

    def run_site(self,h):
        if self.port and h not in self.pending:
            self.tiles[h].display("测试中…")
            self.submit(h,measure,h,self.port)

    def schedule(self,checked):
        self.next_query=0.
        self.arm_refresh()

    def arm_refresh(self):
        self.clock.stop()
        if self.closed or not self.auto.isChecked() or not self.port or not self.isVisible():
            return
        remaining=self.next_query-time.monotonic()
        if self.ip_pending() or self.host.isMinimized():
            self.clock.start(300000)
        elif remaining>0:
            self.clock.start(max(1,round(remaining*1000)))
        else:
            self.run_ip()

    def showEvent(self,event):
        super().showEvent(event)
        self.arm_refresh()

    def run_ip(self):
        if self.isVisible() and not self.host.isMinimized() and self.port and not self.ip_pending():
            self.next_query=time.monotonic()+300
            if self.auto.isChecked():
                self.clock.start(300000)
            self.last.setText("查询中…")
            for key,fn in [("ip",lookup),("direct_ip",lookup_direct)]:
                self.exits[key].display(error="查询中…")
                self.ip_jobs[key]=self.port
                self.submit(key,fn,self.port,True)

    def hideEvent(self,e):
        if hasattr(self,"exits"):
            self.clock.stop()
            for column in self.exits.values():
                column.mask()
        super().hideEvent(e)

    def submit(self,key,fn,*args):
        if self.closed:
            return
        self.pending.add(key)
        self.set_port(self.port)
        def work():
            value,err=None,""
            try:
                value=fn(*args)
            except TimeoutError:
                err="超时"
            except ssl.SSLError:
                err="TLS 失败"
            except Problem as e:
                err=str(e)
            except Exception:
                err="连接失败"
            if not self.closed:
                self.completed.emit(key,value,err)
        self.pool.submit(work)

    def finish(self,key,value,err):
        self.pending.discard(key)
        if key in self.exits:
            if self.ip_jobs.pop(key,self.port)==self.port:
                self.exits[key].display(value,err)
            if not self.ip_pending():
                self.last.setText("")
                self.reload.setToolTip(time.strftime("刷新两个出口 · %H:%M:%S 更新"))
                if not self.next_query:
                    self.arm_refresh()
        elif key in self.tiles:
            self.tiles[key].display(value,err)
        self.set_port(self.port)

    def shutdown(self):
        self.closed=True
        self.clock.stop()
        self.pool.shutdown(wait=False,cancel_futures=True)

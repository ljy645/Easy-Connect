"""Read-only live UI smoke test. Never sends a change to Clash."""
import os
import tempfile
from app import *
from PySide6.QtTest import QTest
import unittest


class FrameTests(unittest.TestCase):
    def test_maximized_padding(self):
        from PySide6.QtCore import QRect
        # 125% scale, maximized border and taskbar excluded.
        work=QRect(0,0,2048,1104)
        self.assertEqual(frame_padding(QRect(-7,-7,2062,1118),work),(7,7,7,7))
        self.assertEqual(frame_padding(work,work),(0,0,0,0))
        self.assertEqual(frame_padding(QRect(200,80,1000,700),work),(0,0,0,0))
        # A second monitor to the left with its taskbar at the top.
        self.assertEqual(frame_padding(QRect(-1928,32,1936,1056),
                                       QRect(-1920,40,1920,1040)),(8,8,8,8))


def wait(qt,w):
    end=time.monotonic()+15
    while w.job and time.monotonic()<end:
        qt.processEvents()
        time.sleep(.015)
    qt.processEvents()
    assert not w.job


def click(w,key,choice):
    from applist import columns,KEYS
    from PySide6.QtCore import QPoint
    view=w.scroller
    index=view.model().index(w.shown.index(key),0)
    view.scrollTo(index)
    QApplication.processEvents()
    rect=view.visualRect(index)
    _,_,x,sw=columns(rect.width())
    tx=24 if choice=="star" else int(x+sw*(KEYS.index(choice)+.5))
    point=QPoint(tx,rect.center().y())
    assert view.locate(point)[1]==choice
    QTest.mouseClick(view.viewport(),Qt.LeftButton,Qt.NoModifier,point)


def smoke():
    app=QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(mark()))
    with tempfile.TemporaryDirectory() as tmp:
        import shutil
        if (STORE/"policy.json").exists():
            shutil.copyfile(STORE/"policy.json",Path(tmp)/"policy.json")
        w=Window(store=Path(tmp))
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        w.timer.stop()
        wait(app,w)
        assert w.snap, w.intro.text()
        assert w.apply_btn.isEnabled()==w.snap["st"]["tun"]["enable"]
        assert w.shown
        assert w.scroller.running==w.active
        from dataclasses import replace
        from applist import columns
        v=w.scroller
        saved=v.data_set.rows
        demo=[replace(saved[0],traffic=Traffic(down=100,up=2048))]
        v.set_rows(demo,True)
        QTest.qWait(265)
        strip=columns(v.viewport().width())[2]
        def capture():
            return v.viewport().grab(QRect(strip,19,v.viewport().width()-strip,36)).toImage()
        from PySide6.QtCore import QRect
        before=capture()
        v.set_rows([replace(demo[0],traffic=Traffic(down=2048,up=100))],False,active=True)
        QTest.qWait(90)
        assert not v.running and v.active and capture()==before
        assert len(v.moving_arrows)==2 and 0<v.rate_progress<1
        b=columns(v.viewport().width())[1]
        def speed_pixels():
            return v.viewport().grab(QRect(b+19,16,strip-b-24,41)).toImage()
        digits=speed_pixels()
        QTest.qWait(285)
        assert not v.moving_arrows and speed_pixels()==digits
        v.set_rows([replace(demo[0],traffic=Traffic())],True)
        assert not v.moving_arrows
        v.set_rows(saved,w.active)
        clip=w.sidebar_clip
        start=w.pages.width()
        w.chrome.toggle.click()
        QTest.qWait(96)
        assert 0<clip.width()<clip.extent and w.pages.width()>start
        assert w.sidebar.width()==clip.extent and w.sidebar.x()==clip.width()-clip.extent
        assert 0<w.chrome.toggle.progress<1
        w.chrome.toggle.click()
        QTest.qWait(280)
        assert clip.width()==clip.extent and w.pages.width()==start
        w.toggle_sidebar()
        QTest.qWait(280)
        assert not w.sidebar.isVisible() and w.pages.width()==start+clip.extent
        w.toggle_sidebar()
        QTest.qWait(280)
        assert w.sidebar.isVisible() and w.sidebar.x()==0
        w.poll()
        wait(app,w)
        if os.getenv("EC_PREVIEW"):
            w.grab().save("preview.png")
        w.show_page(1)
        assert w.monitor.rowCount()==len(w.snap["connections"])
        from unittest.mock import patch
        d=w.diagnostics
        assert d.auto.isChecked() and not d.clock.isActive()
        with patch.object(d,"submit") as submit:
            w.show_page(2)
            assert submit.call_count==2 and d.clock.isActive() and d.clock.interval()==300000
            d.auto.click()
            assert not d.clock.isActive()
            d.auto.click()
            assert d.clock.isActive() and submit.call_count==4
        assert w.test_btn.isEnabled()
        assert "www.baidu.com" not in w.diagnostics.tiles
        assert w.diagnostics.grid.columnStretch(5)==0
        from diagnostics import ip_fields,direct_fields
        d=w.diagnostics
        d.finish("ip",ip_fields(dict(ip="192.0.2.1",country="FR",loc="50.99,2.13",org="AS16276 OVH SAS")),"")
        d.finish("direct_ip",direct_fields(dict(ip="192.0.2.2",location=["中国","浙江","杭州","","中国电信"])),"")
        assert d.proxy.country.text()=="FR" and d.proxy.info["coords"].text()=="2.13, 50.99"
        assert d.direct.country.text()=="CN" and d.direct.info["isp"].text()=="中国电信"
        assert not d.proxy.flag.pixmap().isNull() and d.proxy.address_label.text()!=d.proxy.address
        d.proxy.eye.click()
        assert d.proxy.address_label.text()==d.proxy.address
        assert d.direct.address_label.text()!=d.direct.address
        d.direct.eye.click()
        assert d.direct.address_label.text()==d.direct.address
        w.show_page(3)
        assert not d.clock.isActive()
        assert all(c.address_label.text()!=c.address for c in d.exits.values())
        d.finish("direct_ip",None,"超时")
        assert not d.direct.address and d.proxy.address=="192.0.2.1"
        w.show_page(0)
        QTest.qWait(220)
        assert w.tab_selection.geometry()==w.tabs["main"].geometry()
        w.tabs["set"].click()
        QTest.qWait(60)
        assert w.tabs["main"].x()<w.tab_selection.x()<w.tabs["set"].x()
        w.tabs["all"].click()
        QTest.qWait(230)
        assert w.tab_selection.geometry()==w.tabs["all"].geometry()
        assert len(w.shown)>=len(w.catalog)
        w.find.setText("explorer.exe")
        assert "explorer.exe" in w.shown
        w.tabs["set"].click()
        assert len(w.shown)==sum(r[0]=="PROCESS-NAME" for r in w.rows)
        w.tabs["all"].click()
        w.find.setText("explorer.exe")
        key="explorer.exe"
        before=key in w.favorites
        click(w,key,"star")
        assert (key in w.favorites)!=before
        assert w.scroller.star_key==key
        w.tabs["main"].click()
        assert (key in w.shown)!=before
        w.tabs["all"].click()
        click(w,key,"star")
        assert (key in read_json(w.favorite_file,{}))==before
        w.scroller.verticalScrollBar().setValue(0)
        w.scroller.glide.scroll(145)
        QTest.qWait(75)
        assert 0<w.scroller.verticalScrollBar().value()<145
        QTest.qWait(200)
        assert w.scroller.verticalScrollBar().value()==145
        w.tabs["main"].click()
        w.snap["st"]["tun"]["enable"]=False
        w.render_policy()
        assert not w.apply_btn.isEnabled()
        w.poll()
        wait(app,w)
        w.status.setText("点星标管理常用应用。出口和速率包含已继承策略的子进程。")
        w.show_page(4)
        app.processEvents()
        if os.getenv("EC_PREVIEW"):
            w.grab().save("settings.png")
        w.settings_buttons["theme"]["light"].click()
        app.processEvents()
        assert not app.property("ecDark")
        if os.getenv("EC_PREVIEW"):
            w.grab().save("settings-light.png")
        w.show_page(0)
        app.processEvents()
        if os.getenv("EC_PREVIEW"):
            w.grab().save("light.png")
        w.show_page(4)
        w.settings_buttons["theme"]["dark"].click()
        assert app.property("ecDark")
        import win32gui,win32con
        style=win32gui.GetWindowLong(int(w.winId()),win32con.GWL_STYLE)
        assert style & win32con.WS_CAPTION == win32con.WS_CAPTION
        w.chrome.minimize.click()
        app.processEvents()
        assert w.isMinimized() and w.isVisible()
        w.reveal()
        wait(app,w)
        assert not w.isMinimized() and not w.isMaximized()
        w.settings_buttons["refresh"]["5"].click()
        assert w.timer.interval()==5000
        active=w.settings_buttons["refresh"]["5"]
        QTest.qWait(230)
        assert active.parent().selection.geometry()==active.geometry()
        w.toggle_sidebar()
        w.settings_buttons["motion"]["no"].click()
        assert not app.property("ecMotion")
        assert clip.width()==0 and not w.sidebar.isVisible()
        w.chrome.toggle.click()
        assert clip.width()==clip.extent and w.sidebar.isVisible()
        w.show_page(0)
        w.tabs["set"].click()
        assert w.tab_selection.geometry()==w.tabs["set"].geometry()
        w.show_page(4)
        w.chrome.maximize.click()
        app.processEvents()
        assert w.isMaximized()
        w.chrome.minimize.click()
        app.processEvents()
        assert w.isMinimized()
        w.reveal()
        wait(app,w)
        assert w.isMaximized() and not w.isMinimized()
        w.chrome.maximize.click()
        app.processEvents()
        assert not w.isMaximized()
        w.chrome.cross.click()
        app.processEvents()
        assert not w.isVisible() and w.tray.isVisible()
        w.reveal()
        wait(app,w)
        assert w.isVisible()
        w.settings_buttons["close"]["quit"].click()
        assert read_json(w.pref_path,{})["close"]=="quit"
        w.chrome.cross.click()
        app.processEvents()
        assert not w.tray.isVisible()
        fresh=Path(tmp)/"new-user"
        w=Window(Controller(fresh,fresh),fresh)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        w.timer.stop()
        wait(app,w)
        assert "Clash Verge" in w.intro.text() and not w.apply_btn.isEnabled()
        assert "订阅" in w.empty.text() and w.empty.isVisible()
        assert w.prefs["theme"]=="system" and w.prefs["close"]=="tray"
        w.quit_app()
        print("UI OK")


if __name__=="__main__":
    smoke()

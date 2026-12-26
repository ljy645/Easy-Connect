from unittest import TestCase
from diagnostics import ip_fields,measure,format_egress,direct_fields,lookup_direct
from unittest.mock import patch
from engine import Problem


class Parsing(TestCase):
    def test_local_direct_details(self):
        data=dict(ip="192.0.2.2",location=["中国","浙江","杭州","","示例运营商"])
        with patch("diagnostics.maxminddb.open_database") as db:
            db.return_value.__enter__.return_value.get.return_value={
                "autonomous_system_number":64500,"autonomous_system_organization":"Example"}
            result=direct_fields(data,True)
            self.assertEqual(result["asn"],"AS64500")
            self.assertEqual(result["org"],"Example")
            self.assertEqual(result["zone"],"Asia/Shanghai")
            self.assertTrue(result["coords"])
            db.return_value.__enter__.return_value.get.assert_called_once_with(data["ip"])
        with patch("diagnostics.maxminddb.open_database",side_effect=FileNotFoundError):
            data["location"][2]="未收录的城市"
            partial=direct_fields(data,True)
            self.assertNotIn("coords",partial)
            self.assertNotIn("asn",partial)
            self.assertEqual(partial["isp"],"示例运营商")

    def test_direct_refuses_wrong_route(self):
        with patch("diagnostics.tunnel") as tunnel, patch("diagnostics.check_path",side_effect=Problem("wrong route")):
            with self.assertRaises(Problem):
                lookup_direct(7897,True)
            tunnel.return_value.request.assert_not_called()
            tunnel.return_value.close.assert_called_once()

    def test_ip_card(self):
        data=ip_fields(dict(ip="192.0.2.1",country="fr",city="Gravelines",region="Hauts-de-France",
                            loc="50.987,2.13",org="AS16276 OVH SAS"))
        self.assertEqual(data["location"],"Gravelines, Hauts-de-France")
        self.assertEqual(data["coords"],"2.13, 50.99")
        self.assertEqual(data["isp"],"OVH SAS")
        self.assertEqual(data["code"],"FR")
        self.assertEqual(format_egress("法国",data["ip"]),"法国 192.0.2.1")
        self.assertEqual(ip_fields(dict(ip="192.0.2.1",loc="999,2"))["coords"],"")
    def test_mask_format(self):
        obj=ip_fields(dict(ip="2001:db8::1",org="AS64500 Example Provider",country="ZZ",city="Test",region="Test"))
        self.assertEqual(obj["asn"],"AS64500")
        self.assertEqual(obj["org"],"Example Provider")
        self.assertEqual(obj["location"],"Test")
        with self.assertRaises(ValueError):
            ip_fields({"ip":"invalid"})

    def test_port(self):
        with self.assertRaises(Problem):
            measure("example.com",0)


def verify():
    from app import QApplication,Window,Qt,mark,QIcon,STYLE
    from test_ui import wait
    from PySide6.QtTest import QTest
    from PySide6.QtCore import QAbstractAnimation
    from unittest.mock import patch
    from pathlib import Path
    import tempfile,time
    app=QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(mark()))
    with tempfile.TemporaryDirectory() as tmp:
        win=Window(store=Path(tmp))
        win.setAttribute(Qt.WA_DontShowOnScreen)
        win.show()
        win.timer.stop()
        wait(app,win)
        assert win.snap
        win.nav[2].click()
        QTest.qWait(70)
        assert win.nav_selection.motion.state()==QAbstractAnimation.Running
        QTest.qWait(200)
        assert win.nav_selection.geometry()==win.nav[2].geometry()
        d=win.diagnostics
        def finish():
            deadline=time.monotonic()+22
            while d.pending and time.monotonic()<deadline:
                app.processEvents()
                time.sleep(.015)
            assert not d.pending
            app.processEvents()
        d.all_btn.click()
        d.reload.click()
        finish()
        print("TLS",[(h,w.result.text()) for h,w in d.tiles.items()],"IP available",bool(d.proxy.address),"glass enabled",win.glass_active)
        assert d.direct.address and d.proxy.address and d.proxy.address not in d.proxy.address_label.text()
        assert all(w.height()>=125 and w.isVisible() for w in d.tiles.values())
        d.proxy.eye.click()
        assert d.proxy.address_label.text()==d.proxy.address
        win.show_page(1)
        assert d.proxy.address_label.text()!=d.proxy.address
        win.show_page(2)
        d.finish("ip",ip_fields(dict(ip="192.0.2.1",org="AS64500 Example Network",city="Tokyo",country="JP",timezone="Asia/Tokyo")),"")
        d.finish("direct_ip",dict(ip="192.0.2.2",code="CN",isp="示例运营商",location="示例城市"),"")
        d.last.setText("示例数据")
        win.choose_pref("glass","off")
        win.choose_pref("theme","dark")
        QTest.qWait(300)
        win.grab().save("diagnostics.png")
        win.choose_pref("theme","light")
        QTest.qWait(300)
        win.grab().save("build/diagnostics-light.png")
        current=list(d.sites)
        with patch("diagnostics.QInputDialog.getText",return_value=("https://example.com/a?q=1",True)):
            d.plus.click()
        assert "example.com" in d.tiles
        d.save_sites(current)
        assert "example.com" not in d.tiles
        with patch("diagnostics.lookup",return_value=ip_fields({"ip":"192.0.2.2"})) as call:
            assert d.auto.isChecked()
            d.auto.click()
            assert not d.clock.isActive()
            d.auto.click()
            finish()
            assert d.clock.isActive() and call.call_count==1
            win.show_page(4)
            d.run_ip()
            assert call.call_count==1
        win.choose_pref("glass","blur")
        win.choose_pref("motion","no")
        win.show_page(0)
        assert win.nav_selection.motion.state()==QAbstractAnimation.Stopped
        win.quit_app()
    print("diagnostics and appearance OK")


if __name__=="__main__":
    verify()

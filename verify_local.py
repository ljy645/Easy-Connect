"""Optional check using installed rules and two local loopback services. No user proxy servers."""
import hashlib
import shutil
import socket
import os
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import yaml
from engine import Controller, HOME, get_profile, Problem, groups_for, signature, check_base


def ui_roundtrip(c, root):
    from app import QApplication, Window, QMessageBox, STYLE, Qt, QIcon, mark
    from test_ui import wait,click
    from engine import read_json, Problem, LOOPBACK
    class TestAdapter:
        # Only simulate the TUN indicator. Never open an actual device during tests.
        def snapshot(self):
            data=c.snapshot()
            data["st"]["tun"]["enable"]=True
            return data
        def change(self,*a,**kw):
            if getattr(self,"fail",False):
                raise Problem("simulated failure")
            kw["require_tun"]=False
            return c.change(*a,**kw)
    qt=QApplication([])
    qt.setStyle("Fusion")
    qt.setStyleSheet(STYLE)
    qt.setWindowIcon(QIcon(mark()))
    win=Window(TestAdapter(),root)
    win.setAttribute(Qt.WA_DontShowOnScreen)
    win.show()
    win.timer.stop()
    wait(qt,win)
    assert win.snap["st"]["mode"]=="global" and not win.active
    errors=[]
    QMessageBox.warning=lambda *args: errors.append(args[-1])
    win.apply_btn.click()
    wait(qt,win)
    assert not errors, errors
    assert win.active and win.snap["st"]["mode"]=="rule"
    win.find.setText("python.exe")
    name="python.exe"
    assert name in win.shown
    win.controller.fail=True
    click(win,name,"REJECT")
    wait(qt,win)
    assert errors==["simulated failure"]
    errors.clear()
    assert win.scroller.data_set.rows[win.shown.index(name)].action=="AUTO"
    assert not read_json(root/"policy.json",{})["rows"]
    win.controller.fail=False
    click(win,name,"PROXY")
    wait(qt,win)
    assert not errors,errors
    assert read_json(root/"policy.json",{})["rows"][0][2]=="PROXY"
    assert c.snapshot()["live"][len(LOOPBACK)]["proxy"]==win.default_group()
    for action in ["DIRECT","REJECT","PROXY","AUTO"]:
        click(win,name,action)
        wait(qt,win)
        assert not errors, errors
        assert win.active and win.scroller.data_set.rows[win.shown.index(name)].action==action
        draft=read_json(root/"policy.json",{})
        if action=="AUTO":
            assert not draft["rows"]
        else:
            assert draft["rows"][0][2]==action
            offset=len(LOOPBACK) if action=="PROXY" else 0
            assert c.snapshot()["live"][offset]["payload"].lower()==name
        if action=="DIRECT":
            from unittest.mock import patch
            from routing import Task
            assert c.root==root and c.root!=HOME
            win.allow_sync=True
            tree={1:Task("python.exe",sys.executable,0,10),
                  2:Task("TestChild.exe",r"C:\test\TestChild.exe",1,11)}
            with patch("app.processes", return_value=tree):
                win.poll()
                wait(qt,win)
                assert len(win.children)==1, errors
                assert c.snapshot()["live"][1]["type"]=="ProcessPath"
                assert len(read_json(root/"policy.json",{})["rows"])==1
                tree.pop(2)
                win.poll()
                wait(qt,win)
                assert not win.children
                assert c.snapshot()["live"][1]["type"]=="ProcessPath"
            win.allow_sync=False
    win.find.clear()
    if os.getenv("EC_DEMO"):
        # Example only. All changes target the isolated loopback core.
        demo={"chatgpt.exe":"PROXY","codex.exe":"PROXY","lceda-pro.exe":"DIRECT",
              "weixin.exe":"DIRECT","哔哩哔哩.exe":"DIRECT"}
        for key,action in demo.items():
            if key in win.shown:
                click(win,key,action)
                wait(qt,win)
        assert not errors,errors
        win.status.setText("示例分配 · 本次演示使用独立测试内核。")
        qt.processEvents()
        win.grab().save("demo.png")
        win.rows.clear()
    win.rows.append(["DOMAIN-SUFFIX","example.com","DIRECT"])
    win.save()
    wait(qt,win)
    assert c.snapshot()["live"][0]["payload"]=="example.com"
    win.apply_btn.click()
    wait(qt,win)
    assert not errors, errors
    assert not win.active and win.snap["st"]["mode"]=="global"
    win.apply_btn.click()
    wait(qt,win)
    assert win.active and c.snapshot()["live"][0]["payload"]=="example.com"
    win.apply_btn.click()
    wait(qt,win)
    assert not win.active
    win.quit_app()
    print("UI start, per-process instant changes, advanced, stop and resume OK")



class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"easy-connect-test")

    def log_message(self, *args):
        pass


def check():
    _, original, _ = get_profile(HOME)
    snap = Controller().snapshot()
    snap["live"]=snap["live"][len(snap["session"].get("rules",[])):]
    check_base(original, snap["live"], snap["st"])
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        root = Path(tmp)
        port = server.server_port
        threading.Thread(target=server.serve_forever,daemon=True).start()
        with socket.socket() as test:
            test.bind(("127.0.0.1",0))
            mixed = test.getsockname()[1]
        cfg = {"mode":"global","mixed-port":mixed,"tun":{"enable":False},"allow-lan":False,
               "external-controller-pipe":r"\\.\pipe\verge-mihomo-test-"+uuid.uuid4().hex,
               "proxies":[{"name":"dummy","type":"socks5","server":"127.0.0.1","port":1}],
               "proxy-groups":[{"name":n,"type":"select","proxies":["dummy"]} for n in groups_for(original)],
               "rules":original["rules"],"rule-providers":{}}
        for key, info in original["rule-providers"].items():
            cache = hashlib.md5(info['url'].encode()).hexdigest()
            shutil.copyfile(HOME/"rules"/cache, root/cache)
            cfg["rule-providers"][key]={"type":"file","path":cache,"format":info["format"],"behavior":info["behavior"]}
        path = root/"clash-verge.yaml"
        path.write_text(yaml.safe_dump(cfg,allow_unicode=True,sort_keys=False),encoding="utf-8")
        exe = Path(os.environ["ProgramFiles"])/"Clash Verge"/"verge-mihomo.exe"
        p = subprocess.Popen([exe,"-d",root,"-f",path],creationflags=subprocess.CREATE_NO_WINDOW,
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            def contact():
                with socket.create_connection(("127.0.0.1",mixed),timeout=3) as sock:
                    sock.sendall(f"GET http://127.0.0.1:{port}/ HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n".encode())
                    try:
                        return b"200 OK" in sock.recv(2048)
                    except (ConnectionResetError,TimeoutError):
                        return False
            c = Controller(root,root)
            for _ in range(25):
                if p.poll() is not None:
                    raise RuntimeError("Copy failed")
                try:
                    first=c.snapshot()
                    break
                except Problem:
                    time.sleep(.1)
            assert signature(first["live"])==signature(snap["live"])
            for _ in range(30):
                if set(first["cn"])==set(snap["cn"]):
                    break
                time.sleep(.1)
                first=c.snapshot()
            assert set(first["cn"])==set(snap["cn"])
            h=first["profile"]
            group=groups_for(cfg)[0]
            try:
                c.change([],group,h,require_tun=True)
            except Problem:
                assert c.snapshot()["st"]["mode"]=="global"
            else:
                raise AssertionError("TUN gate failed")
            c.change([],group,h)
            app=Path(sys.executable).name
            rows=[["PROCESS-NAME",app,"DIRECT"],["IP-CIDR","127.0.0.1/32","REJECT"]]
            c.change(rows,group,h)
            assert contact(), "direct process failed"
            c.change([["PROCESS-PATH",sys.executable,"DIRECT"],rows[1]],group,h)
            assert contact(), "path failed"
            assert c.snapshot()["live"][0]["extra"]["hitCount"]>0
            c.change(rows[::-1],group,h)
            assert not contact(), "IP deny failed"
            c.change([["PROCESS-NAME",app,"PROXY"],["IP-CIDR","127.0.0.1/32","REJECT"]],group,h)
            assert contact(), "loopback must stay direct even when process is proxied"
            c.change([],group,h,True)
            state=c.snapshot()
            assert state["st"]["mode"]=="global" and signature(state["live"])==signature(first["live"])
            assert Controller().snapshot()["profile"]==snap["profile"]
            print("Isolated core OK:",len(first["live"]),"rules, cached providers, direct, deny, proxy, order, restore")
            ui_roundtrip(c,root)
        finally:
            p.terminate()
            p.wait(timeout=5)
            server.shutdown()


if __name__=="__main__":
    check()

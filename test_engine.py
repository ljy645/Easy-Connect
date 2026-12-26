import tempfile
import subprocess
import unittest
import uuid
from engine import (Controller, get_profile, Problem, normalize, compile_rules, inject,
                    Path, yaml, time, os, signature)


class Rules(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize("DOMAIN-SUFFIX", "https://Example.COM/a?q=1"), "example.com")
        self.assertEqual(normalize("IP-CIDR", "10.0.0.1"), "10.0.0.1/32")
        self.assertEqual(normalize("PROCESS-NAME", r"C:\test app\app.exe"), "app.exe")
        for kind, bad in [("DOMAIN-SUFFIX","http://user:pass@x.org"), ("PROCESS-NAME","bad,DIRECT.exe"),
                          ("IP-CIDR","10.0.1.13/16"), ("DOMAIN-SUFFIX","bad,\nMATCH,x")]:
            with self.assertRaises(Problem):
                normalize(kind, bad)

    def test_yaml(self):
        before = 'mode: global\nrules:\n  - MATCH,DIRECT\n'
        after = inject(before, ['PROCESS-NAME,hi #1.exe,DIRECT'], 'rule', 'always')
        self.assertEqual(yaml.safe_load(after)['rules'], ['PROCESS-NAME,hi #1.exe,DIRECT','MATCH,DIRECT'])

    def test_mihomo(self):
        exe = Path(os.environ["ProgramFiles"]) / "Clash Verge" / "verge-mihomo.exe"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pipe = r"\\.\pipe\verge-mihomo-test-" + uuid.uuid4().hex
            path = root / 'clash-verge.yaml'
            sample = f"""mode: global
external-controller-pipe: {pipe}
mixed-port: 0
tun:
  enable: false
proxies:
- name: testproxy
  type: socks5
  server: 127.0.0.1
  port: 1
proxy-groups:
- name: testgroup
  type: select
  proxies: [testproxy]
rules:
- AND,((DST-PORT,443),(NETWORK,UDP)),REJECT
- MATCH,DIRECT
"""
            path.write_text(sample)
            p = subprocess.Popen([exe, "-d", root, "-f", path], creationflags=subprocess.CREATE_NO_WINDOW,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                c = Controller(root, root)
                for _ in range(30):
                    if p.poll() is not None:
                        self.fail("Test core failed to start")
                    try:
                        s = c.snapshot()
                        break
                    except Problem:
                        time.sleep(.1)
                else:
                    self.fail("No test pipe")
                self.assertEqual(s["st"]["mode"], "global")
                base = signature(s["live"])
                profile = s["profile"]
                rows = [["PROCESS-NAME","Test.exe","PROXY"],["DOMAIN-SUFFIX","example.com","DIRECT"],
                        ["IP-CIDR","1.1.1.1/32","REJECT"],["IP-CIDR","::1/128","DIRECT"]]
                c.change([], "testgroup", profile)
                self.assertEqual(c.snapshot()["st"]["mode"], "rule")
                c.change(rows, "testgroup", profile)
                mid = c.snapshot()
                self.assertEqual(mid["session"]["rules"], compile_rules(rows, "testgroup"))
                self.assertEqual(len(mid["live"]),len(s["live"])+len(mid["session"]["rules"]))
                self.assertEqual(mid["live"][0]["payload"],"127.0.0.0/8")
                self.assertEqual(mid["live"][0]["proxy"],"DIRECT")
                api=get_profile(root)[2]
                api.call("proxies/GLOBAL","PUT",{"name":"testproxy"})
                self.assertEqual(api.call("proxies/GLOBAL")["now"],api.call("proxies/testgroup")["now"])
                with self.assertRaises(Problem):
                    c.change(rows,"missing",profile)
                c.change(rows[1:], "testgroup", profile)
                c.change([], "", profile, True)
                after = c.snapshot()
                self.assertEqual(after["st"]["mode"],"global")
                self.assertEqual(signature(after["live"]),base)
                self.assertEqual(path.read_text(),sample)
                self.assertFalse(after["session"])
                with self.assertRaises(Problem):
                    c.change(rows,"testgroup","changed")
            finally:
                p.terminate()
                p.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()

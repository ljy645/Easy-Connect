"""Clash Verge Rev adapter. Only talks to the local, verified Mihomo pipe."""
import ctypes
import hashlib
import http.client
import io
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import ssl
import time
from urllib.parse import urlsplit
import msvcrt

import psutil
import pywintypes
import win32file
import win32pipe
import yaml

HOME = Path(os.environ["APPDATA"]) / "io.github.clash-verge-rev.clash-verge-rev"
STORE = Path(os.environ["LOCALAPPDATA"]) / "EasyConnect"
ACTIONS = {"DIRECT": "本地直连", "PROXY": "走代理", "REJECT": "阻止连接"}
TYPES = {"PROCESS-NAME": "应用程序", "DOMAIN-SUFFIX": "网站域名", "IP-CIDR": "IP / 网段"}
MODES = {"rule": "规则", "global": "全局", "direct": "直连"}
LOOPBACK = (
    "IP-CIDR,127.0.0.0/8,DIRECT,no-resolve",
    "IP-CIDR6,::1/128,DIRECT,no-resolve",
    "DOMAIN-SUFFIX,localhost,DIRECT",
)


class Problem(Exception):
    pass


def read_json(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        raise Problem("本地记录无法读取，请检查 " + str(path)) from None


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def normalize(kind, text):
    s = text.strip()
    if not s or len(s) > 2048 or any(ord(c) < 32 for c in s):
        raise Problem("请填写有效的目标。")
    if kind == "PROCESS-NAME":
        name = Path(s.strip('"')).name
        if not re.fullmatch(r'[^<>:"/\\|?*,]{1,250}\.exe', name, re.I):
            raise Problem("请输入应用的进程名，例如 Weixin.exe。")
        return name
    if kind == "PROCESS-PATH":
        if not Path(s).is_absolute() or "," in s or not s.lower().endswith(".exe"):
            raise Problem("子进程路径无法用于分流。")
        return s
    if kind == "IP-CIDR":
        try:
            return str(ipaddress.ip_network(s, strict=True))
        except ValueError:
            raise Problem("请输入单个 IP 或有效网段，例如 192.168.1.0/24。") from None
    if kind != "DOMAIN-SUFFIX":
        raise Problem("不支持此规则类型。")
    try:
        u = urlsplit(s if "://" in s else "//" + s)
        if u.scheme not in ("", "http", "https") or u.username is not None or not u.hostname:
            raise ValueError
        host = u.hostname.removeprefix("*.").rstrip(".").encode("idna").decode().lower()
        if (len(host) > 253 or "." not in host or host.split(".")[-1].isdigit()
                or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", l)
                           for l in host.split("."))):
            raise ValueError
        return host
    except ValueError:
        raise Problem("请输入域名，例如 example.com。IP 地址请选「IP / 网段」。") from None


def action_title(action):
    return ACTIONS.get(action, action)


def compile_rules(rows, group):
    output = list(LOOPBACK) if any(k in ("PROCESS-NAME", "PROCESS-PATH") and a == "PROXY" for k, _, a in rows) else []
    for kind, value, action in rows:
        value = normalize(kind, value)
        if action not in ACTIONS:
            raise Problem("未知策略。")
        if action == "PROXY":
            if not group or any(c in group for c in ",\r\n"):
                raise Problem("没有可用的代理策略组，请检查订阅。")
            action = group
        if kind == "IP-CIDR" and ":" in value:
            kind = "IP-CIDR6"
        output.append(f"{kind},{value},{action}")
    return output


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def signature(rules):
    return digest([(x["type"], x["payload"], x["proxy"], bool((x.get("extra") or {}).get("disabled")))
                   for x in rules])


def prefix_ok(rows, live):
    if len(live) < len(rows):
        return False
    for s, x in zip(rows, live):
        k, v, a = s.split(",")[:3]
        rt = x["type"].replace("-", "").lower()
        if rt != k.replace("-", "").lower() and not (k == "IP-CIDR6" and rt == "ipcidr"):
            return False
        if x["payload"].lower() != v.lower() or x["proxy"] != a:
            return False
    return True


class ResponseStream:
    def __init__(self, stream):
        self.stream = stream

    def makefile(self, *args):
        return io.BufferedReader(self.stream)


class Pipe:
    def __init__(self, name):
        self.name = name
        self.pid = None

    def connect(self):
        for _ in range(4):
            try:
                win32pipe.WaitNamedPipe(self.name, 600)
                # SECURITY_SQOS_PRESENT | SECURITY_ANONYMOUS
                h = win32file.CreateFile(self.name, 0xc0000000, 0, None, 3, 0x100000, None)
                break
            except (OSError, pywintypes.error):
                time.sleep(0.06)
        else:
            raise Problem("未连接到内核，请先在 Clash Verge 启动服务。")
        pid = ctypes.c_ulong()
        ok = ctypes.windll.kernel32.GetNamedPipeServerProcessId(ctypes.c_void_p(int(h)), ctypes.byref(pid))
        if not ok or psutil.Process(pid.value).name().lower() not in ("verge-mihomo.exe", "verge-mihomo-alpha.exe"):
            raise Problem("无法验证 Clash Verge 内核进程。")
        if self.pid and self.pid != pid.value:
            raise Problem("内核已重启，请刷新后重试。")
        self.pid = pid.value
        fd = msvcrt.open_osfhandle(h.Detach(), os.O_RDWR | os.O_BINARY)
        return os.fdopen(fd, "r+b", buffering=0)

    def call(self, endpoint, method="GET", data=None):
        body = b"" if data is None else json.dumps(data, ensure_ascii=False).encode()
        header = (f"{method} /{endpoint} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n"
                  f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n")
        with self.connect() as f:
            buf = memoryview(header.encode() + body)
            while buf:
                n = f.write(buf)
                if not n:
                    raise Problem("内核连接中断。")
                buf = buf[n:]
            with http.client.HTTPResponse(ResponseStream(f)) as res:
                res.begin()
                if not 200 <= res.status < 300:
                    raise Problem(f"内核拒绝操作（HTTP {res.status}），请检查规则或内核版本。")
                raw = res.read()
                return json.loads(raw) if raw else {}


def get_profile(root):
    path = root / "clash-verge.yaml"
    if not path.is_file():
        raise Problem("未发现 Clash Verge Rev，请打开客户端并启用订阅。")
    raw = path.read_text("utf-8-sig")
    try:
        cfg = yaml.load(raw, Loader=yaml.CSafeLoader)
    except yaml.YAMLError:
        raise Problem("Clash 配置正在变更，请稍后刷新。") from None
    name = cfg.get("external-controller-pipe", "")
    if not name.startswith(r"\\.\pipe\verge-mihomo-"):
        raise Problem("当前版本未提供支持的本地控制管道。")
    return raw, cfg, Pipe(name.replace("sidecar-release-", "production-"))


def inject(raw, rules, mode, find):
    # Preserve the original YAML including anchors, quoted strings and provider definitions.
    for key, value in (("mode", mode), ("find-process-mode", find)):
        if re.search(rf"^{key}:", raw, re.M):
            raw = re.sub(rf"^{key}:.*$", f"{key}: {value}", raw, count=1, flags=re.M)
        else:
            raw = f"{key}: {value}\n" + raw
    if rules:
        m = re.search(r"^rules:[ \t]*\n( *)- ", raw, re.M)
        if not m:
            raise Problem("当前订阅的规则格式不受支持，未改动配置。")
        pos = m.start(1)
        raw = raw[:pos] + "".join(m[1] + "- " + json.dumps(s, ensure_ascii=False) + "\n"
                                  for s in rules) + raw[pos:]
    return raw


def groups_for(cfg):
    names = [g["name"] for g in cfg.get("proxy-groups") or [] if "," not in g["name"]]
    for s in reversed(cfg.get("rules") or []):
        if s.startswith("MATCH,") and s[6:] in names:
            names.remove(s[6:])
            names.insert(0, s[6:])
            break
    return names


def check_base(cfg, live, settings):
    rules = cfg.get("rules") or []
    if len(rules) != len(live) or any((r.get("extra") or {}).get("disabled") for r in live):
        raise Problem("运行规则与订阅不一致，请在 Clash Verge 重新加载订阅后重试。")
    for rule, r in zip(rules, live):
        if ("," + r["proxy"] not in rule or (r["payload"] and r["type"] not in ("AND", "OR", "NOT") and r["payload"].lower() not in rule.lower())):
            raise Problem("发现其他工具修改的规则，为避免覆盖，请先在 Clash Verge 重载配置。")
    if (cfg.get("tun", {}).get("enable", False) != settings.get("tun", {}).get("enable", False)
            or cfg.get("mixed-port", 0) != settings.get("mixed-port", 0)):
        raise Problem("内核与配置中的 TUN 或端口不一致，请先在 Clash Verge 重载配置。")


class Controller:
    def __init__(self, root=HOME, store=STORE):
        self.root = root
        self.state = store / "session.json"

    def snapshot(self):
        raw, cfg, api = get_profile(self.root)
        st = api.call("configs")
        live = api.call("rules")["rules"]
        saved = read_json(self.state, {})
        active = (saved.get("profile") == digest(raw) and saved.get("pid") == api.pid
                  and saved.get("after") == signature(live))
        providers = api.call("providers/rules").get("providers", {})
        cn = [x["payload"] for x in live if x["proxy"] == "DIRECT" and
              x["payload"].lower() in ("cn", "cn_domain", "cn_ip", "geosite-cn", "geoip-cn")
              and not (x.get("extra") or {}).get("disabled")
              and (x["type"] != "RuleSet" or providers.get(x["payload"], {}).get("ruleCount", 0))]
        proxies=api.call("proxies")["proxies"]
        direct_names={k for k,v in proxies.items() if v.get("type")=="Direct"}
        groups=groups_for(cfg)
        active_node=""
        if groups:
            name=groups[0]
            seen=set()
            while name and name not in seen:
                seen.add(name)
                nxt=(proxies.get(name) or {}).get("now")
                if not nxt:
                    active_node=name
                    break
                name=nxt
        return {"st": st, "live": live, "session": saved if active else {}, "cn": cn,
                "direct_names": direct_names, "active_node": active_node,
                "groups": groups, "profile": digest(raw),
                "connections": api.call("connections").get("connections") or []}

    def change(self, rows, group, expected, restore=False, expected_mode=None, require_tun=False,
               require_session=None):
        raw, cfg, api = get_profile(self.root)
        if digest(raw) != expected:
            raise Problem("订阅刚刚发生变化，请刷新后重试。")
        st = api.call("configs")
        if require_tun and not st.get("tun", {}).get("enable"):
            raise Problem("请先在 Clash Verge 开启虚拟网卡 TUN。")
        if expected_mode is not None and st["mode"] != expected_mode:
            raise Problem("当前模式已发生变化，请刷新后重试。")
        live = api.call("rules")["rules"]
        old = read_json(self.state, {})
        if old.get("profile") != expected or old.get("pid") != api.pid or old.get("after") != signature(live):
            old = {}
        if require_session is not None and (not old or old.get("after")!=require_session):
            raise Problem("运行规则已变化，本次继承更新已取消。")
        if restore and not old:
            raise Problem("会话已变化，未覆盖当前配置。")
        if not old:
            check_base(cfg, live, st)
        rules = [] if restore else compile_rules(rows, group)
        if rules and any(a == "PROXY" for _, _, a in rows):
            proxies = api.call("proxies")["proxies"]
            name = group
            seen = set()
            while name and name not in seen:
                seen.add(name)
                node = proxies.get(name, {})
                if not node:
                    raise Problem("找不到所选代理，请先在 Clash Verge 检查节点。")
                if name in ("DIRECT", "REJECT") or node.get("type") in ("Direct", "Reject"):
                    raise Problem("所选策略组当前是直连或拒绝，请先在 Clash Verge 选择代理节点。")
                name = node.get("now")
            if name:
                raise Problem("代理组选择存在循环，请在 Clash Verge 重新选择。")
        baseline = old.get("base", signature(live))
        original = old.get("original", {"mode": st["mode"], "find-process-mode": st["find-process-mode"]})
        target = original if restore else {"mode": "rule", "find-process-mode": "always"}
        previous = old.get("rules", [])
        reload = previous != rules
        if reload and (cfg.get("tun", {}).get("enable", False) != st.get("tun", {}).get("enable", False)
                       or cfg.get("mixed-port", 0) != st.get("mixed-port", 0)):
            raise Problem("TUN 或端口已更改，请在 Clash Verge 重载配置后重试。")
        if get_profile(self.root)[0] != raw:
            raise Problem("订阅正在更新，请稍后重试。")

        def send(items, params):
            if reload:
                content = inject(raw, items, params["mode"], params["find-process-mode"])
                api.call("configs", "PUT", {"payload": content})
            else:
                api.call("configs", "PATCH", params)

        before = {k: st[k] for k in target}
        # Confirm storage works before changing the core. No profile contents are saved.
        write_json(self.state, old)
        try:
            send(rules, target)
        except Problem:
            raise
        except Exception:
            raise Problem("内核连接中断，请刷新检查实际状态。如有异常，请在 Clash Verge 重载配置。") from None
        try:
            current = api.call("rules")["rules"]
            status = api.call("configs")
            if (not prefix_ok(rules, current) or signature(current[len(rules):]) != baseline
                    or any(status[k] != target[k] for k in target)):
                raise Problem("运行规则校验失败。")
            record = {"original": original, "profile": expected, "base": baseline, "pid": api.pid,
                      "after": signature(current), "rules": rules}
            write_json(self.state, {} if restore else record)
        except Exception:
            rolled_back = False
            try:
                if get_profile(self.root)[0] == raw:
                    send(previous, before)
                    status = api.call("configs")
                    rolled_back = signature(api.call("rules")["rules"]) == signature(live) and all(
                        status[k] == before[k] for k in before)
            except Exception:
                pass
            if rolled_back:
                raise Problem("应用校验失败，已回退原规则。") from None
            raise Problem("操作未能验证，请在 Clash Verge 重新加载配置。") from None

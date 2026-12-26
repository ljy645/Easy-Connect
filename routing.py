"""One Windows process snapshot per sample. No global name rules for helpers."""
from collections import defaultdict
import ctypes
from ctypes import wintypes as wt
from dataclasses import dataclass, field
import os
from pathlib import Path
import psutil

INTERNAL = {"easyconnect.exe","verge-mihomo.exe","verge-mihomo-alpha.exe",
            "clash-verge-service.exe","clash-verge.exe"}
SHARED = INTERNAL | {"explorer.exe","svchost.exe","services.exe","cmd.exe","powershell.exe",
         "pwsh.exe","conhost.exe","dllhost.exe","rundll32.exe","taskhostw.exe","sihost.exe",
         "msedgewebview2.exe","python.exe","pythonw.exe","wt.exe","windowsterminal.exe",
         "runtimebroker.exe","applicationframehost.exe","wscript.exe","cscript.exe"}


class Entry(ctypes.Structure):
    _fields_=[("size",wt.DWORD),("usage",wt.DWORD),("pid",wt.DWORD),("heap",ctypes.c_size_t),
              ("module",wt.DWORD),("threads",wt.DWORD),("parent",wt.DWORD),("priority",wt.LONG),
              ("flags",wt.DWORD),("name",wt.WCHAR*260)]


def parent_map():
    # Querying Process.ppid() separately for each PID on Windows repeatedly scans the whole table.
    lib=ctypes.WinDLL("kernel32",use_last_error=True)
    lib.CreateToolhelp32Snapshot.restype=wt.HANDLE
    handle=lib.CreateToolhelp32Snapshot(2,0)
    if handle==ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    result={}
    h=wt.HANDLE(handle)
    try:
        e=Entry()
        e.size=ctypes.sizeof(e)
        ok=lib.Process32FirstW(h,ctypes.byref(e))
        while ok:
            result[e.pid]=e.parent
            ok=lib.Process32NextW(h,ctypes.byref(e))
    finally:
        lib.CloseHandle(h)
    return result


@dataclass(frozen=True)
class Task:
    name:str
    path:str
    parent:int
    started:float


def processes():
    parents=parent_map()
    result={}
    for p in psutil.process_iter(["name","exe","create_time"],ad_value=None):
        info=p.info
        if p.pid in parents and info["name"]:
            result[p.pid]=Task(info["name"],info["exe"] or "",parents[p.pid],info["create_time"] or 0)
    return result


def inherited(tasks,rows):
    """Return casefolded image path -> (actual path, nearest assigned parent name, policy)."""
    policy={v.casefold():a for k,v,a in rows if k=="PROCESS-NAME"}
    owners=defaultdict(set)
    paths={}
    unknown=set()
    for pid,task in tasks.items():
        key=task.name.casefold()
        if key in policy or key in SHARED or not key.endswith(".exe"):
            continue
        if not task.path:
            unknown.add(key)
            continue
        path=task.path.casefold()
        if (not Path(path).is_absolute() or path.startswith("\\\\") or "," in path
                or Path(path).name!=key or any(ord(ch)<32 for ch in path)):
            continue
        paths[path]=task.path
        cur=task
        owner=None
        visited={pid}
        while cur.parent in tasks and cur.parent not in visited:
            visited.add(cur.parent)
            parent=tasks[cur.parent]
            if not parent.started or not cur.started or parent.started>cur.started:
                break
            name=parent.name.casefold()
            if name in INTERNAL or name in {"explorer.exe","services.exe","svchost.exe"}:
                break
            if name in policy:
                owner=name
                break
            cur=parent
        owners[path].add(owner)
    result={}
    for path,values in owners.items():
        if len(values)==1 and None not in values and Path(path).name not in unknown:
            root=next(iter(values))
            result[path]=(paths[path],root,policy[root])
    return result


def expand(rows,children):
    result=[]
    for kind,value,action in rows:
        result.append([kind,value,action])
        if kind=="PROCESS-NAME":
            for path,owner,a in sorted(children.values()):
                if owner==value.casefold():
                    result.append(["PROCESS-PATH",path,a])
    return result


def route_label(x,direct_names=()):
    chain=x.get("chains") or []
    if not chain:
        return "未知"
    if any(n in ("REJECT","REJECT-DROP") for n in chain):
        return "阻止"
    if chain[0]=="DIRECT" or chain[0] in direct_names:
        return "直连"
    return "代理"


@dataclass
class Traffic:
    routes:set=field(default_factory=set)
    down:float=0
    up:float=0
    count:int=0
    nodes:set=field(default_factory=set)

    def add(self,route,down,up,node=None):
        if node:
            self.nodes.add(node)
        self.routes.add(route)
        self.down+=down
        self.up+=up
        self.count+=1

    @property
    def label(self):
        if self.routes=={"代理","直连"}:
            return "混合"
        return next(iter(self.routes)) if len(self.routes)==1 else ("多路" if self.routes else "空闲")


def sample(connections,previous,dt,children,direct_names=()):
    totals=defaultdict(Traffic)
    current={}
    details=[]
    for x in connections:
        m=x["metadata"]
        path=m.get("processPath") or ""
        app=m.get("process") or Path(path).name or "—"
        route=route_label(x,direct_names)
        ident=x["id"]
        counts=(x.get("download",0),x.get("upload",0))
        rates=tuple(max(0,a-b)/max(.01,dt) for a,b in zip(counts,previous.get(ident,counts)))
        current[ident]=counts
        if app!="—":
            key=app.casefold()
            node=x["chains"][0] if route=="代理" else None
            totals[key].add(route,*rates,node)
            owner=children.get(path.casefold())
            if owner and owner[1]!=key:
                totals[owner[1]].add(route,*rates,node)
        details.append((x,app,route,rates))
    return current,dict(totals),details

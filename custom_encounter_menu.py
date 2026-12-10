# -*- coding: utf-8 -*-
"""
FEFW 自定义遭遇战外部选敌菜单 (配合 mods/CustomEncounter 使用)
从本地 RomFS 的 Person.bin + CNzh/Person.msbt.zst 读取全角色/敌人列表，
通过 ControlBlock 实时控制 custom_encounter.dll。
"""
import ctypes
import ctypes.wintypes as wt
from pathlib import Path
import struct
import tkinter as tk
from tkinter import ttk, messagebox

try:
    import zstandard
except ImportError:
    zstandard = None

ROOT = Path(__file__).resolve().parent.parent
PERSON_BIN = ROOT / "nup_dump" / "updates" / "131072" / "romfs" / "GameData" / "Person.bin"
PERSON_MSBT = ROOT / "nup_dump" / "updates" / "131072" / "romfs" / "Msg" / "CNzh" / "Person.msbt.zst"
DISPOS_DIR = ROOT / "nup_dump" / "updates" / "131072" / "romfs" / "GameData" / "Dispos"

TARGET_DLL = "custom_encounter.dll"
CTRL_MAGIC = 0x434E4543  # 'CENC'
# v1: uint32 magic, version, size, enabled, mode, trace_enabled, replace_count, last_status, level_override; char target_pid[96];
# v2: + char target_iids[5][96];
CTRL_FMT_V1 = "<9I96s"
CTRL_SIZE_V1 = struct.calcsize(CTRL_FMT_V1)
CTRL_FMT_V2 = "<9I96s96s96s96s96s96s"
CTRL_SIZE_V2 = struct.calcsize(CTRL_FMT_V2)

PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_VM_OPERATION = 0x0008
PROCESS_QUERY_INFORMATION = 0x0400
TH32CS_SNAPPROCESS = 0x00000002
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)), ("th32ModuleID", wt.DWORD),
        ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", wt.LONG),
        ("dwFlags", wt.DWORD), ("szExeFile", wt.WCHAR * 260),
    ]


class MODULEENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD), ("th32ProcessID", wt.DWORD),
        ("GlblcntUsage", wt.DWORD), ("ProccntUsage", wt.DWORD), ("modBaseAddr", ctypes.POINTER(ctypes.c_byte)),
        ("modBaseSize", wt.DWORD), ("hModule", wt.HMODULE), ("szModule", wt.WCHAR * 256),
        ("szExePath", wt.WCHAR * 260),
    ]


k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
k32.OpenProcess.restype = wt.HANDLE
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.WriteProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]


def load_msbt(path: Path) -> dict[str, str]:
    if not path.exists() or zstandard is None:
        return {}
    data = zstandard.ZstdDecompressor().decompress(path.read_bytes())
    lsec = data.find(b"LBL1")
    tsec = data.find(b"TXT2")
    if lsec < 0 or tsec < 0:
        return {}
    lbase, tbase = lsec + 16, tsec + 16
    buckets = struct.unpack_from("<I", data, lbase)[0]
    tcount = struct.unpack_from("<I", data, tbase)[0]
    res = {}
    for b in range(buckets):
        cnt, off = struct.unpack_from("<II", data, lbase + 4 + b * 8)
        pos = lbase + off
        for _ in range(cnt):
            sz = data[pos]; pos += 1
            lbl = data[pos:pos + sz].decode("utf-8", "replace"); pos += sz
            idx = struct.unpack_from("<I", data, pos)[0]; pos += 4
            if idx < tcount:
                st = tbase + struct.unpack_from("<I", data, tbase + 4 + idx * 4)[0]
                ed = data.find(b"\x00", st)
                if ed >= st:
                    res[lbl] = data[st:ed].split(b"\x0e", 1)[0].decode("utf-8", "replace")
    return res


def load_dispos_items() -> dict[str, list[str]]:
    """Scan Dispos/*.bin to collect each PID's story chapter weapons/items (up to 5 IIDs)."""
    pid_items: dict[str, list[str]] = {}
    if not DISPOS_DIR.exists():
        return pid_items

    def read_str(data: bytes, rel: int) -> str:
        if rel <= 0 or 0x20 + rel >= len(data):
            return ""
        ed = data.find(b"\x00", 0x20 + rel)
        if ed < 0 or ed - (0x20 + rel) > 128:
            return ""
        try:
            return data[0x20 + rel:ed].decode("utf-8")
        except Exception:
            return ""

    for f in sorted(DISPOS_DIR.glob("*.bin")):
        if f.name.endswith("_Display.bin") or f.name.startswith("GraphicCheck_") or f.name == "Dummy.bin":
            continue
        data = f.read_bytes()
        if len(data) < 0x100:
            continue
        pid_rels: dict[int, str] = {}
        pos = data.find(b"PID_", 0x20)
        while pos >= 0:
            if data[pos - 1] == 0:
                ed = data.find(b"\x00", pos)
                if ed > pos and ed - pos < 96:
                    pid_rels[pos - 0x20] = data[pos:ed].decode("utf-8", "ignore")
            pos = data.find(b"PID_", pos + 4)
        if not pid_rels:
            continue
        limit = min(pid_rels.keys()) + 0x20
        for off in range(0x20, max(0x20, limit - 0xB0), 8):
            v = struct.unpack_from("<Q", data, off)[0]
            pid = pid_rels.get(v)
            if not pid:
                continue
            items = []
            for ioff in (0x48, 0x60, 0x78, 0x90, 0xA8):
                iv = struct.unpack_from("<Q", data, off + ioff)[0]
                s = read_str(data, iv)
                if s.startswith("IID_") and s != "IID_無し":
                    items.append(s)
            if items and (pid not in pid_items or len(items) > len(pid_items[pid])):
                pid_items[pid] = items[:5]
    return pid_items


def load_persons() -> list[tuple[str, str, str]]:
    """Return list of (cn_name, pid, jid) from Person.bin + Person.msbt.zst."""
    if not PERSON_BIN.exists():
        return []
    data = PERSON_BIN.read_bytes()
    msbt = load_msbt(PERSON_MSBT)
    file_sz = len(data)
    # Locate PID_無し struct start
    p_none = data.find(b"PID_\xe7\x84\xa1\xe3\x81\x97\x00")
    if p_none < 0:
        return []
    off_none = data.find(struct.pack("<Q", p_none - 0x20), 0x20)
    if off_none < 0:
        return []
    base = off_none - 0x28
    stride = 0x2C0

    def read_str(rel: int) -> str:
        if rel <= 0 or 0x20 + rel >= file_sz:
            return ""
        ed = data.find(b"\x00", 0x20 + rel)
        if ed < 0 or ed - (0x20 + rel) > 128:
            return ""
        return data[0x20 + rel:ed].decode("utf-8", "replace")

    items = []
    seen = set()
    pos = base
    while pos + stride <= file_sz:
        pid = read_str(struct.unpack_from("<Q", data, pos + 0x28)[0])
        if not pid.startswith("PID_"):
            break
        if pid != "PID_無し" and pid not in seen:
            seen.add(pid)
            mpid = read_str(struct.unpack_from("<Q", data, pos + 0x40)[0])
            eng = read_str(struct.unpack_from("<Q", data, pos + 0x48)[0])
            jid = read_str(struct.unpack_from("<Q", data, pos + 0x58)[0])
            cn = msbt.get(mpid, "") or eng or pid[4:]
            items.append((cn, pid, jid))
        pos += stride
    return items


class MemoryLink:
    def __init__(self):
        self.pid = 0
        self.handle = None
        self.ctrl_addr = 0
        self.ctrl_ver = 0

    def close(self):
        if self.handle:
            k32.CloseHandle(self.handle)
        self.handle = None
        self.pid = 0
        self.ctrl_addr = 0
        self.ctrl_ver = 0

    def _find_pid(self) -> int:
        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snap == INVALID_HANDLE_VALUE:
            return 0
        try:
            pe = PROCESSENTRY32W()
            pe.dwSize = ctypes.sizeof(pe)
            if k32.Process32FirstW(snap, ctypes.byref(pe)):
                while True:
                    if pe.szExeFile.lower() == "fefw.exe":
                        return pe.th32ProcessID
                    if not k32.Process32NextW(snap, ctypes.byref(pe)):
                        break
        finally:
            k32.CloseHandle(snap)
        return 0

    def _find_module(self, pid: int, name: str):
        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
        if snap == INVALID_HANDLE_VALUE:
            return 0, 0
        try:
            me = MODULEENTRY32W()
            me.dwSize = ctypes.sizeof(me)
            if k32.Module32FirstW(snap, ctypes.byref(me)):
                while True:
                    if me.szModule.lower() == name.lower():
                        return ctypes.cast(me.modBaseAddr, ctypes.c_void_p).value, me.modBaseSize
                    if not k32.Module32NextW(snap, ctypes.byref(me)):
                        break
        finally:
            k32.CloseHandle(snap)
        return 0, 0

    def read_bytes(self, addr: int, size: int) -> bytes | None:
        buf = ctypes.create_string_buffer(size)
        n = ctypes.c_size_t(0)
        if not k32.ReadProcessMemory(self.handle, ctypes.c_void_p(addr), buf, size, ctypes.byref(n)) or n.value != size:
            return None
        return buf.raw

    def write_bytes(self, addr: int, raw: bytes) -> bool:
        n = ctypes.c_size_t(0)
        return bool(k32.WriteProcessMemory(self.handle, ctypes.c_void_p(addr), raw, len(raw), ctypes.byref(n)) and n.value == len(raw))

    def attach(self) -> tuple[bool, str]:
        self.close()
        pid = self._find_pid()
        if not pid:
            return False, "未找到运行中的 fefw.exe（请先启动游戏）"
        h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_VM_OPERATION | PROCESS_QUERY_INFORMATION, False, pid)
        if not h:
            return False, "无法打开 fefw.exe 进程"
        self.pid, self.handle = pid, h
        base, size = self._find_module(pid, TARGET_DLL)
        if not base:
            self.close()
            return False, f"游戏已运行，但未加载 {TARGET_DLL}"
        blob = self.read_bytes(base, size)
        if not blob:
            self.close()
            return False, "读取模块内存失败"
        sig_v2 = struct.pack("<III", CTRL_MAGIC, 2, CTRL_SIZE_V2)
        idx = blob.find(sig_v2)
        if idx >= 0:
            self.ctrl_addr = base + idx
            self.ctrl_ver = 2
            return True, f"已连接 fefw.exe (PID={pid}) v2(支持原配武器) @ {self.ctrl_addr:#x}"
        sig_v1 = struct.pack("<III", CTRL_MAGIC, 1, CTRL_SIZE_V1)
        idx = blob.find(sig_v1)
        if idx >= 0:
            self.ctrl_addr = base + idx
            self.ctrl_ver = 1
            return True, f"已连接 fefw.exe (PID={pid}) v1(重启游戏后启用原配武器) @ {self.ctrl_addr:#x}"
        self.close()
        return False, "未找到 ControlBlock 签名"

    def read_ctrl(self):
        if not self.ctrl_addr:
            return None
        raw = self.read_bytes(self.ctrl_addr, CTRL_SIZE_V1)
        if not raw:
            return None
        vals = struct.unpack(CTRL_FMT_V1, raw)
        if vals[0] != CTRL_MAGIC:
            return None
        pid_str = vals[9].split(b"\x00", 1)[0].decode("utf-8", "replace")
        return {
            "enabled": vals[3], "mode": vals[4], "trace": vals[5],
            "replace_count": vals[6], "last_status": vals[7],
            "level_override": vals[8], "target_pid": pid_str,
        }

    def write_ctrl(self, enabled: int, mode: int, trace: int, level_override: int, target_pid: str, target_iids: list[str] | None = None) -> bool:
        if not self.ctrl_addr:
            return False
        cur = self.read_ctrl()
        if not cur:
            return False
        pid_bytes = target_pid.encode("utf-8")[:95]
        if self.ctrl_ver >= 2:
            iids = list(target_iids or [])[:5]
            while len(iids) < 5:
                iids.append("")
            iid_bytes = [s.encode("utf-8")[:95] for s in iids]
            raw = struct.pack(
                CTRL_FMT_V2,
                CTRL_MAGIC, 2, CTRL_SIZE_V2,
                enabled, mode, trace,
                cur["replace_count"], 0, level_override, pid_bytes,
                *iid_bytes,
            )
        else:
            raw = struct.pack(
                CTRL_FMT_V1,
                CTRL_MAGIC, 1, CTRL_SIZE_V1,
                enabled, mode, trace,
                cur["replace_count"], 0, level_override, pid_bytes,
            )
        return self.write_bytes(self.ctrl_addr, raw)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FEFW 自定义遭遇战 - 外部选敌菜单")
        self.geometry("900x580")
        self.link = MemoryLink()
        self.all_persons = load_persons()
        self.dispos_items = load_dispos_items()
        self.filtered = list(self.all_persons)

        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        self.status_var = tk.StringVar(value="未连接游戏")
        ttk.Label(top, textvariable=self.status_var).pack(side="left")
        ttk.Button(top, text="连接游戏", command=self.do_attach).pack(side="right")

        ctrl = ttk.LabelFrame(self, text="遭遇战控制", padding=8)
        ctrl.pack(fill="x", padx=8, pady=4)
        self.enabled_var = tk.BooleanVar(value=False)
        self.trace_var = tk.BooleanVar(value=True)
        self.mode_var = tk.IntVar(value=0)
        self.level_var = tk.StringVar(value="0")
        ttk.Checkbutton(ctrl, text="启用自定义敌人替换", variable=self.enabled_var).grid(row=0, column=0, sticky="w", padx=4)
        ttk.Checkbutton(ctrl, text="记录日志 (fefw.log)", variable=self.trace_var).grid(row=0, column=1, sticky="w", padx=4)
        ttk.Radiobutton(ctrl, text="替换全部敌军", variable=self.mode_var, value=0).grid(row=1, column=0, sticky="w", padx=4)
        ttk.Radiobutton(ctrl, text="仅替换第1个敌军", variable=self.mode_var, value=1).grid(row=1, column=1, sticky="w", padx=4)
        lv_f = ttk.Frame(ctrl)
        lv_f.grid(row=1, column=2, sticky="w", padx=4)
        ttk.Label(lv_f, text="等级(0=沿用原级):").pack(side="left")
        ttk.Entry(lv_f, textvariable=self.level_var, width=5).pack(side="left", padx=4)

        self.sel_var = tk.StringVar(value="当前未选择敌人")
        ttk.Label(ctrl, textvariable=self.sel_var, foreground="#0b5394").grid(row=2, column=0, columnspan=2, sticky="w", padx=4, pady=(4, 0))
        self.stats_var = tk.StringVar(value="已替换: 0 次 | 状态: 空闲")
        ttk.Label(ctrl, textvariable=self.stats_var).grid(row=2, column=2, sticky="e", padx=4)
        ttk.Button(ctrl, text="应用到游戏", command=self.apply_ctrl).grid(row=0, column=2, padx=8, sticky="e")
        ctrl.columnconfigure(2, weight=1)

        search_f = ttk.Frame(self, padding=(8, 4))
        search_f.pack(fill="x")
        ttk.Label(search_f, text="搜索角色/敌人 (中文名 / PID / 兵种):").pack(side="left")
        self.query_var = tk.StringVar()
        self.query_var.trace_add("write", lambda *_: self.refresh_list())
        ttk.Entry(search_f, textvariable=self.query_var).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Label(search_f, text=f"共 {len(self.all_persons)} 项").pack(side="right")

        cols = ("cn", "pid", "jid", "equip")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("cn", text="名称")
        self.tree.heading("pid", text="PID")
        self.tree.heading("jid", text="默认兵种")
        self.tree.heading("equip", text="剧情原配装备(自动携带)")
        self.tree.column("cn", width=140)
        self.tree.column("pid", width=250)
        self.tree.column("jid", width=170)
        self.tree.column("equip", width=300)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=(0, 8))
        sb.pack(side="right", fill="y", padx=(0, 8), pady=(0, 8))

        self.selected_pid = ""
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", lambda *_: self.apply_ctrl())
        self.refresh_list()
        self.after(500, self.do_attach)
        self.after(1500, self.poll_status)

    def refresh_list(self):
        q = self.query_var.get().strip().lower()
        self.tree.delete(*self.tree.get_children())
        self.filtered = [
            it for it in self.all_persons
            if not q or q in it[0].lower() or q in it[1].lower() or q in it[2].lower()
        ]
        for cn, pid, jid in self.filtered[:500]:
            eq = ", ".join(s[4:] for s in self.dispos_items.get(pid, []))
            self.tree.insert("", "end", values=(cn, pid, jid, eq))

    def on_select(self, _evt=None):
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], "values")
        cn, pid = vals[0], vals[1]
        eq = vals[3] if len(vals) > 3 else ""
        self.selected_pid = pid
        eq_txt = f" | 装备: {eq}" if eq else " | (使用角色默认装备)"
        self.sel_var.set(f"已选敌人: {cn} ({pid}){eq_txt}")

    def do_attach(self):
        ok, msg = self.link.attach()
        self.status_var.set(msg)
        if ok:
            st = self.link.read_ctrl()
            if st:
                self.enabled_var.set(bool(st["enabled"]))
                self.mode_var.set(st["mode"])
                self.trace_var.set(bool(st["trace"]))
                self.level_var.set(str(st["level_override"]))
                if st["target_pid"]:
                    self.selected_pid = st["target_pid"]
                    self.sel_var.set(f"游戏当前目标: {st['target_pid']}")

    def apply_ctrl(self):
        if not self.link.ctrl_addr:
            self.do_attach()
            if not self.link.ctrl_addr:
                messagebox.showwarning("提示", self.status_var.get())
                return
        if self.enabled_var.get() and not self.selected_pid:
            messagebox.showwarning("提示", "请先在列表中选择一个敌人")
            return
        try:
            lv = max(0, min(99, int(self.level_var.get().strip() or "0")))
        except ValueError:
            lv = 0
        iids = self.dispos_items.get(self.selected_pid, [])
        ok = self.link.write_ctrl(
            1 if self.enabled_var.get() else 0,
            self.mode_var.get(),
            1 if self.trace_var.get() else 0,
            lv,
            self.selected_pid,
            iids,
        )
        if ok:
            eq_info = f", 原配装备={len(iids)}件" if iids else ""
            self.status_var.set(f"已写入游戏: enabled={int(self.enabled_var.get())}, lv={lv}, target={self.selected_pid}{eq_info}")
        else:
            self.status_var.set("写入失败，请点击“连接游戏”重试")

    def poll_status(self):
        if self.link.ctrl_addr:
            st = self.link.read_ctrl()
            if st:
                status_map = {0: "空闲", 1: "完整替换(职业/数值/装备)", 2: "未找到PID", 3: "仅替换角色"}
                self.stats_var.set(f"已替换: {st['replace_count']} 次 | 状态: {status_map.get(st['last_status'], st['last_status'])}")
        self.after(1000, self.poll_status)


if __name__ == "__main__":
    App().mainloop()

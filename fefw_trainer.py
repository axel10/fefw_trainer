# -*- coding: utf-8 -*-
"""
FEFW (Fire Emblem: Fortune's Weave / 火焰纹章：万紫千红) 实时内存金手指
适配 fefw-recomp (fefw.exe, update 131072)，无需重启游戏即可直接附加运行中的进程。
"""

import ctypes
import ctypes.wintypes as wt
from datetime import datetime, timedelta
import os
import struct
import time
import tkinter as tk
from tkinter import ttk, messagebox

# Windows API constants
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_VM_OPERATION = 0x0008
PROCESS_QUERY_INFORMATION = 0x0400
TH32CS_SNAPPROCESS = 0x00000002
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
RECALL_CTRL_DLL = "event_gallery_ctrl.dll"
RECALL_CTRL_MAGIC = 0x43474546  # 'FEGC'

# Guest memory offsets (from fefw-recomp / CoreMods)
MAIN_BASE = 0x7100000000
OFF_UNIT_MANAGER = 0x220A350
OFF_ITEM_TABLE = 0x22099F8
OFF_GMAP_DATE_MGR = 0x222E310
OFF_GMAP_STATE_MGR = 0x22316C8
OFF_GMAP_PARAM_MGR = 0x220AB10
OFF_GMAP_PARAM_TABLE = 0x30
OFF_RECALL_CATEGORY_TABLE = 0x22387A0
RECALL_UNLOCK_VAL = 0x02A2E96E
RECALL_CATS_SUPPORT = range(1, 2)
RECALL_CATS_EVENT = range(2, 19)
RECALL_CATS_MOVIE = range(19, 36)
OFF_GMAP_DATE_CUR = 0x08      # uint16_t[6]
OFF_GMAP_DATE_DEADLINE = 0x14 # uint16_t[6]
OFF_GMAP_STATE_DATE = 0x108   # uint16_t[6]
OFF_GMAP_STATE_VAL = 0x120    # uint32_t
GMAP_MOVE_KEY = "Gmap_基本移動力"
GMAP_MOVE_DEFAULT = 3
GMAP_MOVE_CUSTOM = 10
OFF_DIVINE_SAND_PTR = 0xA0
OFF_DIVINE_SAND_VAL = 0x68    # uint32_t
DIVINE_SAND_LOCK_VAL = 100

UNIT_STRIDE = 0x8B0
UNIT_COUNT = 250
OFF_UNIT_PERSON = 0x188
OFF_UNIT_FLAGS = 0x1A0   # uint32_t (bit 0 + bit 24: acted/wait)
OFF_UNIT_FORCE = 0x1B8
OFF_UNIT_STATS = 0x1D4   # int16_t[9]
OFF_UNIT_HEADER = 0x1E8
OFF_UNIT_HP = 0x1EC      # uint16_t
OFF_UNIT_LEVEL = 0x1F2   # uint8_t
OFF_UNIT_EXP = 0x1F8     # uint32_t (cumulative EXP: (lv - 1) * 100 + exp)
OFF_UNIT_MASTERY = 0x202 # uint16_t[13]
OFF_FORCE_KIND = 0x10

FORCE_PLAYER = 0
FORCE_ENEMY = 1
FORCE_ALLY = 2
FORCE_OTHER = 3
FORCE_RESERVE = 4

MASTERY_CAP = 2560
STAT_NAMES = ("HP成长", "力", "魔", "技", "速", "守", "魔防", "幸", "魅/体")


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("cntUsage", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
        ("th32ModuleID", wt.DWORD),
        ("cntThreads", wt.DWORD),
        ("th32ParentProcessID", wt.DWORD),
        ("pcPriClassBase", wt.LONG),
        ("dwFlags", wt.DWORD),
        ("szExeFile", wt.WCHAR * 260),
    ]


class MODULEENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("th32ModuleID", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("GlblcntUsage", wt.DWORD),
        ("ProccntUsage", wt.DWORD),
        ("modBaseAddr", ctypes.POINTER(ctypes.c_byte)),
        ("modBaseSize", wt.DWORD),
        ("hModule", wt.HMODULE),
        ("szModule", wt.WCHAR * 256),
        ("szExePath", wt.WCHAR * 260),
    ]


k32 = ctypes.windll.kernel32
k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
k32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
k32.Module32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(MODULEENTRY32W)]
k32.Module32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(MODULEENTRY32W)]
k32.OpenProcess.restype = wt.HANDLE
k32.ReadProcessMemory.argtypes = [wt.HANDLE, wt.LPCVOID, wt.LPVOID, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.WriteProcessMemory.argtypes = [wt.HANDLE, wt.LPVOID, wt.LPCVOID, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]


def fnv1_hash64(text: str) -> int:
    h = 0xCBF29CE484222325
    for b in text.encode("utf-8"):
        h = ((h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF) ^ b
    return 0xFFFFFFFFFFFFFFFF if h == 0 else h


def find_process_pid(exe_name: str = "fefw.exe"):
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap == INVALID_HANDLE_VALUE:
        return None
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        if not k32.Process32FirstW(snap, ctypes.byref(entry)):
            return None
        target = exe_name.lower()
        while True:
            if entry.szExeFile.lower() == target:
                return entry.th32ProcessID
            if not k32.Process32NextW(snap, ctypes.byref(entry)):
                break
    finally:
        k32.CloseHandle(snap)
    return None


def find_module_info(pid: int, mod_name: str):
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    if snap == INVALID_HANDLE_VALUE:
        return None
    try:
        entry = MODULEENTRY32W()
        entry.dwSize = ctypes.sizeof(MODULEENTRY32W)
        if not k32.Module32FirstW(snap, ctypes.byref(entry)):
            return None
        target = mod_name.lower()
        while True:
            if entry.szModule.lower() == target:
                base = ctypes.cast(entry.modBaseAddr, ctypes.c_void_p).value
                return base, entry.szExePath
            if not k32.Module32NextW(snap, ctypes.byref(entry)):
                break
    finally:
        k32.CloseHandle(snap)
    return None


def read_pe_export_rva(dll_path: str, symbol: str):
    if not dll_path or not os.path.isfile(dll_path):
        return None
    with open(dll_path, "rb") as f:
        d = f.read()
    if d[:2] != b"MZ":
        return None
    pe_off = struct.unpack_from("<I", d, 0x3C)[0]
    num_sec = struct.unpack_from("<H", d, pe_off + 6)[0]
    opt_sz = struct.unpack_from("<H", d, pe_off + 20)[0]
    sec_off = pe_off + 24 + opt_sz
    secs = []
    for i in range(num_sec):
        vsz, va, rsz, ra = struct.unpack_from("<IIII", d, sec_off + i * 40 + 8)
        secs.append((va, vsz, ra, rsz))

    def rva2off(rva):
        for va, vsz, ra, rsz in secs:
            if va <= rva < va + max(vsz, rsz):
                return ra + (rva - va)
        return None

    exp_rva = struct.unpack_from("<I", d, pe_off + 24 + 112)[0]
    if not exp_rva:
        return None
    exp_off = rva2off(exp_rva)
    if exp_off is None:
        return None
    num_names = struct.unpack_from("<I", d, exp_off + 24)[0]
    addr_funcs = rva2off(struct.unpack_from("<I", d, exp_off + 28)[0])
    addr_names = rva2off(struct.unpack_from("<I", d, exp_off + 32)[0])
    addr_ords = rva2off(struct.unpack_from("<I", d, exp_off + 36)[0])
    for i in range(num_names):
        nrva = struct.unpack_from("<I", d, addr_names + i * 4)[0]
        noff = rva2off(nrva)
        if noff is None:
            continue
        name = d[noff:].split(b"\x00", 1)[0].decode("ascii", "ignore")
        if name == symbol:
            ord_i = struct.unpack_from("<H", d, addr_ords + i * 2)[0]
            return struct.unpack_from("<I", d, addr_funcs + ord_i * 4)[0]
    return None


CHAR_CN_MAP = {
    "カイ": "凯伊",
    "ディートリヒ": "迪托利希",
    "セオドラ": "西奥多拉",
    "レダ": "蕾达",
    "ベルトラン": "贝尔特兰",
    "タリムーン": "塔里穆恩",
    "オルヘル": "奥尔赫尔",
    "アナトリア": "阿纳托利亚",
    "ティアラ": "蒂娅拉",
    "エスメラルダ": "艾丝梅拉达",
    "オリンピア": "奥林匹娅",
    "クレオブロス": "克雷欧布洛斯",
    "ファビオ": "法比奥",
    "ボナパルテ": "波拿巴",
    "ミュソン": "缪松",
    "コウカ": "光华",
    "トロイア": "特洛伊亚",
    "セントリオン": "森特里昂",
    "ピーテル": "彼得",
    "アウロラ": "奥罗拉",
}


def format_recall_flag_cn(flag: str) -> str:
    if flag.startswith("MS限定_第三部_現地_"):
        who = flag.removeprefix("MS限定_第三部_現地_")
        return f"在场：{CHAR_CN_MAP.get(who, who)}"
    if flag.startswith("MS限定_第三部_正式加入生存_"):
        who = flag.removeprefix("MS限定_第三部_正式加入生存_")
        return f"正式加入生存：{CHAR_CN_MAP.get(who, who)}"
    if flag.startswith("MS限定_加入生存_"):
        who = flag.removeprefix("MS限定_加入生存_")
        return f"加入生存：{CHAR_CN_MAP.get(who, who)}"
    if flag.startswith("MS限定_第三部_拠点_"):
        who = flag.removeprefix("MS限定_第三部_拠点_")
        return f"据点在场：{CHAR_CN_MAP.get(who, who)}"
    if flag.startswith("死亡_"):
        who = flag.removeprefix("死亡_")
        return f"角色死亡：{CHAR_CN_MAP.get(who, who)}"
    if flag.startswith("MS限定_第三部_真焔将_"):
        return flag.removeprefix("MS限定_第三部_")
    return flag


def _load_title_msbt_cn():
    msbt_path = os.path.join("nup_dump", "updates", "131072", "romfs", "Msg", "CNzh", "Title.msbt.zst")
    if not os.path.isfile(msbt_path):
        return {}
    try:
        import zstandard
        with open(msbt_path, "rb") as f:
            d = zstandard.ZstdDecompressor().decompress(f.read())
        lbl_pos = d.find(b"LBL1")
        txt_pos = d.find(b"TXT2")
        if lbl_pos == -1 or txt_pos == -1:
            return {}
        txt_data = txt_pos + 16
        cnt = struct.unpack_from("<I", d, txt_data)[0]
        offs = struct.unpack_from(f"<{cnt}I", d, txt_data + 4)
        lbl_data = lbl_pos + 16
        bcnt = struct.unpack_from("<I", d, lbl_data)[0]
        pos = lbl_data + 4 + bcnt * 8
        lbl_end = lbl_pos + 16 + struct.unpack_from("<I", d, lbl_pos + 4)[0]
        txt_end = txt_pos + 16 + struct.unpack_from("<I", d, txt_pos + 4)[0]
        res = {}
        while pos < lbl_end:
            slen = d[pos]
            pos += 1
            label = d[pos:pos + slen].decode("ascii", "replace")
            pos += slen
            idx = struct.unpack_from("<I", d, pos)[0]
            pos += 4
            if idx < cnt:
                s_start = txt_data + offs[idx]
                s_end = txt_data + offs[idx + 1] if idx + 1 < cnt else txt_end
                raw = d[s_start:s_end].split(b"\x00", 1)[0]
                res[label] = raw.decode("utf-8", "replace")
        return res
    except Exception:
        return {}


def load_part3_recall_events():
    bin_path = os.path.join("nup_dump", "updates", "131072", "romfs", "GameData", "Recall.bin")
    if not os.path.isfile(bin_path):
        return []
    titles = _load_title_msbt_cn()
    with open(bin_path, "rb") as f:
        d = f.read()
    total_size, data_size, ptr_count, type_count = struct.unpack_from("<4I", d, 0)
    data_start = 0x20
    ptr_table = data_start + data_size
    ext_table = ptr_table + ptr_count * 8
    str_base = ext_table + type_count * 8
    ptrs = set(struct.unpack_from("<Q", d, ptr_table + i * 8)[0] for i in range(ptr_count))

    def read_cstr(pos):
        end = d.find(b"\x00", pos)
        return d[pos:end].decode("utf-8", "replace")

    def get_str_at(off):
        if off not in ptrs:
            return None
        val = struct.unpack_from("<Q", d, data_start + off)[0]
        if (str_base - data_start) <= val < (total_size - data_start):
            return read_cstr(data_start + val)
        return None

    def get_str_arr(cnt_off, ptr_off):
        cnt = struct.unpack_from("<I", d, data_start + cnt_off)[0] & 0xFFFF
        if cnt == 0 or ptr_off not in ptrs:
            return []
        arr_off = struct.unpack_from("<Q", d, data_start + ptr_off)[0]
        return [s for s in (get_str_at(arr_off + i * 8) for i in range(cnt)) if s]

    events = []
    for i in range(type_count):
        off, str_off = struct.unpack_from("<II", d, ext_table + i * 8)
        name = read_cstr(str_base + str_off)
        if not name.startswith("RECALL_") or "30_" not in name:
            continue
        title_id = get_str_at(off + 0x48)
        sub_id = get_str_at(off + 0x50)
        flags = []
        seen = set()
        for raw_f in get_str_arr(off + 0x88, off + 0x90) + get_str_arr(off + 0x68, off + 0x70) + get_str_arr(off + 0x38, off + 0x40):
            clean = raw_f.lstrip("!")
            if clean not in seen:
                seen.add(clean)
                flags.append(clean)
        short_id = name.removeprefix("RECALL_")
        title_cn = titles.get(title_id, short_id) if title_id else short_id
        sub_cn = titles.get(sub_id, "") if sub_id else ""
        events.append({
            "id": short_id,
            "title": title_cn,
            "sub_title": sub_cn,
            "flags": flags,
        })
    return events


class ProcessMemory:
    def __init__(self):
        self.pid = None
        self.handle = None

    def close(self):
        if self.handle:
            k32.CloseHandle(self.handle)
            self.handle = None
        self.pid = None

    def attach(self, exe_name: str = "fefw.exe") -> bool:
        pid = find_process_pid(exe_name)
        if not pid:
            self.close()
            return False
        if self.pid == pid and self.handle:
            code = wt.DWORD()
            if k32.GetExitCodeProcess(self.handle, ctypes.byref(code)) and code.value == 259:
                return True
            self.close()

        flags = PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_VM_OPERATION | PROCESS_QUERY_INFORMATION
        handle = k32.OpenProcess(flags, False, pid)
        if not handle:
            self.close()
            return False
        self.pid = pid
        self.handle = handle
        return True

    def read_bytes(self, addr: int, size: int):
        if not self.handle or not addr:
            return None
        buf = ctypes.create_string_buffer(size)
        read = ctypes.c_size_t()
        if k32.ReadProcessMemory(self.handle, ctypes.c_void_p(addr), buf, size, ctypes.byref(read)):
            if read.value == size:
                return buf.raw
        return None

    def read_u64(self, addr: int):
        data = self.read_bytes(addr, 8)
        return struct.unpack("<Q", data)[0] if data else None

    def read_u32(self, addr: int):
        data = self.read_bytes(addr, 4)
        return struct.unpack("<I", data)[0] if data else None

    def read_u16(self, addr: int):
        data = self.read_bytes(addr, 2)
        return struct.unpack("<H", data)[0] if data else None

    def read_u8(self, addr: int):
        data = self.read_bytes(addr, 1)
        return data[0] if data else None

    def write_bytes(self, addr: int, raw: bytes) -> bool:
        if not self.handle or not addr or not raw:
            return False
        written = ctypes.c_size_t()
        return bool(k32.WriteProcessMemory(self.handle, ctypes.c_void_p(addr), raw, len(raw), ctypes.byref(written)))

    def write_u32(self, addr: int, val: int) -> bool:
        return self.write_bytes(addr, struct.pack("<I", val & 0xFFFFFFFF))

    def write_u16(self, addr: int, val: int) -> bool:
        return self.write_bytes(addr, struct.pack("<H", val & 0xFFFF))

    def write_u8(self, addr: int, val: int) -> bool:
        return self.write_bytes(addr, bytes([val & 0xFF]))


class FEFWTrainerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("FEFW 火焰纹章：万紫千红 金手指 v1.1")
        self.root.geometry("620x840")
        self.root.resizable(False, False)

        self.mem = ProcessMemory()
        self.peak_hp = {}
        self.last_units_ptr = None
        self.gmap_lock_snapshot = None
        self.gmap_move_entry = None
        self.gmap_move_hash = fnv1_hash64(GMAP_MOVE_KEY)
        self.item_kind_cache = {}
        self.name_cache = {}
        self.last_ui_refresh = 0.0
        self.visible_units = []  # [(unit_addr, name, kind)]
        self.recall_ctrl_addr = None
        self.recall_ctrl_pid = None
        self.recall_flag_overrides = {}  # flag_name -> 0 or 1
        self.part3_events_cache = None
        self.part3_win = None

        self.var_god_player = tk.BooleanVar(value=True)
        self.var_god_ally = tk.BooleanVar(value=False)
        self.var_ohk = tk.BooleanVar(value=False)
        self.var_weaken_enemy = tk.BooleanVar(value=False)
        self.var_inf_action = tk.BooleanVar(value=False)
        self.var_lock_exp = tk.BooleanVar(value=False)
        self.var_inf_weapons = tk.BooleanVar(value=False)
        self.var_inf_magic = tk.BooleanVar(value=False)
        self.var_inf_medicine = tk.BooleanVar(value=False)
        self.var_freeze_gmap_turn = tk.BooleanVar(value=False)
        self.var_gmap_move_10 = tk.BooleanVar(value=False)
        self.var_lock_divine_sand = tk.BooleanVar(value=False)
        self.var_recall_gender = tk.IntVar(value=0)
        self.date_vars = [tk.StringVar() for _ in range(6)]

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._tick()

    def _build_ui(self):
        pad = {"padx": 12, "pady": 5}

        top = ttk.LabelFrame(self.root, text="进程状态")
        top.pack(fill="x", **pad)

        self.lbl_status = ttk.Label(top, text="正在查找 fefw.exe ...", font=("Microsoft YaHei UI", 10, "bold"))
        self.lbl_status.pack(anchor="w", padx=10, pady=4)

        self.lbl_counts = ttk.Label(top, text="我方(出战): -   我方(营地): -   敌方: -   友军: -")
        self.lbl_counts.pack(anchor="w", padx=10, pady=(0, 6))

        opts = ttk.LabelFrame(self.root, text="实时锁定功能（无需重启游戏）")
        opts.pack(fill="x", **pad)

        grid = ttk.Frame(opts)
        grid.pack(fill="x", padx=10, pady=6)

        ttk.Checkbutton(grid, text="我方不掉血（锁当前最高HP）", variable=self.var_god_player).grid(row=0, column=0, sticky="w", pady=2, padx=(0, 20))
        ttk.Checkbutton(grid, text="一击必杀（敌方血量锁定为 1）", variable=self.var_ohk).grid(row=0, column=1, sticky="w", pady=2)
        ttk.Checkbutton(grid, text="我方无限行动（待机自动刷新）", variable=self.var_inf_action).grid(row=1, column=0, sticky="w", pady=2, padx=(0, 20))
        ttk.Checkbutton(grid, text="敌方弱化（全属性清零/必中破防）", variable=self.var_weaken_enemy).grid(row=1, column=1, sticky="w", pady=2)
        ttk.Checkbutton(grid, text="绿军友军不掉血", variable=self.var_god_ally).grid(row=2, column=0, sticky="w", pady=2, padx=(0, 20))
        ttk.Checkbutton(grid, text="一战升级（我方经验锁定 99）", variable=self.var_lock_exp).grid(row=2, column=1, sticky="w", pady=2)
        ttk.Checkbutton(grid, text="无限武器耐久", variable=self.var_inf_weapons).grid(row=3, column=0, sticky="w", pady=2, padx=(0, 20))
        ttk.Checkbutton(grid, text="无限魔法次数", variable=self.var_inf_magic).grid(row=3, column=1, sticky="w", pady=2)
        ttk.Checkbutton(grid, text="无限药品次数", variable=self.var_inf_medicine).grid(row=4, column=0, sticky="w", pady=2, padx=(0, 20))
        ttk.Checkbutton(
            grid,
            text="冻结大地图回合（锁当前日期）",
            variable=self.var_freeze_gmap_turn,
            command=self._on_toggle_freeze_gmap,
        ).grid(row=4, column=1, sticky="w", pady=2)
        ttk.Checkbutton(
            grid,
            text="大地图移动力改为 10（原为 3）",
            variable=self.var_gmap_move_10,
            command=self._on_toggle_gmap_move,
        ).grid(row=5, column=0, sticky="w", pady=2, padx=(0, 20))
        ttk.Checkbutton(
            grid,
            text="锁定天刻之白沙为 100（无限加护）",
            variable=self.var_lock_divine_sand,
        ).grid(row=5, column=1, sticky="w", pady=2)

        batch = ttk.LabelFrame(self.root, text="一键强化（针对当前所有我方角色）")
        batch.pack(fill="x", **pad)

        bframe = ttk.Frame(batch)
        bframe.pack(fill="x", padx=10, pady=6)
        ttk.Button(bframe, text="全员属性 +10", command=self._boost_all_stats).pack(side="left", padx=(0, 6))
        ttk.Button(bframe, text="全员熟练度拉满 (S+)", command=self._max_all_mastery).pack(side="left", padx=(0, 6))
        ttk.Button(bframe, text="全员经验设为 99", command=self._set_all_exp99).pack(side="left", padx=(0, 6))
        ttk.Button(bframe, text="刷新我方行动", command=self._refresh_all_actions).pack(side="left", padx=(0, 6))
        ttk.Button(bframe, text="重置峰值血量", command=self._reset_peak_hp).pack(side="left")

        date_frame = ttk.LabelFrame(self.root, text="大地图日期控制（倒转 / 修改，建议先手动存档）")
        date_frame.pack(fill="x", **pad)

        self.lbl_gmap_date = ttk.Label(date_frame, text="当前日期: -   |   截止日期: -")
        self.lbl_gmap_date.pack(anchor="w", padx=10, pady=(4, 2))

        d_btns = ttk.Frame(date_frame)
        d_btns.pack(fill="x", padx=10, pady=2)
        ttk.Button(d_btns, text="倒转 1 小时", command=lambda: self._shift_gmap_date(hours=-1)).pack(side="left", padx=(0, 6))
        ttk.Button(d_btns, text="倒转 6 小时", command=lambda: self._shift_gmap_date(hours=-6)).pack(side="left", padx=(0, 6))
        ttk.Button(d_btns, text="倒转 1 天", command=lambda: self._shift_gmap_date(days=-1)).pack(side="left", padx=(0, 6))
        ttk.Button(d_btns, text="倒转 7 天", command=lambda: self._shift_gmap_date(days=-7)).pack(side="left", padx=(0, 6))
        ttk.Button(d_btns, text="前进 1 天", command=lambda: self._shift_gmap_date(days=1)).pack(side="left")

        d_custom = ttk.Frame(date_frame)
        d_custom.pack(fill="x", padx=10, pady=(2, 6))
        for idx, (label, width) in enumerate((("年", 5), ("月", 3), ("日", 3), ("时", 3), ("分", 3), ("秒", 3))):
            ttk.Entry(d_custom, textvariable=self.date_vars[idx], width=width, justify="center").pack(side="left")
            ttk.Label(d_custom, text=label).pack(side="left", padx=(2, 6))
        ttk.Button(d_custom, text="读取当前", command=self._fill_date_inputs_from_current).pack(side="left", padx=(4, 6))
        ttk.Button(d_custom, text="应用修改", command=self._apply_custom_gmap_date).pack(side="left")

        recall = ttk.LabelFrame(self.root, text="鉴赏解锁（写入内存后在游戏中保存即可持久化）")
        recall.pack(fill="x", **pad)

        rframe = ttk.Frame(recall)
        rframe.pack(fill="x", padx=10, pady=6)
        ttk.Button(
            rframe,
            text="解锁全部事件鉴赏",
            command=lambda: self._unlock_recall_categories("事件鉴赏", RECALL_CATS_EVENT),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            rframe,
            text="解锁全部动画鉴赏",
            command=lambda: self._unlock_recall_categories("动画鉴赏", RECALL_CATS_MOVIE),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            rframe,
            text="解锁全部支援鉴赏",
            command=lambda: self._unlock_recall_categories("支援鉴赏", RECALL_CATS_SUPPORT),
        ).pack(side="left")

        rgender = ttk.Frame(recall)
        rgender.pack(fill="x", padx=10, pady=(0, 6))
        ttk.Label(rgender, text="事件鉴赏主角性别：").pack(side="left", padx=(0, 6))
        ttk.Radiobutton(
            rgender, text="跟随存档", variable=self.var_recall_gender, value=0,
            command=self._sync_recall_ctrl
        ).pack(side="left", padx=(0, 8))
        ttk.Radiobutton(
            rgender, text="强制男主", variable=self.var_recall_gender, value=1,
            command=self._sync_recall_ctrl
        ).pack(side="left", padx=(0, 8))
        ttk.Radiobutton(
            rgender, text="强制女主", variable=self.var_recall_gender, value=2,
            command=self._sync_recall_ctrl
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            rgender, text="第三部剧情细节...", command=self._open_part3_recall_window
        ).pack(side="right")
        self.lbl_recall_ctrl = ttk.Label(rgender, text="Hook 未连接", foreground="#666666")
        self.lbl_recall_ctrl.pack(side="left")

        list_frame = ttk.LabelFrame(self.root, text="单位监控（选中任意单位可查看/强化属性）")
        list_frame.pack(fill="both", expand=True, **pad)

        cols = ("force", "name", "lv", "exp", "hp", "peak")
        self.tree = ttk.Treeview(list_frame, columns=cols, show="headings", height=8)
        self.tree.heading("force", text="阵营")
        self.tree.heading("name", text="角色ID")
        self.tree.heading("lv", text="Lv")
        self.tree.heading("exp", text="EXP")
        self.tree.heading("hp", text="当前HP")
        self.tree.heading("peak", text="锁定峰值")
        self.tree.column("force", width=85, anchor="center")
        self.tree.column("name", width=250, anchor="w")
        self.tree.column("lv", width=45, anchor="center")
        self.tree.column("exp", width=50, anchor="center")
        self.tree.column("hp", width=70, anchor="center")
        self.tree.column("peak", width=70, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=8, pady=(6, 4))
        self.tree.bind("<<TreeviewSelect>>", self._on_select_unit)

        detail = ttk.Frame(list_frame)
        detail.pack(fill="x", padx=8, pady=(0, 6))
        self.lbl_detail = ttk.Label(detail, text="未选中单位（点击上方列表查看 9 项属性）")
        self.lbl_detail.pack(side="left", fill="x", expand=True)
        ttk.Button(detail, text="选中单位属性+5", command=self._boost_selected_stats).pack(side="right", padx=(6, 0))
        ttk.Button(detail, text="选中熟练度拉满", command=self._max_selected_mastery).pack(side="right")

    def _reset_peak_hp(self):
        self.peak_hp.clear()

    def _on_toggle_freeze_gmap(self):
        self.gmap_lock_snapshot = None

    def _read_gmap_dates(self):
        if not self.mem.attach("fefw.exe"):
            return None
        p1 = self.mem.read_u64(MAIN_BASE + OFF_GMAP_DATE_MGR)
        if not p1:
            return None
        raw_cur = self.mem.read_bytes(p1 + OFF_GMAP_DATE_CUR, 12)
        if not raw_cur or raw_cur[:6] == b"\x00" * 6:
            return None
        cur = struct.unpack("<6H", raw_cur)
        raw_dl = self.mem.read_bytes(p1 + OFF_GMAP_DATE_DEADLINE, 12)
        dl = struct.unpack("<6H", raw_dl) if raw_dl and raw_dl[:6] != b"\x00" * 6 else None
        p2 = self.mem.read_u64(MAIN_BASE + OFF_GMAP_STATE_MGR)
        return p1, p2, cur, dl

    @staticmethod
    def _format_gmap_date(vals) -> str:
        if not vals:
            return "-"
        y, m, d, H, M, S = vals
        return f"{y:04d}-{m:02d}-{d:02d} {H:02d}:{M:02d}:{S:02d}"

    def _refresh_gmap_date_label(self):
        info = self._read_gmap_dates()
        if not info:
            self.lbl_gmap_date.config(text="当前日期: -   |   截止日期: -")
            return
        _, _, cur, dl = info
        self.lbl_gmap_date.config(
            text=f"当前日期: {self._format_gmap_date(cur)}   |   截止日期: {self._format_gmap_date(dl)}"
        )
        if not any(v.get().strip() for v in self.date_vars):
            for var, val in zip(self.date_vars, cur):
                var.set(str(val))

    def _write_gmap_date(self, new_vals):
        info = self._read_gmap_dates()
        if not info:
            messagebox.showwarning("提示", "未检测到运行中的 fefw.exe 或尚未加载大地图日期。")
            return False
        p1, p2, _, _ = info
        raw = struct.pack("<6H", *new_vals)
        if not self.mem.write_bytes(p1 + OFF_GMAP_DATE_CUR, raw):
            messagebox.showerror("错误", "写入当前日期失败。")
            return False
        d2 = self.mem.read_bytes(p2 + OFF_GMAP_STATE_DATE, 12) if p2 else None
        if p2 and d2 and d2[:6] != b"\x00" * 6:
            self.mem.write_bytes(p2 + OFF_GMAP_STATE_DATE, raw)
        if self.gmap_lock_snapshot is not None:
            _, _, _, old_d2, old_v2 = self.gmap_lock_snapshot
            new_d2 = raw if (p2 and d2 and d2[:6] != b"\x00" * 6) else old_d2
            self.gmap_lock_snapshot = (p1, p2, raw, new_d2, old_v2)
        for var, val in zip(self.date_vars, new_vals):
            var.set(str(val))
        self._refresh_gmap_date_label()
        return True

    def _shift_gmap_date(self, hours: int = 0, days: int = 0):
        info = self._read_gmap_dates()
        if not info:
            messagebox.showwarning("提示", "未检测到运行中的 fefw.exe 或尚未加载存档日期。")
            return
        _, _, cur, _ = info
        try:
            dt = datetime(*cur) + timedelta(days=days, hours=hours)
        except ValueError as e:
            messagebox.showerror("错误", f"当前日期格式无效，无法计算偏移：{e}")
            return
        self._write_gmap_date((dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second))

    def _fill_date_inputs_from_current(self):
        info = self._read_gmap_dates()
        if not info:
            messagebox.showwarning("提示", "未检测到运行中的 fefw.exe 或尚未加载存档日期。")
            return
        _, _, cur, _ = info
        for var, val in zip(self.date_vars, cur):
            var.set(str(val))

    def _apply_custom_gmap_date(self):
        try:
            vals = tuple(int(v.get().strip()) for v in self.date_vars)
            dt = datetime(*vals)
        except ValueError:
            messagebox.showerror("错误", "请输入合法的年月日时分秒整数。")
            return
        self._write_gmap_date((dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second))

    def _lookup_param_entry(self, buckets: int, bucket_count: int, key_hash: int):
        idx = key_hash % bucket_count
        bucket_node = self.mem.read_u64(buckets + idx * 8)
        if not bucket_node:
            return None
        node = self.mem.read_u64(bucket_node)
        steps = 0
        while node and steps < 64:
            raw = self.mem.read_bytes(node, 0x20)
            if not raw:
                return None
            nxt, node_hash, cur_key, entry = struct.unpack("<QQQQ", raw)
            if node_hash == key_hash:
                if cur_key == key_hash and entry:
                    return node, entry
            elif (node_hash % bucket_count) != idx:
                return None
            node = nxt
            steps += 1
        return None

    def _find_gmap_move_entry(self):
        mgr = self.mem.read_u64(MAIN_BASE + OFF_GMAP_PARAM_MGR)
        if not mgr:
            return None
        table = self.mem.read_u64(mgr + OFF_GMAP_PARAM_TABLE)
        if not table:
            return None
        hdr = self.mem.read_bytes(table + 0x08, 0x20)
        if not hdr:
            return None
        buckets, bucket_count, _, size = struct.unpack("<QQQQ", hdr)
        if not buckets or not bucket_count or not size:
            return None
        return self._lookup_param_entry(buckets, bucket_count, self.gmap_move_hash)

    def _unlock_recall_categories(self, title: str, cats):
        if not self.mem.attach("fefw.exe"):
            messagebox.showwarning("未连接", "未检测到 fefw.exe，请先启动游戏。")
            return
        mgr = self.mem.read_u64(MAIN_BASE + OFF_GMAP_PARAM_MGR)
        table = self.mem.read_u64(mgr + OFF_GMAP_PARAM_TABLE) if mgr else None
        hdr = self.mem.read_bytes(table + 0x08, 0x20) if table else None
        if not hdr:
            messagebox.showwarning("未就绪", "变量表尚未加载，请先进入游戏加载存档后再试。")
            return
        buckets, bucket_count, _, size = struct.unpack("<QQQQ", hdr)
        if not buckets or not bucket_count or not size:
            messagebox.showwarning("未就绪", "变量表为空，请先加载存档后再试。")
            return

        total_items = 0
        newly_unlocked = 0
        already_unlocked = 0
        missing = 0

        for cat in cats:
            vec_raw = self.mem.read_bytes(MAIN_BASE + OFF_RECALL_CATEGORY_TABLE + cat * 0x18, 16)
            if not vec_raw:
                continue
            beg, end = struct.unpack("<QQ", vec_raw)
            if not beg or end <= beg or (end - beg) > 0x100000:
                continue
            ptrs_raw = self.mem.read_bytes(beg, end - beg)
            if not ptrs_raw:
                continue
            for (rc,) in struct.iter_unpack("<Q", ptrs_raw):
                if not rc:
                    continue
                total_items += 1
                lb_vec = self.mem.read_bytes(rc + 0x60, 16)
                if not lb_vec:
                    continue
                lb_beg, lb_end = struct.unpack("<QQ", lb_vec)
                if not lb_beg or lb_end <= lb_beg or (lb_end - lb_beg) > 0x10000:
                    continue
                lb_ptrs = self.mem.read_bytes(lb_beg, lb_end - lb_beg)
                if not lb_ptrs:
                    continue
                for (lb,) in struct.iter_unpack("<Q", lb_ptrs):
                    if not lb:
                        continue
                    key_hash = self.mem.read_u64(lb + 0x10)
                    if not key_hash:
                        continue
                    found = self._lookup_param_entry(buckets, bucket_count, key_hash)
                    if not found:
                        missing += 1
                        continue
                    _, entry = found
                    cur = self.mem.read_u32(entry + 0x20)
                    if cur is None:
                        continue
                    if cur == 0:
                        if self.mem.write_u32(entry + 0x20, RECALL_UNLOCK_VAL):
                            newly_unlocked += 1
                    else:
                        already_unlocked += 1

        msg = (
            f"{title}处理完成（共 {total_items} 项）：\n"
            f"- 本次新解锁：{newly_unlocked} 个标签\n"
            f"- 原已解锁：{already_unlocked} 个标签"
        )
        if missing:
            msg += f"\n- 未在变量表找到：{missing} 个"
        msg += "\n\n提示：在游戏内保存一次存档即可持久生效。"
        messagebox.showinfo("解锁完成", msg)

    def _on_toggle_gmap_move(self):
        if not self.var_gmap_move_10.get() and self.mem.attach("fefw.exe"):
            found = self.gmap_move_entry or self._find_gmap_move_entry()
            if found:
                node, entry = found
                if self.mem.read_u64(node + 0x10) == self.gmap_move_hash:
                    self.mem.write_u32(entry + 0x20, GMAP_MOVE_DEFAULT)

    def _apply_gmap_move(self):
        if not self.var_gmap_move_10.get():
            return
        found = self.gmap_move_entry
        if not found or self.mem.read_u64(found[0] + 0x10) != self.gmap_move_hash:
            found = self._find_gmap_move_entry()
            self.gmap_move_entry = found
        if not found:
            return
        _, entry = found
        cur = self.mem.read_u32(entry + 0x20)
        if cur is not None and cur != GMAP_MOVE_CUSTOM:
            self.mem.write_u32(entry + 0x20, GMAP_MOVE_CUSTOM)

    def _lock_divine_sand(self):
        if not self.var_lock_divine_sand.get():
            return
        mgr = self.mem.read_u64(MAIN_BASE + OFF_GMAP_PARAM_MGR)
        if not mgr:
            return
        sub = self.mem.read_u64(mgr + OFF_DIVINE_SAND_PTR)
        if not sub:
            return
        cur = self.mem.read_u32(sub + OFF_DIVINE_SAND_VAL)
        if cur is not None and cur <= 10000 and cur != DIVINE_SAND_LOCK_VAL:
            self.mem.write_u32(sub + OFF_DIVINE_SAND_VAL, DIVINE_SAND_LOCK_VAL)

    def _freeze_gmap_turn(self):
        if not self.var_freeze_gmap_turn.get():
            return
        p1 = self.mem.read_u64(MAIN_BASE + OFF_GMAP_DATE_MGR)
        p2 = self.mem.read_u64(MAIN_BASE + OFF_GMAP_STATE_MGR)
        if not p1 or not p2:
            return
        d1 = self.mem.read_bytes(p1 + OFF_GMAP_DATE_CUR, 12)
        d2 = self.mem.read_bytes(p2 + OFF_GMAP_STATE_DATE, 12)
        v2 = self.mem.read_bytes(p2 + OFF_GMAP_STATE_VAL, 4)
        if not d1 or not d2 or not v2 or d1[:6] == b"\x00" * 6:
            return
        if (
            self.gmap_lock_snapshot is None
            or self.gmap_lock_snapshot[0] != p1
            or self.gmap_lock_snapshot[1] != p2
        ):
            self.gmap_lock_snapshot = (p1, p2, d1, d2, v2)
            return
        _, _, lock_d1, lock_d2, lock_v2 = self.gmap_lock_snapshot
        if d1 != lock_d1:
            self.mem.write_bytes(p1 + OFF_GMAP_DATE_CUR, lock_d1)
        if d2 != lock_d2:
            self.mem.write_bytes(p2 + OFF_GMAP_STATE_DATE, lock_d2)
        if v2 != lock_v2:
            self.mem.write_bytes(p2 + OFF_GMAP_STATE_VAL, lock_v2)

    def _refresh_all_actions(self):
        units = self._get_units_base()
        if not units:
            return
        n = 0
        for _, unit, _, kind, block in self._iter_valid_units(units):
            if kind == FORCE_PLAYER:
                flags = struct.unpack("<I", block[0x18:0x1C])[0]
                if flags & 0x01000001:
                    self.mem.write_bytes(unit + OFF_UNIT_FLAGS, struct.pack("<I", flags & ~0x01000001))
                    n += 1
        messagebox.showinfo("完成", f"已刷新 {n} 名我方出战角色的行动状态。")

    def _get_units_base(self):
        if not self.mem.attach("fefw.exe"):
            return None
        mgr = self.mem.read_u64(MAIN_BASE + OFF_UNIT_MANAGER)
        return self.mem.read_u64(mgr + 0x38) if mgr else None

    def _iter_valid_units(self, units: int):
        force_cache = {}
        for i in range(UNIT_COUNT):
            unit = units + i * UNIT_STRIDE
            block = self.mem.read_bytes(unit + 0x188, 0x74)
            if not block:
                continue
            person = struct.unpack("<Q", block[0:8])[0]
            force = struct.unpack("<Q", block[0x30:0x38])[0]
            if not person or not force:
                continue
            kind = force_cache.get(force)
            if kind is None:
                kind = self.mem.read_u8(force + OFF_FORCE_KIND)
                if kind is None:
                    continue
                force_cache[force] = kind
            yield i, unit, person, kind, block

    def _boost_unit_stats(self, unit: int, delta: int):
        raw = self.mem.read_bytes(unit + OFF_UNIT_STATS, 18)
        if not raw:
            return False
        vals = list(struct.unpack("<9h", raw))
        new_vals = [min(99, max(0, v + delta)) for v in vals]
        return self.mem.write_bytes(unit + OFF_UNIT_STATS, struct.pack("<9h", *new_vals))

    def _max_unit_mastery(self, unit: int):
        raw = struct.pack("<13H", *([MASTERY_CAP] * 13))
        return self.mem.write_bytes(unit + OFF_UNIT_MASTERY, raw)

    def _boost_all_stats(self):
        units = self._get_units_base()
        if not units:
            return
        n = 0
        for _, unit, _, kind, _ in self._iter_valid_units(units):
            if kind in (FORCE_PLAYER, FORCE_RESERVE):
                if self._boost_unit_stats(unit, 10):
                    n += 1
        messagebox.showinfo("完成", f"已为 {n} 名我方角色全属性 +10（上限 99）。")

    def _max_all_mastery(self):
        units = self._get_units_base()
        if not units:
            return
        n = 0
        for _, unit, _, kind, _ in self._iter_valid_units(units):
            if kind in (FORCE_PLAYER, FORCE_RESERVE):
                if self._max_unit_mastery(unit):
                    n += 1
        messagebox.showinfo("完成", f"已将 {n} 名我方角色的武器/魔法/兵种熟练度拉满（2560）。")

    def _set_all_exp99(self):
        units = self._get_units_base()
        if not units:
            return
        n = 0
        for _, unit, _, kind, block in self._iter_valid_units(units):
            if kind in (FORCE_PLAYER, FORCE_RESERVE):
                lv = block[0x6A]
                if 1 <= lv < 99:
                    if self.mem.write_u32(unit + OFF_UNIT_EXP, lv * 100 - 1):
                        n += 1
        messagebox.showinfo("完成", f"已将 {n} 名我方角色 EXP 设为 99。")

    def _selected_unit_addr(self):
        sel = self.tree.selection()
        if not sel:
            return None
        try:
            idx = int(sel[0])
            return self.visible_units[idx][0]
        except Exception:
            return None

    def _on_select_unit(self, _event=None):
        unit = self._selected_unit_addr()
        if not unit:
            return
        raw = self.mem.read_bytes(unit + OFF_UNIT_STATS, 18)
        if not raw:
            return
        vals = struct.unpack("<9h", raw)
        text = "  ".join(f"{name}:{val}" for name, val in zip(STAT_NAMES, vals))
        self.lbl_detail.config(text=text)

    def _boost_selected_stats(self):
        unit = self._selected_unit_addr()
        if unit and self._boost_unit_stats(unit, 5):
            self._on_select_unit()

    def _max_selected_mastery(self):
        unit = self._selected_unit_addr()
        if unit:
            self._max_unit_mastery(unit)

    def _get_person_name(self, person_ptr: int) -> str:
        cached = self.name_cache.get(person_ptr)
        if cached is not None:
            return cached
        name_ptr = self.mem.read_u64(person_ptr + 8)
        if not name_ptr:
            return "?"
        raw = self.mem.read_bytes(name_ptr, 48)
        if not raw:
            return "?"
        name = raw.split(b"\x00", 1)[0].decode("utf-8", "replace")
        self.name_cache[person_ptr] = name
        return name

    def _get_item_kind(self, rows: int, row_count: int, item_id: int):
        if item_id in self.item_kind_cache:
            return self.item_kind_cache[item_id]
        if not rows or item_id >= row_count:
            return None
        row_ptr = self.mem.read_u64(rows + item_id * 8)
        if not row_ptr:
            return None
        kind = self.mem.read_u8(row_ptr + 0x48)
        if kind is not None:
            self.item_kind_cache[item_id] = kind
        return kind

    def _refill_inventory(self, unit: int, index: int, hp: int, rows: int, row_count: int):
        inv = unit + OFF_UNIT_HP
        header = self.mem.read_u32(inv - 4)
        level = self.mem.read_u32(inv + 4)
        if header is None or level is None:
            return
        if (header >> 16) != index + 1 or (header & 0xFFFF) > 32:
            return
        if hp == 0 or (level & 0xFFFF) != 0 or (level >> 16) == 0:
            return

        do_weapons = self.var_inf_weapons.get()
        do_medicine = self.var_inf_medicine.get()
        do_magic = self.var_inf_magic.get()

        if do_weapons or do_medicine:
            for k in range(6):
                slot = inv + 0x150 + k * 8
                data = self.mem.read_bytes(slot, 4)
                if not data:
                    continue
                item_id, used = struct.unpack("<HB", data[:3])
                if not item_id or not used:
                    continue
                kind = self._get_item_kind(rows, row_count, item_id)
                if kind is None:
                    continue
                is_med = kind == 14 and ((641 <= item_id <= 644) or (647 <= item_id <= 649))
                is_wpn = kind <= 4
                if (do_medicine and is_med) or (do_weapons and is_wpn):
                    self.mem.write_u8(slot + 2, 0)

        if do_magic:
            for k in range(9):
                slot = inv + 0x180 + k * 8
                data = self.mem.read_bytes(slot, 4)
                if not data:
                    continue
                item_id, used = struct.unpack("<HB", data[:3])
                if not item_id or not used:
                    continue
                kind = self._get_item_kind(rows, row_count, item_id)
                if kind in (5, 6):
                    self.mem.write_u8(slot + 2, 0)

    def _tick(self):
        try:
            self._process_frame()
        except Exception:
            pass
        self.root.after(40, self._tick)

    def _resolve_recall_ctrl(self):
        if not self.mem.pid:
            self.recall_ctrl_addr = None
            self.recall_ctrl_pid = None
            return None
        if self.recall_ctrl_pid == self.mem.pid and self.recall_ctrl_addr:
            magic = self.mem.read_u32(self.recall_ctrl_addr)
            if magic == RECALL_CTRL_MAGIC:
                return self.recall_ctrl_addr
        info = find_module_info(self.mem.pid, RECALL_CTRL_DLL)
        if not info:
            self.recall_ctrl_addr = None
            self.recall_ctrl_pid = self.mem.pid
            return None
        base, dll_path = info
        rva = read_pe_export_rva(dll_path, "g_recall_ctrl")
        if rva is None:
            self.recall_ctrl_addr = None
            self.recall_ctrl_pid = self.mem.pid
            return None
        addr = base + rva
        if self.mem.read_u32(addr) == RECALL_CTRL_MAGIC:
            self.recall_ctrl_addr = addr
            self.recall_ctrl_pid = self.mem.pid
            return addr
        return None

    def _sync_recall_ctrl(self):
        addr = self._resolve_recall_ctrl()
        if not addr:
            self.lbl_recall_ctrl.config(text="未加载 Hook DLL（需在启动器启用并 Build）", foreground="#b00020")
            return
        want = int(self.var_recall_gender.get())
        cur = self.mem.read_u32(addr + 0x0C)
        if cur != want:
            self.mem.write_u32(addr + 0x0C, want)

        ver = self.mem.read_u32(addr + 0x04) or 1
        if ver >= 2:
            items = list(self.recall_flag_overrides.items())[:64]
            buf = bytearray(len(items) * 16)
            for idx, (fname, fval) in enumerate(items):
                struct.pack_into("<QII", buf, idx * 16, fnv1_hash64(fname), int(fval) & 1, 1)
            if buf:
                self.mem.write_bytes(addr + 0x20, bytes(buf))
            self.mem.write_u32(addr + 0x18, len(items))

        in_recall = self.mem.read_u32(addr + 0x10) or 0
        ov_cnt = len(self.recall_flag_overrides)
        suffix = f" | 覆盖{ov_cnt}项" if ov_cnt else ""
        if in_recall:
            self.lbl_recall_ctrl.config(text=f"Hook 已生效（回放中{suffix}）", foreground="#137333")
        else:
            self.lbl_recall_ctrl.config(text=f"Hook 已就绪（待机{suffix}）", foreground="#0b5394")

    def _open_part3_recall_window(self):
        if self.part3_win and self.part3_win.winfo_exists():
            self.part3_win.lift()
            return
        if self.part3_events_cache is None:
            self.part3_events_cache = load_part3_recall_events()
        events = self.part3_events_cache
        if not events:
            messagebox.showwarning("未找到数据", "未能读取 GameData/Recall.bin，请确认 romfs 路径。")
            return

        win = tk.Toplevel(self.root)
        win.title("第三部事件鉴赏细节控制")
        win.geometry("760x540")
        win.resizable(True, True)
        self.part3_win = win

        main_pane = ttk.PanedWindow(win, orient="horizontal")
        main_pane.pack(fill="both", expand=True, padx=10, pady=10)

        left = ttk.Frame(main_pane, width=250)
        right = ttk.Frame(main_pane)
        main_pane.add(left, weight=1)
        main_pane.add(right, weight=2)

        var_search = tk.StringVar()
        ent = ttk.Entry(left, textvariable=var_search)
        ent.pack(fill="x", pady=(0, 6))

        lb = tk.Listbox(left, exportselection=False)
        lb.pack(fill="both", expand=True)

        lbl_ev = ttk.Label(right, text="请选择左侧第三部事件", font=("Microsoft YaHei UI", 10, "bold"))
        lbl_ev.pack(anchor="w", pady=(0, 6))

        canvas = tk.Canvas(right, highlightthickness=0)
        sb = ttk.Scrollbar(right, orient="vertical", command=canvas.yview)
        flags_frame = ttk.Frame(canvas)
        flags_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=flags_frame, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="top", fill="both", expand=True)
        sb.place(relx=1.0, rely=0.0, relheight=0.88, anchor="ne")

        btn_bar = ttk.Frame(right)
        btn_bar.pack(fill="x", pady=(8, 0))

        filtered_events = list(events)
        flag_vars = {}

        def refresh_list(*_):
            q = var_search.get().strip().lower()
            lb.delete(0, "end")
            filtered_events.clear()
            for ev in events:
                label = f"{ev['id']}  {ev['title']}"
                if ev.get("sub_title"):
                    label += f" ({ev['sub_title']})"
                if not q or q in label.lower():
                    filtered_events.append(ev)
                    lb.insert("end", label)

        def apply_and_sync():
            for fname, v in flag_vars.items():
                val = v.get()
                if val < 0:
                    self.recall_flag_overrides.pop(fname, None)
                else:
                    self.recall_flag_overrides[fname] = val
            self._sync_recall_ctrl()

        def render_event(_=None):
            sel = lb.curselection()
            if not sel:
                return
            ev = filtered_events[sel[0]]
            lbl_ev.config(text=f"{ev['id']} - {ev['title']}")
            for w in flags_frame.winfo_children():
                w.destroy()
            flag_vars.clear()
            flags = ev["flags"]
            if not flags:
                ttk.Label(flags_frame, text="该条目没有可切换的保存/条件旗标。").pack(anchor="w", padx=6, pady=6)
                return
            for r, fname in enumerate(flags):
                cur_val = self.recall_flag_overrides.get(fname, -1)
                v = tk.IntVar(value=cur_val)
                flag_vars[fname] = v
                row = ttk.Frame(flags_frame)
                row.pack(fill="x", pady=2, padx=4)
                ttk.Label(row, text=format_recall_flag_cn(fname), width=36, anchor="w").pack(side="left")
                ttk.Radiobutton(row, text="默认", variable=v, value=-1, command=apply_and_sync).pack(side="left", padx=2)
                ttk.Radiobutton(row, text="开启", variable=v, value=1, command=apply_and_sync).pack(side="left", padx=2)
                ttk.Radiobutton(row, text="关闭", variable=v, value=0, command=apply_and_sync).pack(side="left", padx=2)

        def set_current_all(val: int):
            for fname, v in flag_vars.items():
                v.set(val)
            apply_and_sync()

        def clear_all_overrides():
            self.recall_flag_overrides.clear()
            for v in flag_vars.values():
                v.set(-1)
            self._sync_recall_ctrl()

        ttk.Button(btn_bar, text="本页全开启", command=lambda: set_current_all(1)).pack(side="left", padx=(0, 6))
        ttk.Button(btn_bar, text="本页全默认", command=lambda: set_current_all(-1)).pack(side="left", padx=(0, 6))
        ttk.Button(btn_bar, text="清空全部覆盖", command=clear_all_overrides).pack(side="right")

        var_search.trace_add("write", refresh_list)
        lb.bind("<<ListboxSelect>>", render_event)
        refresh_list()
        if filtered_events:
            lb.selection_set(0)
            render_event()

    def _process_frame(self):
        if not self.mem.attach("fefw.exe"):
            self.recall_ctrl_addr = None
            self.recall_ctrl_pid = None
            self.lbl_status.config(text="未检测到 fefw.exe（请先启动游戏）", foreground="#b00020")
            self.lbl_counts.config(text="我方(出战): -   我方(营地): -   敌方: -   友军: -")
            self.lbl_gmap_date.config(text="当前日期: -   |   截止日期: -")
            self.lbl_recall_ctrl.config(text="Hook 未连接", foreground="#666666")
            return

        self._sync_recall_ctrl()

        mgr = self.mem.read_u64(MAIN_BASE + OFF_UNIT_MANAGER)
        units = self.mem.read_u64(mgr + 0x38) if mgr else None
        if not units:
            self.lbl_status.config(text=f"已连接 fefw.exe (PID: {self.mem.pid}) - 等待加载存档", foreground="#0b5394")
            return

        if self.last_units_ptr != units:
            self.peak_hp.clear()
            self.gmap_lock_snapshot = None
            self.gmap_move_entry = None
            self.last_units_ptr = units

        self._freeze_gmap_turn()
        self._apply_gmap_move()
        self._lock_divine_sand()
        self._refresh_gmap_date_label()

        self.lbl_status.config(text=f"已连接 fefw.exe (PID: {self.mem.pid}) - 实时监控中", foreground="#137333")

        rows = 0
        row_count = 0
        if self.var_inf_weapons.get() or self.var_inf_magic.get() or self.var_inf_medicine.get():
            item_table = self.mem.read_u64(MAIN_BASE + OFF_ITEM_TABLE)
            if item_table:
                r0 = self.mem.read_u64(item_table + 0x40) or 0
                r1 = self.mem.read_u64(item_table + 0x48) or 0
                if r0 and r1 > r0 and (r1 - r0) <= 65536 * 8:
                    rows = r0
                    row_count = (r1 - r0) // 8

        counts = {FORCE_PLAYER: 0, FORCE_RESERVE: 0, FORCE_ENEMY: 0, FORCE_ALLY: 0}
        preview_rows = []
        new_visible_units = []

        god_player = self.var_god_player.get()
        god_ally = self.var_god_ally.get()
        ohk = self.var_ohk.get()
        weaken_enemy = self.var_weaken_enemy.get()
        inf_action = self.var_inf_action.get()
        lock_exp = self.var_lock_exp.get()
        any_inf = self.var_inf_weapons.get() or self.var_inf_magic.get() or self.var_inf_medicine.get()

        for i, unit, person, kind, block in self._iter_valid_units(units):
            hp = struct.unpack("<H", block[0x64:0x66])[0]
            lv = block[0x6A]
            total_exp = struct.unpack("<I", block[0x70:0x74])[0]
            exp = max(0, total_exp - max(0, lv - 1) * 100)

            if kind in counts:
                counts[kind] += 1

            key = (unit, person)
            if kind in (FORCE_PLAYER, FORCE_ALLY):
                if hp > 0:
                    prev_peak = self.peak_hp.get(key, 0)
                    if hp > prev_peak:
                        self.peak_hp[key] = hp
                        prev_peak = hp
                    if ((kind == FORCE_PLAYER and god_player) or (kind == FORCE_ALLY and god_ally)) and hp < prev_peak:
                        self.mem.write_u16(unit + OFF_UNIT_HP, prev_peak)
                        hp = prev_peak

            if kind == FORCE_PLAYER and inf_action:
                flags = struct.unpack("<I", block[0x18:0x1C])[0]
                if flags & 0x00000001:
                    self.mem.write_bytes(unit + OFF_UNIT_FLAGS, struct.pack("<I", flags & ~0x01000001))

            if kind in (FORCE_PLAYER, FORCE_RESERVE) and lock_exp and 1 <= lv < 99:
                target_total = lv * 100 - 1
                if total_exp < target_total:
                    self.mem.write_u32(unit + OFF_UNIT_EXP, target_total)
                    exp = 99

            if kind == FORCE_ENEMY:
                if ohk and hp > 1:
                    self.mem.write_u16(unit + OFF_UNIT_HP, 1)
                    hp = 1
                if weaken_enemy and any(block[0x4C:0x5E]):
                    self.mem.write_bytes(unit + OFF_UNIT_STATS, b"\x00" * 18)

            if any_inf and ((1 << kind) & 0xF1) and kind < 8:
                self._refill_inventory(unit, i, hp, rows, row_count)

            if kind in (FORCE_PLAYER, FORCE_RESERVE, FORCE_ENEMY, FORCE_ALLY) and len(preview_rows) < 40:
                label = {
                    FORCE_PLAYER: "我方(出战)",
                    FORCE_RESERVE: "我方(营地)",
                    FORCE_ENEMY: "敌方",
                    FORCE_ALLY: "友军",
                }[kind]
                peak_str = str(self.peak_hp.get(key, "-")) if kind in (FORCE_PLAYER, FORCE_ALLY) else "-"
                preview_rows.append((label, self._get_person_name(person), lv, exp, hp, peak_str))
                new_visible_units.append((unit, self._get_person_name(person), kind))

        now = time.monotonic()
        if now - self.last_ui_refresh >= 0.4:
            self.last_ui_refresh = now
            self.lbl_counts.config(
                text=f"我方(出战): {counts[FORCE_PLAYER]}   我方(营地): {counts[FORCE_RESERVE]}   敌方: {counts[FORCE_ENEMY]}   友军: {counts[FORCE_ALLY]}"
            )
            sel = self.tree.selection()
            sel_id = sel[0] if sel else None
            self.visible_units = new_visible_units
            self.tree.delete(*self.tree.get_children())
            for idx, row in enumerate(preview_rows):
                self.tree.insert("", "end", iid=str(idx), values=row)
            if sel_id is not None and sel_id.isdigit() and int(sel_id) < len(preview_rows):
                self.tree.selection_set(sel_id)
                self._on_select_unit()

    def _on_close(self):
        self.mem.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    FEFWTrainerApp(root)
    root.mainloop()

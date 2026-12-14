# -*- coding: utf-8 -*-
"""
FEFW (Fire Emblem: Fortune's Weave / 火焰纹章：万紫千红) 实时内存修改器
适配 fefw-recomp (fefw.exe, update 131072)，无需重启游戏即可直接附加运行中的进程。
"""

import ctypes
import ctypes.wintypes as wt
from datetime import datetime, timedelta
import json
import os
import struct
import sys
import time
import tkinter as tk
from tkinter import ttk, messagebox

from custom_encounter_menu import (
    CTRL_MAGIC as CE_CTRL_MAGIC,
    CTRL_SIZE_V1 as CE_CTRL_SIZE_V1,
    CustomEncounterPanel,
    load_job_names as ce_load_job_names,
    load_persons as ce_load_persons,
    pack_ctrl as ce_pack_ctrl,
    unpack_ctrl_v1 as ce_unpack_ctrl_v1,
)
from i18n import (
    LABEL_BY_LANG,
    LANG_LABELS,
    RELIANCE_AFFINITY_I18N,
    RELIANCE_RANK_I18N,
    STAT_NAMES_I18N,
    detect_windows_ui_language,
    tr,
)

# Windows API constants
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_VM_OPERATION = 0x0008
PROCESS_QUERY_INFORMATION = 0x0400
TH32CS_SNAPPROCESS = 0x00000002
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
RECALL_CTRL_DLL = "fefw_trainer_mods.dll"
RECALL_CTRL_MAGIC = 0x43474546  # 'FEGC'
GMAP_NO_ENCOUNT_DLL = "fefw_trainer_mods.dll"
GMAP_NO_ENCOUNT_MAGIC = 0x454E4D47  # 'GMNE'
GMAP_ENEMY_SPAWN_DLL = "fefw_trainer_mods.dll"
GMAP_ENEMY_SPAWN_MAGIC = 0x53454D47  # 'GMES'
EXP_MASTERY_MULT_DLL = "fefw_trainer_mods.dll"
EXP_MASTERY_MULT_MAGIC = 0x544D4D45  # 'EMMT'
LEVEL_UP_CTRL_DLL = "fefw_trainer_mods.dll"
LEVEL_UP_CTRL_MAGIC = 0x4352554C  # 'LURC'
CUSTOM_ENCOUNT_DLL = "fefw_trainer_mods.dll"
CUSTOM_ENCOUNT_EXPORT = "g_custom_encount_ctrl"
UNIT_RECRUIT_DLL = "fefw_trainer_mods.dll"
UNIT_RECRUIT_MAGIC = 0x54435255  # 'URCT'
CLASS_EXAM_PASS_DLL = "fefw_trainer_mods.dll"
CLASS_EXAM_PASS_MAGIC = 0x53504543  # 'CEPS'

# Guest memory offsets (from fefw-recomp / CoreMods)
MAIN_BASE = 0x7100000000
OFF_UNIT_MANAGER = 0x220A350
OFF_ITEM_TABLE = 0x22099F8
OFF_SHOP_FILE = 0x220A058
DAGZION_ITEM_SHOP_NAME = "帝都ダグシオン_道具屋"
DAGZION_WEAPON_SHOP_NAME = "帝都ダグシオン_武器屋"
OFF_GMAP_DATE_MGR = 0x222E310
OFF_GMAP_STATE_MGR = 0x22316C8
OFF_GMAP_PARAM_MGR = 0x220AB10
OFF_GMAP_PARAM_TABLE = 0x30
OFF_GMAP_TROOP_MGR = 0x2209728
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
GMAP_RESONANCE_PARAMS = (
    ("Gmap_刃鳴り_パワー_消費量", 0, 50),
    ("Gmap_刃鳴り_敵配置_配置率", 100, 50),
    ("Gmap_刃鳴り_敵配置_間隔", 1, 3),
)
OFF_DIVINE_SAND_PTR = 0xA0
OFF_DIVINE_SAND_VAL = 0x68    # uint32_t
DIVINE_SAND_LOCK_VAL = 100
OFF_GOLD_VAL = 0x48           # uint32_t in *(MAIN_BASE + OFF_GMAP_PARAM_MGR)
GOLD_MAX = 9999999
OFF_HONOR_VAL = 0x4C          # uint32_t HonorExp in *(MAIN_BASE + OFF_GMAP_PARAM_MGR)
HONOR_MAX = 999999
OFF_FRAGMENT_VAL = 0x50       # uint32_t Causal Fragment / Karma Shards in *(MAIN_BASE + OFF_GMAP_PARAM_MGR)
FRAGMENT_MAX = 99999

OFF_RELIANCE_IMPL_PTR = 0x80      # GameReliance::Impl* in *(MAIN_BASE + OFF_GMAP_PARAM_MGR)
OFF_RELIANCE_DATA_BEGIN = 0x08    # GameReliance::Impl::Data*
OFF_RELIANCE_DATA_END = 0x10      # GameReliance::Impl::Data*
RELIANCE_DATA_STRIDE = 0x38
OFF_RELIANCE_AFFINITY = 0x0A      # uint8_t (1..4)
OFF_RELIANCE_RANK = 0x0B          # uint8_t (0..4)
OFF_RELIANCE_SCORE = 0x0C         # uint16_t
OFF_RELIANCE_BONUS_SCORE = 0x0E   # uint16_t
OFF_RELIANCE_PERSON_A = 0x18      # PersonData*
OFF_RELIANCE_PERSON_B = 0x20      # PersonData*
OFF_PERSON_RELIANCE_ALIAS = 0x110 # PersonData* canonical reliance person

OFF_RIDE_TABLE = 0x22099E8        # RideTable* (+0x40 -> RideData*[])
OFF_RIDE_POOL_PTR = 0x22343F8     # -> +0x08 -> +0x78 -> UnitRide[200]
RIDE_POOL_COUNT = 200
UNIT_RIDE_STRIDE = 0x40
OFF_UNIT_RIDE = 0x758             # Embedded UnitRide on Unit
OFF_RIDE_ID = 0x00                # uint8_t (0 = empty)
OFF_RIDE_BOND_TREE = 0x10         # std::map<uint8_t person_id, int32_t exp>
OFF_RIDE_NODE_LEFT = 0x00         # uint64_t
OFF_RIDE_NODE_RIGHT = 0x08        # uint64_t
OFF_RIDE_NODE_PERSON_ID = 0x1A    # uint8_t (PersonData + 0x30)
OFF_RIDE_NODE_EXP = 0x1C          # int32_t
OFF_PERSON_ID_BYTE = 0x30         # uint8_t
RIDE_BOND_THRESHOLDS = (0, 20, 50, 90, 140)

RELIANCE_AFFINITY_NAMES = {
    0: "-",
    1: "普通",
    2: "微良",
    3: "良好",
    4: "最良",
}
RELIANCE_RANK_NAMES = {
    1: "无 (1)",
    2: "C (2)",
    3: "B (3)",
    4: "A (4)",
    5: "S (5)",
}

UNIT_STRIDE = 0x8B0
UNIT_COUNT = 250
OFF_UNIT_PERSON = 0x188
OFF_UNIT_JOB = 0x190            # JobData*
OFF_UNIT_JOB_ALT = 0x198        # JobData* (override / temp)
OFF_UNIT_FLAGS = 0x1A0          # uint32_t (bit 0 + bit 24: acted/wait)
OFF_UNIT_FORCE = 0x1B8
OFF_UNIT_GROWTH_ACC = 0x1C8     # int8_t[11]
OFF_UNIT_STATS = 0x1D4          # int16_t[9]
OFF_UNIT_HEADER = 0x1E8
OFF_UNIT_HP = 0x1EC             # uint16_t
OFF_UNIT_HP_PEAK_PAD = 0x1EE    # uint16_t
OFF_UNIT_LEVEL = 0x1F2          # uint8_t
OFF_UNIT_EXP = 0x1F8            # uint32_t (cumulative EXP: (lv - 1) * 100 + exp)
OFF_UNIT_MASTERY = 0x202        # uint16_t[13] (weapon/magic mastery EXP)
OFF_UNIT_WEAPON_RANK = 0x21C    # uint8_t[13] (weapon/magic rank 0..12)
OFF_UNIT_CLASS_MASTERY_BEGIN = 0x230  # uint16_t* (low 10 bits: class mastery EXP, high 6 bits: flags)
OFF_UNIT_CLASS_MASTERY_END = 0x238    # uint16_t*
OFF_UNIT_STAGE = 0x270          # uint8_t
OFF_WEAPON_RANK_TABLE = 0x2219A58     # std::vector<int32_t> (weapon rank thresholds)
OFF_FORCE_KIND = 0x10

OFF_PERSON_BASE_LV = 0x1BA      # uint8_t
OFF_PERSON_BASE_STATS = 0x1C2   # int16_t[9]
OFF_PERSON_STAGE_STATS = 0x1D8  # int16_t[9] per stage (stride 0x16)
OFF_PERSON_GROWTH = 0x21C       # uint16_t[9]
OFF_PERSON_CAPS = 0x232         # int16_t[9]

OFF_JOB_ALT_STATS = 0x120       # int16_t[9]
OFF_JOB_BASE_STATS = 0x136      # int16_t[9]
OFF_JOB_CAPS = 0x14C            # int16_t[9]
OFF_JOB_ALT_GROWTH = 0x162      # uint16_t[9]
OFF_JOB_GROWTH = 0x178          # int16_t[9]

FORCE_PLAYER = 0
FORCE_ENEMY = 1
FORCE_ALLY = 2
FORCE_OTHER = 3
FORCE_RESERVE = 4

MASTERY_CAP = 2560
WEAPON_RANK_MAX = 12
CLASS_MASTERY_EXP_MASK = 0x03FF
CLASS_MASTERY_FLAG_MASK = 0xFC00
STAT_NAMES = ("HP成长", "力", "魔", "技", "速", "幸", "耐物", "耐魔", "魅")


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
k32.VirtualAllocEx.argtypes = [wt.HANDLE, wt.LPVOID, ctypes.c_size_t, wt.DWORD, wt.DWORD]
k32.VirtualAllocEx.restype = wt.LPVOID
k32.VirtualFreeEx.argtypes = [wt.HANDLE, wt.LPVOID, ctypes.c_size_t, wt.DWORD]
k32.VirtualFreeEx.restype = wt.BOOL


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


CHAR_EN_MAP = {
    "カイ": "Cai",
    "ディートリヒ": "Dietrich",
    "セオドラ": "Theodora",
    "レダ": "Leda",
    "ベルトラン": "Bertrand",
    "タリムーン": "Talimoon",
    "オルヘル": "Olhel",
    "アナトリア": "Anatolia",
    "ティアラ": "Tiara",
    "エスメラルダ": "Esmeralda",
    "オリンピア": "Olympia",
    "クレオブロス": "Cleobulus",
    "ファビオ": "Fabio",
    "ボナパルテ": "Bonaparte",
    "ミュソン": "Myson",
    "コウカ": "Kouka",
    "トロイア": "Troia",
    "セントリオン": "Centurion",
    "ピーテル": "Pieter",
    "アウロラ": "Aurora",
}


def format_recall_flag(flag: str, lang: str = "zh") -> str:
    if lang == "ja":
        return flag
    cmap = CHAR_CN_MAP if lang == "zh" else CHAR_EN_MAP
    if flag.startswith("MS限定_第三部_現地_"):
        who = flag.removeprefix("MS限定_第三部_現地_")
        lbl = "在场" if lang == "zh" else "On-Site"
        return f"{lbl}: {cmap.get(who, who)}"
    if flag.startswith("MS限定_第三部_正式加入生存_"):
        who = flag.removeprefix("MS限定_第三部_正式加入生存_")
        lbl = "正式加入生存" if lang == "zh" else "Recruited & Alive"
        return f"{lbl}: {cmap.get(who, who)}"
    if flag.startswith("MS限定_加入生存_"):
        who = flag.removeprefix("MS限定_加入生存_")
        lbl = "加入生存" if lang == "zh" else "Joined & Alive"
        return f"{lbl}: {cmap.get(who, who)}"
    if flag.startswith("MS限定_第三部_拠点_"):
        who = flag.removeprefix("MS限定_第三部_拠点_")
        lbl = "据点在场" if lang == "zh" else "At Base"
        return f"{lbl}: {cmap.get(who, who)}"
    if flag.startswith("死亡_"):
        who = flag.removeprefix("死亡_")
        lbl = "角色死亡" if lang == "zh" else "Dead"
        return f"{lbl}: {cmap.get(who, who)}"
    if flag.startswith("MS限定_第三部_真焔将_"):
        return flag.removeprefix("MS限定_第三部_")
    return flag


def format_recall_flag_cn(flag: str) -> str:
    return format_recall_flag(flag, "zh")


def _find_romfs_file(*rel_parts):
    bases = []
    seen = set()

    def add_ancestors(start_dir: str, levels: int = 3):
        cur = os.path.abspath(start_dir)
        for _ in range(levels + 1):
            norm = os.path.normcase(cur)
            if norm not in seen:
                seen.add(norm)
                bases.append(cur)
            parent = os.path.dirname(cur)
            if not parent or parent == cur:
                break
            cur = parent

    if getattr(sys, "frozen", False):
        add_ancestors(os.path.dirname(os.path.abspath(sys.executable)), 3)
    add_ancestors(os.path.dirname(os.path.abspath(__file__)), 3)
    add_ancestors(os.getcwd(), 3)

    pid = find_process_pid("fefw.exe")
    if pid:
        mod = find_module_info(pid, "fefw.exe")
        if mod and mod[1]:
            add_ancestors(os.path.dirname(mod[1]), 2)

    for base in bases:
        candidates = [
            os.path.join(base, "nup_dump", "updates", "131072", "romfs", *rel_parts),
            os.path.join(base, "romfs", *rel_parts),
            os.path.join(base, *rel_parts),
        ]
        updates_dir = os.path.join(base, "nup_dump", "updates")
        if os.path.isdir(updates_dir):
            try:
                for entry in sorted(os.listdir(updates_dir), reverse=True):
                    if entry != "131072":
                        candidates.append(os.path.join(updates_dir, entry, "romfs", *rel_parts))
            except OSError:
                pass
        for cand in candidates:
            if os.path.isfile(cand):
                return cand
    return None


def _load_msbt_zst(msbt_path: str | None) -> dict[str, str]:
    if not msbt_path:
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


def _load_title_msbt_cn():
    return _load_msbt_zst(_find_romfs_file("Msg", "CNzh", "Title.msbt.zst"))


def _load_person_name_tables() -> dict[str, dict[str, str]]:
    """Load PID -> {'zh': ..., 'en': ..., 'ja': ...} from Person.bin + Person.msbt.zst."""
    bin_path = _find_romfs_file("GameData", "Person.bin")
    if not bin_path:
        return {}
    try:
        with open(bin_path, "rb") as f:
            data = f.read()
    except OSError:
        return {}

    p_none = data.find(b"PID_\xe7\x84\xa1\xe3\x81\x97\x00")
    if p_none < 0:
        return {}
    off_none = data.find(struct.pack("<Q", p_none - 0x20), 0x20)
    if off_none < 0:
        return {}

    cn_msbt = _load_msbt_zst(_find_romfs_file("Msg", "CNzh", "Person.msbt.zst"))
    en_msbt = _load_msbt_zst(
        _find_romfs_file("Msg", "USen", "Person.msbt.zst")
        or _find_romfs_file("Msg", "EUen", "Person.msbt.zst")
    )
    ja_msbt = _load_msbt_zst(_find_romfs_file("Msg", "JPja", "Person.msbt.zst"))

    file_sz = len(data)
    base = off_none - 0x28
    stride = 0x2C0

    def read_str(rel: int) -> str:
        if rel <= 0 or 0x20 + rel >= file_sz:
            return ""
        ed = data.find(b"\x00", 0x20 + rel)
        if ed < 0 or ed - (0x20 + rel) > 128:
            return ""
        return data[0x20 + rel:ed].decode("utf-8", "replace")

    tables: dict[str, dict[str, str]] = {}
    pos = base
    while pos + stride <= file_sz:
        pid = read_str(struct.unpack_from("<Q", data, pos + 0x28)[0])
        if not pid.startswith("PID_"):
            break
        if pid != "PID_無し":
            mpid = read_str(struct.unpack_from("<Q", data, pos + 0x40)[0])
            if mpid:
                tables[pid] = {
                    "zh": cn_msbt.get(mpid, ""),
                    "en": en_msbt.get(mpid, ""),
                    "ja": ja_msbt.get(mpid, ""),
                }
        pos += stride
    return tables


def _load_ride_name_tables():
    """Load MRID -> {'zh': ..., 'en': ..., 'ja': ...} from Ride.msbt.zst."""
    cn_msbt = _load_msbt_zst(_find_romfs_file("Msg", "CNzh", "Ride.msbt.zst"))
    en_msbt = _load_msbt_zst(
        _find_romfs_file("Msg", "USen", "Ride.msbt.zst")
        or _find_romfs_file("Msg", "EUen", "Ride.msbt.zst")
    )
    ja_msbt = _load_msbt_zst(_find_romfs_file("Msg", "JPja", "Ride.msbt.zst"))
    tables = {}
    for key in set(cn_msbt) | set(en_msbt) | set(ja_msbt):
        tables[key] = {
            "zh": cn_msbt.get(key, ""),
            "en": en_msbt.get(key, ""),
            "ja": ja_msbt.get(key, ""),
        }
    return tables


def _detect_ui_language() -> str:
    """Detect preferred UI language ('zh', 'ja', or 'en') purely from Windows UI locale."""
    return detect_windows_ui_language()


def load_part3_recall_events():
    bin_path = _find_romfs_file("GameData", "Recall.bin")
    if not bin_path:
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

    def write_u64(self, addr: int, val: int) -> bool:
        return self.write_bytes(addr, struct.pack("<Q", val & 0xFFFFFFFFFFFFFFFF))

    def write_u32(self, addr: int, val: int) -> bool:
        return self.write_bytes(addr, struct.pack("<I", val & 0xFFFFFFFF))

    def write_u16(self, addr: int, val: int) -> bool:
        return self.write_bytes(addr, struct.pack("<H", val & 0xFFFF))

    def write_u8(self, addr: int, val: int) -> bool:
        return self.write_bytes(addr, bytes([val & 0xFF]))

    def alloc_mem(self, size: int) -> int:
        if not self.handle or size <= 0:
            return 0
        # MEM_COMMIT | MEM_RESERVE = 0x3000, PAGE_READWRITE = 0x04
        return int(k32.VirtualAllocEx(self.handle, None, size, 0x3000, 0x04) or 0)

    def free_mem(self, addr: int) -> bool:
        if not self.handle or not addr:
            return False
        # MEM_RELEASE = 0x8000
        return bool(k32.VirtualFreeEx(self.handle, ctypes.c_void_p(addr), 0, 0x8000))


class TrainerCustomEncounterLink:
    """将 CustomEncounterPanel 接入主修改器共享的 ProcessMemory 与 PE 导出表解析。"""

    def __init__(self, mem: ProcessMemory):
        self.mem = mem
        self.ctrl_addr = 0
        self.ctrl_ver = 0

    @property
    def pid(self) -> int:
        return self.mem.pid or 0

    def close(self):
        self.ctrl_addr = 0
        self.ctrl_ver = 0

    def attach(self, lang: str = "zh") -> tuple[bool, str]:
        self.close()
        if not self.mem.attach("fefw.exe"):
            return False, "未找到运行中的 fefw.exe（请先启动游戏）"
        info = find_module_info(self.mem.pid, CUSTOM_ENCOUNT_DLL)
        if not info:
            return False, f"游戏已运行，但未加载 {CUSTOM_ENCOUNT_DLL}"
        base, dll_path = info
        rva = read_pe_export_rva(dll_path, CUSTOM_ENCOUNT_EXPORT)
        if rva is None:
            return False, f"未找到 {CUSTOM_ENCOUNT_EXPORT} 导出符号"
        addr = base + rva
        hdr = self.mem.read_bytes(addr, 12)
        if not hdr or len(hdr) < 12:
            return False, "读取 ControlBlock 内存失败"
        magic, ver, _sz = struct.unpack("<3I", hdr)
        if magic != CE_CTRL_MAGIC:
            return False, "ControlBlock 签名不匹配"
        self.ctrl_addr = addr
        self.ctrl_ver = ver
        if ver >= 2:
            return True, f"已连接 fefw.exe (PID={self.mem.pid}) v2(支持原配武器) @ {addr:#x}"
        return True, f"已连接 fefw.exe (PID={self.mem.pid}) v1(重启游戏后启用原配武器) @ {addr:#x}"

    def read_ctrl(self):
        if not self.ctrl_addr:
            return None
        return ce_unpack_ctrl_v1(self.mem.read_bytes(self.ctrl_addr, CE_CTRL_SIZE_V1))

    def write_ctrl(self, enabled: int, mode: int, trace: int, level_override: int, target_pid: str, target_iids: list[str] | None = None) -> bool:
        if not self.ctrl_addr:
            return False
        cur = self.read_ctrl()
        if not cur:
            return False
        raw = ce_pack_ctrl(
            self.ctrl_ver, enabled, mode, trace,
            cur["replace_count"], level_override, target_pid, target_iids,
        )
        return self.mem.write_bytes(self.ctrl_addr, raw)


class FEFWTrainerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self._i18n_widgets = []
        self.name_lang_labels = LANG_LABELS
        init_lang = _detect_ui_language()
        init_label = LABEL_BY_LANG.get(init_lang, "English")
        self.var_ui_lang = tk.StringVar(value=init_label)
        self.var_name_lang = tk.StringVar(value=init_label)

        self.root.title(self._t("app.title"))
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        init_w = min(840, max(640, screen_w - 80))
        init_h = min(820, max(540, screen_h - 80))
        self.root.geometry(f"{init_w}x{init_h}")
        self.root.minsize(480, 360)
        self.root.resizable(True, True)
        self._tab_canvases = {}

        self.mem = ProcessMemory()
        self.custom_encounter_link = TrainerCustomEncounterLink(self.mem)
        self.peak_hp = {}
        self.exp_lock_state = {}
        self.last_units_ptr = None
        self.gmap_lock_snapshot = None
        self.gmap_move_entry = None
        self.gmap_move_hash = fnv1_hash64(GMAP_MOVE_KEY)
        self.gmap_resonance_hashes = [(fnv1_hash64(k), custom_v, def_v) for k, custom_v, def_v in GMAP_RESONANCE_PARAMS]
        self.gmap_resonance_entries = {}
        self.item_kind_cache = {}
        self.name_cache = {}
        self.person_name_tables = _load_person_name_tables()
        self.ride_name_tables = _load_ride_name_tables()
        self.ride_data_cache = {}
        self.last_ui_refresh = 0.0
        self.visible_units = []  # [(unit_addr, name, kind)]
        self.last_preview_rows = []
        self.recall_ctrl_addr = None
        self.recall_ctrl_pid = None
        self.gmap_no_encount_ctrl_addr = None
        self.gmap_no_encount_ctrl_pid = None
        self.gmap_enemy_spawn_ctrl_addr = None
        self.gmap_enemy_spawn_ctrl_pid = None
        self.exp_mastery_ctrl_addr = None
        self.exp_mastery_ctrl_pid = None
        self.level_up_ctrl_addr = None
        self.level_up_ctrl_pid = None
        self.unit_recruit_ctrl_addr = None
        self.unit_recruit_ctrl_pid = None
        self.class_exam_pass_ctrl_addr = None
        self.class_exam_pass_ctrl_pid = None
        self.custom_shops = {}  # shop_name -> {pid, vec_addr, orig_vec, alloc}
        self.recall_flag_overrides = {}  # flag_name -> 0 or 1
        self.part3_events_cache = None
        self.part3_win = None
        self.support_win = None
        self.mount_bond_win = None
        self.stat_win = None
        self.recruit_win = None
        self.recruit_persons_cache = None
        self.recruit_jobs_cache = None
        self.recruit_backups = self._load_recruit_backups()
        self._support_on_unit_change = None
        self._mount_bond_on_unit_change = None
        self._stat_on_unit_change = None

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
        self.var_gmap_no_encount = tk.BooleanVar(value=False)
        self.var_gmap_free_resonance = tk.BooleanVar(value=False)
        self.var_anna_shop_all = tk.BooleanVar(value=False)
        self.var_class_exam_pass = tk.BooleanVar(value=False)
        self.var_gmap_spawn_mode = tk.StringVar(value=self._t("spawn.mode_near"))
        self.var_gmap_spawn_btype = tk.StringVar(value=self._t("spawn.btype_map"))
        self.var_gmap_spawn_count = tk.StringVar(value="3")
        self.var_gmap_spawn_level = tk.StringVar(value="0")
        self.var_mon_search = tk.StringVar(value="")
        self.var_mon_search.trace_add("write", lambda *_: setattr(self, "last_ui_refresh", 0.0))
        self.var_gmap_clear_count = tk.StringVar(value="3")
        self.var_lock_divine_sand = tk.BooleanVar(value=False)
        self.var_gold_input = tk.StringVar(value=str(GOLD_MAX))
        self.var_lock_gold = tk.BooleanVar(value=False)
        self.var_honor_input = tk.StringVar(value=str(HONOR_MAX))
        self.var_lock_honor = tk.BooleanVar(value=False)
        self.var_fragment_input = tk.StringVar(value=str(FRAGMENT_MAX))
        self.var_lock_fragment = tk.BooleanVar(value=False)
        self.var_recall_gender = tk.IntVar(value=0)
        self.var_exp_mult = tk.StringVar(value="1")
        self.var_class_mult = tk.StringVar(value="1")
        self.var_weapon_mult = tk.StringVar(value="1")
        self.var_levelup_auto = tk.BooleanVar(value=False)
        self.var_levelup_min_gains = tk.StringVar(value="4")
        self.var_levelup_max_attempts = tk.StringVar(value="50")
        self.date_vars = [tk.StringVar() for _ in range(6)]

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._tick()

    def _ui_lang(self) -> str:
        return LANG_LABELS.get(self.var_ui_lang.get(), "en")

    def _t(self, key: str, **kwargs) -> str:
        return tr(self._ui_lang(), key, **kwargs)

    def _bind_text(self, widget, key: str):
        widget.config(text=self._t(key))
        self._i18n_widgets.append((widget, key))
        return widget

    def _on_change_ui_lang(self, _event=None):
        self.root.title(self._t("app.title"))
        for w, key in self._i18n_widgets:
            if w.winfo_exists():
                w.config(text=self._t(key))

        tab_keys = ("tab.main", "tab.gmap", "tab.encounter")
        for idx, key in enumerate(tab_keys):
            self.notebook.tab(idx, text=self._t(key))

        mode_idx = max(0, self.cb_gmap_spawn_mode.current())
        mode_vals = (self._t("spawn.mode_near"), self._t("spawn.mode_rand"), self._t("spawn.mode_res"))
        self.cb_gmap_spawn_mode["values"] = mode_vals
        self.cb_gmap_spawn_mode.current(min(mode_idx, len(mode_vals) - 1))

        btype_idx = max(0, self.cb_gmap_spawn_btype.current())
        btype_vals = (self._t("spawn.btype_map"), self._t("spawn.btype_inst"))
        self.cb_gmap_spawn_btype["values"] = btype_vals
        self.cb_gmap_spawn_btype.current(min(btype_idx, len(btype_vals) - 1))

        self.tree.heading("force", text=self._t("mon.col_force"))
        self.tree.heading("name", text=self._name_col_heading())
        self.tree.heading("hp", text=self._t("mon.col_hp"))
        self.tree.heading("peak", text=self._t("mon.col_peak"))

        # Also sync character name language to match UI language
        self.var_name_lang.set(self.var_ui_lang.get())
        self._on_change_name_lang()

        if not self._selected_unit_addr():
            self.lbl_detail.config(text=self._t("mon.detail_empty"))
        else:
            self._on_select_unit()

        self.last_ui_refresh = 0.0
        self._process_frame()

    def _build_ui(self):
        pad = {"padx": 10, "pady": 4}

        top = self._bind_text(ttk.LabelFrame(self.root), "top.process_status")
        top.pack(fill="x", padx=12, pady=(8, 4))

        top_row = ttk.Frame(top)
        top_row.pack(fill="x", padx=10, pady=4)
        self.lbl_status = ttk.Label(top_row, text=self._t("status.searching"), font=("Microsoft YaHei UI", 10, "bold"))
        self.lbl_status.pack(side="left")

        lang_box = ttk.Frame(top_row)
        lang_box.pack(side="right")
        self._bind_text(ttk.Label(lang_box), "top.ui_lang").pack(side="left", padx=(0, 4))
        cb_ui_lang = ttk.Combobox(
            lang_box,
            textvariable=self.var_ui_lang,
            values=list(LANG_LABELS.keys()),
            state="readonly",
            width=9,
        )
        cb_ui_lang.pack(side="left")
        cb_ui_lang.bind("<<ComboboxSelected>>", self._on_change_ui_lang)

        self.lbl_counts = ttk.Label(top, text=self._t("counts.fmt", p="-", r="-", e="-", a="-"))
        self.lbl_counts.pack(anchor="w", padx=10, pady=(0, 6))

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=(4, 10))

        _, tab_main, _ = self._create_scrollable_tab(self._t("tab.main"))
        _, tab_gmap, _ = self._create_scrollable_tab(self._t("tab.gmap"))
        self.tab_encounter_outer, self.tab_encounter, _ = self._create_scrollable_tab(self._t("tab.encounter"))
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self.root.bind("<MouseWheel>", self._on_root_mousewheel)
        self.root.bind("<Shift-MouseWheel>", self._on_root_shift_mousewheel)

        opts = self._bind_text(ttk.LabelFrame(tab_main), "lock.frame")
        opts.pack(fill="x", **pad)

        grid = ttk.Frame(opts)
        grid.pack(fill="x", padx=10, pady=6)

        self._bind_text(ttk.Checkbutton(grid, variable=self.var_god_player), "lock.god_player").grid(row=0, column=0, sticky="w", pady=2, padx=(0, 20))
        self._bind_text(ttk.Checkbutton(grid, variable=self.var_ohk), "lock.ohk").grid(row=0, column=1, sticky="w", pady=2)
        self._bind_text(ttk.Checkbutton(grid, variable=self.var_inf_action), "lock.inf_action").grid(row=1, column=0, sticky="w", pady=2, padx=(0, 20))
        self._bind_text(ttk.Checkbutton(grid, variable=self.var_weaken_enemy), "lock.weaken_enemy").grid(row=1, column=1, sticky="w", pady=2)
        self._bind_text(ttk.Checkbutton(grid, variable=self.var_god_ally), "lock.god_ally").grid(row=2, column=0, sticky="w", pady=2, padx=(0, 20))
        self._bind_text(ttk.Checkbutton(grid, variable=self.var_lock_exp), "lock.exp99").grid(row=2, column=1, sticky="w", pady=2)
        self._bind_text(ttk.Checkbutton(grid, variable=self.var_inf_weapons), "lock.inf_weapons").grid(row=3, column=0, sticky="w", pady=2, padx=(0, 20))
        self._bind_text(ttk.Checkbutton(grid, variable=self.var_inf_magic), "lock.inf_magic").grid(row=3, column=1, sticky="w", pady=2)
        self._bind_text(ttk.Checkbutton(grid, variable=self.var_inf_medicine), "lock.inf_medicine").grid(row=4, column=0, sticky="w", pady=2, padx=(0, 20))
        self._bind_text(ttk.Checkbutton(
            grid,
            variable=self.var_freeze_gmap_turn,
            command=self._on_toggle_freeze_gmap,
        ), "lock.freeze_gmap").grid(row=4, column=1, sticky="w", pady=2)
        self._bind_text(ttk.Checkbutton(
            grid,
            variable=self.var_gmap_move_10,
            command=self._on_toggle_gmap_move,
        ), "lock.gmap_move10").grid(row=5, column=0, sticky="w", pady=2, padx=(0, 20))
        self._bind_text(ttk.Checkbutton(
            grid,
            variable=self.var_lock_divine_sand,
        ), "lock.divine_sand").grid(row=5, column=1, sticky="w", pady=2)
        self._bind_text(ttk.Checkbutton(
            grid,
            variable=self.var_gmap_no_encount,
            command=self._on_toggle_gmap_no_encount,
        ), "lock.gmap_no_encount").grid(row=6, column=0, sticky="w", pady=2, padx=(0, 20))
        self._bind_text(ttk.Checkbutton(
            grid,
            variable=self.var_gmap_free_resonance,
            command=self._on_toggle_gmap_free_resonance,
        ), "lock.gmap_free_resonance").grid(row=6, column=1, sticky="w", pady=2)
        self._bind_text(ttk.Checkbutton(
            grid,
            variable=self.var_anna_shop_all,
            command=self._on_toggle_anna_shop_all,
        ), "lock.anna_shop_all").grid(row=7, column=0, columnspan=2, sticky="w", pady=2)
        self._bind_text(ttk.Checkbutton(
            grid,
            variable=self.var_class_exam_pass,
            command=self._on_toggle_class_exam_pass,
        ), "lock.class_exam_pass").grid(row=8, column=0, columnspan=2, sticky="w", pady=2)

        mult_frame = self._bind_text(ttk.LabelFrame(tab_main), "mult.frame")
        mult_frame.pack(fill="x", **pad)

        mframe = ttk.Frame(mult_frame)
        mframe.pack(fill="x", padx=10, pady=6)
        for label_key, var in (
            ("mult.exp", self.var_exp_mult),
            ("mult.class", self.var_class_mult),
            ("mult.weapon", self.var_weapon_mult),
        ):
            self._bind_text(ttk.Label(mframe), label_key).pack(side="left", padx=(0, 4))
            sp = ttk.Spinbox(
                mframe,
                from_=1,
                to=99,
                width=4,
                textvariable=var,
                justify="center",
                command=self._on_change_mult,
            )
            sp.pack(side="left", padx=(0, 2))
            sp.bind("<Return>", lambda _e: self._on_change_mult())
            sp.bind("<FocusOut>", lambda _e: self._on_change_mult())
            self._bind_text(ttk.Label(mframe), "mult.unit_suffix").pack(side="left", padx=(0, 12))
        self._bind_text(ttk.Button(mframe, command=self._reset_mults), "mult.reset").pack(side="left", padx=(0, 8))
        self.lbl_mult_ctrl = ttk.Label(mframe, text=self._t("hook.disconnected"), foreground="#666666")
        self.lbl_mult_ctrl.pack(side="right")

        levelup_frame = self._bind_text(ttk.LabelFrame(tab_main), "lu.frame")
        levelup_frame.pack(fill="x", **pad)

        lu_frame = ttk.Frame(levelup_frame)
        lu_frame.pack(fill="x", padx=10, pady=6)
        self._bind_text(ttk.Checkbutton(
            lu_frame,
            variable=self.var_levelup_auto,
            command=self._on_change_levelup_ctrl,
        ), "lu.enable").pack(side="left", padx=(0, 12))
        self._bind_text(ttk.Label(lu_frame), "lu.min_gains").pack(side="left", padx=(0, 4))
        sp_min = ttk.Spinbox(
            lu_frame,
            from_=1,
            to=9,
            width=3,
            textvariable=self.var_levelup_min_gains,
            justify="center",
            command=self._on_change_levelup_ctrl,
        )
        sp_min.pack(side="left", padx=(0, 2))
        sp_min.bind("<Return>", lambda _e: self._on_change_levelup_ctrl())
        sp_min.bind("<FocusOut>", lambda _e: self._on_change_levelup_ctrl())
        self._bind_text(ttk.Label(lu_frame), "lu.stat_unit").pack(side="left", padx=(0, 12))
        self._bind_text(ttk.Label(lu_frame), "lu.max_attempts").pack(side="left", padx=(0, 4))
        sp_max = ttk.Spinbox(
            lu_frame,
            from_=1,
            to=200,
            width=4,
            textvariable=self.var_levelup_max_attempts,
            justify="center",
            command=self._on_change_levelup_ctrl,
        )
        sp_max.pack(side="left", padx=(0, 2))
        sp_max.bind("<Return>", lambda _e: self._on_change_levelup_ctrl())
        sp_max.bind("<FocusOut>", lambda _e: self._on_change_levelup_ctrl())
        self._bind_text(ttk.Label(lu_frame), "lu.attempt_unit").pack(side="left", padx=(0, 8))
        self.lbl_levelup_ctrl = ttk.Label(lu_frame, text=self._t("hook.disconnected"), foreground="#666666")
        self.lbl_levelup_ctrl.pack(side="right")

        batch = self._bind_text(ttk.LabelFrame(tab_main), "batch.frame")
        batch.pack(fill="x", **pad)

        bframe = ttk.Frame(batch)
        bframe.pack(fill="x", padx=10, pady=6)
        self._bind_text(ttk.Button(bframe, command=self._boost_all_stats), "batch.boost_all").pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(bframe, command=self._max_all_mastery), "batch.max_mastery").pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(bframe, command=self._set_all_exp99), "batch.exp99").pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(bframe, command=self._refresh_all_actions), "batch.refresh_act").pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(bframe, command=self._reset_peak_hp), "batch.reset_peak").pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(bframe, command=self._restore_all_normal_stats), "batch.restore_normal").pack(side="left")

        gold_frame = self._bind_text(ttk.LabelFrame(tab_main), "gold.frame")
        gold_frame.pack(fill="x", **pad)

        gframe = ttk.Frame(gold_frame)
        gframe.pack(fill="x", padx=10, pady=6)
        self.lbl_gold_cur = ttk.Label(gframe, text=self._t("gold.cur_empty"), width=22)
        self.lbl_gold_cur.pack(side="left", padx=(0, 8))
        ent_gold = ttk.Entry(gframe, textvariable=self.var_gold_input, width=11, justify="right")
        ent_gold.pack(side="left")
        ent_gold.bind("<Return>", lambda _e: self._apply_custom_gold())
        ttk.Label(gframe, text="G").pack(side="left", padx=(2, 8))
        self._bind_text(ttk.Button(gframe, command=self._fill_gold_from_current), "gold.read").pack(side="left", padx=(0, 4))
        self._bind_text(ttk.Button(gframe, command=self._apply_custom_gold), "gold.set").pack(side="left", padx=(0, 6))
        ttk.Button(gframe, text="+100000", command=lambda: self._add_gold(100000)).pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(gframe, command=lambda: self._set_gold(GOLD_MAX)), "gold.max").pack(side="left", padx=(0, 10))
        self._bind_text(ttk.Checkbutton(gframe, variable=self.var_lock_gold), "gold.lock").pack(side="left")

        honor_frame = self._bind_text(ttk.LabelFrame(tab_main), "honor.frame")
        honor_frame.pack(fill="x", **pad)

        hframe = ttk.Frame(honor_frame)
        hframe.pack(fill="x", padx=10, pady=6)
        self.lbl_honor_cur = ttk.Label(hframe, text=self._t("honor.cur_empty"), width=22)
        self.lbl_honor_cur.pack(side="left", padx=(0, 8))
        ent_honor = ttk.Entry(hframe, textvariable=self.var_honor_input, width=11, justify="right")
        ent_honor.pack(side="left")
        ent_honor.bind("<Return>", lambda _e: self._apply_custom_honor())
        ttk.Label(hframe, text=" ").pack(side="left", padx=(2, 8))
        self._bind_text(ttk.Button(hframe, command=self._fill_honor_from_current), "honor.read").pack(side="left", padx=(0, 4))
        self._bind_text(ttk.Button(hframe, command=self._apply_custom_honor), "honor.set").pack(side="left", padx=(0, 6))
        ttk.Button(hframe, text="+1000", command=lambda: self._add_honor(1000)).pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(hframe, command=lambda: self._set_honor(HONOR_MAX)), "honor.max").pack(side="left", padx=(0, 10))
        self._bind_text(ttk.Checkbutton(hframe, variable=self.var_lock_honor), "honor.lock").pack(side="left")

        fragment_frame = self._bind_text(ttk.LabelFrame(tab_main), "fragment.frame")
        fragment_frame.pack(fill="x", **pad)

        fframe = ttk.Frame(fragment_frame)
        fframe.pack(fill="x", padx=10, pady=6)
        self.lbl_fragment_cur = ttk.Label(fframe, text=self._t("fragment.cur_empty"), width=22)
        self.lbl_fragment_cur.pack(side="left", padx=(0, 8))
        ent_fragment = ttk.Entry(fframe, textvariable=self.var_fragment_input, width=11, justify="right")
        ent_fragment.pack(side="left")
        ent_fragment.bind("<Return>", lambda _e: self._apply_custom_fragment())
        ttk.Label(fframe, text=" ").pack(side="left", padx=(2, 8))
        self._bind_text(ttk.Button(fframe, command=self._fill_fragment_from_current), "fragment.read").pack(side="left", padx=(0, 4))
        self._bind_text(ttk.Button(fframe, command=self._apply_custom_fragment), "fragment.set").pack(side="left", padx=(0, 6))
        ttk.Button(fframe, text="+1000", command=lambda: self._add_fragment(1000)).pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(fframe, command=lambda: self._set_fragment(FRAGMENT_MAX)), "fragment.max").pack(side="left", padx=(0, 10))
        self._bind_text(ttk.Checkbutton(fframe, variable=self.var_lock_fragment), "fragment.lock").pack(side="left")

        date_frame = self._bind_text(ttk.LabelFrame(tab_gmap), "date.frame")
        date_frame.pack(fill="x", **pad)

        self.lbl_gmap_date = ttk.Label(date_frame, text=self._t("date.cur_empty"))
        self.lbl_gmap_date.pack(anchor="w", padx=10, pady=(4, 2))

        d_btns = ttk.Frame(date_frame)
        d_btns.pack(fill="x", padx=10, pady=2)
        self._bind_text(ttk.Button(d_btns, command=lambda: self._shift_gmap_date(hours=-1)), "date.rev_1h").pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(d_btns, command=lambda: self._shift_gmap_date(hours=-6)), "date.rev_6h").pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(d_btns, command=lambda: self._shift_gmap_date(days=-1)), "date.rev_1d").pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(d_btns, command=lambda: self._shift_gmap_date(days=-7)), "date.rev_7d").pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(d_btns, command=lambda: self._shift_gmap_date(days=1)), "date.fwd_1d").pack(side="left")

        d_custom = ttk.Frame(date_frame)
        d_custom.pack(fill="x", padx=10, pady=(2, 6))
        for idx, (label_key, width) in enumerate((("date.y", 5), ("date.m", 3), ("date.d", 3), ("date.h", 3), ("date.min", 3), ("date.s", 3))):
            ttk.Entry(d_custom, textvariable=self.date_vars[idx], width=width, justify="center").pack(side="left")
            self._bind_text(ttk.Label(d_custom), label_key).pack(side="left", padx=(2, 6))
        self._bind_text(ttk.Button(d_custom, command=self._fill_date_inputs_from_current), "date.read_cur").pack(side="left", padx=(4, 6))
        self._bind_text(ttk.Button(d_custom, command=self._apply_custom_gmap_date), "date.apply").pack(side="left")

        spawn_frame = self._bind_text(ttk.LabelFrame(tab_gmap), "spawn.frame")
        spawn_frame.pack(fill="x", **pad)

        sframe = ttk.Frame(spawn_frame)
        sframe.pack(fill="x", padx=10, pady=(6, 2))
        self._bind_text(ttk.Label(sframe), "spawn.pos").pack(side="left", padx=(0, 3))
        self.cb_gmap_spawn_mode = ttk.Combobox(
            sframe,
            textvariable=self.var_gmap_spawn_mode,
            values=(self._t("spawn.mode_near"), self._t("spawn.mode_rand"), self._t("spawn.mode_res")),
            state="readonly",
            width=14,
        )
        self.cb_gmap_spawn_mode.pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Label(sframe), "spawn.type").pack(side="left", padx=(0, 3))
        self.cb_gmap_spawn_btype = ttk.Combobox(
            sframe,
            textvariable=self.var_gmap_spawn_btype,
            values=(self._t("spawn.btype_map"), self._t("spawn.btype_inst")),
            state="readonly",
            width=16,
        )
        self.cb_gmap_spawn_btype.pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Label(sframe), "spawn.count").pack(side="left", padx=(0, 3))
        ttk.Spinbox(
            sframe,
            from_=1,
            to=20,
            width=3,
            textvariable=self.var_gmap_spawn_count,
            justify="center",
        ).pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Label(sframe), "spawn.level").pack(side="left", padx=(0, 3))
        ttk.Spinbox(
            sframe,
            from_=0,
            to=99,
            width=3,
            textvariable=self.var_gmap_spawn_level,
            justify="center",
        ).pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(sframe, command=self._trigger_gmap_enemy_spawn), "spawn.btn_spawn").pack(side="left", padx=(0, 6))
        self.lbl_gmap_spawn_ctrl = ttk.Label(sframe, text=self._t("dll.disconnected"), foreground="#666666")
        self.lbl_gmap_spawn_ctrl.pack(side="right")

        cframe = ttk.Frame(spawn_frame)
        cframe.pack(fill="x", padx=10, pady=(2, 6))
        self._bind_text(ttk.Label(cframe), "spawn.clear_count").pack(side="left", padx=(0, 3))
        ttk.Spinbox(
            cframe,
            from_=1,
            to=999,
            width=4,
            textvariable=self.var_gmap_clear_count,
            justify="center",
        ).pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(
            cframe,
            command=lambda: self._trigger_gmap_enemy_clear(all_encounters=False),
        ), "spawn.btn_clear_n").pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(
            cframe,
            command=lambda: self._trigger_gmap_enemy_clear(all_encounters=True),
        ), "spawn.btn_clear_all").pack(side="left", padx=(0, 10))
        self.lbl_gmap_encount_count = ttk.Label(cframe, text=self._t("spawn.cur_empty"), foreground="#555555")
        self.lbl_gmap_encount_count.pack(side="left")

        recall = self._bind_text(ttk.LabelFrame(tab_gmap), "recall.frame")
        recall.pack(fill="x", **pad)

        rframe = ttk.Frame(recall)
        rframe.pack(fill="x", padx=10, pady=6)
        self._bind_text(ttk.Button(
            rframe,
            command=lambda: self._unlock_recall_categories(self._t("recall.cat_event"), RECALL_CATS_EVENT),
        ), "recall.unlock_event").pack(side="left", padx=(0, 8))
        self._bind_text(ttk.Button(
            rframe,
            command=lambda: self._unlock_recall_categories(self._t("recall.cat_movie"), RECALL_CATS_MOVIE),
        ), "recall.unlock_movie").pack(side="left", padx=(0, 8))
        self._bind_text(ttk.Button(
            rframe,
            command=lambda: self._unlock_recall_categories(self._t("recall.cat_support"), RECALL_CATS_SUPPORT),
        ), "recall.unlock_support").pack(side="left")

        rgender = ttk.Frame(recall)
        rgender.pack(fill="x", padx=10, pady=(0, 6))
        self._bind_text(ttk.Label(rgender), "recall.gender_lbl").pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Radiobutton(
            rgender, variable=self.var_recall_gender, value=0,
            command=self._sync_recall_ctrl
        ), "recall.gender_save").pack(side="left", padx=(0, 8))
        self._bind_text(ttk.Radiobutton(
            rgender, variable=self.var_recall_gender, value=1,
            command=self._sync_recall_ctrl
        ), "recall.gender_male").pack(side="left", padx=(0, 8))
        self._bind_text(ttk.Radiobutton(
            rgender, variable=self.var_recall_gender, value=2,
            command=self._sync_recall_ctrl
        ), "recall.gender_female").pack(side="left", padx=(0, 8))
        self._bind_text(ttk.Button(
            rgender, command=self._open_part3_recall_window
        ), "recall.part3_btn").pack(side="right")
        self.lbl_recall_ctrl = ttk.Label(rgender, text=self._t("hook.disconnected"), foreground="#666666")
        self.lbl_recall_ctrl.pack(side="left")

        list_frame = self._bind_text(ttk.LabelFrame(tab_main), "mon.frame")
        list_frame.pack(fill="both", expand=True, **pad)

        mon_bar = ttk.Frame(list_frame)
        mon_bar.pack(fill="x", padx=8, pady=(6, 0))
        self._bind_text(ttk.Label(mon_bar), "mon.name_lang").pack(side="left")
        cb_name_lang = ttk.Combobox(
            mon_bar,
            textvariable=self.var_name_lang,
            values=list(self.name_lang_labels.keys()),
            state="readonly",
            width=10,
        )
        cb_name_lang.pack(side="left", padx=(6, 0))
        cb_name_lang.bind("<<ComboboxSelected>>", self._on_change_name_lang)
        self._bind_text(ttk.Label(mon_bar), "mon.search").pack(side="left", padx=(14, 0))
        ttk.Entry(mon_bar, textvariable=self.var_mon_search, width=20).pack(side="left", padx=(6, 0))

        tree_wrap = ttk.Frame(list_frame)
        tree_wrap.pack(fill="both", expand=True, padx=8, pady=(6, 4))
        cols = ("force", "name", "lv", "exp", "hp", "peak")
        self.tree = ttk.Treeview(tree_wrap, columns=cols, show="headings", height=8)
        self.tree.heading("force", text=self._t("mon.col_force"))
        self.tree.heading("name", text=self._name_col_heading())
        self.tree.heading("lv", text="Lv")
        self.tree.heading("exp", text="EXP")
        self.tree.heading("hp", text=self._t("mon.col_hp"))
        self.tree.heading("peak", text=self._t("mon.col_peak"))
        self.tree.column("force", width=85, anchor="center")
        self.tree.column("name", width=250, anchor="w")
        self.tree.column("lv", width=45, anchor="center")
        self.tree.column("exp", width=50, anchor="center")
        self.tree.column("hp", width=70, anchor="center")
        self.tree.column("peak", width=70, anchor="center")
        tree_sb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        tree_sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_select_unit)

        detail = ttk.Frame(list_frame)
        detail.pack(fill="x", padx=8, pady=(0, 4))
        self.lbl_detail = ttk.Label(detail, text=self._t("mon.detail_empty"))
        self.lbl_detail.pack(side="left", fill="x", expand=True)

        detail_btns = ttk.Frame(list_frame)
        detail_btns.pack(fill="x", padx=8, pady=(0, 6))
        self._bind_text(ttk.Button(detail_btns, command=self._open_stat_editor_window), "mon.stat_edit").pack(side="left")
        self._bind_text(ttk.Button(detail_btns, command=self._boost_selected_stats), "mon.boost_sel").pack(side="right", padx=(6, 0))
        self._bind_text(ttk.Button(detail_btns, command=self._restore_selected_normal_stats), "mon.restore_sel").pack(side="right", padx=(6, 0))
        self._bind_text(ttk.Button(detail_btns, command=self._max_selected_mastery), "mon.mastery_sel").pack(side="right", padx=(6, 0))
        self._bind_text(ttk.Button(detail_btns, command=self._open_support_editor_window), "mon.support_edit").pack(side="right", padx=(6, 0))
        self._bind_text(ttk.Button(detail_btns, command=self._open_mount_bond_editor_window), "mon.mount_bond_edit").pack(side="right", padx=(6, 0))
        self._bind_text(ttk.Button(detail_btns, command=self._open_recruit_ally_window), "mon.recruit_ally").pack(side="right")

        self.custom_encounter_panel = CustomEncounterPanel(
            self.tab_encounter,
            link=self.custom_encounter_link,
            auto_poll=False,
            lazy_load=True,
            show_attach_bar=False,
            lang_var=self.var_name_lang,
            ui_lang_var=self.var_ui_lang,
        )
        self.custom_encounter_panel.pack(fill="both", expand=True, padx=4, pady=4)

    def _create_scrollable_tab(self, title: str):
        outer = ttk.Frame(self.notebook)
        outer.grid_rowconfigure(0, weight=1)
        outer.grid_columnconfigure(0, weight=1)

        canvas = tk.Canvas(outer, highlightthickness=0, borderwidth=0)
        vsb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        hsb = ttk.Scrollbar(outer, orient="horizontal", command=canvas.xview)

        def on_yscroll(first, last):
            vsb.set(first, last)
            if float(first) <= 0.0 and float(last) >= 1.0:
                vsb.grid_remove()
            else:
                vsb.grid()

        def on_xscroll(first, last):
            hsb.set(first, last)
            if float(first) <= 0.0 and float(last) >= 1.0:
                hsb.grid_remove()
            else:
                hsb.grid()

        canvas.configure(yscrollcommand=on_yscroll, xscrollcommand=on_xscroll)
        canvas.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        vsb.grid_remove()
        hsb.grid_remove()

        inner = ttk.Frame(canvas)
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        last_size = [0, 0]

        def sync_scroll(_event=None):
            req_w = inner.winfo_reqwidth()
            req_h = inner.winfo_reqheight()
            cw = canvas.winfo_width()
            ch = canvas.winfo_height()
            target_w = max(req_w, cw) if cw > 1 else req_w
            target_h = max(req_h, ch) if ch > 1 else req_h
            if target_w != last_size[0] or target_h != last_size[1]:
                last_size[0], last_size[1] = target_w, target_h
                canvas.itemconfigure(win_id, width=target_w, height=target_h)
                canvas.configure(scrollregion=(0, 0, target_w, target_h))

        inner.bind("<Configure>", sync_scroll)
        canvas.bind("<Configure>", sync_scroll)

        self.notebook.add(outer, text=title)
        self._tab_canvases[str(outer)] = canvas
        return outer, inner, canvas

    @staticmethod
    def _mousewheel_steps(delta: int) -> int:
        if delta == 0:
            return 0
        if abs(delta) >= 120:
            return -int(delta / 120)
        return -1 if delta > 0 else 1

    def _active_tab_canvas(self, event):
        if event.widget.winfo_toplevel() is not self.root:
            return None
        return self._tab_canvases.get(self.notebook.select())

    def _on_root_mousewheel(self, event):
        canvas = self._active_tab_canvas(event)
        if canvas is None:
            return
        if isinstance(event.widget, (ttk.Treeview, tk.Listbox, tk.Text)):
            first, last = event.widget.yview()
            if not (float(first) <= 0.0 and float(last) >= 1.0):
                return
        first, last = canvas.yview()
        if float(first) <= 0.0 and float(last) >= 1.0:
            return
        step = self._mousewheel_steps(event.delta)
        if step:
            canvas.yview_scroll(step, "units")

    def _on_root_shift_mousewheel(self, event):
        canvas = self._active_tab_canvas(event)
        if canvas is None:
            return
        first, last = canvas.xview()
        if float(first) <= 0.0 and float(last) >= 1.0:
            return
        step = self._mousewheel_steps(event.delta)
        if step:
            canvas.xview_scroll(step, "units")

    def _on_tab_changed(self, _event=None):
        if self.notebook.select() == str(self.tab_encounter_outer):
            self.custom_encounter_panel.ensure_data_loaded()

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
            self.lbl_gmap_date.config(text=self._t("date.cur_empty"))
            return
        _, _, cur, dl = info
        self.lbl_gmap_date.config(
            text=self._t("date.cur_val", cur=self._format_gmap_date(cur), dl=self._format_gmap_date(dl))
        )
        if not any(v.get().strip() for v in self.date_vars):
            for var, val in zip(self.date_vars, cur):
                var.set(str(val))

    def _write_gmap_date(self, new_vals):
        info = self._read_gmap_dates()
        if not info:
            messagebox.showwarning(self._t("dlg.notice"), self._t("msg.no_proc_or_date"))
            return False
        p1, p2, _, _ = info
        raw = struct.pack("<6H", *new_vals)
        if not self.mem.write_bytes(p1 + OFF_GMAP_DATE_CUR, raw):
            messagebox.showerror(self._t("dlg.error"), self._t("msg.write_date_fail"))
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
            messagebox.showwarning(self._t("dlg.notice"), self._t("msg.no_proc_or_save_date"))
            return
        _, _, cur, _ = info
        try:
            dt = datetime(*cur) + timedelta(days=days, hours=hours)
        except ValueError as e:
            messagebox.showerror(self._t("dlg.error"), self._t("msg.invalid_cur_date", e=e))
            return
        self._write_gmap_date((dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second))

    def _fill_date_inputs_from_current(self):
        info = self._read_gmap_dates()
        if not info:
            messagebox.showwarning(self._t("dlg.notice"), self._t("msg.no_proc_or_save_date"))
            return
        _, _, cur, _ = info
        for var, val in zip(self.date_vars, cur):
            var.set(str(val))

    def _apply_custom_gmap_date(self):
        try:
            vals = tuple(int(v.get().strip()) for v in self.date_vars)
            dt = datetime(*vals)
        except ValueError:
            messagebox.showerror(self._t("dlg.error"), self._t("msg.invalid_date_nums"))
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
            messagebox.showwarning(self._t("dlg.not_connected"), self._t("msg.no_fefw"))
            return
        mgr = self.mem.read_u64(MAIN_BASE + OFF_GMAP_PARAM_MGR)
        table = self.mem.read_u64(mgr + OFF_GMAP_PARAM_TABLE) if mgr else None
        hdr = self.mem.read_bytes(table + 0x08, 0x20) if table else None
        if not hdr:
            messagebox.showwarning(self._t("dlg.not_ready"), self._t("msg.param_not_ready"))
            return
        buckets, bucket_count, _, size = struct.unpack("<QQQQ", hdr)
        if not buckets or not bucket_count or not size:
            messagebox.showwarning(self._t("dlg.not_ready"), self._t("msg.param_empty"))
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

        msg = self._t(
            "msg.recall_summary",
            title=title,
            total=total_items,
            new=newly_unlocked,
            old=already_unlocked,
        )
        if missing:
            msg += self._t("msg.recall_missing", missing=missing)
        msg += self._t("msg.recall_save_tip")
        messagebox.showinfo(self._t("dlg.unlock_done"), msg)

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

    def _find_gmap_param_entry_by_hash(self, key_hash: int):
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
        return self._lookup_param_entry(buckets, bucket_count, key_hash)

    def _on_toggle_gmap_free_resonance(self):
        if not self.var_gmap_free_resonance.get() and self.mem.attach("fefw.exe"):
            for key_hash, _, def_v in self.gmap_resonance_hashes:
                found = self.gmap_resonance_entries.get(key_hash) or self._find_gmap_param_entry_by_hash(key_hash)
                if found:
                    node, entry = found
                    if self.mem.read_u64(node + 0x10) == key_hash:
                        self.mem.write_u32(entry + 0x20, def_v)

    def _apply_gmap_free_resonance(self):
        if not self.var_gmap_free_resonance.get():
            return
        for key_hash, custom_v, _ in self.gmap_resonance_hashes:
            found = self.gmap_resonance_entries.get(key_hash)
            if not found or self.mem.read_u64(found[0] + 0x10) != key_hash:
                found = self._find_gmap_param_entry_by_hash(key_hash)
                if found:
                    self.gmap_resonance_entries[key_hash] = found
            if not found:
                continue
            _, entry = found
            cur = self.mem.read_u32(entry + 0x20)
            if cur is not None and cur != custom_v:
                self.mem.write_u32(entry + 0x20, custom_v)

    def _read_cstr(self, addr: int, max_len: int = 128) -> str:
        if not addr:
            return ""
        raw = self.mem.read_bytes(addr, max_len)
        if not raw:
            return ""
        idx = raw.find(b"\x00")
        if idx != -1:
            raw = raw[:idx]
        return raw.decode("utf-8", errors="ignore")

    def _find_shop_vec(self, shop_name: str):
        shop_file = self.mem.read_u64(MAIN_BASE + OFF_SHOP_FILE)
        if not shop_file:
            return None
        count = self.mem.read_u64(shop_file + 0x70)
        node = self.mem.read_u64(shop_file + 0x68)
        if not count or not node or count > 4096:
            return None
        for _ in range(count):
            if not node:
                break
            grp = self.mem.read_u64(node + 0x18)
            if grp:
                name_ptr = self.mem.read_u64(grp + 0x08)
                if self._read_cstr(name_ptr, 96) == shop_name:
                    vec_addr = self.mem.read_u64(grp + 0x18)
                    if vec_addr:
                        return vec_addr
            node = self.mem.read_u64(node)
        return None

    def _restore_shop(self, shop_name: str):
        st = self.custom_shops.pop(shop_name, None)
        if not st:
            return
        if self.mem.handle and st["pid"] == self.mem.pid:
            if st["vec_addr"] and st["orig_vec"]:
                self.mem.write_bytes(st["vec_addr"], st["orig_vec"])
            if st["alloc"]:
                self.mem.free_mem(st["alloc"])

    def _apply_shop_items(self, shop_name: str, items):
        if not items:
            return
        st = self.custom_shops.get(shop_name)
        if st and st["pid"] != self.mem.pid:
            self.custom_shops.pop(shop_name, None)
            st = None

        vec_addr = self._find_shop_vec(shop_name)
        if not vec_addr:
            return

        if st and st["alloc"] and st["vec_addr"] == vec_addr:
            cur_v0 = self.mem.read_u64(vec_addr)
            if cur_v0 == st["alloc"]:
                return

        orig_vec = self.mem.read_bytes(vec_addr, 24)
        if not orig_vec:
            return
        orig_v0, orig_v1, _ = struct.unpack("<QQQ", orig_vec)
        if not orig_v0 or orig_v1 <= orig_v0:
            return

        # Pick first existing ShopData as a 0x70-byte template
        d0 = self.mem.read_u64(orig_v0)
        tmpl_sd = self.mem.read_u64(d0) if d0 else 0
        if not tmpl_sd:
            return
        tmpl_bytes = self.mem.read_bytes(tmpl_sd, 0x70)
        if not tmpl_bytes or len(tmpl_bytes) != 0x70:
            return

        n = len(items)
        prod_off = 0
        ptr_off = n * 0x18
        sd_off = ptr_off + n * 8
        in_off = sd_off + n * 0x70
        total_size = in_off + n * 0x90

        alloc = self.mem.alloc_mem(total_size)
        if not alloc:
            return

        buf = bytearray(total_size)
        for i, (item_idx, item_ptr, iid_ptr) in enumerate(items):
            p_pos = prod_off + i * 0x18
            ptr_pos = ptr_off + i * 8
            sd_pos = sd_off + i * 0x70
            in_pos = in_off + i * 0x90

            ptr_addr = alloc + ptr_pos
            sd_addr = alloc + sd_pos
            in_addr = alloc + in_pos

            struct.pack_into("<QQQ", buf, p_pos, ptr_addr, ptr_addr + 8, ptr_addr + 8)
            struct.pack_into("<Q", buf, ptr_pos, sd_addr)
            buf[sd_pos:sd_pos + 0x70] = tmpl_bytes
            struct.pack_into("<Q", buf, sd_pos + 0x18, in_addr)
            struct.pack_into("<Q", buf, sd_pos + 0x20, 0)
            struct.pack_into("<Q", buf, sd_pos + 0x28, iid_ptr)
            struct.pack_into("<Q", buf, sd_pos + 0x30, item_ptr)
            struct.pack_into("<I", buf, sd_pos + 0x38, 0x00080001)
            struct.pack_into("<I", buf, sd_pos + 0x6C, 1)  # unlimited stock
            struct.pack_into("<QQQ", buf, in_pos, item_ptr, item_idx, 0)
            struct.pack_into("<QQQ", buf, in_pos + 0x18, sd_addr, 0x414E4E4100000000 | item_idx, sd_addr)

        if not self.mem.write_bytes(alloc, bytes(buf)):
            self.mem.free_mem(alloc)
            return

        new_vec = struct.pack("<QQQ", alloc, alloc + n * 0x18, alloc + n * 0x18)
        if not self.mem.write_bytes(vec_addr, new_vec):
            self.mem.free_mem(alloc)
            return

        self.custom_shops[shop_name] = {
            "pid": self.mem.pid,
            "vec_addr": vec_addr,
            "orig_vec": orig_vec,
            "alloc": alloc,
        }

    def _apply_anna_shop_all(self):
        if not self.mem.handle:
            return
        if not self.var_anna_shop_all.get():
            for name in list(self.custom_shops.keys()):
                self._restore_shop(name)
            return

        # Skip scanning ItemTable if both shops are already patched for current PID
        item_st = self.custom_shops.get(DAGZION_ITEM_SHOP_NAME)
        weap_st = self.custom_shops.get(DAGZION_WEAPON_SHOP_NAME)
        if (
            item_st and item_st["pid"] == self.mem.pid and self.mem.read_u64(item_st["vec_addr"]) == item_st["alloc"]
            and weap_st and weap_st["pid"] == self.mem.pid and self.mem.read_u64(weap_st["vec_addr"]) == weap_st["alloc"]
        ):
            return

        item_table = self.mem.read_u64(MAIN_BASE + OFF_ITEM_TABLE)
        if not item_table:
            return
        r0 = self.mem.read_u64(item_table + 0x40) or 0
        r1 = self.mem.read_u64(item_table + 0x48) or 0
        if not r0 or r1 <= r0 or (r1 - r0) > 65536 * 8:
            return
        row_count = (r1 - r0) // 8
        raw_ptrs = self.mem.read_bytes(r0, row_count * 8)
        if not raw_ptrs:
            return
        ptrs = struct.unpack(f"<{row_count}Q", raw_ptrs)

        weapons = []
        props = []
        skip_words = ("無し", "ダミー", "dummy", "チュートリアル", "通知")
        for idx, p in enumerate(ptrs):
            if not p:
                continue
            hdr = self.mem.read_bytes(p, 0x50)
            if not hdr:
                continue
            iid_ptr = struct.unpack_from("<Q", hdr, 0x08)[0]
            kind = hdr[0x49]
            if kind == 0 or kind == 0x18:
                continue
            iid = self._read_cstr(iid_ptr, 80)
            if not iid.startswith("IID_") or any(w in iid.lower() for w in skip_words):
                continue
            if kind == 0x01:
                weapons.append((idx, p, iid_ptr))
            else:
                props.append((idx, p, iid_ptr))

        self._apply_shop_items(DAGZION_ITEM_SHOP_NAME, props)
        self._apply_shop_items(DAGZION_WEAPON_SHOP_NAME, weapons)

    def _on_toggle_anna_shop_all(self):
        if not self.mem.attach("fefw.exe"):
            return
        self._apply_anna_shop_all()

    def _resolve_gmap_enemy_spawn_ctrl(self):
        if not self.mem.pid:
            self.gmap_enemy_spawn_ctrl_addr = None
            self.gmap_enemy_spawn_ctrl_pid = None
            return None
        if self.gmap_enemy_spawn_ctrl_pid == self.mem.pid and self.gmap_enemy_spawn_ctrl_addr:
            if self.mem.read_u32(self.gmap_enemy_spawn_ctrl_addr) == GMAP_ENEMY_SPAWN_MAGIC:
                return self.gmap_enemy_spawn_ctrl_addr
        info = find_module_info(self.mem.pid, GMAP_ENEMY_SPAWN_DLL)
        if not info:
            self.gmap_enemy_spawn_ctrl_addr = None
            self.gmap_enemy_spawn_ctrl_pid = self.mem.pid
            return None
        base, dll_path = info
        rva = read_pe_export_rva(dll_path, "g_gmap_enemy_spawn_ctrl")
        if rva is None:
            self.gmap_enemy_spawn_ctrl_addr = None
            self.gmap_enemy_spawn_ctrl_pid = self.mem.pid
            return None
        addr = base + rva
        if self.mem.read_u32(addr) == GMAP_ENEMY_SPAWN_MAGIC:
            self.gmap_enemy_spawn_ctrl_addr = addr
            self.gmap_enemy_spawn_ctrl_pid = self.mem.pid
            return addr
        return None

    def _sync_gmap_enemy_spawn_status(self):
        addr = self._resolve_gmap_enemy_spawn_ctrl()
        if not addr:
            self.lbl_gmap_spawn_ctrl.config(text=self._t("dll.disconnected_restart"), foreground="#666666")
            self.lbl_gmap_encount_count.config(text=self._t("spawn.cur_empty"), foreground="#666666")
            return None
        dll_ver = self.mem.read_u32(addr + 0x04) or 1
        raw = self.mem.read_bytes(addr + 0x1C, 12)
        last_action = 0
        encounter_count = None
        if dll_ver >= 4:
            ext = self.mem.read_bytes(addr + 0x34, 12)
            if ext:
                last_action, _total_cleared, encounter_count = struct.unpack("<3I", ext)
                self.lbl_gmap_encount_count.config(
                    text=self._t("spawn.cur_val", cnt=encounter_count),
                    foreground="#333333",
                )
        else:
            self.lbl_gmap_encount_count.config(text=self._t("spawn.need_dll_update"), foreground="#888888")
        if raw:
            last_status, last_spawned, total_spawned = struct.unpack("<3I", raw)
            if last_status == 1:
                if last_action == 1:
                    rem = encounter_count if encounter_count is not None else "-"
                    self.lbl_gmap_spawn_ctrl.config(
                        text=self._t("spawn.cleared_fmt", n=last_spawned, rem=rem),
                        foreground="#137333",
                    )
                else:
                    self.lbl_gmap_spawn_ctrl.config(
                        text=self._t("spawn.spawned_fmt", n=last_spawned, tot=total_spawned),
                        foreground="#137333",
                    )
            elif last_status == 2:
                self.lbl_gmap_spawn_ctrl.config(text=self._t("spawn.enter_gmap"), foreground="#b06000")
            elif last_status == 3:
                msg = self._t("spawn.no_clear_target" if last_action == 1 else "spawn.no_spawn_spot")
                self.lbl_gmap_spawn_ctrl.config(text=msg, foreground="#b06000")
            else:
                self.lbl_gmap_spawn_ctrl.config(text=self._t("dll.connected"), foreground="#137333")
        else:
            self.lbl_gmap_spawn_ctrl.config(text=self._t("dll.connected"), foreground="#137333")
        return addr

    def _trigger_gmap_enemy_spawn(self):
        if not self.mem.attach("fefw.exe"):
            messagebox.showwarning(self._t("dlg.not_connected"), self._t("msg.no_fefw"))
            return
        addr = self._resolve_gmap_enemy_spawn_ctrl()
        if not addr:
            messagebox.showwarning(
                self._t("dlg.no_hook_dll"),
                self._t("msg.missing_hook_dll_spawn"),
            )
            return
        mode = max(0, self.cb_gmap_spawn_mode.current())
        btype = max(0, self.cb_gmap_spawn_btype.current())
        try:
            count = max(1, min(20, int(self.var_gmap_spawn_count.get().strip() or "3")))
        except ValueError:
            count = 3
        try:
            level = max(0, min(99, int(self.var_gmap_spawn_level.get().strip() or "0")))
        except ValueError:
            level = 0
        dll_ver = self.mem.read_u32(addr + 0x04) or 1
        before_cnt = self._get_gmap_troop_count() if dll_ver < 2 else None
        cur_req = self.mem.read_u32(addr + 0x0C) or 0
        self.mem.write_u32(addr + 0x14, mode)
        self.mem.write_u32(addr + 0x18, count)
        if dll_ver >= 2:
            self.mem.write_u32(addr + 0x28, btype)
        if dll_ver >= 3:
            self.mem.write_u32(addr + 0x2C, level)
        if dll_ver >= 4:
            self.mem.write_u32(addr + 0x30, 0)
        self.mem.write_u32(addr + 0x0C, (cur_req + 1) & 0xFFFFFFFF)
        if dll_ver < 2 and before_cnt is not None:
            self.root.after(200, lambda bc=before_cnt, bt=btype: self._patch_new_troops_battle_type(bc, bt))
        self.lbl_gmap_spawn_ctrl.config(text=self._t("spawn.spawning"), foreground="#0b5394")

    def _trigger_gmap_enemy_clear(self, all_encounters=False):
        if not self.mem.attach("fefw.exe"):
            messagebox.showwarning(self._t("dlg.not_connected"), self._t("msg.no_fefw"))
            return
        addr = self._resolve_gmap_enemy_spawn_ctrl()
        if not addr:
            messagebox.showwarning(
                self._t("dlg.no_hook_dll"),
                self._t("msg.missing_hook_dll"),
            )
            return
        dll_ver = self.mem.read_u32(addr + 0x04) or 1
        if dll_ver < 4:
            messagebox.showwarning(
                self._t("dlg.dll_too_old"),
                self._t("msg.dll_old_clear"),
            )
            return
        if all_encounters:
            count = 9999
        else:
            try:
                count = max(1, min(999, int(self.var_gmap_clear_count.get().strip() or "3")))
            except ValueError:
                count = 3
        cur_req = self.mem.read_u32(addr + 0x0C) or 0
        self.mem.write_u32(addr + 0x18, count)
        self.mem.write_u32(addr + 0x30, 1)
        self.mem.write_u32(addr + 0x0C, (cur_req + 1) & 0xFFFFFFFF)
        self.lbl_gmap_spawn_ctrl.config(text=self._t("spawn.clearing"), foreground="#0b5394")

    def _get_gmap_troop_count(self):
        mgr = self.mem.read_u64(MAIN_BASE + OFF_GMAP_TROOP_MGR)
        if not mgr:
            return None
        impl = self.mem.read_u64(mgr + 8)
        if not impl:
            return None
        raw = self.mem.read_bytes(impl + 8, 16)
        if not raw:
            return None
        beg, end = struct.unpack("<QQ", raw)
        if not beg or end < beg or (end - beg) > 0x100000:
            return None
        return (end - beg) // 8

    def _patch_new_troops_battle_type(self, start_idx: int, btype: int):
        mgr = self.mem.read_u64(MAIN_BASE + OFF_GMAP_TROOP_MGR)
        if not mgr:
            return
        impl = self.mem.read_u64(mgr + 8)
        if not impl:
            return
        raw = self.mem.read_bytes(impl + 8, 16)
        if not raw:
            return
        beg, end = struct.unpack("<QQ", raw)
        if not beg or end <= beg or (end - beg) > 0x100000:
            return
        total = (end - beg) // 8
        for i in range(start_idx, total):
            troop = self.mem.read_u64(beg + i * 8)
            if not troop:
                continue
            flags = self.mem.read_u16(troop + 0x220)
            if flags is None:
                continue
            new_flags = (flags | 0x0100) if btype == 0 else (flags & ~0x0100)
            if new_flags != flags:
                self.mem.write_u16(troop + 0x220, new_flags)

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

    def _read_gmap_param_u32(self, offset: int, max_val: int):
        mgr = self.mem.read_u64(MAIN_BASE + OFF_GMAP_PARAM_MGR)
        if not mgr:
            return None
        val = self.mem.read_u32(mgr + offset)
        if val is None or val > max_val:
            return None
        return val

    def _write_gmap_param_u32(self, offset: int, value: int, max_val: int, fail_msg_key: str, silent: bool = False):
        if not self.mem.pid:
            if not silent:
                messagebox.showwarning(self._t("dlg.notice"), self._t("msg.proc_disconnected"))
            return None
        mgr = self.mem.read_u64(MAIN_BASE + OFF_GMAP_PARAM_MGR)
        if not mgr:
            if not silent:
                messagebox.showwarning(self._t("dlg.notice"), self._t("msg.global_not_loaded"))
            return None
        clamped = max(0, min(max_val, int(value)))
        if not self.mem.write_u32(mgr + offset, clamped):
            if not silent:
                messagebox.showerror(self._t("dlg.error"), self._t(fail_msg_key))
            return None
        return clamped

    def _get_gold(self):
        return self._read_gmap_param_u32(OFF_GOLD_VAL, GOLD_MAX)

    def _set_gold(self, value: int, silent: bool = False) -> bool:
        clamped = self._write_gmap_param_u32(OFF_GOLD_VAL, value, GOLD_MAX, "msg.write_gold_fail", silent=silent)
        if clamped is None:
            return False
        self._refresh_gold_label()
        if not silent:
            self.var_gold_input.set(str(clamped))
        return True

    def _refresh_gold_label(self):
        val = self._get_gold()
        if val is None:
            self.lbl_gold_cur.config(text=self._t("gold.cur_empty"))
        else:
            self.lbl_gold_cur.config(text=self._t("gold.cur_val", val=val))

    def _fill_gold_from_current(self):
        val = self._get_gold()
        if val is None:
            messagebox.showwarning(self._t("dlg.notice"), self._t("msg.read_gold_fail"))
            return
        self.var_gold_input.set(str(val))

    def _apply_custom_gold(self):
        raw = self.var_gold_input.get().strip().replace(",", "")
        try:
            val = int(raw)
        except ValueError:
            messagebox.showerror(self._t("dlg.error"), self._t("msg.invalid_gold", raw=raw))
            return
        self._set_gold(val)

    def _add_gold(self, delta: int):
        cur = self._get_gold()
        if cur is None:
            messagebox.showwarning(self._t("dlg.notice"), self._t("msg.read_gold_fail"))
            return
        self._set_gold(cur + delta)

    def _lock_gold(self):
        if not self.var_lock_gold.get():
            return
        cur = self._get_gold()
        if cur is not None and cur != GOLD_MAX:
            self._set_gold(GOLD_MAX, silent=True)

    def _get_honor(self):
        return self._read_gmap_param_u32(OFF_HONOR_VAL, HONOR_MAX)

    def _set_honor(self, value: int, silent: bool = False) -> bool:
        clamped = self._write_gmap_param_u32(OFF_HONOR_VAL, value, HONOR_MAX, "msg.write_honor_fail", silent=silent)
        if clamped is None:
            return False
        self._refresh_honor_label()
        if not silent:
            self.var_honor_input.set(str(clamped))
        return True

    def _refresh_honor_label(self):
        val = self._get_honor()
        if val is None:
            self.lbl_honor_cur.config(text=self._t("honor.cur_empty"))
        else:
            self.lbl_honor_cur.config(text=self._t("honor.cur_val", val=val))

    def _fill_honor_from_current(self):
        val = self._get_honor()
        if val is None:
            messagebox.showwarning(self._t("dlg.notice"), self._t("msg.read_honor_fail"))
            return
        self.var_honor_input.set(str(val))

    def _apply_custom_honor(self):
        raw = self.var_honor_input.get().strip().replace(",", "")
        try:
            val = int(raw)
        except ValueError:
            messagebox.showerror(self._t("dlg.error"), self._t("msg.invalid_honor", raw=raw))
            return
        self._set_honor(val)

    def _add_honor(self, delta: int):
        cur = self._get_honor()
        if cur is None:
            messagebox.showwarning(self._t("dlg.notice"), self._t("msg.read_honor_fail"))
            return
        self._set_honor(cur + delta)

    def _lock_honor(self):
        if not self.var_lock_honor.get():
            return
        cur = self._get_honor()
        if cur is not None and cur != HONOR_MAX:
            self._set_honor(HONOR_MAX, silent=True)

    def _get_fragment(self):
        return self._read_gmap_param_u32(OFF_FRAGMENT_VAL, FRAGMENT_MAX)

    def _set_fragment(self, value: int, silent: bool = False) -> bool:
        clamped = self._write_gmap_param_u32(OFF_FRAGMENT_VAL, value, FRAGMENT_MAX, "msg.write_fragment_fail", silent=silent)
        if clamped is None:
            return False
        self._refresh_fragment_label()
        if not silent:
            self.var_fragment_input.set(str(clamped))
        return True

    def _refresh_fragment_label(self):
        val = self._get_fragment()
        if val is None:
            self.lbl_fragment_cur.config(text=self._t("fragment.cur_empty"))
        else:
            self.lbl_fragment_cur.config(text=self._t("fragment.cur_val", val=val))

    def _fill_fragment_from_current(self):
        val = self._get_fragment()
        if val is None:
            messagebox.showwarning(self._t("dlg.notice"), self._t("msg.read_fragment_fail"))
            return
        self.var_fragment_input.set(str(val))

    def _apply_custom_fragment(self):
        raw = self.var_fragment_input.get().strip().replace(",", "")
        try:
            val = int(raw)
        except ValueError:
            messagebox.showerror(self._t("dlg.error"), self._t("msg.invalid_fragment", raw=raw))
            return
        self._set_fragment(val)

    def _add_fragment(self, delta: int):
        cur = self._get_fragment()
        if cur is None:
            messagebox.showwarning(self._t("dlg.notice"), self._t("msg.read_fragment_fail"))
            return
        self._set_fragment(cur + delta)

    def _lock_fragment(self):
        if not self.var_lock_fragment.get():
            return
        cur = self._get_fragment()
        if cur is not None and cur != FRAGMENT_MAX:
            self._set_fragment(FRAGMENT_MAX, silent=True)

    def _resolve_gmap_no_encount_ctrl(self):
        if not self.mem.pid:
            self.gmap_no_encount_ctrl_addr = None
            self.gmap_no_encount_ctrl_pid = None
            return None
        if self.gmap_no_encount_ctrl_pid == self.mem.pid and self.gmap_no_encount_ctrl_addr:
            magic = self.mem.read_u32(self.gmap_no_encount_ctrl_addr)
            if magic == GMAP_NO_ENCOUNT_MAGIC:
                return self.gmap_no_encount_ctrl_addr
        info = find_module_info(self.mem.pid, GMAP_NO_ENCOUNT_DLL)
        if not info:
            self.gmap_no_encount_ctrl_addr = None
            self.gmap_no_encount_ctrl_pid = self.mem.pid
            return None
        base, dll_path = info
        rva = read_pe_export_rva(dll_path, "g_gmap_no_encount_ctrl")
        if rva is None:
            self.gmap_no_encount_ctrl_addr = None
            self.gmap_no_encount_ctrl_pid = self.mem.pid
            return None
        addr = base + rva
        if self.mem.read_u32(addr) == GMAP_NO_ENCOUNT_MAGIC:
            self.gmap_no_encount_ctrl_addr = addr
            self.gmap_no_encount_ctrl_pid = self.mem.pid
            return addr
        return None

    def _on_toggle_gmap_no_encount(self):
        if not self.mem.attach("fefw.exe"):
            return
        addr = self._resolve_gmap_no_encount_ctrl()
        if not addr and self.var_gmap_no_encount.get():
            messagebox.showwarning(
                self._t("dlg.no_hook_dll"),
                self._t("msg.missing_hook_dll"),
            )
            return
        self._apply_gmap_no_encount()

    def _apply_gmap_no_encount(self):
        addr = self._resolve_gmap_no_encount_ctrl()
        if not addr:
            return
        want = 1 if self.var_gmap_no_encount.get() else 0
        cur = self.mem.read_u32(addr + 0x0C)
        if cur != want:
            self.mem.write_u32(addr + 0x0C, want)

    def _resolve_class_exam_pass_ctrl(self):
        if not self.mem.pid:
            self.class_exam_pass_ctrl_addr = None
            self.class_exam_pass_ctrl_pid = None
            return None
        if self.class_exam_pass_ctrl_pid == self.mem.pid and self.class_exam_pass_ctrl_addr:
            magic = self.mem.read_u32(self.class_exam_pass_ctrl_addr)
            if magic == CLASS_EXAM_PASS_MAGIC:
                return self.class_exam_pass_ctrl_addr
        info = find_module_info(self.mem.pid, CLASS_EXAM_PASS_DLL)
        if not info:
            self.class_exam_pass_ctrl_addr = None
            self.class_exam_pass_ctrl_pid = self.mem.pid
            return None
        base, dll_path = info
        rva = read_pe_export_rva(dll_path, "g_class_exam_pass_ctrl")
        if rva is None:
            self.class_exam_pass_ctrl_addr = None
            self.class_exam_pass_ctrl_pid = self.mem.pid
            return None
        addr = base + rva
        if self.mem.read_u32(addr) == CLASS_EXAM_PASS_MAGIC:
            self.class_exam_pass_ctrl_addr = addr
            self.class_exam_pass_ctrl_pid = self.mem.pid
            return addr
        return None

    def _on_toggle_class_exam_pass(self):
        if not self.mem.attach("fefw.exe"):
            return
        addr = self._resolve_class_exam_pass_ctrl()
        if not addr and self.var_class_exam_pass.get():
            messagebox.showwarning(
                self._t("dlg.no_hook_dll"),
                self._t("msg.missing_hook_dll"),
            )
            return
        self._apply_class_exam_pass()

    def _apply_class_exam_pass(self):
        addr = self._resolve_class_exam_pass_ctrl()
        if not addr:
            return
        want = 1 if self.var_class_exam_pass.get() else 0
        cur = self.mem.read_u32(addr + 0x0C)
        if cur != want:
            self.mem.write_u32(addr + 0x0C, want)

    @staticmethod
    def _parse_mult(var: tk.StringVar) -> int:
        try:
            v = int(var.get().strip())
        except Exception:
            return 1
        return max(1, min(99, v))

    def _resolve_exp_mastery_ctrl(self):
        if not self.mem.pid:
            self.exp_mastery_ctrl_addr = None
            self.exp_mastery_ctrl_pid = None
            return None
        if self.exp_mastery_ctrl_pid == self.mem.pid and self.exp_mastery_ctrl_addr:
            if self.mem.read_u32(self.exp_mastery_ctrl_addr) == EXP_MASTERY_MULT_MAGIC:
                return self.exp_mastery_ctrl_addr
        info = find_module_info(self.mem.pid, EXP_MASTERY_MULT_DLL)
        if not info:
            self.exp_mastery_ctrl_addr = None
            self.exp_mastery_ctrl_pid = self.mem.pid
            return None
        base, dll_path = info
        rva = read_pe_export_rva(dll_path, "g_exp_mastery_ctrl")
        if rva is None:
            self.exp_mastery_ctrl_addr = None
            self.exp_mastery_ctrl_pid = self.mem.pid
            return None
        addr = base + rva
        if self.mem.read_u32(addr) == EXP_MASTERY_MULT_MAGIC:
            self.exp_mastery_ctrl_addr = addr
            self.exp_mastery_ctrl_pid = self.mem.pid
            return addr
        return None

    def _sync_exp_mastery_ctrl(self):
        addr = self._resolve_exp_mastery_ctrl()
        if not addr:
            self.lbl_mult_ctrl.config(text=self._t("hook.disconnected"), foreground="#666666")
            return False
        self.lbl_mult_ctrl.config(text=self._t("hook.connected"), foreground="#137333")
        want = (
            self._parse_mult(self.var_exp_mult),
            self._parse_mult(self.var_class_mult),
            self._parse_mult(self.var_weapon_mult),
        )
        raw = self.mem.read_bytes(addr + 0x0C, 12)
        if not raw or struct.unpack("<3I", raw) != want:
            self.mem.write_bytes(addr + 0x0C, struct.pack("<3I", *want))
        return True

    def _on_change_mult(self):
        if not self.mem.attach("fefw.exe"):
            return
        if not self._sync_exp_mastery_ctrl():
            if any(
                self._parse_mult(v) > 1
                for v in (self.var_exp_mult, self.var_class_mult, self.var_weapon_mult)
            ):
                messagebox.showwarning(
                    self._t("dlg.no_hook_dll"),
                    self._t("msg.missing_hook_dll"),
                )

    def _reset_mults(self):
        self.var_exp_mult.set("1")
        self.var_class_mult.set("1")
        self.var_weapon_mult.set("1")
        if self.mem.attach("fefw.exe"):
            self._sync_exp_mastery_ctrl()

    @staticmethod
    def _parse_int_clamped(var: tk.StringVar, default: int, lo: int, hi: int) -> int:
        try:
            v = int(var.get().strip())
        except Exception:
            return default
        return max(lo, min(hi, v))

    def _resolve_level_up_ctrl(self):
        if not self.mem.pid:
            self.level_up_ctrl_addr = None
            self.level_up_ctrl_pid = None
            return None
        if self.level_up_ctrl_pid == self.mem.pid and self.level_up_ctrl_addr:
            if self.mem.read_u32(self.level_up_ctrl_addr) == LEVEL_UP_CTRL_MAGIC:
                return self.level_up_ctrl_addr
        info = find_module_info(self.mem.pid, LEVEL_UP_CTRL_DLL)
        if not info:
            self.level_up_ctrl_addr = None
            self.level_up_ctrl_pid = self.mem.pid
            return None
        base, dll_path = info
        rva = read_pe_export_rva(dll_path, "g_level_up_ctrl")
        if rva is None:
            self.level_up_ctrl_addr = None
            self.level_up_ctrl_pid = self.mem.pid
            return None
        addr = base + rva
        if self.mem.read_u32(addr) == LEVEL_UP_CTRL_MAGIC:
            self.level_up_ctrl_addr = addr
            self.level_up_ctrl_pid = self.mem.pid
            return addr
        return None

    def _sync_level_up_ctrl(self):
        addr = self._resolve_level_up_ctrl()
        if not addr:
            self.lbl_levelup_ctrl.config(text=self._t("hook.disconnected"), foreground="#666666")
            return False
        self.lbl_levelup_ctrl.config(text=self._t("hook.connected"), foreground="#137333")
        min_gains = (
            self._parse_int_clamped(self.var_levelup_min_gains, 4, 1, 9)
            if self.var_levelup_auto.get()
            else 0
        )
        max_attempts = self._parse_int_clamped(self.var_levelup_max_attempts, 50, 1, 200)
        want = (min_gains, max_attempts)
        raw = self.mem.read_bytes(addr + 0x0C, 8)
        if not raw or struct.unpack("<2I", raw) != want:
            self.mem.write_bytes(addr + 0x0C, struct.pack("<2I", *want))
        return True

    def _on_change_levelup_ctrl(self):
        if not self.mem.attach("fefw.exe"):
            return
        if not self._sync_level_up_ctrl() and self.var_levelup_auto.get():
            messagebox.showwarning(
                self._t("dlg.no_mod_dll"),
                self._t("msg.missing_lu_dll"),
            )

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
        messagebox.showinfo(self._t("dlg.done"), self._t("msg.refreshed_actions", n=n))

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

    def _read_unit_stat_model(self, unit: int):
        person_ptr = self.mem.read_u64(unit + OFF_UNIT_PERSON)
        if not person_ptr:
            return None
        job_ptr = self.mem.read_u64(unit + OFF_UNIT_JOB_ALT) or self.mem.read_u64(unit + OFF_UNIT_JOB) or 0
        cur_lv = self.mem.read_u8(unit + OFF_UNIT_LEVEL)
        stats_raw = self.mem.read_bytes(unit + OFF_UNIT_STATS, 18)
        if cur_lv is None or not stats_raw:
            return None
        bonuses = list(struct.unpack("<9h", stats_raw))
        total_exp = self.mem.read_u32(unit + OFF_UNIT_EXP) or 0
        cur_exp = max(0, min(99, total_exp - max(0, cur_lv - 1) * 100))
        cur_hp = self.mem.read_u16(unit + OFF_UNIT_HP)
        if cur_hp is None:
            cur_hp = 1

        force_ptr = self.mem.read_u64(unit + OFF_UNIT_FORCE)
        kind = self.mem.read_u8(force_ptr + OFF_FORCE_KIND) if force_ptr else None

        base_lv = self.mem.read_u8(person_ptr + OFF_PERSON_BASE_LV)
        if not base_lv:
            base_lv = 1
        stage = self.mem.read_u8(unit + OFF_UNIT_STAGE) or 0

        p_base_raw = self.mem.read_bytes(person_ptr + OFF_PERSON_BASE_STATS, 18)
        p_stage_raw = self.mem.read_bytes(person_ptr + OFF_PERSON_STAGE_STATS + stage * 0x16, 18)
        p_gr_raw = self.mem.read_bytes(person_ptr + OFF_PERSON_GROWTH, 18)
        p_cap_raw = self.mem.read_bytes(person_ptr + OFF_PERSON_CAPS, 18)
        if not (p_base_raw and p_gr_raw and p_cap_raw):
            return None

        p_base_vals = struct.unpack("<9h", p_base_raw)
        p_stage_vals = struct.unpack("<9h", p_stage_raw) if p_stage_raw else (0,) * 9
        p_gr_vals = struct.unpack("<9H", p_gr_raw)
        p_cap_vals = struct.unpack("<9h", p_cap_raw)

        j_alt_vals = j_base_vals = j_cap_vals = j_alt_gr_vals = j_gr_vals = None
        if job_ptr:
            j_alt_raw = self.mem.read_bytes(job_ptr + OFF_JOB_ALT_STATS, 18)
            j_base_raw = self.mem.read_bytes(job_ptr + OFF_JOB_BASE_STATS, 18)
            j_cap_raw = self.mem.read_bytes(job_ptr + OFF_JOB_CAPS, 18)
            j_alt_gr_raw = self.mem.read_bytes(job_ptr + OFF_JOB_ALT_GROWTH, 18)
            j_gr_raw = self.mem.read_bytes(job_ptr + OFF_JOB_GROWTH, 18)
            if j_alt_raw and j_base_raw and j_cap_raw and j_alt_gr_raw and j_gr_raw:
                j_alt_vals = struct.unpack("<9h", j_alt_raw)
                j_base_vals = struct.unpack("<9h", j_base_raw)
                j_cap_vals = struct.unpack("<9h", j_cap_raw)
                j_alt_gr_vals = struct.unpack("<9H", j_alt_gr_raw)
                j_gr_vals = struct.unpack("<9h", j_gr_raw)
            else:
                job_ptr = 0

        base_vals = []
        caps = []
        growths = []
        for i in range(9):
            p_base = p_base_vals[i]
            if p_base == 0 and job_ptr:
                p_base = j_alt_vals[i]
            j_base = j_base_vals[i] if job_ptr else 0
            base_vals.append(p_base + j_base + p_stage_vals[i])

            p_cap = p_cap_vals[i]
            j_cap = j_cap_vals[i] if job_ptr else p_cap
            caps.append(min(p_cap, j_cap) + j_base)

            p_gr = p_gr_vals[i]
            if p_gr == 0 and job_ptr:
                p_gr = j_alt_gr_vals[i]
            j_gr = j_gr_vals[i] if job_ptr else 0
            growths.append(p_gr + j_gr)

        return {
            "unit": unit,
            "person_ptr": person_ptr,
            "job_ptr": job_ptr,
            "kind": kind,
            "lv": cur_lv,
            "exp": cur_exp,
            "total_exp": total_exp,
            "cur_hp": cur_hp,
            "base_lv": base_lv,
            "bonuses": bonuses,
            "base_vals": base_vals,
            "caps": caps,
            "growths": growths,
        }

    def _compute_expected_bonuses(self, model: dict, target_lv: int):
        ups = max(0, target_lv - model["base_lv"])
        new_bonuses = [0] * 9
        for i in range(9):
            gain = max(0, (ups * model["growths"][i] + 50) // 100) if ups > 0 else 0
            max_gain = max(0, model["caps"][i] - model["base_vals"][i])
            new_bonuses[i] = min(gain, max_gain)
        new_max_hp = max(1, min(model["caps"][0], model["base_vals"][0] + new_bonuses[0]))
        return new_bonuses, new_max_hp

    def _restore_unit_normal_stats(self, unit: int) -> bool:
        model = self._read_unit_stat_model(unit)
        if not model:
            return False
        new_bonuses, new_max_hp = self._compute_expected_bonuses(model, model["lv"])

        if not self.mem.write_bytes(unit + OFF_UNIT_STATS, struct.pack("<9h", *new_bonuses)):
            return False
        self.mem.write_bytes(unit + OFF_UNIT_GROWTH_ACC, b"\x00" * 11)

        cur_hp = self.mem.read_u16(unit + OFF_UNIT_HP)
        if cur_hp is not None and cur_hp > new_max_hp:
            self.mem.write_u16(unit + OFF_UNIT_HP, new_max_hp)
            self.mem.write_u16(unit + OFF_UNIT_HP_PEAK_PAD, 0)
        self.peak_hp.pop((unit, model["person_ptr"]), None)
        self.peak_hp.pop(unit, None)
        return True

    def _read_weapon_mastery_cap_and_rank(self):
        begin = self.mem.read_u64(MAIN_BASE + OFF_WEAPON_RANK_TABLE)
        end = self.mem.read_u64(MAIN_BASE + OFF_WEAPON_RANK_TABLE + 8)
        if begin and end and end > begin and (end - begin) % 4 == 0:
            total = (end - begin) // 4
            if 0 < total <= 32:
                count = min(total, WEAPON_RANK_MAX)
                raw = self.mem.read_bytes(begin, count * 4)
                if raw and len(raw) == count * 4:
                    cap = struct.unpack_from("<i", raw, (count - 1) * 4)[0]
                    if 0 < cap <= 0xFFFF:
                        return cap, count
        return MASTERY_CAP, WEAPON_RANK_MAX

    def _max_unit_mastery(self, unit: int):
        cap, max_rank = self._read_weapon_mastery_cap_and_rank()
        exp_raw = struct.pack("<13H", *([cap] * 13))
        rank_raw = bytes([max_rank & 0xFF] * 13)
        ok_exp = self.mem.write_bytes(unit + OFF_UNIT_MASTERY, exp_raw)
        ok_rank = self.mem.write_bytes(unit + OFF_UNIT_WEAPON_RANK, rank_raw)

        ok_cls = True
        cls_begin = self.mem.read_u64(unit + OFF_UNIT_CLASS_MASTERY_BEGIN)
        cls_end = self.mem.read_u64(unit + OFF_UNIT_CLASS_MASTERY_END)
        if cls_begin and cls_end and cls_end > cls_begin:
            cls_size = cls_end - cls_begin
            if cls_size % 2 == 0 and cls_size <= 0x2000:
                cls_raw = self.mem.read_bytes(cls_begin, cls_size)
                if cls_raw and len(cls_raw) == cls_size:
                    count = cls_size // 2
                    vals = struct.unpack(f"<{count}H", cls_raw)
                    maxed = [(v & CLASS_MASTERY_FLAG_MASK) | CLASS_MASTERY_EXP_MASK for v in vals]
                    ok_cls = self.mem.write_bytes(cls_begin, struct.pack(f"<{count}H", *maxed))
                else:
                    ok_cls = False

        return bool(ok_exp and ok_rank and ok_cls)

    def _boost_all_stats(self):
        units = self._get_units_base()
        if not units:
            return
        n = 0
        for _, unit, _, kind, _ in self._iter_valid_units(units):
            if kind in (FORCE_PLAYER, FORCE_RESERVE):
                if self._boost_unit_stats(unit, 10):
                    n += 1
        messagebox.showinfo(self._t("dlg.done"), self._t("msg.boosted_all", n=n))

    def _restore_all_normal_stats(self):
        units = self._get_units_base()
        if not units:
            return
        if not messagebox.askyesno(
            self._t("dlg.confirm_restore"),
            self._t("msg.confirm_restore_all"),
        ):
            return
        n = 0
        for _, unit, _, kind, _ in self._iter_valid_units(units):
            if kind in (FORCE_PLAYER, FORCE_RESERVE):
                if self._restore_unit_normal_stats(unit):
                    n += 1
        self._on_select_unit()
        messagebox.showinfo(self._t("dlg.done"), self._t("msg.restored_all", n=n))

    def _max_all_mastery(self):
        units = self._get_units_base()
        if not units:
            return
        n = 0
        for _, unit, _, kind, _ in self._iter_valid_units(units):
            if kind in (FORCE_PLAYER, FORCE_RESERVE):
                if self._max_unit_mastery(unit):
                    n += 1
        messagebox.showinfo(self._t("dlg.done"), self._t("msg.maxed_mastery", n=n))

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
        messagebox.showinfo(self._t("dlg.done"), self._t("msg.set_exp99", n=n))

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
        stat_names = STAT_NAMES_I18N.get(self._ui_lang(), STAT_NAMES_I18N["en"])
        text = "  ".join(f"{name}:{val}" for name, val in zip(stat_names, vals))
        self.lbl_detail.config(text=text)
        if self._support_on_unit_change is not None:
            self._support_on_unit_change(unit)
        if self._mount_bond_on_unit_change is not None:
            self._mount_bond_on_unit_change(unit)
        if self._stat_on_unit_change is not None:
            self._stat_on_unit_change(unit)

    def _boost_selected_stats(self):
        unit = self._selected_unit_addr()
        if unit and self._boost_unit_stats(unit, 5):
            self._on_select_unit()

    def _restore_selected_normal_stats(self):
        unit = self._selected_unit_addr()
        if not unit:
            return
        if not messagebox.askyesno(
            self._t("dlg.confirm_restore"),
            self._t("msg.confirm_restore_one"),
        ):
            return
        if self._restore_unit_normal_stats(unit):
            self._on_select_unit()
            messagebox.showinfo(self._t("dlg.done"), self._t("msg.restored_one"))

    def _max_selected_mastery(self):
        unit = self._selected_unit_addr()
        if not unit:
            return
        if self._max_unit_mastery(unit):
            messagebox.showinfo(self._t("dlg.done"), self._t("msg.maxed_one_mastery"))

    def _current_name_lang(self) -> str:
        return self.name_lang_labels.get(self.var_name_lang.get(), "en")

    def _name_col_heading(self) -> str:
        return self._t("mon.col_name")

    def _on_change_name_lang(self, _event=None):
        self.tree.heading("name", text=self._name_col_heading())
        self.last_ui_refresh = 0.0
        if self._support_on_unit_change is not None and self.support_win and self.support_win.winfo_exists():
            unit = self._selected_unit_addr()
            if unit:
                self._support_on_unit_change(unit, force=True)
        if self._mount_bond_on_unit_change is not None and self.mount_bond_win and self.mount_bond_win.winfo_exists():
            self._mount_bond_on_unit_change(self._selected_unit_addr(), force=True)
        if self._stat_on_unit_change is not None and self.stat_win and self.stat_win.winfo_exists():
            unit = self._selected_unit_addr()
            if unit:
                self._stat_on_unit_change(unit, force=True)

    def _localize_person_name(self, raw_pid: str) -> str:
        if not raw_pid or raw_pid == "?":
            return raw_pid
        lookup_pid = f"PID_{raw_pid[4:]}" if raw_pid.startswith("RID_") else raw_pid
        lang = self._current_name_lang()
        entry = self.person_name_tables.get(lookup_pid) or self.person_name_tables.get(raw_pid)
        if entry:
            localized = entry.get(lang) or entry.get("ja") or entry.get("en") or entry.get("zh")
            if localized:
                return localized
        if lang == "zh" and lookup_pid.startswith("PID_"):
            short_pid = lookup_pid[4:]
            if short_pid in CHAR_CN_MAP:
                return CHAR_CN_MAP[short_pid]
        return raw_pid

    def _get_person_raw_pid(self, person_ptr: int) -> str:
        if not person_ptr:
            return ""
        raw_pid = self.name_cache.get(person_ptr)
        if raw_pid is None:
            name_ptr = self.mem.read_u64(person_ptr + 8)
            if not name_ptr:
                return ""
            raw = self.mem.read_bytes(name_ptr, 96)
            if not raw:
                return ""
            raw_pid = raw.split(b"\x00", 1)[0].decode("utf-8", "replace")
            self.name_cache[person_ptr] = raw_pid
        return raw_pid

    def _get_person_name(self, person_ptr: int) -> str:
        raw_pid = self._get_person_raw_pid(person_ptr)
        if not raw_pid:
            return "?"
        return self._localize_person_name(raw_pid)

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
            self.lbl_recall_ctrl.config(text=self._t("recall.no_dll"), foreground="#b00020")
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
        suffix = self._t("recall.ov_suffix", cnt=ov_cnt) if ov_cnt else ""
        if in_recall:
            self.lbl_recall_ctrl.config(text=self._t("recall.active", suffix=suffix), foreground="#137333")
        else:
            self.lbl_recall_ctrl.config(text=self._t("recall.ready", suffix=suffix), foreground="#0b5394")

    def _open_part3_recall_window(self):
        if self.part3_win and self.part3_win.winfo_exists():
            self.part3_win.lift()
            return
        if not self.part3_events_cache:
            self.part3_events_cache = load_part3_recall_events()
        events = self.part3_events_cache
        if not events:
            messagebox.showwarning(self._t("dlg.no_data"), self._t("p3.no_recall_bin"))
            return

        win = tk.Toplevel(self.root)
        win.title(self._t("p3.title"))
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

        lbl_ev = ttk.Label(right, text=self._t("p3.select_left"), font=("Microsoft YaHei UI", 10, "bold"))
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
        self._apply_gmap_no_encount()
        self._apply_class_exam_pass()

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
                ttk.Label(flags_frame, text=self._t("p3.no_flags")).pack(anchor="w", padx=6, pady=6)
                return
            for r, fname in enumerate(flags):
                cur_val = self.recall_flag_overrides.get(fname, -1)
                v = tk.IntVar(value=cur_val)
                flag_vars[fname] = v
                row = ttk.Frame(flags_frame)
                row.pack(fill="x", pady=2, padx=4)
                ttk.Label(row, text=format_recall_flag(fname, self._ui_lang()), width=36, anchor="w").pack(side="left")
                ttk.Radiobutton(row, text=self._t("p3.flag_default"), variable=v, value=-1, command=apply_and_sync).pack(side="left", padx=2)
                ttk.Radiobutton(row, text=self._t("p3.flag_on"), variable=v, value=1, command=apply_and_sync).pack(side="left", padx=2)
                ttk.Radiobutton(row, text=self._t("p3.flag_off"), variable=v, value=0, command=apply_and_sync).pack(side="left", padx=2)

        def set_current_all(val: int):
            for fname, v in flag_vars.items():
                v.set(val)
            apply_and_sync()

        def clear_all_overrides():
            self.recall_flag_overrides.clear()
            for v in flag_vars.values():
                v.set(-1)
            self._sync_recall_ctrl()
        self._apply_gmap_no_encount()
        self._apply_class_exam_pass()

        ttk.Button(btn_bar, text=self._t("p3.all_on"), command=lambda: set_current_all(1)).pack(side="left", padx=(0, 6))
        ttk.Button(btn_bar, text=self._t("p3.all_default"), command=lambda: set_current_all(-1)).pack(side="left", padx=(0, 6))
        ttk.Button(btn_bar, text=self._t("p3.clear_all"), command=clear_all_overrides).pack(side="right")

        var_search.trace_add("write", refresh_list)
        lb.bind("<<ListboxSelect>>", render_event)
        refresh_list()
        if filtered_events:
            lb.selection_set(0)
            render_event()

    def _get_reliance_impl(self):
        mgr = self.mem.read_u64(MAIN_BASE + OFF_GMAP_PARAM_MGR)
        if not mgr:
            return None
        impl = self.mem.read_u64(mgr + OFF_RELIANCE_IMPL_PTR)
        return impl or None

    @staticmethod
    def _normalize_person_id(raw_id: str) -> str:
        if raw_id.startswith(("PID_", "RID_")):
            return raw_id[4:]
        return raw_id

    def _get_person_match_keys(self, person_ptr: int):
        if not person_ptr:
            return set(), set()
        ptrs = {person_ptr}
        alias_ptr = self.mem.read_u64(person_ptr + OFF_PERSON_RELIANCE_ALIAS)
        if alias_ptr and 0x10000 <= alias_ptr < 0x10000000000:
            ptrs.add(alias_ptr)
        pids = set()
        for ptr in ptrs:
            pid = self._get_person_raw_pid(ptr)
            if pid:
                pids.add(self._normalize_person_id(pid))
        return ptrs, pids

    def _collect_unit_force_map(self):
        ptr_map = {}
        pid_map = {}
        units = self._get_units_base()
        if not units:
            return ptr_map, pid_map
        force_labels = {
            FORCE_PLAYER: self._t("force.player"),
            FORCE_RESERVE: self._t("force.reserve"),
            FORCE_ALLY: self._t("force.ally"),
            FORCE_ENEMY: self._t("force.enemy"),
        }
        for _i, _u, person, kind, _block in self._iter_valid_units(units):
            label = force_labels.get(kind, self._t("force.other"))
            ptrs, pids = self._get_person_match_keys(person)
            for p in ptrs:
                ptr_map.setdefault(p, (kind, label))
            for pid in pids:
                pid_map.setdefault(pid, (kind, label))
        return ptr_map, pid_map

    def _read_unit_support_entries(self, unit_addr: int):
        if not unit_addr:
            return [], self._t("sup.err_no_unit")
        person_ptr = self.mem.read_u64(unit_addr + OFF_UNIT_PERSON)
        if not person_ptr:
            return [], self._t("sup.err_no_person")
        impl = self._get_reliance_impl()
        if not impl:
            return [], self._t("sup.err_no_data")
        begin = self.mem.read_u64(impl + OFF_RELIANCE_DATA_BEGIN)
        end = self.mem.read_u64(impl + OFF_RELIANCE_DATA_END)
        if not begin or not end or end <= begin:
            return [], self._t("sup.err_empty")
        total_bytes = end - begin
        if total_bytes > 0x200000 or total_bytes % RELIANCE_DATA_STRIDE != 0:
            return [], self._t("sup.err_bad_size", size=f"{total_bytes:#x}")
        raw = self.mem.read_bytes(begin, total_bytes)
        if not raw:
            return [], self._t("sup.err_read_fail")

        sel_ptrs, sel_pids = self._get_person_match_keys(person_ptr)
        ptr_map, pid_map = self._collect_unit_force_map()
        entries = []
        count = total_bytes // RELIANCE_DATA_STRIDE
        for idx in range(count):
            off = idx * RELIANCE_DATA_STRIDE
            pa, pb = struct.unpack_from("<QQ", raw, off + OFF_RELIANCE_PERSON_A)
            if not pa or not pb:
                continue
            pid_a = self._get_person_raw_pid(pa)
            pid_b = self._get_person_raw_pid(pb)
            norm_a = self._normalize_person_id(pid_a) if pid_a else ""
            norm_b = self._normalize_person_id(pid_b) if pid_b else ""
            match_a = (pa in sel_ptrs) or (norm_a in sel_pids)
            match_b = (pb in sel_ptrs) or (norm_b in sel_pids)
            if match_a == match_b:
                continue
            partner_ptr = pb if match_a else pa
            partner_pid = pid_b if match_a else pid_a
            partner_norm = norm_b if match_a else norm_a
            partner_name = self._localize_person_name(partner_pid) if partner_pid else "?"

            affinity = raw[off + OFF_RELIANCE_AFFINITY]
            rank = raw[off + OFF_RELIANCE_RANK]
            score, bonus_score = struct.unpack_from("<HH", raw, off + OFF_RELIANCE_SCORE)

            force_info = ptr_map.get(partner_ptr) or pid_map.get(partner_norm)
            kind = force_info[0] if force_info else -1
            status_label = force_info[1] if force_info else self._t("sup.not_in_party")

            entries.append(
                {
                    "addr": begin + off,
                    "partner_ptr": partner_ptr,
                    "partner_pid": partner_pid,
                    "partner_name": partner_name,
                    "kind": kind,
                    "status": status_label,
                    "affinity": affinity,
                    "rank": rank,
                    "score": score,
                    "bonus_score": bonus_score,
                }
            )
        entries.sort(key=lambda e: (0 if e["kind"] in (FORCE_PLAYER, FORCE_RESERVE) else 1, e["partner_name"]))
        return entries, ""

    def _write_support_entry(self, entry_addr: int, score: int, rank: int | None = None) -> bool:
        score = max(0, min(65535, int(score)))
        ok = self.mem.write_u16(entry_addr + OFF_RELIANCE_SCORE, score)
        if ok and rank is not None:
            rank = max(0, min(255, int(rank)))
            ok = self.mem.write_u8(entry_addr + OFF_RELIANCE_RANK, rank)
        return ok

    def _open_support_editor_window(self):
        unit = self._selected_unit_addr()
        if self.support_win and self.support_win.winfo_exists():
            self.support_win.lift()
            if unit and self._support_on_unit_change is not None:
                self._support_on_unit_change(unit, force=True)
            return
        if not unit:
            messagebox.showinfo(self._t("dlg.notice"), self._t("sup.select_unit_first"))
            return

        win = tk.Toplevel(self.root)
        win.title(self._t("sup.title"))
        win.geometry("760x560")
        win.minsize(660, 460)
        win.resizable(True, True)
        self.support_win = win

        state = {
            "unit_addr": unit,
            "all_entries": [],
            "visible_entries": [],
        }

        var_follow = tk.BooleanVar(value=True)
        var_only_party = tk.BooleanVar(value=False)
        var_search = tk.StringVar()
        var_score = tk.StringVar(value="3200")
        lang = self._ui_lang()
        aff_map = RELIANCE_AFFINITY_I18N.get(lang, RELIANCE_AFFINITY_I18N["en"])
        rank_map = RELIANCE_RANK_I18N.get(lang, RELIANCE_RANK_I18N["en"])
        no_change_lbl = self._t("sup.no_change")
        rank_options = {
            no_change_lbl: None,
            rank_map[1]: 1,
            rank_map[2]: 2,
            rank_map[3]: 3,
            rank_map[4]: 4,
            rank_map[5]: 5,
        }
        var_rank = tk.StringVar(value=no_change_lbl)

        top_bar = ttk.Frame(win)
        top_bar.pack(fill="x", padx=10, pady=(10, 4))
        lbl_unit = ttk.Label(top_bar, text=self._t("sup.cur_unit_empty"), font=("Microsoft YaHei UI", 10, "bold"))
        lbl_unit.pack(side="left")
        ttk.Checkbutton(top_bar, text=self._t("sup.follow_main"), variable=var_follow).pack(side="right")

        filter_bar = ttk.Frame(win)
        filter_bar.pack(fill="x", padx=10, pady=(0, 6))
        ttk.Label(filter_bar, text=self._t("sup.search_partner")).pack(side="left")
        ttk.Entry(filter_bar, textvariable=var_search, width=20).pack(side="left", padx=(4, 12))
        ttk.Checkbutton(filter_bar, text=self._t("sup.only_party"), variable=var_only_party).pack(side="left")
        ttk.Button(filter_bar, text=self._t("sup.refresh"), command=lambda: reload_entries()).pack(side="right")

        cols = ("partner", "status", "affinity", "rank", "score")
        tree_frame = ttk.Frame(win)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        stree = ttk.Treeview(tree_frame, columns=cols, show="headings", selectmode="extended")
        stree.heading("partner", text=self._t("sup.col_partner"))
        stree.heading("status", text=self._t("sup.col_status"))
        stree.heading("affinity", text=self._t("sup.col_affinity"))
        stree.heading("rank", text=self._t("sup.col_rank"))
        stree.heading("score", text=self._t("sup.col_score"))
        stree.column("partner", width=220, anchor="w")
        stree.column("status", width=100, anchor="center")
        stree.column("affinity", width=80, anchor="center")
        stree.column("rank", width=90, anchor="center")
        stree.column("score", width=110, anchor="center")
        ysb = ttk.Scrollbar(tree_frame, orient="vertical", command=stree.yview)
        stree.configure(yscrollcommand=ysb.set)
        stree.pack(side="left", fill="both", expand=True)
        ysb.pack(side="right", fill="y")

        edit_box = ttk.LabelFrame(win, text=self._t("sup.edit_box"))
        edit_box.pack(fill="x", padx=10, pady=(0, 6))

        row1 = ttk.Frame(edit_box)
        row1.pack(fill="x", padx=8, pady=(6, 4))
        ttk.Label(row1, text=self._t("sup.score_lbl")).pack(side="left")
        ent_score = ttk.Entry(row1, textvariable=var_score, width=10, justify="right")
        ent_score.pack(side="left", padx=(4, 12))
        ttk.Label(row1, text=self._t("sup.rank_lbl")).pack(side="left")
        ttk.Combobox(
            row1,
            textvariable=var_rank,
            values=list(rank_options.keys()),
            state="readonly",
            width=10,
        ).pack(side="left", padx=(4, 12))
        ttk.Button(row1, text=self._t("sup.apply_sel"), command=lambda: apply_to_selected()).pack(side="left", padx=(0, 6))
        ttk.Button(row1, text=self._t("sup.apply_all"), command=lambda: apply_to_all()).pack(side="left")

        row2 = ttk.Frame(edit_box)
        row2.pack(fill="x", padx=8, pady=(0, 6))
        ttk.Label(row2, text=self._t("sup.quick_lbl")).pack(side="left", padx=(0, 6))
        ttk.Button(row2, text=self._t("sup.clear_zero"), command=lambda: apply_preset(0, 1)).pack(side="left", padx=(0, 4))
        ttk.Button(row2, text="C (400)", command=lambda: apply_preset(400, 2)).pack(side="left", padx=(0, 4))
        ttk.Button(row2, text="B (1400)", command=lambda: apply_preset(1400, 3)).pack(side="left", padx=(0, 4))
        ttk.Button(row2, text="A (2400)", command=lambda: apply_preset(2400, 4)).pack(side="left", padx=(0, 4))
        ttk.Button(row2, text="S (3200)", command=lambda: apply_preset(3200, 5)).pack(side="left", padx=(0, 12))
        ttk.Button(row2, text=self._t("sup.sel_all"), command=lambda: stree.selection_set(stree.get_children())).pack(side="right")
        ttk.Button(row2, text=self._t("sup.desel"), command=lambda: stree.selection_remove(*stree.selection())).pack(side="right", padx=(0, 6))

        lbl_status = ttk.Label(win, text=self._t("sup.tip_default"), foreground="#555555")
        lbl_status.pack(anchor="w", padx=10, pady=(0, 8))

        def refresh_table():
            q = var_search.get().strip().lower()
            only_party = var_only_party.get()
            selected_addrs = {
                state["visible_entries"][int(iid)]["addr"]
                for iid in stree.selection()
                if iid.isdigit() and int(iid) < len(state["visible_entries"])
            }
            stree.delete(*stree.get_children())
            visible = []
            for e in state["all_entries"]:
                if only_party and e["kind"] not in (FORCE_PLAYER, FORCE_RESERVE):
                    continue
                if q and q not in e["partner_name"].lower() and q not in e["partner_pid"].lower():
                    continue
                visible.append(e)
            state["visible_entries"] = visible
            to_select = []
            for idx, e in enumerate(visible):
                aff_str = aff_map.get(e["affinity"], str(e["affinity"]))
                rank_str = rank_map.get(e["rank"], str(e["rank"]))
                iid = str(idx)
                stree.insert("", "end", iid=iid, values=(e["partner_name"], e["status"], aff_str, rank_str, e["score"]))
                if e["addr"] in selected_addrs:
                    to_select.append(iid)
            if to_select:
                stree.selection_set(to_select)

        def reload_entries():
            u = state["unit_addr"]
            person_ptr = self.mem.read_u64(u + OFF_UNIT_PERSON) if u else 0
            uname = self._get_person_name(person_ptr) if person_ptr else "-"
            upid = self._get_person_raw_pid(person_ptr) if person_ptr else ""
            lbl_unit.config(text=self._t("sup.cur_unit_val", name=uname) + (f" ({upid})" if upid else ""))
            entries, err = self._read_unit_support_entries(u)
            state["all_entries"] = entries
            refresh_table()
            if err:
                lbl_status.config(text=err, foreground="#b00020")
            else:
                lbl_status.config(text=self._t("sup.loaded_cnt", total=len(entries), vis=len(state["visible_entries"])), foreground="#555555")

        def parse_inputs():
            try:
                val = int(var_score.get().strip())
                if not (0 <= val <= 65535):
                    raise ValueError
            except ValueError:
                messagebox.showwarning(self._t("dlg.invalid_input"), self._t("sup.invalid_score"), parent=win)
                return None, None
            return val, rank_options.get(var_rank.get())

        def apply_entries(entries, score: int, rank: int | None):
            if not entries:
                messagebox.showinfo(self._t("dlg.notice"), self._t("sup.no_entries"), parent=win)
                return
            ok_cnt = 0
            for e in entries:
                if self._write_support_entry(e["addr"], score, rank):
                    ok_cnt += 1
            reload_entries()
            rank_msg = self._t("sup.rank_msg", rank=rank) if rank is not None else ""
            lbl_status.config(text=self._t("sup.updated_cnt", cnt=ok_cnt, score=score, rank_msg=rank_msg), foreground="#1b5e20")

        def apply_to_selected():
            sel = stree.selection()
            if not sel:
                messagebox.showinfo(self._t("dlg.notice"), self._t("sup.select_or_all"), parent=win)
                return
            score, rank = parse_inputs()
            if score is None:
                return
            targets = [state["visible_entries"][int(iid)] for iid in sel if iid.isdigit() and int(iid) < len(state["visible_entries"])]
            apply_entries(targets, score, rank)

        def apply_to_all():
            score, rank = parse_inputs()
            if score is None:
                return
            apply_entries(list(state["visible_entries"]), score, rank)

        def apply_preset(score: int, rank: int | None):
            sel = stree.selection()
            if not sel:
                messagebox.showinfo(self._t("dlg.notice"), self._t("sup.select_one"), parent=win)
                return
            var_score.set(str(score))
            if rank is not None:
                for label, rval in rank_options.items():
                    if rval == rank:
                        var_rank.set(label)
                        break
            targets = [state["visible_entries"][int(iid)] for iid in sel if iid.isdigit() and int(iid) < len(state["visible_entries"])]
            apply_entries(targets, score, rank)

        def on_double_click(_event=None):
            sel = stree.selection()
            if not sel:
                return
            iid = sel[0]
            if iid.isdigit() and int(iid) < len(state["visible_entries"]):
                e = state["visible_entries"][int(iid)]
                var_score.set(str(e["score"]))
                for label, rval in rank_options.items():
                    if rval == e["rank"]:
                        var_rank.set(label)
                        break

        def on_unit_change(new_unit: int, force: bool = False):
            if not win.winfo_exists():
                return
            if not force and (not var_follow.get() or new_unit == state["unit_addr"]):
                return
            state["unit_addr"] = new_unit
            reload_entries()

        def on_close_win():
            self._support_on_unit_change = None
            win.destroy()

        self._support_on_unit_change = on_unit_change
        win.protocol("WM_DELETE_WINDOW", on_close_win)
        stree.bind("<Double-1>", on_double_click)
        ent_score.bind("<Return>", lambda _e: apply_to_selected())
        var_search.trace_add("write", lambda *_: refresh_table())
        var_only_party.trace_add("write", lambda *_: refresh_table())
        reload_entries()

    @staticmethod
    def _calc_ride_bond_lv(exp: int) -> int:
        lv = 1
        for thr in RIDE_BOND_THRESHOLDS[1:]:
            if exp >= thr:
                lv += 1
        return lv

    def _get_ride_display_name(self, ride_id: int) -> str:
        cached = self.ride_data_cache.get(ride_id)
        if cached is None:
            rid = f"Ride#{ride_id}"
            mrid = ""
            rt = self.mem.read_u64(MAIN_BASE + OFF_RIDE_TABLE)
            arr = self.mem.read_u64(rt + 0x40) if rt else 0
            entry = self.mem.read_u64(arr + ride_id * 8) if arr else 0
            if entry:
                rid_ptr = self.mem.read_u64(entry + 0x08)
                mrid_ptr = self.mem.read_u64(entry + 0x28)
                if rid_ptr:
                    raw = self.mem.read_bytes(rid_ptr, 64)
                    if raw:
                        rid = raw.split(b"\x00", 1)[0].decode("utf-8", "replace") or rid
                if mrid_ptr:
                    raw = self.mem.read_bytes(mrid_ptr, 64)
                    if raw:
                        mrid = raw.split(b"\x00", 1)[0].decode("utf-8", "replace")
            cached = (rid, mrid)
            self.ride_data_cache[ride_id] = cached
        rid, mrid = cached
        lang = self._current_name_lang()
        if mrid and mrid in self.ride_name_tables:
            entry = self.ride_name_tables[mrid]
            localized = entry.get(lang) or entry.get("ja") or entry.get("en") or entry.get("zh")
            if localized:
                return localized
        return rid[4:] if rid.startswith("RID_") else rid

    def _read_ride_tree_nodes(self, tree_addr: int):
        """Traverse std::map<uint8_t person_id, int32_t exp> at tree_addr."""
        hdr = self.mem.read_bytes(tree_addr, 24)
        if not hdr:
            return []
        _begin, root, size = struct.unpack("<QQQ", hdr)
        if not root or size == 0 or size > 256:
            return []
        nodes = []
        stack = [root]
        visited = set()
        while stack and len(visited) < 256:
            node = stack.pop()
            if not node or node in visited or node < 0x10000:
                continue
            visited.add(node)
            nraw = self.mem.read_bytes(node, 0x20)
            if not nraw:
                continue
            left, right = struct.unpack_from("<QQ", nraw, OFF_RIDE_NODE_LEFT)
            pid_byte = nraw[OFF_RIDE_NODE_PERSON_ID]
            exp = struct.unpack_from("<i", nraw, OFF_RIDE_NODE_EXP)[0]
            if right:
                stack.append(right)
            nodes.append((node, pid_byte, exp))
            if left:
                stack.append(left)
        nodes.sort(key=lambda x: x[1])
        return nodes

    def _get_ride_pool_base(self):
        p2 = self.mem.read_u64(MAIN_BASE + OFF_RIDE_POOL_PTR)
        if not p2:
            return None
        p3 = self.mem.read_u64(p2 + 0x08)
        if not p3:
            return None
        pool = self.mem.read_u64(p3 + 0x78)
        return pool or None

    def _read_mount_bond_entries(self):
        pool = self._get_ride_pool_base()
        if not pool:
            return [], self._t("mb.err_no_pool")
        pool_raw = self.mem.read_bytes(pool, RIDE_POOL_COUNT * UNIT_RIDE_STRIDE)
        if not pool_raw:
            return [], self._t("mb.err_no_pool")

        pid_byte_to_info = {}
        equipped_by_key = {}
        units = self._get_units_base()
        if units:
            for _i, u_addr, person, _kind, _block in self._iter_valid_units(units):
                pid_byte = self.mem.read_u8(person + OFF_PERSON_ID_BYTE)
                uname = self._get_person_name(person)
                raw_pid = self._get_person_raw_pid(person) or ""
                if pid_byte is not None:
                    pid_byte_to_info.setdefault(pid_byte, (u_addr, uname, raw_pid))
                uride_raw = self.mem.read_bytes(u_addr + OFF_UNIT_RIDE, 16)
                if uride_raw and uride_raw[0] != 0:
                    uq0, uq8 = struct.unpack("<QQ", uride_raw)
                    unit_nodes = {
                        p_id: n_addr
                        for n_addr, p_id, _exp in self._read_ride_tree_nodes(u_addr + OFF_UNIT_RIDE + OFF_RIDE_BOND_TREE)
                    }
                    equipped_by_key[(uq0, uq8)] = (u_addr, uname, pid_byte, unit_nodes)

        entries = []
        for slot in range(RIDE_POOL_COUNT):
            off = slot * UNIT_RIDE_STRIDE
            ride_id = pool_raw[off + OFF_RIDE_ID]
            if ride_id == 0:
                continue
            q0, q8 = struct.unpack_from("<QQ", pool_raw, off)
            mount_name = self._get_ride_display_name(ride_id)
            eq_info = equipped_by_key.get((q0, q8))
            eq_unit_addr = eq_info[0] if eq_info else 0
            eq_unit_name = eq_info[1] if eq_info else self._t("mb.unequipped")
            eq_unit_nodes = eq_info[3] if eq_info else {}

            nodes = self._read_ride_tree_nodes(pool + off + OFF_RIDE_BOND_TREE)
            if not nodes:
                entries.append(
                    {
                        "slot": slot,
                        "ride_id": ride_id,
                        "mount_name": mount_name,
                        "equipped_addr": eq_unit_addr,
                        "equipped_name": eq_unit_name,
                        "person_id": None,
                        "unit_addr": eq_unit_addr,
                        "unit_name": self._t("mb.no_record"),
                        "raw_pid": "",
                        "node_addr": None,
                        "unit_node_addr": None,
                        "exp": None,
                        "lv": None,
                    }
                )
            else:
                for node_addr, pid_byte, exp in nodes:
                    uinfo = pid_byte_to_info.get(pid_byte)
                    u_addr = uinfo[0] if uinfo else 0
                    u_name = uinfo[1] if uinfo else f"ID {pid_byte}"
                    raw_pid = uinfo[2] if uinfo else ""
                    entries.append(
                        {
                            "slot": slot,
                            "ride_id": ride_id,
                            "mount_name": mount_name,
                            "equipped_addr": eq_unit_addr,
                            "equipped_name": eq_unit_name,
                            "person_id": pid_byte,
                            "unit_addr": u_addr,
                            "unit_name": u_name,
                            "raw_pid": raw_pid,
                            "node_addr": node_addr,
                            "unit_node_addr": eq_unit_nodes.get(pid_byte),
                            "exp": exp,
                            "lv": self._calc_ride_bond_lv(exp),
                        }
                    )
        return entries, None

    def _write_mount_bond_exp(self, entry: dict, new_exp: int) -> bool:
        node_addr = entry.get("node_addr")
        if not node_addr:
            return False
        data = struct.pack("<i", new_exp)
        ok = self.mem.write_bytes(node_addr + OFF_RIDE_NODE_EXP, data)
        unit_node = entry.get("unit_node_addr")
        if ok and unit_node:
            self.mem.write_bytes(unit_node + OFF_RIDE_NODE_EXP, data)
        if ok:
            entry["exp"] = new_exp
            entry["lv"] = self._calc_ride_bond_lv(new_exp)
        return ok

    def _open_mount_bond_editor_window(self):
        if self.mount_bond_win and self.mount_bond_win.winfo_exists():
            self.mount_bond_win.lift()
            if self._mount_bond_on_unit_change is not None:
                self._mount_bond_on_unit_change(self._selected_unit_addr(), force=True)
            return

        win = tk.Toplevel(self.root)
        win.title(self._t("mb.title"))
        win.geometry("820x560")
        win.minsize(700, 460)
        win.resizable(True, True)
        self.mount_bond_win = win

        state = {
            "unit_addr": self._selected_unit_addr(),
            "all_entries": [],
            "visible_entries": [],
        }

        var_only_records = tk.BooleanVar(value=False)
        var_follow_unit = tk.BooleanVar(value=False)
        var_search = tk.StringVar()
        var_exp = tk.StringVar(value="140")

        filter_bar = ttk.Frame(win)
        filter_bar.pack(fill="x", padx=10, pady=(10, 6))
        ttk.Label(filter_bar, text=self._t("mb.search")).pack(side="left")
        ttk.Entry(filter_bar, textvariable=var_search, width=20).pack(side="left", padx=(4, 12))
        ttk.Checkbutton(filter_bar, text=self._t("mb.only_with_records"), variable=var_only_records).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(filter_bar, text=self._t("mb.follow_unit"), variable=var_follow_unit).pack(side="left")
        ttk.Button(filter_bar, text=self._t("mb.refresh"), command=lambda: reload_entries()).pack(side="right")

        ttk.Label(win, text=self._t("mb.tip_default"), foreground="#0b5394", wraplength=790, justify="left").pack(
            anchor="w", padx=10, pady=(0, 6)
        )

        cols = ("slot", "mount", "equipped", "unit", "lv", "exp")
        tree_frame = ttk.Frame(win)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        mtree = ttk.Treeview(tree_frame, columns=cols, show="headings", selectmode="extended")
        mtree.heading("slot", text=self._t("mb.col_slot"))
        mtree.heading("mount", text=self._t("mb.col_mount"))
        mtree.heading("equipped", text=self._t("mb.col_equipped"))
        mtree.heading("unit", text=self._t("mb.col_unit"))
        mtree.heading("lv", text=self._t("mb.col_lv"))
        mtree.heading("exp", text=self._t("mb.col_exp"))
        mtree.column("slot", width=55, anchor="center")
        mtree.column("mount", width=180, anchor="w")
        mtree.column("equipped", width=130, anchor="center")
        mtree.column("unit", width=150, anchor="center")
        mtree.column("lv", width=80, anchor="center")
        mtree.column("exp", width=95, anchor="center")
        ysb = ttk.Scrollbar(tree_frame, orient="vertical", command=mtree.yview)
        mtree.configure(yscrollcommand=ysb.set)
        mtree.pack(side="left", fill="both", expand=True)
        ysb.pack(side="right", fill="y")

        edit_box = ttk.LabelFrame(win, text=self._t("mb.edit_box"))
        edit_box.pack(fill="x", padx=10, pady=(0, 6))

        row1 = ttk.Frame(edit_box)
        row1.pack(fill="x", padx=8, pady=(6, 4))
        ttk.Label(row1, text=self._t("mb.exp_lbl")).pack(side="left")
        ent_exp = ttk.Entry(row1, textvariable=var_exp, width=10, justify="right")
        ent_exp.pack(side="left", padx=(4, 12))
        ttk.Button(row1, text=self._t("mb.apply_sel"), command=lambda: apply_to_selected()).pack(side="left", padx=(0, 6))
        ttk.Button(row1, text=self._t("mb.apply_all"), command=lambda: apply_to_all()).pack(side="left")

        row2 = ttk.Frame(edit_box)
        row2.pack(fill="x", padx=8, pady=(0, 6))
        ttk.Label(row2, text=self._t("mb.quick_lbl")).pack(side="left", padx=(0, 6))
        for lv_idx, thr in enumerate(RIDE_BOND_THRESHOLDS, start=1):
            ttk.Button(
                row2,
                text=f"Lv.{lv_idx} ({thr})",
                command=lambda v=thr: apply_preset(v),
            ).pack(side="left", padx=(0, 4))
        ttk.Button(row2, text=self._t("mb.sel_all"), command=lambda: mtree.selection_set(mtree.get_children())).pack(side="right")
        ttk.Button(row2, text=self._t("mb.desel"), command=lambda: mtree.selection_remove(*mtree.selection())).pack(side="right", padx=(0, 6))

        lbl_status = ttk.Label(win, text=self._t("mb.tip_default"), foreground="#555555")
        lbl_status.pack(anchor="w", padx=10, pady=(0, 8))

        def refresh_table():
            q = var_search.get().strip().lower()
            only_rec = var_only_records.get()
            follow_u = state["unit_addr"] if var_follow_unit.get() else 0
            selected_keys = {
                (
                    state["visible_entries"][int(iid)]["slot"],
                    state["visible_entries"][int(iid)]["person_id"],
                )
                for iid in mtree.selection()
                if iid.isdigit() and int(iid) < len(state["visible_entries"])
            }
            mtree.delete(*mtree.get_children())
            visible = []
            for e in state["all_entries"]:
                if only_rec and e["node_addr"] is None:
                    continue
                if follow_u and e["unit_addr"] != follow_u and e["equipped_addr"] != follow_u:
                    continue
                if q:
                    hay = f"{e['mount_name']} {e['equipped_name']} {e['unit_name']} {e['raw_pid']}".lower()
                    if q not in hay:
                        continue
                visible.append(e)
            state["visible_entries"] = visible
            to_select = []
            for idx, e in enumerate(visible):
                lv_str = f"Lv.{e['lv']}" if e["lv"] is not None else "-"
                exp_str = str(e["exp"]) if e["exp"] is not None else "-"
                iid = str(idx)
                mtree.insert(
                    "",
                    "end",
                    iid=iid,
                    values=(e["slot"] + 1, e["mount_name"], e["equipped_name"], e["unit_name"], lv_str, exp_str),
                )
                if (e["slot"], e["person_id"]) in selected_keys:
                    to_select.append(iid)
            if to_select:
                mtree.selection_set(to_select)

        def reload_entries():
            entries, err = self._read_mount_bond_entries()
            state["all_entries"] = entries
            refresh_table()
            if err:
                lbl_status.config(text=err, foreground="#b00020")
            else:
                edit_cnt = sum(1 for e in state["visible_entries"] if e["node_addr"] is not None)
                lbl_status.config(
                    text=self._t("mb.loaded_cnt", total=len(entries), vis=len(state["visible_entries"]), edit=edit_cnt),
                    foreground="#555555",
                )

        def parse_exp():
            try:
                val = int(var_exp.get().strip(), 0)
            except ValueError:
                messagebox.showerror(self._t("dlg.error"), self._t("mb.invalid_exp"), parent=win)
                return None
            if not (0 <= val <= 9999):
                messagebox.showerror(self._t("dlg.error"), self._t("mb.invalid_exp"), parent=win)
                return None
            return val

        def write_entries(target_entries, exp_val: int):
            editable = [e for e in target_entries if e["node_addr"] is not None]
            if not editable:
                messagebox.showinfo(self._t("dlg.notice"), self._t("mb.no_editable"), parent=win)
                return
            changed = sum(1 for e in editable if self._write_mount_bond_exp(e, exp_val))
            refresh_table()
            lv = self._calc_ride_bond_lv(exp_val)
            lbl_status.config(text=self._t("mb.updated_cnt", cnt=changed, exp=exp_val, lv=lv), foreground="#0b5394")

        def apply_to_selected():
            exp_val = parse_exp()
            if exp_val is None:
                return
            sel = [
                state["visible_entries"][int(iid)]
                for iid in mtree.selection()
                if iid.isdigit() and int(iid) < len(state["visible_entries"])
            ]
            if not sel:
                messagebox.showinfo(self._t("dlg.notice"), self._t("mb.select_one"), parent=win)
                return
            write_entries(sel, exp_val)

        def apply_to_all():
            exp_val = parse_exp()
            if exp_val is None:
                return
            write_entries(state["visible_entries"], exp_val)

        def apply_preset(exp_val: int):
            var_exp.set(str(exp_val))
            sel = [
                state["visible_entries"][int(iid)]
                for iid in mtree.selection()
                if iid.isdigit() and int(iid) < len(state["visible_entries"])
            ]
            if not sel:
                messagebox.showinfo(self._t("dlg.notice"), self._t("mb.select_one"), parent=win)
                return
            write_entries(sel, exp_val)

        def on_double_click(_event):
            sel = mtree.selection()
            if not sel:
                return
            idx = int(sel[0])
            if 0 <= idx < len(state["visible_entries"]):
                e = state["visible_entries"][idx]
                if e["exp"] is not None:
                    var_exp.set(str(e["exp"]))
                ent_exp.focus_set()
                ent_exp.select_range(0, tk.END)

        def on_unit_change(new_unit: int, force: bool = False):
            if not win.winfo_exists():
                return
            state["unit_addr"] = new_unit
            if force:
                reload_entries()
            elif var_follow_unit.get():
                refresh_table()

        def on_close_win():
            self._mount_bond_on_unit_change = None
            win.destroy()

        self._mount_bond_on_unit_change = on_unit_change
        win.protocol("WM_DELETE_WINDOW", on_close_win)
        mtree.bind("<Double-1>", on_double_click)
        ent_exp.bind("<Return>", lambda _e: apply_to_selected())
        var_search.trace_add("write", lambda *_: refresh_table())
        var_only_records.trace_add("write", lambda *_: refresh_table())
        var_follow_unit.trace_add("write", lambda *_: refresh_table())
        reload_entries()

    def _open_stat_editor_window(self):
        unit = self._selected_unit_addr()
        if self.stat_win and self.stat_win.winfo_exists():
            self.stat_win.lift()
            if unit and self._stat_on_unit_change is not None:
                self._stat_on_unit_change(unit, force=True)
            return
        if not unit:
            messagebox.showinfo(self._t("dlg.notice"), self._t("sup.select_unit_first"))
            return

        win = tk.Toplevel(self.root)
        win.title(self._t("stat.title"))
        win.geometry("560x560")
        win.minsize(520, 500)
        win.resizable(True, True)
        self.stat_win = win

        state = {
            "unit_addr": unit,
            "model": None,
            "syncing": False,
        }

        var_follow = tk.BooleanVar(value=True)
        var_lv = tk.StringVar(value="1")
        var_exp = tk.StringVar(value="0")
        var_cur_hp = tk.StringVar(value="1")
        var_status = tk.StringVar(value="")

        top_bar = ttk.Frame(win)
        top_bar.pack(fill="x", padx=12, pady=(10, 4))
        lbl_unit = ttk.Label(top_bar, text=self._t("stat.cur_unit_empty"), font=("Microsoft YaHei UI", 10, "bold"))
        lbl_unit.pack(side="left")
        ttk.Button(top_bar, text=self._t("stat.refresh"), command=lambda: reload_unit()).pack(side="right")
        ttk.Checkbutton(top_bar, text=self._t("stat.follow_main"), variable=var_follow).pack(side="right", padx=(0, 8))

        basic_box = ttk.LabelFrame(win, text=self._t("stat.basic_box"))
        basic_box.pack(fill="x", padx=12, pady=(4, 6))
        basic_row = ttk.Frame(basic_box)
        basic_row.pack(fill="x", padx=10, pady=8)

        ttk.Label(basic_row, text=self._t("stat.lv")).pack(side="left")
        sp_lv = ttk.Spinbox(basic_row, from_=1, to=99, textvariable=var_lv, width=5, justify="center")
        sp_lv.pack(side="left", padx=(4, 14))

        ttk.Label(basic_row, text=self._t("stat.exp")).pack(side="left")
        sp_exp = ttk.Spinbox(basic_row, from_=0, to=99, textvariable=var_exp, width=5, justify="center")
        sp_exp.pack(side="left", padx=(4, 14))

        ttk.Label(basic_row, text=self._t("stat.cur_hp")).pack(side="left")
        sp_hp = ttk.Spinbox(basic_row, from_=1, to=999, textvariable=var_cur_hp, width=6, justify="center")
        sp_hp.pack(side="left", padx=(4, 8))

        def set_full_hp():
            try:
                max_hp = max(1, int(stat_rows[0]["var_total"].get().strip()))
                var_cur_hp.set(str(max_hp))
            except ValueError:
                pass

        ttk.Button(basic_row, text=self._t("stat.full_hp"), command=set_full_hp).pack(side="left")

        table_box = ttk.LabelFrame(win, text=self._t("stat.table_box"))
        table_box.pack(fill="both", expand=True, padx=12, pady=(0, 6))

        grid = ttk.Frame(table_box)
        grid.pack(fill="both", expand=True, padx=10, pady=8)
        for col_idx, weight in ((0, 2), (1, 1), (2, 2), (3, 2), (4, 1)):
            grid.columnconfigure(col_idx, weight=weight)

        headers = (
            self._t("stat.col_stat"),
            self._t("stat.col_base"),
            self._t("stat.col_bonus"),
            self._t("stat.col_total"),
            self._t("stat.col_cap"),
        )
        for col_idx, htext in enumerate(headers):
            ttk.Label(grid, text=htext, font=("Microsoft YaHei UI", 9, "bold")).grid(
                row=0, column=col_idx, padx=4, pady=(0, 6), sticky="w" if col_idx == 0 else ""
            )

        stat_names = STAT_NAMES_I18N.get(self._ui_lang(), STAT_NAMES_I18N["en"])
        stat_rows = []

        def on_bonus_changed(idx: int):
            if state["syncing"] or not state["model"]:
                return
            raw = stat_rows[idx]["var_bonus"].get().strip()
            if not raw or raw == "-":
                return
            try:
                bonus = int(raw)
            except ValueError:
                return
            base_val = state["model"]["base_vals"][idx]
            state["syncing"] = True
            try:
                stat_rows[idx]["var_total"].set(str(base_val + bonus))
            finally:
                state["syncing"] = False

        def on_total_changed(idx: int):
            if state["syncing"] or not state["model"]:
                return
            raw = stat_rows[idx]["var_total"].get().strip()
            if not raw or raw == "-":
                return
            try:
                total = int(raw)
            except ValueError:
                return
            base_val = state["model"]["base_vals"][idx]
            state["syncing"] = True
            try:
                stat_rows[idx]["var_bonus"].set(str(total - base_val))
            finally:
                state["syncing"] = False

        for i in range(9):
            label_text = self._t("stat.hp_max_label") if i == 0 else stat_names[i]
            lbl_name = ttk.Label(grid, text=label_text)
            lbl_name.grid(row=i + 1, column=0, padx=4, pady=3, sticky="w")

            lbl_base = ttk.Label(grid, text="-", width=6, anchor="center")
            lbl_base.grid(row=i + 1, column=1, padx=4, pady=3)

            var_bonus = tk.StringVar(value="0")
            sp_bonus = ttk.Spinbox(grid, from_=-99, to=999, textvariable=var_bonus, width=7, justify="center")
            sp_bonus.grid(row=i + 1, column=2, padx=4, pady=3)

            var_total = tk.StringVar(value="0")
            sp_total = ttk.Spinbox(grid, from_=1, to=999, textvariable=var_total, width=7, justify="center")
            sp_total.grid(row=i + 1, column=3, padx=4, pady=3)

            lbl_cap = ttk.Label(grid, text="-", width=6, anchor="center")
            lbl_cap.grid(row=i + 1, column=4, padx=4, pady=3)

            var_bonus.trace_add("write", lambda *_args, idx=i: on_bonus_changed(idx))
            var_total.trace_add("write", lambda *_args, idx=i: on_total_changed(idx))

            stat_rows.append({
                "lbl_name": lbl_name,
                "lbl_base": lbl_base,
                "var_bonus": var_bonus,
                "var_total": var_total,
                "lbl_cap": lbl_cap,
            })

        preset_row = ttk.Frame(table_box)
        preset_row.pack(fill="x", padx=10, pady=(0, 8))

        def fill_bonuses(new_bonuses):
            if not state["model"]:
                return
            state["syncing"] = True
            try:
                for i in range(9):
                    b = int(new_bonuses[i])
                    base_val = state["model"]["base_vals"][i]
                    stat_rows[i]["var_bonus"].set(str(b))
                    stat_rows[i]["var_total"].set(str(base_val + b))
            finally:
                state["syncing"] = False

        def recalc_expected():
            if not state["model"]:
                return
            try:
                lv = max(1, min(99, int(var_lv.get().strip())))
            except ValueError:
                messagebox.showerror(self._t("dlg.error"), self._t("stat.err_invalid"), parent=win)
                return
            var_lv.set(str(lv))
            new_bonuses, _new_max_hp = self._compute_expected_bonuses(state["model"], lv)
            fill_bonuses(new_bonuses)

        def max_to_cap():
            if not state["model"]:
                return
            bonuses = [
                max(0, state["model"]["caps"][i] - state["model"]["base_vals"][i])
                for i in range(9)
            ]
            fill_bonuses(bonuses)

        def zero_bonuses():
            fill_bonuses([0] * 9)

        ttk.Button(preset_row, text=self._t("stat.btn_recalc"), command=recalc_expected).pack(side="left", padx=(0, 6))
        ttk.Button(preset_row, text=self._t("stat.btn_max_cap"), command=max_to_cap).pack(side="left", padx=(0, 6))
        ttk.Button(preset_row, text=self._t("stat.btn_zero_bonus"), command=zero_bonuses).pack(side="left")

        bottom_bar = ttk.Frame(win)
        bottom_bar.pack(fill="x", padx=12, pady=(2, 10))
        lbl_status = ttk.Label(bottom_bar, textvariable=var_status, foreground="#2e7d32")
        lbl_status.pack(side="left", fill="x", expand=True)

        def reload_unit():
            u = state["unit_addr"]
            model = self._read_unit_stat_model(u)
            if not model:
                state["model"] = None
                lbl_unit.config(text=self._t("stat.cur_unit_empty"))
                lbl_status.config(foreground="#c62828")
                var_status.set(self._t("stat.status_read_fail"))
                return
            state["model"] = model
            pname = self._get_person_name(model["person_ptr"])
            force_label = {
                FORCE_PLAYER: self._t("force.player"),
                FORCE_RESERVE: self._t("force.reserve"),
                FORCE_ENEMY: self._t("force.enemy"),
                FORCE_ALLY: self._t("force.ally"),
                FORCE_OTHER: self._t("force.other"),
            }.get(model["kind"], "-")
            lbl_unit.config(text=self._t("stat.cur_unit_fmt", name=pname, force=force_label))

            cur_stat_names = STAT_NAMES_I18N.get(self._ui_lang(), STAT_NAMES_I18N["en"])
            state["syncing"] = True
            try:
                var_lv.set(str(model["lv"]))
                var_exp.set(str(model["exp"]))
                var_cur_hp.set(str(model["cur_hp"]))
                for i in range(9):
                    stat_rows[i]["lbl_name"].config(text=self._t("stat.hp_max_label") if i == 0 else cur_stat_names[i])
                    stat_rows[i]["lbl_base"].config(text=str(model["base_vals"][i]))
                    stat_rows[i]["lbl_cap"].config(text=str(model["caps"][i]))
                    stat_rows[i]["var_bonus"].set(str(model["bonuses"][i]))
                    stat_rows[i]["var_total"].set(str(model["base_vals"][i] + model["bonuses"][i]))
            finally:
                state["syncing"] = False
            lbl_status.config(foreground="#2e7d32")
            var_status.set(self._t("stat.status_ready"))

        def apply_changes():
            if not state["model"]:
                return
            try:
                new_lv = max(1, min(99, int(var_lv.get().strip())))
                new_exp = max(0, min(99, int(var_exp.get().strip())))
                if new_lv >= 99:
                    new_exp = 0
                new_bonuses = []
                for i in range(9):
                    b = int(stat_rows[i]["var_bonus"].get().strip())
                    new_bonuses.append(max(-32768, min(32767, b)))
                new_max_hp = max(1, state["model"]["base_vals"][0] + new_bonuses[0])
                new_hp = max(1, min(new_max_hp, int(var_cur_hp.get().strip())))
            except ValueError:
                messagebox.showerror(self._t("dlg.error"), self._t("stat.err_invalid"), parent=win)
                return

            u = state["unit_addr"]
            total_exp = (new_lv - 1) * 100 + new_exp
            ok_lv = self.mem.write_u8(u + OFF_UNIT_LEVEL, new_lv)
            ok_exp = self.mem.write_u32(u + OFF_UNIT_EXP, total_exp)
            ok_stats = self.mem.write_bytes(u + OFF_UNIT_STATS, struct.pack("<9h", *new_bonuses))
            ok_hp = self.mem.write_u16(u + OFF_UNIT_HP, new_hp)
            if not (ok_lv and ok_exp and ok_stats and ok_hp):
                lbl_status.config(foreground="#c62828")
                var_status.set(self._t("stat.err_write"))
                messagebox.showerror(self._t("dlg.error"), self._t("stat.err_write"), parent=win)
                return

            self.mem.write_u16(u + OFF_UNIT_HP_PEAK_PAD, 0)
            key = (u, state["model"]["person_ptr"])
            self.peak_hp.pop(key, None)
            self.peak_hp.pop(u, None)
            self.exp_lock_state.pop(key, None)

            var_lv.set(str(new_lv))
            var_exp.set(str(new_exp))
            var_cur_hp.set(str(new_hp))
            self.last_ui_refresh = 0.0
            self._on_select_unit()
            lbl_status.config(foreground="#2e7d32")
            var_status.set(self._t("stat.status_applied", lv=new_lv, exp=new_exp, hp=new_hp, max_hp=new_max_hp))

        ttk.Button(bottom_bar, text=self._t("stat.btn_apply"), command=apply_changes).pack(side="right")

        def on_unit_change(new_unit: int, force: bool = False):
            if not win.winfo_exists():
                return
            if not force and (not var_follow.get() or new_unit == state["unit_addr"]):
                return
            state["unit_addr"] = new_unit
            reload_unit()

        def on_close_win():
            self._stat_on_unit_change = None
            win.destroy()

        self._stat_on_unit_change = on_unit_change
        win.protocol("WM_DELETE_WINDOW", on_close_win)
        for sp in (sp_lv, sp_exp, sp_hp):
            sp.bind("<Return>", lambda _e: apply_changes())
        reload_unit()

    def _recruit_backup_path(self) -> str:
        base_dir = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
        return os.path.join(base_dir, "recruit_backup.json")

    def _load_recruit_backups(self) -> dict:
        path = self._recruit_backup_path()
        if not os.path.exists(path):
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_recruit_backups(self):
        path = self._recruit_backup_path()
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.recruit_backups, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _read_guest_cstr(self, addr: int, max_len: int = 64) -> str:
        if not addr or not (0x10000 <= addr < 0x10000000000):
            return ""
        raw = self.mem.read_bytes(addr, max_len)
        if not raw:
            return ""
        return raw.split(b"\x00", 1)[0].decode("utf-8", "replace")

    def _find_party_unit_info_by_pid(self, target_pid: str):
        units = self._get_units_base()
        if not units:
            return None, None
        norm_target = self._normalize_person_id(target_pid)
        fallback = (None, None)
        for _i, unit, person, kind, _block in self._iter_valid_units(units):
            if kind not in (FORCE_PLAYER, FORCE_RESERVE, FORCE_OTHER):
                continue
            _ptrs, pids = self._get_person_match_keys(person)
            if norm_target in pids:
                if kind == FORCE_PLAYER:
                    return unit, kind
                if fallback[0] is None:
                    fallback = (unit, kind)
        return fallback

    def _find_party_unit_by_pid(self, target_pid: str):
        unit, _kind = self._find_party_unit_info_by_pid(target_pid)
        return unit

    def _backup_unit_snapshot(self, pid: str) -> bool:
        unit = self._find_party_unit_by_pid(pid)
        if not unit:
            return False
        stats_raw = self.mem.read_bytes(unit + OFF_UNIT_STATS, 18)
        growth_raw = self.mem.read_bytes(unit + OFF_UNIT_GROWTH_ACC, 11)
        mastery_raw = self.mem.read_bytes(unit + OFF_UNIT_MASTERY, 26)
        weapon_rank_raw = self.mem.read_bytes(unit + OFF_UNIT_WEAPON_RANK, 13)
        items_raw = self.mem.read_bytes(unit + 0x33C, 0xF0)
        if not stats_raw or not growth_raw or not mastery_raw:
            return False
        job_ptr = self.mem.read_u64(unit + OFF_UNIT_JOB) or 0
        job_alt_ptr = self.mem.read_u64(unit + OFF_UNIT_JOB_ALT) or 0
        jid = self._read_guest_cstr(self.mem.read_u64(job_ptr + 0x08) or 0) if job_ptr else ""
        self.recruit_backups[pid] = {
            "jid": jid,
            "job_ptr": job_ptr,
            "job_alt_ptr": job_alt_ptr,
            "level": self.mem.read_u8(unit + OFF_UNIT_LEVEL) or 1,
            "exp": self.mem.read_u32(unit + OFF_UNIT_EXP) or 0,
            "stage": self.mem.read_u8(unit + OFF_UNIT_STAGE) or 0,
            "hp": self.mem.read_u16(unit + OFF_UNIT_HP) or 1,
            "stats": list(struct.unpack("<9h", stats_raw)),
            "growth_acc": list(struct.unpack("<11b", growth_raw)),
            "mastery": list(struct.unpack("<13H", mastery_raw)),
            "weapon_rank": list(weapon_rank_raw) if weapon_rank_raw and len(weapon_rank_raw) == 13 else [],
            "items_hex": items_raw.hex() if items_raw else "",
        }
        self._save_recruit_backups()
        return True

    def _restore_unit_snapshot(self, pid: str) -> bool:
        snap = self.recruit_backups.get(pid)
        if not snap:
            return False
        unit = self._find_party_unit_by_pid(pid)
        if not unit:
            return False
        job_ptr = snap.get("job_ptr") or 0
        jid = snap.get("jid") or ""
        if job_ptr and jid:
            cur_jid = self._read_guest_cstr(self.mem.read_u64(job_ptr + 0x08) or 0)
            if cur_jid == jid:
                self.mem.write_u64(unit + OFF_UNIT_JOB, job_ptr)
                self.mem.write_u64(unit + OFF_UNIT_JOB_ALT, snap.get("job_alt_ptr") or 0)
        self.mem.write_u8(unit + OFF_UNIT_LEVEL, int(snap.get("level", 1)) & 0xFF)
        self.mem.write_u32(unit + OFF_UNIT_EXP, int(snap.get("exp", 0)) & 0xFFFFFFFF)
        self.mem.write_u8(unit + OFF_UNIT_STAGE, int(snap.get("stage", 0)) & 0xFF)
        self.mem.write_u16(unit + OFF_UNIT_HP, int(snap.get("hp", 1)) & 0xFFFF)
        stats = snap.get("stats")
        if isinstance(stats, list) and len(stats) == 9:
            self.mem.write_bytes(unit + OFF_UNIT_STATS, struct.pack("<9h", *stats))
        growth_acc = snap.get("growth_acc")
        if isinstance(growth_acc, list) and len(growth_acc) == 11:
            self.mem.write_bytes(unit + OFF_UNIT_GROWTH_ACC, struct.pack("<11b", *growth_acc))
        mastery = snap.get("mastery")
        if isinstance(mastery, list) and len(mastery) == 13:
            self.mem.write_bytes(unit + OFF_UNIT_MASTERY, struct.pack("<13H", *mastery))
        weapon_rank = snap.get("weapon_rank")
        if isinstance(weapon_rank, list) and len(weapon_rank) == 13:
            self.mem.write_bytes(unit + OFF_UNIT_WEAPON_RANK, bytes(int(x) & 0xFF for x in weapon_rank))
        items_hex = snap.get("items_hex")
        if isinstance(items_hex, str) and len(items_hex) == 0xF0 * 2:
            self.mem.write_bytes(unit + 0x33C, bytes.fromhex(items_hex))
        return True

    def _resolve_unit_recruit_ctrl(self):
        if not self.mem.pid:
            self.unit_recruit_ctrl_addr = None
            self.unit_recruit_ctrl_pid = None
            self.class_exam_pass_ctrl_addr = None
            self.class_exam_pass_ctrl_pid = None
            return None
        if self.unit_recruit_ctrl_pid == self.mem.pid and self.unit_recruit_ctrl_addr:
            if self.mem.read_u32(self.unit_recruit_ctrl_addr) == UNIT_RECRUIT_MAGIC:
                return self.unit_recruit_ctrl_addr
        info = find_module_info(self.mem.pid, UNIT_RECRUIT_DLL)
        if not info:
            self.unit_recruit_ctrl_addr = None
            self.unit_recruit_ctrl_pid = self.mem.pid
            return None
        base, dll_path = info
        rva = read_pe_export_rva(dll_path, "g_unit_recruit_ctrl")
        if rva is None:
            self.unit_recruit_ctrl_addr = None
            self.unit_recruit_ctrl_pid = self.mem.pid
            return None
        addr = base + rva
        if self.mem.read_u32(addr) == UNIT_RECRUIT_MAGIC:
            self.unit_recruit_ctrl_addr = addr
            self.unit_recruit_ctrl_pid = self.mem.pid
            return addr
        return None

    def _open_recruit_ally_window(self):
        if self.recruit_win and self.recruit_win.winfo_exists():
            self.recruit_win.lift()
            return

        if self.recruit_persons_cache is None:
            self.recruit_persons_cache = ce_load_persons()
        if self.recruit_jobs_cache is None:
            self.recruit_jobs_cache = ce_load_job_names()

        win = tk.Toplevel(self.root)
        win.title(self._t("rec.title"))
        win.geometry("760x560")
        win.minsize(640, 440)
        win.resizable(True, True)
        self.recruit_win = win

        ttk.Label(win, text=self._t("rec.tip"), foreground="#444444", wraplength=720).pack(
            fill="x", padx=10, pady=(10, 4)
        )

        var_search = tk.StringVar()
        var_only_playable = tk.BooleanVar(value=True)
        var_show_notice = tk.BooleanVar(value=False)

        filter_bar = ttk.Frame(win)
        filter_bar.pack(fill="x", padx=10, pady=(0, 6))
        ttk.Label(filter_bar, text=self._t("rec.search")).pack(side="left")
        ent_search = ttk.Entry(filter_bar, textvariable=var_search, width=22)
        ent_search.pack(side="left", padx=(4, 12))
        ttk.Checkbutton(filter_bar, text=self._t("rec.only_playable"), variable=var_only_playable).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(filter_bar, text=self._t("rec.show_notice"), variable=var_show_notice).pack(side="left")
        ttk.Button(filter_bar, text=self._t("rec.refresh"), command=lambda: refresh_table()).pack(side="right")

        cols = ("name", "pid", "job", "status")
        tree_frame = ttk.Frame(win)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        rtree = ttk.Treeview(tree_frame, columns=cols, show="headings", selectmode="browse")
        rtree.heading("name", text=self._t("rec.col_name"))
        rtree.heading("pid", text=self._t("rec.col_pid"))
        rtree.heading("job", text=self._t("rec.col_job"))
        rtree.heading("status", text=self._t("rec.col_status"))
        rtree.column("name", width=160, anchor="w")
        rtree.column("pid", width=230, anchor="w")
        rtree.column("job", width=150, anchor="w")
        rtree.column("status", width=110, anchor="center")
        ysb = ttk.Scrollbar(tree_frame, orient="vertical", command=rtree.yview)
        rtree.configure(yscrollcommand=ysb.set)
        rtree.pack(side="left", fill="both", expand=True)
        ysb.pack(side="right", fill="y")

        bottom = ttk.Frame(win)
        bottom.pack(fill="x", padx=10, pady=(0, 10))
        lbl_status = ttk.Label(bottom, text=self._t("rec.status_idle"), foreground="#333333")
        lbl_status.pack(side="left", fill="x", expand=True)
        btn_join = ttk.Button(bottom, text=self._t("rec.join_btn"), command=lambda: send_action(is_leave=False))
        btn_join.pack(side="right")
        btn_leave = ttk.Button(bottom, text=self._t("rec.leave_btn"), command=lambda: send_action(is_leave=True))
        btn_leave.pack(side="right", padx=(0, 6))

        state = {"visible": [], "pending_req": None}

        def get_lang_key():
            return self.var_name_lang.get() if hasattr(self, "var_name_lang") else "zh"

        def refresh_table():
            if not win.winfo_exists():
                return
            for iid in rtree.get_children():
                rtree.delete(iid)
            state["visible"].clear()

            lang = get_lang_key()
            q = var_search.get().strip().lower()
            only_playable = var_only_playable.get()
            persons = self.recruit_persons_cache or []
            pool = persons[:41] if only_playable else [p for p in persons if p[2]]

            _ptr_map, pid_map = self._collect_unit_force_map() if self.mem.pid else ({}, {})
            for names, pid, jid in pool:
                name = names.get(lang) or names.get("zh") or names.get("en") or pid[4:]
                job_dict = (self.recruit_jobs_cache or {}).get(jid, {})
                job_name = job_dict.get(lang) or job_dict.get("zh") or jid
                if q:
                    hay = f"{name} {pid} {jid} {job_name}".lower()
                    if q not in hay:
                        continue
                force_info = pid_map.get(self._normalize_person_id(pid))
                if force_info:
                    kind, label = force_info
                    if kind == FORCE_PLAYER:
                        status_str = self._t("rec.in_party_deployed")
                    elif kind in (FORCE_RESERVE, FORCE_OTHER):
                        status_str = self._t("rec.in_party")
                    else:
                        status_str = label
                elif pid in self.recruit_backups:
                    status_str = self._t("rec.not_in_party_backup")
                else:
                    status_str = self._t("sup.not_in_party")
                idx = len(state["visible"])
                state["visible"].append((name, pid, jid))
                rtree.insert("", "end", iid=str(idx), values=(name, pid, job_name, status_str))

        def poll_recruit_ack(
            addr: int,
            target_req: int,
            name: str,
            pid: str,
            is_leave: bool,
            deadline: float,
            timed_out: bool = False,
        ):
            if not win.winfo_exists() or state["pending_req"] != target_req:
                return
            if not self.mem.pid or self._resolve_unit_recruit_ctrl() != addr:
                state["pending_req"] = None
                btn_join.config(state="normal")
                btn_leave.config(state="normal")
                return
            ack = self.mem.read_u32(addr + 0x10)
            if ack == target_req:
                state["pending_req"] = None
                last_status = self.mem.read_u32(addr + 0x18) or 0
                if last_status == 1:
                    if is_leave:
                        lbl_status.config(text=self._t("rec.status_left", name=name), foreground="#0b7a3e")
                        win.after(250, refresh_table)
                    elif pid in self.recruit_backups:
                        def verify_restore(checks_left: int = 10):
                            if not win.winfo_exists() or state["pending_req"] is not None or not self.mem.pid:
                                return
                            snap = self.recruit_backups.get(pid)
                            if snap:
                                unit = self._find_party_unit_by_pid(pid)
                                if unit:
                                    cur_lv = self.mem.read_u8(unit + OFF_UNIT_LEVEL)
                                    cur_exp = self.mem.read_u32(unit + OFF_UNIT_EXP)
                                    need_reapply = (
                                        cur_lv != (int(snap.get("level", 1)) & 0xFF)
                                        or cur_exp != (int(snap.get("exp", 0)) & 0xFFFFFFFF)
                                    )
                                    if not need_reapply:
                                        items_hex = snap.get("items_hex")
                                        if isinstance(items_hex, str) and len(items_hex) == 0xF0 * 2 and any(b != "0" for b in items_hex):
                                            cur_items = self.mem.read_bytes(unit + 0x33C, 0xF0)
                                            if cur_items is not None and not any(cur_items):
                                                need_reapply = True
                                    if need_reapply:
                                        self._restore_unit_snapshot(pid)
                            if checks_left > 1:
                                win.after(500, lambda: verify_restore(checks_left - 1))

                        def finish_restore(tries_left: int = 120):
                            if not win.winfo_exists() or state["pending_req"] is not None or not self.mem.pid:
                                return
                            if self._restore_unit_snapshot(pid):
                                lbl_status.config(text=self._t("rec.status_ok_restored", name=name), foreground="#0b7a3e")
                                refresh_table()
                                win.after(500, lambda: verify_restore(10))
                            elif tries_left > 0:
                                win.after(100, lambda: finish_restore(tries_left - 1))
                            else:
                                lbl_status.config(text=self._t("rec.status_ok", name=name), foreground="#0b7a3e")
                                refresh_table()
                        win.after(150, finish_restore)
                    else:
                        lbl_status.config(text=self._t("rec.status_ok", name=name), foreground="#0b7a3e")
                        win.after(250, refresh_table)
                elif last_status == 4:
                    lbl_status.config(text=self._t("rec.status_already", name=name), foreground="#8a5a00")
                    refresh_table()
                elif last_status == 5:
                    lbl_status.config(text=self._t("rec.status_not_in_party", name=name), foreground="#8a5a00")
                    refresh_table()
                elif last_status == 2:
                    lbl_status.config(text=self._t("rec.status_not_ready"), foreground="#b00020")
                elif last_status == 3:
                    lbl_status.config(text=self._t("rec.status_no_pid", pid=pid), foreground="#b00020")
                else:
                    lbl_status.config(text=self._t("rec.status_idle"), foreground="#333333")
                btn_join.config(state="normal")
                btn_leave.config(state="normal")
                return
            if not timed_out and time.time() >= deadline:
                timed_out = True
                lbl_status.config(text=self._t("rec.status_timeout"), foreground="#b00020")
                btn_join.config(state="normal")
                btn_leave.config(state="normal")
            delay = 200 if timed_out else 40
            win.after(delay, lambda: poll_recruit_ack(addr, target_req, name, pid, is_leave, deadline, timed_out))

        def send_action(is_leave: bool = False):
            sel = rtree.selection()
            if not sel:
                messagebox.showinfo(self._t("dlg.notice"), self._t("rec.select_first"), parent=win)
                return
            idx = int(sel[0])
            if idx < 0 or idx >= len(state["visible"]):
                return
            name, pid, _jid = state["visible"][idx]

            if not self.mem.pid:
                messagebox.showinfo(self._t("dlg.notice"), self._t("dlg.not_attached"), parent=win)
                return
            addr = self._resolve_unit_recruit_ctrl()
            if not addr:
                messagebox.showwarning(self._t("dlg.need_mod"), self._t("rec.need_dll"), parent=win)
                return

            if is_leave:
                _u, cur_kind = self._find_party_unit_info_by_pid(pid)
                if cur_kind == FORCE_PLAYER:
                    lbl_status.config(
                        text=self._t("rec.status_deployed_block", name=name),
                        foreground="#b00020",
                    )
                    messagebox.showwarning(
                        self._t("dlg.notice"),
                        self._t("rec.leave_deployed_blocked", name=name),
                        parent=win,
                    )
                    return
                self._backup_unit_snapshot(pid)

            pid_bytes = pid.encode("utf-8")[:95]
            buf = pid_bytes + b"\x00" * (96 - len(pid_bytes))
            cur_req = self.mem.read_u32(addr + 0x0C) or 0
            next_req = (cur_req + 1) & 0xFFFFFFFF
            mode_val = 2 if is_leave else (1 if var_show_notice.get() else 0)

            self.mem.write_u32(addr + 0x14, mode_val)
            if not self.mem.write_bytes(addr + 0x20, buf):
                lbl_status.config(text=self._t("ce.err_write_dll"), foreground="#b00020")
                return
            state["pending_req"] = next_req
            self.mem.write_u32(addr + 0x0C, next_req)
            btn_join.config(state="disabled")
            btn_leave.config(state="disabled")
            key = "rec.status_leaving" if is_leave else "rec.status_sending"
            lbl_status.config(text=self._t(key, name=name), foreground="#0b5394")
            poll_recruit_ack(addr, next_req, name, pid, is_leave, time.time() + 5.0)

        rtree.bind("<Double-1>", lambda _e: send_action(is_leave=False))
        var_search.trace_add("write", lambda *_: refresh_table())
        var_only_playable.trace_add("write", lambda *_: refresh_table())
        ent_search.focus_set()
        refresh_table()

    def _process_frame(self):
        if not self.mem.attach("fefw.exe"):
            self.recall_ctrl_addr = None
            self.recall_ctrl_pid = None
            self.gmap_no_encount_ctrl_addr = None
            self.gmap_no_encount_ctrl_pid = None
            self.gmap_enemy_spawn_ctrl_addr = None
            self.gmap_enemy_spawn_ctrl_pid = None
            self.exp_mastery_ctrl_addr = None
            self.exp_mastery_ctrl_pid = None
            self.level_up_ctrl_addr = None
            self.level_up_ctrl_pid = None
            self.unit_recruit_ctrl_addr = None
            self.unit_recruit_ctrl_pid = None
            self.class_exam_pass_ctrl_addr = None
            self.class_exam_pass_ctrl_pid = None
            self.lbl_status.config(text=self._t("status.not_found"), foreground="#b00020")
            self.lbl_counts.config(text=self._t("counts.fmt", p="-", r="-", e="-", a="-"))
            self.lbl_gold_cur.config(text=self._t("gold.cur_empty"))
            self.lbl_honor_cur.config(text=self._t("honor.cur_empty"))
            self.lbl_fragment_cur.config(text=self._t("fragment.cur_empty"))
            self.lbl_gmap_date.config(text=self._t("date.cur_empty"))
            self.lbl_recall_ctrl.config(text=self._t("hook.disconnected"), foreground="#666666")
            self.lbl_mult_ctrl.config(text=self._t("hook.disconnected"), foreground="#666666")
            self.lbl_levelup_ctrl.config(text=self._t("hook.disconnected"), foreground="#666666")
            self.lbl_gmap_spawn_ctrl.config(text=self._t("dll.disconnected"), foreground="#666666")
            self.lbl_gmap_encount_count.config(text=self._t("spawn.cur_empty"), foreground="#555555")
            self.custom_encounter_panel.sync_from_trainer(False)
            return

        self._sync_recall_ctrl()
        self._apply_gmap_no_encount()
        self._apply_class_exam_pass()
        self._sync_gmap_enemy_spawn_status()
        self._sync_exp_mastery_ctrl()
        self._sync_level_up_ctrl()
        self.custom_encounter_panel.sync_from_trainer(True)

        mgr = self.mem.read_u64(MAIN_BASE + OFF_UNIT_MANAGER)
        units = self.mem.read_u64(mgr + 0x38) if mgr else None
        if not units:
            self.lbl_status.config(text=self._t("status.waiting_save", pid=self.mem.pid), foreground="#0b5394")
            return

        if self.last_units_ptr != units:
            self.peak_hp.clear()
            self.exp_lock_state.clear()
            self.gmap_lock_snapshot = None
            self.gmap_move_entry = None
            self.gmap_resonance_entries.clear()
            self.last_units_ptr = units

        self._freeze_gmap_turn()
        self._apply_gmap_move()
        self._apply_gmap_free_resonance()
        self._apply_anna_shop_all()
        self._lock_divine_sand()
        self._lock_gold()
        self._refresh_gold_label()
        self._lock_honor()
        self._refresh_honor_label()
        self._lock_fragment()
        self._refresh_fragment_label()
        self._refresh_gmap_date_label()

        self.lbl_status.config(text=self._t("status.monitoring", pid=self.mem.pid), foreground="#137333")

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
        if not lock_exp and self.exp_lock_state:
            self.exp_lock_state.clear()
        any_inf = self.var_inf_weapons.get() or self.var_inf_magic.get() or self.var_inf_medicine.get()
        now = time.monotonic()

        mon_q = self.var_mon_search.get().strip().lower()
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
                prev_lv, cooldown_until, prev_total_exp = self.exp_lock_state.get(key, (lv, 0.0, total_exp))
                if lv > prev_lv:
                    # Wait for the post-battle EXP animation/reward sequence to finish before topping up to 99 again.
                    cooldown_until = now + 3.0
                elif total_exp != prev_total_exp and now < cooldown_until:
                    cooldown_until = max(cooldown_until, now + 1.5)
                target_total = lv * 100 - 1
                if now >= cooldown_until and total_exp < target_total:
                    self.mem.write_u32(unit + OFF_UNIT_EXP, target_total)
                    total_exp = target_total
                    exp = 99
                self.exp_lock_state[key] = (lv, cooldown_until, total_exp)

            if kind == FORCE_ENEMY:
                if ohk and hp > 1:
                    self.mem.write_u16(unit + OFF_UNIT_HP, 1)
                    hp = 1
                if weaken_enemy and any(block[0x4C:0x5E]):
                    self.mem.write_bytes(unit + OFF_UNIT_STATS, b"\x00" * 18)

            if any_inf and ((1 << kind) & 0xF1) and kind < 8:
                self._refill_inventory(unit, i, hp, rows, row_count)

            if kind in (FORCE_PLAYER, FORCE_RESERVE, FORCE_ENEMY, FORCE_ALLY, FORCE_OTHER):
                label = {
                    FORCE_PLAYER: self._t("force.player"),
                    FORCE_RESERVE: self._t("force.reserve"),
                    FORCE_ENEMY: self._t("force.enemy"),
                    FORCE_ALLY: self._t("force.ally"),
                    FORCE_OTHER: self._t("force.other"),
                }[kind]
                person_name = self._get_person_name(person)
                raw_pid = self._get_person_raw_pid(person) if mon_q else ""
                if not mon_q or mon_q in f"{label} {person_name} {raw_pid}".lower():
                    peak_str = str(self.peak_hp.get(key, "-")) if kind in (FORCE_PLAYER, FORCE_ALLY) else "-"
                    preview_rows.append((label, person_name, lv, exp, hp, peak_str))
                    new_visible_units.append((unit, person_name, kind))

        if now - self.last_ui_refresh >= 0.4:
            self.last_ui_refresh = now
            self.lbl_counts.config(
                text=self._t(
                    "counts.fmt",
                    p=counts[FORCE_PLAYER],
                    r=counts[FORCE_RESERVE],
                    e=counts[FORCE_ENEMY],
                    a=counts[FORCE_ALLY],
                )
            )
            prev_unit = self._selected_unit_addr()
            if self.visible_units == new_visible_units and len(self.last_preview_rows) == len(preview_rows):
                for idx, row in enumerate(preview_rows):
                    if self.last_preview_rows[idx] != row:
                        self.tree.item(str(idx), values=row)
                self.last_preview_rows = list(preview_rows)
                if prev_unit:
                    self._on_select_unit()
            else:
                y0 = self.tree.yview()[0]
                self.visible_units = new_visible_units
                self.last_preview_rows = list(preview_rows)
                self.tree.delete(*self.tree.get_children())
                new_sel_id = None
                for idx, row in enumerate(preview_rows):
                    iid = str(idx)
                    self.tree.insert("", "end", iid=iid, values=row)
                    if prev_unit and new_visible_units[idx][0] == prev_unit:
                        new_sel_id = iid
                if new_sel_id is not None:
                    self.tree.selection_set(new_sel_id)
                    self._on_select_unit()
                self.tree.yview_moveto(y0)

    def _on_close(self):
        self.mem.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    FEFWTrainerApp(root)
    root.mainloop()

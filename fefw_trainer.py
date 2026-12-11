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

from custom_encounter_menu import (
    CTRL_MAGIC as CE_CTRL_MAGIC,
    CTRL_SIZE_V1 as CE_CTRL_SIZE_V1,
    CustomEncounterPanel,
    pack_ctrl as ce_pack_ctrl,
    unpack_ctrl_v1 as ce_unpack_ctrl_v1,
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
OFF_UNIT_MASTERY = 0x202        # uint16_t[13]
OFF_UNIT_STAGE = 0x270          # uint8_t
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


def _detect_ui_language() -> str:
    """Detect preferred UI language ('zh', 'en', or 'ja') from fefw.ini or Windows UI locale."""
    import configparser

    ini_candidates = [
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fefw.ini"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "fefw.ini"),
        os.path.join(os.getcwd(), "fefw.ini"),
    ]
    ui_lang = ""
    for ini_path in ini_candidates:
        if os.path.isfile(ini_path):
            cp = configparser.ConfigParser()
            try:
                cp.read(ini_path, encoding="utf-8")
                ui_lang = cp.get("gfx", "ui_language", fallback="").strip().lower()
                if ui_lang:
                    break
            except Exception:
                pass

    if ui_lang in ("zh", "zh-cn", "zh_cn", "zh-hans", "cn", "zh-tw", "zh_tw", "tw"):
        return "zh"
    if ui_lang in ("en", "en-us", "en_us", "en-gb", "en_gb"):
        return "en"
    if ui_lang in ("ja", "ja-jp", "ja_jp", "jp"):
        return "ja"

    try:
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        primary = lang_id & 0x3FF
        if primary == 0x11:
            return "ja"
        if primary == 0x09:
            return "en"
        if primary == 0x04:
            return "zh"
    except Exception:
        pass
    return "zh"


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
    """将 CustomEncounterPanel 接入主金手指共享的 ProcessMemory 与 PE 导出表解析。"""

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

    def attach(self) -> tuple[bool, str]:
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
        self.root.title("FEFW 火焰纹章：万紫千红 金手指 v1.2")
        self.root.geometry("820x780")
        self.root.minsize(720, 640)
        self.root.resizable(True, True)

        self.mem = ProcessMemory()
        self.custom_encounter_link = TrainerCustomEncounterLink(self.mem)
        self.peak_hp = {}
        self.last_units_ptr = None
        self.gmap_lock_snapshot = None
        self.gmap_move_entry = None
        self.gmap_move_hash = fnv1_hash64(GMAP_MOVE_KEY)
        self.gmap_resonance_hashes = [(fnv1_hash64(k), custom_v, def_v) for k, custom_v, def_v in GMAP_RESONANCE_PARAMS]
        self.gmap_resonance_entries = {}
        self.item_kind_cache = {}
        self.name_cache = {}
        self.person_name_tables = _load_person_name_tables()
        self.name_lang_labels = {"中文": "zh", "English": "en", "日本語": "ja"}
        init_lang = _detect_ui_language()
        init_label = next((k for k, v in self.name_lang_labels.items() if v == init_lang), "中文")
        self.var_name_lang = tk.StringVar(value=init_label)
        self.last_ui_refresh = 0.0
        self.visible_units = []  # [(unit_addr, name, kind)]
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
        self.custom_shops = {}  # shop_name -> {pid, vec_addr, orig_vec, alloc}
        self.recall_flag_overrides = {}  # flag_name -> 0 or 1
        self.part3_events_cache = None
        self.part3_win = None
        self.support_win = None
        self._support_on_unit_change = None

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
        self.var_gmap_spawn_mode = tk.StringVar(value="主角附近据点")
        self.var_gmap_spawn_btype = tk.StringVar(value="棋盘地图战")
        self.var_gmap_spawn_count = tk.StringVar(value="3")
        self.var_gmap_spawn_level = tk.StringVar(value="0")
        self.var_lock_divine_sand = tk.BooleanVar(value=False)
        self.var_gold_input = tk.StringVar(value=str(GOLD_MAX))
        self.var_lock_gold = tk.BooleanVar(value=False)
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

    def _build_ui(self):
        pad = {"padx": 10, "pady": 4}

        top = ttk.LabelFrame(self.root, text="进程状态")
        top.pack(fill="x", padx=12, pady=(8, 4))

        self.lbl_status = ttk.Label(top, text="正在查找 fefw.exe ...", font=("Microsoft YaHei UI", 10, "bold"))
        self.lbl_status.pack(anchor="w", padx=10, pady=4)

        self.lbl_counts = ttk.Label(top, text="我方(出战): -   我方(营地): -   敌方: -   友军: -")
        self.lbl_counts.pack(anchor="w", padx=10, pady=(0, 6))

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=(4, 10))

        tab_main = ttk.Frame(self.notebook)
        tab_gmap = ttk.Frame(self.notebook)
        self.tab_encounter = ttk.Frame(self.notebook)
        self.notebook.add(tab_main, text="  实时修改 & 单位  ")
        self.notebook.add(tab_gmap, text="  大地图 & 鉴赏  ")
        self.notebook.add(self.tab_encounter, text="  自定义遭遇战 [需要Mod]  ")
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        opts = ttk.LabelFrame(tab_main, text="实时锁定功能（无需重启游戏）")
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
        ttk.Checkbutton(
            grid,
            text="大地图路过敌兵不遇敌（免战）[需要Mod: FefwTrainerMods]",
            variable=self.var_gmap_no_encount,
            command=self._on_toggle_gmap_no_encount,
        ).grid(row=6, column=0, sticky="w", pady=2, padx=(0, 20))
        ttk.Checkbutton(
            grid,
            text="大地图刃鸣无消耗 & 100%刷怪",
            variable=self.var_gmap_free_resonance,
            command=self._on_toggle_gmap_free_resonance,
        ).grid(row=6, column=1, sticky="w", pady=2)
        ttk.Checkbutton(
            grid,
            text="全图鉴商店（达古扎道具店卖全道具 / 武器店卖全武器，无限库存）",
            variable=self.var_anna_shop_all,
            command=self._on_toggle_anna_shop_all,
        ).grid(row=7, column=0, columnspan=2, sticky="w", pady=2)

        mult_frame = ttk.LabelFrame(tab_main, text="获取倍率调节 [需要Mod: FefwTrainerMods]（Hook 模式，仅对我方有效，1 = 原倍）")
        mult_frame.pack(fill="x", **pad)

        mframe = ttk.Frame(mult_frame)
        mframe.pack(fill="x", padx=10, pady=6)
        for label_text, var in (
            ("经验值倍率:", self.var_exp_mult),
            ("兵种熟练度:", self.var_class_mult),
            ("武器熟练度:", self.var_weapon_mult),
        ):
            ttk.Label(mframe, text=label_text).pack(side="left", padx=(0, 4))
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
            ttk.Label(mframe, text="倍").pack(side="left", padx=(0, 12))
        ttk.Button(mframe, text="重置 1x", command=self._reset_mults).pack(side="left", padx=(0, 8))
        self.lbl_mult_ctrl = ttk.Label(mframe, text="Hook 未连接", foreground="#666666")
        self.lbl_mult_ctrl.pack(side="right")

        levelup_frame = ttk.LabelFrame(tab_main, text="升级能力提升 [需要Mod: FefwTrainerMods]（Hook 模式，不达标自动重随并择优）")
        levelup_frame.pack(fill="x", **pad)

        lu_frame = ttk.Frame(levelup_frame)
        lu_frame.pack(fill="x", padx=10, pady=6)
        ttk.Checkbutton(
            lu_frame,
            text="启用保底提升",
            variable=self.var_levelup_auto,
            command=self._on_change_levelup_ctrl,
        ).pack(side="left", padx=(0, 12))
        ttk.Label(lu_frame, text="至少提升能力数:").pack(side="left", padx=(0, 4))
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
        ttk.Label(lu_frame, text="项").pack(side="left", padx=(0, 12))
        ttk.Label(lu_frame, text="最多尝试:").pack(side="left", padx=(0, 4))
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
        ttk.Label(lu_frame, text="次").pack(side="left", padx=(0, 8))
        self.lbl_levelup_ctrl = ttk.Label(lu_frame, text="Hook 未连接", foreground="#666666")
        self.lbl_levelup_ctrl.pack(side="right")

        batch = ttk.LabelFrame(tab_main, text="一键强化（针对当前所有我方角色）")
        batch.pack(fill="x", **pad)

        bframe = ttk.Frame(batch)
        bframe.pack(fill="x", padx=10, pady=6)
        ttk.Button(bframe, text="全员属性 +10", command=self._boost_all_stats).pack(side="left", padx=(0, 6))
        ttk.Button(bframe, text="全员熟练度拉满 (S+)", command=self._max_all_mastery).pack(side="left", padx=(0, 6))
        ttk.Button(bframe, text="全员经验设为 99", command=self._set_all_exp99).pack(side="left", padx=(0, 6))
        ttk.Button(bframe, text="刷新我方行动", command=self._refresh_all_actions).pack(side="left", padx=(0, 6))
        ttk.Button(bframe, text="重置峰值血量", command=self._reset_peak_hp).pack(side="left", padx=(0, 6))
        ttk.Button(bframe, text="全员还原正常能力", command=self._restore_all_normal_stats).pack(side="left")

        gold_frame = ttk.LabelFrame(tab_main, text="金钱编辑（军资金 / 所持金）")
        gold_frame.pack(fill="x", **pad)

        gframe = ttk.Frame(gold_frame)
        gframe.pack(fill="x", padx=10, pady=6)
        self.lbl_gold_cur = ttk.Label(gframe, text="当前金钱: - G", width=22)
        self.lbl_gold_cur.pack(side="left", padx=(0, 8))
        ent_gold = ttk.Entry(gframe, textvariable=self.var_gold_input, width=11, justify="right")
        ent_gold.pack(side="left")
        ent_gold.bind("<Return>", lambda _e: self._apply_custom_gold())
        ttk.Label(gframe, text="G").pack(side="left", padx=(2, 8))
        ttk.Button(gframe, text="读取", command=self._fill_gold_from_current).pack(side="left", padx=(0, 4))
        ttk.Button(gframe, text="设置", command=self._apply_custom_gold).pack(side="left", padx=(0, 6))
        ttk.Button(gframe, text="+100000", command=lambda: self._add_gold(100000)).pack(side="left", padx=(0, 6))
        ttk.Button(gframe, text="最大 (9999999)", command=lambda: self._set_gold(GOLD_MAX)).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(gframe, text="锁定金钱为 9999999", variable=self.var_lock_gold).pack(side="left")

        date_frame = ttk.LabelFrame(tab_gmap, text="大地图日期控制（倒转 / 修改，建议先手动存档）")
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

        spawn_frame = ttk.LabelFrame(tab_gmap, text="大地图生成遭遇战敌人 [需要Mod: GmapEnemySpawn]（无需重编游戏）")
        spawn_frame.pack(fill="x", **pad)

        sframe = ttk.Frame(spawn_frame)
        sframe.pack(fill="x", padx=10, pady=6)
        ttk.Label(sframe, text="位置:").pack(side="left", padx=(0, 3))
        cb_mode = ttk.Combobox(
            sframe,
            textvariable=self.var_gmap_spawn_mode,
            values=("主角附近据点", "全图随机据点", "免费触发刃鸣"),
            state="readonly",
            width=11,
        )
        cb_mode.pack(side="left", padx=(0, 6))
        ttk.Label(sframe, text="类型:").pack(side="left", padx=(0, 3))
        cb_btype = ttk.Combobox(
            sframe,
            textvariable=self.var_gmap_spawn_btype,
            values=("棋盘地图战", "指示战(可跳过)"),
            state="readonly",
            width=12,
        )
        cb_btype.pack(side="left", padx=(0, 6))
        ttk.Label(sframe, text="数量:").pack(side="left", padx=(0, 3))
        ttk.Spinbox(
            sframe,
            from_=1,
            to=20,
            width=3,
            textvariable=self.var_gmap_spawn_count,
            justify="center",
        ).pack(side="left", padx=(0, 6))
        ttk.Label(sframe, text="等级(0=默认):").pack(side="left", padx=(0, 3))
        ttk.Spinbox(
            sframe,
            from_=0,
            to=99,
            width=3,
            textvariable=self.var_gmap_spawn_level,
            justify="center",
        ).pack(side="left", padx=(0, 6))
        ttk.Button(sframe, text="立即生成", command=self._trigger_gmap_enemy_spawn).pack(side="left", padx=(0, 6))
        self.lbl_gmap_spawn_ctrl = ttk.Label(sframe, text="DLL 未连接", foreground="#666666")
        self.lbl_gmap_spawn_ctrl.pack(side="right")

        recall = ttk.LabelFrame(tab_gmap, text="鉴赏解锁（写入内存后在游戏中保存即可持久化）")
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
        ttk.Label(rgender, text="事件鉴赏主角性别 [需要Mod: EventGalleryControl]：").pack(side="left", padx=(0, 6))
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
            rgender, text="第三部剧情细节 [需要Mod]...", command=self._open_part3_recall_window
        ).pack(side="right")
        self.lbl_recall_ctrl = ttk.Label(rgender, text="Hook 未连接", foreground="#666666")
        self.lbl_recall_ctrl.pack(side="left")

        list_frame = ttk.LabelFrame(tab_main, text="单位监控（选中任意单位可查看/强化属性）")
        list_frame.pack(fill="both", expand=True, **pad)

        mon_bar = ttk.Frame(list_frame)
        mon_bar.pack(fill="x", padx=8, pady=(6, 0))
        ttk.Label(mon_bar, text="角色名语言:").pack(side="left")
        cb_name_lang = ttk.Combobox(
            mon_bar,
            textvariable=self.var_name_lang,
            values=list(self.name_lang_labels.keys()),
            state="readonly",
            width=10,
        )
        cb_name_lang.pack(side="left", padx=(6, 0))
        cb_name_lang.bind("<<ComboboxSelected>>", self._on_change_name_lang)

        cols = ("force", "name", "lv", "exp", "hp", "peak")
        self.tree = ttk.Treeview(list_frame, columns=cols, show="headings", height=8)
        self.tree.heading("force", text="阵营")
        self.tree.heading("name", text=self._name_col_heading())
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
        ttk.Button(detail, text="还原正常能力", command=self._restore_selected_normal_stats).pack(side="right", padx=(6, 0))
        ttk.Button(detail, text="选中熟练度拉满", command=self._max_selected_mastery).pack(side="right", padx=(6, 0))
        ttk.Button(detail, text="支援值编辑...", command=self._open_support_editor_window).pack(side="right")

        self.custom_encounter_panel = CustomEncounterPanel(
            self.tab_encounter,
            link=self.custom_encounter_link,
            auto_poll=False,
            lazy_load=True,
            show_attach_bar=False,
            lang_var=self.var_name_lang,
        )
        self.custom_encounter_panel.pack(fill="both", expand=True, padx=4, pady=4)

    def _on_tab_changed(self, _event=None):
        if self.notebook.select() == str(self.tab_encounter):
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
            self.lbl_gmap_spawn_ctrl.config(text="DLL 未连接(重启生效)", foreground="#666666")
            return None
        raw = self.mem.read_bytes(addr + 0x1C, 12)
        if raw:
            last_status, last_spawned, total_spawned = struct.unpack("<3I", raw)
            if last_status == 1:
                self.lbl_gmap_spawn_ctrl.config(
                    text=f"已生成 +{last_spawned} (累计 {total_spawned})",
                    foreground="#137333",
                )
            elif last_status == 2:
                self.lbl_gmap_spawn_ctrl.config(text="请先进入大地图", foreground="#b06000")
            elif last_status == 3:
                self.lbl_gmap_spawn_ctrl.config(text="当前无可刷怪据点", foreground="#b06000")
            else:
                self.lbl_gmap_spawn_ctrl.config(text="DLL 已连接", foreground="#137333")
        else:
            self.lbl_gmap_spawn_ctrl.config(text="DLL 已连接", foreground="#137333")
        return addr

    def _trigger_gmap_enemy_spawn(self):
        if not self.mem.attach("fefw.exe"):
            messagebox.showwarning("未连接", "未检测到 fefw.exe，请先启动游戏。")
            return
        addr = self._resolve_gmap_enemy_spawn_ctrl()
        if not addr:
            messagebox.showwarning(
                "未加载 Hook DLL",
                "未检测到 fefw_trainer_mods.dll。\n"
                "请先关闭游戏，在启动器启用「FefwTrainerMods」并重新 Build 一次后启动游戏。\n\n"
                "提示：如果不想现在重启游戏，可先勾选上方「大地图刃鸣无消耗 & 100%刷怪」，"
                "在游戏大地图里无限免费使用刃鸣刷遭遇战。",
            )
            return
        mode_map = {"主角附近据点": 0, "全图随机据点": 1, "免费触发刃鸣": 2}
        btype_map = {"棋盘地图战": 0, "指示战(可跳过)": 1}
        mode = mode_map.get(self.var_gmap_spawn_mode.get(), 0)
        btype = btype_map.get(self.var_gmap_spawn_btype.get(), 0)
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
        self.mem.write_u32(addr + 0x0C, (cur_req + 1) & 0xFFFFFFFF)
        if dll_ver < 2 and before_cnt is not None:
            self.root.after(200, lambda bc=before_cnt, bt=btype: self._patch_new_troops_battle_type(bc, bt))
        self.lbl_gmap_spawn_ctrl.config(text="正在生成...", foreground="#0b5394")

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

    def _get_gold(self):
        mgr = self.mem.read_u64(MAIN_BASE + OFF_GMAP_PARAM_MGR)
        if not mgr:
            return None
        val = self.mem.read_u32(mgr + OFF_GOLD_VAL)
        if val is None or val > GOLD_MAX:
            return None
        return val

    def _set_gold(self, value: int, silent: bool = False) -> bool:
        if not self.mem.pid:
            if not silent:
                messagebox.showwarning("提示", "游戏进程未连接。")
            return False
        mgr = self.mem.read_u64(MAIN_BASE + OFF_GMAP_PARAM_MGR)
        if not mgr:
            if not silent:
                messagebox.showwarning("提示", "尚未读取到全局数据，请先加载存档。")
            return False
        clamped = max(0, min(GOLD_MAX, int(value)))
        ok = self.mem.write_u32(mgr + OFF_GOLD_VAL, clamped)
        if ok:
            self._refresh_gold_label()
            if not silent:
                self.var_gold_input.set(str(clamped))
        elif not silent:
            messagebox.showerror("错误", "写入金钱失败。")
        return ok

    def _refresh_gold_label(self):
        val = self._get_gold()
        if val is None:
            self.lbl_gold_cur.config(text="当前金钱: - G")
        else:
            self.lbl_gold_cur.config(text=f"当前金钱: {val:,} G")

    def _fill_gold_from_current(self):
        val = self._get_gold()
        if val is None:
            messagebox.showwarning("提示", "当前未连接到存档或读取金钱失败。")
            return
        self.var_gold_input.set(str(val))

    def _apply_custom_gold(self):
        raw = self.var_gold_input.get().strip().replace(",", "")
        try:
            val = int(raw)
        except ValueError:
            messagebox.showerror("错误", f"无效的金钱数值: {raw}")
            return
        self._set_gold(val)

    def _add_gold(self, delta: int):
        cur = self._get_gold()
        if cur is None:
            messagebox.showwarning("提示", "当前未连接到存档或读取金钱失败。")
            return
        self._set_gold(cur + delta)

    def _lock_gold(self):
        if not self.var_lock_gold.get():
            return
        cur = self._get_gold()
        if cur is not None and cur != GOLD_MAX:
            self._set_gold(GOLD_MAX, silent=True)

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
                "未加载 Hook DLL",
                "未检测到 fefw_trainer_mods.dll。\n"
                "请先关闭游戏，在启动器启用「FefwTrainerMods」并重新 Build 一次后启动游戏。",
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
            self.lbl_mult_ctrl.config(text="Hook 未连接", foreground="#666666")
            return False
        self.lbl_mult_ctrl.config(text="Hook 已连接", foreground="#137333")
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
                    "未加载 Hook DLL",
                    "未检测到 fefw_trainer_mods.dll。\n"
                    "请先关闭游戏，在启动器启用「FefwTrainerMods」并重新 Build 一次后启动游戏。",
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
            self.lbl_levelup_ctrl.config(text="Hook 未连接", foreground="#666666")
            return False
        self.lbl_levelup_ctrl.config(text="Hook 已连接", foreground="#137333")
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
                "未加载 Mod DLL",
                "未检测到 fefw_trainer_mods.dll（缺少 g_level_up_ctrl）。\n"
                "请确认已启用 FefwTrainerMods 并在 EmblemWeave 中重新 Build 游戏。",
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

    def _restore_unit_normal_stats(self, unit: int) -> bool:
        person_ptr = self.mem.read_u64(unit + OFF_UNIT_PERSON)
        if not person_ptr:
            return False
        job_ptr = self.mem.read_u64(unit + OFF_UNIT_JOB_ALT) or self.mem.read_u64(unit + OFF_UNIT_JOB) or 0
        cur_lv = self.mem.read_u8(unit + OFF_UNIT_LEVEL)
        if cur_lv is None:
            return False
        base_lv = self.mem.read_u8(person_ptr + OFF_PERSON_BASE_LV)
        if not base_lv:
            base_lv = 1
        ups = max(0, cur_lv - base_lv)
        stage = self.mem.read_u8(unit + OFF_UNIT_STAGE) or 0

        p_base_raw = self.mem.read_bytes(person_ptr + OFF_PERSON_BASE_STATS, 18)
        p_stage_raw = self.mem.read_bytes(person_ptr + OFF_PERSON_STAGE_STATS + stage * 0x16, 18)
        p_gr_raw = self.mem.read_bytes(person_ptr + OFF_PERSON_GROWTH, 18)
        p_cap_raw = self.mem.read_bytes(person_ptr + OFF_PERSON_CAPS, 18)
        if not (p_base_raw and p_gr_raw and p_cap_raw):
            return False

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

        new_bonuses = [0] * 9
        new_max_hp = 1
        for i in range(9):
            p_base = p_base_vals[i]
            if p_base == 0 and job_ptr:
                p_base = j_alt_vals[i]
            j_base = j_base_vals[i] if job_ptr else 0
            base_val = p_base + j_base + p_stage_vals[i]

            p_cap = p_cap_vals[i]
            j_cap = j_cap_vals[i] if job_ptr else p_cap
            cap = min(p_cap, j_cap) + j_base

            p_gr = p_gr_vals[i]
            if p_gr == 0 and job_ptr:
                p_gr = j_alt_gr_vals[i]
            j_gr = j_gr_vals[i] if job_ptr else 0
            growth = p_gr + j_gr

            gain = max(0, (ups * growth + 50) // 100) if ups > 0 else 0
            max_gain = max(0, cap - base_val)
            new_bonuses[i] = min(gain, max_gain)
            if i == 0:
                new_max_hp = max(1, min(cap, base_val + new_bonuses[0]))

        if not self.mem.write_bytes(unit + OFF_UNIT_STATS, struct.pack("<9h", *new_bonuses)):
            return False
        self.mem.write_bytes(unit + OFF_UNIT_GROWTH_ACC, b"\x00" * 11)

        cur_hp = self.mem.read_u16(unit + OFF_UNIT_HP)
        if cur_hp is not None and cur_hp > new_max_hp:
            self.mem.write_u16(unit + OFF_UNIT_HP, new_max_hp)
            self.mem.write_u16(unit + OFF_UNIT_HP_PEAK_PAD, 0)
        self.peak_hp.pop(unit, None)
        return True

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

    def _restore_all_normal_stats(self):
        units = self._get_units_base()
        if not units:
            return
        if not messagebox.askyesno(
            "确认还原",
            "将按各角色【当前等级】与【当前职业+个人成长率】的正常期望值重算能力，"
            "清除金手指和加点道具的额外属性。\n\n确定要还原所有我方角色吗？",
        ):
            return
        n = 0
        for _, unit, _, kind, _ in self._iter_valid_units(units):
            if kind in (FORCE_PLAYER, FORCE_RESERVE):
                if self._restore_unit_normal_stats(unit):
                    n += 1
        self._on_select_unit()
        messagebox.showinfo("完成", f"已将 {n} 名我方角色还原为当前等级的正常期望能力。")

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
        if self._support_on_unit_change is not None:
            self._support_on_unit_change(unit)

    def _boost_selected_stats(self):
        unit = self._selected_unit_addr()
        if unit and self._boost_unit_stats(unit, 5):
            self._on_select_unit()

    def _restore_selected_normal_stats(self):
        unit = self._selected_unit_addr()
        if not unit:
            return
        if not messagebox.askyesno(
            "确认还原",
            "将按该角色【当前等级】与【当前职业+个人成长率】的正常期望值重算能力，"
            "清除金手指和加点道具的额外属性。\n\n确定要还原吗？",
        ):
            return
        if self._restore_unit_normal_stats(unit):
            self._on_select_unit()
            messagebox.showinfo("完成", "已将该角色还原为当前等级的正常期望能力。")

    def _max_selected_mastery(self):
        unit = self._selected_unit_addr()
        if unit:
            self._max_unit_mastery(unit)

    def _current_name_lang(self) -> str:
        return self.name_lang_labels.get(self.var_name_lang.get(), "zh")

    def _name_col_heading(self) -> str:
        return {"zh": "角色名", "en": "Name", "ja": "名前"}.get(self._current_name_lang(), "角色名")

    def _on_change_name_lang(self, _event=None):
        self.tree.heading("name", text=self._name_col_heading())
        self.last_ui_refresh = 0.0
        if self._support_on_unit_change is not None and self.support_win and self.support_win.winfo_exists():
            unit = self._selected_unit_addr()
            if unit:
                self._support_on_unit_change(unit, force=True)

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
        if not self.part3_events_cache:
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
        self._apply_gmap_no_encount()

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
        self._apply_gmap_no_encount()

        ttk.Button(btn_bar, text="本页全开启", command=lambda: set_current_all(1)).pack(side="left", padx=(0, 6))
        ttk.Button(btn_bar, text="本页全默认", command=lambda: set_current_all(-1)).pack(side="left", padx=(0, 6))
        ttk.Button(btn_bar, text="清空全部覆盖", command=clear_all_overrides).pack(side="right")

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
            FORCE_PLAYER: "我方(出战)",
            FORCE_RESERVE: "我方(营地)",
            FORCE_ALLY: "友军",
            FORCE_ENEMY: "敌方",
        }
        for _i, _u, person, kind, _block in self._iter_valid_units(units):
            label = force_labels.get(kind, "其他")
            ptrs, pids = self._get_person_match_keys(person)
            for p in ptrs:
                ptr_map.setdefault(p, (kind, label))
            for pid in pids:
                pid_map.setdefault(pid, (kind, label))
        return ptr_map, pid_map

    def _read_unit_support_entries(self, unit_addr: int):
        if not unit_addr:
            return [], "未选中单位"
        person_ptr = self.mem.read_u64(unit_addr + OFF_UNIT_PERSON)
        if not person_ptr:
            return [], "该单位无角色数据"
        impl = self._get_reliance_impl()
        if not impl:
            return [], "未读取到支援数据（请先加载存档进入游戏）"
        begin = self.mem.read_u64(impl + OFF_RELIANCE_DATA_BEGIN)
        end = self.mem.read_u64(impl + OFF_RELIANCE_DATA_END)
        if not begin or not end or end <= begin:
            return [], "当前支援表为空"
        total_bytes = end - begin
        if total_bytes > 0x200000 or total_bytes % RELIANCE_DATA_STRIDE != 0:
            return [], f"支援表大小异常 ({total_bytes:#x})"
        raw = self.mem.read_bytes(begin, total_bytes)
        if not raw:
            return [], "读取支援表内存失败"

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
            status_label = force_info[1] if force_info else "未在队"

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
            messagebox.showinfo("提示", "请先在上方单位列表中选择一个同伴。")
            return

        win = tk.Toplevel(self.root)
        win.title("支援值编辑（单个 / 批量）")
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
        rank_options = {
            "不修改": None,
            "无 (1)": 1,
            "C (2)": 2,
            "B (3)": 3,
            "A (4)": 4,
            "S (5)": 5,
        }
        var_rank = tk.StringVar(value="不修改")

        top_bar = ttk.Frame(win)
        top_bar.pack(fill="x", padx=10, pady=(10, 4))
        lbl_unit = ttk.Label(top_bar, text="当前同伴: -", font=("Microsoft YaHei UI", 10, "bold"))
        lbl_unit.pack(side="left")
        ttk.Checkbutton(top_bar, text="跟随主界面选中单位", variable=var_follow).pack(side="right")

        filter_bar = ttk.Frame(win)
        filter_bar.pack(fill="x", padx=10, pady=(0, 6))
        ttk.Label(filter_bar, text="搜索对方同伴:").pack(side="left")
        ttk.Entry(filter_bar, textvariable=var_search, width=20).pack(side="left", padx=(4, 12))
        ttk.Checkbutton(filter_bar, text="仅显示当前在队同伴", variable=var_only_party).pack(side="left")
        ttk.Button(filter_bar, text="刷新", command=lambda: reload_entries()).pack(side="right")

        cols = ("partner", "status", "affinity", "rank", "score")
        tree_frame = ttk.Frame(win)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        stree = ttk.Treeview(tree_frame, columns=cols, show="headings", selectmode="extended")
        stree.heading("partner", text="对方同伴")
        stree.heading("status", text="状态")
        stree.heading("affinity", text="相性")
        stree.heading("rank", text="支援等级")
        stree.heading("score", text="当前支援值")
        stree.column("partner", width=220, anchor="w")
        stree.column("status", width=100, anchor="center")
        stree.column("affinity", width=80, anchor="center")
        stree.column("rank", width=90, anchor="center")
        stree.column("score", width=110, anchor="center")
        ysb = ttk.Scrollbar(tree_frame, orient="vertical", command=stree.yview)
        stree.configure(yscrollcommand=ysb.set)
        stree.pack(side="left", fill="both", expand=True)
        ysb.pack(side="right", fill="y")

        edit_box = ttk.LabelFrame(win, text="设置支援值（支持单选、Ctrl/Shift多选、或批量设置全部）")
        edit_box.pack(fill="x", padx=10, pady=(0, 6))

        row1 = ttk.Frame(edit_box)
        row1.pack(fill="x", padx=8, pady=(6, 4))
        ttk.Label(row1, text="支援值 (0~65535):").pack(side="left")
        ent_score = ttk.Entry(row1, textvariable=var_score, width=10, justify="right")
        ent_score.pack(side="left", padx=(4, 12))
        ttk.Label(row1, text="支援等级:").pack(side="left")
        ttk.Combobox(
            row1,
            textvariable=var_rank,
            values=list(rank_options.keys()),
            state="readonly",
            width=10,
        ).pack(side="left", padx=(4, 12))
        ttk.Button(row1, text="设置选中", command=lambda: apply_to_selected()).pack(side="left", padx=(0, 6))
        ttk.Button(row1, text="批量设置全部", command=lambda: apply_to_all()).pack(side="left")

        row2 = ttk.Frame(edit_box)
        row2.pack(fill="x", padx=8, pady=(0, 6))
        ttk.Label(row2, text="快捷操作(选中):").pack(side="left", padx=(0, 6))
        ttk.Button(row2, text="清零 (0)", command=lambda: apply_preset(0, 1)).pack(side="left", padx=(0, 4))
        ttk.Button(row2, text="C (400)", command=lambda: apply_preset(400, 2)).pack(side="left", padx=(0, 4))
        ttk.Button(row2, text="B (1400)", command=lambda: apply_preset(1400, 3)).pack(side="left", padx=(0, 4))
        ttk.Button(row2, text="A (2400)", command=lambda: apply_preset(2400, 4)).pack(side="left", padx=(0, 4))
        ttk.Button(row2, text="S (3200)", command=lambda: apply_preset(3200, 5)).pack(side="left", padx=(0, 12))
        ttk.Button(row2, text="全选列表", command=lambda: stree.selection_set(stree.get_children())).pack(side="right")
        ttk.Button(row2, text="取消选择", command=lambda: stree.selection_remove(*stree.selection())).pack(side="right", padx=(0, 6))

        lbl_status = ttk.Label(win, text="提示: 单击选择单个同伴，Ctrl/Shift 多选，双击可读取该行支援值。", foreground="#555555")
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
                aff_str = RELIANCE_AFFINITY_NAMES.get(e["affinity"], str(e["affinity"]))
                rank_str = RELIANCE_RANK_NAMES.get(e["rank"], str(e["rank"]))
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
            lbl_unit.config(text=f"当前同伴: {uname}" + (f" ({upid})" if upid else ""))
            entries, err = self._read_unit_support_entries(u)
            state["all_entries"] = entries
            refresh_table()
            if err:
                lbl_status.config(text=err, foreground="#b00020")
            else:
                lbl_status.config(text=f"共读取到 {len(entries)} 条支援关系（当前显示 {len(state['visible_entries'])} 条）。", foreground="#555555")

        def parse_inputs():
            try:
                val = int(var_score.get().strip())
                if not (0 <= val <= 65535):
                    raise ValueError
            except ValueError:
                messagebox.showwarning("输入无效", "请输入 0 到 65535 之间的整数作为支援值。", parent=win)
                return None, None
            return val, rank_options.get(var_rank.get())

        def apply_entries(entries, score: int, rank: int | None):
            if not entries:
                messagebox.showinfo("提示", "没有可修改的同伴条目。", parent=win)
                return
            ok_cnt = 0
            for e in entries:
                if self._write_support_entry(e["addr"], score, rank):
                    ok_cnt += 1
            reload_entries()
            rank_msg = f"，等级={rank}" if rank is not None else ""
            lbl_status.config(text=f"已成功更新 {ok_cnt} 名同伴的支援值 (支援值={score}{rank_msg})。", foreground="#1b5e20")

        def apply_to_selected():
            sel = stree.selection()
            if not sel:
                messagebox.showinfo("提示", "请先在列表中选择至少一个同伴，或点击「批量设置全部」。", parent=win)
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
                messagebox.showinfo("提示", "请先在列表中选择至少一个同伴。", parent=win)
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
            self.lbl_status.config(text="未检测到 fefw.exe（请先启动游戏）", foreground="#b00020")
            self.lbl_counts.config(text="我方(出战): -   我方(营地): -   敌方: -   友军: -")
            self.lbl_gold_cur.config(text="当前金钱: - G")
            self.lbl_gmap_date.config(text="当前日期: -   |   截止日期: -")
            self.lbl_recall_ctrl.config(text="Hook 未连接", foreground="#666666")
            self.lbl_mult_ctrl.config(text="Hook 未连接", foreground="#666666")
            self.lbl_levelup_ctrl.config(text="Hook 未连接", foreground="#666666")
            self.lbl_gmap_spawn_ctrl.config(text="DLL 未连接", foreground="#666666")
            self.custom_encounter_panel.sync_from_trainer(False)
            return

        self._sync_recall_ctrl()
        self._apply_gmap_no_encount()
        self._sync_gmap_enemy_spawn_status()
        self._sync_exp_mastery_ctrl()
        self._sync_level_up_ctrl()
        self.custom_encounter_panel.sync_from_trainer(True)

        mgr = self.mem.read_u64(MAIN_BASE + OFF_UNIT_MANAGER)
        units = self.mem.read_u64(mgr + 0x38) if mgr else None
        if not units:
            self.lbl_status.config(text=f"已连接 fefw.exe (PID: {self.mem.pid}) - 等待加载存档", foreground="#0b5394")
            return

        if self.last_units_ptr != units:
            self.peak_hp.clear()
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

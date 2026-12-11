# -*- coding: utf-8 -*-
"""
FEFW 自定义遭遇战外部选敌菜单 (配合 mods/CustomEncounter 使用)
从本地 RomFS 的 Person.bin + CNzh/Person.msbt.zst 读取全角色/敌人列表，
通过 ControlBlock 实时控制 custom_encounter.dll。
"""
import configparser
import ctypes
import ctypes.wintypes as wt
from pathlib import Path
import struct
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from i18n import (
    LABEL_BY_LANG,
    LANG_LABELS,
    detect_windows_ui_language,
    tr,
)

try:
    import zstandard
except ImportError:
    zstandard = None


def _resolve_root_and_romfs() -> tuple[Path, Path]:
    start = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    candidates = []
    for base in (start, Path.cwd()):
        cur = base
        for _ in range(4):
            if cur not in candidates:
                candidates.append(cur)
            if cur.parent == cur:
                break
            cur = cur.parent

    root = start.parent if not getattr(sys, "frozen", False) else start
    for cand in candidates:
        if (cand / "fefw.ini").is_file() or (cand / "nup_dump").is_dir() or (cand / "romfs").is_dir():
            root = cand
            break

    ini_path = root / "fefw.ini"
    if ini_path.is_file():
        cp = configparser.ConfigParser()
        try:
            cp.read(ini_path, encoding="utf-8")
            ini_romfs = cp.get("fs", "romfs", fallback="").strip()
            if ini_romfs:
                p = Path(ini_romfs)
                if p.is_dir():
                    return root, p
        except Exception:
            pass

    for rel in (
        Path("nup_dump") / "updates" / "131072" / "romfs",
        Path("romfs"),
    ):
        if (root / rel).is_dir():
            return root, root / rel

    return root, root / "nup_dump" / "updates" / "131072" / "romfs"


ROOT, ROMFS = _resolve_root_and_romfs()
PERSON_BIN = ROMFS / "GameData" / "Person.bin"
JOB_BIN = ROMFS / "GameData" / "Job.bin"
ITEM_BIN = ROMFS / "GameData" / "Item.bin"
MSG_DIR = ROMFS / "Msg"
PERSON_MSBT = MSG_DIR / "CNzh" / "Person.msbt.zst"
DISPOS_DIR = ROMFS / "GameData" / "Dispos"

TARGET_DLL = "fefw_trainer_mods.dll"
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


def detect_ui_language() -> str:
    """Detect preferred UI language ('zh', 'ja', or 'en') purely from Windows UI locale."""
    return detect_windows_ui_language()


def _load_lang_msbts(filename: str) -> dict[str, dict[str, str]]:
    en_path = MSG_DIR / "USen" / filename
    if not en_path.exists():
        en_path = MSG_DIR / "EUen" / filename
    return {
        "zh": load_msbt(MSG_DIR / "CNzh" / filename),
        "en": load_msbt(en_path),
        "ja": load_msbt(MSG_DIR / "JPja" / filename),
    }


def _load_bin_localized_names(
    bin_path: Path,
    none_marker: bytes,
    prefix: str,
    stride: int,
    m_delta: int,
    msbt_filename: str,
) -> dict[str, dict[str, str]]:
    """Map ID (e.g. JID_.../IID_...) -> {'zh': ..., 'en': ..., 'ja': ...}."""
    if not bin_path.exists():
        return {}
    data = bin_path.read_bytes()
    file_sz = len(data)
    p_none = data.find(none_marker)
    if p_none < 0:
        return {}
    off_none = data.find(struct.pack("<Q", p_none - 0x20), 0x20)
    if off_none < 0:
        return {}

    msbts = _load_lang_msbts(msbt_filename)

    def read_str(rel: int) -> str:
        if rel <= 0 or 0x20 + rel >= file_sz:
            return ""
        ed = data.find(b"\x00", 0x20 + rel)
        if ed < 0 or ed - (0x20 + rel) > 128:
            return ""
        return data[0x20 + rel:ed].decode("utf-8", "replace")

    out: dict[str, dict[str, str]] = {}
    pos = off_none
    while pos + stride <= file_sz:
        key_id = read_str(struct.unpack_from("<Q", data, pos)[0])
        if not key_id.startswith(prefix):
            break
        m_key = read_str(struct.unpack_from("<Q", data, pos + m_delta)[0])
        if key_id != none_marker.rstrip(b"\x00").decode("utf-8", "replace") and m_key:
            out[key_id] = {
                "zh": msbts["zh"].get(m_key, ""),
                "en": msbts["en"].get(m_key, ""),
                "ja": msbts["ja"].get(m_key, ""),
            }
        pos += stride
    return out


def load_persons() -> list[tuple[dict[str, str], str, str]]:
    """Return list of (names_by_lang, pid, jid) from Person.bin + Person.msbt.zst."""
    if not PERSON_BIN.exists():
        return []
    data = PERSON_BIN.read_bytes()
    msbts = _load_lang_msbts("Person.msbt.zst")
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
            fallback = eng or pid[4:]
            names = {
                "zh": msbts["zh"].get(mpid, "") or fallback,
                "en": msbts["en"].get(mpid, "") or fallback,
                "ja": msbts["ja"].get(mpid, "") or fallback,
            }
            items.append((names, pid, jid))
        pos += stride
    return items


def load_job_names() -> dict[str, dict[str, str]]:
    return _load_bin_localized_names(
        JOB_BIN, b"JID_\xe7\x84\xa1\xe3\x81\x97\x00", "JID_", 0x230, 0x18, "Job.msbt.zst"
    )


def load_item_names() -> dict[str, dict[str, str]]:
    return _load_bin_localized_names(
        ITEM_BIN, b"IID_\xe7\x84\xa1\xe3\x81\x97\x00", "IID_", 0x1C8, 0x18, "Item.msbt.zst"
    )


def unpack_ctrl_v1(raw: bytes | None):
    if not raw or len(raw) < CTRL_SIZE_V1:
        return None
    vals = struct.unpack(CTRL_FMT_V1, raw[:CTRL_SIZE_V1])
    if vals[0] != CTRL_MAGIC:
        return None
    pid_str = vals[9].split(b"\x00", 1)[0].decode("utf-8", "replace")
    return {
        "enabled": vals[3], "mode": vals[4], "trace": vals[5],
        "replace_count": vals[6], "last_status": vals[7],
        "level_override": vals[8], "target_pid": pid_str,
    }


def pack_ctrl(
    ver: int,
    enabled: int,
    mode: int,
    trace: int,
    replace_count: int,
    level_override: int,
    target_pid: str,
    target_iids: list[str] | None = None,
) -> bytes:
    pid_bytes = target_pid.encode("utf-8")[:95]
    if ver >= 2:
        iids = list(target_iids or [])[:5]
        while len(iids) < 5:
            iids.append("")
        iid_bytes = [s.encode("utf-8")[:95] for s in iids]
        return struct.pack(
            CTRL_FMT_V2,
            CTRL_MAGIC, 2, CTRL_SIZE_V2,
            enabled, mode, trace,
            replace_count, 0, level_override, pid_bytes,
            *iid_bytes,
        )
    return struct.pack(
        CTRL_FMT_V1,
        CTRL_MAGIC, 1, CTRL_SIZE_V1,
        enabled, mode, trace,
        replace_count, 0, level_override, pid_bytes,
    )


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

    def attach(self, lang: str | None = None) -> tuple[bool, str]:
        if lang is None:
            lang = detect_windows_ui_language()
        self.close()
        pid = self._find_pid()
        if not pid:
            return False, tr(lang, "ce.link_no_proc")
        h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_VM_OPERATION | PROCESS_QUERY_INFORMATION, False, pid)
        if not h:
            return False, tr(lang, "ce.link_open_fail")
        self.pid, self.handle = pid, h
        base, size = self._find_module(pid, TARGET_DLL)
        if not base:
            self.close()
            return False, tr(lang, "ce.link_no_mod", dll=TARGET_DLL)
        blob = self.read_bytes(base, size)
        if not blob:
            self.close()
            return False, tr(lang, "ce.link_read_fail")
        sig_v2 = struct.pack("<III", CTRL_MAGIC, 2, CTRL_SIZE_V2)
        idx = blob.find(sig_v2)
        if idx >= 0:
            self.ctrl_addr = base + idx
            self.ctrl_ver = 2
            return True, tr(lang, "ce.link_ok_v2", pid=pid, addr=f"{self.ctrl_addr:#x}")
        sig_v1 = struct.pack("<III", CTRL_MAGIC, 1, CTRL_SIZE_V1)
        idx = blob.find(sig_v1)
        if idx >= 0:
            self.ctrl_addr = base + idx
            self.ctrl_ver = 1
            return True, tr(lang, "ce.link_ok_v1", pid=pid, addr=f"{self.ctrl_addr:#x}")
        self.close()
        return False, tr(lang, "ce.link_no_sig")

    def read_ctrl(self):
        if not self.ctrl_addr:
            return None
        return unpack_ctrl_v1(self.read_bytes(self.ctrl_addr, CTRL_SIZE_V1))

    def write_ctrl(self, enabled: int, mode: int, trace: int, level_override: int, target_pid: str, target_iids: list[str] | None = None) -> bool:
        if not self.ctrl_addr:
            return False
        cur = self.read_ctrl()
        if not cur:
            return False
        raw = pack_ctrl(
            self.ctrl_ver, enabled, mode, trace,
            cur["replace_count"], level_override, target_pid, target_iids,
        )
        return self.write_bytes(self.ctrl_addr, raw)


class CustomEncounterPanel(ttk.Frame):
    """可嵌入金手指或独立运行的自定义遭遇战选敌面板。"""

    STATUS_KEYS = {
        0: "ce.status_idle",
        1: "ce.status_full",
        2: "ce.status_no_pid",
        3: "ce.status_char_only",
    }

    def __init__(
        self,
        parent,
        link=None,
        auto_poll: bool = True,
        lazy_load: bool = False,
        show_attach_bar: bool = True,
        lang_var: tk.StringVar | None = None,
        ui_lang_var: tk.StringVar | None = None,
    ):
        super().__init__(parent)
        self.link = link if link is not None else MemoryLink()
        self.auto_poll = auto_poll
        self.show_attach_bar = show_attach_bar
        if lang_var is not None:
            self.lang_var = lang_var
        else:
            init_lang = detect_ui_language()
            init_label = LABEL_BY_LANG.get(init_lang, "English")
            self.lang_var = tk.StringVar(value=init_label)
        self.ui_lang_var = ui_lang_var if ui_lang_var is not None else self.lang_var
        self._i18n_widgets: list[tuple[tk.Widget, str]] = []
        self._last_ctrl_state = None
        self.all_persons: list[tuple[dict[str, str], str, str]] = []
        self.person_names_by_pid: dict[str, dict[str, str]] = {}
        self.job_names: dict[str, dict[str, str]] = {}
        self.item_names: dict[str, dict[str, str]] = {}
        self.dispos_items: dict[str, list[str]] = {}
        self.filtered: list[tuple[dict[str, str], str, str]] = []
        self._data_loaded = False
        self._data_loading = False
        self._synced_pid = None

        self._build_ui()
        self.lang_var.trace_add("write", lambda *_: self._on_lang_changed())
        if self.ui_lang_var is not self.lang_var:
            self.ui_lang_var.trace_add("write", lambda *_: self.apply_ui_language())
        if lazy_load:
            self.count_var.set(self._t("ce.click_to_load"))
        else:
            self.ensure_data_loaded()
        if self.auto_poll:
            self.after(500, self.do_attach)
            self.after(1500, self.poll_status)

    def _ui_lang(self) -> str:
        return LANG_LABELS.get(self.ui_lang_var.get(), "en")

    def _t(self, key: str, **kwargs) -> str:
        return tr(self._ui_lang(), key, **kwargs)

    def _bind_text(self, widget, key: str):
        widget.config(text=self._t(key))
        self._i18n_widgets.append((widget, key))
        return widget

    def apply_ui_language(self):
        for w, key in self._i18n_widgets:
            if w.winfo_exists():
                w.config(text=self._t(key))
        self._apply_tree_headings()
        if not self._data_loaded:
            self.count_var.set(self._t("ce.loading_data" if self._data_loading else "ce.click_to_load"))
        else:
            self._update_count_label()
        if self.selected_pid:
            self._update_selected_label(self.selected_pid)
        else:
            self.sel_var.set(self._t("ce.no_sel"))
        if self._last_ctrl_state is not None:
            self._update_stats_from_ctrl(self._last_ctrl_state)
        else:
            self.stats_var.set(
                self._t("ce.stats_fmt", state=self._t("ce.state_off"), cnt=0, st=self._t("ce.status_idle"))
            )

    def _build_ui(self):
        self.status_var = tk.StringVar(value=self._t("ce.not_attached"))
        if self.show_attach_bar:
            top = ttk.Frame(self, padding=(8, 6, 8, 2))
            top.pack(fill="x")
            ttk.Label(top, textvariable=self.status_var).pack(side="left")
            self._bind_text(ttk.Button(top, command=self.do_attach), "ce.attach_refresh").pack(side="right")

        ctrl = self._bind_text(ttk.LabelFrame(self, padding=8), "ce.ctrl_frame")
        ctrl.pack(fill="x", padx=8, pady=4)
        self.trace_var = tk.BooleanVar(value=True)
        self.mode_var = tk.IntVar(value=0)
        self.level_var = tk.StringVar(value="0")
        self._bind_text(ttk.Checkbutton(ctrl, variable=self.trace_var), "ce.trace_log").grid(row=0, column=0, sticky="w", padx=4)
        self._bind_text(ttk.Radiobutton(ctrl, variable=self.mode_var, value=0), "ce.mode_all").grid(row=1, column=0, sticky="w", padx=4)
        self._bind_text(ttk.Radiobutton(ctrl, variable=self.mode_var, value=1), "ce.mode_first").grid(row=1, column=1, sticky="w", padx=4)
        lv_f = ttk.Frame(ctrl)
        lv_f.grid(row=1, column=2, sticky="w", padx=4)
        self._bind_text(ttk.Label(lv_f), "ce.level_lbl").pack(side="left")
        ttk.Entry(lv_f, textvariable=self.level_var, width=5, justify="center").pack(side="left", padx=4)

        self.sel_var = tk.StringVar(value=self._t("ce.no_sel"))
        ttk.Label(ctrl, textvariable=self.sel_var, foreground="#0b5394").grid(
            row=2, column=0, columnspan=2, sticky="w", padx=4, pady=(4, 0)
        )
        self.stats_var = tk.StringVar(
            value=self._t("ce.stats_fmt", state=self._t("ce.state_off"), cnt=0, st=self._t("ce.status_idle"))
        )
        ttk.Label(ctrl, textvariable=self.stats_var).grid(row=2, column=2, sticky="e", padx=4, pady=(4, 0))
        btn_f = ttk.Frame(ctrl)
        btn_f.grid(row=0, column=1, columnspan=2, padx=4, sticky="e")
        self.lbl_hook_status = ttk.Label(btn_f, text=self._t("hook.disconnected"), foreground="#666666")
        if not self.show_attach_bar:
            self.lbl_hook_status.pack(side="left", padx=(0, 8))
        self._bind_text(ttk.Button(btn_f, command=lambda: self.apply_ctrl(True)), "ce.apply_enable").pack(side="left", padx=(0, 6))
        self._bind_text(ttk.Button(btn_f, command=lambda: self.apply_ctrl(False)), "ce.disable_restore").pack(side="left")
        ctrl.columnconfigure(2, weight=1)

        search_f = ttk.Frame(self, padding=(8, 4))
        search_f.pack(fill="x")
        self._bind_text(ttk.Label(search_f), "ce.search_lbl").pack(side="left")
        self.query_var = tk.StringVar()
        self.query_var.trace_add("write", lambda *_: self.refresh_list())
        ttk.Entry(search_f, textvariable=self.query_var).pack(side="left", fill="x", expand=True, padx=6)
        self._bind_text(ttk.Label(search_f), "ce.lang_lbl").pack(side="left", padx=(4, 2))
        ttk.Combobox(
            search_f,
            textvariable=self.lang_var,
            values=list(LANG_LABELS.keys()),
            state="readonly",
            width=8,
        ).pack(side="left", padx=(0, 6))
        self.count_var = tk.StringVar(value=self._t("ce.count_all", total=0))
        ttk.Label(search_f, textvariable=self.count_var).pack(side="right")

        tree_f = ttk.Frame(self)
        tree_f.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        cols = ("cn", "pid", "jid", "equip")
        self.tree = ttk.Treeview(tree_f, columns=cols, show="headings", selectmode="browse")
        self._apply_tree_headings()
        self.tree.column("cn", width=130)
        self.tree.column("pid", width=230)
        self.tree.column("jid", width=155)
        self.tree.column("equip", width=240)
        sb = ttk.Scrollbar(tree_f, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self.selected_pid = ""
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", lambda *_: self.apply_ctrl(True))

    def ensure_data_loaded(self):
        if self._data_loaded or self._data_loading:
            return
        self._data_loading = True
        self.count_var.set(self._t("ce.loading_data"))

        def worker():
            persons = load_persons()
            dispos = load_dispos_items()
            jobs = load_job_names()
            items = load_item_names()
            try:
                self.after(0, lambda: self._on_data_loaded(persons, dispos, jobs, items))
            except tk.TclError:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _current_lang(self) -> str:
        return LANG_LABELS.get(self.lang_var.get(), "en")

    def _apply_tree_headings(self):
        self.tree.heading("cn", text=self._t("ce.col_name"))
        self.tree.heading("pid", text="PID")
        self.tree.heading("jid", text=self._t("ce.col_job"))
        self.tree.heading("equip", text=self._t("ce.col_equip"))

    def _on_lang_changed(self):
        self._apply_tree_headings()
        self.refresh_list()
        if self.selected_pid:
            self._update_selected_label(self.selected_pid)
        if self.ui_lang_var is self.lang_var:
            self.apply_ui_language()

    def _on_data_loaded(
        self,
        persons: list[tuple[dict[str, str], str, str]],
        dispos: dict[str, list[str]],
        jobs: dict[str, dict[str, str]],
        items: dict[str, dict[str, str]],
    ):
        self.all_persons = persons
        self.person_names_by_pid = {pid: names for names, pid, _ in persons}
        self.dispos_items = dispos
        self.job_names = jobs
        self.item_names = items
        self._data_loaded = True
        self._data_loading = False
        self.refresh_list()
        if self.selected_pid:
            self._update_selected_label(self.selected_pid)

    def _loc_from_map(self, mapping: dict[str, dict[str, str]], key: str, fallback: str) -> str:
        entry = mapping.get(key)
        if entry:
            lang = self._current_lang()
            val = entry.get(lang) or entry.get("ja") or entry.get("en") or entry.get("zh")
            if val:
                return val
        return fallback

    def _loc_person_name(self, pid: str) -> str:
        return self._loc_from_map(self.person_names_by_pid, pid, pid)

    def _loc_job_name(self, jid: str) -> str:
        return self._loc_from_map(self.job_names, jid, jid)

    def _loc_equip_text(self, pid: str) -> str:
        iids = self.dispos_items.get(pid, [])
        return ", ".join(self._loc_from_map(self.item_names, iid, iid[4:]) for iid in iids)

    def _update_selected_label(self, pid: str):
        name = self._loc_person_name(pid)
        eq = self._loc_equip_text(pid)
        eq_txt = self._t("ce.equip_fmt", eq=eq) if eq else self._t("ce.equip_default")
        name_txt = f"{name} ({pid})" if name and name != pid else pid
        self.sel_var.set(self._t("ce.selected_fmt", name=name_txt, eq=eq_txt))

    def _update_count_label(self):
        if len(self.filtered) == len(self.all_persons):
            self.count_var.set(self._t("ce.count_all", total=len(self.all_persons)))
        else:
            self.count_var.set(self._t("ce.count_match", matched=len(self.filtered), total=len(self.all_persons)))

    def refresh_list(self):
        if not self._data_loaded:
            return
        q = self.query_var.get().strip().lower()
        lang = self._current_lang()
        self.tree.delete(*self.tree.get_children())
        if not q:
            self.filtered = list(self.all_persons)
        else:
            self.filtered = []
            for names, pid, jid in self.all_persons:
                j_entry = self.job_names.get(jid) or {}
                if (
                    q in pid.lower()
                    or q in jid.lower()
                    or any(q in v.lower() for v in names.values() if v)
                    or any(q in v.lower() for v in j_entry.values() if v)
                ):
                    self.filtered.append((names, pid, jid))
        for names, pid, jid in self.filtered[:500]:
            disp_name = names.get(lang) or names.get("ja") or names.get("en") or names.get("zh") or pid
            disp_job = self._loc_job_name(jid)
            eq = self._loc_equip_text(pid)
            self.tree.insert("", "end", values=(disp_name, pid, disp_job, eq))
        self._update_count_label()

    def on_select(self, _evt=None):
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], "values")
        cn, pid = vals[0], vals[1]
        eq = vals[3] if len(vals) > 3 else ""
        self.selected_pid = pid
        eq_txt = self._t("ce.equip_fmt", eq=eq) if eq else self._t("ce.equip_default")
        self.sel_var.set(self._t("ce.selected_fmt", name=f"{cn} ({pid})", eq=eq_txt))

    def _sync_ui_from_ctrl(self, st: dict):
        self.mode_var.set(st["mode"])
        self.trace_var.set(bool(st["trace"]))
        self.level_var.set(str(st["level_override"]))
        if st["target_pid"]:
            self.selected_pid = st["target_pid"]
            self._update_selected_label(st["target_pid"])

    def _update_stats_from_ctrl(self, st: dict):
        self._last_ctrl_state = st
        state_txt = self._t("ce.state_on" if st["enabled"] else "ce.state_off")
        st_key = self.STATUS_KEYS.get(st["last_status"])
        status_txt = self._t(st_key) if st_key else str(st["last_status"])
        self.stats_var.set(
            self._t("ce.stats_fmt", state=state_txt, cnt=st["replace_count"], st=status_txt)
        )

    def do_attach(self):
        ok, msg = self.link.attach(self._ui_lang())
        self.status_var.set(msg)
        if ok:
            self._synced_pid = self.link.pid
            st = self.link.read_ctrl()
            if st:
                self._sync_ui_from_ctrl(st)
                self._update_stats_from_ctrl(st)
        else:
            self._synced_pid = None

    def _set_hook_label(self, text: str, color: str):
        if not self.show_attach_bar:
            self.lbl_hook_status.config(text=text, foreground=color)

    def sync_from_trainer(self, game_attached: bool):
        """供主金手指在轮询帧中同步连接状态与替换统计，避免重复抓取进程。"""
        if not game_attached:
            self.link.close()
            self._synced_pid = None
            self._last_ctrl_state = None
            self.status_var.set(self._t("ce.link_no_proc"))
            self._set_hook_label(self._t("hook.disconnected"), "#666666")
            self.stats_var.set(
                self._t("ce.stats_fmt", state=self._t("ce.state_off"), cnt=0, st=self._t("ce.status_idle"))
            )
            return
        if not self.link.ctrl_addr or self._synced_pid != self.link.pid:
            ok, msg = self.link.attach(self._ui_lang())
            self.status_var.set(msg)
            if not ok:
                self._synced_pid = None
                self._set_hook_label(self._t("ce.no_mod_dll"), "#b00020")
                return
            self._synced_pid = self.link.pid
            self._set_hook_label(self._t("hook.connected"), "#137333")
            st = self.link.read_ctrl()
            if st:
                self._sync_ui_from_ctrl(st)
                self._update_stats_from_ctrl(st)
            return
        self._set_hook_label(self._t("hook.connected"), "#137333")
        st = self.link.read_ctrl()
        if st:
            self._update_stats_from_ctrl(st)
        else:
            self.link.close()
            self._synced_pid = None
            self._set_hook_label(self._t("hook.disconnected"), "#666666")

    def apply_ctrl(self, enabled: bool = True):
        if not self.link.ctrl_addr:
            self.do_attach()
            if not self.link.ctrl_addr:
                messagebox.showwarning(self._t("dlg.notice"), self.status_var.get())
                return
        if enabled and not self.selected_pid:
            messagebox.showwarning(self._t("dlg.notice"), self._t("ce.select_enemy_first"))
            return
        try:
            lv = max(0, min(99, int(self.level_var.get().strip() or "0")))
        except ValueError:
            lv = 0
        iids = self.dispos_items.get(self.selected_pid, [])
        ok = self.link.write_ctrl(
            1 if enabled else 0,
            self.mode_var.get(),
            1 if self.trace_var.get() else 0,
            lv,
            self.selected_pid,
            iids,
        )
        if ok:
            if enabled:
                eq_info = self._t("ce.eq_cnt", cnt=len(iids)) if iids else ""
                self.status_var.set(
                    self._t("ce.enabled_msg", lv=lv, pid=self.selected_pid, eq_info=eq_info)
                )
                self._set_hook_label(self._t("ce.enabled_short"), "#137333")
            else:
                self.status_var.set(self._t("ce.disabled_msg"))
                self._set_hook_label(self._t("ce.disabled_short"), "#666666")
            st = self.link.read_ctrl()
            if st:
                self._update_stats_from_ctrl(st)
        else:
            self.status_var.set(self._t("ce.write_fail_msg"))
            if not self.show_attach_bar:
                self._set_hook_label(self._t("ce.write_fail_short"), "#b00020")
                messagebox.showerror(self._t("dlg.error"), self._t("ce.write_fail_dlg"))

    def poll_status(self):
        if self.link.ctrl_addr:
            st = self.link.read_ctrl()
            if st:
                self._update_stats_from_ctrl(st)
        self.after(1000, self.poll_status)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(tr(detect_ui_language(), "ce.win_title"))
        self.geometry("900x580")
        panel = CustomEncounterPanel(self, link=MemoryLink(), auto_poll=True, lazy_load=False)
        panel.pack(fill="both", expand=True)


if __name__ == "__main__":
    App().mainloop()

# -*- coding: utf-8 -*-
"""
FEFW 数值定位辅助工具 (适配 fefw-recomp / fefw.exe, update 131072)

用法示例:
  1. 用中文/日文/英文关键词反查 MSBT 标签 ID:
     python locate_helper.py msbt 因果碎片
     python locate_helper.py msbt 因果の欠片 --lang JPja

  2. Dump 运行中 fefw.exe 的全局参数管理器 (GmapParamManager, +0x00~+0x120):
     python locate_helper.py dump-param
     python locate_helper.py dump-param --size 0x200

  3. 在运行中 fefw.exe 的 .rodata 搜索字符串并查找 .text 中的 ADRP+ADD 交叉引用:
     python locate_helper.py xref MID_Sys_Fragment

  4. 查找对指定全局管理器指针字段的直接访问 (验证读写指令与上限常量):
     python locate_helper.py struct-access 0x220AB10 0x50
"""

import argparse
import ctypes
import ctypes.wintypes as wt
import glob
import os
import re
import struct
import sys

try:
    import zstandard as zstd
except ImportError:
    zstd = None

# ---------------------------------------------------------------------------
# 游戏常量 (fefw.exe, update 131072)
# ---------------------------------------------------------------------------
MAIN_BASE = 0x7100000000
TEXT_BASE = MAIN_BASE
TEXT_SIZE = 0x1A452F0
RODATA_BASE = MAIN_BASE + 0x1A46000
RODATA_SIZE = 0x546C58
OFF_GMAP_PARAM_MGR = 0x220AB10

KNOWN_GMAP_PARAM_FIELDS = {
    0x30: "GmapParamTable*",
    0x48: "Gold (uint32)",
    0x4C: "HonorExp (uint32)",
    0x50: "Fragment / 因果碎片 (uint32)",
    0x80: "GameReliance::Impl*",
    0xA0: "DivineSandPtr* (+0x68 = Sand)",
}

# Windows API
PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
TH32CS_SNAPPROCESS = 0x00000002
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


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


class ProcessReader:
    def __init__(self, exe_name: str = "fefw.exe"):
        self.k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
        self.k32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        self.k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        self.k32.OpenProcess.restype = wt.HANDLE
        self.k32.ReadProcessMemory.argtypes = [
            wt.HANDLE,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_size_t,
            ctypes.POINTER(ctypes.c_size_t),
        ]
        self.k32.ReadProcessMemory.restype = wt.BOOL

        self.pid = self._find_pid(exe_name)
        if not self.pid:
            raise RuntimeError(f"未找到运行中的 {exe_name} 进程，请先启动游戏并加载存档。")
        self.handle = self.k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, self.pid)
        if not self.handle:
            raise RuntimeError(f"无法打开进程 PID={self.pid} (err={ctypes.get_last_error()})。")

    def _find_pid(self, exe_name: str) -> int:
        snap = self.k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snap == INVALID_HANDLE_VALUE:
            return 0
        try:
            pe = PROCESSENTRY32W()
            pe.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            if not self.k32.Process32FirstW(snap, ctypes.byref(pe)):
                return 0
            target = exe_name.lower()
            while True:
                if pe.szExeFile.lower() == target:
                    return int(pe.th32ProcessID)
                if not self.k32.Process32NextW(snap, ctypes.byref(pe)):
                    break
            return 0
        finally:
            self.k32.CloseHandle(snap)

    def read(self, addr: int, size: int) -> bytes:
        buf = ctypes.create_string_buffer(size)
        n = ctypes.c_size_t()
        ok = self.k32.ReadProcessMemory(self.handle, ctypes.c_void_p(addr), buf, size, ctypes.byref(n))
        if not ok:
            raise RuntimeError(f"ReadProcessMemory 失败: {addr:#x} (size={size:#x})")
        return buf.raw[: n.value]

    def read_u64(self, addr: int) -> int:
        return struct.unpack("<Q", self.read(addr, 8))[0]

    def close(self):
        if self.handle:
            self.k32.CloseHandle(self.handle)
            self.handle = None


# ---------------------------------------------------------------------------
# 轻量 ARM64 解码 (覆盖定位最常用的指令)
# ---------------------------------------------------------------------------
def decode_arm64(pc: int, insn: int) -> str:
    if insn == 0xD65F03C0:
        return "RET"
    if insn == 0xD503201F:
        return "NOP"
    if (insn & 0x9F000000) == 0x90000000:  # ADRP
        immlo = (insn >> 29) & 3
        immhi = (insn >> 5) & 0x7FFFF
        imm = (immhi << 2) | immlo
        if imm & (1 << 20):
            imm -= 1 << 21
        return f"ADRP X{insn & 31}, {(pc & ~0xFFF) + (imm << 12):#x}"
    if (insn & 0xFFC00000) == 0x91000000:  # ADD imm64
        return f"ADD X{insn & 31}, X{(insn >> 5) & 31}, #{(insn >> 10) & 0xFFF:#x}"
    if (insn & 0xFFC00000) == 0xF9400000:  # LDR X imm
        return f"LDR X{insn & 31}, [X{(insn >> 5) & 31}, #{((insn >> 10) & 0xFFF) * 8:#x}]"
    if (insn & 0xFFC00000) == 0xB9400000:  # LDR W imm
        return f"LDR W{insn & 31}, [X{(insn >> 5) & 31}, #{((insn >> 10) & 0xFFF) * 4:#x}]"
    if (insn & 0xFFC00000) == 0xB9000000:  # STR W imm
        return f"STR W{insn & 31}, [X{(insn >> 5) & 31}, #{((insn >> 10) & 0xFFF) * 4:#x}]"
    if (insn & 0xFF800000) == 0x52800000:  # MOVZ W
        shift = ((insn >> 21) & 3) * 16
        imm16 = (insn >> 5) & 0xFFFF
        return f"MOVZ W{insn & 31}, #{imm16:#x}" + (f", LSL #{shift}" if shift else "")
    if (insn & 0xFF800000) == 0x72800000:  # MOVK W
        shift = ((insn >> 21) & 3) * 16
        imm16 = (insn >> 5) & 0xFFFF
        return f"MOVK W{insn & 31}, #{imm16:#x}, LSL #{shift}"
    if (insn & 0xFC000000) == 0x94000000:  # BL
        imm26 = insn & 0x3FFFFFF
        if imm26 & (1 << 25):
            imm26 -= 1 << 26
        return f"BL {pc + imm26 * 4:#x}"
    if (insn & 0xFC000000) == 0x14000000:  # B
        imm26 = insn & 0x3FFFFFF
        if imm26 & (1 << 25):
            imm26 -= 1 << 26
        return f"B {pc + imm26 * 4:#x}"
    if (insn & 0xFF000000) == 0xB4000000:  # CBZ X
        imm19 = (insn >> 5) & 0x7FFFF
        if imm19 & (1 << 18):
            imm19 -= 1 << 19
        return f"CBZ X{insn & 31}, {pc + imm19 * 4:#x}"
    return f"0x{insn:08x}"


def dump_disasm(text: bytes, center_va: int, before: int = 4, after: int = 8):
    start_va = max(TEXT_BASE, center_va - before * 4)
    end_va = min(TEXT_BASE + len(text), center_va + (after + 1) * 4)
    for va in range(start_va, end_va, 4):
        insn = struct.unpack_from("<I", text, va - TEXT_BASE)[0]
        mark = ">>>" if va == center_va else "   "
        print(f"  {mark} {va:#x}: {decode_arm64(va, insn)}")


# ---------------------------------------------------------------------------
# MSBT 解析与搜索
# ---------------------------------------------------------------------------
def find_romfs_msg_dir(lang: str) -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(here, "..", "nup_dump", "updates", "131072", "romfs", "Msg", lang),
        os.path.join(os.getcwd(), "nup_dump", "updates", "131072", "romfs", "Msg", lang),
    ]
    for p in candidates:
        if os.path.isdir(p):
            return os.path.abspath(p)
    raise RuntimeError(f"未找到 Msg/{lang} 目录，请在游戏根目录或 trainer 目录下运行。")


def parse_msbt(raw: bytes):
    if raw[:8] != b"MsgStdBn":
        return []
    enc = raw[12]  # 0=UTF-8, 1=UTF-16LE
    pos = 0x20
    lbl_body = None
    txt_body = None
    while pos + 16 <= len(raw):
        tag = raw[pos : pos + 4]
        sz = struct.unpack_from("<I", raw, pos + 4)[0]
        body = raw[pos + 16 : pos + 16 + sz]
        if tag == b"LBL1":
            lbl_body = body
        elif tag == b"TXT2":
            txt_body = body
        pos += 16 + ((sz + 15) & ~15)
    if txt_body is None:
        return []

    msg_count = struct.unpack_from("<I", txt_body, 0)[0]
    offsets = [struct.unpack_from("<I", txt_body, 4 + i * 4)[0] for i in range(msg_count)]
    texts = []
    for i, off in enumerate(offsets):
        end = offsets[i + 1] if i + 1 < msg_count else len(txt_body)
        chunk = txt_body[off:end]
        if enc == 0:
            s = chunk.split(b"\x00", 1)[0].decode("utf-8", "ignore")
        else:
            s = chunk.decode("utf-16-le", "ignore").split("\x00", 1)[0]
        # 清理控制符以便阅读
        s = re.sub(r"[\x00-\x1f]+", " ", s).strip()
        texts.append(s)

    labels = [""] * msg_count
    if lbl_body is not None:
        bucket_cnt = struct.unpack_from("<I", lbl_body, 0)[0]
        for b in range(bucket_cnt):
            cnt, off = struct.unpack_from("<II", lbl_body, 4 + b * 8)
            cur = off
            for _ in range(cnt):
                if cur >= len(lbl_body):
                    break
                ln = lbl_body[cur]
                cur += 1
                name = lbl_body[cur : cur + ln].decode("ascii", "ignore")
                cur += ln
                idx = struct.unpack_from("<I", lbl_body, cur)[0]
                cur += 4
                if idx < msg_count:
                    labels[idx] = name

    return list(zip(labels, texts))


def cmd_msbt(args):
    if zstd is None:
        raise RuntimeError("缺少 zstandard 库，请先安装: pip install zstandard")
    msg_dir = find_romfs_msg_dir(args.lang)
    dctx = zstd.ZstdDecompressor()
    kw = args.keyword.lower()
    total = 0
    for path in sorted(glob.glob(os.path.join(msg_dir, "*.msbt.zst"))):
        with open(path, "rb") as f:
            raw = dctx.decompress(f.read())
        if args.keyword.encode("utf-8") not in raw and args.keyword.encode("utf-16-le") not in raw:
            continue
        fn = os.path.basename(path)
        for lbl, txt in parse_msbt(raw):
            if kw in txt.lower() or kw in lbl.lower():
                print(f"[{fn}] {lbl or '(no_label)'} = {txt}")
                total += 1
                if total >= args.limit:
                    print(f"... 已达到上限 {args.limit} 条，可用 --limit 调大")
                    return
    if total == 0:
        print(f"未在 Msg/{args.lang} 中找到包含 '{args.keyword}' 的条目。")


# ---------------------------------------------------------------------------
# 内存 Dump & 交叉引用
# ---------------------------------------------------------------------------
def cmd_dump_param(args):
    size = int(args.size, 0)
    pr = ProcessReader()
    try:
        mgr = pr.read_u64(MAIN_BASE + OFF_GMAP_PARAM_MGR)
        print(f"PID={pr.pid}  GmapParamManager = {mgr:#x}")
        if not mgr:
            print("GmapParamManager 为空，请先加载存档。")
            return
        data = pr.read(mgr, size)
        for off in range(0, len(data), 8):
            u32a, u32b = struct.unpack_from("<II", data, off)
            u64 = struct.unpack_from("<Q", data, off)[0]
            note_a = KNOWN_GMAP_PARAM_FIELDS.get(off, "")
            note_b = KNOWN_GMAP_PARAM_FIELDS.get(off + 4, "")
            notes = " | ".join(x for x in (note_a, note_b) if x)
            suffix = f"  <-- {notes}" if notes else ""
            print(f"+{off:#04x}: u32=({u32a:>10}, {u32b:>10})  u64={u64:#014x}{suffix}")
    finally:
        pr.close()


def find_adrp_add_xrefs(text: bytes, target_va: int):
    target_page = target_va & ~0xFFF
    target_off = target_va & 0xFFF
    hits = []
    for pc in range(0, len(text) - 16, 4):
        insn = struct.unpack_from("<I", text, pc)[0]
        if (insn & 0x9F000000) == 0x90000000:
            immlo = (insn >> 29) & 3
            immhi = (insn >> 5) & 0x7FFFF
            imm = (immhi << 2) | immlo
            if imm & (1 << 20):
                imm -= 1 << 21
            va = TEXT_BASE + pc
            if ((va & ~0xFFF) + (imm << 12)) == target_page:
                rd = insn & 31
                for k in range(1, 5):
                    i2 = struct.unpack_from("<I", text, pc + k * 4)[0]
                    if (i2 & 0xFFC00000) == 0x91000000:
                        rn = (i2 >> 5) & 31
                        imm12 = (i2 >> 10) & 0xFFF
                        if rn == rd and imm12 == target_off:
                            hits.append(va)
                            break
    return hits


def cmd_xref(args):
    pr = ProcessReader()
    try:
        ro = pr.read(RODATA_BASE, RODATA_SIZE)
        needle = args.needle.encode("utf-8")
        matches = []
        idx = 0
        while True:
            i = ro.find(needle, idx)
            if i == -1:
                break
            end = ro.find(b"\x00", i)
            s = ro[i:end].decode("utf-8", "ignore")
            matches.append((RODATA_BASE + i, s))
            idx = i + 1
            if len(matches) >= 10:
                break
        if not matches:
            print(f".rodata 中未找到 '{args.needle}'")
            return
        print(f"在 .rodata 找到 {len(matches)} 个匹配:")
        for va, s in matches:
            print(f"  {va:#x}: {s}")

        text = pr.read(TEXT_BASE, TEXT_SIZE)
        for va, s in matches:
            hits = find_adrp_add_xrefs(text, va)
            print(f"\n=== Xrefs to {va:#x} ({s}) : {len(hits)} hits ===")
            for h in hits[: args.limit]:
                dump_disasm(text, h, before=3, after=6)
                print()
    finally:
        pr.close()


def cmd_struct_access(args):
    mgr_off = int(args.mgr_off, 0)
    field_off = int(args.field_off, 0)
    ptr_va = MAIN_BASE + mgr_off
    target_page = ptr_va & ~0xFFF
    target_off = ptr_va & 0xFFF

    pr = ProcessReader()
    try:
        text = pr.read(TEXT_BASE, TEXT_SIZE)
        hits = []
        for pc in range(0, len(text) - 24, 4):
            insn = struct.unpack_from("<I", text, pc)[0]
            if (insn & 0x9F000000) == 0x90000000:
                immlo = (insn >> 29) & 3
                immhi = (insn >> 5) & 0x7FFFF
                imm = (immhi << 2) | immlo
                if imm & (1 << 20):
                    imm -= 1 << 21
                va = TEXT_BASE + pc
                if ((va & ~0xFFF) + (imm << 12)) == target_page:
                    rd = insn & 31
                    i2 = struct.unpack_from("<I", text, pc + 4)[0]
                    if (i2 & 0xFFC00000) == 0xF9400000 and ((i2 >> 5) & 31) == rd and (((i2 >> 10) & 0xFFF) * 8) == target_off:
                        rt = i2 & 31
                        for k in range(2, 8):
                            i3 = struct.unpack_from("<I", text, pc + k * 4)[0]
                            if (i3 & 0xFF800000) == 0xB9000000 and ((i3 >> 5) & 31) == rt:
                                off3 = ((i3 >> 10) & 0xFFF) * 4
                                if off3 == field_off:
                                    op = "LDR" if (i3 & 0x00400000) else "STR"
                                    hits.append((va, op))
                                    break
        print(f"访问 [*(MAIN+{mgr_off:#x}) + {field_off:#x}] 共 {len(hits)} 处:")
        for va, op in hits[: args.limit]:
            print(f"\n--- {op} @ {va:#x} ---")
            dump_disasm(text, va, before=2, after=8)
    finally:
        pr.close()


def main():
    parser = argparse.ArgumentParser(description="FEFW 数值定位辅助工具")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_msbt = sub.add_parser("msbt", help="按文本关键词搜索 MSBT 内部标签")
    p_msbt.add_argument("keyword", help="要搜索的中文/日文/英文关键词")
    p_msbt.add_argument("--lang", default="CNzh", help="语言目录 (默认 CNzh，可选 JPja / USen 等)")
    p_msbt.add_argument("--limit", type=int, default=30, help="最多显示条数")
    p_msbt.set_defaults(func=cmd_msbt)

    p_dump = sub.add_parser("dump-param", help="Dump 运行中 fefw.exe 的 GmapParamManager")
    p_dump.add_argument("--size", default="0x100", help="Dump 字节数 (默认 0x100)")
    p_dump.set_defaults(func=cmd_dump_param)

    p_xref = sub.add_parser("xref", help="在 .rodata 搜索字符串并查找 .text 交叉引用")
    p_xref.add_argument("needle", help="ASCII 字符串或子串 (如 MID_Sys_Fragment)")
    p_xref.add_argument("--limit", type=int, default=8, help="每个匹配最多显示的引用数")
    p_xref.set_defaults(func=cmd_xref)

    p_sa = sub.add_parser("struct-access", help="查找对全局管理器指针某字段的 LDR/STR 访问")
    p_sa.add_argument("mgr_off", help="管理器相对 MAIN_BASE 的偏移 (如 0x220AB10)")
    p_sa.add_argument("field_off", help="字段偏移 (如 0x50)")
    p_sa.add_argument("--limit", type=int, default=10, help="最多显示条数")
    p_sa.set_defaults(func=cmd_struct_access)

    args = parser.parse_args()
    try:
        args.func(args)
    except RuntimeError as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

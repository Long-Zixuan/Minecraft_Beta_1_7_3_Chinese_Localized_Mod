#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Minecraft Beta 1.7.3 汉化补丁 —— 字节码字符串常量替换器
=====================================================

原理：
    Beta 1.7.3 没有模组加载器，玩家直接把改好的文件塞进 minecraft.jar。
    很多英文文本（窗口标题 "Minecraft"、物品/方块名、死亡信息、成就名等）是直接
    以字符串常量写死在 .class 文件的常量池（constant pool）里的。

    本脚本不反编译、不重新编译，而是：
        1. 解析每个 .class 文件的常量池；
        2. 找到被 CONSTANT_String 引用的 CONSTANT_Utf8 条目；
        3. 若其内容命中翻译词典，就用「修改过的 UTF-8」编码把英文替换成中文。

    因此它可以直接作用在原版（混淆后的）minecraft.jar 上，无需 MCP。

仅依赖 Python 标准库（zipfile / struct）。
"""
from __future__ import annotations

import argparse
import io
import os
import struct
import sys
import zipfile

# ---------------------------------------------------------------------------
# 常量池相关常量
# ---------------------------------------------------------------------------
CONSTANT_Utf8 = 1
CONSTANT_Integer = 3
CONSTANT_Float = 4
CONSTANT_Long = 5
CONSTANT_Double = 6
CONSTANT_Class = 7
CONSTANT_String = 8
CONSTANT_Fieldref = 9
CONSTANT_Methodref = 10
CONSTANT_InterfaceMethodref = 11
CONSTANT_NameAndType = 12
CONSTANT_MethodHandle = 15
CONSTANT_MethodType = 16
CONSTANT_Dynamic = 17
CONSTANT_InvokeDynamic = 18
CONSTANT_Module = 19
CONSTANT_Package = 20


# ---------------------------------------------------------------------------
# 存档 / NBT 键保护
# ---------------------------------------------------------------------------
# 这些字符串同时也是写进 level.dat / 区块 / 玩家背包的 NBT 键，
# 翻译它们会让存档与未汉化版本不兼容（物品、方块、实体数据读不出来）。
SAVE_KEYS = {
    "Inventory",   # 玩家/容器背包列表
    "Items",       # 箱子/熔炉/发射器/物品堆 NBT
    "Blocks",      # 区块方块数据
    "Air",         # 实体氧气
    "Fire",        # 实体着火
    "Saddle",      # 猪/马鞍 NBT
    "Potion",      # 药水 NBT（b1.7.3 无药水，留作保险）
}

# 少数类里同名串其实是 GUI 文案（直接画到屏幕，不是 NBT 键），可以照常翻译
SAVE_KEY_DISPLAY_CLASSES = {"gq.class", "oo.class", "ov.class", "ix.class"}


def skip_keys_for(class_name: str) -> set:
    """该 class 里禁止替换的字符串；GUI 文案类返回空集合。"""
    return set() if class_name in SAVE_KEY_DISPLAY_CLASSES else SAVE_KEYS


def _u1(data: bytes, off: int) -> int:
    return data[off]


def _u2(data: bytes, off: int) -> int:
    return struct.unpack_from(">H", data, off)[0]


def _u2b(v: int) -> bytes:
    return struct.pack(">H", v & 0xFFFF)


def modified_utf8_encode(text: str) -> bytes:
    """把 Python 字符串编码为 JVM class 文件使用的「修改过的 UTF-8」。

    与标准 UTF-8 的唯一区别：
      * U+0000 编码为 0xC0 0x80（而非 0x00）
      * 增补平面字符（码点 > 0xFFFF）先拆成代理对再各自按 3 字节编码
    中文（BMP 区）与标准 UTF-8 完全一致。
    """
    out = bytearray()
    for ch in text:
        cp = ord(ch)
        if cp == 0:
            out += b"\xc0\x80"
        elif cp < 0x80:
            out.append(cp)
        elif cp < 0x800:
            out.append(0xC0 | (cp >> 6))
            out.append(0x80 | (cp & 0x3F))
        elif cp < 0x10000:
            out.append(0xE0 | (cp >> 12))
            out.append(0x80 | ((cp >> 6) & 0x3F))
            out.append(0x80 | (cp & 0x3F))
        else:
            cp -= 0x10000
            hi = 0xD800 + (cp >> 10)
            lo = 0xDC00 + (cp & 0x3FF)
            for c in (hi, lo):
                out.append(0xE0 | (c >> 12))
                out.append(0x80 | ((c >> 6) & 0x3F))
                out.append(0x80 | (c & 0x3F))
    return bytes(out)


def modified_utf8_decode(raw: bytes) -> str:
    """解码修改过的 UTF-8（用于读取常量池里已有的字符串）。"""
    out = []
    i, n = 0, len(raw)
    while i < n:
        b0 = raw[i]
        if b0 & 0x80 == 0:
            out.append(chr(b0))
            i += 1
        elif b0 & 0xE0 == 0xC0:
            b1 = raw[i + 1]
            cp = ((b0 & 0x1F) << 6) | (b1 & 0x3F)
            out.append("\x00" if cp == 0 else chr(cp))
            i += 2
        elif b0 & 0xF0 == 0xE0:
            b1, b2 = raw[i + 1], raw[i + 2]
            cp = ((b0 & 0x0F) << 12) | ((b1 & 0x3F) << 6) | (b2 & 0x3F)
            out.append(chr(cp))
            i += 3
        else:
            # 4 字节（代理对）—— 正常文本极少见，直接回退为 U+FFFD
            out.append("\ufffd")
            i += 4
    return "".join(out)


def patch_class(data: bytes, mapping: dict, skip: set | None = None) -> tuple[bytes, int, list[str]]:
    """替换一个 .class 文件里的字符串常量。

    返回 (新字节, 替换次数, 被替换的英文原文列表)。
    mapping: {英文原文 -> 中文译文}
    """
    if len(data) < 10 or data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("不是合法的 .class 文件")

    cp_count = _u2(data, 8)
    off = 10

    # cp_index -> (bytes_offset, length, decoded_value)
    utf8_entries: dict[int, tuple[int, int, str]] = {}
    # 被 CONSTANT_String 引用的 Utf8 索引（只替换这些，绝不误伤字段/方法名）
    string_refs: list[int] = []

    i = 1
    while i < cp_count:
        tag = _u1(data, off)
        if tag == CONSTANT_Utf8:
            length = _u2(data, off + 1)
            boff = off + 3
            raw = data[boff:boff + length]
            utf8_entries[i] = (boff, length, modified_utf8_decode(raw))
            off += 3 + length
        elif tag == CONSTANT_String:
            string_refs.append(_u2(data, off + 1))
            off += 3
        elif tag in (CONSTANT_Integer, CONSTANT_Float):
            off += 5
        elif tag in (CONSTANT_Long, CONSTANT_Double):
            off += 9
            i += 1  # long/double 占两个槽位
        elif tag in (CONSTANT_Class, CONSTANT_MethodType, CONSTANT_Module, CONSTANT_Package):
            off += 3
        elif tag in (CONSTANT_Fieldref, CONSTANT_Methodref,
                     CONSTANT_InterfaceMethodref, CONSTANT_NameAndType,
                     CONSTANT_Dynamic, CONSTANT_InvokeDynamic):
            off += 5
        elif tag == CONSTANT_MethodHandle:
            off += 4
        else:
            raise ValueError(f"未知常量池标签 {tag} @cp#{i}")
        i += 1

    if skip is None:
        skip = SAVE_KEYS

    # 收集替换点：(bytes_offset, old_length, new_bytes)
    replacements: list[tuple[int, int, bytes]] = []
    matched: list[str] = []
    for cp in string_refs:
        ent = utf8_entries.get(cp)
        if ent is None:
            continue
        boff, length, val = ent
        if val in skip:   # 存档/NBT 键，绝不翻译
            continue
        new_val = mapping.get(val)
        if new_val is not None and new_val != val:
            replacements.append((boff, length, modified_utf8_encode(new_val)))
            matched.append(val)

    if not replacements:
        return data, 0, []

    # 去重（多个 CONSTANT_String 可能共享同一个 Utf8），并按偏移排序
    uniq: dict[int, tuple[int, bytes]] = {}
    for boff, length, new in replacements:
        uniq[boff] = (length, new)
    ordered = sorted(uniq.items())

    out = bytearray()
    prev = 0
    for boff, (length, new) in ordered:
        # 长度字段在 bytes 前面 2 字节处
        out += data[prev:boff - 2]
        out += _u2b(len(new))
        out += new
        prev = boff + length
    out += data[prev:]
    return bytes(out), len(ordered), matched


# ---------------------------------------------------------------------------
# jar 处理
# ---------------------------------------------------------------------------
def translate_lang_values(text: str, mapping: dict) -> tuple[str, int]:
    """按「值」翻译 lang/en_US.lang 的每一行（key=EnglishValue）。"""
    out_lines = []
    hits = 0
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
            out_lines.append(line)
            continue
        key, _, value = line.partition("=")
        new_value = mapping.get(value)
        if new_value is not None and new_value != value:
            out_lines.append(f"{key}={new_value}")
            hits += 1
        else:
            out_lines.append(line)
    return "\n".join(out_lines) + ("\n" if text.endswith("\n") else ""), hits


def collect_changed_files(
    jar_path: str,
    mapping: dict,
    font_png: bytes | None = None,
    extra_files: dict[str, bytes] | None = None,
) -> tuple[dict[str, bytes], dict]:
    """只收集需要「替换/新增」的文件，返回 {jar 内相对路径: 新字节}。

    不生成、不修改完整 jar —— 这正是「jar mod」补丁包的形态：
    玩家自己用压缩软件打开 minecraft.jar、删掉 META-INF、把这些文件拖进去覆盖。

    返回 (files, stats)。
    """
    files: dict[str, bytes] = {}
    stats = {"class_files": 0, "patched_classes": 0,
             "string_replacements": 0, "lang_lines": 0}

    if not os.path.isfile(jar_path):
        raise FileNotFoundError(f"找不到 jar：{jar_path}")

    with zipfile.ZipFile(jar_path) as zin:
        lang_text = None
        for item in zin.infolist():
            name = item.filename
            if name.startswith("META-INF/"):
                continue  # 不打包签名目录（玩家需自行删除）

            data = zin.read(name)

            if name.endswith(".class"):
                stats["class_files"] += 1
                try:
                    data, n, _ = patch_class(data, mapping, skip=skip_keys_for(name))
                except ValueError:
                    n = 0
                if n:
                    stats["patched_classes"] += 1
                    stats["string_replacements"] += n
                    files[name] = data
            elif name == "lang/en_US.lang":
                lang_text = data.decode("utf-8", errors="replace")

        # 翻译 lang 文件：en_US 覆盖值，另附一份 zh_CN 副本
        if lang_text is not None:
            translated, hits = translate_lang_values(lang_text, mapping)
            stats["lang_lines"] = hits
            files["lang/en_US.lang"] = translated.encode("utf-8")
            if hits:
                files["lang/zh_CN.lang"] = translated.encode("utf-8")

    # 字体（可选）：覆盖 font/default.png
    if font_png is not None:
        files["font/default.png"] = font_png

    # 额外文件（例如字体配套资源）
    for rel, blob in (extra_files or {}).items():
        files[rel] = blob

    return files, stats



# ---------------------------------------------------------------------------
# 报告模式：列出 jar 中所有「可打印」的字符串常量，方便核对漏译
# ---------------------------------------------------------------------------
def _is_printable_ascii(s: str) -> bool:
    if not s:
        return False
    # 只关注像 UI 文案的字符串：含字母且可读
    letters = sum(c.isalpha() for c in s)
    if letters < 2:
        return False
    return all(ord(c) < 0x80 for c in s) and s.strip() == s


def extract_strings_from_class(data: bytes) -> set[str]:
    cp_count = _u2(data, 8)
    off = 10
    utf8_entries: dict[int, str] = {}
    string_refs: list[int] = []
    i = 1
    while i < cp_count:
        tag = _u1(data, off)
        if tag == CONSTANT_Utf8:
            length = _u2(data, off + 1)
            raw = data[off + 3:off + 3 + length]
            utf8_entries[i] = modified_utf8_decode(raw)
            off += 3 + length
        elif tag == CONSTANT_String:
            string_refs.append(_u2(data, off + 1))
            off += 3
        elif tag in (CONSTANT_Integer, CONSTANT_Float):
            off += 5
        elif tag in (CONSTANT_Long, CONSTANT_Double):
            off += 9
            i += 1
        elif tag in (CONSTANT_Class, CONSTANT_MethodType, CONSTANT_Module, CONSTANT_Package):
            off += 3
        elif tag in (CONSTANT_Fieldref, CONSTANT_Methodref,
                     CONSTANT_InterfaceMethodref, CONSTANT_NameAndType,
                     CONSTANT_Dynamic, CONSTANT_InvokeDynamic):
            off += 5
        elif tag == CONSTANT_MethodHandle:
            off += 4
        else:
            break
        i += 1
    result = set()
    for cp in string_refs:
        v = utf8_entries.get(cp)
        if v and _is_printable_ascii(v):
            result.add(v)
    return result


def report_strings(jar_path: str, mapping: dict) -> None:
    all_strings: set[str] = set()
    with zipfile.ZipFile(jar_path) as zin:
        for item in zin.infolist():
            if item.filename.endswith(".class"):
                try:
                    all_strings |= extract_strings_from_class(zin.read(item.filename))
                except ValueError:
                    pass
    untranslated = sorted(s for s in all_strings if s not in mapping)
    print(f"\n共发现 {len(all_strings)} 条英文字符串常量，其中 {len(all_strings) - len(untranslated)} 条已在词典中。")
    print("以下字符串尚未翻译（可复制到 translations.py 继续补充）：\n")
    for s in untranslated:
        print(f"  {s!r}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        description="Minecraft Beta 1.7.3 汉化 —— 漏译检查：列出 jar 中尚未翻译的英文字符串")
    ap.add_argument("--jar", required=True, help="原版 minecraft.jar 路径")
    ap.add_argument("--report", action="store_true", help="（兼容旧用法，可省略）")
    args = ap.parse_args(argv)

    try:
        from translations import HARDCODED
    except ImportError:
        print("错误：找不到 translations.py（翻译词典）。请先创建该文件。", file=sys.stderr)
        return 2

    report_strings(args.jar, HARDCODED)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

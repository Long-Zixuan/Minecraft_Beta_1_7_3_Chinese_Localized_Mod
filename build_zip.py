#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「手动安装」汉化补丁包（zip）。

zip 里只有需要替换/新增的文件：
  - 汉化后的 .class（字符串已替换）
  - lang/en_US.lang（中文，已 \\uXXXX 转义，Properties.load 才能正确读）
  - font/default.png、font/charset.txt（中文字体）
  - sj.class（新的 FontRenderer）
  - 安装说明.txt

安装方式（玩家手动）：
  用压缩软件打开 b1.7.3.jar → 删掉 META-INF → 把 zip 里所有文件拖进去覆盖。

用法：
    python build_zip.py --jar "<原版 b1.7.3.jar>"
    python build_zip.py --jar "<原版 b1.7.3.jar>" --out "dist/xxx.zip"
"""
import argparse
import os
import sys
import zipfile

import patch
from translations import HARDCODED

HERE = os.path.dirname(os.path.abspath(__file__))


def escape_lang(text: str) -> str:
    """非 ASCII 字符转成 \\uXXXX —— b1.7.3 用 Properties.load(InputStream) 按
    ISO-8859-1 解码，只有转义序列才能把中文正确还原。"""
    return "".join(
        ch if ord(ch) < 128 else "\\u%04x" % ord(ch)
        for ch in text
    )


def build_zip(jar: str, out: str) -> dict:
    files: dict[str, bytes] = {}
    stats = {"classes": 0, "patched": 0, "strings": 0, "lang": 0}

    print("读取 " + jar + " ...")
    with zipfile.ZipFile(jar) as zin:
        for item in zin.infolist():
            name = item.filename
            if name.startswith("META-INF/") or name.endswith("/"):
                continue  # 签名目录不打包；目录条目跳过
            data = zin.read(name)
            if name.endswith(".class"):
                stats["classes"] += 1
                try:
                    data, n, _ = patch.patch_class(data, HARDCODED, skip=patch.skip_keys_for(name))
                except ValueError:
                    n = 0
                if n:
                    stats["patched"] += 1
                    stats["strings"] += n
                    files[name] = data
            elif name.startswith("lang/") and name.endswith(".lang"):
                # en_US.lang 与 stats_US.lang 都要翻（成就/统计在后者里）
                text = data.decode("utf-8", "replace")
                translated, hits = patch.translate_lang_values(text, HARDCODED)
                if hits:
                    stats["lang"] += hits
                    files[name] = escape_lang(translated).encode("ascii")

    # 字体（图集 + 字符表）
    for rel in ("font/default.png", "font/charset.txt"):
        p = os.path.join(HERE, rel)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                files[rel] = f.read()
        else:
            print("警告：缺少 " + rel + "，请先运行 python font/build_font_combined.py",
                  file=sys.stderr)

    # sj.class：优先重新编译，失败则用预编译的 font/sj.class
    try:
        from build_all import compile_font
        files["sj.class"] = compile_font(jar)
        print("FontRenderer 重新编译成功")
    except Exception as e:  # noqa: BLE001
        print("FontRenderer 编译失败，改用预编译 font/sj.class：" + str(e), file=sys.stderr)
        with open(os.path.join(HERE, "font", "sj.class"), "rb") as f:
            files["sj.class"] = f.read()

    install = (
        "我的世界 Beta 1.7.3 汉化补丁（手动安装）\r\n"
        "======================================\r\n\r\n"
        "1. 用压缩软件（7-Zip / WinRAR / Bandizip）打开：\r\n"
        "   .minecraft/versions/b1.7.3/b1.7.3.jar\r\n"
        "2. 删除里面的 META-INF 文件夹（否则会校验失败）。\r\n"
        "3. 把本压缩包里的所有文件/文件夹拖进 jar 覆盖。\r\n"
        "4. 关闭压缩软件，启动游戏。\r\n\r\n"
        "注意：\r\n"
        "- 用「打开压缩包」的方式拖入，不要解压后用别的工具重新打包 jar。\r\n"
        "- 建议先备份原 b1.7.3.jar。\r\n"
    )
    files["安装说明.txt"] = install.encode("utf-8-sig")

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            z.writestr(name, files[name])

    stats["files"] = len(files)
    return stats


def main(argv):
    ap = argparse.ArgumentParser(description="生成手动安装的 b1.7.3 汉化补丁 zip")
    ap.add_argument("--jar", required=True, help="原版 b1.7.3.jar 路径")
    ap.add_argument("--out", default=None, help="输出 zip 路径")
    args = ap.parse_args(argv)

    jar = os.path.abspath(args.jar)
    if not os.path.isfile(jar):
        print("找不到 jar：" + jar, file=sys.stderr)
        return 2

    out = args.out or os.path.join(HERE, "dist", "我的世界Beta1.7.3汉化补丁.zip")
    os.makedirs(os.path.dirname(out), exist_ok=True)

    stats = build_zip(jar, out)

    print()
    print("[完成] " + out)
    print("  字符串替换 class : %d 个 / %d 处" % (stats["patched"], stats["strings"]))
    print("  lang 翻译        : %d 行" % stats["lang"])
    print("  文件总数         : %d" % stats["files"])
    print()
    print("安装：删掉 b1.7.3.jar 里的 META-INF -> 把 zip 内容拖进去覆盖 -> 启动")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

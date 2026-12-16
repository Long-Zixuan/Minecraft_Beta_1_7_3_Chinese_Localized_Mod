#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Minecraft Beta 1.7.3 汉化 —— 一步到位打包（无需 MCP）
====================================================

一条命令完成：
  1. 用 javac 把 font/FontRenderer_obf.java 编译成游戏能直接用的 sj.class；
  2. 汉化字符串 / lang / 生成 16px 字体 + 字符表；
  3. 全部打包成一个 zip。

用法：
    python build_all.py --jar "C:\\...\\versions\\b1.7.3\\b1.7.3.jar"

产出：
    dist-all/B1.7.3-汉化补丁-1.3.0.zip
        = 字符串汉化 class + lang + font/default.png(16px) + font/charset.txt + sj.class

安装：打开 b1.7.3.jar → 删除 META-INF → 把 zip 内文件全拖进去覆盖 → 启动。
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

VERSION = "1.3.0"

GL11_SRC = """package org.lwjgl.opengl;
import java.nio.ByteBuffer;
public class GL11 {
    public static final int GL_TEXTURE_2D=3553, GL_RGBA=6408, GL_UNSIGNED_BYTE=5121,
        GL_NEAREST=9728, GL_TEXTURE_MIN_FILTER=10241, GL_TEXTURE_MAG_FILTER=10240;
    public static void glBindTexture(int a,int b){}
    public static void glTexParameteri(int a,int b,int c){}
    public static void glTexImage2D(int a,int b,int c,int d,int e,int f,int g,int h,ByteBuffer x){}
    public static int glGenTextures(){return 1;}
    public static void glColor4f(float a,float b,float c,float d){}
}
"""

BUF_SRC = """package org.lwjgl;
import java.nio.ByteBuffer;
public class BufferUtils {
    public static ByteBuffer createByteBuffer(int n){ return ByteBuffer.allocateDirect(n); }
}
"""


def find_javac():
    jh = os.environ.get("JAVA_HOME")
    if jh:
        p = os.path.join(jh, "bin", "javac.exe" if os.name == "nt" else "javac")
        if os.path.isfile(p):
            return p
    p = shutil.which("javac")
    if p:
        return p
    if os.name == "nt":
        for base in (r"C:\Program Files\Zulu", r"C:\Program Files\Java",
                     r"C:\Program Files\Eclipse Adoptium", r"C:\Program Files\AdoptOpenJDK"):
            if os.path.isdir(base):
                for d in sorted(os.listdir(base)):
                    p = os.path.join(base, d, "bin", "javac.exe")
                    if os.path.isfile(p):
                        return p
    return None


def compile_font(jar: str):
    """编译 font/FontRenderer_obf.java -> sj.class 字节；失败则回退 font/sj.class。"""
    javac = find_javac()
    if javac is None:
        print("[警告] 找不到 javac；改用预编译的 font/sj.class")
        if os.path.isfile("font/sj.class"):
            with open("font/sj.class", "rb") as f:
                return f.read()
        return None

    tmp = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(tmp, "org", "lwjgl", "opengl"))
        with open(os.path.join(tmp, "org", "lwjgl", "opengl", "GL11.java"), "w", encoding="utf-8") as f:
            f.write(GL11_SRC)
        with open(os.path.join(tmp, "org", "lwjgl", "BufferUtils.java"), "w", encoding="utf-8") as f:
            f.write(BUF_SRC)
        shutil.copy("font/FontRenderer_obf.java", os.path.join(tmp, "sj.java"))
        out = os.path.join(tmp, "out")
        os.makedirs(out)
        srcs = [os.path.join(tmp, "sj.java"),
                os.path.join(tmp, "org", "lwjgl", "opengl", "GL11.java"),
                os.path.join(tmp, "org", "lwjgl", "BufferUtils.java")]
        cls = os.path.join(out, "sj.class")
        r = None
        # JDK9+ 用 --release 8；Java 8 的 javac 不认这个参数，去掉再试一次
        for extra in (["--release", "8"], []):
            cmd = [javac, "-encoding", "UTF-8"] + extra + ["-cp", jar, "-d", out] + srcs
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode == 0 and os.path.isfile(cls):
                break
        if r is None or r.returncode != 0 or not os.path.isfile(cls):
            print("[警告] FontRenderer 编译失败，改用预编译 font/sj.class")
            if r.stderr:
                print(r.stderr[-1500:])
            if os.path.isfile("font/sj.class"):
                with open("font/sj.class", "rb") as f:
                    return f.read()
            return None
        with open(cls, "rb") as f:
            data = f.read()
        print(f"  [OK] FontRenderer 编译成功（{len(data)} 字节）")
        return data
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def build_patched_jar(src_jar, out_jar, mapping, font_png, charset_bytes, sj_bytes):
    """把补丁直接写进一个完整 jar（不经过压缩软件，避免 CEN 损坏）。"""
    import patch as patchmod
    REPLACE = {"sj.class", "font/default.png", "font/charset.txt"}
    with zipfile.ZipFile(src_jar) as zin, zipfile.ZipFile(out_jar, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            name = item.filename
            if name.startswith("META-INF/") or name in REPLACE:
                continue  # 删签名；被替换的条目跳过，最后统一写入
            data = zin.read(name)
            if name.endswith(".class"):
                try:
                    data, n, _ = patchmod.patch_class(data, mapping, skip=patchmod.skip_keys_for(name))
                except Exception:
                    pass
            elif name == "lang/en_US.lang":
                text = data.decode("utf-8", "replace")
                translated, _ = patchmod.translate_lang_values(text, mapping)
                # b1.7.3 用 Properties.load(InputStream) 按 ISO-8859-1 解码，
                # 中文必须写成 \uXXXX 转义，Properties 才能正确还原。
                data = "".join(
                    ch if ord(ch) < 128 else "\\u%04x" % ord(ch) for ch in translated
                ).encode("ascii", "replace")
            zout.writestr(item, data)
        # 覆盖 / 新增（ASCII 文件名，避免编码问题）
        zout.writestr("sj.class", sj_bytes)
        if font_png:
            zout.writestr("font/default.png", font_png)
        zout.writestr("font/charset.txt", charset_bytes)


def main(argv):
    ap = argparse.ArgumentParser(description="Beta 1.7.3 汉化一步到位打包（无需 MCP）")
    ap.add_argument("--jar", required=True, help="原版 b1.7.3.jar 路径")
    ap.add_argument("--out-dir", default="dist-all", help="输出目录")
    ap.add_argument("--no-font", action="store_true", help="不打包字体")
    ap.add_argument("--out-jar", help="直接输出改好的完整 jar（推荐，避免压缩软件损坏 jar）")
    args = ap.parse_args(argv)

    jar = os.path.abspath(args.jar)
    if not os.path.isfile(jar):
        print(f"错误：找不到 {jar}", file=sys.stderr)
        return 2

    import patch
    from translations import HARDCODED

    print(f"处理 {jar} ...")

    # 1) 编译 FontRenderer
    print("1) 编译 FontRenderer -> sj.class")
    sj_bytes = compile_font(jar)

    # 2) 字符串汉化 + lang + 字体
    print("2) 汉化字符串 / lang / 字体")
    font_png = None
    if not args.no_font and os.path.isfile("font/default.png"):
        with open("font/default.png", "rb") as f:
            font_png = f.read()
    if font_png is None and not args.no_font:
        print("  [警告] 未找到 font/default.png，先运行 python font/build_font.py")

    # 直接产出完整 jar（推荐：不经过压缩软件，避免 CEN 损坏）
    if args.out_jar:
        with open("font/charset.txt", "rb") as f:
            charset_bytes = f.read()
        out_jar = os.path.abspath(args.out_jar)
        build_patched_jar(jar, out_jar, HARDCODED, font_png, charset_bytes, sj_bytes)
        print(f"\n[完成] 完整汉化 jar：{out_jar}")
        print("直接用它替换 .minecraft/versions/b1.7.3/b1.7.3.jar（无需压缩软件，不会损坏）。")
        return 0

    files, stats = patch.collect_changed_files(jar, HARDCODED, font_png=font_png)

    # 3) 字符表 + 新 FontRenderer
    if os.path.isfile("font/charset.txt"):
        with open("font/charset.txt", "rb") as f:
            files["font/charset.txt"] = f.read()
    if sj_bytes:
        files["sj.class"] = sj_bytes
    else:
        print("  [警告] 没有 sj.class；请先准备 font/sj.class 或 javac")

    if not files:
        print("错误：没有产生任何替换文件。", file=sys.stderr)
        return 1

    # 4) 打包
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    out_zip = os.path.join(out_dir, f"B1.7.3-汉化补丁-{VERSION}.zip")
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            z.writestr(name, files[name])
        install = (
            "Minecraft Beta 1.7.3 汉化补丁 v%s\n"
            "================================\n\n"
            "安装：\n"
            "  1. 备份 b1.7.3.jar\n"
            "  2. 用 WinRAR/7-Zip 打开它，删除 META-INF 目录\n"
            "  3. 把本压缩包内所有文件拖进去，覆盖同名文件\n"
            "  4. 保存并启动\n\n"
            "本包已含新的 FontRenderer(sj.class)，中文 16px 清晰显示。\n"
        ) % VERSION
        z.writestr("install.txt", install.encode("utf-8-sig"))

    print(f"\n[完成]")
    print(f"  sj.class（新 FontRenderer）: {'已包含' if sj_bytes else '缺失'}")
    print(f"  字符串替换 class 数        : {stats['patched_classes']}（{stats['string_replacements']} 处）")
    print(f"  lang 翻译行数              : {stats['lang_lines']}")
    print(f"  文件总数                   : {len(files)} + 安装说明")
    print(f"  补丁包                     : {out_zip}")
    print("\n安装：打开 b1.7.3.jar → 删 META-INF → 拖入覆盖 → 启动。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

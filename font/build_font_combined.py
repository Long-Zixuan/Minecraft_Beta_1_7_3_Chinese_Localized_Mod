# -*- coding: utf-8 -*-
"""方案 A：英文/数字用原版 8x8 像素字形，中文用宋体 12px，合并成一张 12px 格子图集。

原版 font/default.png 是 128x128、16x16 个 8x8 二值字形，字符 c 的格子 = (c%16, c//16)。
本脚本把原版 ASCII 放到 12px 格子的左上角（保持原版基线与形状），
中文用宋体渲染成 12px 并阈值化，最后输出 font/default.png + font/charset.txt。
"""
import io
import json
import os
import sys
import zipfile

from PIL import Image, ImageDraw, ImageFont

GLYPH_SIZE = 10
COLUMNS = 32
VANILLA_JAR = r"C:\Users\Long_\AppData\Roaming\.minecraft\versions\b1.7.3\b1.7.3 - 副本.jar"
SIMSUN = r"D:\MC_MOD\B1_7_3Chinese\font\fusion10.ttf"

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def collect_chars():
    sys.path.insert(0, ROOT)
    from translations import HARDCODED
    chars = set()
    for code in range(0x20, 0x7F):
        chars.add(chr(code))
    for text in HARDCODED.values():
        for ch in text:
            if ch not in ("\n", "\r", "\t"):
                chars.add(ch)
    for ch in "年月日时分秒上午下午周星期第天号点":
        chars.add(ch)
    return sorted(chars, key=lambda c: (0 if ord(c) < 0x80 else 1, ord(c)))


def main():
    if not os.path.isfile(VANILLA_JAR):
        print("错误：找不到原版 jar（用于取 8x8 字体）：" + VANILLA_JAR, file=sys.stderr)
        return 2
    z = zipfile.ZipFile(VANILLA_JAR)
    van = Image.open(io.BytesIO(z.read("font/default.png"))).convert("RGBA")
    vpx = van.load()

    chars = collect_chars()
    rows = (len(chars) + COLUMNS - 1) // COLUMNS
    W, H = COLUMNS * GLYPH_SIZE, rows * GLYPH_SIZE
    atlas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(atlas)
    simsun = ImageFont.truetype(SIMSUN, GLYPH_SIZE)

    used_vanilla = 0
    used_simsun = 0
    for idx, ch in enumerate(chars):
        cx = (idx % COLUMNS) * GLYPH_SIZE
        cy = (idx // COLUMNS) * GLYPH_SIZE
        o = ord(ch)
        if 0x20 <= o < 0x7F:
            gx = (o % 16) * 8
            gy = (o // 16) * 8
            for yy in range(8):
                for xx in range(8):
                    if vpx[gx + xx, gy + yy][3] > 0:
                        atlas.putpixel((cx + xx, cy + yy), (255, 255, 255, 255))
            used_vanilla += 1
        else:
            bbox = simsun.getbbox(ch)
            cw = bbox[2] - bbox[0]
            chh = bbox[3] - bbox[1]
            dx = int(round(cx + (GLYPH_SIZE - cw) / 2.0 - bbox[0]))
            dy = int(round(cy + (GLYPH_SIZE - chh) / 2.0 - bbox[1]))
            draw.text((dx, dy), ch, font=simsun, fill=(255, 255, 255, 255))
            used_simsun += 1

    # 阈值化（原版本身就是二值，这里把宋体抗锯齿也变二值）
    px = atlas.load()
    for yy in range(H):
        for xx in range(W):
            if px[xx, yy][3] < 30:
                px[xx, yy] = (255, 255, 255, 0)

    atlas.save(os.path.join(HERE, "default.png"))
    with open(os.path.join(HERE, "charset.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(chars))
    with open(os.path.join(HERE, "layout.json"), "w", encoding="utf-8") as f:
        json.dump({"glyph_size": GLYPH_SIZE, "columns": COLUMNS, "count": len(chars),
                   "texture_width": W, "texture_height": H,
                   "ascii_source": "vanilla 8x8", "cjk_source": "simsun 12px"},
                  f, ensure_ascii=False, indent=2)
    print(f"合并完成：{len(chars)} 字形（原版 ASCII {used_vanilla} + 宋体 {used_simsun}），图集 {W} x {H}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

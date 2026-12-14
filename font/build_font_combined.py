# -*- coding: utf-8 -*-
"""统一字号字体图集：ASCII / 数字 / 中文 全部用同一套字体渲染。

像素字体必须「无抗锯齿」输出硬边像素：
游戏在 2x/3x GUI 缩放下会把图集放大，抗锯齿的灰边会被放成模糊大块。

**垂直方向按基线对齐**：所有字形用同一个 y 起点（行顶 = 格子顶），
不再按各自墨迹居中，这样英文/数字/中文共用同一条基线。

产出：
  font/default.png   32 列、每格 GLYPH_SIZE 的 RGBA 图集（白色 + alpha 0/255）
  font/charset.txt   按槽位顺序列出每个字符（一行一个，UTF-8）
  font/layout.json   参数备忘
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

GLYPH_SIZE = 12
COLUMNS = 32
# 二值化阈值（点阵字体渲染出来本就是 0/255，这里只是兜底）
ATLAS_THRESHOLD = 96

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONT_PATH = os.path.join(HERE, "FZG_CN.ttf")   # 字体随工程一起放，用相对路径


def collect_chars():
    """ASCII 可打印字符 + 所有译文里出现的字符 + 日期字符，稳定排序。"""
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
    if not os.path.isfile(FONT_PATH):
        print("错误：找不到字体 " + FONT_PATH, file=sys.stderr)
        return 2

    chars = collect_chars()
    rows = (len(chars) + COLUMNS - 1) // COLUMNS
    W, H = COLUMNS * GLYPH_SIZE, rows * GLYPH_SIZE

    atlas_l = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(atlas_l)
    font = ImageFont.truetype(FONT_PATH, GLYPH_SIZE)

    for idx, ch in enumerate(chars):
        cx = (idx % COLUMNS) * GLYPH_SIZE
        cy = (idx // COLUMNS) * GLYPH_SIZE
        bbox = font.getbbox(ch)
        cw = bbox[2] - bbox[0]
        # 水平居中
        dx = int(round(cx + (GLYPH_SIZE - cw) / 2.0 - bbox[0]))
        # 垂直：按基线对齐（所有字形共用同一个 y 起点，不按墨迹居中）
        dy = cy
        draw.text((dx, dy), ch, font=font, fill=255)

    # 二值化：硬边像素，GUI 放大后仍清晰
    atlas_l = atlas_l.point(lambda v: 255 if v >= ATLAS_THRESHOLD else 0)

    # 转 RGBA：白色字形，alpha 只有 0/255
    atlas = Image.new("RGBA", (W, H), (255, 255, 255, 0))
    atlas.putalpha(atlas_l)

    atlas.save(os.path.join(HERE, "default.png"))
    with open(os.path.join(HERE, "charset.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(chars))
    with open(os.path.join(HERE, "layout.json"), "w", encoding="utf-8") as f:
        json.dump({"glyph_size": GLYPH_SIZE, "columns": COLUMNS, "count": len(chars),
                   "texture_width": W, "texture_height": H, "mode": "binary",
                   "threshold": ATLAS_THRESHOLD, "baseline_aligned": True},
                  f, ensure_ascii=False, indent=2)

    print(f"{GLYPH_SIZE}px：{len(chars)} 字形，图集 {W} x {H}（二值，基线对齐）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

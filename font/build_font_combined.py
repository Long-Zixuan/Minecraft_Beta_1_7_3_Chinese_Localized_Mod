# -*- coding: utf-8 -*-
"""统一字号字体图集：ASCII / 数字 / 中文 全部用同一套字体、直接在 1-bit 图像上渲染。

关键点：像素字体必须用「无抗锯齿」方式渲染，否则会糊。
做法是建一张 mode "1" 的图集，draw.text 在其上直接写 1-bit 像素，
最后转成 RGBA（白色字形 + alpha 通道）。

产出：
  font/default.png   32 列、每格 GLYPH_SIZE 的二值像素图集
  font/charset.txt   按槽位顺序列出每个字符（一行一个，UTF-8）
  font/layout.json   参数备忘
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

GLYPH_SIZE = 12
COLUMNS = 32
FONT_PATH = r"C:\Users\Long_\Downloads\开源字体破晓像素+PoxiaoPixel+[12px]免费商用像素风字体下载\FZG_CN.ttf"

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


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

    # 关键：用 1-bit 画布，draw.text 不会抗锯齿
    atlas1 = Image.new("1", (W, H), 0)
    draw = ImageDraw.Draw(atlas1)
    font = ImageFont.truetype(FONT_PATH, GLYPH_SIZE)

    for idx, ch in enumerate(chars):
        cx = (idx % COLUMNS) * GLYPH_SIZE
        cy = (idx // COLUMNS) * GLYPH_SIZE
        bbox = font.getbbox(ch)
        cw = bbox[2] - bbox[0]
        chh = bbox[3] - bbox[1]
        dx = int(round(cx + (GLYPH_SIZE - cw) / 2.0 - bbox[0]))
        dy = int(round(cy + (GLYPH_SIZE - chh) / 2.0 - bbox[1]))
        draw.text((dx, dy), ch, font=font, fill=1)

    # 转 RGBA：字形白色、背景透明
    alpha = atlas1.convert("L")          # 0 -> 0, 1 -> 255
    atlas = Image.new("RGBA", (W, H), (255, 255, 255, 0))
    atlas.putalpha(alpha)

    atlas.save(os.path.join(HERE, "default.png"))
    with open(os.path.join(HERE, "charset.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(chars))
    with open(os.path.join(HERE, "layout.json"), "w", encoding="utf-8") as f:
        json.dump({"glyph_size": GLYPH_SIZE, "columns": COLUMNS, "count": len(chars),
                   "texture_width": W, "texture_height": H, "mode": "1-bit (no AA)"},
                  f, ensure_ascii=False, indent=2)

    print(f"{GLYPH_SIZE}px：{len(chars)} 字形，图集 {W} x {H}（32 列，1-bit 无抗锯齿）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

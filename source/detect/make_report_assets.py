# -*- coding: utf-8 -*-
"""
报告插图素材生成
================
把 detect.py 输出的 16 张标注图按 2×2 拼成 4 张组合图，每格上方标注
“帧号（目标数）”，供报告第 5 章使用。

运行：python make_report_assets.py
输出：结果/组合/组合_1.png ... 组合_4.png
"""
import os
import csv
from PIL import Image, ImageDraw, ImageFont

BASE = r".\courses\陈晓荣-图像处理与机器视觉\研究生test\test\提交\结果"
ANNO = os.path.join(BASE, "annotated")
OUT = os.path.join(BASE, "组合")
CSV = os.path.join(BASE, "detections.csv")
FONT = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "msyh.ttc")

ORDER = [1970, 2000, 2521, 5599, 5600, 5601, 5603, 5604,
         5605, 5606, 5607, 5608, 5610, 5611, 5612, 5613]


def main():
    os.makedirs(OUT, exist_ok=True)
    counts = {}
    with open(CSV, "r", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            counts[int(r["帧号"])] = int(r["目标数"])

    f = ImageFont.truetype(FONT, 26)
    for g in range(4):
        ids = ORDER[g * 4:(g + 1) * 4]
        tiles = []
        for fid in ids:
            im = Image.open(os.path.join(ANNO, "frame%d_annotated.png" % fid)).convert("RGB")
            n = counts.get(fid, 0)
            bar = 34
            canvas = Image.new("RGB", (im.width, im.height + bar), (255, 255, 255))
            canvas.paste(im, (0, bar))
            d = ImageDraw.Draw(canvas)
            d.text((6, 3), "frame%d  目标数 %d" % (fid, n), fill=(0, 0, 0), font=f)
            d.line([0, bar - 1, canvas.width, bar - 1], fill=(120, 120, 120), width=1)
            tiles.append(canvas)

        w, h = tiles[0].size
        pad = 10
        sheet = Image.new("RGB", (w * 2 + pad * 3, h * 2 + pad * 3), (255, 255, 255))
        for i, t in enumerate(tiles):
            r, c = divmod(i, 2)
            sheet.paste(t, (pad + c * (w + pad), pad + r * (h + pad)))
        p = os.path.join(OUT, "组合_%d.png" % (g + 1))
        sheet.save(p)
        print("已输出", p, sheet.size)


if __name__ == "__main__":
    main()

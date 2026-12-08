# -*- coding: utf-8 -*-
"""
对比实验：帧间差分法 / 背景差分法 / 光流法
==========================================
A. 帧间差分：两帧差 |I(t)-I(t-1)| 与三帧差 |I(t)-I(t-1)| ∩ |I(t+1)-I(t)|
B. 背景差分：16 帧逐像素中值背景 + 残差
C. 光流（可选）：cv2.calcOpticalFlowFarneback，未安装 OpenCV 时自动跳过

三者统一先做“逐帧亮度归一化”，以保证与主方法在同一预处理条件下对比；
若不做归一化，帧差的像素计数会因自动增益漂移而虚高（见报告表 3）。

运行：python compare.py
输出写至 结果/对比/
"""
import os
import glob
import csv

import numpy as np
from scipy import ndimage as ndi
from PIL import Image, ImageDraw, ImageFont

import detect as D

OUT = os.path.join(D.OUT_DIR, "对比")
SEQ = D.SEQ
FONT_PATH = D.FONT_PATH


def font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except Exception:
        return ImageFont.load_default()


def box_of(mask, min_area=300):
    """取掩膜最大连通域的外接框（差分法只用最大域，说明其局限）"""
    lab, n = ndi.label(mask, structure=np.ones((3, 3), bool))
    if n == 0:
        return None
    sizes = ndi.sum(mask, lab, np.arange(1, n + 1))
    k = int(np.argmax(sizes)) + 1
    if sizes[k - 1] < min_area:
        return None
    sl = ndi.find_objects((lab == k).astype(np.uint8))[0]
    return (sl[1].start, sl[0].start, sl[1].stop - sl[1].start, sl[0].stop - sl[0].start)


def clean(mask, k=5):
    """差分掩膜去噪：开运算 + 闭运算 + 面积阈值"""
    m = ndi.binary_opening(mask, np.ones((k, k)))
    m = ndi.binary_closing(m, np.ones((9, 9)))
    m = ndi.binary_fill_holes(m)
    lab, n = ndi.label(m, structure=np.ones((3, 3), bool))
    out = np.zeros_like(m)
    for k2, sl in enumerate(ndi.find_objects(lab), 1):
        if sl is not None and (lab[sl] == k2).sum() >= 300:
            out[sl][lab[sl] == k2] = True
    return out


def annotate(raw, boxes, color=(255, 0, 0)):
    img = Image.fromarray(np.clip(raw, 0, 255).astype(np.uint8)).convert("RGB")
    img = img.resize((raw.shape[1] * 2, raw.shape[0] * 2), Image.LANCZOS)
    dr = ImageDraw.Draw(img)
    f = font(13)
    for i, (x, y, w, h) in enumerate(boxes, 1):
        dr.rectangle([x * 2, y * 2, (x + w) * 2, (y + h) * 2], outline=color, width=2)
        dr.text((x * 2 + 2, max(0, y * 2 - 15)), "D%d" % i, fill=(255, 255, 0), font=f)
    return img


def save_grid(imgs, titles, path, cols=4):
    """把若干等尺寸图拼成网格并加小标题"""
    w, h = imgs[0].size
    rows = (len(imgs) + cols - 1) // cols
    canvas = Image.new("RGB", (w * cols, (h + 20) * rows), (255, 255, 255))
    dr = ImageDraw.Draw(canvas)
    f = font(15)
    for i, (im, t) in enumerate(zip(imgs, titles)):
        r, c = divmod(i, cols)
        canvas.paste(im, (c * w, r * (h + 20) + 20))
        dr.text((c * w + 4, r * (h + 20) + 2), t, fill=(0, 0, 0), font=f)
    canvas.save(path)


def main():
    os.makedirs(OUT, exist_ok=True)

    files = sorted(glob.glob(os.path.join(D.IMG_DIR, "*.jpg")))
    ids = [int(os.path.basename(f)[5:9]) for f in files]
    raw = [np.array(Image.open(f).convert("L"), float) for f in files]
    norm = [D.normalize_frame(a) for a in raw]
    idx = {fid: i for i, fid in enumerate(ids)}

    # ================= A. 帧间差分 =================
    print("=" * 70)
    print("A. 帧间差分法")
    rows_a = []
    imgs_two, imgs_three, t_two, t_three = [], [], [], []
    for k, fid in enumerate(SEQ):
        i = idx[fid]
        if k == 0:
            continue
        p = idx[SEQ[k - 1]]
        d2 = np.abs(norm[i] - norm[p])
        m2 = clean(d2 > 20, 5)
        b2 = box_of(m2)
        # 三帧差需要下一帧
        if k + 1 < len(SEQ):
            q = idx[SEQ[k + 1]]
            d13 = np.abs(norm[q] - norm[i])
            m3 = clean((d2 > 20) & (d13 > 20), 5)
            b3 = box_of(m3)
        else:
            m3 = None
            b3 = None
        rows_a.append((fid, int((d2 > 20).sum()), b2, b3))
        imgs_two.append(annotate(raw[i], [b2] if b2 else []))
        t_two.append("%d 二帧差" % fid)
        if m3 is not None:
            imgs_three.append(annotate(raw[i], [b3] if b3 else []))
            t_three.append("%d 三帧差" % fid)
        print("%d  差值>20 像素 %6d (%.2f%%)  二帧差框 %s  三帧差框 %s" %
              (fid, int((d2 > 20).sum()), 100 * (d2 > 20).mean(), b2, b3))

    save_grid(imgs_two, t_two, os.path.join(OUT, "A_二帧差分.jpg"), cols=4)
    save_grid(imgs_three, t_three, os.path.join(OUT, "A_三帧差分.jpg"), cols=4)

    # 差分掩膜与检测框的“填充率”：框内有前景的比例，量化说明框不完整
    fills = []
    for k, fid in enumerate(SEQ):
        i = idx[fid]
        if k == 0:
            continue
        p = idx[SEQ[k - 1]]
        d2 = np.abs(norm[i] - norm[p])
        m2 = clean(d2 > 20, 5)
        b2 = box_of(m2)
        if b2:
            x, y, w, h = b2
            # 框内原始前景（未填洞）占比
            raw_fg = (d2 > 20)[y:y + h, x:x + w]
            fills.append((fid, w, h, raw_fg.mean()))
    print("\n二帧差外接框内“真正变化像素”占比：均值 %.3f，最小 %.3f" %
          (np.mean([f[3] for f in fills]), np.min([f[3] for f in fills])))

    # ================= B. 背景差分 =================
    print("\n" + "=" * 70)
    print("B. 背景差分法（多帧中值背景）")
    stack = np.stack(norm)
    bg = np.median(stack, axis=0)
    Image.fromarray(bg.astype(np.uint8)).resize((640, 512), Image.LANCZOS).save(
        os.path.join(OUT, "B_中值背景.png"))

    imgs_bg, t_bg = [], []
    rows_b = []
    for fid in SEQ + [1970]:
        i = idx[fid]
        res = np.abs(norm[i] - bg)
        m = clean(res > 25, 5)
        b = box_of(m)
        rows_b.append((fid, int((res > 25).sum()), b))
        imgs_bg.append(annotate(raw[i], [b] if b else []))
        t_bg.append("%d 背景差分" % fid)
        print("%d  残差>25 像素 %6d  框 %s" % (fid, int((res > 25).sum()), b))
    save_grid(imgs_bg, t_bg, os.path.join(OUT, "B_背景差分.jpg"), cols=4)

    # ---- 三联图：中值背景 / 残差 / 检测框（题面要求三者都要画出来）----
    fid_demo = 5601
    i = idx[fid_demo]
    res = np.abs(norm[i] - bg)
    res_show = np.clip(res * 3.0, 0, 255)
    box = box_of(clean(res > 25, 5))
    panels = [
        (Image.fromarray(bg.astype(np.uint8)).convert("RGB"), "(a) 16 帧中值背景"),
        (Image.fromarray(res_show.astype(np.uint8)).convert("RGB"), "(b) frame5601 残差图(×3)"),
        (annotate(raw[i], [box] if box else [], color=(255, 0, 0)), "(c) 背景差分检测框"),
    ]
    pw, ph = 320, 256
    canvas = Image.new("RGB", (pw * 3 + 24, ph + 26), (255, 255, 255))
    drr = ImageDraw.Draw(canvas)
    f15 = font(15)
    for k, (im, t) in enumerate(panels):
        im2 = im.resize((pw, ph), Image.LANCZOS)
        canvas.paste(im2, (6 + k * (pw + 6), 24))
        drr.text((6 + k * (pw + 6), 3), t, fill=(0, 0, 0), font=f15)
    canvas = canvas.resize((canvas.width * 2, canvas.height * 2), Image.LANCZOS)
    canvas.save(os.path.join(OUT, "B_三联图.png"))
    print("\n已输出背景差分三联图，demo 框 =", box)

    # 中值背景自身被乘客污染的程度：中值背景在乘客通道的平均灰度 vs 左侧座椅区
    print("中值背景通道区(x120-230,y40-200)均值 %.1f，左侧座椅区(x10-60,y100-200)均值 %.1f"
          % (bg[40:200, 120:230].mean(), bg[100:200, 10:60].mean()))

    # ================= C. 光流 =================
    print("\n" + "=" * 70)
    print("C. 光流法（Farneback）")
    try:
        import cv2
        imgs_of, t_of = [], []
        stats = []
        for k, fid in enumerate(SEQ):
            if k == 0:
                continue
            i = idx[fid]
            p = idx[SEQ[k - 1]]
            a = np.clip(norm[p], 0, 255).astype(np.uint8)
            b = np.clip(norm[i], 0, 255).astype(np.uint8)
            flow = cv2.calcOpticalFlowFarneback(a, b, None, 0.5, 3, 15, 3, 5, 1.2, 0)
            mag, ang = cv2.cartToPolar(flow[..., 0], flow[..., 1])
            rgb = np.dstack([np.clip(mag * 12, 0, 255)] * 3).astype(np.uint8)
            hsv = np.zeros((a.shape[0], a.shape[1], 3), np.uint8)
            hsv[..., 0] = ang * 180 / np.pi / 2
            hsv[..., 1] = 255
            hsv[..., 2] = np.clip(mag * 40, 0, 255).astype(np.uint8)
            vis = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
            out = Image.fromarray(np.vstack([np.dstack([b] * 3), vis]))
            out = out.resize((out.width * 2, out.height * 2), Image.LANCZOS)
            imgs_of.append(out)
            t_of.append("%d 光流" % fid)
            stats.append(mag.mean())
        save_grid(imgs_of, t_of, os.path.join(OUT, "C_光流场.jpg"), cols=4)
        print("已输出光流场图，平均速度幅值 %.2f 像素/帧" % np.mean(stats))
    except ImportError:
        print("未安装 OpenCV，跳过光流对比（不影响主方法与 A/B 两种对比）")

    # 汇总 CSV
    with open(os.path.join(OUT, "对比_统计.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["帧号", "二帧差变化像素数", "二帧差框(x,y,w,h)", "三帧差框(x,y,w,h)"])
        for fid, cnt, b2, b3 in rows_a:
            w.writerow([fid, cnt, b2, b3])
    print("\n对比结果已输出至：", OUT)


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
结果统计与定量分析
==================
读取 detect.py 产出的 detections_raw.csv，汇总每帧目标数、外接框面积、质心位移，
导出 detections.csv，并绘制“帧号-框面积”“帧号-质心 y”两条曲线。

运行：python eval_stats.py
输出：结果/detections.csv
      结果/曲线_框面积.png
      结果/曲线_质心y.png
"""
import os
import csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

BASE = r".\courses\陈晓荣-图像处理与机器视觉\研究生test\test\提交\结果"
SRC = os.path.join(BASE, "detections_raw.csv")
OUT_CSV = os.path.join(BASE, "detections.csv")

# 连续序列顺序（缺 5602、5609）
SEQ = [5599, 5600, 5601, 5603, 5604, 5605, 5606, 5607, 5608, 5610, 5611, 5612, 5613]
ISOLATED = [1970, 2000, 2521]

# 中文字体：Microsoft YaHei，并修正负号显示
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False


def read_rows(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def main():
    rows = read_rows(SRC)
    by_frame = {}
    for r in rows:
        fid = int(r["帧号"])
        by_frame.setdefault(fid, []).append(r)

    frame_ids = sorted(by_frame.keys())
    print("帧数 %d，检测目标总数 %d" % (len(frame_ids), len(rows)))

    # ---- 每帧主目标（面积最大者）的统计 ----
    recs = []
    prev_cx = prev_cy = prev_fid = None
    for fid in frame_ids:
        ds = sorted(by_frame[fid], key=lambda d: -int(d["面积"]))
        main = ds[0]
        cx, cy, area = int(main["质心x"]), int(main["质心y"]), int(main["面积"])
        dx = dy = dist = np.nan
        # 只在连续序列内部计算帧间位移；孤立帧 1970/2000/2521 之间相隔数百帧，
        # 其“位移”没有物理意义，必须置空。
        if prev_cx is not None and fid in SEQ and prev_fid in SEQ:
            dx, dy = cx - prev_cx, cy - prev_cy
            dist = float(np.hypot(dx, dy))
        prev_cx, prev_cy, prev_fid = cx, cy, fid
        recs.append(dict(fid=fid, n=len(ds), area=area, cx=cx, cy=cy,
                         dx=dx, dy=dy, dist=dist,
                         w=int(main["宽"]), h=int(main["高"]),
                         interp=int(main["是否插值"])))

    # ---- 导出 detections.csv ----
    with open(OUT_CSV, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["帧号", "目标数", "主目标面积", "主目标宽", "主目标高",
                    "主目标质心x", "主目标质心y", "相邻帧位移dx", "相邻帧位移dy",
                    "质心位移距离", "是否插值"])
        for r in recs:
            def fmt(v, nd=1):
                return "" if (isinstance(v, float) and np.isnan(v)) else (
                    round(v, nd) if isinstance(v, float) else v)
            w.writerow([r["fid"], r["n"], r["area"], r["w"], r["h"], r["cx"], r["cy"],
                        fmt(r["dx"]), fmt(r["dy"]), fmt(r["dist"]), r["interp"]])
    print("已导出：", OUT_CSV)

    # ---- 曲线 1：帧号-框面积 ----
    seq_recs = [r for r in recs if r["fid"] in SEQ]
    xs = [SEQ.index(r["fid"]) + 1 for r in seq_recs]
    labels = [str(r["fid"]) for r in seq_recs]

    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=300)
    ax.plot(xs, [r["area"] for r in seq_recs], "o-", color="#c0392b",
            lw=1.8, ms=5, mfc="white", mew=1.4, label="主目标外接框面积")
    # 线性趋势线
    z = np.polyfit(xs, [r["area"] for r in seq_recs], 1)
    ax.plot(xs, np.polyval(z, xs), "--", color="#2c3e50", lw=1.2,
            label="线性趋势 (斜率 %.0f 像素²/帧)" % z[0])
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, fontsize=8, rotation=0)
    ax.set_xlabel("连续序列帧序（按帧号排列，缺 5602/5609）")
    ax.set_ylabel("外接框面积 / 像素²")
    ax.grid(alpha=0.3, ls=":")
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    p1 = os.path.join(BASE, "曲线_框面积.png")
    fig.savefig(p1, dpi=300)
    plt.close(fig)
    print("已输出：", p1)

    # ---- 曲线 2：帧号-质心 y ----
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=300)
    ax.plot(xs, [r["cy"] for r in seq_recs], "s-", color="#2980b9",
            lw=1.8, ms=5, mfc="white", mew=1.4, label="主目标质心纵坐标 y")
    z2 = np.polyfit(xs, [r["cy"] for r in seq_recs], 1)
    ax.plot(xs, np.polyval(z2, xs), "--", color="#2c3e50", lw=1.2,
            label="线性趋势 (斜率 %.2f 像素/帧)" % z2[0])
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_xlabel("连续序列帧序（按帧号排列，缺 5602/5609）")
    ax.set_ylabel("质心纵坐标 y / 像素")
    ax.grid(alpha=0.3, ls=":")
    ax.invert_yaxis()          # 图像坐标系 y 向下增大，反转更符合“向下走”的直观
    ax.legend(fontsize=8, loc="lower left")
    fig.tight_layout()
    p2 = os.path.join(BASE, "曲线_质心y.png")
    fig.savefig(p2, dpi=300)
    plt.close(fig)
    print("已输出：", p2)

    # ---- 控制台汇总 ----
    print("\n%-6s %-4s %-8s %-10s %-8s" % ("帧号", "目标数", "面积", "质心(x,y)", "位移"))
    for r in recs:
        print("%-6d %-4d %-8d (%3d,%3d) %s" %
              (r["fid"], r["n"], r["area"], r["cx"], r["cy"],
               "-" if np.isnan(r["dist"]) else "%.1f" % r["dist"]))

    va = [r for r in recs if not np.isnan(r["dist"])]
    d = np.array([r["dist"] for r in va])
    print("\n连续序列相邻帧质心位移：均值 %.1f 像素，中位数 %.1f，最大 %.1f" %
          (d.mean(), np.median(d), d.max()))
    print("首末帧（5599→5613）质心总位移 %.1f 像素，y 方向 %.1f" %
          (np.hypot(recs[-1]["cx"] - seq_recs[0]["cx"], recs[-1]["cy"] - seq_recs[0]["cy"]),
           recs[-1]["cy"] - seq_recs[0]["cy"]))
    print("面积趋势斜率 %.0f 像素²/帧；质心 y 趋势斜率 %.2f 像素/帧" % (z[0], z2[0]))
    empty = [r["fid"] for r in recs if r["n"] == 0]
    print("检出帧数 %d / %d，空帧：%s" % (len(recs) - len(empty), len(recs),
                                        empty if empty else "无"))


if __name__ == "__main__":
    main()

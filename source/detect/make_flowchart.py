# -*- coding: utf-8 -*-
"""
程序流程图绘制
==============
用 matplotlib 的 FancyBboxPatch + annotate 绘制纵向流程图，300dpi 输出 PNG。
运行：python make_flowchart.py
输出：结果/流程图.png
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon
from matplotlib.lines import Line2D

OUT = r".\courses\陈晓荣-图像处理与机器视觉\研究生test\test\提交\结果\流程图.png"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

W, H = 7.9, 10.75                 # 画布尺寸（英寸）
fig = plt.figure(figsize=(W, H), dpi=300)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W)
ax.set_ylim(0, H)
ax.axis("off")

CX = W / 2.0                     # 主轴线
BW, BH = 4.75, 0.58              # 普通矩形框尺寸
DW, DH = 3.75, 0.84              # 菱形尺寸

EDGE = "#1f3a5f"
FILL_STEP = "#eaf1f8"
FILL_TERM = "#d7e6d4"
FILL_DEC = "#fdf1d6"
FILL_IO = "#f3e3ea"


def step(y, text, h=BH, w=BW, fill=FILL_STEP, fs=10.6, bold=False):
    """矩形处理框（圆角）"""
    p = FancyBboxPatch((CX - w / 2, y - h / 2), w, h,
                       boxstyle="round,pad=0.02,rounding_size=0.09",
                       linewidth=1.1, edgecolor=EDGE, facecolor=fill, zorder=3)
    ax.add_patch(p)
    ax.text(CX, y, text, ha="center", va="center", fontsize=fs, zorder=4,
            fontweight="bold" if bold else "normal", linespacing=1.5)
    return y - h / 2


def term(y, text, w=2.30, h=0.50, fs=11.0):
    """起止框（胶囊形）"""
    p = FancyBboxPatch((CX - w / 2, y - h / 2), w, h,
                       boxstyle="round,pad=0.02,rounding_size=%.2f" % (h / 2),
                       linewidth=1.2, edgecolor=EDGE, facecolor=FILL_TERM, zorder=3)
    ax.add_patch(p)
    ax.text(CX, y, text, ha="center", va="center", fontsize=fs,
            fontweight="bold", zorder=4)
    return y - h / 2


def decision(y, text, w=DW, h=DH, fs=9.8):
    """判定框（菱形）"""
    pts = [(CX, y + h / 2), (CX + w / 2, y), (CX, y - h / 2), (CX - w / 2, y)]
    p = Polygon(pts, closed=True, linewidth=1.1, edgecolor=EDGE,
                facecolor=FILL_DEC, zorder=3)
    ax.add_patch(p)
    ax.text(CX, y, text, ha="center", va="center", fontsize=fs, zorder=4,
            linespacing=1.4)
    return y - h / 2


def arrow(y1, y2, x=CX, label=None, lx=0.0, ly=0.0, fs=8.4):
    """竖直箭头"""
    ax.annotate("", xy=(x, y2), xytext=(x, y1),
                arrowprops=dict(arrowstyle="-|>", color=EDGE, lw=1.15,
                                shrinkA=0, shrinkB=0,
                                mutation_scale=11), zorder=2)
    if label:
        ax.text(x + lx, (y1 + y2) / 2 + ly, label, fontsize=fs, color="#8a3b12",
                ha="left", va="center", zorder=5)


def side_loop(y_from, y_to, x_off=2.55, label="是"):
    """右侧回环箭头（用于“是”分支回到上游步骤）"""
    xr = CX + x_off
    ax.plot([CX + DW / 2 - 0.05, xr], [y_from, y_from], color=EDGE, lw=1.15, zorder=2)
    ax.plot([xr, xr], [y_from, y_to], color=EDGE, lw=1.15, zorder=2)
    ax.annotate("", xy=(CX + BW / 2 + 0.02, y_to), xytext=(xr, y_to),
                arrowprops=dict(arrowstyle="-|>", color=EDGE, lw=1.15,
                                mutation_scale=11), zorder=2)
    ax.text(xr + 0.06, (y_from + y_to) / 2, label, fontsize=8.4, color="#8a3b12",
            rotation=90, ha="left", va="center")


def side_out(y, text, length=1.55):
    """右侧横向输出箭头"""
    x0 = CX + DW / 2 - 0.05
    ax.annotate("", xy=(x0 + length, y), xytext=(x0, y),
                arrowprops=dict(arrowstyle="-|>", color=EDGE, lw=1.15,
                                mutation_scale=11), zorder=2)
    ax.text(x0 + 0.10, y + 0.17, text, fontsize=8.4, color="#8a3b12",
            ha="left", va="center")


ys = [10.30, 9.58, 8.90, 8.18, 7.36, 6.54, 5.77, 5.00, 4.12,
      3.35, 2.53, 1.76, 0.99, 0.33]

# 节点
term(ys[0], "开  始")
step(ys[1], "读取图像序列 *.jpg\n（灰度 320×256，共 16 帧）", h=0.66, fill=FILL_IO)
step(ys[2], "预处理：3×3 中值滤波去椒盐噪声")
step(ys[3], "逐帧亮度归一化 + 分块直方图均衡\n（消除自动增益漂移、提升低对比度帧）", h=0.72)
step(ys[4], "Otsu 自适应阈值 T\n双极性分割：亮目标 ∪ 暗目标", h=0.72)
step(ys[5], "时域方差运动显著图 → 静态高亮结构抑制\n（车窗 / 扶手 / 读卡器）", h=0.72)
step(ys[6], "形态学：开运算(5×5) → 闭运算(9×9) → 填洞")
step(ys[7], "连通域标记：面积 / 长宽比 / 贴边条形 / 运动支持度筛选", h=0.66)
decision(ys[8], "存在粘连目标？\n（面积 > 4000）")
step(ys[9], "多目标输出（≤3 个，按面积降序）")
decision(ys[10], "属于连续序列？\n（5599—5613）")
step(ys[11], "相邻帧跟踪匹配（中心距 + 面积比）\n漏检帧线性插值补框", h=0.72)
step(ys[12], "原图 2× 放大（LANCZOS）→ 红色矩形框 + 黄色编号")
term(ys[13], "输出标注图 / CSV → 结束", w=3.30, h=0.52, fs=9.0)

# 主干箭头
for a, b in [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7)]:
    arrow(ys[a] - (0.25 if a in (0,) else 0.33), ys[b] + 0.33)

arrow(ys[7] - 0.33, ys[8] + DH / 2)                       # 7 → 判定1
arrow(ys[8] - DH / 2, ys[9] + 0.33, label="否", lx=0.22, ly=0.06)
arrow(ys[9] - 0.33, ys[10] + DH / 2)                      # 9 → 判定2
arrow(ys[10] - DH / 2, ys[11] + 0.36, label="是", lx=0.22, ly=0.06)
arrow(ys[11] - 0.36, ys[12] + 0.33)
arrow(ys[12] - 0.33, ys[13] + 0.26)

# 判定1 的“是”分支：开重建分裂后回到连通域筛选
side_loop(ys[8], ys[7], x_off=2.70, label="是：开重建 / Voronoi 分裂")

# 判定2 的“否”：孤立帧跳过跟踪
side_out(ys[10], "否：孤立帧\n直接输出")

# 说明框
ax.add_patch(FancyBboxPatch((0.55, 0.01), W - 1.10, 0.12,
                            boxstyle="round,pad=0.02,rounding_size=0.05",
                            linewidth=0, facecolor="white", zorder=1))

fig.savefig(OUT, dpi=300, facecolor="white")
print("已输出：", OUT)

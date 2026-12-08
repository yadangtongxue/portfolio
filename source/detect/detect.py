# -*- coding: utf-8 -*-
"""
运动目标检测主程序
==================
方向：图像处理与机器视觉
题目：运动目标检测算法设计

算法主线
--------
灰度化 -> 3x3 中值滤波 -> 逐帧亮度归一化 -> 分块直方图均衡(局部对比度)
      -> Otsu 自适应双极性阈值(亮目标/暗目标取并集)
      -> 静态结构抑制(时域方差 + 持续极亮/极暗先验)
      -> 形态学开/闭/填洞 -> 连通域筛选(面积/长宽比/条形剔除/运动支持度)
      -> 多目标输出(最多 3 个) -> 相邻帧跟踪与漏检插值补框 -> 标注出图

依赖：numpy + scipy + Pillow（无 OpenCV 亦可运行）
运行：python detect.py
输出：结果/annotated/*.png  结果/masks/*.png  结果/中间过程_5613.png  结果/detections_raw.csv
"""
import os
import csv
import glob
import sys

import numpy as np
from scipy import ndimage as ndi
from PIL import Image, ImageDraw, ImageFont

# ======================================================================
# 一、参数区（所有可调参数集中在此，便于复现与消融实验）
# ======================================================================
IMG_DIR = r".\courses\陈晓荣-图像处理与机器视觉\研究生test\test\图片"
OUT_DIR = r".\courses\陈晓荣-图像处理与机器视觉\研究生test\test\提交\结果"

MED_SIZE = 3          # 中值滤波窗口：3x3 足以压制椒盐噪声而不糊掉 320x256 的细节
NORM_MEAN = 130.0     # 归一化目标均值：取中灰度，使双极性阈值两侧都有余量
NORM_STD = 55.0       # 归一化目标标准差：实测各帧 std 在 50~80，取 55 为折中

CLAHE_TILES = 8       # 分块均衡的块数：8x8 -> 40x32 像素/块，与人体尺度匹配
CLAHE_CLIP = 2.0      # 对比度限幅系数：抑制暗区噪声被过度放大

TH_BIAS = 25          # 双极性阈值相对 Otsu 的偏移量
BRIGHT_FLOOR = 185    # 亮目标阈值下限（过曝衣物）
DARK_CEIL = 70        # 暗目标阈值上限（头发、深色衣物）

VAR_TH = 55.0         # 时域方差阈值(0-255)，低于此值判为静态像素
PERSIST_HI = 200      # “持续极亮”判据的灰度门限
PERSIST_LO = 60       # “持续极暗”判据的灰度门限
PERSIST_RATIO = 0.70  # 在 70% 以上帧中满足极亮/极暗即判为固定结构

OPEN1 = 5             # 开运算核：去掉 5x5 以下的孤立噪点
CLOSE1 = 9            # 闭运算核：把头部与躯干连成整体，又小于两名乘客的间距
                      # （实测 17x17 会把 5613 帧远近两名乘客粘成一个连通域，故降为 9）
CLOSE2 = 17           # 备用闭运算核（合并阶段使用，见 try_merge）
MIN_AREA = 1000       # 最小目标面积：320x256 下相当于 32x32，接近一个人头尺度，
                      # 小于此值多为座椅阴影、反光斑（实测 400 会带出十余个碎片）
ASPECT_MIN = 0.8      # 外接框 高/宽 下限
ASPECT_MAX = 6.0      # 外接框 高/宽 上限
BAR_ASPECT = 8.0      # 细长条长宽比阈值
BAR_WIDTH = 15        # 细长条宽度阈值（扶手/车窗边框）
MOTION_RATIO = 0.45   # 连通域内落在运动约束图中的像素比例下限
MAX_TARGETS = 3       # 单帧最多输出目标数

TRACK_MAX_DIST = 45.0  # 相邻帧轨迹关联的最大质心距离(像素)
TRACK_AREA_LO = 0.25   # 面积比下限
TRACK_AREA_HI = 4.0    # 面积比上限

SCALE = 2             # 标注图放大倍数
FONT_PATH = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "msyh.ttc")

# 连续序列（按帧号顺序），其余为孤立帧
SEQ = [5599, 5600, 5601, 5603, 5604, 5605, 5606, 5607, 5608, 5610, 5611, 5612, 5613]
ISOLATED = [1970, 2000, 2521]


# ======================================================================
# 二、基础工具函数
# ======================================================================
def otsu_threshold(gray_u8):
    """大津法阈值：最大化类间方差 sigma_b^2 = w0*w1*(mu0-mu1)^2

    输入 uint8 图像，返回 0-255 的整数阈值。
    """
    hist = np.bincount(gray_u8.ravel(), minlength=256).astype(np.float64)
    total = hist.sum()
    prob = hist / total
    omega = np.cumsum(prob)                  # w0：前景累计概率
    mu = np.cumsum(prob * np.arange(256))    # 累计一阶矩
    mu_t = mu[-1]
    denom = omega * (1.0 - omega)
    denom[denom <= 0] = 1e-12                # 避免除零
    sigma_b = (mu_t * omega - mu) ** 2 / denom
    return int(np.argmax(sigma_b))


def normalize_frame(img):
    """逐帧亮度归一化： (I - mean) / std * NORM_STD + NORM_MEAN

    必要性：相机自动增益使各帧均值在 75.4~142.0 之间漂移（见表 1），
    直接相减或固定阈值会因整体偏移而失效。归一化把每帧拉回同一统计尺度，
    使后续 Otsu 与双极性阈值具有跨帧可比性。
    """
    m, s = float(img.mean()), float(img.std())
    if s < 1e-6:
        s = 1.0
    return np.clip((img - m) / s * NORM_STD + NORM_MEAN, 0, 255)


def tile_equalize(img, tiles=CLAHE_TILES, clip=CLAHE_CLIP):
    """分块直方图均衡（CLAHE 简化实现，双线性插值消除块效应）

    作用：1970/2000/2521 三帧整体偏暗，人物躯干与深色座椅灰度接近（实测
    头部 20、座椅 29），全局阈值无法区分；分块均衡把局部动态范围拉开后，
    头部在 1970 帧由灰度 20 降到 15，而邻域背景抬到 83，才具备可分性。
    """
    H, W = img.shape
    th, tw = H // tiles, W // tiles
    lut = np.zeros((tiles, tiles, 256), np.float32)
    q = np.clip(img, 0, 255).astype(np.uint8)
    for i in range(tiles):
        for j in range(tiles):
            blk = q[i * th:(i + 1) * th, j * tw:(j + 1) * tw]
            hist = np.bincount(blk.ravel(), minlength=256).astype(np.float64)
            lim = max(1.0, clip * blk.size / 256.0)   # 限幅，防止噪声被放大
            hist = np.minimum(hist, lim)
            lut[i, j] = np.cumsum(hist) / hist.sum() * 255.0

    ys = (np.arange(H) + 0.5) / th - 0.5
    xs = (np.arange(W) + 0.5) / tw - 0.5
    y0 = np.clip(np.floor(ys).astype(int), 0, tiles - 1)
    x0 = np.clip(np.floor(xs).astype(int), 0, tiles - 1)
    y1 = np.clip(y0 + 1, 0, tiles - 1)
    x1 = np.clip(x0 + 1, 0, tiles - 1)
    wy = np.clip(ys - y0, 0, 1)[:, None]
    wx = np.clip(xs - x0, 0, 1)[None, :]

    out = np.zeros_like(img, np.float32)
    out += (1 - wy) * (1 - wx) * lut[y0[:, None], x0[None, :], q]
    out += (1 - wy) * wx * lut[y0[:, None], x1[None, :], q]
    out += wy * (1 - wx) * lut[y1[:, None], x0[None, :], q]
    out += wy * wx * lut[y1[:, None], x1[None, :], q]
    return out


def build_static_prior(norm_stack):
    """由整段序列构建静态结构先验

    返回 (motion_map, static_mask)
      motion_map  : 时域方差归一化到 0-255 的运动显著图
      static_mask : 静态结构掩膜 = 低方差 ∪ 长期极亮 ∪ 长期极暗

    注意：本函数只在“全局归一化”序列上计算，不使用分块均衡后的图，
    因为分块均衡会放大暗区纹理，使静态区方差虚高，削弱抑制效果。
    """
    var = norm_stack.var(axis=0)
    vmin, vmax = float(var.min()), float(var.max())
    vn = (var - vmin) / max(vmax - vmin, 1e-6) * 255.0

    # 只保留“低时域方差”一条判据。
    # 曾尝试再加“持续极亮/极暗频率”与“分位数秩”两条先验，但实测会误伤：
    # 乘客在 5599~5607 缓慢行走，其过曝躯干长期落在同一小片像素上，
    # 极亮频率可达 0.81，被误判为静态结构后整块躯干被剔除（5603 帧只剩头部）。
    # 右侧车窗/扶手改由 filter_components 中的贴边几何规则处理。
    static = vn < VAR_TH
    return vn, static


def disk(radius):
    """生成圆形结构元素（比方形核更贴合人体轮廓，避免角部粘连）"""
    r = int(radius)
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return (x * x + y * y) <= r * r


# ======================================================================
# 三、单帧分割
# ======================================================================
def segment_frame(enh, norm, T, static, motion):
    """对单帧做双极性分割 + 静态抑制 + 形态学，返回 (fg_mask, bright, dark, strong)

    参数
      enh    : 分块均衡后的图（用于阈值分割）
      norm   : 全局归一化图（用于方差一致性检查）
      T      : 该帧 Otsu 阈值
      static : 静态结构掩膜
      motion : 运动显著图
    """
    # ---- 3.1 双极性阈值：亮目标（过曝衣物）与暗目标（头发/深色衣物）----
    t_hi = max(T + TH_BIAS, BRIGHT_FLOOR)
    t_lo = min(T - TH_BIAS, DARK_CEIL)
    bright = enh > t_hi
    dark = enh < t_lo
    strong = bright | dark

    # ---- 3.2 静态结构抑制：像素级剔除低方差/长期极值区 ----
    fg = strong & ~static

    # ---- 3.3 形态学：开(去噪) -> 闭(连通头与躯干) -> 填洞 ----
    fg = ndi.binary_opening(fg, disk(OPEN1 // 2))
    fg = ndi.binary_closing(fg, disk(CLOSE1 // 2))
    fg = ndi.binary_fill_holes(fg)

    # ---- 3.4 闭运算会把隔着静态结构的两块重新桥接（如人物与车窗），
    #          因此再剔除一次静态像素，把桥断开 ----
    fg = fg & ~static
    fg = ndi.binary_opening(fg, disk(3))
    fg = ndi.binary_fill_holes(fg)
    return fg, bright, dark, strong


def cut_row_gaps(fg, min_gap=5, ratio=0.08):
    """按行投影谷点切断粘连

    闭运算会把目标与画面下方的高亮残留（座椅反光、扶手底座）通过一条窄缝连成
    一个连通域，导致外接框下半截全空（实测 5606 帧框高 235 而人物只占 140 行）。
    对每个连通域逐行统计前景像素数，若中间存在连续 min_gap 行以上、且像素数低于
    峰值 ratio 的“谷”，就在该处切开。
    """
    lab, n = ndi.label(fg, structure=np.ones((3, 3), bool))
    out = fg.copy()
    for k, sl in enumerate(ndi.find_objects(lab), 1):
        if sl is None:
            continue
        m = (lab[sl] == k)
        rows = m.sum(axis=1)
        if rows.max() < 5:
            continue
        thr = max(2.0, ratio * rows.max())
        low = rows <= thr
        i = 0
        while i < len(low):
            if not low[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(low) and low[j + 1]:
                j += 1
            if (j - i + 1) >= min_gap and i > 0 and j < len(low) - 1:
                out[sl[0].start + i:sl[0].start + j + 1, sl[1]] = False
            i = j + 1
    return out


def tighten_box(m, band_ratio=0.25, min_fill=0.10):
    """外接框收缩：纵向取“主带”，横向剔除空隙

    纵向：以行前景像素数的峰值为基准，只保留包含峰值、且行计数不低于峰值
    band_ratio 的连续区间。这样即使闭运算把目标与下方残留连成一块，只要残留
    段的行密度明显偏低（实测 5606 帧下半段行密度仅为峰值的 1/6），也会被裁掉。
    横向：逐列剔除前景占比低于 min_fill 的边缘空隙。

    注意 band_ratio 不宜更低（如 0.1），否则连成一片的两名乘客会被腰斩。
    """
    ys = np.where(m.any(axis=1))[0]
    xs = np.where(m.any(axis=0))[0]
    if len(ys) == 0 or len(xs) == 0:
        return None
    rows = m.sum(axis=1).astype(np.float64)
    peak = int(np.argmax(rows))
    thr = max(2.0, band_ratio * rows[peak])
    y0 = peak
    while y0 > 0 and rows[y0 - 1] >= thr:
        y0 -= 1
    y1 = peak
    while y1 < len(rows) - 1 and rows[y1 + 1] >= thr:
        y1 += 1

    x0, x1 = xs[0], xs[-1]
    height = y1 - y0 + 1
    while x0 < x1 and m[y0:y1 + 1, x0].sum() < min_fill * height:
        x0 += 1
    while x1 > x0 and m[y0:y1 + 1, x1].sum() < min_fill * height:
        x1 -= 1
    return y0, y1, x0, x1


def filter_components(fg, motion, min_area=MIN_AREA, use_motion=True):
    """连通域筛选，返回按面积降序排列的目标列表

    每个元素为 dict: x, y, w, h, area, cx, cy, motion_ratio
    筛选条件：
      1) 面积 > min_area（滤掉噪点与碎片）
      2) 0.8 < 高/宽 < 6（人体外接框的合理形状范围）
      3) 剔除贴右侧的细长高亮条（扶手、车窗边框）：长宽比>8 且宽<15
      4) 运动支持度 >= MOTION_RATIO（该连通域内落在运动显著区的比例）
    """
    lab, n = ndi.label(fg, structure=np.ones((3, 3), bool))
    objs = ndi.find_objects(lab)
    cands = []
    for k, sl in enumerate(objs, 1):
        if sl is None:
            continue
        m = lab[sl] == k
        area = int(m.sum())
        if area < min_area:
            continue
        tb = tighten_box(m)
        if tb is None:
            continue
        ty0, ty1, tx0, tx1 = tb
        y0, y1 = sl[0].start + ty0, sl[0].start + ty1 + 1
        x0, x1 = sl[1].start + tx0, sl[1].start + tx1 + 1
        h, w = y1 - y0, x1 - x0
        ar = h / max(w, 1)
        if not (ASPECT_MIN < ar < ASPECT_MAX):
            continue
        if ar > BAR_ASPECT and w < BAR_WIDTH:      # 条件 3
            continue
        # 条件 3b：贴右边缘的竖向高亮结构（x>275 为车窗与白色扶手所在竖带）。
        # 该区域在 1970/2000 帧因增益突变被整体过曝，时域方差反而升高，
        # 仅靠方差无法剔除，故补一条几何规则。
        if (x0 + w) >= fg.shape[1] - 8 and ar >= 1.5:
            continue
        cy, cx = ndi.center_of_mass(m)
        # 运动支持度：连通域内像素的时域方差均值，归一到 0~1
        mr = float(motion[sl][m].mean()) / 255.0
        if use_motion and mr < MOTION_RATIO:
            continue
        cands.append(dict(x=int(x0), y=int(y0), w=int(w), h=int(h), area=area,
                          cx=int(cx + x0), cy=int(cy + y0), motion_ratio=round(mr, 3)))
    cands.sort(key=lambda d: d["area"], reverse=True)
    return cands


# ======================================================================
# 四、多帧序列处理
# ======================================================================
def load_stack(files):
    """读取为 float64 栈"""
    return [np.array(Image.open(f).convert("L"), dtype=np.float64) for f in files]


def detect_all(files, frame_ids):
    """整段检测，返回 {帧号: dict(mask=..., dets=[...], ...)}"""
    raw = load_stack(files)

    # 全局归一化栈（用于结构先验）
    norm_stack = np.stack([normalize_frame(a) for a in raw])
    motion, static = build_static_prior(norm_stack)

    results = {}
    for i, fid in enumerate(frame_ids):
        norm = norm_stack[i]
        enh = tile_equalize(ndi.median_filter(norm, MED_SIZE))
        T = otsu_threshold(np.clip(enh, 0, 255).astype(np.uint8))

        fg, bright, dark, strong = segment_frame(enh, norm, T, static, motion)
        # fg = cut_row_gaps(fg)  # 已由 tighten_box 的纵向主带替代
        dets = filter_components(fg, motion)

        # 粘连分裂：只对面积最大的一块尝试，成功则替换
        if dets:
            parts = split_component(fg, dets[0])
            if parts:
                dets = parts + dets[1:]

        # 兜底：若主流程无输出，放宽到“无运动支持度约束 + 面积减半”
        fallback = False
        if not dets:
            dets = filter_components(fg, motion, min_area=MIN_AREA // 2, use_motion=False)
            fallback = True

        results[fid] = dict(dets=dets[:MAX_TARGETS], mask=fg, bright=bright,
                            dark=dark, T=T, norm=norm, enh=enh,
                            motion=motion, static=static, fallback=fallback)
    return results


def split_component(fg, d, min_part=1200, rmax=4, min_sep=45):
    """粘连目标分离（开重建 / Voronoi 近似分水岭）

    当两名乘客在画面中前后相邻时，其过曝衣物会在掩膜上连成一块，单靠连通域
    无法区分（5613 帧即如此）。做法：对目标区域连续做半径 r 的腐蚀，直到
    腐蚀核“切断”细桥、种子分裂为 2~3 块；再以各种子为中心做最近种子归属
    （等价于二值图上的分水岭），得到互不重叠的子区域。

    限制 r<=4 与最小面积，是为了避免把同一乘客的头/躯干沿腰部切开造成过检。
    """
    h, w = d["h"], d["w"]
    pad_y = 25                                  # 只向上/下多取 25 像素，使被切断的
    y0 = max(0, d["y"] - pad_y)                 # 头部能并入正确的一方；
    y1 = min(fg.shape[0], d["y"] + h + pad_y)   # 左右不扩，避免把邻座并入框内
    x0, x1 = d["x"], d["x"] + w
    sub = np.zeros_like(fg)
    sub[y0:y1, x0:x1] = fg[y0:y1, x0:x1]
    total = int(sub.sum())
    if total < 4000:                     # 小目标不可能是两人粘连
        return None
    for r in range(2, rmax + 1):
        er = ndi.binary_erosion(sub, disk(r))
        lab, n = ndi.label(er, structure=np.ones((3, 3), bool))
        if n < 2:
            continue
        sizes = ndi.sum(er, lab, np.arange(1, n + 1))
        seeds_id = [i + 1 for i, s in enumerate(sizes) if s >= 50]
        if len(seeds_id) < 2 or len(seeds_id) > 6:
            continue
        seeds = np.isin(lab, seeds_id)
        idx = ndi.distance_transform_edt(~seeds, return_distances=False, return_indices=True)
        parts = lab[tuple(idx)]
        parts[~sub] = 0

        out = []
        for k in seeds_id:
            m = parts == k
            a = int(m.sum())
            if a < min_part or a < 0.08 * total:
                continue
            sl = ndi.find_objects(m.astype(np.uint8))[0]
            hh = sl[0].stop - sl[0].start
            ww = sl[1].stop - sl[1].start
            # 分裂出的子区域必须自身也像人（宽高比合理），否则说明只是把一个
            # 目标横向切成了两半（实测 5599 帧的白衣肩部会被这样误切）
            if not (ASPECT_MIN < hh / max(ww, 1) < ASPECT_MAX):
                continue
            cy, cx = ndi.center_of_mass(m)
            out.append(dict(x=int(sl[1].start), y=int(sl[0].start),
                            w=int(ww), h=int(hh),
                            area=a, cx=int(cx), cy=int(cy),
                            motion_ratio=d["motion_ratio"], split=True))
        if len(out) >= 2:
            out.sort(key=lambda t: -t["area"])
            sep = abs(out[0]["cy"] - out[1]["cy"])
            # 横向重叠度：同向行走的前后两名乘客在图像上是“上下叠置”，横向位置
            # 几乎重合；而同一乘客被误切时两半是“左右并置”，横向重叠度低
            # （实测 5599 帧误切时仅 0.63，而 5613 帧真正的两人为 1.00）。
            ox = max(0, min(out[0]["x"] + out[0]["w"], out[1]["x"] + out[1]["w"])
                     - max(out[0]["x"], out[1]["x"]))
            ov = ox / max(1, min(out[0]["w"], out[1]["w"]))
            if sep >= min_sep and ov >= 0.75:
                return out
    return None


def iou(a, b):
    ax1, ay1, ax2, ay2 = a["x"], a["y"], a["x"] + a["w"], a["y"] + a["h"]
    bx1, by1, bx2, by2 = b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]
    ix = max(0, min(ax2, bx2) - max(ax1, bx1))
    iy = max(0, min(ay2, by2) - max(ay1, by1))
    inter = ix * iy
    union = a["w"] * a["h"] + b["w"] * b["h"] - inter
    return inter / union if union > 0 else 0.0


def suppress_static_detections(results, frame_ids, ratio=0.40, max_shift=5.0):
    """检测级时域一致性剔除

    固定结构（顶部天花板亮块、扶手立柱等）在多数帧中反复出现在同一坐标，
    而真实乘客的外接框随行走平移。若某检测在 40% 以上帧中存在质心几乎重合
    （<max_shift 像素）且 IoU>0.5 的“孪生框”，则判为静态结构并剔除。
    这里必须同时用质心距离约束：乘客行走缓慢时相邻两帧的 IoU 也可能 >0.6，
    只用 IoU 会把真实目标误删（实测会导致 2521/5611/5612/5613 丢框）。
    """
    all_det = {f: list(results[f]["dets"]) for f in frame_ids}
    n = len(frame_ids)
    drop = {f: set() for f in frame_ids}
    for f in frame_ids:
        for i, d in enumerate(all_det[f]):
            cnt = 0
            for g in frame_ids:
                if g == f:
                    continue
                for e in all_det[g]:
                    dist = ((d["cx"] - e["cx"]) ** 2 + (d["cy"] - e["cy"]) ** 2) ** 0.5
                    if dist <= max_shift and iou(d, e) > 0.5:
                        cnt += 1
                        break
            if cnt >= ratio * (n - 1):
                drop[f].add(i)
    for f in frame_ids:
        kept = [d for i, d in enumerate(all_det[f]) if i not in drop[f]]
        if not kept and all_det[f]:
            kept = [max(all_det[f], key=lambda t: t["area"])]
        results[f]["dets"] = kept
    return results


def track_and_fill(results, seq):
    """在连续序列上做最近邻 + 面积比约束的轨迹关联，并对漏检帧线性插值补框

    简化实现：以“主目标”（每帧面积最大者）为跟踪对象建立主轨迹；
    若某帧主目标缺失，用前后帧外接框线性插值补齐。
    记录每个目标的 track_id。
    """
    for fid in results:
        for i, d in enumerate(results[fid]["dets"]):
            d["track_id"] = i + 1 if len(results[fid]["dets"]) == 1 else i + 1

    # 主目标轨迹（连续序列）
    track = []
    for fid in seq:
        dets = results[fid]["dets"]
        if dets:
            d = max(dets, key=lambda t: t["area"])
            track.append((fid, d))
        else:
            track.append((fid, None))

    # 对缺失帧用前后有效帧线性插值
    valid = [(i, t) for i, (fid, t) in enumerate(track) if t is not None]
    if len(valid) >= 2:
        for i, (fid, t) in enumerate(track):
            if t is not None:
                continue
            prev = max([v for v in valid if v[0] < i], default=None, key=lambda v: v[0])
            nxt = min([v for v in valid if v[0] > i], default=None, key=lambda v: v[0])
            if prev is None or nxt is None:
                src = prev or nxt
                if src is None:
                    continue
                box = dict(src[1])
                box.update(interpolated=True, area=0)
            else:
                p, q = prev[1], nxt[1]
                a = (i - prev[0]) / (nxt[0] - prev[0])
                box = dict(
                    x=int(round(p["x"] + a * (q["x"] - p["x"]))),
                    y=int(round(p["y"] + a * (q["y"] - p["y"]))),
                    w=int(round(p["w"] + a * (q["w"] - p["w"]))),
                    h=int(round(p["h"] + a * (q["h"] - p["h"]))),
                    cx=int(round(p["cx"] + a * (q["cx"] - p["cx"]))),
                    cy=int(round(p["cy"] + a * (q["cy"] - p["cy"]))),
                    area=0, motion_ratio=0.0, interpolated=True, track_id=1)
            results[fid]["dets"] = [box]
            results[fid]["filled"] = True
    return results


# ======================================================================
# 五、可视化
# ======================================================================
def _font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except Exception:
        return ImageFont.load_default()


def annotate(raw_img, dets, scale=SCALE):
    """原图放大 scale 倍后画红框 + 黄色编号标签"""
    H, W = raw_img.shape
    img = Image.fromarray(np.clip(raw_img, 0, 255).astype(np.uint8)).convert("RGB")
    img = img.resize((W * scale, H * scale), Image.LANCZOS)
    dr = ImageDraw.Draw(img)
    fnt = _font(14)
    for i, d in enumerate(dets, 1):
        x0, y0 = d["x"] * scale, d["y"] * scale
        x1, y1 = (d["x"] + d["w"]) * scale, (d["y"] + d["h"]) * scale
        dr.rectangle([x0, y0, x1, y1], outline=(255, 0, 0), width=2)
        label = "P%d" % i
        tw = dr.textlength(label, font=fnt)
        ly = max(0, y0 - 17)
        dr.rectangle([x0, ly, x0 + tw + 6, ly + 16], fill=(255, 0, 0))
        dr.text((x0 + 3, ly + 1), label, fill=(255, 255, 0), font=fnt)
    return img


def save_masks(res, fid, out_dir):
    """保存中间掩膜（供报告与复核）"""
    os.makedirs(out_dir, exist_ok=True)
    for name, arr in [("fg", res["mask"]), ("bright", res["bright"]), ("dark", res["dark"])]:
        Image.fromarray((arr * 255).astype(np.uint8)).save(
            os.path.join(out_dir, "frame%d_%s.png" % (fid, name)))


def save_panel(res, fid, raw_img, out_path):
    """六联图：原图 / 归一化 / 亮掩膜 / 暗掩膜 / 运动约束 / 最终框"""
    tiles = [
        ("(a) 原始灰度图", raw_img, "gray"),
        ("(b) 亮度归一化+局部均衡", res["enh"], "gray"),
        ("(c) 亮目标掩膜", res["bright"].astype(np.uint8) * 255, "gray"),
        ("(d) 暗目标掩膜", res["dark"].astype(np.uint8) * 255, "gray"),
        ("(e) 时域运动约束", res["motion"], "gray"),
        ("(f) 最终检测框", None, "rgb"),
    ]
    W, H = raw_img.shape[1], raw_img.shape[0]
    pad = 8
    canvas = Image.new("RGB", (W * 2 + pad * 3, H * 3 + pad * 4), (255, 255, 255))
    fnt = _font(13)
    for idx, (title, arr, kind) in enumerate(tiles):
        if kind == "rgb":
            tile = annotate(raw_img, res["dets"], scale=1)
        else:
            tile = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("L").convert("RGB")
        r, c = divmod(idx, 2)
        px = pad + c * (W + pad)
        py = pad + r * (H + pad + 18)
        canvas.paste(tile, (px, py + 18))
        dr = ImageDraw.Draw(canvas)
        dr.text((px + 2, py + 2), title, fill=(0, 0, 0), font=fnt)
    canvas = canvas.resize((canvas.width * 2, canvas.height * 2), Image.LANCZOS)
    canvas.save(out_path)


# ======================================================================
# 六、主流程
# ======================================================================
def main():
    files = sorted(glob.glob(os.path.join(IMG_DIR, "*.jpg")))
    if not files:
        print("未找到图片：", IMG_DIR)
        sys.exit(1)
    frame_ids = [int(os.path.basename(f)[5:9]) for f in files]
    print("共 %d 帧：%s" % (len(files), frame_ids))

    raw_cache = {fid: np.array(Image.open(f).convert("L"), dtype=np.float64)
                 for f, fid in zip(files, frame_ids)}

    results = detect_all(files, frame_ids)
    results = suppress_static_detections(results, frame_ids)
    results = track_and_fill(results, [f for f in frame_ids if f in SEQ])

    anno_dir = os.path.join(OUT_DIR, "annotated")
    mask_dir = os.path.join(OUT_DIR, "masks")
    os.makedirs(anno_dir, exist_ok=True)
    os.makedirs(mask_dir, exist_ok=True)

    rows = []
    print("\n%-8s %-5s %-4s %-22s %-8s %-12s" %
          ("帧号", "目标数", "Otsu", "外接矩形(x,y,w,h)", "面积", "质心(x,y)"))
    print("-" * 78)
    for fid in frame_ids:
        res = results[fid]
        dets = res["dets"]
        annotate(raw_cache[fid], dets).save(os.path.join(anno_dir, "frame%d_annotated.png" % fid))
        save_masks(res, fid, mask_dir)
        print("%-8d %-9d %-6d %s | %s | %s" % (fid, len(dets), res["T"],
              " ".join("(%d,%d,%d,%d)" % (d["x"], d["y"], d["w"], d["h"]) for d in dets),
              " ".join(str(d["area"]) for d in dets),
              " ".join("(%d,%d)" % (d["cx"], d["cy"]) for d in dets)))
        for i, d in enumerate(dets, 1):
            rows.append([fid, i, d["x"], d["y"], d["w"], d["h"], d["area"],
                         d["cx"], d["cy"], d["motion_ratio"],
                         1 if d.get("interpolated") else 0])

    # CSV
    csv_path = os.path.join(OUT_DIR, "detections_raw.csv")
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["帧号", "目标序号", "x", "y", "宽", "高", "面积", "质心x", "质心y",
                    "运动支持度", "是否插值"])
        w.writerows(rows)
    print("\n检测明细已写入：", csv_path)

    # 中间过程六联图（选 5613：双目标帧，信息量最大）
    save_panel(results[5613], 5613, raw_cache[5613],
               os.path.join(OUT_DIR, "中间过程_5613.png"))
    # 再存一张 1970 的六联图，用于说明低照度帧的处理
    save_panel(results[1970], 1970, raw_cache[1970],
               os.path.join(OUT_DIR, "中间过程_1970.png"))
    print("中间过程图已输出")

    empty = [f for f in frame_ids if not results[f]["dets"]]
    print("\n空帧：%s" % (empty if empty else "无"))
    print("目标总数：%d" % len(rows))
    return results


if __name__ == "__main__":
    main()

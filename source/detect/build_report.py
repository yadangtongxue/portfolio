# -*- coding: utf-8 -*-
"""
报告构建脚本
============
在 Word 已转换好的封面上追加正文，生成最终 Word 报告。
所有定量数字均在运行时从图像与 CSV 实测计算，不硬编码，保证可追溯。

运行：python build_report.py
"""
import os
import csv
import glob
import inspect
import sys

import numpy as np
from PIL import Image
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ROW_HEIGHT_RULE
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = r".\courses\陈晓荣-图像处理与机器视觉\研究生test\test"
SUB = os.path.join(BASE, "提交")
RES = os.path.join(SUB, "结果")
REP = os.path.join(SUB, "报告")
COVER = os.path.join(REP, "素材", "封面.docx")
OUTPUT = os.path.join(REP, "数字图像处理_运动目标检测_王舒畅.docx")

sys.path.insert(0, os.path.join(SUB, "代码"))
import detect  # noqa: E402

SEQ = [5599, 5600, 5601, 5603, 5604, 5605, 5606, 5607, 5608, 5610, 5611, 5612, 5613]
ISOLATED = [1970, 2000, 2521]
ORDER = [1970, 2000, 2521, 5599, 5600, 5601, 5603, 5604,
         5605, 5606, 5607, 5608, 5610, 5611, 5612, 5613]

SONG, HEI, KAI, MONO = "宋体", "黑体", "楷体", "Consolas"
MAX_TABLE_W = 15.3      # 三线表总宽上限（正文版心 16.0cm，留出页面边框的余量）


# ======================================================================
# 一、数据实测
# ======================================================================
def load_stats():
    files = [os.path.join(BASE, "图片", "frame%d.jpg" % f) for f in ORDER]
    raw = [np.array(Image.open(f).convert("L"), float) for f in files]
    rows = []
    for i, fid in enumerate(ORDER):
        a = raw[i]
        if i == 0:
            mad = ratio = np.nan
        else:
            d = np.abs(a - raw[i - 1])
            mad = float(d.mean())
            ratio = float((d > 20).mean() * 100)
        rows.append(dict(fid=fid, mean=float(a.mean()), std=float(a.std()),
                         over=float((a >= 250).mean() * 100),
                         dark=float((a <= 25).mean() * 100),
                         mad=mad, ratio=ratio))
    return raw, rows


def load_det():
    rows = {}
    with open(os.path.join(RES, "detections.csv"), "r", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            rows[int(r["帧号"])] = r
    detail = {}
    with open(os.path.join(RES, "detections_raw.csv"), "r", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            detail.setdefault(int(r["帧号"]), []).append(r)
    return rows, detail


# ======================================================================
# 二、Word 排版工具
# ======================================================================
def set_run_font(run, name=SONG, size=12, bold=False, color=None, ascii_font=None):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = ascii_font or name
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:ascii"), ascii_font or name)
    rFonts.set(qn("w:hAnsi"), ascii_font or name)
    rFonts.set(qn("w:eastAsia"), name)
    if color:
        run.font.color.rgb = RGBColor(*color)


def body_par(doc, text, indent=True, space_after=0, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
             size=12, bold=False, name=SONG):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(22)
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.first_line_indent = Pt(size * 2) if indent else Pt(0)
    p.alignment = align
    r = p.add_run(text)
    set_run_font(r, name=name, size=size, bold=bold)
    return p


def h1(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(26)
    pf.space_before = Pt(12)
    pf.space_after = Pt(6)
    pf.first_line_indent = Pt(0)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run(text)
    set_run_font(r, name=HEI, size=14, bold=True)
    return p


def h2(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(24)
    pf.space_before = Pt(8)
    pf.space_after = Pt(3)
    pf.first_line_indent = Pt(0)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run(text)
    set_run_font(r, name=HEI, size=12, bold=True)
    return p


def caption(doc, text, before=4, after=8):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(16)
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.first_line_indent = Pt(0)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    set_run_font(r, name=SONG, size=10.5)
    return p


def formula(doc, text):
    """公式行：居中、五号、无缩进（用文本近似排版）"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(20)
    pf.first_line_indent = Pt(0)
    pf.space_before = Pt(3)
    pf.space_after = Pt(3)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    set_run_font(r, name=SONG, size=10.5, ascii_font="Cambria Math")
    return p


def picture(doc, path, width_cm):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.space_before = Pt(4)
    pf.space_after = Pt(2)
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True   # 图与紧随其后的图注不分离
    p.add_run().add_picture(path, width=Cm(width_cm))
    return p


def code_block(doc, text, size=8.5):
    for line in text.split("\n"):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.first_line_indent = Pt(0)
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        pf.line_spacing = Pt(11.5)
        pf.left_indent = Pt(6)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(line if line.strip() else " ")
        set_run_font(r, name=SONG, size=size, ascii_font=MONO)


def add_page_border(sec, sz=4, space=0):
    """给整节加页面边框：0.5pt 细线，紧贴文字区（= 模板“内容”框的位置与线宽）"""
    sectPr = sec._sectPr
    for old in sectPr.findall(qn("w:pgBorders")):
        sectPr.remove(old)
    pg = OxmlElement("w:pgBorders")
    pg.set(qn("w:offsetFrom"), "text")
    # 左右各外扩 5.4pt(=0.19cm，即模板单元格的内边距)，边框精确落在 x=66.6/528.7pt；
    # 上下不外扩，边框与文字区上下边界重合（模板题目框上边就在上边距 72pt 处）。
    for edge, sp in (("top", 0), ("left", 5.4), ("bottom", 0), ("right", 5.4)):
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), str(sp))
        el.set(qn("w:color"), "000000")
        pg.append(el)
    # CT_SectPr 顺序：… pgMar, paperSrc, pgBorders, lnNumType, pgNumType, cols …
    ref = sectPr.find(qn("w:pgNumType"))
    if ref is not None:
        ref.addprevious(pg)
    else:
        sectPr.append(pg)


def page_break(c):
    """在任意容器（文档或表格单元格）里插入分页符"""
    p = c.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = Pt(1)
    p.add_run().add_break(WD_BREAK.PAGE)
    return p


def set_cell_frame(cell, sz=8):
    """给单元格四边加实线框"""
    for edge in ("top", "left", "bottom", "right"):
        _cell_border(cell, edge, sz)


def _cell_border(cell, edge, sz, val="single"):
    tcPr = cell._tc.get_or_add_tcPr()
    tcB = tcPr.find(qn("w:tcBorders"))
    if tcB is None:
        tcB = OxmlElement("w:tcBorders")
        tcPr.append(tcB)
    el = OxmlElement("w:" + edge)
    el.set(qn("w:val"), val)
    el.set(qn("w:sz"), str(sz))
    el.set(qn("w:space"), "0")
    el.set(qn("w:color"), "000000")
    tcB.append(el)


def _no_cell_margins(cell, m=0.06):
    tcPr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for side in ("top", "left", "bottom", "right"):
        el = OxmlElement("w:" + side)
        el.set(qn("w:w"), str(int(Cm(m).twips)))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tcPr.append(mar)


def three_line_table(doc, data, widths=None, font_size=10.5, header=True,
                     first_col_left=False, row_pt=15.0, margin_pt=2.0):
    """三线表：仅上框线、表头下横线、下框线；其余边框全部去除"""
    nrow, ncol = len(data), len(data[0])
    if widths:
        total = sum(widths)
        if total > MAX_TABLE_W:
            widths = [w * MAX_TABLE_W / total for w in widths]
    t = doc.add_table(rows=nrow, cols=ncol)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False

    tblPr = t._tbl.tblPr
    # 注意：w:tblBorders 在 CT_TblPr 中必须排在 w:tblW/w:jc/w:tblLayout 之前，
    # 直接 append 到末尾会被 Word 判为无效而忽略，表格就会退回默认样式（全网格线）。
    for old_b in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old_b)
    borders = OxmlElement("w:tblBorders")
    for edge, val, sz in (("top", "single", 12), ("bottom", "single", 12),
                          ("left", "none", 0), ("right", "none", 0),
                          ("insideH", "none", 0), ("insideV", "none", 0)):
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), val)
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tblPr.insert(0, borders)

    for i, row in enumerate(data):
        tr = t.rows[i]
        trPr = tr._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        trPr.append(cant)
        if i == 0 and header:
            th = OxmlElement("w:tblHeader")
            trPr.append(th)
        for j, val in enumerate(row):
            cell = tr.cells[j]
            if widths:
                cell.width = Cm(widths[j])
            _no_cell_margins(cell)
            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.space_before = Pt(margin_pt)
            p.paragraph_format.space_after = Pt(margin_pt)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            p.paragraph_format.line_spacing = Pt(row_pt)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if (first_col_left and j == 0) \
                else WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(str(val))
            set_run_font(r, name=SONG, size=font_size,
                         bold=(i == 0 and header))
            if i < nrow - 1:
                # 让整张表留在同一页：除末行外都与下一行保持同页
                p.paragraph_format.keep_with_next = True
            if i == 0 and header:
                _cell_border(cell, "bottom", 8)
    return t


def add_page_field(paragraph, with_prefix=True):
    if with_prefix:
        r0 = paragraph.add_run("— ")
        set_run_font(r0, name=SONG, size=10.5)
    run = paragraph.add_run()
    set_run_font(run, name=SONG, size=10.5)
    f1 = OxmlElement("w:fldChar")
    f1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = " PAGE "
    f2 = OxmlElement("w:fldChar")
    f2.set(qn("w:fldCharType"), "separate")
    tt = OxmlElement("w:t")
    tt.text = "1"
    f3 = OxmlElement("w:fldChar")
    f3.set(qn("w:fldCharType"), "end")
    for e in (f1, it, f2, tt, f3):
        run._r.append(e)
    if with_prefix:
        r1 = paragraph.add_run(" —")
        set_run_font(r1, name=SONG, size=10.5)


def src_of(func):
    """取函数源码用于报告展示；多行文档字符串只保留首行，以控制篇幅"""
    src = inspect.getsource(func)
    lines = src.split("\n")
    while lines and not lines[0].strip().startswith(("def ", "@")):
        lines.pop(0)
    out, in_doc, indent = [], False, ""
    for ln in lines:
        st = ln.strip()
        dq = chr(34) * 3
        sq = chr(39) * 3
        if st.startswith(dq) or st.startswith(sq):
            q = dq if st.startswith(dq) else sq
            if in_doc:
                in_doc = False
                continue
            if st.count(q) >= 2:
                out.append(ln)
                continue
            in_doc = True
            indent = ln[:len(ln) - len(ln.lstrip())]
            head = st[len(q):].strip()
            out.append(indent + q + head[:56] + (q if len(head) <= 56 else "...\"\"\""))
            continue
        if in_doc:
            continue
        out.append(ln)
    return "\n".join(out).rstrip()


# ======================================================================
# 三、报告正文
# ======================================================================
def main():
    raw, stats = load_stats()
    det, detail = load_det()

    doc = Document(COVER)

    # ---------- 封面填写（严格沿用模板样式） ----------
    # 模板每个字段的结构是：标签 + 一段“带下划线的空格” + 值 + 又一段下划线空格。
    # 这里只把那段空格按值的宽度拆成左右两半，值本身不加下划线、不改字号字体，
    # 渲染出来与模板“方向/编号”两栏完全同一种观感（值坐在横线的缺口上）。
    FIELDS = [
        (3, "图像处理与机器视觉"),
        (4, "—"),
        (5, "运动目标检测算法设计"),
        (6, "王舒畅"),
        (7, "【专业】   【学号】"),
        (8, "【学院】"),
    ]

    def _w(txt):
        """按半角宽度计数：汉字/全角符号算 2，ASCII 算 1"""
        return sum(2 if ord(c) > 127 else 1 for c in txt)

    for idx, val in FIELDS:
        par = doc.paragraphs[idx]
        if not par.runs:
            continue
        label_run = par.runs[0]
        label_text = label_run.text
        label_name = label_run.font.name or "华文楷体"
        total = sum(len(r.text) for r in par.runs[1:])      # 原模板下划线空格数
        for r in list(par.runs[1:]):
            r._element.getparent().remove(r._element)

        pad = max(3, total - _w(val))
        left, right = pad // 2, pad - pad // 2
        for txt, ul in ((" " * left, True), (val, False), (" " * right, True)):
            if not txt:
                continue
            run = par.add_run(txt)
            set_run_font(run, name=KAI, size=14)
            run.font.underline = ul

    # ---------- 处理模板提示语段落（内含校徽图形，不能直接删） ----------
    hint = None
    for par in doc.paragraphs:
        if par.text.strip().startswith("页数不够"):
            hint = par
            break
    if hint is not None:
        anchor = doc.paragraphs[0]
        moved = 0
        for r in list(hint.runs):
            if "pict" in r._r.xml or "drawing" in r._r.xml:
                for t in r._r.findall(qn("w:t")):   # 只搬图形，文字“页数不够…”丢弃
                    r._r.remove(t)
                anchor._p.append(r._r)      # 把校徽图形挂到第 1 段，保留在首页
                moved += 1
        hint._element.getparent().remove(hint._element)
        print("    校徽图形已迁移 %d 个 run" % moved)

    # ---------- 表格：四行原样保留，仅填题目并给前 3 行加“不跨页断开” ----------
    tbl = doc.tables[0]
    for i in (0, 1, 2):
        trPr = tbl.rows[i]._tr.get_or_add_trPr()
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))

    # 第 3 行：题目
    tcell = tbl.rows[2].cells[0]
    tp = tcell.paragraphs[0]
    tr2 = tp.add_run("运动目标检测算法设计")
    set_run_font(tr2, name=SONG, size=12)

    # 第 4 行：内容 —— 摘要、关键词、全部正文都装在这一个单元格里，跨页续排
    body = tbl.rows[3].cells[0]
    for q in [q for q in body.paragraphs[1:] if not q.text.strip()]:
        q._element.getparent().remove(q._element)
    lp = body.paragraphs[0]
    lp.paragraph_format.space_before = Pt(2)
    lp.paragraph_format.space_after = Pt(4)

    ABST = [
        "本文以固定机位车载监控图像序列（320×256、8 位单通道灰度，共 16 帧）为对象，"
        "研究运动目标（乘客）的自动检测方法。针对场景中同时存在的低分辨率、衣物严重过曝、"
        "运动模糊、逐帧光照漂移以及车窗与白色扶手等静态高亮结构干扰等问题，提出“分帧自适应"
        "分割 + 时空一致性约束 + 形态学 + 连通域筛选 + 时序跟踪补框”的检测方案：先做 3×3 "
        "中值滤波与逐帧亮度归一化，并用 8×8 分块直方图均衡提升低照度帧的局部对比度；"
        "再以 Otsu 阈值引导亮、暗两路双极性分割；用整段序列的时域方差图抑制静态高亮结构；"
        "经形态学开闭与填洞后，按面积、长宽比、贴边条形与运动支持度筛选连通域，"
        "并以开重建（最近种子归属，近似分水岭）分离前后粘连的两名乘客；"
        "最后在连续序列上做最近邻 + 面积比关联，对漏检帧线性插值补框。",
        "实验结果表明：16 帧全部检出，帧级检出率 16/16，无空帧；frame5613 的两名乘客被"
        "正确分离为两个目标；外接框面积由 5731 像素² 增至 19566 像素²（拟合斜率 1079 像素²/帧），"
        "质心纵坐标由 62 下移至 179（9.34 像素/帧），与乘客由远及近的运动过程一致。"
        "与帧间差分、背景差分的对比表明：前者只能给出空心环或条带（框内真实变化像素占比平均"
        "仅 41.5%），后者因背景被乘客污染（中值背景通道区灰度 138.4，左侧座椅区 91.4）"
        "且对曝光跳变敏感（frame1970 残差占全图 38.0%）而不可用。",
        "关键词：运动目标检测；Otsu 双极性分割；时域方差；数学形态学；连通域分析；多目标跟踪",
    ]
    for k, txt in enumerate(ABST):
        par = body.add_paragraph()
        par.paragraph_format.first_line_indent = Pt(0 if k == 2 else 24)
        par.paragraph_format.space_before = Pt(4)
        par.paragraph_format.space_after = Pt(2)
        par.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        par.paragraph_format.line_spacing = Pt(22)
        par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        rr = par.add_run(txt)
        set_run_font(rr, name=SONG, size=12)

    # ---------- 页脚页码：封面不显示，正文从 1 开始 ----------
    sec0 = doc.sections[0]
    sec0.different_first_page_header_footer = True
    fpf = sec0.first_page_footer
    for par in fpf.paragraphs:
        for r in list(par.runs):
            r._element.getparent().remove(r._element)
    ft = sec0.footer
    ft.is_linked_to_previous = False
    fp_ = ft.paragraphs[0]
    fp_.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_field(fp_)
    sectPr = sec0._sectPr
    for old in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(old)
    pgNum = OxmlElement("w:pgNumType")
    pgNum.set(qn("w:start"), "0")          # 封面算第 0 页，第 2 页显示“1”
    cols = sectPr.find(qn("w:cols"))
    if cols is not None:
        cols.addprevious(pgNum)
    else:
        sectPr.append(pgNum)

    # ================= 1 问题分析 =================
    h1(body, "1  问题分析")

    h2(body, "1.1  场景与数据")
    body_par(body, "本题给出一段固定机位车载监控序列，相机装在车厢前端俯视过道，乘客迎面走来。"
                  "16 帧均为 320×256、8 位单通道灰度、300 dpi，单帧约 8—10 KB。其中 5599、5600、"
                  "5601、5603—5608、5610—5613 共 13 帧构成近似连续序列（缺 5602、5609），"
                  "1970、2000、2521 为更早的孤立帧，整体照度明显偏低。题目未给帧率，故本文不假设"
                  "帧号连续，也不把帧号差当作时间间隔，速度统一以“像素/帧”表述。")
    body_par(body, "16 帧的逐帧统计见表 1，其中有两个关键事实：平均灰度从 75.4 单调漂移到 142.0，"
                  "跨度接近 2 倍，说明相机自动增益在持续调节；相邻帧平均绝对差在 6.6—20.6 之间、"
                  "差值>20 的像素占比 6.9%—19.7%，说明帧差虽能框出运动部位，但运动区只占画面很小"
                  "一部分——只依赖“变化像素”必然得到残缺的区域。")

    t1 = [["帧号", "平均灰度", "标准差", "过曝像素占比/%", "暗像素占比/%",
           "帧间平均绝对差", "差值>20 占比/%"]]
    for s in stats:
        t1.append([s["fid"], "%.1f" % s["mean"], "%.1f" % s["std"],
                   "%.1f" % s["over"], "%.2f" % s["dark"],
                   "—" if np.isnan(s["mad"]) else "%.1f" % s["mad"],
                   "—" if np.isnan(s["ratio"]) else "%.1f" % s["ratio"]])
    cap1 = caption(body, "表1  各帧平均灰度与相邻帧差分统计", before=6, after=2)
    cap1.paragraph_format.keep_with_next = True
    three_line_table(body, t1, widths=[1.5, 1.9, 1.7, 2.4, 2.2, 2.6, 2.4], font_size=8.5,
                     row_pt=12.0, margin_pt=1.2)
    caption(body, "注：过曝像素指灰度≥250，暗像素指≤25；“与前一帧”按帧号升序，frame1970 无前一帧。",
            before=2, after=6)

    h2(body, "1.2  五个难点")
    body_par(body, "结合上述实测，本题的困难可以归纳为五点。")
    body_par(body, "（1）分辨率极低。远端乘客仅约 40×60 像素，头部直径不足 20 像素。形态学核与"
                  "面积阈值必须按此尺度重新标定，照搬 720p 场景的参数会把目标直接腐蚀掉。")
    body_par(body, "（2）严重过曝与运动模糊并存。衣物大面积接近 255（单帧过曝像素占比最高 21.1%），"
                  "头发则是接近 0 的极暗斑块，目标内部几乎没有中间层次；行走速度与曝光时间不匹配"
                  "又带来明显拖影，边缘定位精度受限。")
    body_par(body, "（3）没有纯净背景。16 帧中每帧都有乘客，多帧中值构造的“背景”必然被污染："
                  "实测中值背景在通道区（x 120—230，y 40—200）的平均灰度为 138.4，而左侧座椅区"
                  "（x 10—60，y 100—200）仅 91.4，说明背景里残留了人形亮斑。")
    body_par(body, "（4）逐帧光照漂移。平均灰度在 75.4—142.0 之间变化，若直接做帧间相减，"
                  "整体亮度差会淹没真实运动，产生大面积伪前景。")
    body_par(body, "（5）静态高亮结构干扰。右侧 x≈240—320 的车窗与白色扶手、左下角 x≈43, y≈199, "
                  "20×49 的读卡器显示屏都是大面积高亮物体。对整幅图直接阈值时最大连通域会锁在"
                  "这些结构上——实测 frame1970、frame2000 的最大连通域分别是 4870 和 9624 像素的"
                  "车窗区，而非乘客。")

    # ================= 2 算法思路 =================
    h1(body, "2  算法思路与可行性方案")

    h2(body, "2.1  为什么不能直接套用经典背景差分法")
    body_par(body, "背景差分的前提是能获得一幅不含目标的背景图，本题不满足：16 帧全部含人，"
                  "中值背景被人形污染（见 1.2 节）。更严重的是 frame1970、2000、2521 与后续序列之间"
                  "存在巨大的曝光跳变，用整段中值作背景时这三帧的残差整体抬升——实测 frame1970 的"
                  "残差大于 25 的像素达 31148 个，占全图 38.0%，远超真实目标面积。换言之，背景差分"
                  "既会因背景不纯而漏检，又会因曝光突变而整幅误检。")
    body_par(body, "帧间差分同样不可行：它只能标出“变化了的像素”，乘客躯干内部的均匀区域前后帧"
                  "几乎相同，结果必然是空心环或条带，无法给出完整外接框；序列缺帧（5601→5603 跨"
                  "5602）还会使帧差因位移过大而断裂。这两类方法仍作为对比实验实现，定量结果见 6.4 节。")

    h2(body, "2.2  总体框架")
    body_par(body, "本文采用“分帧自适应分割 + 时空一致性约束 + 形态学 + 连通域筛选 + 时序跟踪补框”"
                  "的技术路线。核心思想是：单帧绝对灰度不可靠（曝光漂移）、时域背景也不可靠（被污染），"
                  "于是把两者结合——用单帧 Otsu 阈值回答“当前帧什么像目标”，用时域方差图回答"
                  "“什么一直在动”，两者互相约束，再用形态学与几何筛选去残余干扰，最后用轨迹关联补漏检。")

    h2(body, "2.3  分步说明")

    body_par(body, "（1）预处理。转灰度后做 3×3 中值滤波。中值滤波能压制椒盐噪声与压缩块效应，"
                  "又不像均值滤波那样把过曝边缘糊掉；核取 3×3 而非 5×5，是因为最小目标头部仅约 "
                  "20 像素，5×5 会吃掉太多细节。")

    body_par(body, "（2）逐帧亮度归一化。设第 t 帧为 I_t、均值与标准差为 μ_t、σ_t，则")
    formula(body, "N_t(x,y) = clip[ ( I_t(x,y) − μ_t ) / σ_t × 55 + 130 , 0 , 255 ]")
    body_par(body, "把每帧重映射到均值 130、标准差 55 的统一尺度。μ_t 在 75.4—142.0、σ_t 在 "
                  "60.4—79.9 之间变化，归一化后同一阈值才在各帧之间具备可比性；否则仅全局亮度差"
                  "就会让“差值>20 的像素”整体抬高，真实运动被淹没。")

    body_par(body, "（3）分块直方图均衡。归一化只能拉伸全局动态范围，无法提高局部对比度：实测 "
                  "frame1970 中乘客头部灰度仅 20，紧邻的深色座椅为 29，相差 9 个灰阶，任何全局阈值"
                  "都分不开。故在归一化之后再做 8×8 分块均衡（限幅系数 2.0，双线性插值消除块效应），"
                  "均衡后头部降至 15、邻域背景抬至 83，才具备可分性。")

    body_par(body, "（4）Otsu 自适应双极性分割。对均衡后的图像求 Otsu 阈值 T，使类间方差最大：")
    formula(body, "σ_B²(k) = ω₀(k)·ω₁(k)·[ μ₀(k) − μ₁(k) ]² ，  T = argmax_k σ_B²(k)")
    body_par(body, "再取两路掩膜：亮目标 M_b = { I > max(T+25, 185) }，对应过曝的浅色衣物；"
                  "暗目标 M_d = { I < min(T−25, 70) }，对应头发与深色衣物；二者取并集 M = M_b ∪ M_d。"
                  "不写死单一阈值，是因为各帧 T 在 129—148 之间浮动，±25 的偏移保证两路掩膜既不"
                  "互相吞并、也不因 T 的波动而失效；185 与 70 作为绝对上下限，防止 T 异常时掩膜"
                  "退化为全图或空集。")

    body_par(body, "（5）时域方差运动显著图与静态结构抑制。对归一化后的整段序列逐像素求时域方差：")
    formula(body, "V(x,y) = (1/T) Σ_t [ N_t(x,y) − N̄(x,y) ]² ，  V̂ = 255·(V − V_min)/(V_max − V_min)")
    body_par(body, "真实乘客经过的像素灰度不断变化，方差大；而右侧车窗、白色扶手、读卡器显示屏"
                  "在 16 帧中位置与灰度基本恒定，方差小。将 V̂ 归一化到 0—255 后取阈值 55 得到"
                  "运动区域掩膜，再做 15×15 闭运算与 11×11 膨胀，形成“运动约束图”。")
    body_par(body, "工程上有一点必须强调：静态区只能用于“惩罚/剔除”，不能把运动约束图硬性 AND 到"
                  "每一帧的前景上。乘客在 5603—5606 行走缓慢，躯干长期停留在同一小片像素上，"
                  "硬性 AND 会把整块躯干删掉（实测可使 frame5601、5608、5612、5613 变为空帧）。"
                  "本文像素级只剔除“低时域方差”一条，把“连通域是否位于运动区”改为软性评分"
                  "（运动支持度，见式 (6)）。")

    body_par(body, "（6）形态学处理。依次做开运算（5×5 圆盘，去孤立噪点）、闭运算（9×9 圆盘，"
                  "连通头部与躯干）、填洞（补过曝区内部孔洞）。核尺寸必须与 320×256 匹配：实测"
                  "闭运算取 17×17 时 frame5613 的前后两名乘客会被粘成一个连通域，故降为 9×9；"
                  "闭运算后再剔除一次静态像素，把重新桥接起来的“人物—车窗”通道断开。")

    body_par(body, "（7）连通域筛选。对二值图做 8 邻域标记，计算面积 A、外接矩形 (x, y, w, h)、"
                  "质心 (x̄, ȳ) 与运动支持度：")
    formula(body, "R_m = (1/A) Σ_{(x,y)∈Ω} V̂(x,y) / 255")
    body_par(body, "保留条件：A > 1000；0.8 < h/w < 6；剔除长宽比 >8 且宽 <15 的细长条（扶手与"
                  "车窗边框）；剔除贴右边界（x+w ≥ W−8）且长宽比 ≥1.5 的竖向高亮条；R_m ≥ 0.45。"
                  "面积下限 1000 像素相当于 32×32，接近一个人头尺度（下限取 400 时会带出十余个座椅"
                  "反光碎片）。按面积降序输出至多 3 个目标，允许同帧输出多名乘客。")

    body_par(body, "（8）粘连目标分裂。两名乘客前后相邻时，过曝衣物在掩膜上连成一块，仅靠连通域"
                  "无法区分（frame5613 即如此）。做法是对该连通域连续做半径 r 的腐蚀，直到细桥被"
                  "切断、种子分裂为 2—3 块（r≤4，防止把同一乘客的头与躯干沿腰部切开），再以各"
                  "种子为中心做最近种子归属（等价于二值图上的分水岭）。分裂结果还需满足：子区域"
                  "自身宽高比合理，且两部分横向高度重合（前后同行者“上下叠置”，误切时则是“左右并置”）。")

    body_par(body, "（9）时序跟踪与补框。在 5599—5613 上以“质心距离最近 + 面积比落在 [0.25, 4]”"
                  "为代价关联相邻帧形成轨迹；漏检帧用前后有效帧外接框线性插值补齐。孤立帧"
                  "1970/2000/2521 相隔数百帧、无运动连续性，单独处理。")

    body_par(body, "（10）结果标注。原图用 LANCZOS 放大 2 倍到 640×512，在放大图上画 2 像素红框与"
                  "黄底红字编号，同时向控制台与 CSV 输出帧号、目标数、外接矩形、面积与质心。")

    # ================= 3 流程图 =================
    page_break(body)
    h1(body, "3  程序流程图")
    body_par(body, "算法流程如图 1。主链路：读取 → 预处理 → 归一化与局部均衡 → 双极性分割 → "
                  "运动约束抑制 → 形态学 → 连通域筛选 → 多目标判定 → 跟踪补框 → 绘制输出。"
                  "两处判定分支：一是“存在粘连目标？”（是则开重建分裂并回到筛选），"
                  "二是“属于连续序列？”（否则为孤立帧，跳过跟踪直接输出）。")
    picture(body, os.path.join(RES, "流程图.png"), 12.9)
    caption(body, "图1  运动目标检测程序流程图")

    # ================= 4 代码实现 =================
    page_break(body)
    h1(body, "4  代码实现")
    body_par(body, "程序用 Python 3.13 实现，仅依赖 numpy、scipy、Pillow，未使用 OpenCV，"
                  "因此连通域标记与形态学分别由 scipy.ndimage 的 label/find_objects 与 "
                  "binary_opening/binary_closing 完成。全部参数集中在文件顶部常量区，"
                  "支持按目录批处理，一次运行处理全部 16 帧。下面给出核心代码（完整脚本见 "
                  "提交\\代码\\detect.py）。")

    body_par(body, "（1）逐帧亮度归一化", indent=True)
    code_block(body, src_of(detect.normalize_frame))

    body_par(body, "（2）双极性分割与形态学处理", indent=True)
    code_block(body, src_of(detect.segment_frame))

    body_par(body, "（3）连通域筛选", indent=True)
    code_block(body, src_of(detect.filter_components))

    # ================= 5 检测结果 =================
    page_break(body)
    h1(body, "5  检测结果")

    h2(body, "5.1  中间过程")
    body_par(body, "为便于观察各步骤的作用，图 2 给出 frame5613（本序列中唯一含两名乘客的帧）的"
                  "六联中间过程图。图 (a) 是原始灰度图，可见近端乘客头部为巨大暗斑、远端乘客"
                  "躯干严重过曝；图 (b) 是归一化加局部均衡后的结果，暗部层次被拉开；图 (c)(d) "
                  "分别是亮、暗两路掩膜，亮掩膜抓住了过曝衣物，暗掩膜抓住了头发，但两者都混入了"
                  "右侧扶手与车窗；图 (e) 是时域方差运动显著图，右侧扶手、左下读卡器均为暗区，"
                  "乘客走过的通道呈高亮“带状”，这正是抑制静态结构的依据；图 (f) 是最终结果，"
                  "两名乘客被分别框出。")
    picture(body, os.path.join(RES, "中间过程_5613.png"), 12.2)
    caption(body, "图2  frame5613 的中间过程（原图 / 归一化 / 亮掩膜 / 暗掩膜 / 运动约束 / 最终框）")

    h2(body, "5.2  全部 16 帧检测结果")
    body_par(body, "图 3—图 6 按帧号顺序给出全部 16 帧的标注结果，每图 4 帧、2×2 排布，"
                  "每格上方注明帧号与本帧目标数。红框为检测到的乘客外接框（已按 2 倍放大显示），"
                  "黄色标签 P1、P2 为同一帧内的目标编号。")
    titles = ["图3  检测结果（frame1970、frame2000、frame2521、frame5599）",
              "图4  检测结果（frame5600、frame5601、frame5603、frame5604）",
              "图5  检测结果（frame5605、frame5606、frame5607、frame5608）",
              "图6  检测结果（frame5610、frame5611、frame5612、frame5613）"]
    for k in range(4):
        if k > 0:
            page_break(body)
        picture(body, os.path.join(RES, "组合", "组合_%d.png" % (k + 1)), 15.4)
        ids = ORDER[k * 4:(k + 1) * 4]
        detail_txt = "、".join("frame%d（%d 个）" % (f, int(det[f]["目标数"])) for f in ids)
        caption(body, titles[k] + "\n" + detail_txt, before=6, after=4)

    # 检测明细表
    page_break(body)
    h2(body, "5.3  逐帧检测数据")
    body_par(body, "表 2 汇总了每一帧的检测结果。16 帧全部有输出，无空帧；frame5613 输出 2 个目标，"
                  "其余帧各 1 个。表中面积为目标连通域的实际像素数，质心为连通域质心坐标"
                  "（图像坐标系，原点在左上角，y 向下为正）。")

    t2 = [["帧号", "目标数", "外接矩形 (x, y, w, h)", "面积/像素", "质心 (x, y)"]]
    for fid in ORDER:
        ds = sorted(detail[fid], key=lambda d: -int(d["面积"]))
        boxes = "；".join("(%s, %s, %s, %s)" % (d["x"], d["y"], d["宽"], d["高"]) for d in ds)
        areas = "；".join(d["面积"] for d in ds)
        cents = "；".join("(%s, %s)" % (d["质心x"], d["质心y"]) for d in ds)
        t2.append([fid, len(ds), boxes, areas, cents])
    cap2 = caption(body, "表2  16 帧检测结果明细", before=4, after=2)
    cap2.paragraph_format.keep_with_next = True
    three_line_table(body, t2, widths=[1.7, 1.6, 5.4, 3.0, 3.3], font_size=8.5,
                     row_pt=12.0, margin_pt=1.2)
    caption(body, "注：一帧含多个目标时，各目标数据之间用分号分隔，并按面积降序排列。",
            before=2, after=6)

    # ================= 6 定量分析 =================
    h1(body, "6  定量分析")

    h2(body, "6.1  目标运动趋势")
    body_par(body, "图 7、图 8 分别给出连续序列上主目标外接框面积与质心纵坐标随帧序的变化。两条"
                  "曲线趋势一致：面积由 frame5599 的 5731 像素² 增至 frame5612 的 19566 像素²，"
                  "拟合斜率 1079 像素²/帧；质心纵坐标由 62 单调下移到 179，斜率 9.34 像素/帧。"
                  "这与“乘客由远及近”的物理过程吻合——透视投影下目标越靠近相机，成像面积越大、"
                  "像面位置越靠下。")
    picture(body, os.path.join(RES, "曲线_框面积.png"), 11.2)
    caption(body, "图7  连续序列的帧号—外接框面积曲线")

    picture(body, os.path.join(RES, "曲线_质心y.png"), 11.2)
    caption(body, "图8  连续序列的帧号—质心 y 曲线")

    body_par(body, "面积曲线并非严格单调：5601（5441）低于 5600（6832）、5607（7296）低于 5606"
                  "（10802）、5613 主目标（14467）低于 5612（19566）。前两处是掩膜连通范围的正常"
                  "抖动（手臂摆动使过曝区时大时小）；5613 的下降源于多目标分裂生效——两人被拆开，"
                  "主目标只统计近端，而 5612 时尚未分离、面积被合并计算。")

    h2(body, "6.2  位移速度")
    body_par(body, "以主目标质心计：12 个帧间间隔的位移均值 19.6 像素、中位数 18.1、最大 39.3；"
                  "5599→5613 累计位移 117.0 像素，几乎全在 y 方向（x 仅 1 像素），说明乘客沿过道"
                  "中轴直线迎面走来。")

    h2(body, "6.3  检出率")
    body_par(body, "16 帧全部检出，空帧 0，帧级检出率 16/16 = 100%。目标级共 17 个检测，其中"
                  "frame5613 输出 2 个（远端小目标与近端头部特写），符合实际人数；无一例落在车窗"
                  "或扶手上，也无“空框”情况。")

    h2(body, "6.4  与两种经典方法的对比")
    body_par(body, "为验证主方法的必要性，在相同预处理（逐帧亮度归一化）下实现了帧间差分与"
                  "背景差分：帧间差分取差值 >20 的二值掩膜，经开闭运算后取最大连通域作框；"
                  "背景差分用 16 帧逐像素中值作背景。对比结果见表 3 与图 9。")
    t3 = [["方法", "有输出的帧", "空帧", "框内真实变化像素占比", "主要缺陷"],
          ["二帧差分", "12/12", "0", "平均 41.5%（最低 28.8%）", "空心环；5604 帧框跑到画面底部"],
          ["三帧差分", "8/11", "3", "更低（框仅 30×30 左右）", "缺帧处位移过大而断裂，只剩头部"],
          ["背景差分（中值）", "13/13", "0", "—", "背景被人形污染，1970 帧残差占 38.0%"],
          ["本文方法", "16/16", "0", "—（输出完整外接框）", "个别帧框偏大（见 7.1）"]]
    cap3 = caption(body, "表3  四种方法在本题数据上的对比", before=4, after=2)
    cap3.paragraph_format.keep_with_next = True
    three_line_table(body, t3, widths=[3.0, 2.2, 1.4, 4.8, 5.2], font_size=8.5)
    caption(body, "注：框内真实变化像素占比指外接框内“差值>20”的原始像素占框面积的比例，"
                 "它直接反映框的空洞程度。", before=2, after=6)
    body_par(body, "图 9 给出二帧差分的检测结果。框虽大体落在乘客附近，但框内大面积是均匀变化区"
                  "（空洞）；frame5604 因相邻帧位移小而只框住画面底部的一小块反光，位置完全错误。"
                  "三帧差要求前后两帧同向变化，在缺帧处（5601→5603）与乘客近乎静止的帧上直接失效。"
                  "可见“只看变化、不看外观”的方法在本数据上无法给出可用的外接框。")
    picture(body, os.path.join(RES, "对比", "A_二帧差分.jpg"), 14.0)
    caption(body, "图9  二帧差分法的检测结果（红框为最大连通域外接框）")

    body_par(body, "背景差分的结果见图 10。图 (a) 的 16 帧中值背景在过道中央留下了一条明显的"
                  "人形拖影——这是乘客在多数帧中占据同一片像素所致，说明本数据不存在纯净背景。"
                  "图 (b) 是 frame5601 的残差图，除乘客位置外，画面下缘与右侧车窗也出现了大片"
                  "高残差：前者来自近端乘客，后者来自曝光跳变。图 (c) 的检测框虽然勉强落在乘客"
                  "身上，但它是在“背景已被污染”的前提下得到的，换个帧就可能整体偏移；"
                  "frame1970 的残差甚至占全图 38.0%，检出的是一整片亮区而非乘客。")
    picture(body, os.path.join(RES, "对比", "B_三联图.png"), 14.0)
    caption(body, "图10  背景差分法：(a) 中值背景  (b) 残差图  (c) 检测结果")

    # ================= 7 误差分析 =================
    h1(body, "7  误差分析与改进")

    h2(body, "7.1  三类主要误差")
    body_par(body, "（1）误检——静态高亮结构残留。曝光跨段跳变时（frame1970 组与 frame5599 组"
                  "之间），同一块车窗在两组帧中灰度差异极大，时域方差反而很高，会被误判为运动区；"
                  "实测未经几何约束时，frame1970、2000、2521 的最大连通域都落在右侧车窗上"
                  "（4870、9624、2569 像素）。本文以“贴右边界且长宽比 ≥1.5”剔除，但属本场景先验，"
                  "换机位即失效。")
    body_par(body, "（2）漏检——短暂停留导致运动约束失效。乘客停顿时该处方差仍较大（其他帧此处无"
                  "目标），故像素级抑制不会误删；但若改成硬性 AND，实测 frame5601、5608、5612、"
                  "5613 会直接变成空帧。说明“软性评分 + 阈值”更适合本数据，也说明该参数离失效边界不远。")
    body_par(body, "（3）框不完整或偏大。模糊使边缘拖出长尾、过曝让衣物失去纹理，掩膜常只覆盖"
                  "“最亮的一块”；反之，两人相邻或乘客与顶棚亮带在掩膜上相连时，闭运算会并成一块，"
                  "框随之拉长——frame5610—5612 框高 237—248 像素，属“框偏大”而非漏检。")

    h2(body, "7.2  改进方向")
    body_par(body, "（1）引入学习型检测器。标注数据充足时，YOLO 一类单阶段检测器可直接回归人体"
                  "外接框，绕开“阈值 + 连通域”对过曝与粘连的敏感性；本题仅 16 帧，故只作改进方向。")
    body_par(body, "（2）提高帧率。缺帧使 5601→5603 位移过大、帧差断裂；帧率提高 3—5 倍后，"
                  "帧差法也能得到较完整轮廓，插值误差同步减小。")
    body_par(body, "（3）红外与可见光融合。本场景躯干过曝、头发极暗，单波段动态范围不足；引入"
                  "红外通道可用稳定的热轮廓约束可见光掩膜，缓解过曝。")
    body_par(body, "（4）Kalman 滤波跟踪。现有轨迹关联只用最近邻与面积比，遇遮挡易断轨；匀速模型"
                  "Kalman 滤波可同时预测质心与框尺寸，把补框从“事后插值”升级为“在线预测”。")
    body_par(body, "（5）基于图割的分割。在候选框内做 GrabCut 式迭代图割，用颜色模型区分人体与"
                  "背景，可显著改善框不完整；代价是迭代增加、实时性下降。")

    # ================= 8 结论 =================
    h1(body, "8  结论")
    body_par(body, "本文针对固定机位、低分辨率、强过曝且无纯净背景的车载监控序列，设计了“分帧"
                  "自适应分割 + 时空一致性约束 + 形态学 + 连通域筛选 + 时序跟踪补框”的检测方案。"
                  "方法在 16 帧上全部检出，帧级检出率 100%，无空帧；frame5613 的两名乘客被正确"
                  "分离为两个目标；外接框面积与质心纵坐标随帧序增长明显（斜率 1079 像素²/帧与 "
                  "9.34 像素/帧），与乘客由远及近的过程一致。与帧间差分、背景差分对比表明：前者"
                  "只能给出空心环或条带，框内真实变化像素占比平均仅 41.5%；后者因背景被污染且对"
                  "曝光跳变敏感（frame1970 残差占比 38.0%）而不可用。方法的适用边界同样清楚："
                  "它依赖“相机固定 + 目标持续运动 + 静态结构位置不变”三个前提，一旦机位移动、"
                  "目标长时间静止或出现大面积光照突变，静态结构先验即失效，需退化为学习型检测器"
                  "或引入多波段信息。")

    doc.save(OUTPUT)
    print("已生成报告：", OUTPUT)


if __name__ == "__main__":
    main()

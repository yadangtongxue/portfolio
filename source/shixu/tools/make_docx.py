"""生成《时序》设计书 docx：以封面模板为基底，续写正文。"""
import os
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH as AL, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = r".\design\封面模板.docx"
SHOTS = os.path.join(ROOT, "docs", "shots")
OUT = os.path.join(ROOT, "docs", "时序-跨模态出版案例设计书.docx")

SONG, HEI, KAI, MONO, EN = "宋体", "黑体", "楷体", "Consolas", "Times New Roman"


# ---------------------------------------------------------------- 基础工具
def set_font(run, cn=SONG, size=12, bold=False, color=None, en=EN):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.append(rf)
    rf.set(qn("w:ascii"), en)
    rf.set(qn("w:hAnsi"), en)
    rf.set(qn("w:eastAsia"), cn)
    if color:
        run.font.color.rgb = RGBColor(*color)


def body(text, first_indent=True, size=12, space_after=6, line=1.5, align=AL.JUSTIFY):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = line
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(0)
    if first_indent:
        pf.first_line_indent = Pt(size * 2)
    p.alignment = align
    set_font(p.add_run(text), SONG, size)
    return p


def h1(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(16)
    pf.space_after = Pt(10)
    pf.line_spacing = 1.4
    p.alignment = AL.LEFT
    set_font(p.add_run(text), HEI, 16, bold=True)
    return p


def h2(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(12)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.4
    set_font(p.add_run(text), HEI, 13.5, bold=True)
    return p


def h3(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(8)
    pf.space_after = Pt(4)
    pf.line_spacing = 1.4
    set_font(p.add_run(text), HEI, 12, bold=True)
    return p


def figure(name, caption, width_cm=14.9):
    p = doc.add_paragraph()
    p.alignment = AL.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.keep_together = True
    p.add_run().add_picture(os.path.join(SHOTS, name + ".png"), width=Cm(width_cm))
    c = doc.add_paragraph()
    c.alignment = AL.CENTER
    c.paragraph_format.space_after = Pt(10)
    set_font(c.add_run(caption), KAI, 10.5, color=(0x44, 0x40, 0x39))


def table_caption(text):
    c = doc.add_paragraph()
    c.alignment = AL.CENTER
    c.paragraph_format.space_before = Pt(8)
    c.paragraph_format.space_after = Pt(3)
    c.paragraph_format.keep_with_next = True
    set_font(c.add_run(text), HEI, 10.5)


def _border(el, edge, sz=12):
    b = OxmlElement(f"w:{edge}")
    b.set(qn("w:val"), "single")
    b.set(qn("w:sz"), str(sz))
    b.set(qn("w:space"), "0")
    b.set(qn("w:color"), "000000")
    el.append(b)


def three_line(headers, rows, widths=None, font_size=9.5, left_cols=(0,)):
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    tblPr = tbl._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    _border(borders, "top", 12)
    _border(borders, "bottom", 12)
    for edge in ("left", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "none")
        e.set(qn("w:sz"), "0")
        borders.append(e)
    tblPr.append(borders)

    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)
    if widths:
        tblW = OxmlElement("w:tblW")
        tblW.set(qn("w:type"), "dxa")
        tblW.set(qn("w:w"), str(int(sum(widths) * 567)))
        tblPr.append(tblW)

    def fill(cell, text, bold, align):
        cell.text = ""
        para = cell.paragraphs[0]
        para.alignment = align
        para.paragraph_format.space_before = Pt(3)
        para.paragraph_format.space_after = Pt(3)
        para.paragraph_format.line_spacing = 1.12
        para.paragraph_format.keep_with_next = True
        set_font(para.add_run(str(text)), HEI if bold else SONG, font_size, bold=bold)

    hdr = tbl.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))
    trPr.append(OxmlElement("w:tblHeader"))
    for i, h in enumerate(headers):
        fill(hdr.cells[i], h, True, AL.CENTER)
        tcPr = hdr.cells[i]._tc.get_or_add_tcPr()
        tcB = OxmlElement("w:tcBorders")
        _border(tcB, "bottom", 6)
        tcPr.append(tcB)

    for row in rows:
        r = tbl.add_row()
        r._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for i, val in enumerate(row):
            fill(r.cells[i], val, False, AL.LEFT if i in left_cols else AL.CENTER)

    # 最后一行取消 keep_with_next，避免把表格拽到下一页
    for para in tbl.rows[-1].cells[0].paragraphs + tbl.rows[-1].cells[-1].paragraphs:
        para.paragraph_format.keep_with_next = False

    if widths:
        for i, w in enumerate(widths):
            tbl.columns[i].width = Cm(w)
            for cell in tbl.columns[i].cells:
                cell.width = Cm(w)
    return tbl


def code_block(lines, size=9.5):
    for ln in lines:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing = 1.15
        pf.space_after = Pt(0)
        pf.left_indent = Cm(0.8)
        set_font(p.add_run(ln if ln else " "), MONO, size)


def caption_note(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.left_indent = Cm(0.8)
    set_font(p.add_run(text), KAI, 9.5, color=(0x6B, 0x64, 0x59))


def page_break():
    doc.add_page_break()


# ---------------------------------------------------------------- 封面填充
def fill_cover(p, text):
    if not p.runs:
        set_font(p.add_run(text), KAI, 15)
        return
    p.runs[0].text = text
    for r in p.runs[1:]:
        r.text = ""


doc = Document(TEMPLATE)

# 删除表格之后的空段落，否则会多出一整页空白
body_el = doc.element.body
node = doc.tables[0]._tbl.getnext()
while node is not None:
    nxt = node.getnext()
    if node.tag == qn("w:p"):
        txt = "".join(t.text or "" for t in node.iter(qn("w:t"))).strip()
        if not txt and not node.findall(".//" + qn("a:blip")):
            body_el.remove(node)
    node = nxt

# 六个信息行统一为「标签 + 制表位 + 值」，保证纵向对齐
INFO = [
    ("方向：", "跨模态出版", 15),
    ("编号：", "—", 15),
    ("论文题目：", "《时序》：二十四节气跨模态出版平台", 13.5),
    ("学生姓名：", "王舒畅", 15),
    ("专业﹑学号：", "计算机技术　xxxxxxx", 15),
    ("学院：", "出版学院", 15),
]


def rebuild(par, label, value, size):
    for r in list(par.runs):
        r._element.getparent().remove(r._element)
    pf = par.paragraph_format
    pf.first_line_indent = Cm(0)
    pf.left_indent = Cm(1.0)
    pf.tab_stops.add_tab_stop(Cm(6.3))
    set_font(par.add_run(label), KAI, size, bold=True)
    set_font(par.add_run(chr(9)), KAI, size, bold=True)
    set_font(par.add_run(value), KAI, size, bold=True)


for par in doc.paragraphs:
    for label, value, size in INFO:
        if par.text.strip().startswith(label):
            rebuild(par, label, value, size)
            break

# ---------------------------------------------------------------- 正文节
body_sec = doc.add_section(WD_SECTION.NEW_PAGE)
body_sec.page_width, body_sec.page_height = Cm(21), Cm(29.7)
body_sec.left_margin = body_sec.right_margin = Cm(3.0)
body_sec.top_margin = Cm(2.54)
body_sec.bottom_margin = Cm(2.4)

# 页码从 1 重新开始
sectPr = body_sec._sectPr
pg = OxmlElement("w:pgNumType")
pg.set(qn("w:start"), "1")
sectPr.append(pg)

body_sec.footer.is_linked_to_previous = False
fp = body_sec.footer.paragraphs[0]
fp.alignment = AL.CENTER
run = fp.add_run()
fld = OxmlElement("w:fldChar"); fld.set(qn("w:fldCharType"), "begin")
instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = "PAGE"
fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "end")
run._r.append(fld); run._r.append(instr); run._r.append(fld2)
set_font(run, SONG, 10.5)

# ---------------------------------------------------------------- 标题与摘要
title = doc.add_paragraph()
title.alignment = AL.CENTER
title.paragraph_format.space_before = Pt(6)
title.paragraph_format.space_after = Pt(4)
set_font(title.add_run("《时序》：二十四节气跨模态出版平台的设计与实现"), HEI, 18, bold=True)

sub = doc.add_paragraph()
sub.alignment = AL.CENTER
sub.paragraph_format.space_after = Pt(18)
set_font(sub.add_run("王舒畅　计算机技术　出版学院"), KAI, 11, color=(0x44, 0x40, 0x39))

h2("摘　要")
body("本设计以二十四节气为内容母题，设计并实现了一个名为「时序」的跨模态出版原型平台。"
     "平台先把节气知识拆解为释文、物候、诗词、气候与色彩等可独立出版的内容单元，"
     "再用「文、图、声、数、网」五种模态重新组织：文本负责陈述，SVG 轮盘与 Canvas 知识星图负责呈现结构，"
     "Web Audio 实时合成的五声音阶负责听觉，二十四节气气候序列负责数据佐证，"
     "游戏化的闯关与印章负责把阅读行为转化为可累积的收集进度。"
     "系统采用 FastAPI＋SQLite 的四层后端架构与原生 ES Modules 的轻量前端，"
     "同源部署、一条命令启动，共实现 16 个接口、8 张数据表与 7 个前端视图，代码约 3400 行。"
     "本文依次说明选题背景、功能构成、设计步骤与系统实现效果。")
kw = doc.add_paragraph()
kw.paragraph_format.space_after = Pt(6)
kw.paragraph_format.line_spacing = 1.5
set_font(kw.add_run("关键词："), HEI, 12, bold=True)
set_font(kw.add_run("跨模态出版；二十四节气；知识可视化；出版游戏化；知识服务；FastAPI"), SONG, 12)

# ---------------------------------------------------------------- 一
h1("一、意义与背景")

h2("1.1　跨模态出版：从「换载体」到「换模态」")
body("出版的本质是对内容的选择、组织与呈现。在传统出版中，内容与载体高度绑定，一本书的形态由纸张与开本决定。"
     "数字出版完成了第一次解耦：同一份内容可以以电子书、网页、数据库、音频等形态分发。"
     "但多数实践仍停留在「同一段文字的多载体复制」，模态之间没有真正发生关系。")
body("跨模态出版要更进一步：它要求在文本、图像、声音、数据与交互等不同符号系统之间建立语义映射，"
     "使读者可以从任意一种模态进入内容，并在模态之间迁移而不丢失上下文。"
     "麦克卢汉「媒介即讯息」提示我们，承载形式本身参与意义的建构；"
     "跨媒体叙事（transmedia storytelling）则说明，内容可以分散在多个媒介上，仍构成一个整体。"
     "对出版从业者而言，这意味着内容必须被结构化到「可以被不同模态分别调用」的粒度——这也是本案例的技术出发点。")

h2("1.2　为什么选择二十四节气")
body("第一，它的知识密度高而层次清晰。二十四节气向下辖七十二候（每候五日），再叠加农事、习俗、养生、诗词与色彩，"
     "构成一个层级分明、体量可控的知识体系，既足以支撑一个完整的出版产品，也不至于让个人项目失控。")
body("第二，它本质上是「时间知识」，天然适合可视化。节气的物理定义是太阳黄经每 15° 一个刻度，"
     "这决定了它具备圆周结构与严格的序列关系，用轮盘与星图表达比线性目录更贴合其本义。")
body("第三，现有节气产品多为「日历式」呈现：一张插画配一段文案，缺少检索、关联与参与感。"
     "把节气做成可检索、可探索、可收集的出版物，正好可以检验跨模态组织的可行性。"
     "此外，设计期间（2026 年 11 月上旬）正处霜降与立冬之交，平台的「今日节气」可以在开发过程中被即时验证。")

h2("1.3　设计目标与边界")
body("本案例设定三个目标：其一，一条内容五种出口，模态之间可以互链跳转；"
     "其二，结构清晰可扩展，新增一个节气只需追加一条 JSON 记录，不改动业务代码；"
     "其三，视觉统一，能被当作「一本出版物」整体感知，而不是若干页面的拼贴。")
body("边界同样明确：内容规模限定为 24 个节气、72 条物候、24 首诗词与 120 道题目；"
     "不引入第三方图片与音频素材，所有图形由 SVG/Canvas 绘制、声音由 Web Audio 实时合成，以避免版权与体积问题；"
     "用户体系采用轻量访客制，不涉及真实账号、支付与内容审核。")

# ---------------------------------------------------------------- 二
h1("二、功能介绍")

h2("2.1　使用场景")
body("平台面向三类使用情境，功能设计围绕它们展开。")
table_caption("表 1　三类使用场景与对应功能")
three_line(
    ["场景", "典型行为", "支撑功能"],
    [
        ["泛读者", "打开首页看今日节气与倒计时，点进详情读释文、听音景", "今日节气卡、节气详情、音景播放"],
        ["学习者", "用检索与问答定位知识点，用星图理解节气间的时序关系", "全文检索、规则问答、知识星图"],
        ["收藏型用户", "通过闯关答题逐步点亮印章，用积分与称号获得进度反馈", "答题闯关、印章墙、等级与打卡"],
    ],
    widths=[2.8, 7.0, 5.1],
)

h2("2.2　功能地图")
body("系统划分为五个模块，共 16 个接口。模块之间通过共享的领域服务通信，而不是彼此直接调用。")
table_caption("表 2　功能模块与接口对应")
three_line(
    ["模块", "主要功能", "对应接口"],
    [
        ["节气内容", "列表、今日节气与倒计时、详情（三候、气候、邻接、模态清单）", "/terms、/terms/today、/terms/{id}"],
        ["知识可视化", "知识星图数据、平台数据总览与气候序列", "/graph、/stats/overview"],
        ["知识服务", "跨模态检索、规则问答、个性化推荐", "/search、/qa、/recommend"],
        ["出版游戏化", "组卷（5 题）、判分与积分印章结算", "/quiz/start、/quiz/submit"],
        ["个人中心", "档案与印章墙、每日打卡、笔记读写", "/users/profile、/users/{uid}/profile、/users/checkin、/users/{uid}/notes、/users/notes"],
    ],
    widths=[2.4, 7.6, 4.9], left_cols=(0, 1),
)

h2("2.3　出版知识可视化")
body("可视化的目标不是「画得好看」，而是把文本中隐含的结构显性化。平台做了四件事："
     "节气轮盘把 24 个节气还原为黄经刻度上的 24 段圆弧，段色即节气传统色，二分二至以菱形标记；"
     "知识星图把节气、四季与时序关系组织成一张可交互的网络，外环相生、内圈归属；"
     "气候序列用气温折线叠加降水柱，让「小暑大暑最热、芒种雨水最多」这类判断有据可依；"
     "物候时间轴把 15 天再切成三个五日，呈现七十二候的细颗粒。")

h2("2.4　出版知识服务")
body("知识服务是「让读者问得出、找得到」。全文检索同时覆盖二十四节气的释文、习俗、农事、养生与诗词，"
     "以及七十二候条目，结果按类型聚合；规则问答在检索之上多走一步，识别提问中的节气实体与意图，"
     "直接给出自然语言答复并附知识卡片；个性化推荐按「时序距离、是否已收集、是否同季」三项加权排序；"
     "个人签册允许读者在任意节气页写下笔记，汇入个人页面并计入积分。")

h2("2.5　出版游戏化")
body("游戏化解决的是「读完之后的留存」。平台以「藏印」为主线：每轮闯关 5 题，题型包含物候辨识、诗词归属、"
     "时序判断、习俗辨识与色彩辨识；答对一题得 12 分，全对额外 30 分；答对某节气的题目即点亮该节气的印章，"
     "24 枚集齐即为「时序掌印人」。积分对应六级称号，另有每日打卡累积连签。"
     "印章采用朱红篆刻样式，未收集时为浅色轮廓，收集后整枚落红，使进度本身成为视觉反馈。")

h2("2.6　跨模态矩阵")
body("下表把每一种模态拆到「具体内容、技术实现、出现位置」三个维度，用以说明同一条内容如何在模态间流转。")
table_caption("表 3　五种模态的分工与实现")
three_line(
    ["模态", "承载内容", "技术实现", "出现位置"],
    [
        ["文", "释文、习俗、农事、养生、诗词", "结构化文本 + 模板渲染", "节气详情、问答卡片"],
        ["图", "节气色彩、轮盘、水墨插画、印章", "内联 SVG，参数化生成", "首页、图鉴、详情、印章墙"],
        ["声", "五声音阶音景", "Web Audio 实时合成，无音频文件", "节气详情"],
        ["数", "气温与降水序列、积分与进度", "Canvas 绘图 + 数据接口", "首页、详情、个人中心"],
        ["网", "节气—四季—时序的关系结构", "OpenAPI 描述的图数据 + Canvas 布局", "知识星图"],
    ],
    widths=[1.4, 4.6, 4.6, 4.3], left_cols=(0, 1),
)

# ---------------------------------------------------------------- 三
h1("三、设计步骤")

h2("3.1　总体架构")
body("系统采用四层架构加数据层，依赖方向自上而下单向传递：表现层只与接口层通信，"
     "接口层只做参数校验与响应封装，业务规则集中在服务层，SQL 语句只出现在仓储层。"
     "这样划分的直接好处是：接口可以随需求演进而不动业务，业务规则可以被问答、推荐、判分三处复用，"
     "将来若把 SQLite 换成 PostgreSQL，只需替换仓储层的实现。")
figure("fig01-arch", "图 1　时序平台总体架构")
body("在部署形态上，前端静态资源与 API 挂在同一个进程的同一端口：根路径挂载 frontend 目录，"
     "接口统一以 /api 为前缀。这消除了跨域配置与反向代理，使「一条命令跑通前后端」成为可能，"
     "也符合本案例「可直接交付、评审可直接运行」的诉求。", first_indent=True)

h2("3.2　内容建模")
body("先定实体，再定接口。节气是主表，物候、气候以节气 id 外键关联；题库、用户、印章、笔记、答题流水各自独立。"
     "共 8 张表，均可由首次启动时的建表语句与种子数据自动生成。")
table_caption("表 4　主要数据表设计")
three_line(
    ["表名", "关键字段", "用途"],
    [
        ["terms", "id、name、season、longitude、color_hex、summary、custom、farming、wellness、poem", "节气主表，24 条"],
        ["phenology", "term_id、phase、name、description", "三候，72 条"],
        ["climate", "term_id、temp、precip", "气候均值，用于数据模态"],
        ["quiz", "term_id、kind、question、options、answer、explain", "题库，由条目自动派生 120 道"],
        ["users", "uid、nickname、points、streak、last_checkin", "访客档案与积分"],
        ["medals", "uid、term_id、earned_at", "印章收集记录"],
        ["notes", "uid、term_id、content、created_at", "阅读笔记（个人签册）"],
        ["quiz_logs", "uid、score、total、created_at", "答题流水，用于后续统计"],
    ],
    widths=[2.2, 8.5, 4.2], left_cols=(0, 1),
)
body("两处设计值得一提。其一是色彩：为 24 个节气各配一枚中国传统色（立春芽色、小暑缃色、霜降暮山紫、大寒玄色），"
     "色相沿四季连续过渡，使「色彩」本身成为一条贯穿全站的检索线索——轮盘、卡片、印章、按钮都取同一色值。"
     "其二是题库：120 道题并非手工撰写，而是由结构化条目按五种模板自动派生，例如取某节气的二候名作为正确项、"
     "从其他节气抽取三候名作为干扰项。这样既保证了题量，也保证题目永远不会与正文内容脱节。")

h2("3.3　后端设计")
h3("3.3.1　目录与职责")
code_block([
    "backend/",
    "|-- app/",
    "|   |-- main.py            应用装配、静态挂载、MIME 修正",
    "|   |-- core/              配置常量、SQLite 建表与播种",
    "|   |-- api/__init__.py    16 个路由，按能力域分节",
    "|   |-- services/          term / knowledge / quiz / user 四个领域服务",
    "|   |-- repositories/      三个仓储类，只写 SQL",
    "|   |-- schemas/           Pydantic 请求模型",
    "|   `-- data/terms.json    24 节气种子数据",
    "`-- run.py                启动脚本（含端口与地址提示）",
])
caption_note("注：路由层不含业务判断，服务层不出现 HTTP 概念，仓储层不出现业务规则。")

h3("3.3.2　接口设计")
body("16 个接口按能力域分为六组，全部在 OpenAPI 中声明摘要与标签，前端另设「接口文档」页直接读取 /openapi.json 渲染，"
     "保证文档与实现同源。请求体全部使用 Pydantic 模型，字段长度约束写在类型里，非法输入由框架直接拦截并返回 422。")
table_caption("表 5　接口分组摘要")
three_line(
    ["能力域", "接口数", "说明"],
    [
        ["节气内容", "3", "列表 / 今日 / 详情，详情含三候、气候、邻接与模态清单"],
        ["知识可视化", "2", "星图语义（节点与边）、平台统计与气候序列"],
        ["知识服务", "3", "检索、问答、推荐"],
        ["出版游戏化", "2", "组卷（出场即剥离答案）、提交结算"],
        ["个人中心", "5", "档案、印章墙、打卡、笔记列表、新增笔记"],
        ["系统", "1", "平台元信息（名称、模块、模态）"],
    ],
    widths=[3.0, 2.0, 9.9],
)

h3("3.3.3　规则问答的实现")
body("问答不做大模型调用，而是「实体识别＋意图槽位匹配＋模板合成」三步，目的是在不引入外部依赖的前提下，"
     "把结构化知识组织成可读答复。第一步识别节气实体：先直接匹配 24 个节气名；若无，则用诗句分句、"
     "习俗词与物候名反查所属节气——这可解决「「露从今夜白」写的是哪个节气」这类不含节气名的提问。"
     "第二步用关键词表定位意图，共 8 类：习俗、农事、养生、诗词、物候、气候、色彩、时序。"
     "第三步按意图抽取字段并合成答复；若无实体命中，则退化为全文检索，返回按类型聚合的结果。")
code_block([
    "def ask(question):",
    "    term   = find_term(question)        # 节气名 → 诗句分句 → 习俗词 → 物候名",
    "    intent = detect_intent(question)    # 8 类关键词表",
    "    if term is None and is_time_question(question):",
    "        term = today_term()             # 「今天/现在」走时令意图",
    "    if term and intent == 'neighbor':",
    "        return sequence_answer(term)    # 前后节气与黄经",
    "    if term:",
    "        return pack(term, card_of(term, intent or 'summary'))",
    "    return search_fallback(question)    # 兜底：全文检索分组",
])

h3("3.3.4　推荐打分")
body("推荐不追热度，因为节气是时序知识，「邻近」比「流行」更有意义。打分公式为："
     "得分 = 1.2×max(0, 6−时序距离) + 2.0×（未收集）+ 1.5×（与今日同季）。"
     "三项权重分别对应「时效性」「收集激励」与「主题一致性」，取前三名返回，并附上一句推荐理由。")

h3("3.3.5　判分与印章")
body("组卷接口在返回题目时即剥离 answer 与 explain 字段，避免前端直接查看答案；"
     "提交时由服务端比对选项、计算积分、写入答题流水，并在同一事务内为答对题目的节气发放印章，"
     "最后返回新的等级进度。前端只负责渲染，不参与任何计分逻辑。")

h2("3.4　前端设计")
h3("3.4.1　设计语言")
body("整体基调取「宣纸＋墨线＋节气色」：底色 #F7F4ED，正文墨色 #1C1B19，节气色作为页面内唯一强调色，"
     "并通过 CSS 变量在切换页面时整体换色；标题用宋体、装饰文字用楷体、控件与数字用无衬线体；"
     "分隔只用 1px 发丝线，圆角控制在 2–4px，尽量保留纸面的硬边感。"
     "这样处理的目的是让 24 个页面虽然各自换色，仍能被识别为同一本书。")

h3("3.4.2　轮盘的几何")
body("轮盘用极坐标直接计算：第 i 个节气的中心角为 −90°＋i×15°，内外半径为 158 与 200，"
     "段与段之间留 1.8° 间隙形成 24 道「纸缝」；二分二至在四个斜向加菱形标记；"
     "中心圆显示当前节气名与太阳黄经，使轮盘本身即导航：点击任一段即可进入该节气。"
     "整个轮盘由 24 个 path 与 72 根刻度线组成，无图片资源。")

h3("3.4.3　路由与视图")
body("前端不使用框架，采用哈希路由加视图模块：每个页面导出一个 render(el, params) 函数，由 app.js 统一调度。"
     "好处是没有构建步骤，静态托管即可运行，调试时改完刷新即见；代价是首屏依赖 JavaScript 渲染，"
     "对搜索引擎不友好——本案例为演示用途，可接受这一取舍。")

h3("3.4.4　声音的合成")
body("音景不采样任何音频，而是按季节取五声音阶的根音（春 D、夏 E、秋 A、冬 B），"
     "以正弦波叠一层三角波二次谐波，配 2.4 秒指数衰减包络，每 560 毫秒触发一次，"
     "音高在上行三度内随机游走，形成疏密交替的呼吸感。播放时页面右侧的 14 根竖条随触发跳动，"
     "把「声音」也转译成可见的图形。")

h2("3.5　前后端联调")
body("联调阶段解决了三个具体问题，记录如下。第一，Windows 注册表把 .css 映射为 application/x-css，"
     "Chrome 按 MIME 严格校验后拒绝应用样式表，页面因此完全没有样式；解决办法是在应用启动时用 "
     "mimetypes.add_type 显式声明 text/css 与 application/javascript。第二，提交答题时前端漏传 uid，"
     "后端返回 422；定位为重构函数签名时参数丢失，补充参数后修复，并在前端加了 try/catch 以便把错误显示给用户，"
     "而不是静默失败。第三，个人档案接口最初走了内存缓存，导致「交完卷印章墙不刷新」，"
     "改为静态内容缓存、个人数据不缓存后恢复正常。")
body("这三个问题都不在「设计」层面，却决定了系统是否真的能跑通。把它们写进设计书，"
     "是因为跨模态出版的工程量往往就消耗在这些细节上。")

h2("3.6　开发步骤")
table_caption("表 6　开发步骤与阶段产出")
three_line(
    ["步骤", "主要工作", "产出"],
    [
        ["① 选题与内容整理", "确定母题；整理 24 节气释文、习俗、农事、养生、诗词与五色", "terms.json（24 条）"],
        ["② 数据建模与种子", "设计 8 张表；编写建表与播种脚本；按模板派生题库", "shixu.db（120 题）"],
        ["③ 后端四层", "仓储 → 服务 → 接口；问答、推荐、判分三条业务链", "16 个接口 + OpenAPI"],
        ["④ 前端设计系统", "定色板、字阶、栅格；实现轮盘、星图、气候图三个可视化组件", "main.css + 组件"],
        ["⑤ 七个视图", "首页、图鉴、详情、星图、闯关、问学、接口文档", "前端页面"],
        ["⑥ 联调与文档", "同源部署、联调修缺陷、批量截图、撰写设计书", "本文档"],
    ],
    widths=[3.4, 8.2, 3.3],
)

# ---------------------------------------------------------------- 四
h1("四、系统展示")
body("本章按用户实际路径展示系统：从首页进入，经图鉴与详情，到星图、闯关与问学，最后是接口文档。"
     "所有截图均取自本地运行的真实页面（1440 像素宽视口，2 倍像素密度），未做视觉修饰。")

h2("4.1　运行方式")
body("项目根目录下有 backend 与 frontend 两个子目录，前端为纯静态资源，由后端同源提供。运行只需三步：")
code_block([
    "cd backend",
    "pip install -r requirements.txt",
    "python run.py            # 默认 8000 端口，可传入其它端口号",
    "",
    "→ 前台页面  http://127.0.0.1:8000/",
    "→ 接口文档  http://127.0.0.1:8000/docs",
])
body("首次启动会自动建表并写入种子数据（24 节气、72 候、120 题），无需手动导入。"
     "如需重置演示账号，可执行 tools/reset_demo.py。")

h2("4.2　首页：一屏之内交代三件事")
body("首页承担「这是什么、现在是什么时节、能做什么」三个问题。左侧是主张与三个数字，右侧是当日节气在轮盘上的位置；"
     "向下依次是今日节气卡、三大能力入口与数据总览。轮盘的当前段以实色高亮，其余段保持 20% 透明，"
     "一眼可见「此刻在一年中的位置」。首页没有轮播与自动播放，只用一次「今日」的确定性把读者带入时序——"
     "这也是纸质出版物的做法：先给出位置，再展开内容。")
figure("fig02-hero", "图 2　首页首屏：主张、轮盘与数据")
figure("fig03-today", "图 3　今日节气卡：节气、倒计时与三候")
body("今日卡片把「霜降」的释文、距立冬的天数与三候并置。三候只列名称，释义留给详情页，"
     "避免首页信息过载；这是出版编辑中「分层披露」的常见手法。")
figure("fig04-entries", "图 4　三大能力入口：可视化、知识服务、游戏化")
figure("fig05-data", "图 5　数据总览与二十四节气气候序列")

h2("4.3　节气图鉴")
body("图鉴是「目录页」。24 张卡片按四季筛选，每张卡片含一幅由节气色生成的水墨插画、名称、日期区间、黄经、"
     "两行释文与色卡名称。插画不使用位图，而是由节气序号决定日轮位置与山形，因此同一节气每次渲染完全一致。")
figure("fig06-atlas", "图 6　节气图鉴：四季筛选与卡片网格")

h2("4.4　节气详情：五种模态同屏")
body("详情页是跨模态的核心。左栏是文与诗：释文、习俗、农事、养生四段，加一首节气诗与可写笔记的签册入口；"
     "右栏自上而下依次是三候时间轴、气候数据、音景播放器、模态清单与四时坐标。"
     "同一屏内，读者可以读一段文字、看一眼数据、听一段声音、再跳到相邻节气，模态之间不打断阅读。")
figure("fig07-term-head", "图 7　节气详情：标题区与文本模态")
figure("fig08-term-body", "图 8　节气详情：诗词、签册、同季延伸与右栏多模态组件")
body("右栏的「四时坐标」把 24 个节气压缩成四行可点的条目，当前节气以实色标出，使任意位置都能横向跳转。"
     "这是对「线性翻页」的一点修正：出版物的目录不必只有一种形态。")

h2("4.5　知识星图")
body("星图把 24 个节气放在外环，按序相生；四季作为枢纽居于内圈，用辐条连接各自属下的六个节气；"
     "四季色带以弧段形式铺在节点内侧，使「春生、夏长、秋收、冬藏」的分区一目了然。"
     "悬停显示名称，点击进入详情。当前节气额外加一圈光环，与首页轮盘形成呼应。")
figure("fig09-graph", "图 9　知识星图：24 节气成环、四季辐条与季节色带")

h2("4.6　闯关藏印")
body("闯关页以「个人档案—印章墙—答题面板」三段式组织。档案条给出称号、印章进度与连签；"
     "印章墙 24 枚，未收集为浅色轮廓，收集后整枚落朱；答题面板每轮 5 题，选项点击后短暂停留即进入下一题。")
figure("fig10-profile", "图 10　个人档案：称号、积分、印章进度与打卡")
figure("fig11-seals", "图 11　印章墙：已收集 13 枚，朱红篆刻样式")
figure("fig12-quiz", "图 12　答题闯关：题型、进度与选项")
figure("fig13-result", "图 13　单轮结算：得分、积分、称号与新收集印章")
body("结算后印章墙、积分与称号同步刷新。图 13 中本轮得 2 分题、24 积分，累计 510 分，称号升至「通四时」，"
     "并新增 2 枚印章——这正是游戏化希望给出的即时反馈。")

h2("4.7　知识服务")
body("问学页把检索、问答、推荐与签册放在同一页面：上方是提问框与五个示例问法，中间是答复与知识卡片，"
     "下方是「为你推荐」与「我的签册」。答复区顶部标注命中的意图类型（如「习俗意图·命中」），"
     "使系统的判断过程对读者可见，而不是黑箱。")
body("检索是知识服务的入口级能力：一个关键词同时命中节气释文、七十二候与二十四首节气诗，"
     "结果按「节气条目 / 诗词条目」分组，并保留各条目的主题色，使检索列表仍然可辨其季。"
     "与通用搜索不同，这里的排序优先保证「同一节气的内容聚在一起」，因为读者要的往往不是一个字，而是一个时令的全貌。")
figure("fig14-ask", "图 14　知识问答：意图标注、答复与知识卡片", 13.2)
figure("fig15-search", "图 15　全文检索：结果按节气条目与诗词条目分组", 13.2)

h2("4.8　接口文档")
body("前端另设接口文档页，直接读取后端的 openapi.json 渲染，因此文档不会与实现脱节。"
     "页面顶部先交代三条架构约定（四层分工、显式数据契约、同源单进程），再按能力域列出全部接口；"
     "检索类接口标绿、写入类接口标红，读者不必先读代码就能判断一个接口是查询还是写入。")
figure("fig16-api", "图 16　接口文档：16 个接口按六个能力域分组")

h2("4.9　需求对照")
table_caption("表 7　四项要求与实现情况")
three_line(
    ["需求项", "实现情况"],
    [
        ["前端界面美观、协调", "统一纸墨色板与节气色变量；宋体标题＋无衬线控件；只用发丝线分隔；24 个节气色沿四季连续过渡，全站同源"],
        ["后端架构有逻辑性", "表现/接口/服务/仓储/数据五层单向依赖；业务规则集中于四个领域服务；SQL 只在仓储层出现"],
        ["前后端能够链接", "同源部署，前端经 /api 调用 16 个接口；列表、详情、星图、问答、推荐、判分、印章、笔记均为真实交互，无硬编码数据"],
        ["工作量适中", "后端约 1100 行、前端约 1560 行、样式 750 行；8 张表、120 道题、7 个视图，单人可独立完成"],
    ],
    widths=[4.2, 10.7], left_cols=(0, 1),
)

# ---------------------------------------------------------------- 五
h1("五、总结与不足")
body("本案例完成了一个可运行的跨模态出版原型：内容层面把节气拆成可独立调用的单元，"
     "模态层面用文、图、声、数、网五种方式重新组织，交互层面用游戏化与知识服务把「读完」延长为「用起来」。"
     "从工程角度看，四层架构让新增内容与新增接口都只影响局部；从设计角度看，统一的色板与排版使 24 个页面仍像一本书。")
body("不足同样明显。第一，内容规模仍是样本级，若扩展到地方性节气民俗，需要一个编辑后台与内容版本机制——"
     "而这恰恰是「出版」相对「开发」更核心的部分，本案例只做了内容的组织，没做内容的运营。"
     "第二，问答是规则式的，覆盖率取决于关键词表，遇到未登录词会退化为检索；后续可引入轻量语义检索。"
     "第三，用户体系没有鉴权，只适合演示。第四，音景是算法合成的，缺少田野录音的「地方性」，"
     "而声音模态真正的价值往往正在于这种地方性。")
body("可以继续的方向有三个：补一个最小可用的编辑后台，让内容可以增删改并留痕；"
     "在文本中标注图、声、数的锚点，把「模态互链」从页面级下沉到句子级；"
     "尝试导出 EPUB3 或有声书，检验这套跨模态结构能否反哺传统出版形态。")

h1("附录　交付物清单")
table_caption("表 8　交付物清单")
three_line(
    ["文件 / 目录", "说明"],
    [
        ["时序-跨模态出版案例设计书.docx", "本设计书，纸质版提交此文件"],
        ["backend/", "FastAPI 后端：app 五个子包 + run.py"],
        ["frontend/", "前端：index.html、main.css、js（7 视图 + 3 组件）"],
        ["docs/shots/", "设计书所用截图 16 张（2 倍像素密度）"],
        ["tools/", "截图采集、裁切、设计书生成脚本；reset_demo.py 可重置演示账号"],
        ["README.md", "运行说明与目录导览"],
        ["时序-案例源码.zip", "源码打包（不含虚拟环境）"],
    ],
    widths=[6.2, 8.7], left_cols=(0, 1),
)

doc.save(OUT)
print("saved:", OUT)

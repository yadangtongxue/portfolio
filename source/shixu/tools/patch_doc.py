"""一次性补丁：修正封面填充、关键词行、目录树。"""
import pathlib

NL = chr(10)
TAB = chr(9)
p = pathlib.Path(__file__).with_name("make_docx.py")
s = p.read_bytes().replace(b"\r\n", b"\n").decode("utf8")

start = s.index("for p in doc.paragraphs:" + NL + "    t = p.text")
end = s.index("# ---------------------------------------------------------------- 正文节")

new = '''# 删除表格之后的空段落，否则会多出一整页空白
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

'''
s = s[:start] + new + s[end:]

s = s.replace(
    'body("跨模态出版；二十四节气；知识可视化；出版游戏化；知识服务；FastAPI", first_indent=False)',
    '''kw = doc.add_paragraph()
kw.paragraph_format.space_after = Pt(6)
kw.paragraph_format.line_spacing = 1.5
set_font(kw.add_run("关键词："), HEI, 12, bold=True)
set_font(kw.add_run("跨模态出版；二十四节气；知识可视化；出版游戏化；知识服务；FastAPI"), SONG, 12)''')

t0 = s.index('code_block([' + NL + '    "backend/",')
t1 = s.index('caption_note("注：路由层')
new_tree = '''code_block([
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
'''
s = s[:t0] + new_tree + s[t1:]

p.write_text(s, encoding="utf8", newline="\n")
print("patched")

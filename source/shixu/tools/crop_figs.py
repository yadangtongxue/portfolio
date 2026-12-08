"""按区块坐标裁切插图，输出到 docs/shots/。"""
import tempfile
import os
from PIL import Image

SRC = os.path.join(tempfile.gettempdir(), "shots")
DST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "shots")
os.makedirs(DST, exist_ok=True)

# (输出名, 源文件, 左, 上, 右, 下) —— 坐标以 1440 宽的 CSS 像素给出
PLAN = [
    ("fig01-arch", "00-arch.png", None),
    ("fig02-hero", "01-home.png", (0, 0, 1440, 752)),
    ("fig03-today", "01-home.png", (0, 690, 1440, 1160)),
    ("fig04-entries", "01-home.png", (0, 1140, 1440, 1765)),
    ("fig05-data", "01-home.png", (0, 1735, 1440, 2495)),
    ("fig06-atlas", "02-atlas.png", (0, 232, 1440, 1148)),
    ("fig07-term-head", "03-term.png", (0, 0, 1440, 740)),
    ("fig08-term-body", "03-term.png", (0, 722, 1440, 1552)),
    ("fig09-graph", "04-graph.png", (0, 162, 1440, 938)),
    ("fig10-profile", "05-journey.png", (0, 0, 1440, 530)),
    ("fig11-seals", "05-journey.png", (0, 502, 1440, 1115)),
    ("fig12-quiz", "06-quiz.png", (292, 1112, 1148, 1648)),
    ("fig13-result", "07-quiz-result.png", (210, 1166, 1230, 1734)),
    ("fig14-ask", "08-ask.png", (0, 0, 1440, 804)),
    ("fig15-search", "09-search.png", (0, 0, 1440, 954)),
    ("fig16-api", "10-api.png", (0, 0, 1440, 1114)),
]

if __name__ == "__main__":
    for name, src, box in PLAN:
        im = Image.open(os.path.join(SRC, src))
        if box:
            l, t, r, b = [v * 2 for v in box]
            im = im.crop((l, t, r, b))
        im.save(os.path.join(DST, name + ".png"), optimize=True)
        print(f"  {name:18s} {im.size[0]}x{im.size[1]}")

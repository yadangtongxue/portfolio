"""采集页面截图与区块坐标，供设计书精确裁切插图。"""
import tempfile
import base64
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shoot  # noqa: E402

OUT = os.path.join(tempfile.gettempdir(), "shots")
RECTS = os.path.join(tempfile.gettempdir(), "rects.json")

MEASURE = """(() => {
  const box = (el) => { const r = el.getBoundingClientRect();
    return { y: Math.round(r.top + scrollY), h: Math.round(r.height) }; };
  const out = { page: document.documentElement.scrollHeight, blocks: [] };
  document.querySelectorAll('.hero, section, .detail-head, .detail-body, .nav-adj, .seal-wall, .quiz-shell, .graph-stage').forEach((el) => {
    const b = box(el);
    out.blocks.push({ cls: el.className.split(' ')[0], y: b.y, h: b.h });
  });
  return JSON.stringify(out);
})()"""

CASES = [
    ("01-home", "/#/"),
    ("02-atlas", "/#/atlas"),
    ("03-term", "/#/term/18"),
    ("04-graph", "/#/graph"),
    ("05-journey", "/#/journey?demo=1"),
    ("06-quiz", "/#/journey?demo=1&quiz=1"),
    ("08-ask", "/#/ask?q=" + "立春有什么习俗"),
    ("09-search", "/#/search?q=" + "霜"),
    ("10-api", "/#/api"),
]

if __name__ == "__main__":
    ws = shoot.launch()
    cdp = shoot.CDP(ws)
    cdp.send("Page.enable")
    cdp.send("Runtime.enable")
    rects = {}
    for name, url in CASES:
        cdp.send("Emulation.setDeviceMetricsOverride", width=1440, height=900,
                 deviceScaleFactor=2, mobile=False)
        time.sleep(0.2)
        cdp.send("Page.navigate", url=shoot.BASE + url)
        time.sleep(2.4)
        raw = cdp.js(MEASURE)
        rects[name] = json.loads(raw)
        h = min(max(rects[name]["page"], 800), 4300)
        cdp.send("Emulation.setDeviceMetricsOverride", width=1440, height=h,
                 deviceScaleFactor=2, mobile=False)
        time.sleep(0.6)
        r = cdp.send("Page.captureScreenshot", format="png", captureBeyondViewport=True)
        with open(os.path.join(OUT, name + ".png"), "wb") as f:
            f.write(base64.b64decode(r["data"]))
        print(f"  {name:12s} h={h}  blocks={len(rects[name]['blocks'])}")
    with open(RECTS, "w", encoding="utf-8") as f:
        json.dump(rects, f, ensure_ascii=False, indent=1)
    cdp.ws.close()
    subprocess.run(["taskkill", "/F", "/IM", "chrome.exe"], capture_output=True)
    print("rects ->", RECTS)

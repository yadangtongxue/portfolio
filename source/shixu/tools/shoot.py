"""用 Chrome DevTools Protocol 抓取各页面整页截图（供设计书使用）。

统一先写到系统临时目录，再由构建脚本拷贝到 docs/shots。
"""
import tempfile
import json
import os
import subprocess
import time
import urllib.request

import websocket

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUT = os.path.join(tempfile.gettempdir(), "shots")
PROFILE = os.path.join(tempfile.gettempdir(), "cdp_profile")
PORT = 9333
BASE = "http://127.0.0.1:8010"
WIDTH = 1440


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30)
        self.n = 0

    def send(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def js(self, expr):
        r = self.send("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        return r.get("result", {}).get("value")


def launch():
    os.makedirs(OUT, exist_ok=True)
    subprocess.run(["taskkill", "/F", "/IM", "chrome.exe"], capture_output=True)
    time.sleep(0.6)
    subprocess.Popen([
        CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
        f"--remote-debugging-port={PORT}", f"--user-data-dir={PROFILE}",
        f"--window-size={WIDTH},900", "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        try:
            data = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=1).read())
            page = next(t for t in data if t["type"] == "page")
            return page["webSocketDebuggerUrl"]
        except Exception:
            time.sleep(0.4)
    raise RuntimeError("Chrome 未能启动调试端口")


def shoot(cdp, name, url, steps=None, wait=1.6, height=None):
    cdp.send("Emulation.setDeviceMetricsOverride", width=WIDTH, height=900,
             deviceScaleFactor=2, mobile=False)
    time.sleep(0.2)
    cdp.send("Page.navigate", url=BASE + url)
    time.sleep(wait)
    for code, gap in (steps or []):
        if code.startswith("wait:"):
            sel = code[5:]
            for _ in range(60):
                if cdp.js(f"!!document.querySelector('{sel}')"):
                    break
                time.sleep(0.2)
            continue
        cdp.js(code)
        time.sleep(gap)
    h = height or cdp.js("document.documentElement.scrollHeight") or 1200
    h = int(min(max(h, 700), 4200))
    cdp.send("Emulation.setDeviceMetricsOverride", width=WIDTH, height=h,
             deviceScaleFactor=2, mobile=False)
    time.sleep(0.5)
    r = cdp.send("Page.captureScreenshot", format="png", captureBeyondViewport=True)
    import base64
    with open(os.path.join(OUT, name + ".png"), "wb") as f:
        f.write(base64.b64decode(r["data"]))
    print(f"  {name:14s} {WIDTH}x{h}")


SCENARIOS = [
    ("01-home", "/#/", None),
    ("02-atlas", "/#/atlas", None),
    ("03-term", "/#/term/18", None),
    ("04-graph", "/#/graph", None),
    ("05-journey", "/#/journey?demo=1", None),
    ("06-quiz", "/#/journey?demo=1&quiz=1", None),
    ("07-quiz-result", "/#/journey?demo=1&quiz=1",
     [("wait:.q-opt", 0), ("""document.querySelectorAll('.q-opt')[0]?.click()""", 0.6)] * 5
     + [("wait:.q-result", 0), ("void 0", 1.6)]),
    ("08-ask", "/#/ask?q=" + "立春有什么习俗", None),
    ("09-search", "/#/search?q=" + "霜", None),
    ("10-api", "/#/api", None),
    ("11-ask-poem", "/#/ask?q=" + "「露从今夜白」写的是哪个节气", None),
    ("12-home-climate", "/#/", [("window.scrollTo(0, 1900)", 0.5)]),
]

if __name__ == "__main__":
    ws = launch()
    cdp = CDP(ws)
    cdp.send("Page.enable")
    cdp.send("Runtime.enable")
    cdp.send("Emulation.setDeviceMetricsOverride", width=WIDTH, height=900,
             deviceScaleFactor=2, mobile=False)
    for name, url, steps in SCENARIOS:
        shoot(cdp, name, url, steps)
    cdp.ws.close()
    subprocess.run(["taskkill", "/F", "/IM", "chrome.exe"], capture_output=True)
    print("done")

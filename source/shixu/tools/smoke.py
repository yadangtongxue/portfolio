"""端到端冒烟测试：按用户路径点一遍，验证前后端联动是否正常。"""
import json
import subprocess
import sys
import time

import websocket

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shoot  # noqa: E402

BASE = shoot.BASE


class CDP:
    def __init__(self, url):
        self.ws = websocket.create_connection(url, timeout=30)
        self.n = 0
        self.errors = []

    def send(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("method") == "Runtime.exceptionThrown":
                d = msg["params"]["exceptionDetails"]
                self.errors.append(d.get("text", "") + " " + str(d.get("exception", {}).get("description", ""))[:200])
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def js(self, expr):
        r = self.send("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        return r.get("result", {}).get("value")

    def go(self, path, wait=1.8):
        self.send("Page.navigate", url=BASE + path)
        time.sleep(wait)


results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("  PASS  " if ok else "  FAIL  ") + name + (f"   {detail}" if detail else ""))


def main():
    ws = shoot.launch()
    cdp = CDP(ws)
    cdp.send("Page.enable")
    cdp.send("Runtime.enable")
    cdp.send("Emulation.setDeviceMetricsOverride", width=1440, height=900,
             deviceScaleFactor=1, mobile=False)

    # 1 首页
    cdp.go("/#/")
    check("首页渲染", cdp.js("!!document.querySelector('.hero h1')"))
    check("轮盘 24 段", cdp.js("document.querySelectorAll('.wheel__seg').length") == 24,
          f"={cdp.js('document.querySelectorAll(chr(46)  )')}")
    check("气候图已绘制", cdp.js("(()=>{const c=document.querySelector('#climate');return !!c && c.width>0})()"))
    check("今日节气接口生效", "霜降" in (cdp.js("document.querySelector('.today__name')?.innerText") or ""))

    # 2 图鉴筛选
    cdp.go("/#/atlas")
    total = cdp.js("document.querySelectorAll('.term-card').length")
    cdp.js("[...document.querySelectorAll('.chip')].find(b=>b.textContent.trim()==='夏').click()")
    time.sleep(0.4)
    summer = cdp.js("document.querySelectorAll('.term-card').length")
    check("图鉴 24 张卡片", total == 24, f"={total}")
    check("季节筛选（夏=6）", summer == 6, f"={summer}")

    # 3 详情页 + 笔记
    cdp.go("/#/term/5")
    check("详情标题", (cdp.js("document.querySelector('h1')?.innerText") or "").strip() == "清明")
    check("三候 3 条", cdp.js("document.querySelectorAll('.timeline__item').length") == 3)
    cdp.js("document.querySelector('#note-input').value='冒烟测试笔记：清明前后种瓜点豆';")
    cdp.js("document.querySelector('#note-save').click()")
    time.sleep(1.2)
    check("笔记写入成功", cdp.js("document.querySelectorAll('.note-item').length") >= 1)

    # 4 星图
    cdp.go("/#/graph")
    check("星图画布已绘制", cdp.js("(()=>{const c=document.querySelector('#graph-canvas');return !!c && c.width>0})()"))
    check("图例四项", cdp.js("document.querySelectorAll('.graph-legend span').length") >= 4)

    # 5 闯关答题
    cdp.go("/#/journey")
    pts0 = cdp.js("document.querySelectorAll('.profile-card .big-num')[0]?.innerText")
    cdp.js("document.querySelector('#quiz-start').click()")
    time.sleep(1.5)
    check("组卷出题", cdp.js("document.querySelectorAll('.q-opt').length") == 4)
    for _ in range(5):
        cdp.js("document.querySelectorAll('.q-opt')[0]?.click()")
        time.sleep(0.55)
    time.sleep(1.4)
    check("结算出现", cdp.js("!!document.querySelector('.q-result')"))
    check("印章墙刷新", cdp.js("document.querySelectorAll('.seal.is-earned').length") >= 1,
          f"={cdp.js('document.querySelectorAll(String.fromCharCode(46)+\"seal.is-earned\").length')}")

    # 6 问答
    cdp.go("/#/ask")
    cdp.js("document.querySelector('#q').value='大暑怎么养生'")
    cdp.js("document.querySelector('#ask-btn').click()")
    time.sleep(1.5)
    ans = cdp.js("document.querySelector('.answer__text')?.innerText") or ""
    check("问答返回", "大暑" in ans and "养生" in ans, ans[:30])
    cards = cdp.js("document.querySelectorAll('.k-card').length")
    check("知识卡片", cards >= 1, f"={cards}")

    # 7 检索
    cdp.go("/#/search?q=%E9%9C%9C")
    check("检索有结果", cdp.js("document.querySelectorAll('.result-row').length") > 0,
          f"={cdp.js('document.querySelectorAll(\".result-row\").length')}")

    # 8 接口文档
    cdp.go("/#/api")
    check("接口文档渲染", cdp.js("document.querySelectorAll('.api-row').length") >= 16,
          f"={cdp.js('document.querySelectorAll(\".api-row\").length')}")

    # 9 控制台异常
    check("无未捕获异常", len(cdp.errors) == 0, "; ".join(cdp.errors[:2]))

    cdp.ws.close()
    subprocess.run(["taskkill", "/F", "/IM", "chrome.exe"], capture_output=True)

    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} 通过")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())

"""出版知识服务：全文检索、规则式问答、个性化推荐。

问答采用「节气实体识别 + 意图槽位匹配」的轻量语义解析：
先用节气词典做实体识别，再用意图关键词表定位用户想要的字段，
最后把结构化字段组织为自然语言答复，并附上可跳转的知识卡片。
"""
import re
from datetime import date

from ..repositories import TermRepository, UserRepository
from .term_service import today_term

term_repo = TermRepository()
user_repo = UserRepository()

INTENTS = [
    ("wellness", ["养生", "吃", "食", "补", "忌", "身体", "健康", "调理"]),
    ("custom", ["习俗", "风俗", "怎么过", "做什么", "活动", "传统"]),
    ("farming", ["农事", "农", "种", "耕", "收", "田", "庄稼"]),
    ("poem", ["诗", "词", "句", "吟", "古人写", "出自", "写的"]),
    ("phenology", ["候", "物候", "现象", "征兆", "三候"]),
    ("climate", ["气候", "气温", "温度", "降水", "雨量", "天气"]),
    ("color", ["颜色", "色彩", "色"]),
    ("neighbor", ["下一个", "之后", "前后", "顺序", "接着", "上一个"]),
]

FIELD_LABEL = {
    "wellness": "养生提示", "custom": "习俗", "farming": "农事",
    "poem": "诗词", "phenology": "物候", "climate": "气候均值", "color": "主题色",
}

SUGGESTIONS = [
    "立春有什么习俗", "大暑应该怎么养生", "清明前后的节气是",
    "「露从今夜白」写的是哪个节气", "霜降的物候有哪些",
]


def _find_term(text: str):
    """实体识别：先匹配节气名，再以诗句片段、习俗词、物候名反查所属节气。"""
    for t in term_repo.all():
        if t["name"] in text:
            return term_repo.get(t["id"])
    clean = re.sub(r"[「」『』《》\s，。？！?、,.!]", "", text)
    for t in term_repo.all():
        d = term_repo.get(t["id"])
        for clause in d["poem"].split("，"):
            if len(clause) >= 4 and clause in clean:
                return d
        for kw in d["keywords"]:
            if len(kw) >= 2 and kw in clean:
                return d
        for p in d["phenology"]:
            if len(p["name"]) >= 2 and p["name"] in clean:
                return d
    return None


def _detect_intent(text: str):
    for key, words in INTENTS:
        if any(w in text for w in words):
            return key
    return None


def _card_of(term, intent):
    """按意图抽取一条跨模态卡片（文本 + 色值 + 跳转锚点）。"""
    if intent == "wellness":
        return {"type": "养生", "title": f"{term['name']}·养生", "text": term["wellness"],
                "termId": term["id"], "accent": term["colorHex"]}
    if intent == "custom":
        return {"type": "习俗", "title": f"{term['name']}·习俗", "text": term["custom"],
                "termId": term["id"], "accent": term["colorHex"]}
    if intent == "farming":
        return {"type": "农事", "title": f"{term['name']}·农事", "text": term["farming"],
                "termId": term["id"], "accent": term["colorHex"]}
    if intent == "poem":
        return {"type": "诗词", "title": f"《{term['poemTitle']}》·{term['poemDynasty']}{term['poemAuthor']}",
                "text": term["poem"], "termId": term["id"], "accent": term["colorHex"]}
    if intent == "phenology":
        text = "；".join(f"{p['phase']} {p['name']}——{p['desc'].rstrip('。')}" for p in term["phenology"])
        return {"type": "物候", "title": f"{term['name']}·三候", "text": text,
                "termId": term["id"], "accent": term["colorHex"]}
    if intent == "climate":
        c = term["climate"]
        return {"type": "数据", "title": f"{term['name']}·气候均值",
                "text": f"平均气温 {c.get('temp')}℃ ，平均降水 {c.get('precip')}mm（华东地区多年平均，示意）。",
                "termId": term["id"], "accent": term["colorHex"]}
    if intent == "color":
        return {"type": "色彩", "title": f"{term['name']}·{term['colorName']}",
                "text": f"{term['name']}取传统色「{term['colorName']}」，色值 {term['colorHex']}，"
                        f"是全站视觉主色。",
                "termId": term["id"], "accent": term["colorHex"]}
    return {"type": "释文", "title": term["name"], "text": term["summary"],
            "termId": term["id"], "accent": term["colorHex"]}


def ask(question: str, uid: str | None = None):
    q = (question or "").strip()
    if not q:
        return {"intent": "empty", "query": q, "answer": "请输入你想了解的节气问题。",
                "cards": [], "term": None, "suggestions": SUGGESTIONS}

    term = _find_term(q)
    intent = _detect_intent(q)

    if term is None and any(w in q for w in ["今天", "现在", "当前", "最近"]):
        info = today_term()
        term = info["current"]
        intent = intent or "summary"
        answer = (f"今天是 {info['date']}，正处于「{term['name']}」，"
                  f"距下一个节气「{info['next']['name']}」还有 {info['daysToNext']} 天。"
                  f"{term['summary']}")
        return _pack(q, "today", term, answer, [ _card_of(term, "summary"),
                                                 _card_of(term, intent if intent != "summary" else "phenology") ])

    if term and intent == "neighbor":
        all_terms = term_repo.all()
        prev_t = all_terms[(term["id"] - 2) % 24]
        next_t = all_terms[term["id"] % 24]
        answer = (f"二十四节气按序相承：「{prev_t['name']}」→「{term['name']}」→「{next_t['name']}」。"
                  f"{term['name']}约在 {term['dateRange']}，太阳到达黄经 {term['longitude']}°。")
        return {
            "intent": "neighbor", "query": q, "answer": answer,
            "term": {"id": term["id"], "name": term["name"], "colorHex": term["colorHex"]},
            "cards": [
                {"type": "时序", "title": prev_t["name"], "text": prev_t["summary"],
                 "termId": prev_t["id"], "accent": prev_t["colorHex"]},
                {"type": "时序", "title": next_t["name"], "text": next_t["summary"],
                 "termId": next_t["id"], "accent": next_t["colorHex"]},
            ],
            "suggestions": SUGGESTIONS,
        }

    if term:
        intent = intent or "summary"
        card = _card_of(term, intent)
        if intent == "summary":
            answer = f"「{term['name']}」：{term['summary']}（{term['dateRange']}，太阳黄经 {term['longitude']}°）"
            cards = [_card_of(term, "summary"), _card_of(term, "phenology"),
                     _card_of(term, "custom")]
        else:
            answer = f"关于「{term['name']}」的{FIELD_LABEL.get(intent, '知识')}：{card['text']}"
            cards = [card, _card_of(term, "summary")]
        related = [{"id": x["id"], "name": x["name"], "colorHex": x["colorHex"]}
                   for x in term_repo.all()
                   if x["season"] == term["season"] and x["id"] != term["id"]][:3]
        return _pack(q, intent, term, answer, cards, related)

    # 无实体：退化为全文检索式知识服务
    hits = term_repo.search(q)
    if hits:
        answer = f"知识库中与「{q}」相关的内容共 {len(hits)} 条，已按类型聚合展示。"
    else:
        answer = (f"暂未在知识库中检索到「{q}」。目前平台收录 24 个节气、72 条物候、"
                  f"24 首节气诗词与 120 道知识题目，可以试试「立春有什么习俗」这类问法。")
    cards = [{"type": {"term": "节气", "phenology": "物候", "poem": "诗词"}.get(h["type"], "条目"),
              "title": h["title"], "text": h["snippet"], "termId": h["termId"],
              "accent": h["color"]} for h in hits[:6]]
    return {"intent": "search", "query": q, "answer": answer, "cards": cards,
            "term": None, "suggestions": SUGGESTIONS}


def _pack(q, intent, term, answer, cards, related=None):
    return {
        "intent": intent, "query": q, "answer": answer,
        "term": {"id": term["id"], "name": term["name"], "colorHex": term["colorHex"]},
        "cards": cards, "related": related or [], "suggestions": SUGGESTIONS,
    }


def search(keyword: str):
    if not keyword.strip():
        return {"keyword": keyword, "total": 0, "groups": []}
    hits = term_repo.search(keyword.strip())
    groups = {}
    label = {"term": "节气条目", "phenology": "物候条目", "poem": "诗词条目"}
    for h in hits:
        groups.setdefault(h["type"], []).append(h)
    return {
        "keyword": keyword, "total": len(hits),
        "groups": [{"type": k, "label": label.get(k, k), "items": v}
                   for k, v in groups.items()],
    }


def recommend(uid: str):
    """个性化推荐：结合今日节气、收集进度与季节相近度打分。"""
    info = today_term()
    earned = {m["term_id"] for m in user_repo.medals(uid)} if uid else set()
    all_terms = term_repo.all()
    today_id = info["current"]["id"]
    scored = []
    for t in all_terms:
        score = 0.0
        distance = min((t["id"] - today_id) % 24, (today_id - t["id"]) % 24)
        score += max(0, 6 - distance) * 1.2                     # 时序邻近
        if t["id"] not in earned:
            score += 2.0                                        # 未收集更有价值
        if t["season"] == info["current"]["season"]:
            score += 1.5                                        # 同季优先
        scored.append((score, t))
    scored.sort(key=lambda x: -x[0])
    items = []
    for score, t in scored[:3]:
        reason = "当前时节" if t["id"] == today_id else (
            "时序邻近" if abs(t["id"] - today_id) <= 3 else "同季主题")
        if t["id"] not in earned:
            reason += " · 未收集"
        items.append({"termId": t["id"], "name": t["name"], "colorHex": t["colorHex"],
                      "reason": reason, "summary": t["summary"], "score": round(score, 1)})
    return {"today": info["current"]["name"], "items": items}

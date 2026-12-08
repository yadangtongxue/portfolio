"""节气领域服务：时序推算、详情组装、知识星图。"""
from datetime import date

from ..core.config import TERM_START, LEVELS
from ..repositories import TermRepository

repo = TermRepository()

SEASON_META = {
    "春": {"color": "#7FA46B", "motto": "生发", "terms": [1, 2, 3, 4, 5, 6]},
    "夏": {"color": "#C1583F", "motto": "繁盛", "terms": [7, 8, 9, 10, 11, 12]},
    "秋": {"color": "#C98A52", "motto": "收敛", "terms": [13, 14, 15, 16, 17, 18]},
    "冬": {"color": "#3F5D7A", "motto": "闭藏", "terms": [19, 20, 21, 22, 23, 24]},
}


def all_terms():
    """节气列表（供路由层复用的薄封装）。"""
    return repo.all()


def level_of(points: int):
    """积分映射为称号与下一等级进度。"""
    current = LEVELS[0]
    nxt = None
    for i, (threshold, title) in enumerate(LEVELS):
        if points >= threshold:
            current = (threshold, title)
            nxt = LEVELS[i + 1] if i + 1 < len(LEVELS) else None
    progress = 100
    if nxt:
        span = nxt[0] - current[0]
        progress = round((points - current[0]) / span * 100) if span else 100
    return {
        "title": current[1], "threshold": current[0], "points": points,
        "nextTitle": nxt[1] if nxt else None,
        "nextThreshold": nxt[0] if nxt else None,
        "progress": min(progress, 100),
    }


def today_term(today: date | None = None):
    """按日期交界点推算当前所处节气及下一节气倒计时。"""
    today = today or date.today()
    idx = -1
    for m, d, tid in TERM_START:
        if (today.month, today.day) >= (m, d):
            idx = tid
        else:
            break
    if idx == -1:  # 1月5日之前仍属上一年冬至
        current_id, next_id = 22, 23
    else:
        current_id = idx
        next_id = idx % 24 + 1
    cur = repo.get(current_id)
    nxt = repo.get(next_id)
    # 与下一节气交界的剩余天数
    boundary = None
    for m, d, tid in TERM_START:
        if tid == next_id:
            boundary = date(today.year, m, d)
    remain = (boundary - today).days if boundary else 15
    if remain < 0:
        remain += 365
    return {"current": cur, "next": nxt, "daysToNext": remain,
            "date": today.isoformat()}


def season_groups():
    terms = repo.all()
    groups = []
    for name, meta in SEASON_META.items():
        groups.append({
            "season": name, "color": meta["color"], "motto": meta["motto"],
            "terms": [t for t in terms if t["season"] == name],
        })
    return groups


def detail(term_id: int):
    """详情 = 节气本体 + 三候 + 邻接节气 + 同季兄弟节点（供跨模态互链）。"""
    t = repo.get(term_id)
    if not t:
        return None
    all_terms = repo.all()
    prev_t = all_terms[(term_id - 2) % 24]
    next_t = all_terms[term_id % 24]
    t["neighbors"] = {
        "prev": {"id": prev_t["id"], "name": prev_t["name"]},
        "next": {"id": next_t["id"], "name": next_t["name"]},
        "sameSeason": [{"id": x["id"], "name": x["name"], "colorHex": x["colorHex"]}
                       for x in all_terms if x["season"] == t["season"] and x["id"] != term_id],
    }
    # 多模态清单：平台对该节气的五种呈现通道
    t["modalities"] = [
        {"key": "text", "name": "文", "desc": "释文 · 习俗 · 农事", "ready": True},
        {"key": "image", "name": "图", "desc": "节气色彩与轮盘", "ready": True},
        {"key": "audio", "name": "声", "desc": "五声音阶音景", "ready": True},
        {"key": "data", "name": "数", "desc": "气温降水曲线", "ready": True},
        {"key": "graph", "name": "网", "desc": "物候关联网络", "ready": True},
    ]
    return t


def star_graph():
    """全局知识星图：24 节气成环 + 四季枢纽放射连线。

    布局在前端以极坐标计算，后端只输出语义（节点、类型、权重、边）。
    """
    terms = repo.all()
    nodes = []
    for t in terms:
        nodes.append({
            "id": f"t{t['id']}", "label": t["name"], "type": "term",
            "season": t["season"], "color": t["colorHex"], "weight": 1.0,
            "termId": t["id"],
        })
    for season, meta in SEASON_META.items():
        nodes.append({
            "id": f"s{season}", "label": season, "type": "season",
            "color": meta["color"], "weight": 3.0, "motto": meta["motto"],
        })
    edges = []
    for i in range(len(terms)):          # 时序环：节气依次相生
        a, b = terms[i], terms[(i + 1) % len(terms)]
        edges.append({"source": f"t{a['id']}", "target": f"t{b['id']}",
                      "type": "sequence", "weight": 1})
    for t in terms:                       # 季节归属：径向辐条
        edges.append({"source": f"s{t['season']}", "target": f"t{t['id']}",
                      "type": "belongs", "weight": 0.6})
    return {"nodes": nodes, "edges": edges}


def overview_stats():
    counts = repo.count_all()
    return {
        "counts": counts,
        "series": repo.climate_series(),
        "seasonGroups": season_groups(),
        "levels": [{"threshold": t, "title": n} for t, n in LEVELS],
    }

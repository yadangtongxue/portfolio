"""用户服务：身份、印章墙、打卡与阅读笔记（出版知识服务的个人侧）。"""
from datetime import date, timedelta

from ..repositories import UserRepository, TermRepository
from .term_service import level_of

user_repo = UserRepository()
term_repo = TermRepository()

CHECKIN_POINTS = 5


def profile(uid: str, nickname: str = "访客"):
    user = user_repo.get_or_create(uid, nickname)
    medals = user_repo.medals(uid)
    notes = user_repo.notes(uid)
    all_terms = term_repo.all()
    earned_ids = {m["term_id"] for m in medals}
    wall = [{
        "termId": t["id"], "name": t["name"], "colorHex": t["colorHex"],
        "earned": t["id"] in earned_ids,
        "earnedAt": next((m["earned_at"] for m in medals if m["term_id"] == t["id"]), None),
    } for t in all_terms]
    return {
        "uid": uid, "nickname": user["nickname"],
        "points": user["points"], "streak": user["streak"],
        "lastCheckin": user["last_checkin"],
        "level": level_of(user["points"]),
        "medals": {"earned": len(medals), "total": len(all_terms), "wall": wall},
        "noteCount": len(notes),
    }


def checkin(uid: str):
    user = user_repo.get_or_create(uid)
    today = date.today()
    last = user["last_checkin"]
    if last == today.isoformat():
        return {"checked": False, "message": "今日已打卡，明日再来。",
                "streak": user["streak"], "points": user["points"]}
    streak = 1
    if last:
        try:
            if date.fromisoformat(last) == today - timedelta(days=1):
                streak = user["streak"] + 1
        except ValueError:
            streak = 1
    user_repo.update_checkin(uid, today.isoformat(), streak)
    user_repo.add_points(uid, CHECKIN_POINTS)
    updated = user_repo.get_or_create(uid)
    return {"checked": True, "message": f"打卡成功，连续 {streak} 天。",
            "streak": streak, "points": updated["points"],
            "level": level_of(updated["points"])}


def add_note(uid: str, term_id: int, content: str):
    user_repo.get_or_create(uid)
    note_id = user_repo.add_note(uid, term_id, content.strip())
    user_repo.add_points(uid, 3)
    return {"id": note_id, "points": user_repo.get_or_create(uid)["points"]}


def notes(uid: str):
    rows = user_repo.notes(uid)
    return [{"id": r["id"], "termId": r["term_id"], "termName": r["tname"],
             "color": r["c"], "content": r["content"], "createdAt": r["created_at"]}
            for r in rows]

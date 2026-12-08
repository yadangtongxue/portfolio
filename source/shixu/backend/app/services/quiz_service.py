"""出版游戏化：答题闯关的组卷、判分、积分与印章发放。"""
from ..repositories import QuizRepository, UserRepository
from .term_service import level_of

quiz_repo = QuizRepository()
user_repo = UserRepository()

POINTS_PER_CORRECT = 12
PERFECT_BONUS = 30


def start(size: int = 5, term_id: int | None = None):
    rows = quiz_repo.sample(size=size, term_id=term_id)
    # 出场即剥离答案，防止前端直接查看
    questions = [{
        "id": r["id"], "termId": r["termId"], "kind": r["kind"],
        "question": r["question"], "options": r["options"],
    } for r in rows]
    return {"size": len(questions), "questions": questions}


def submit(uid: str, answers: list[dict]):
    """answers: [{"id": 12, "choice": 1}, ...]"""
    ids = [a["id"] for a in answers]
    bank = quiz_repo.get_many(ids)
    correct = 0
    details = []
    medal_terms = []
    for a in answers:
        row = bank.get(a["id"])
        if not row:
            continue
        ok = int(a.get("choice", -1)) == row["answer"]
        if ok:
            correct += 1
            medal_terms.append(row["term_id"])
        details.append({
            "id": a["id"], "correct": ok, "answer": row["answer"],
            "explain": row["explain"],
            "termId": row["term_id"],
        })
    total = len(answers)
    points = correct * POINTS_PER_CORRECT + (PERFECT_BONUS if correct == total and total else 0)

    user_repo.get_or_create(uid)
    user_repo.add_points(uid, points)
    user_repo.log_quiz(uid, correct, total)
    for tid in medal_terms:
        user_repo.grant_medal(uid, tid)

    user = user_repo.get_or_create(uid)
    medals = user_repo.medals(uid)
    return {
        "correct": correct, "total": total, "pointsEarned": points,
        "totalPoints": user["points"], "level": level_of(user["points"]),
        "details": details,
        "newMedals": list(dict.fromkeys(medal_terms)),
        "medalCount": len(medals),
    }

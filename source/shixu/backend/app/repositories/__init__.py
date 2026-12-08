"""数据访问层：只负责 SQL，不做业务判断。"""
import json
from ..core.db import get_conn


def _row_to_term(row, conn, with_detail=False):
    t = {
        "id": row["id"], "name": row["name"], "pinyin": row["pinyin"],
        "season": row["season"], "longitude": row["longitude"],
        "dateRange": row["date_range"], "colorName": row["color_name"],
        "colorHex": row["color_hex"], "summary": row["summary"],
        "custom": row["custom"], "farming": row["farming"],
        "wellness": row["wellness"], "keywords": json.loads(row["keywords"]),
    }
    if with_detail:
        t["poem"] = row["poem"]
        t["poemTitle"] = row["poem_title"]
        t["poemAuthor"] = row["poem_author"]
        t["poemDynasty"] = row["poem_dynasty"]
        t["phenology"] = [
            {"phase": r["phase"], "name": r["name"], "desc": r["description"]}
            for r in conn.execute(
                "SELECT * FROM phenology WHERE term_id=? ORDER BY id", (row["id"],))
        ]
        c = conn.execute("SELECT * FROM climate WHERE term_id=?", (row["id"],)).fetchone()
        t["climate"] = {"temp": c["temp"], "precip": c["precip"]} if c else {}
    return t


class TermRepository:
    def all(self, with_detail=False):
        with get_conn() as conn:
            rows = conn.execute("SELECT * FROM terms ORDER BY id").fetchall()
            return [_row_to_term(r, conn, with_detail) for r in rows]

    def get(self, term_id, with_detail=True):
        with get_conn() as conn:
            row = conn.execute("SELECT * FROM terms WHERE id=?", (term_id,)).fetchone()
            return _row_to_term(row, conn, with_detail) if row else None

    def by_name(self, name):
        with get_conn() as conn:
            row = conn.execute("SELECT * FROM terms WHERE name=?", (name,)).fetchone()
            return _row_to_term(row, conn, True) if row else None

    def climate_series(self):
        with get_conn() as conn:
            rows = conn.execute(
                """SELECT t.name, c.temp, c.precip FROM climate c
                   JOIN terms t ON t.id=c.term_id ORDER BY t.id""").fetchall()
            return [dict(r) for r in rows]

    def count_all(self):
        with get_conn() as conn:
            return {
                "terms": conn.execute("SELECT COUNT(*) c FROM terms").fetchone()["c"],
                "phenology": conn.execute("SELECT COUNT(*) c FROM phenology").fetchone()["c"],
                "quiz": conn.execute("SELECT COUNT(*) c FROM quiz").fetchone()["c"],
                "notes": conn.execute("SELECT COUNT(*) c FROM notes").fetchone()["c"],
            }

    def search(self, keyword):
        kw = f"%{keyword}%"
        with get_conn() as conn:
            hits = []
            for r in conn.execute(
                    """SELECT * FROM terms WHERE name LIKE ? OR summary LIKE ? OR custom LIKE ?
                       OR farming LIKE ? OR wellness LIKE ? OR poem LIKE ?""",
                    (kw, kw, kw, kw, kw, kw)).fetchall():
                hits.append({"type": "term", "title": r["name"], "termId": r["id"],
                             "snippet": r["summary"], "color": r["color_hex"]})
            for r in conn.execute(
                    """SELECT p.*, t.name tname, t.color_hex c FROM phenology p
                       JOIN terms t ON t.id=p.term_id
                       WHERE p.name LIKE ? OR p.description LIKE ?""", (kw, kw)).fetchall():
                hits.append({"type": "phenology", "title": f"{r['tname']}·{r['name']}",
                             "termId": r["term_id"], "snippet": r["description"], "color": r["c"]})
            for r in conn.execute(
                    """SELECT * FROM terms WHERE poem LIKE ? OR keywords LIKE ?""",
                    (kw, kw)).fetchall():
                hits.append({"type": "poem", "title": r["poem"], "termId": r["id"],
                             "snippet": f"{r['poem_dynasty']}·{r['poem_author']}《{r['poem_title']}》",
                             "color": r["color_hex"]})
        return hits[:24]


class QuizRepository:
    def sample(self, size=5, term_id=None):
        with get_conn() as conn:
            if term_id:
                rows = conn.execute(
                    "SELECT * FROM quiz WHERE term_id=? ORDER BY RANDOM() LIMIT ?",
                    (term_id, size)).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM quiz ORDER BY RANDOM() LIMIT ?", (size,)).fetchall()
            return [{
                "id": r["id"], "termId": r["term_id"], "kind": r["kind"],
                "question": r["question"], "options": json.loads(r["options"]),
                "answer": r["answer"], "explain": r["explain"],
            } for r in rows]

    def get_many(self, ids):
        if not ids:
            return []
        q = ",".join("?" * len(ids))
        with get_conn() as conn:
            rows = conn.execute(f"SELECT * FROM quiz WHERE id IN ({q})", ids).fetchall()
            return {r["id"]: dict(r) for r in rows}


class UserRepository:
    def get_or_create(self, uid, nickname="访客"):
        with get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
            if not row:
                conn.execute("INSERT INTO users (uid,nickname) VALUES (?,?)", (uid, nickname))
                row = conn.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
            return dict(row)

    def add_points(self, uid, points):
        with get_conn() as conn:
            conn.execute("UPDATE users SET points=points+? WHERE uid=?", (points, uid))

    def update_checkin(self, uid, date_str, streak):
        with get_conn() as conn:
            conn.execute("UPDATE users SET last_checkin=?, streak=? WHERE uid=?",
                         (date_str, streak, uid))

    def medals(self, uid):
        with get_conn() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT m.term_id, m.earned_at, t.name, t.color_hex FROM medals m "
                "JOIN terms t ON t.id=m.term_id WHERE m.uid=? ORDER BY m.term_id",
                (uid,)).fetchall()]

    def grant_medal(self, uid, term_id):
        with get_conn() as conn:
            conn.execute("INSERT OR IGNORE INTO medals (uid,term_id) VALUES (?,?)",
                         (uid, term_id))

    def notes(self, uid):
        with get_conn() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT n.*, t.name tname, t.color_hex c FROM notes n "
                "LEFT JOIN terms t ON t.id=n.term_id WHERE n.uid=? "
                "ORDER BY n.id DESC LIMIT 50", (uid,)).fetchall()]

    def add_note(self, uid, term_id, content):
        with get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO notes (uid,term_id,content) VALUES (?,?,?)",
                (uid, term_id, content))
            return cur.lastrowid

    def log_quiz(self, uid, score, total):
        with get_conn() as conn:
            conn.execute("INSERT INTO quiz_logs (uid,score,total) VALUES (?,?,?)",
                         (uid, score, total))

"""SQLite 连接与建表/播种。

采用标准库 sqlite3 + 手写建表语句，配合 repositories 层实现数据访问隔离，
不引入 ORM，保持案例体量适中且依赖最小。
"""
import json
import random
import sqlite3
from contextlib import contextmanager

from .config import DB_PATH, DATA_DIR

SCHEMA = """
CREATE TABLE IF NOT EXISTS terms (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    pinyin TEXT,
    season TEXT,
    longitude INTEGER,
    date_range TEXT,
    color_name TEXT,
    color_hex TEXT,
    summary TEXT,
    custom TEXT,
    farming TEXT,
    wellness TEXT,
    poem TEXT,
    poem_title TEXT,
    poem_author TEXT,
    poem_dynasty TEXT,
    keywords TEXT
);
CREATE TABLE IF NOT EXISTS phenology (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    term_id INTEGER NOT NULL,
    phase TEXT,
    name TEXT,
    description TEXT,
    FOREIGN KEY (term_id) REFERENCES terms(id)
);
CREATE TABLE IF NOT EXISTS climate (
    term_id INTEGER PRIMARY KEY,
    temp REAL,
    precip REAL
);
CREATE TABLE IF NOT EXISTS quiz (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    term_id INTEGER,
    kind TEXT,
    question TEXT,
    options TEXT,
    answer INTEGER,
    explain TEXT
);
CREATE TABLE IF NOT EXISTS users (
    uid TEXT PRIMARY KEY,
    nickname TEXT,
    points INTEGER DEFAULT 0,
    streak INTEGER DEFAULT 0,
    last_checkin TEXT,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS medals (
    uid TEXT NOT NULL,
    term_id INTEGER NOT NULL,
    earned_at TEXT DEFAULT (datetime('now','localtime')),
    PRIMARY KEY (uid, term_id)
);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL,
    term_id INTEGER,
    content TEXT,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS quiz_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT,
    score INTEGER,
    total INTEGER,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);
"""


@contextmanager
def get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _build_quiz(terms):
    """由结构化知识条目自动派生题库，避免人工重复录入。"""
    rng = random.Random(20261105)
    names = [t["name"] for t in terms]
    questions = []

    def distract(pool, correct, k=3):
        cand = [x for x in pool if x != correct]
        return rng.sample(cand, k)

    for t in terms:
        # 1 物候辨识
        ph = t["phenology"][1]
        wrong = []
        for other in terms:
            if other["id"] != t["id"]:
                wrong.append(rng.choice(other["phenology"])["name"])
        opts = distract(wrong, ph["name"]) + [ph["name"]]
        rng.shuffle(opts)
        questions.append((
            t["id"], "phenology",
            f"《月令七十二候》以五日为一候。下列哪一项属于「{t['name']}」的三候？",
            json.dumps(opts, ensure_ascii=False), opts.index(ph["name"]),
            f"{t['name']}三候为：{'、'.join(p['name'] for p in t['phenology'])}。",
        ))
        # 2 诗句归属
        opts = distract(names, t["name"]) + [t["name"]]
        rng.shuffle(opts)
        questions.append((
            t["id"], "poem",
            f"「{t['poem']}」所吟咏的节气是？",
            json.dumps(opts, ensure_ascii=False), opts.index(t["name"]),
            f"出自{t['poemDynasty']}·{t['poemAuthor']}《{t['poemTitle']}》，写的是{t['name']}。",
        ))
        # 3 时序判断
        nxt = terms[(t["id"]) % 24]["name"]
        opts = distract(names, nxt) + [nxt]
        rng.shuffle(opts)
        questions.append((
            t["id"], "order",
            f"按二十四节气时序，「{t['name']}」之后的节气是？",
            json.dumps(opts, ensure_ascii=False), opts.index(nxt),
            f"节气顺序为立春、雨水、惊蛰……{t['name']}之后即{nxt}。",
        ))
        # 4 习俗归属
        kw = t["keywords"][0]
        opts = distract(names, t["name"]) + [t["name"]]
        rng.shuffle(opts)
        questions.append((
            t["id"], "custom",
            f"「{kw}」主要与哪个节气相关？",
            json.dumps(opts, ensure_ascii=False), opts.index(t["name"]),
            f"{t['name']}的习俗包括{'、'.join(t['keywords'])}。",
        ))
        # 5 色彩辨识
        opts = distract(names, t["name"]) + [t["name"]]
        rng.shuffle(opts)
        questions.append((
            t["id"], "color",
            f"平台以传统色「{t['colorName']}」标示的节气是？",
            json.dumps(opts, ensure_ascii=False), opts.index(t["name"]),
            f"{t['name']}取「{t['colorName']}」（{t['colorHex']}）为主题色。",
        ))
    return questions


def _seed_demo(conn):
    """演示账号：预置一份可用于展示的收集进度（不影响真实访客数据）。"""
    row = conn.execute("SELECT COUNT(*) c FROM users WHERE uid='demo'").fetchone()
    if row["c"]:
        return
    conn.execute(
        "INSERT INTO users (uid,nickname,points,streak,last_checkin) VALUES ('demo','演示读者',486,6,?)",
        (__import__("datetime").date.today().isoformat(),),
    )
    for tid in (1, 2, 3, 4, 5, 6, 7, 9, 10, 13, 14, 16, 18):
        conn.execute("INSERT OR IGNORE INTO medals (uid,term_id) VALUES ('demo',?)", (tid,))
    conn.execute("INSERT INTO notes (uid,term_id,content) VALUES ('demo',18,?)",
                 ("霜降前后昼夜温差最大，早晚要加一件。老话说「补冬不如补霜降」，先护胃。",))
    conn.execute("INSERT INTO notes (uid,term_id,content) VALUES ('demo',5,?)",
                 ("青团的青色来自艾草汁，这大概是清明最容易被记住的一种「色彩出版」。",))


def init_db(force: bool = False):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        if force:
            for t in ("terms", "phenology", "climate", "quiz", "users",
                      "medals", "notes", "quiz_logs"):
                conn.execute(f"DELETE FROM {t}")
        cur = conn.execute("SELECT COUNT(*) AS c FROM terms")
        if cur.fetchone()["c"]:
            _seed_demo(conn)
            return
        terms = json.loads((DATA_DIR / "terms.json").read_text(encoding="utf-8"))
        for t in terms:
            conn.execute(
                """INSERT INTO terms (id,name,pinyin,season,longitude,date_range,color_name,
                   color_hex,summary,custom,farming,wellness,poem,poem_title,poem_author,
                   poem_dynasty,keywords) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (t["id"], t["name"], t["pinyin"], t["season"], t["longitude"],
                 t["dateRange"], t["colorName"], t["colorHex"], t["summary"],
                 t["custom"], t["farming"], t["wellness"], t["poem"],
                 t["poemTitle"], t["poemAuthor"], t["poemDynasty"],
                 json.dumps(t["keywords"], ensure_ascii=False)),
            )
            for p in t["phenology"]:
                conn.execute(
                    "INSERT INTO phenology (term_id,phase,name,description) VALUES (?,?,?,?)",
                    (t["id"], p["phase"], p["name"], p["desc"]),
                )
            conn.execute(
                "INSERT INTO climate (term_id,temp,precip) VALUES (?,?,?)",
                (t["id"], t["climate"]["temp"], t["climate"]["precip"]),
            )
        conn.executemany(
            """INSERT INTO quiz (term_id,kind,question,options,answer,explain)
               VALUES (?,?,?,?,?,?)""",
            _build_quiz(terms),
        )
        _seed_demo(conn)

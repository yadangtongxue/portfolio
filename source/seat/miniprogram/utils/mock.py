# -*- coding: utf-8 -*-
"""utils/mock.py —— 种子数据

一次性生成 3 层 × 3 区域 × 24 个座位 = 216 个座位、5 个用户和若干预约记录，
让系统首次运行就有可展示的数据（座位地图上四种状态都能看到）。
"""
from utils import db

FLOORS = [1, 2, 3]
AREAS = ["静默区", "研讨区", "靠窗区"]
ROWS, COLS = 4, 6
AREA_CODE = {"静默区": "A", "研讨区": "B", "靠窗区": "C"}

DEMO_USERS = [
    # (学号, 姓名, 是否管理员)
    ("20230001", "张伟", 1),
    ("20230002", "李娜", 0),
    ("20230003", "王芳", 0),
    ("20230004", "刘洋", 0),
    ("20230005", "陈静", 0),
]


def seed_seats():
    for floor in FLOORS:
        for area in AREAS:
            for r in range(1, ROWS + 1):
                for c in range(1, COLS + 1):
                    code = f"{AREA_CODE[area]}-{floor}-{r:02d}{c:02d}"
                    db.execute("""INSERT OR IGNORE INTO seat
                                  (code, floor, area, row_no, col_no, status)
                                  VALUES (?, ?, ?, ?, ?, 'free')""",
                               (code, floor, area, r, c))
    # 两个座位出厂即维修，用于展示第四种状态
    for code in ("A-1-0305", "C-2-0203"):
        seat = db.get_seat_by_code(code)
        # 幂等：已是维修状态就不再重复写状态日志
        if seat and seat["status"] != "maintenance":
            db.set_seat_status(seat["id"], "maintenance", "20230001", "桌面插座损坏，待维修")


def seed_users():
    for sid, name, admin in DEMO_USERS:
        if not db.get_user_by_sid(sid):
            db.create_user(sid, name, admin)


def seed_reservations():
    """制造「已预约 / 使用中」两类占用，便于座位地图着色与列表展示。"""
    if db.query_one("SELECT COUNT(*) AS c FROM reservation")["c"]:
        return
    today = db.today_str()
    yesterday = db.add_days(today, -1)
    tomorrow = db.add_days(today, 1)

    def uid(sid):
        return db.get_user_by_sid(sid)["id"]

    def sid_of(code):
        return db.get_seat_by_code(code)["id"]

    # 以「当前时刻」为基准安排占用，保证任何时间首次运行都能看到四种座位状态
    cur = db.current_slot()
    base = cur if cur is not None else 6
    base = max(2, min(base, db.TOTAL_SLOTS - 8))
    s_in = max(0, base - 2)          # 正在使用：跨过当前时段
    s_res = base + 1                 # 已预约：半小时后开始
    data = [
        # 学号, 座位号, 日期, 起始slot, 结束slot, 状态
        ("20230002", "A-1-0101", today, s_in, s_in + 6, "checked_in"),
        ("20230005", "C-1-0101", today, s_in, s_in + 4, "checked_in"),
        ("20230003", "A-1-0102", today, s_res, s_res + 2, "confirmed"),
        ("20230004", "B-1-0101", today, s_res + 2, s_res + 4, "confirmed"),
        ("20230001", "A-1-0103", today, s_res + 4, s_res + 6, "confirmed"),
        ("20230001", "B-1-0201", yesterday, 2, 6, "completed"),  # 昨天的已完成
        ("20230001", "C-1-0202", yesterday, 8, 10, "cancelled"),  # 昨天的已取消
    ]
    for student, seat_code, date, s, e, st in data:
        res = db.insert_reservation(uid(student), sid_of(seat_code), date, s, e, status=st)
        if st == "checked_in":
            db.execute("UPDATE reservation SET checkin_at = datetime('now','localtime') WHERE id = ?",
                       (res["id"],))
        if st in ("completed", "cancelled"):
            db.execute("UPDATE reservation SET closed_at = datetime('now','localtime') WHERE id = ?",
                       (res["id"],))


def init_all(force=False):
    db.init_db(force=force)
    seed_users()
    seed_seats()
    seed_reservations()

# -*- coding: utf-8 -*-
"""utils/db.py —— 数据访问层（DAO）

设计要点：
1. 上层 services 只调用本模块的函数，不直接写 SQL；将来迁移到微信云开发时，
   只需替换本文件的实现（函数签名保持不变），业务规则层无需改动。
2. 时间统一使用本地时间字符串 'YYYY-MM-DD HH:MM:SS'，时段用整数 slot 表示。
"""
import os
import sqlite3
import uuid
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "seat.db")
SCHEMA_PATH = os.path.join(os.path.dirname(BASE_DIR), "sql", "schema.sql")

SLOT_MINUTES = 30          # 一个时段 30 分钟
OPEN_HOUR, CLOSE_HOUR = 8, 22
TOTAL_SLOTS = (CLOSE_HOUR - OPEN_HOUR) * 60 // SLOT_MINUTES   # 28
ACTIVE_STATUS = ("created", "confirmed", "checked_in")        # 视为「进行中」的状态


# ---------------------------------------------------------------- 连接与初始化
def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(force=False):
    """执行 schema.sql 建表；force=True 时重建。"""
    if os.path.exists(DB_PATH) and not force:
        return
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        script = f.read()
    conn = get_conn()
    with conn:
        conn.executescript(script)
    conn.close()


def query(sql, args=()):
    conn = get_conn()
    try:
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.close()


def query_one(sql, args=()):
    rows = query(sql, args)
    return rows[0] if rows else None


def execute(sql, args=()):
    conn = get_conn()
    try:
        with conn:
            cur = conn.execute(sql, args)
            return cur.lastrowid
    finally:
        conn.close()


# ---------------------------------------------------------------- 时间工具
def now():
    return datetime.now()


def today_str(d=None):
    return (d or now()).strftime("%Y-%m-%d")


def slot_to_time(slot, base_hour=OPEN_HOUR):
    """slot -> 'HH:MM'"""
    minutes = base_hour * 60 + slot * SLOT_MINUTES
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def datetime_of(date_str, slot):
    """(日期, slot) -> datetime，用于计算签到截止等。"""
    total = OPEN_HOUR * 60 + slot * SLOT_MINUTES
    return datetime.strptime(date_str, "%Y-%m-%d").replace(hour=total // 60,
                                                           minute=total % 60)


def current_slot(dt=None):
    """当前时刻落在第几个 slot；不在开放时段返回 None。"""
    dt = dt or now()
    minutes = dt.hour * 60 + dt.minute - OPEN_HOUR * 60
    if minutes < 0 or minutes >= TOTAL_SLOTS * SLOT_MINUTES:
        return None
    return minutes // SLOT_MINUTES


def add_days(date_str, n):
    return (datetime.strptime(date_str, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


# ---------------------------------------------------------------- 用户
def get_user_by_sid(student_id):
    return query_one("SELECT * FROM user WHERE student_id = ?", (student_id,))


def create_user(student_id, name, is_admin=0):
    uid = execute("INSERT INTO user (student_id, name, is_admin) VALUES (?, ?, ?)",
                  (student_id, name, is_admin))
    return get_user_by_sid(student_id) if uid else None


def list_users():
    return query("SELECT * FROM user ORDER BY id")


# ---------------------------------------------------------------- 座位
def list_seats(floor=None, area=None):
    sql = "SELECT * FROM seat WHERE 1=1"
    args = []
    if floor:
        sql += " AND floor = ?"
        args.append(int(floor))
    if area:
        sql += " AND area = ?"
        args.append(area)
    sql += " ORDER BY row_no, col_no"
    return query(sql, args)


def get_seat(seat_id):
    return query_one("SELECT * FROM seat WHERE id = ?", (seat_id,))


def get_seat_by_code(code):
    return query_one("SELECT * FROM seat WHERE code = ?", (code,))


def set_seat_status(seat_id, to_status, operator, reason=""):
    seat = get_seat(seat_id)
    if not seat:
        return False
    execute("UPDATE seat SET status = ? WHERE id = ?", (to_status, seat_id))
    execute("""INSERT INTO seat_status_log (seat_id, from_status, to_status, operator, reason)
               VALUES (?, ?, ?, ?, ?)""",
            (seat_id, seat["status"], to_status, operator, reason))
    return True


def list_seat_logs(limit=30):
    return query("""SELECT l.*, s.code FROM seat_status_log l
                    JOIN seat s ON s.id = l.seat_id
                    ORDER BY l.id DESC LIMIT ?""", (limit,))


# ---------------------------------------------------------------- 预约
def new_code(prefix="R"):
    return f"{prefix}{uuid.uuid4().hex[:10].upper()}"


def insert_reservation(user_id, seat_id, date_str, start_slot, end_slot, status="created"):
    code = new_code()
    rid = execute("""INSERT INTO reservation
                     (user_id, seat_id, date, start_slot, end_slot, status, code)
                     VALUES (?, ?, ?, ?, ?, ?, ?)""",
                  (user_id, seat_id, date_str, start_slot, end_slot, status, code))
    return get_reservation(rid)


def get_reservation(rid):
    return query_one("""SELECT r.*, s.code AS seat_code, s.floor, s.area,
                               u.name AS user_name, u.student_id
                        FROM reservation r
                        JOIN seat s ON s.id = r.seat_id
                        JOIN user u ON u.id = r.user_id
                        WHERE r.id = ?""", (rid,))


def get_reservation_by_code(code):
    return query_one("""SELECT r.*, s.code AS seat_code, s.floor, s.area,
                               u.name AS user_name, u.student_id
                        FROM reservation r
                        JOIN seat s ON s.id = r.seat_id
                        JOIN user u ON u.id = r.user_id
                        WHERE r.code = ?""", (code,))


def update_reservation_status(rid, to_status, closed=False, at=None):
    if closed:
        stamp = (at or now()).strftime("%Y-%m-%d %H:%M:%S")
        execute("UPDATE reservation SET status = ?, closed_at = ? WHERE id = ?",
                (to_status, stamp, rid))
    else:
        execute("UPDATE reservation SET status = ? WHERE id = ?", (to_status, rid))
    return get_reservation(rid)


def set_checkin(rid, at=None):
    stamp = (at or now()).strftime("%Y-%m-%d %H:%M:%S")
    execute("UPDATE reservation SET status = 'checked_in', checkin_at = ? WHERE id = ?",
            (stamp, rid))
    return get_reservation(rid)


def find_seat_conflicts(seat_id, date_str, start_slot, end_slot):
    """R1：同一座位、同一天、时段区间有交集且状态有效的预约。"""
    return query("""SELECT * FROM reservation
                    WHERE seat_id = ? AND date = ?
                      AND status IN ('created', 'confirmed', 'checked_in')
                      AND start_slot < ? AND end_slot > ?""",
                 (seat_id, date_str, end_slot, start_slot))


def count_user_day(user_id, date_str):
    """R4：某天有效预约次数（取消/过期不计）。"""
    row = query_one("""SELECT COUNT(*) AS c FROM reservation
                       WHERE user_id = ? AND date = ?
                         AND status IN ('created', 'confirmed', 'checked_in', 'completed')""",
                    (user_id, date_str))
    return row["c"] if row else 0


def find_active_by_user(user_id):
    """R2：该用户当前进行中的预约。"""
    return query("""SELECT r.*, s.code AS seat_code FROM reservation r
                    JOIN seat s ON s.id = r.seat_id
                    WHERE r.user_id = ? AND r.status IN ('created', 'confirmed', 'checked_in')
                    ORDER BY r.date, r.start_slot""", (user_id,))


def list_user_reservations(user_id):
    return query("""SELECT r.*, s.code AS seat_code, s.floor, s.area
                    FROM reservation r JOIN seat s ON s.id = r.seat_id
                    WHERE r.user_id = ?
                    ORDER BY r.date DESC, r.start_slot""", (user_id,))


def list_all_reservations(date_str=None, status=None):
    sql = """SELECT r.*, s.code AS seat_code, s.floor, s.area,
                    u.name AS user_name, u.student_id
             FROM reservation r
             JOIN seat s ON s.id = r.seat_id
             JOIN user u ON u.id = r.user_id WHERE 1=1"""
    args = []
    if date_str:
        sql += " AND r.date = ?"
        args.append(date_str)
    if status:
        sql += " AND r.status = ?"
        args.append(status)
    sql += " ORDER BY r.date DESC, r.start_slot, s.code"
    return query(sql, args)


def confirmed_unstarted_or_started():
    """R3/自动完成：所有 confirmed 状态的预约，供业务层判断超时。"""
    return query("""SELECT r.*, s.code AS seat_code FROM reservation r
                    JOIN seat s ON s.id = r.seat_id
                    WHERE r.status = 'confirmed'""")


def checked_in_all():
    return query("""SELECT r.*, s.code AS seat_code FROM reservation r
                    JOIN seat s ON s.id = r.seat_id
                    WHERE r.status = 'checked_in'""")


def busy_seat_ids(date_str, start_slot, end_slot):
    """某时段已被占用的座位 id 集合，用于座位地图四态着色。"""
    rows = query("""SELECT seat_id, status FROM reservation
                    WHERE date = ? AND status IN ('confirmed', 'checked_in')
                      AND start_slot < ? AND end_slot > ?""",
                 (date_str, end_slot, start_slot))
    return {r["seat_id"]: r["status"] for r in rows}

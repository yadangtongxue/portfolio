# -*- coding: utf-8 -*-
"""tests/run_tests.py —— 业务规则与状态机测试

做法：把 db.DB_PATH 指向临时库，用「注入基准时间」的方式驱动规则判定，
      每条用例独立建库，互不干扰，结果写入 test_results.json 供报告引用。

运行：python tests/run_tests.py
"""
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)

from services import reservation as R          # noqa: E402
from services import seat as S                 # noqa: E402
from utils import db                          # noqa: E402

TMPDIR = tempfile.mkdtemp(prefix="seat_test_")
db.DB_PATH = os.path.join(TMPDIR, "test.db")

NOW = datetime(2026, 11, 4, 12, 50)          # 基准时间：周三 12:50；slot10 = 13:00
TODAY = "2026-11-04"
S1, S2, S3, S4, S5 = 10, 12, 14, 16, 18   # 13:00 / 14:00 / 15:00 / 16:00 / 17:00
RESULTS = []


def fresh_db():
    """每个用例重建一次库：3 个用户 + 6 个座位。"""
    if os.path.exists(db.DB_PATH):
        os.remove(db.DB_PATH)
    db.init_db(force=True)
    db.create_user("20230001", "张伟", 1)
    db.create_user("20230002", "李娜", 0)
    db.create_user("20230003", "王芳", 0)
    for i in range(1, 7):
        db.execute("""INSERT INTO seat (code, floor, area, row_no, col_no, status)
                      VALUES (?, 1, '静默区', 1, ?, 'free')""", (f"A-1-01{i:02d}", i))


def u(sid):
    return db.get_user_by_sid(sid)


def seat(i):
    return db.list_seats()[i - 1]


def record(tid, rule, title, given, expect, actual, ok, note=""):
    RESULTS.append({"id": tid, "rule": rule, "title": title, "given": given,
                    "expect": expect, "actual": actual, "pass": ok, "note": note})
    print(f"{'PASS' if ok else 'FAIL'} {tid:6s} {rule:9s} {title}  ->  {actual}")


def expect_err(fn, want_rule):
    try:
        fn()
        return False, "未触发任何规则（创建成功）"
    except R.RuleError as e:
        return e.rule == want_rule, f"[{e.rule}] {e.message}"


# --------------------------------------------------------------------- R5
def t01():
    fresh_db()
    s = seat(1)
    S.mark_maintenance(s["id"], "20230001", "插座损坏")
    s = db.get_seat(s["id"])
    ok, act = expect_err(lambda: R.create_reservation(u("20230002"), s, TODAY, S1, S2, NOW), "R5")
    record("TC-01", "R5", "维修座位不可预约", "座位A-1-0101置为maintenance，用户20230002预约13:00–14:00",
           "拒绝，返回R5", act, ok)


# --------------------------------------------------------------------- R1
def t02():
    fresh_db()
    s = seat(1)
    R.create_reservation(u("20230002"), s, TODAY, S1, S2, NOW)
    ok, act = expect_err(lambda: R.create_reservation(u("20230003"), s, TODAY, S1, S2, NOW), "R1")
    record("TC-02", "R1", "同一座位同一时段重复预约", "20230002已约A-1-0101 13:00–14:00；20230003再约同一时段",
           "拒绝，返回R1", act, ok)


def t03():
    fresh_db()
    s = seat(1)
    R.create_reservation(u("20230002"), s, TODAY, S1, S3, NOW)
    ok, act = expect_err(lambda: R.create_reservation(u("20230003"), s, TODAY, S2, S4, NOW), "R1")
    record("TC-03", "R1", "时段部分重叠也判定冲突", "已约13:00–15:00；再约14:00–16:00",
           "拒绝，返回R1", act, ok)


def t04():
    fresh_db()
    s = seat(1)
    R.create_reservation(u("20230002"), s, TODAY, S1, S2, NOW)
    try:
        r = R.create_reservation(u("20230003"), s, TODAY, S2, S3, NOW)
        record("TC-04", "R1", "首尾相接不算冲突（边界用例）", "已约13:00–14:00；再约14:00–15:00",
               "允许创建", f"创建成功，凭证 {r['code']}", True)
    except R.RuleError as e:
        record("TC-04", "R1", "首尾相接不算冲突（边界用例）", "已约13:00–14:00；再约14:00–15:00",
               "允许创建", f"误判为冲突 [{e.rule}]", False)


# --------------------------------------------------------------------- R2
def t05():
    fresh_db()
    R.create_reservation(u("20230001"), seat(1), TODAY, S1, S2, NOW)
    ok, act = expect_err(lambda: R.create_reservation(u("20230001"), seat(2), TODAY, S4, S5, NOW), "R2")
    record("TC-05", "R2", "同一用户同时只能有1个进行中预约", "20230001已有进行中预约，再约另一座位",
           "拒绝，返回R2", act, ok)


def t06():
    fresh_db()
    r = R.create_reservation(u("20230001"), seat(1), TODAY, S1, S2, NOW)
    R.cancel(r["id"], NOW)
    try:
        r2 = R.create_reservation(u("20230001"), seat(2), TODAY, S4, S5, NOW)
        record("TC-06", "R2", "取消后可再次预约", "取消上一笔后再约新座位",
               "允许创建", f"创建成功，凭证 {r2['code']}", True)
    except R.RuleError as e:
        record("TC-06", "R2", "取消后可再次预约", "取消上一笔后再约新座位",
               "允许创建", f"[{e.rule}] {e.message}", False)


# --------------------------------------------------------------------- R4
def t07():
    fresh_db()
    uid = u("20230001")["id"]
    for slot in ((0, 2), (2, 4)):                  # 直接落库模拟当天已完成两次
        r = db.insert_reservation(uid, seat(3)["id"], TODAY, slot[0], slot[1], status="confirmed")
        db.update_reservation_status(r["id"], "completed", closed=True)
    ok, act = expect_err(lambda: R.create_reservation(u("20230001"), seat(4), TODAY, 14, 16, NOW), "R4")
    record("TC-07", "R4", "每人每日上限2次", "当日已有2笔完成记录，再发起第3笔",
           "拒绝，返回R4", act, ok)


def t08():
    fresh_db()
    uid = u("20230001")["id"]
    r = db.insert_reservation(uid, seat(3)["id"], TODAY, 0, 2, status="confirmed")
    db.update_reservation_status(r["id"], "completed", closed=True)
    try:
        r2 = R.create_reservation(u("20230001"), seat(4), TODAY, 14, 16, NOW)
        record("TC-08", "R4", "当日第2笔仍可预约（边界用例）", "当日已有1笔完成记录，再约第2笔",
               "允许创建", f"创建成功，凭证 {r2['code']}", True)
    except R.RuleError as e:
        record("TC-08", "R4", "当日第2笔仍可预约（边界用例）", "当日已有1笔完成记录，再约第2笔",
               "允许创建", f"[{e.rule}] {e.message}", False)


# --------------------------------------------------------------------- R6
def t09():
    fresh_db()
    far = db.add_days(TODAY, 8)
    ok, act = expect_err(lambda: R.create_reservation(u("20230001"), seat(1), far, 12, 14, NOW), "R6")
    record("TC-09", "R6", "超过7天不可预约", f"预约 {far}（T+8）",
           "拒绝，返回R6", act, ok)


def t10():
    fresh_db()
    past = db.add_days(TODAY, -1)
    ok, act = expect_err(lambda: R.create_reservation(u("20230001"), seat(1), past, 12, 14, NOW), "R6")
    record("TC-10", "R6", "过去日期不可预约", f"预约 {past}（T-1）",
           "拒绝，返回R6", act, ok)


def t11():
    fresh_db()
    ok, act = expect_err(lambda: R.create_reservation(u("20230001"), seat(1), TODAY, 8, S1, NOW), "R6-slots")
    record("TC-11", "R6", "当天已过去时段不可预约", "当前12:50，尝试预约12:00–13:00",
           "拒绝", act, ok)


def t12():
    fresh_db()
    ok, act = expect_err(lambda: R.create_reservation(u("20230001"), seat(1), TODAY, S1, S4, NOW), "R6-slots")
    record("TC-12", "R6", "单次预约不得超过2小时", "预约13:00–16:00（3小时）",
           "拒绝", act, ok)


def t13():
    fresh_db()
    ok, act = expect_err(lambda: R.create_reservation(u("20230001"), seat(1), TODAY, S2, S1, NOW), "R6-slots")
    record("TC-13", "R6", "结束时段早于起始时段", "start_slot=14, end_slot=12",
           "拒绝（参数非法）", act, ok)


def t14():
    fresh_db()
    edge = db.add_days(TODAY, 6)
    try:
        r = R.create_reservation(u("20230001"), seat(1), edge, 12, 14, NOW)
        record("TC-14", "R6", "第7天可预约（边界用例）", f"预约 {edge}（T+6，窗口最后一天）",
               "允许创建", f"创建成功，凭证 {r['code']}", True)
    except R.RuleError as e:
        record("TC-14", "R6", "第7天可预约（边界用例）", f"预约 {edge}（T+6）",
               "允许创建", f"[{e.rule}] {e.message}", False)


# --------------------------------------------------------------------- 状态机
def t15():
    fresh_db()
    r = R.create_reservation(u("20230001"), seat(1), TODAY, S1, S2, NOW)
    ok = r["status"] == "confirmed"
    record("TC-15", "状态机", "下单后 created 立即确认 confirmed", "正常下单",
           "status=confirmed", f"status={r['status']}，凭证 {r['code']}", ok)


def t16():
    fresh_db()
    r = R.create_reservation(u("20230001"), seat(1), TODAY, S1, S2, NOW)
    r2 = R.checkin(r["id"], NOW + timedelta(minutes=15))
    ok = r2["status"] == "checked_in" and r2["checkin_at"]
    record("TC-16", "状态机+R3", "开始后15分钟内可签到", "13:05 对13:00开始的预约签到",
           "status=checked_in", f"status={r2['status']}，签到时间={r2['checkin_at']}", ok)


def t17():
    fresh_db()
    r = R.create_reservation(u("20230001"), seat(1), TODAY, S1, S2, NOW)
    ok, act = expect_err(lambda: R.checkin(r["id"], NOW - timedelta(minutes=10)), "R3")
    record("TC-17", "R3", "未到开始时间不可签到", "12:50 对13:00的预约签到",
           "拒绝，返回R3", act, ok)


def t18():
    fresh_db()
    r = R.create_reservation(u("20230001"), seat(1), TODAY, S1, S2, NOW)
    ok, act = expect_err(lambda: R.checkin(r["id"], NOW + timedelta(minutes=30)), "R3")
    record("TC-18", "R3", "超过15分钟签到时限不可签到", "13:20 对13:00开始的预约签到",
           "拒绝，返回R3", act, ok)


def t19():
    fresh_db()
    r = R.create_reservation(u("20230001"), seat(1), TODAY, S1, S2, NOW)
    exp, _ = R.sweep_expired(NOW + timedelta(minutes=26))
    after = db.get_reservation(r["id"])
    ok = after["status"] == "expired" and exp == 1
    record("TC-19", "R3", "超时未签到自动置为expired", "13:16 触发扫描（签到截止13:15）",
           "status=expired", f"status={after['status']}，本次过期 {exp} 条", ok)


def t20():
    fresh_db()
    r = R.create_reservation(u("20230001"), seat(1), TODAY, S1, S2, NOW)
    R.checkin(r["id"], NOW + timedelta(minutes=15))
    _, comp = R.sweep_expired(NOW + timedelta(hours=1, minutes=15))
    after = db.get_reservation(r["id"])
    ok = after["status"] == "completed" and comp == 1
    record("TC-20", "状态机", "签到后到点自动completed", "14:05 触发扫描（预约14:00结束）",
           "status=completed", f"status={after['status']}，本次完成 {comp} 条", ok)


def t21():
    fresh_db()
    r = R.create_reservation(u("20230001"), seat(1), TODAY, S1, S2, NOW)
    r2 = R.cancel(r["id"], NOW)
    ok = r2["status"] == "cancelled" and r2["closed_at"]
    record("TC-21", "状态机", "confirmed可取消", "对13:00的预约执行取消",
           "status=cancelled", f"status={r2['status']}", ok)


def t22():
    fresh_db()
    r = R.create_reservation(u("20230001"), seat(1), TODAY, S1, S2, NOW)
    R.checkin(r["id"], NOW + timedelta(minutes=15))
    ok, act = expect_err(lambda: R.cancel(r["id"], NOW + timedelta(minutes=5)), "S1")
    record("TC-22", "状态机", "已签到不可取消", "对checked_in的预约执行取消",
           "拒绝，返回S1", act, ok)


def t23():
    fresh_db()
    r = R.create_reservation(u("20230001"), seat(1), TODAY, S1, S2, NOW)
    R.sweep_expired(NOW + timedelta(minutes=26))
    ok, act = expect_err(lambda: R.checkin(r["id"], NOW + timedelta(minutes=27)), "S2")
    record("TC-23", "状态机", "过期后不可再签到", "对expired的预约签到",
           "拒绝，返回S2", act, ok)


def main():
    for fn in (t01, t02, t03, t04, t05, t06, t07, t08, t09, t10, t11, t12, t13, t14,
               t15, t16, t17, t18, t19, t20, t21, t22, t23):
        try:
            fn()
        except Exception as e:               # 用例自身异常也要记录，不能静默跳过
            record(fn.__name__, "-", "用例执行异常", "-", "-", f"{type(e).__name__}: {e}", False)
    total = len(RESULTS)
    passed = sum(1 for r in RESULTS if r["pass"])
    summary = {"total": total, "passed": passed, "failed": total - passed,
               "pass_rate": round(passed / total * 100, 1),
               "base_time": NOW.strftime("%Y-%m-%d %H:%M"), "results": RESULTS}
    with open(os.path.join(HERE, "test_results.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"\n合计 {total} 条，通过 {passed} 条，通过率 {summary['pass_rate']}%")
    shutil.rmtree(TMPDIR, ignore_errors=True)
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())

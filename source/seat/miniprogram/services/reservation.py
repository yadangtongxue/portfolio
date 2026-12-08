# -*- coding: utf-8 -*-
"""services/reservation.py —— 预约业务规则层（系统核心）

六条业务规则全部实现为可独立调用的判定函数，测试用例直接调用它们：

    R1 同一座位同一时段不可重复预约      -> check_rules() 中的 find_seat_conflicts
    R2 单个用户同一时刻只能有 1 个进行中预约 -> find_active_by_user
    R3 开始后 15 分钟未签到自动 expired   -> sweep_expired()
    R4 每人每日预约上限 2 次            -> count_user_day
    R5 维修座位不可预约                 -> seat.is_bookable
    R6 只能预约当前时间之后 7 天内时段    -> 日期区间判定

状态机：created -> confirmed -> checked_in -> completed
                └-> cancelled      └-> expired
"""
from datetime import timedelta

from utils import db
from services import seat as seat_svc

MAX_SLOTS_PER_ORDER = 4        # 单次最长连续 2 小时（30 分钟 × 4）
CHECKIN_GRACE_MINUTES = 15     # 开始后 15 分钟内必须签到
MAX_ORDERS_PER_DAY = 2         # 每人每日上限
MAX_AHEAD_DAYS = 7             # 只能预约未来 7 天内


class RuleError(Exception):
    """业务规则校验失败。rule 字段即规则编号，便于测试断言。"""

    def __init__(self, rule, message):
        super().__init__(message)
        self.rule = rule
        self.message = message


# ------------------------------------------------------------------ R6 日期窗口
def check_date_window(date_str, now_dt=None):
    """R6：只能预约「当前时间之后 7 天内」的时段。

    返回 (ok, msg)。当天可约，超过 today+6 拒绝（合计 7 个自然日，含当天）。
    """
    now_dt = now_dt or db.now()
    today = db.today_str(now_dt)
    if date_str < today:
        return False, "不能预约过去的日期"
    if date_str > db.add_days(today, MAX_AHEAD_DAYS - 1):
        return False, f"只能预约未来 {MAX_AHEAD_DAYS} 天内的座位"
    return True, ""


# ------------------------------------------------------------------ 时段合法性
def check_slot_range(date_str, start_slot, end_slot, now_dt=None):
    """时段边界校验：0 <= start < end <= 28，单次不超过 4 个时段，且不早于当前时刻。"""
    if not (0 <= start_slot < end_slot <= db.TOTAL_SLOTS):
        return False, "时段参数非法"
    if end_slot - start_slot > MAX_SLOTS_PER_ORDER:
        return False, f"单次预约最长 {MAX_SLOTS_PER_ORDER * 30} 分钟"
    now_dt = now_dt or db.now()
    if date_str == db.today_str(now_dt):
        cur = db.current_slot(now_dt)
        if cur is not None and start_slot < cur:
            return False, "不能预约已经过去的时段"
    return True, ""


# ------------------------------------------------------------------ 规则汇总
def check_rules(user, seat, date_str, start_slot, end_slot, now_dt=None):
    """依次校验 R6 → R5 → R1 → R2 → R4，返回 [(规则编号, 说明)]，空列表表示全部通过。

    顺序即优先级：先判断「能不能约这个时间」，再判断「这个座位行不行」，
    最后判断「这个人还有没有额度」。这样错误提示最贴近用户操作路径。
    """
    now_dt = now_dt or db.now()
    errors = []

    ok, msg = check_date_window(date_str, now_dt)
    if not ok:
        errors.append(("R6", msg))

    ok, msg = check_slot_range(date_str, start_slot, end_slot, now_dt)
    if not ok:
        errors.append(("R6-slots", msg))

    if not seat_svc.is_bookable(seat):
        errors.append(("R5", "该座位正在维修，暂不可预约"))

    if seat:
        conflicts = db.find_seat_conflicts(seat["id"], date_str, start_slot, end_slot)
        if conflicts:
            c = conflicts[0]
            errors.append(("R1", "该座位在 %s–%s 已被预约" % (
                db.slot_to_time(c["start_slot"]), db.slot_to_time(c["end_slot"]))))

    actives = [r for r in db.find_active_by_user(user["id"])
               if r["status"] in ("confirmed", "checked_in")]
    if actives:
        a = actives[0]
        errors.append(("R2", "你已有进行中的预约（%s %s %s–%s），请先完成或取消" % (
            a["seat_code"], a["date"], db.slot_to_time(a["start_slot"]),
            db.slot_to_time(a["end_slot"]))))

    used = db.count_user_day(user["id"], date_str)
    if used >= MAX_ORDERS_PER_DAY:
        errors.append(("R4", f"每人每日最多预约 {MAX_ORDERS_PER_DAY} 次，当日已用 {used} 次"))

    return errors


# ------------------------------------------------------------------ 下单
def create_reservation(user, seat, date_str, start_slot, end_slot, now_dt=None):
    """创建预约：校验 → 落库(created) → 确认(confirmed)。校验失败抛 RuleError。"""
    errors = check_rules(user, seat, date_str, start_slot, end_slot, now_dt)
    if errors:
        raise RuleError(errors[0][0], errors[0][1])
    res = db.insert_reservation(user["id"], seat["id"], date_str,
                                int(start_slot), int(end_slot), status="created")
    return confirm(res["id"])


def confirm(reservation_id):
    """created -> confirmed"""
    return db.update_reservation_status(reservation_id, "confirmed")


def cancel(reservation_id, now_dt=None):
    """confirmed / created -> cancelled。已签到的预约不允许取消。"""
    res = db.get_reservation(reservation_id)
    if not res:
        raise RuleError("S0", "预约不存在")
    if res["status"] not in ("created", "confirmed"):
        raise RuleError("S1", f"当前状态（{res['status']}）不可取消")
    return db.update_reservation_status(reservation_id, "cancelled", closed=True, at=now_dt)


def checkin(reservation_id, now_dt=None):
    """签到：confirmed -> checked_in，窗口为 [开始时刻, 开始+15min]。"""
    now_dt = now_dt or db.now()
    res = db.get_reservation(reservation_id)
    if not res:
        raise RuleError("S0", "预约不存在")
    if res["status"] != "confirmed":
        raise RuleError("S2", f"当前状态（{res['status']}）不可签到")

    start = db.datetime_of(res["date"], res["start_slot"])
    deadline = start + timedelta(minutes=CHECKIN_GRACE_MINUTES)
    if now_dt < start:
        raise RuleError("R3", "还未到预约开始时间，暂不能签到")
    if now_dt > deadline:
        raise RuleError("R3", "已超过 15 分钟签到时限，预约已失效")
    return db.set_checkin(reservation_id, at=now_dt)


# ------------------------------------------------------------------ 自动流转
def sweep_expired(now_dt=None):
    """R3：开始后 15 分钟仍未签到 → expired；已签到的到点 → completed。

    返回 (过期条数, 完成条数)。由 Web 层在每次请求前调用，等价于定时任务。
    """
    now_dt = now_dt or db.now()
    expired, completed = 0, 0
    for res in db.confirmed_unstarted_or_started():
        start = db.datetime_of(res["date"], res["start_slot"])
        if now_dt > start + timedelta(minutes=CHECKIN_GRACE_MINUTES):
            db.update_reservation_status(res["id"], "expired", closed=True, at=now_dt)
            expired += 1
    for res in db.checked_in_all():
        end = db.datetime_of(res["date"], res["end_slot"])
        if now_dt >= end:
            db.update_reservation_status(res["id"], "completed", closed=True, at=now_dt)
            completed += 1
    return expired, completed


def status_text(status):
    return {
        "created": "待确认", "confirmed": "待签到", "checked_in": "使用中",
        "completed": "已完成", "cancelled": "已取消", "expired": "已失效",
    }.get(status, status)


def export_rows(date_str=None):
    """导出当日预约清单（管理端）"""
    return db.list_all_reservations(date_str=date_str)

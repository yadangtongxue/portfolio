# -*- coding: utf-8 -*-
"""services/seat.py —— 座位业务规则层

只做「座位」相关判定：可用性、四态展示、维修标记。
不涉及预约冲突（那属于 services/reservation.py）。
"""
from utils import db

STATE_FREE = "free"
STATE_RESERVED = "reserved"
STATE_IN_USE = "in_use"
STATE_MAINT = "maintenance"

STATE_TEXT = {
    STATE_FREE: "空闲",
    STATE_RESERVED: "已预约",
    STATE_IN_USE: "使用中",
    STATE_MAINT: "维修",
}


def floors():
    return sorted({s["floor"] for s in db.list_seats()})


def areas(floor=None):
    return sorted({s["area"] for s in db.list_seats(floor=floor)})


def is_bookable(seat):
    """R5：维修状态座位不可预约。"""
    return bool(seat) and seat["status"] != STATE_MAINT


def seat_state_map(date_str, start_slot, end_slot):
    """返回 {seat_id: 四态}，用于座位地图着色。

    优先级：维修 > 使用中（已签到且正在使用）> 已预约 > 空闲
    """
    busy = db.busy_seat_ids(date_str, start_slot, end_slot)
    states = {}
    for seat in db.list_seats():
        if seat["status"] == STATE_MAINT:
            states[seat["id"]] = STATE_MAINT
        elif seat["id"] in busy:
            states[seat["id"]] = STATE_IN_USE if busy[seat["id"]] == "checked_in" else STATE_RESERVED
        else:
            states[seat["id"]] = STATE_FREE
    return states


def mark_maintenance(seat_id, operator, reason="设备故障"):
    seat = db.get_seat(seat_id)
    if not seat:
        return False, "座位不存在"
    if seat["status"] == STATE_MAINT:
        return False, "该座位已是维修状态"
    db.set_seat_status(seat_id, STATE_MAINT, operator, reason)
    return True, "已标记为维修"


def restore_seat(seat_id, operator, reason="维修完成"):
    seat = db.get_seat(seat_id)
    if not seat:
        return False, "座位不存在"
    if seat["status"] != STATE_MAINT:
        return False, "该座位不是维修状态"
    db.set_seat_status(seat_id, STATE_FREE, operator, reason)
    return True, "已恢复可用"


def group_by_area(seat_list):
    grouped = {}
    for s in seat_list:
        grouped.setdefault(s["area"], []).append(s)
    return grouped

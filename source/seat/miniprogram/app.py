# -*- coding: utf-8 -*-
"""app.py —— 校园自习室座位预约系统（Flask 入口）

分层：views(模板) -> app.py(路由/会话) -> services(业务规则) -> utils(db 数据访问)
启动：python app.py    默认 http://127.0.0.1:5000
"""
import csv
import io
import mimetypes
import os
import sys
from datetime import timedelta

# Windows 注册表会把 .css 映射为 application/x-css，浏览器会拒绝应用该样式表，
# 这里显式覆盖为标准的 MIME 类型，保证样式正常加载。
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/javascript", ".js")

from flask import (Flask, Response, flash, redirect, render_template, request,
                   session, url_for)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services import reservation as res_svc          # noqa: E402
from services import seat as seat_svc                # noqa: E402
from utils import db, mock                           # noqa: E402

app = Flask(__name__, template_folder="views", static_folder="static")
app.secret_key = "usst-seat-reservation-2026"


# ------------------------------------------------------------------ 基础设施
@app.before_request
def _sweep():
    """R3：每次请求前推进状态机（未签到过期 / 到点完成），替代独立定时任务。"""
    if request.endpoint != "static":
        res_svc.sweep_expired()


def current_user():
    uid = session.get("uid")
    if not uid:
        return None
    return db.query_one("SELECT * FROM user WHERE id = ?", (uid,))


def login_required(view):
    def wrapper(*a, **kw):
        if not current_user():
            flash("请先登录")
            return redirect(url_for("login"))
        return view(*a, **kw)
    wrapper.__name__ = view.__name__
    return wrapper


def slot_options():
    return [(i, f"{db.slot_to_time(i)}–{db.slot_to_time(i + 1)}") for i in range(db.TOTAL_SLOTS)]


@app.context_processor
def inject_globals():
    return {"user": current_user(), "slot_options": slot_options(),
            "status_text": res_svc.status_text, "state_text": seat_svc.STATE_TEXT}


# ------------------------------------------------------------------ 登录
@app.route("/")
def index():
    return redirect(url_for("seatmap") if current_user() else url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        sid = (request.form.get("student_id") or "").strip()
        name = (request.form.get("name") or "").strip()
        if not (sid.isdigit() and 8 <= len(sid) <= 12):
            flash("学号应为 8~12 位数字")
            return render_template("login.html", sid=sid, name=name)
        if not name:
            flash("请填写姓名")
            return render_template("login.html", sid=sid, name=name)
        u = db.get_user_by_sid(sid)
        if u is None:                      # 首次登录即注册
            u = db.create_user(sid, name, 0)
            flash(f"注册成功，欢迎 {u['name']}")
        elif u["name"] != name:            # 姓名与学号不匹配，拒绝登录
            flash("姓名与学号不匹配，请检查后重试")
            return render_template("login.html", sid=sid, name=name)
        else:
            flash(f"欢迎回来，{u['name']}")
        session["uid"] = u["id"]
        return redirect(url_for("seatmap"))
    return render_template("login.html", sid="", name="")


@app.route("/demo/<sid>")
def demo_login(sid):
    """演示快捷登录：仅用于本地截图与验收，生产环境应删除。"""
    u = db.get_user_by_sid(sid)
    if not u:
        flash("演示账号不存在")
        return redirect(url_for("login"))
    session["uid"] = u["id"]
    return redirect(request.args.get("next") or url_for("seatmap"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ------------------------------------------------------------------ 座位地图
@app.route("/seatmap")
@login_required
def seatmap():
    floor = int(request.args.get("floor", 1))
    all_seats = db.list_seats(floor=floor)
    area = request.args.get("area") or (all_seats[0]["area"] if all_seats else "")
    date_str = request.args.get("date") or db.today_str()
    cur = db.current_slot()
    start = int(request.args.get("start", 0 if cur is None else cur))
    start = max(0, min(start, db.TOTAL_SLOTS - 1))
    end = min(start + 2, db.TOTAL_SLOTS)

    seats = [s for s in all_seats if s["area"] == area]
    states = seat_svc.seat_state_map(date_str, start, end)
    rows = {}
    for s in seats:
        rows.setdefault(s["row_no"], []).append(s)
    grid = [sorted(rows[k], key=lambda x: x["col_no"]) for k in sorted(rows)]

    stat = {k: sum(1 for s in seats if states[s["id"]] == k) for k in seat_svc.STATE_TEXT}
    return render_template("seatmap.html", floor=floor, area=area, date=date_str,
                           start=start, end=end, grid=grid, states=states, stat=stat,
                           floors=seat_svc.floors(),
                           areas=seat_svc.areas(floor), cur=cur)


# ------------------------------------------------------------------ 预约
@app.route("/reserve", methods=["GET", "POST"])
@login_required
def reserve():
    u = current_user()
    if request.method == "POST":
        seat = db.get_seat(int(request.form["seat_id"]))
        date_str = request.form["date"]
        s = int(request.form["start_slot"])
        e = int(request.form["end_slot"])
        try:
            r = res_svc.create_reservation(u, seat, date_str, s, e)
            flash(f"预约成功，凭证号 {r['code']}，请于 {db.slot_to_time(s)} 后 15 分钟内签到")
            return redirect(url_for("myorders"))
        except res_svc.RuleError as ex:
            flash(f"[{ex.rule}] {ex.message}")
            return redirect(url_for("reserve", seat_id=seat["id"], date=date_str, start=s))

    sid = request.args.get("seat_id")
    seat = db.get_seat(int(sid)) if sid else None
    date_str = request.args.get("date") or db.today_str()
    cur = db.current_slot()
    start = request.args.get("start")
    start = int(start) if start is not None else (0 if cur is None else cur)
    end = min(start + 2, db.TOTAL_SLOTS)
    taken = []
    if seat:
        taken = [(r["start_slot"], r["end_slot"]) for r in
                 db.query("""SELECT start_slot, end_slot FROM reservation
                             WHERE seat_id = ? AND date = ?
                               AND status IN ('created','confirmed','checked_in')""",
                          (seat["id"], date_str))]
    return render_template("reserve.html", seat=seat, date=date_str, start=start,
                           end=end, taken=taken, today=db.today_str(),
                           last_day=db.add_days(db.today_str(), res_svc.MAX_AHEAD_DAYS - 1))


# ------------------------------------------------------------------ 我的预约
@app.route("/myorders")
@login_required
def myorders():
    u = current_user()
    items = db.list_user_reservations(u["id"])
    now = db.now()
    for it in items:
        start = db.datetime_of(it["date"], it["start_slot"])
        it["can_checkin"] = (it["status"] == "confirmed"
                             and start <= now <= start + timedelta(minutes=15))
        it["can_cancel"] = it["status"] in ("created", "confirmed")
        it["start_text"] = db.slot_to_time(it["start_slot"])
        it["end_text"] = db.slot_to_time(it["end_slot"])
    return render_template("myorders.html", items=items)


@app.route("/orders/<int:rid>/checkin", methods=["POST"])
@login_required
def do_checkin(rid):
    try:
        res_svc.checkin(rid)
        flash("签到成功，祝学习愉快")
    except res_svc.RuleError as ex:
        flash(f"[{ex.rule}] {ex.message}")
    return redirect(url_for("myorders"))


@app.route("/orders/<int:rid>/cancel", methods=["POST"])
@login_required
def do_cancel(rid):
    try:
        res_svc.cancel(rid)
        flash("已取消预约")
    except res_svc.RuleError as ex:
        flash(f"[{ex.rule}] {ex.message}")
    return redirect(url_for("myorders"))


# ------------------------------------------------------------------ 管理端
@app.route("/admin")
@login_required
def admin():
    u = current_user()
    if not u["is_admin"]:
        flash("仅管理员可访问")
        return redirect(url_for("seatmap"))
    date_str = request.args.get("date") or db.today_str()
    rows = db.list_all_reservations(date_str=date_str)
    for r in rows:
        r["start_text"] = db.slot_to_time(r["start_slot"])
        r["end_text"] = db.slot_to_time(r["end_slot"])
    seats = db.list_seats()
    maint = [s for s in seats if s["status"] == "maintenance"]
    stat = {}
    for r in rows:
        stat[r["status"]] = stat.get(r["status"], 0) + 1
    return render_template("admin.html", rows=rows, date=date_str, seats=seats,
                           maint=maint, stat=stat, logs=db.list_seat_logs(8))


@app.route("/admin/seat/toggle", methods=["POST"])
@login_required
def toggle_seat():
    u = current_user()
    if not u["is_admin"]:
        flash("仅管理员可操作")
        return redirect(url_for("seatmap"))
    seat_id = int(request.form["seat_id"])
    seat = db.get_seat(seat_id)
    if seat["status"] == "maintenance":
        ok, msg = seat_svc.restore_seat(seat_id, u["student_id"])
    else:
        ok, msg = seat_svc.mark_maintenance(seat_id, u["student_id"],
                                            request.form.get("reason") or "管理员标记")
    flash(msg)
    return redirect(url_for("admin", date=request.form.get("date") or db.today_str()))


@app.route("/admin/export.csv")
@login_required
def export_csv():
    u = current_user()
    if not u["is_admin"]:
        return Response("forbidden", status=403)
    date_str = request.args.get("date") or db.today_str()
    rows = db.list_all_reservations(date_str=date_str)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["预约号", "凭证号", "学号", "姓名", "座位", "楼层", "区域",
                "开始", "结束", "状态", "创建时间"])
    for r in rows:
        w.writerow([r["id"], r["code"], r["student_id"], r["user_name"], r["seat_code"],
                    r["floor"], r["area"], db.slot_to_time(r["start_slot"]),
                    db.slot_to_time(r["end_slot"]), res_svc.status_text(r["status"]),
                    r["created_at"]])
    data = "\ufeff" + buf.getvalue()          # BOM，避免 Excel 中文乱码
    return Response(data, mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition":
                             f"attachment; filename=reservations_{date_str}.csv"})


if __name__ == "__main__":
    mock.init_all()
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)

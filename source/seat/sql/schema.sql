-- ============================================================
-- 校园自习室座位预约系统 —— SQLite 建表脚本
-- 表：user / seat / reservation / seat_status_log
-- 时段模型：每天 08:00–22:00，按 30 分钟切分为 28 个时段，slot=0 表示 08:00–08:30
-- ============================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS seat_status_log;
DROP TABLE IF EXISTS reservation;
DROP TABLE IF EXISTS seat;
DROP TABLE IF EXISTS user;

-- 1. 用户表
CREATE TABLE user (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id  TEXT    NOT NULL UNIQUE,          -- 学号，8~12 位数字
    name        TEXT    NOT NULL,                 -- 姓名
    is_admin    INTEGER NOT NULL DEFAULT 0
                CHECK (is_admin IN (0, 1)),       -- 1=管理员
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- 2. 座位表
CREATE TABLE seat (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    code       TEXT    NOT NULL UNIQUE,           -- 座位编号，如 A-1-03
    floor      INTEGER NOT NULL,                  -- 楼层 1/2/3
    area       TEXT    NOT NULL,                  -- 区域：静默区/研讨区/靠窗区
    row_no     INTEGER NOT NULL,                  -- 行
    col_no     INTEGER NOT NULL,                  -- 列
    status     TEXT    NOT NULL DEFAULT 'free'
               CHECK (status IN ('free', 'maintenance')),  -- 座位本身的物理状态
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- 3. 预约表
CREATE TABLE reservation (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES user(id),
    seat_id    INTEGER NOT NULL REFERENCES seat(id),
    date       TEXT    NOT NULL,                  -- 预约日期 YYYY-MM-DD
    start_slot INTEGER NOT NULL
               CHECK (start_slot >= 0 AND start_slot < 28),
    end_slot   INTEGER NOT NULL
               CHECK (end_slot > 0 AND end_slot <= 28),
    status     TEXT    NOT NULL DEFAULT 'created'
               CHECK (status IN ('created', 'confirmed', 'checked_in',
                                 'completed', 'cancelled', 'expired')),
    code       TEXT    NOT NULL UNIQUE,           -- 签到凭证编号
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    checkin_at TEXT,                              -- 实际签到时间
    closed_at  TEXT,                              -- 取消/过期/完成时间
    CHECK (end_slot > start_slot)
);

CREATE INDEX idx_res_seat_date ON reservation (seat_id, date);
CREATE INDEX idx_res_user_date ON reservation (user_id, date);
CREATE INDEX idx_res_status    ON reservation (status);

-- 4. 座位状态变更日志表
CREATE TABLE seat_status_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    seat_id     INTEGER NOT NULL REFERENCES seat(id),
    from_status TEXT    NOT NULL,
    to_status   TEXT    NOT NULL,
    operator    TEXT    NOT NULL,                 -- 操作人（学号）
    reason      TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

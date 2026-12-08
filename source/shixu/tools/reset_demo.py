"""把演示账号恢复到初始状态，便于重复截图/演示。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.core.db import get_conn, init_db  # noqa: E402

with get_conn() as conn:
    conn.execute("DELETE FROM medals WHERE uid='demo'")
    conn.execute("DELETE FROM notes WHERE uid='demo'")
    conn.execute("DELETE FROM quiz_logs WHERE uid='demo'")
    conn.execute("DELETE FROM users WHERE uid='demo'")
init_db()
print("demo 已重置")

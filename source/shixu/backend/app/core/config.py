"""应用配置：路径、常量与运行参数。"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/
APP_DIR = BASE_DIR / "app"
DATA_DIR = APP_DIR / "data"
DB_PATH = DATA_DIR / "shixu.db"
FRONTEND_DIR = BASE_DIR.parent / "frontend"

APP_NAME = "时序 · 二十四节气跨模态知识出版平台"
APP_VERSION = "1.0.0"
API_PREFIX = "/api"

# 日历顺序的节气交界点：(月, 日, 节气id)，用于「今日节气」推算
TERM_START = [
    (1, 5, 23), (1, 20, 24), (2, 4, 1), (2, 19, 2), (3, 6, 3), (3, 21, 4),
    (4, 5, 5), (4, 20, 6), (5, 6, 7), (5, 21, 8), (6, 6, 9), (6, 21, 10),
    (7, 7, 11), (7, 23, 12), (8, 8, 13), (8, 23, 14), (9, 8, 15), (9, 23, 16),
    (10, 8, 17), (10, 23, 18), (11, 7, 19), (11, 22, 20), (12, 7, 21), (12, 22, 22),
]

# 等级体系：积分 -> 称号
LEVELS = [
    (0, "初识节气"), (60, "观候之人"), (150, "知时者"),
    (300, "顺天工"), (500, "通四时"), (800, "时序掌印人"),
]

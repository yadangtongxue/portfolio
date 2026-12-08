"""时序 · 二十四节气跨模态知识出版平台 —— 应用入口。

启动：python run.py    →  http://127.0.0.1:8000
接口文档：http://127.0.0.1:8000/docs
"""
import mimetypes

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api import router
from .core.config import APP_NAME, APP_VERSION, FRONTEND_DIR
from .core.db import init_db

# Windows 注册表会把 .css 映射为 application/x-css、.js 映射为非标准类型，
# 浏览器按 MIME 严格校验时会拒绝应用样式与模块，这里显式纠正。
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("image/svg+xml", ".svg")

app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="面向传统节气文化的跨模态出版案例：内容层（节气/物候/诗词）＋ 服务层（检索/问答/推荐）"
                "＋ 体验层（可视化/游戏化）。",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup():
    init_db()


@app.get("/api/meta", tags=["系统"], summary="平台元信息")
def meta():
    return {
        "name": APP_NAME, "version": APP_VERSION,
        "modules": ["节气内容", "知识可视化", "知识服务", "出版游戏化", "个人中心"],
        "modalities": ["文本", "图像", "声音", "数据", "网络关系"],
    }


app.include_router(router, prefix="/api")

# 前端为纯静态资源，与 API 同源部署，实现「一条命令跑通前后端」
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="web")


@app.get("/healthz", include_in_schema=False)
def healthz():
    return FileResponse(str(FRONTEND_DIR / "index.html"))

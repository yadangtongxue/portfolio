"""一键启动脚本：自动选择可用端口并打印访问地址。"""
import sys
import webbrowser
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    port = 8000
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])
    print("=" * 56)
    print("  时序 · 二十四节气跨模态知识出版平台")
    print(f"  前台页面  http://127.0.0.1:{port}/")
    print(f"  接口文档  http://127.0.0.1:{port}/docs")
    print("=" * 56)
    try:
        webbrowser.open(f"http://127.0.0.1:{port}/")
    except Exception:
        pass
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, reload=False)

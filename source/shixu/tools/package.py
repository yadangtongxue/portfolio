"""打包交付物：重置演示数据 → 复制工程 → 生成源码 zip。"""
import tempfile
import os
import shutil
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.core.db import get_conn, init_db  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DESK = Path(r".\design\跨模态出版案例_时序")
IGNORE = {"__pycache__", ".pytest_cache", ".git", "node_modules", "shots_tmp"}


def reset_db():
    """删除访客数据并重建演示账号，使交付环境与设计书截图一致。"""
    with get_conn() as conn:
        conn.execute("DELETE FROM medals")
        conn.execute("DELETE FROM notes")
        conn.execute("DELETE FROM quiz_logs")
        conn.execute("DELETE FROM users")
    init_db()
    print("数据库已重置")


def copy_tree(src: Path, dst: Path):
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*IGNORE))


def main():
    reset_db()
    DESK.mkdir(parents=True, exist_ok=True)

    copy_tree(ROOT, DESK / "源码")

    # 设计书与预览 PDF 放在最外层，方便直接提交
    shutil.copy2(ROOT / "docs" / "时序-跨模态出版案例设计书.docx",
                 DESK / "时序-跨模态出版案例设计书.docx")
    pdf = Path(tempfile.gettempdir()) / "doc_preview.pdf"
    if pdf.exists():
        shutil.copy2(pdf, DESK / "设计书-预览（仅供核对，提交请用 docx）.pdf")

    # 源码 zip（不含运行库与数据库，首次启动自动生成）
    zpath = DESK / "时序-案例源码.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in IGNORE]
            for f in files:
                if f.endswith((".pyc", ".db", ".pdf", ".zip", ".docx")):
                    continue
                if f.startswith("~$"):
                    continue
                full = Path(folder) / f
                rel = full.relative_to(ROOT)
                if str(rel).startswith("docs" + os.sep + "shots"):
                    continue          # 截图已内嵌于设计书，避免 zip 过大
                z.write(full, rel)

    print("交付目录：", DESK)
    for item in sorted(DESK.iterdir()):
        size = item.stat().st_size if item.is_file() else sum(
            f.stat().st_size for f in item.rglob("*") if f.is_file())
        print(f"  {item.name:42s} {size / 1024:8.1f} KB")


if __name__ == "__main__":
    main()

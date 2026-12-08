@echo off
chcp 65001 >nul
title 时序 · 二十四节气跨模态知识出版平台
cd /d "%~dp0backend"

echo ============================================
echo   时序 · 二十四节气跨模态知识出版平台
echo   前台  http://127.0.0.1:8000/
echo   文档  http://127.0.0.1:8000/docs
echo ============================================

where python >nul 2>nul
if %errorlevel%==0 (
    python run.py
) else (
    py -3 run.py
)

pause

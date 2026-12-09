@echo off
chcp 65001 >nul

:: 进入当前脚本所在的目录（也就是项目根目录）
cd /d "%~dp0"

:: 激活虚拟环境
call .venv\Scripts\activate.bat

:: 打印提示
echo =========================================
echo 虚拟环境已激活！当前目录：%cd%
echo 你可以直接敲 python -m yunshu.cli --metrics
echo =========================================

:: 关键：执行完毕后不要关闭窗口，保留命令行
cmd /k
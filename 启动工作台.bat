@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
set "venv=.venv\Scripts\python.exe"
set "check=import sys; sys.exit(sys.version_info < (3, 11))"
if exist ".venv\" goto check_venv

py -3 -c "%check%" >nul 2>&1
if not errorlevel 1 (
    py -3 -m venv .venv || goto failed
    goto check_venv
)
python -c "%check%" >nul 2>&1
if errorlevel 1 (
    echo 请先安装 Python 3.11 或更新版本，再次双击启动。
    goto failed
)
python -m venv .venv || goto failed

:
heck_venv
"%venv%" -c "%check%" >nul 2>&1
if errorlevel 1 (
    echo 当前 .venv 不可用，请将它改名后重新启动。
    goto failed
)
"%venv%" -c "from importlib.metadata import version; from packaging.requirements import Requirement; reqs = [Requirement(s.strip()) for s in open('requirements.txt', encoding='utf-8') if s.strip()]; exit(not all(version(r.name) in r.specifier for r in reqs))" 2>nul
if errorlevel 1 (
    echo 正在为 AI Asset Studio 安装依赖…
    "%venv%" -m pip install -r requirements.txt || goto failed
)

"%venv%" -m streamlit run app.py --server.address 127.0.0.1 %*
if errorlevel 1 goto failed
popd
exit /b 0

:failed
popd
echo 启动失败，请查看上面的提示。
pause
exit /b 1

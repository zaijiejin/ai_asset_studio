#!/bin/bash
set -eu
cd -- "$(dirname "$0")"

fail() {
    echo "$1" >&2
    if [[ -t 0 ]]; then read -r -p "按回车键关闭…" || true; fi
    exit 1
}

venv=.venv/bin/python
version_check='import sys; sys.exit(sys.version_info < (3, 11))'
if [[ ! -d .venv ]]; then
    # Finder can start Terminal without the Homebrew bin directories on PATH.
    export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"
    interpreter=
    for candidate in python3 python3.15 python3.14 python3.13 python3.12 python3.11 python \
        "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3.12"; do
        if "$candidate" -c "$version_check" 2>/dev/null; then
            interpreter="$candidate"
            break
        fi
    done
    [[ -n "$interpreter" ]] || fail "请先安装 Python 3.11 或更新版本，再次双击启动。"
    "$interpreter" -m venv .venv || fail "创建 .venv 失败，请检查项目目录权限。"
fi

"$venv" -c "$version_check" 2>/dev/null || fail "当前 .venv 不可用，请将它改名后重新启动。"
if ! "$venv" -c 'from importlib.metadata import version; from packaging.requirements import Requirement; reqs = [Requirement(s.strip()) for s in open("requirements.txt", encoding="utf-8") if s.strip()]; exit(not all(version(r.name) in r.specifier for r in reqs))' 2>/dev/null; then
    echo "正在为 AI Asset Studio 安装依赖…"
    "$venv" -m pip install -r requirements.txt || fail "安装依赖失败，请检查网络后重试。"
fi

exec "$venv" -m streamlit run app.py --server.address 127.0.0.1 "$@"

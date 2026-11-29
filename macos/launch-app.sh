#!/usr/bin/env bash
# Called by ListeningX.app (Finder) — no Terminal window.
# Logs go to ~/Library/Application Support/ListeningX (TCC-safe for Desktop apps).
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"
export LANG="${LANG:-en_US.UTF-8}"

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
START="$ROOT/start.sh"
SUPPORT="${HOME}/Library/Application Support/ListeningX"
STARTUP_LOG="$SUPPORT/logs/startup.log"
mkdir -p "$SUPPORT/logs" "$SUPPORT/runtime"

alert_fail() {
  local detail="${1:-}"
  local msg="请查看 ListeningX 日志。

${STARTUP_LOG}"
  if [[ -n "$detail" ]]; then
    msg="${detail}

${msg}"
  fi
  if [[ ${#msg} -gt 900 ]]; then
    msg="${msg:0:900}…"
  fi
  /usr/bin/osascript <<EOF >/dev/null 2>&1 || true
display dialog $(printf '%s' "$msg" | /usr/bin/python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))') buttons {"好"} default button 1 with title "ListeningX 启动失败" with icon stop
EOF
}

{
  echo ""
  echo "==== $(date '+%Y-%m-%d %H:%M:%S') launch-app ===="
} >> "$STARTUP_LOG"

if [[ ! -x "$START" ]]; then
  alert_fail "找不到启动脚本：
$START"
  exit 1
fi

set +e
OPEN_BROWSER=1 "$START" >>"$STARTUP_LOG" 2>&1
code=$?
set -e

if [[ "$code" -eq 0 ]]; then
  exit 0
fi

detail=""
if [[ "$code" -eq 2 ]]; then
  detail="8765 端口当前被其他程序占用。"
elif [[ -f "$STARTUP_LOG" ]]; then
  detail="$(tail -n 8 "$STARTUP_LOG" | tr '\n' ' ' | sed 's/  */ /g')"
fi
alert_fail "$detail"
exit "$code"

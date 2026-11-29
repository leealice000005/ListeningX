#!/usr/bin/env bash
# ListeningX — idempotent local launcher (127.0.0.1:8765 only).
# Finder / .app friendly: absolute PATH; logs live in Application Support
# (avoids macOS TCC hangs when a Desktop .app writes under Documents).
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

HOST="127.0.0.1"
PORT="8765"
VENV="$ROOT/.venv"
PYTHON=""
SUPPORT="${HOME}/Library/Application Support/ListeningX"
RUNTIME="$SUPPORT/runtime"
LOG_DIR="$SUPPORT/logs"
# Keep project-local convenience symlinks (optional; never required for launch).
PROJ_RUNTIME="$ROOT/.runtime"
PROJ_LOGS="$ROOT/logs"
PID_FILE="$RUNTIME/listeningx.pid"
PORT_FILE="$RUNTIME/port"
LOG_FILE="$LOG_DIR/server.log"
STARTUP_LOG="$LOG_DIR/startup.log"
LOCK_DIR="$RUNTIME/start.lock"
OPEN_BROWSER="${OPEN_BROWSER:-1}"

mkdir -p "$RUNTIME" "$LOG_DIR"
# Best-effort local mirrors for users browsing the project folder.
mkdir -p "$PROJ_RUNTIME" "$PROJ_LOGS" 2>/dev/null || true
ln -sfn "$LOG_FILE" "$PROJ_LOGS/server.log" 2>/dev/null || true
ln -sfn "$STARTUP_LOG" "$PROJ_LOGS/startup.log" 2>/dev/null || true
ln -sfn "$PID_FILE" "$PROJ_RUNTIME/listeningx.pid" 2>/dev/null || true

# shellcheck source=macos/common.sh
source "$ROOT/macos/common.sh"

log() {
  local line="$*"
  echo "$line"
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] $line" >> "$STARTUP_LOG"
}
err() {
  local line="$*"
  echo "$line" >&2
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] ERROR $line" >> "$STARTUP_LOG"
}

resolve_python() {
  if [[ -x "$VENV/bin/python3" ]]; then
    PYTHON="$VENV/bin/python3"
    return 0
  fi
  if [[ -x "$VENV/bin/python" ]]; then
    PYTHON="$VENV/bin/python"
    return 0
  fi
  if [[ -x /opt/homebrew/bin/python3 ]]; then
    PYTHON="/opt/homebrew/bin/python3"
    return 0
  fi
  if [[ -x /usr/bin/python3 ]]; then
    PYTHON="/usr/bin/python3"
    return 0
  fi
  return 1
}

open_browser() {
  [[ "$OPEN_BROWSER" == "1" ]] || return 0
  /usr/bin/open "http://${HOST}:${PORT}/" >/dev/null 2>&1 || true
}

already_running_open() {
  local listener
  echo "$PORT" > "$PORT_FILE"
  listener="$(listener_pid_on_port "$PORT" || true)"
  if is_our_pid "$listener"; then
    echo "$listener" > "$PID_FILE"
  fi
  log "==> ListeningX 已在运行"
  log "    http://${HOST}:${PORT}/"
  open_browser
}

clear_stale_lock() {
  [[ -d "$LOCK_DIR" ]] || return 0
  local mtime now
  mtime="$(stat -f %m "$LOCK_DIR" 2>/dev/null || echo 0)"
  now="$(date +%s)"
  if (( now - mtime > 90 )); then
    rmdir "$LOCK_DIR" 2>/dev/null || rm -rf "$LOCK_DIR"
  fi
}

{
  echo ""
  echo "==== $(date '+%Y-%m-%d %H:%M:%S') listeningx start ===="
} >> "$STARTUP_LOG"

clear_stale_pid_file "$PID_FILE"

if health_ok "$PORT"; then
  already_running_open
  exit 0
fi

if port_busy_foreign "$PORT"; then
  foreign="$(listener_pid_on_port "$PORT" || true)"
  err "8765 端口当前被其他程序占用。PID=${foreign:-unknown}"
  exit 2
fi

listener="$(listener_pid_on_port "$PORT" || true)"
if is_our_pid "$listener"; then
  log "==> 发现 ListeningX 进程，等待就绪…"
  for _ in $(seq 1 40); do
    if health_ok "$PORT"; then
      already_running_open
      exit 0
    fi
    sleep 0.25
  done
  err "ListeningX 进程无响应，请查看 $LOG_FILE"
  exit 1
fi

clear_stale_lock

if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  local_i=0
  while (( local_i < 80 )); do
    if health_ok "$PORT"; then
      already_running_open
      exit 0
    fi
    if port_busy_foreign "$PORT"; then
      err "8765 端口当前被其他程序占用。"
      exit 2
    fi
    sleep 0.25
    local_i=$((local_i + 1))
  done
  err "另一个启动过程未完成，请查看 $STARTUP_LOG"
  exit 1
fi

cleanup_lock() { rmdir "$LOCK_DIR" 2>/dev/null || true; }
trap cleanup_lock EXIT

if health_ok "$PORT"; then
  already_running_open
  exit 0
fi

if port_busy_foreign "$PORT"; then
  err "8765 端口当前被其他程序占用。"
  exit 2
fi

log "==> ListeningX 本地服务"
log "    项目目录: $ROOT"

if [[ ! -d "$ROOT/ab_trainer" ]]; then
  err "项目目录不存在或不完整: $ROOT/ab_trainer"
  exit 1
fi

if ! resolve_python; then
  err "找不到 Python（请确认已安装 Python 3，或存在 $VENV）"
  exit 1
fi
log "    Python: $PYTHON"

if [[ -f "$PID_FILE" ]]; then
  OLD_PID="$(tr -d '[:space:]' < "$PID_FILE" 2>/dev/null || true)"
  if is_our_pid "$OLD_PID"; then
    log "==> 停止无响应的旧进程 PID $OLD_PID"
    kill "$OLD_PID" 2>/dev/null || true
    sleep 0.4
    if is_our_pid "$OLD_PID"; then
      kill -9 "$OLD_PID" 2>/dev/null || true
    fi
  fi
  rm -f "$PID_FILE"
fi

{
  echo ""
  echo "==== $(date '+%Y-%m-%d %H:%M:%S') start port=${PORT} ===="
} >> "$LOG_FILE"

log "==> 启动服务 ${HOST}:${PORT}"
echo "$PORT" > "$PORT_FILE"

ROOT="$ROOT" HOST="$HOST" PORT="$PORT" LOG_FILE="$LOG_FILE" PID_FILE="$PID_FILE" PYTHON="$PYTHON" \
  "$PYTHON" - <<'PY'
import os, subprocess
root = os.environ["ROOT"]
host = os.environ["HOST"]
port = os.environ["PORT"]
log_file = os.environ["LOG_FILE"]
pid_file = os.environ["PID_FILE"]
python = os.environ["PYTHON"]
log = open(log_file, "a", buffering=1)
proc = subprocess.Popen(
    [python, "-m", "ab_trainer", "--host", host, "--port", port],
    cwd=root,
    stdout=log,
    stderr=log,
    start_new_session=True,
)
with open(pid_file, "w", encoding="utf-8") as f:
    f.write(str(proc.pid))
print(proc.pid)
PY

ok=0
for _ in $(seq 1 80); do
  if health_ok "$PORT"; then
    ok=1
    break
  fi
  sleep 0.25
done

if [[ "$ok" -ne 1 ]]; then
  if [[ -f "$LOG_FILE" ]]; then
    err "服务启动失败，请查看 ListeningX 日志。"
    tail -n 12 "$LOG_FILE" | while IFS= read -r line; do err "  $line"; done
  else
    err "服务启动失败，请查看 ListeningX 日志。"
  fi
  exit 1
fi

listener="$(listener_pid_on_port "$PORT" || true)"
if is_our_pid "$listener"; then
  echo "$listener" > "$PID_FILE"
fi

log "==> 健康检查通过: http://${HOST}:${PORT}/health"
log "==> 打开浏览器: http://${HOST}:${PORT}/"
open_browser

log "已启动。"
log "  地址: http://${HOST}:${PORT}/"
log "  停止: $ROOT/stop.sh"
log "  日志: $LOG_FILE"

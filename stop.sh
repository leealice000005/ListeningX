#!/usr/bin/env bash
# Stop only this ListeningX instance. Never killall python.
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
SUPPORT="${HOME}/Library/Application Support/ListeningX"
RUNTIME="$SUPPORT/runtime"
PID_FILE="$RUNTIME/listeningx.pid"
PORT_FILE="$RUNTIME/port"
HOST="127.0.0.1"
PORT="8765"
LOG_DIR="$SUPPORT/logs"
STARTUP_LOG="$LOG_DIR/startup.log"

mkdir -p "$RUNTIME" "$LOG_DIR"

# shellcheck source=macos/common.sh
source "$ROOT/macos/common.sh"

log() {
  echo "$*"
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$STARTUP_LOG"
}

stop_pid() {
  local pid="$1"
  log "停止 ListeningX 服务 PID $pid ..."
  kill "$pid" 2>/dev/null || true
  local i
  for i in $(seq 1 25); do
    if ! kill -0 "$pid" 2>/dev/null; then
      break
    fi
    sleep 0.2
  done
  if is_our_pid "$pid"; then
    kill -9 "$pid" 2>/dev/null || true
    sleep 0.2
  fi
  if is_our_pid "$pid"; then
    echo "错误：无法停止 PID $pid" >&2
    return 1
  fi
  return 0
}

clear_stale_pid_file "$PID_FILE"

PID=""
if [[ -f "$PID_FILE" ]]; then
  PID="$(tr -d '[:space:]' < "$PID_FILE" 2>/dev/null || true)"
  if ! is_our_pid "$PID"; then
    PID=""
  fi
fi

if [[ -z "$PID" ]]; then
  listener="$(listener_pid_on_port "$PORT" || true)"
  if is_our_pid "$listener"; then
    PID="$listener"
  fi
fi

if [[ -z "$PID" ]]; then
  echo "没有发现运行中的 ListeningX 服务。"
  rm -f "$PID_FILE" "$PORT_FILE"
  exit 0
fi

stop_pid "$PID"
rm -f "$PID_FILE" "$PORT_FILE"
log "已停止。"

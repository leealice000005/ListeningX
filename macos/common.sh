# Shared helpers for start.sh / stop.sh. ROOT must be set before sourcing.

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8765}"

listener_pid_on_port() {
  local port="${1:-$PORT}"
  [[ "$port" =~ ^[0-9]+$ ]] || return 1
  /usr/sbin/lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null | head -1
}

is_our_pid() {
  local pid="${1:-}"
  [[ "$pid" =~ ^[0-9]+$ ]] || return 1
  kill -0 "$pid" 2>/dev/null || return 1

  local args cwd listener
  args="$(ps -p "$pid" -ww -o args= 2>/dev/null || true)"
  # Must be this app's module (macOS may show Python.app path, not .venv).
  echo "$args" | grep -Eq -- '-m[[:space:]]+ab_trainer' || return 1

  if echo "$args" | grep -F "$ROOT" >/dev/null; then
    return 0
  fi

  cwd="$(/usr/sbin/lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -1 || true)"
  if [[ -n "$cwd" && "$cwd" == "$ROOT" ]]; then
    return 0
  fi

  # Fallback: the process listening on our fixed port is ListeningX.
  listener="$(listener_pid_on_port "$PORT" || true)"
  [[ "$listener" == "$pid" ]]
}

health_ok() {
  local port="${1:-$PORT}"
  local host="${HOST:-127.0.0.1}"
  [[ "$port" =~ ^[0-9]+$ ]] || return 1
  local body
  body="$(/usr/bin/curl -fsS --max-time 2 "http://${host}:${port}/health" 2>/dev/null || true)"
  echo "$body" | grep -q '"status"[[:space:]]*:[[:space:]]*"ok"' || return 1
  echo "$body" | grep -q 'ListeningX' || return 1
  return 0
}

port_busy_foreign() {
  local port="${1:-$PORT}"
  local pid
  pid="$(listener_pid_on_port "$port" || true)"
  [[ -n "$pid" ]] || return 1
  if is_our_pid "$pid"; then
    return 1
  fi
  if health_ok "$port"; then
    return 1
  fi
  return 0
}

clear_stale_pid_file() {
  local file="${1:-}"
  [[ -f "$file" ]] || return 0
  local pid
  pid="$(tr -d '[:space:]' < "$file" 2>/dev/null || true)"
  if is_our_pid "$pid"; then
    return 0
  fi
  rm -f "$file"
}

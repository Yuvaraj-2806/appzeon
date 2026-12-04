#!/usr/bin/env bash
set -u

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PIDS_DIR="$ROOT_DIR/.pids"
UNAME_OUT="$(uname -s 2>/dev/null || echo Unknown)"

is_windows() {
  case "$UNAME_OUT" in
    MINGW*|MSYS*|CYGWIN*) return 0 ;;
    *) return 1 ;;
  esac
}

is_pid_alive() {
  local pid="$1"
  [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null
}

kill_tree_posix() {
  local pid="$1"
  local sig="$2"
  if command -v pgrep >/dev/null 2>&1; then
    local children
    children="$(pgrep -P "$pid" 2>/dev/null || true)"
    for child in $children; do
      kill_tree_posix "$child" "$sig"
    done
  fi
  kill -"$sig" "$pid" 2>/dev/null || true
}

stop_service() {
  local name="$1"
  local pid_file="$PIDS_DIR/${name}.pid"

  if [ ! -f "$pid_file" ]; then
    return 1
  fi

  local pid
  pid="$(cat "$pid_file" 2>/dev/null | tr -d '[:space:]' || true)"
  if [ -z "$pid" ]; then
    rm -f "$pid_file"
    return 1
  fi

  if ! is_pid_alive "$pid"; then
    rm -f "$pid_file"
    echo "$name had a stale PID file ($pid); cleaned up."
    return 1
  fi

  if is_windows; then
    # Git Bash subshell PIDs map to native Windows PIDs via /proc/<pid>/winpid;
    # taskkill /T terminates the native process tree cleanly.
    local winpid=""
    if [ -r "/proc/$pid/winpid" ]; then
      winpid="$(cat "/proc/$pid/winpid" 2>/dev/null | tr -d '[:space:]' || true)"
    fi
    local target_pid="${winpid:-$pid}"
    taskkill //PID "$target_pid" //T >/dev/null 2>&1 || true

    local waited=0
    while is_pid_alive "$pid" && [ "$waited" -lt 10 ]; do
      sleep 1
      waited=$((waited + 1))
    done

    if is_pid_alive "$pid"; then
      taskkill //PID "$target_pid" //T //F >/dev/null 2>&1 || true
    fi
  else
    kill_tree_posix "$pid" TERM
    local waited=0
    while is_pid_alive "$pid" && [ "$waited" -lt 10 ]; do
      sleep 1
      waited=$((waited + 1))
    done

    if is_pid_alive "$pid"; then
      kill_tree_posix "$pid" KILL
    fi
  fi

  rm -f "$pid_file"
  echo "Stopped $name (PID $pid)."
  return 0
}

stopped_any=0
if stop_service "frontend"; then
  stopped_any=1
fi
if stop_service "backend"; then
  stopped_any=1
fi

if [ "$stopped_any" -eq 0 ]; then
  echo "No running Appzeon services found."
fi
exit 0

#!/usr/bin/env bash
# 停止 start.sh 拉起的前后端
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

kill_tree() {
  local pid="$1"
  local child
  [[ -z "$pid" ]] && return 0
  while read -r child; do
    [[ -n "$child" ]] && kill_tree "$child"
  done < <(pgrep -P "$pid" 2>/dev/null || true)
  kill "$pid" 2>/dev/null || true
}

stop_pid_file() {
  local file="$1"
  [[ -f "$file" ]] || return 0
  local pid
  pid="$(head -1 "$file" || true)"
  if [[ "$pid" =~ ^[0-9]+$ ]]; then
    echo "结束进程 PID=$pid"
    kill_tree "$pid"
  fi
  rm -f "$file"
}

stop_pid_file "$ROOT/runtime/backend.pid"
stop_pid_file "$ROOT/runtime/frontend.pid"

for port in 8088 5173; do
  pids="$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"
  if [[ -n "$pids" ]]; then
    echo "释放端口 $port : $pids"
    # shellcheck disable=SC2086
    kill $pids 2>/dev/null || true
  fi
done

echo "已停止 TT 前后端"

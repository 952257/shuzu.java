#!/usr/bin/env bash
# 启动后端 8088 + 前端 5173
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT/config/env.sh"

if ! command -v java >/dev/null 2>&1 || ! command -v mvn >/dev/null 2>&1 || ! command -v node >/dev/null 2>&1; then
  echo "环境不完整，请先运行 ./setup.sh"
  exit 1
fi

mkdir -p "$ROOT/runtime"

port_open() {
  nc -z -G 1 127.0.0.1 "$1" >/dev/null 2>&1
}

if port_open 8088; then
  echo "端口 8088 已被占用，跳过后端启动"
else
  echo "启动后端 Spring Boot (8088) ..."
  pushd "$ROOT/backend" >/dev/null
  nohup mvn -DskipTests spring-boot:run >> "$ROOT/runtime/backend.log" 2>&1 &
  echo $! > "$ROOT/runtime/backend.pid"
  popd >/dev/null
  echo "后端 PID=$(cat "$ROOT/runtime/backend.pid")  日志: runtime/backend.log"
fi

if [[ ! -d "$ROOT/frontend/node_modules" ]]; then
  echo "未找到 node_modules，正在 npm install ..."
  (cd "$ROOT/frontend" && npm install)
fi

if port_open 5173; then
  echo "端口 5173 已被占用，跳过前端启动"
else
  echo "启动前端 Vite (5173) ..."
  pushd "$ROOT/frontend" >/dev/null
  nohup npm run dev -- --host 0.0.0.0 --port 5173 >> "$ROOT/runtime/frontend.log" 2>&1 &
  echo $! > "$ROOT/runtime/frontend.pid"
  popd >/dev/null
  echo "前端 PID=$(cat "$ROOT/runtime/frontend.pid")  日志: runtime/frontend.log"
fi

echo
echo "等待服务就绪（首次编译可能要几分钟）..."
ready_be=0
ready_fe=0
for _ in $(seq 1 150); do
  port_open 8088 && ready_be=1
  port_open 5173 && ready_fe=1
  if [[ "$ready_be" -eq 1 && "$ready_fe" -eq 1 ]]; then
    break
  fi
  sleep 2
done

echo
echo "======== 启动状态 ========"
if [[ "$ready_be" -eq 1 ]]; then echo "后端 8088 : 运行中"; else echo "后端 8088 : 仍在启动，请看 runtime/backend.log"; fi
if [[ "$ready_fe" -eq 1 ]]; then echo "前端 5173 : 运行中"; else echo "前端 5173 : 仍在启动，请看 runtime/frontend.log"; fi
echo "前端地址  : http://localhost:5173"
echo "演示账号  : admin / admin"
echo "停止服务  : ./stop.sh"
echo "=========================="

if [[ "$ready_fe" -eq 1 ]] && command -v open >/dev/null 2>&1; then
  open "http://localhost:5173" || true
fi

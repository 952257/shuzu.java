#!/usr/bin/env bash
# 检查环境，安装前端依赖，可选导入数据库
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT/config/env.sh"

IMPORT_DB=0
if [[ "${1:-}" == "--import-db" ]]; then
  IMPORT_DB=1
fi

echo "TT 便携包: $ROOT"
echo "数据库: ${MYSQL_USER}@${MYSQL_HOST}:${MYSQL_PORT}/${MYSQL_DB}"

fail=0

java_major() {
  local v
  v="$(java -version 2>&1 | awk -F '"' '/version/ {print $2; exit}')"
  if [[ "$v" == 1.* ]]; then
    echo "$v" | cut -d. -f2
  else
    echo "$v" | cut -d. -f1
  fi
}

if ! command -v java >/dev/null 2>&1; then
  echo "[缺少] JDK 17    建议: brew install openjdk@17"
  fail=1
else
  major="$(java_major || echo 0)"
  if [[ "${major:-0}" -lt 17 ]]; then
    echo "[缺少] 当前 Java ${major}，需要 17 或更高"
    fail=1
  else
    echo "[OK] Java $(java -version 2>&1 | head -1)"
  fi
fi

if ! command -v mvn >/dev/null 2>&1; then
  echo "[缺少] Maven      建议: brew install maven"
  fail=1
else
  echo "[OK] $(mvn -v | head -1)"
fi

if ! command -v node >/dev/null 2>&1; then
  echo "[缺少] Node.js 18+  建议: brew install node"
  fail=1
else
  node_major="$(node -v | sed 's/^v//' | cut -d. -f1)"
  if [[ "${node_major:-0}" -lt 18 ]]; then
    echo "[缺少] 当前 Node $(node -v)，需要 18 或更高"
    fail=1
  else
    echo "[OK] Node $(node -v)"
  fi
fi

MYSQL_BIN=""
if [[ -x /usr/local/mysql/bin/mysql ]]; then
  MYSQL_BIN="/usr/local/mysql/bin/mysql"
elif command -v mysql >/dev/null 2>&1; then
  MYSQL_BIN="$(command -v mysql)"
fi

if [[ -z "$MYSQL_BIN" ]]; then
  echo "[提示] 未找到 mysql 客户端。导入数据库前请先安装 MySQL 8。"
else
  echo "[OK] mysql 客户端: $MYSQL_BIN"
fi

if nc -z -G 2 "$MYSQL_HOST" "$MYSQL_PORT" >/dev/null 2>&1; then
  echo "[OK] MySQL 端口 ${MYSQL_HOST}:${MYSQL_PORT} 可连接"
else
  echo "[提示] 连不上 MySQL ${MYSQL_HOST}:${MYSQL_PORT}。请先启动 MySQL，或修改 config/env.sh"
  if [[ "$IMPORT_DB" -eq 1 ]]; then
    fail=1
  fi
fi

if [[ "$fail" -ne 0 ]]; then
  echo
  echo "环境还没齐，补齐后再运行 ./setup.sh"
  exit 1
fi

if [[ "$IMPORT_DB" -eq 1 ]]; then
  dump="$ROOT/db/TT.sql"
  if [[ ! -f "$dump" ]]; then
    echo "找不到数据库备份: $dump"
    exit 1
  fi
  if [[ -z "$MYSQL_BIN" ]]; then
    echo "没有 mysql 客户端，无法导入。"
    exit 1
  fi
  echo
  echo "正在导入 db/TT.sql（会重建并覆盖数据库 ${MYSQL_DB}）..."
  export MYSQL_PWD="$MYSQL_PASSWORD"
  "$MYSQL_BIN" -h "$MYSQL_HOST" -P "$MYSQL_PORT" -u "$MYSQL_USER" \
    --default-character-set=utf8mb4 < "$dump"
  unset MYSQL_PWD
  echo "数据库导入完成"
else
  echo
  echo "未导入数据库。换电脑后要带上现有数据，请运行: ./setup.sh --import-db"
fi

echo
echo "安装前端依赖 ..."
if [[ ! -d "$ROOT/frontend/node_modules" ]]; then
  (cd "$ROOT/frontend" && npm install)
else
  echo "frontend/node_modules 已存在，跳过 npm install"
fi

echo
echo "预下载后端 Maven 依赖（首次需要网络）..."
(cd "$ROOT/backend" && mvn -q -DskipTests dependency:resolve) || echo "Maven 依赖下载未完成，start.sh 时会再试"

echo
echo "setup 完成。下一步: ./start.sh"
echo "浏览器: http://localhost:5173    账号 admin / admin"

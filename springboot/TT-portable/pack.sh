#!/usr/bin/env bash
# 打成「单个」完整压缩包：后端 + 前端 + Windows 脚本全部在里面
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
SPRINGBOOT="$(cd "$ROOT/.." && pwd)"
# 包内根目录用英文，避免 Windows 解压中文路径乱码；zip 文件名可带中文说明
NAME="TT-portable"
ZIP_LABEL="TT-物业系统-portable"
STAMP="$(date +%Y%m%d-%H%M%S)"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/tt-pack.XXXXXX")"
STAGE="$WORK/$NAME"
ZIP_OUT="$SPRINGBOOT/${ZIP_LABEL}.zip"
ZIP_STAMPED="$SPRINGBOOT/${ZIP_LABEL}-${STAMP}.zip"

BACKEND_SRC="$SPRINGBOOT/springboot-TT"
FRONTEND_SRC="$SPRINGBOOT/springboot-TT-web"

cleanup() { rm -rf "$WORK"; }
trap cleanup EXIT

if [[ ! -d "$BACKEND_SRC" || ! -d "$FRONTEND_SRC" ]]; then
  echo "找不到 springboot-TT 或 springboot-TT-web"
  exit 1
fi

echo "==> 组装 $NAME ..."
mkdir -p "$STAGE/backend" "$STAGE/frontend" "$STAGE/windows" "$STAGE/mac" "$STAGE/config" "$STAGE/tools" "$STAGE/db"

rsync -a \
  --exclude 'target/' --exclude '.idea/' --exclude '.git/' \
  --exclude '*.iml' --exclude '.DS_Store' \
  "$BACKEND_SRC/" "$STAGE/backend/"

rsync -a \
  --exclude 'node_modules/' --exclude 'dist/' --exclude '.idea/' \
  --exclude '.git/' --exclude '.DS_Store' --exclude 'pnpm-workspace.yaml' \
  "$FRONTEND_SRC/" "$STAGE/frontend/"

cp -f "$ROOT/README.md" "$STAGE/README.md"
cp -f "$ROOT/使用说明.txt" "$STAGE/使用说明.txt"
cp -f "$ROOT/windows/"*.ps1 "$STAGE/windows/"
cp -f "$ROOT/mac/"*.sh "$STAGE/mac/"
chmod +x "$STAGE/mac/"*.sh
cp -f "$ROOT/config/env.ps1.example" "$STAGE/config/env.ps1.example"
cp -f "$ROOT/config/env.ps1.example" "$STAGE/config/env.ps1"
cp -f "$ROOT/config/env.sh.example" "$STAGE/config/env.sh.example"
cp -f "$ROOT/config/env.sh.example" "$STAGE/config/env.sh"
chmod +x "$STAGE/config/env.sh"

if [[ -n "${TT_SQL_DUMP:-}" && -f "$TT_SQL_DUMP" ]]; then
  echo "==> 放入数据库备份 $(du -h "$TT_SQL_DUMP" | awk '{print $1}')"
  cp -f "$TT_SQL_DUMP" "$STAGE/db/TT.sql"
else
  echo "==> 未提供 TT_SQL_DUMP，包内不含全库备份（仍可用 schema.sql 初始化演示库）"
fi

cat > "$STAGE/VERSION.txt" <<EOF
name=$NAME
packed_at=$STAMP
backend=springboot-TT
frontend=springboot-TT-web
EOF

# 入口说明（英文文件名，避免 zip 中文乱码）
cat > "$STAGE/START-HERE.txt" <<'EOF'
Read 使用说明.txt first.

[macOS]
  cd mac
  chmod +x *.sh
  ./setup.sh --import-db
  ./start.sh

[Windows PowerShell]
  cd windows
  Set-ExecutionPolicy -Scope Process Bypass
  .\setup.ps1 -ImportDb
  .\start.ps1

Browser: http://localhost:5173
Login: admin / admin
DB config: config/env.sh (Mac) or config/env.ps1 (Windows)
EOF

echo "==> 压缩为单个 zip ..."
rm -f "$ZIP_OUT" "$SPRINGBOOT/${ZIP_LABEL}-"*.zip "$SPRINGBOOT/TT-portable.zip" 2>/dev/null || true
# 顺带清掉旧产物，只保留一个 zip
rm -rf "$SPRINGBOOT/TT-portable-dist"

if command -v zip >/dev/null 2>&1; then
  (cd "$WORK" && zip -qry "$ZIP_OUT" "$NAME")
else
  ditto -c -k --sequesterRsrc --keepParent "$STAGE" "$ZIP_OUT"
fi

# 只保留「一个」压缩包（带时间戳的备份不再另存，避免多个文件）
DESKTOP_ZIP="${HOME}/Desktop/TT物业系统-完整移植包.zip"
if [[ -d "${HOME}/Desktop" ]]; then
  cp -f "$ZIP_OUT" "$DESKTOP_ZIP"
fi

SIZE="$(du -h "$ZIP_OUT" | awk '{print $1}')"
echo
echo "完成：只要这一个压缩包"
echo "  $ZIP_OUT"
if [[ -f "${DESKTOP_ZIP:-}" ]]; then
  echo "  桌面: $DESKTOP_ZIP"
fi
echo "  大小: $SIZE"
echo
echo "Mac：解压后进入 TT-portable/mac → ./setup.sh --import-db → ./start.sh"
echo "Windows：解压后进入 TT-portable\\windows → setup.ps1 -ImportDb → start.ps1"

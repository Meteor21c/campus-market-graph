#!/usr/bin/env bash
# 校园集市一键本地启动脚本（课堂演示推荐）
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

if [[ -d "/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home" ]]; then
  export JAVA_HOME="/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home"
  export PATH="$JAVA_HOME/bin:/opt/homebrew/opt/neo4j/bin:$PATH"
fi

echo "==> [1/4] 检查并启动 Neo4j 图数据库..."
if command -v neo4j >/dev/null 2>&1; then
  neo4j status >/dev/null 2>&1 || neo4j start
  for i in $(seq 1 30); do
    if curl -s -o /dev/null http://127.0.0.1:7474; then
      echo "    Neo4j 就绪 (http://127.0.0.1:7474 / bolt://127.0.0.1:7687)"
      break
    fi
    sleep 1
  done
else
  echo "    未检测到本地 neo4j 命令，请确认 Neo4j（或 Docker 容器）已在 bolt://127.0.0.1:7687 运行。"
fi

echo "==> [2/4] 初始化图约束并幂等导入演示数据..."
cd "$ROOT_DIR/backend"
python3 -m app.scripts.import_demo
python3 -m app.scripts.check_integrity >/dev/null && echo "    图数据完整性 R1–R7 体检通过！"

echo "==> [3/4] 检查前端生产构建..."
if [[ ! -d "$ROOT_DIR/frontend/dist" ]]; then
  cd "$ROOT_DIR/frontend"
  pnpm install
  pnpm run build
fi

echo "==> [4/4] 启动校园集市 Web 服务: http://127.0.0.1:8000"
cd "$ROOT_DIR/backend"
exec env FRONTEND_DIST_DIR="$ROOT_DIR/frontend/dist" uvicorn app.main:app --host 127.0.0.1 --port 8000

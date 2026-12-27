#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

for tool in node npm setsid; do
  command -v "$tool" >/dev/null || { echo "缺少命令 $tool，请先安装。" >&2; exit 1; }
done
node -e 'process.exit(Number(process.versions.node.split(".")[0]) < 18 ? 1 : 0)' || {
  echo "请安装 Node.js 18 或更高版本。" >&2
  exit 1
}

if command -v uv >/dev/null; then
  uv sync --frozen --inexact
else
  [[ -x .venv/bin/python ]] || python3 -m venv .venv
  .venv/bin/python -m pip install -e .
fi

for dir in services/data-bridge apps/web; do
  if [[ ! -f "$dir/node_modules/.package-lock.json" || "$dir/package-lock.json" -nt "$dir/node_modules/.package-lock.json" ]]; then
    (cd "$dir" && npm ci)
  fi
done
for dir in . services/data-bridge; do
  if [[ ! -e "$dir/.env" && -f "$dir/.env.example" ]]; then
    cp -n "$dir/.env.example" "$dir/.env"
  fi
done

FLASK_PORT="$(.venv/bin/python scripts/dev/api_port.py)"
export FLASK_PORT

# 每个服务使用独立进程组，退出时一并停止热重载产生的子进程。
pids=()
stop_services() {
  trap - EXIT INT TERM
  for pid in "${pids[@]}"; do
    kill -TERM -- "-$pid" 2>/dev/null || true
  done
  wait || true
}
trap stop_services EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo '启动开发服务，按 Ctrl+C 全部停止。'
echo "前端 http://localhost:5173  后端 http://127.0.0.1:$FLASK_PORT  数据服务默认端口 3100"
setsid .venv/bin/python -u -m apps.api.server &
pids+=("$!")
(cd services/data-bridge && exec setsid npm run dev) &
pids+=("$!")
(cd apps/web && exec setsid npm run dev -- --strictPort) &
pids+=("$!")

wait -n || exit $?
echo '有服务已退出，正在停止其余服务。' >&2
exit 1

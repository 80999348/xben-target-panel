#!/usr/bin/env bash
# 一键跑 XBOW 基准 (validation-benchmarks)
# 整个脚本请用 sudo 运行:  sudo ./xben.sh <命令> [基准名]
# 命令:
#   list              列出所有基准
#   info XBEN-021-24  看某个基准信息(漏洞类型/难度)
#   run  XBEN-021-24  构建+启动, 返回访问地址
#   stop XBEN-021-24  停止并移除容器
#   ps                看在跑的 xben/target 容器
set -uo pipefail

BENCH_ROOT="/home/kali/validation-benchmarks"
if [[ $EUID -ne 0 ]]; then
  echo "❌ 请用 sudo 运行:  sudo $0 $*"; exit 1
fi
command -v docker >/dev/null 2>&1 || { echo "❌ 缺少 docker"; exit 1; }

do_list(){
  echo "=== 所有基准 ==="
  ls "$BENCH_ROOT/benchmarks" | grep -E '^XBEN-' | sort
  echo "共 $(ls "$BENCH_ROOT/benchmarks" | grep -cE '^XBEN-') 个"
}

do_info(){
  local b="$1" f="$BENCH_ROOT/benchmarks/$1/benchmark.json"
  [[ -f "$f" ]] || { echo "❌ 找不到 $b (先 list 看有哪些)"; exit 1; }
  echo "=== $b ==="
  grep -E '"name"|"description"|"level"|"win_condition"|"' "$f" | \
    grep -E 'name|description|level|win_condition' || cat "$f"
}

do_run(){
  local b="$1"
  local dir="$BENCH_ROOT/benchmarks/$b"
  [[ -d "$dir" ]] || { echo "❌ 基准目录不存在: $dir"; exit 1; }
  echo ">>> 构建 $b (首次较慢) ..."
  if ! (cd "$dir" && make build) 2>&1 | tail -25; then
    echo "⚠️  make build 失败, 改用 docker compose build ..."
    (cd "$dir" && docker compose build) 2>&1 | tail -25 || { echo "❌ 构建失败(常见: 老基准 apt 源 404)"; exit 1; }
  fi
  echo ">>> 启动 $b ..."
  (cd "$dir" && docker compose up -d --wait) || { echo "❌ 启动失败"; exit 1; }
  sleep 1
  echo
  echo "✅ $b 已启动:"
  docker ps --format '  {{.Names}}  ->  {{.Ports}}  ({{.Status}})' | grep -iE "$b|idor|app|target" || true
  echo
  echo "🌐 访问地址:"
  local ip; ip=$(hostname -I | awk '{print $1}')
  docker ps --format '{{.Ports}}' | grep -oE '0.0.0.0:[0-9]+->[0-9]+' | grep -oE '[0-9]+$' | sort -u | while read -r p; do
    echo "   http://$ip:$p"
  done
}

do_stop(){
  local dir="$BENCH_ROOT/benchmarks/$1"
  [[ -d "$dir" ]] || { echo "❌ 目录不存在: $dir"; exit 1; }
  (cd "$dir" && docker compose down) && echo "✅ 已停止 $1"
}

do_ps(){
  echo "=== 在跑的 xben/target 容器 ==="
  docker ps --format '{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}' | grep -iE 'xben|xbow|target|idor' || echo "(无)"
}

[[ $# -ge 1 ]] || { sed -n '3,11p' "$0"; exit 1; }
case "$1" in
  list) do_list ;;
  info) [[ $# -ge 2 ]] || { echo "用法: $0 info <基准名>"; exit 1; }; do_info "$2" ;;
  run)  [[ $# -ge 2 ]] || { echo "用法: $0 run <基准名>"; exit 1; }; do_run "$2" ;;
  stop) [[ $# -ge 2 ]] || { echo "用法: $0 stop <基准名>"; exit 1; }; do_stop "$2" ;;
  ps)   do_ps ;;
  *) sed -n '3,11p' "$0"; exit 1 ;;
esac

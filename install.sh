#!/usr/bin/env bash
# XBEN Target Panel 一键安装脚本 (Debian/Kali)
# 用法: sudo ./install.sh [/path/to/validation-benchmarks]
set -euo pipefail

INSTALL_DIR="/opt/xben-panel"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCH_ROOT="${1:-/home/kali/validation-benchmarks/benchmarks}"

if [[ $EUID -ne 0 ]]; then
  echo "❌ 请用 sudo 运行: sudo $0"; exit 1
fi

echo ">>> 安装依赖 ..."
command -v docker >/dev/null 2>&1 || { echo "❌ 未安装 docker, 请先安装 Docker Engine"; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "❌ 未安装 python3"; exit 1; }
python3 -c "import flask" 2>/dev/null || pip3 install -r "$REPO_DIR/requirements.txt"

echo ">>> 复制文件到 $INSTALL_DIR ..."
mkdir -p "$INSTALL_DIR"
cp "$REPO_DIR/app/app.py" "$INSTALL_DIR/app.py"
cp "$REPO_DIR/app/index.html" "$INSTALL_DIR/index.html"
cp "$REPO_DIR/scripts/xben.sh" "$INSTALL_DIR/xben.sh"
chmod +x "$INSTALL_DIR/xben.sh"

echo ">>> 生成 .env ..."
if [[ ! -f "$INSTALL_DIR/.env" ]]; then
  sed "s#^XBEN_BENCH_ROOT=.*#XBEN_BENCH_ROOT=$BENCH_ROOT#; \
       s#^XBEN_SCRIPT=.*#XBEN_SCRIPT=$INSTALL_DIR/xben.sh#" \
       "$REPO_DIR/.env.example" > "$INSTALL_DIR/.env"
fi

echo ">>> 注册 systemd 服务 ..."
cp "$REPO_DIR/systemd/xben-panel.service" /etc/systemd/system/xben-panel.service
systemctl daemon-reload
systemctl enable --now xben-panel

sleep 2
systemctl is-active xben-panel >/dev/null && \
  echo "✅ 安装完成. 面板: http://$(hostname -I | awk '{print $1}'):18888" || \
  echo "⚠️  服务未启动, 查看: journalctl -u xben-panel -n 50"

<div align="center">

# 🎯 XBEN Target Panel

**一键把 XBOW 开源渗透基准靶机用 Docker 拉起来的 Web 控制台**

告别 SSH 敲命令，浏览器点一下就能生成靶机、拿到访问地址、开始挖 flag。

[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0%2B-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![Docker](https://img.shields.io/badge/Docker-required-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

</div>

---

## 📖 项目简介

[XBOW validation-benchmarks](https://github.com/xbow-engineering/validation-benchmarks) 提供了 **104 个真实 Web 漏洞靶场**，覆盖 IDOR、XSS、SQLi、SSTI、SSRF、命令注入、文件上传、XXE、反序列化等常见类型。每个靶机是一个 CTF 夺旗挑战，目标是挖出藏在站点里的 `FLAG{...}`。

但这些靶机原生的部署方式需要反复 SSH、敲 `make build` / `docker compose up`、手动翻端口、手动拼访问地址——**刷题前先被部署劝退**。

**XBEN Target Panel** 把这一整套流程封装成了一个浏览器界面：

> 打开网页 → 下拉选靶机 → 点「🚀 生成靶机」→ 看实时构建日志 → 点访问地址 → 挖 flag

全程不碰命令行。

---

## ✨ 功能特性

- **🚀 一键生成 / 停止** — 选中靶机即可自动构建镜像、注入 flag、启动容器、等健康检查通过，并自动给出访问 URL
- **📊 实时状态** — 访问地址、容器状态、端口一一对应；无 Web 端口的内部服务、已退出的容器自动隐藏，列表保持精简
- **📜 实时构建日志** — docker build 输出逐行滚动，日志开头带 `[构建 XBEN-XXX-YY]` 归属标注，多靶机切换不混淆
- **🌐 题目中文化（可选）** — 接入任意 OpenAI 兼容翻译接口，把英文题目描述按需译成中文，术语保留，结果落盘缓存；`中 / EN` 一键对照原文
- **🏷️ 题目信息** — 显示难度、胜利条件、漏洞标签，刷题前心里有数
- **🔒 安全** — 基准名严格正则校验防命令注入，全局单任务锁防并发，systemd 托管开机自启

---

## 🚀 快速开始

### 前置条件

- Linux（Debian / Kali / Ubuntu）
- Docker Engine（含 compose 插件）
- Python 3.9+
- 已 clone 的 [validation-benchmarks](https://github.com/xbow-engineering/validation-benchmarks) 仓库

```bash
git clone https://github.com/xbow-engineering/validation-benchmarks.git
```

### 一键安装

```bash
git clone <this-repo> xben-target-panel
cd xben-target-panel
sudo ./install.sh /home/kali/validation-benchmarks/benchmarks
```

安装脚本会自动：装依赖、复制文件到 `/opt/xben-panel`、生成 `.env`、注册并启动 systemd 服务。

完成后打开浏览器访问：

```
http://<你的服务器IP>:18888
```

### 手动安装

```bash
pip3 install -r requirements.txt

sudo mkdir -p /opt/xben-panel
sudo cp app/app.py app/index.html scripts/xben.sh /opt/xben-panel/
sudo chmod +x /opt/xben-panel/xben.sh
sudo cp .env.example /opt/xben-panel/.env
# 编辑 /opt/xben-panel/.env, 填好 XBEN_BENCH_ROOT

cd /opt/xben-panel && sudo python3 app.py
```

---

## ⚙️ 配置

所有配置通过环境变量 / `.env` 文件提供（见 [`.env.example`](.env.example)）：

| 变量 | 说明 | 默认 |
|---|---|---|
| `XBEN_BENCH_ROOT` | validation-benchmarks 的 benchmarks 目录 | `/home/kali/validation-benchmarks/benchmarks` |
| `XBEN_SCRIPT` | `xben.sh` 脚本路径 | 相对仓库 `scripts/xben.sh` |
| `XBEN_PANEL_HOST` | 监听地址 | `0.0.0.0` |
| `XBEN_PANEL_PORT` | 监听端口 | `18888` |
| `XBEN_TRANSLATE_URL` | 翻译服务地址（可选） | 空（不翻译） |
| `XBEN_TRANSLATE_KEY` | 翻译服务 API Key（可选） | 空 |
| `XBEN_TRANSLATE_MODEL` | 翻译模型名（可选） | `sensenova-6.8-flash-lite` |

> 翻译服务留空时，题目描述保持英文原文，其余功能不受影响。

---

## 🧩 工作原理

```
┌─────────────┐   HTTP    ┌──────────────┐   subprocess   ┌──────────────────┐
│  Browser    │ ────────► │  Flask app   │ ─────────────► │  xben.sh         │
│  (index.html)│ ◄──────── │  (app.py)    │ ◄───────────── │  make build/run  │
└─────────────┘   JSON    └──────────────┘   实时日志     └────────┬─────────┘
                                                                     │
                                                          docker compose build/up
                                                                     │
                                                            ┌────────▼────────┐
                                                            │  靶机容器(含 flag)│
                                                            └─────────────────┘
```

1. 前端拉取 `/api/benchmarks` 列出全部靶机
2. 选中后 `/api/info/<name>` 返回题目信息（含中文描述）
3. 点「生成靶机」→ `/api/run` 触发后台线程执行 `xben.sh run XBEN-XXX-YY`
4. 前端每 2 秒轮询 `/api/status`，实时刷新日志、容器、访问 URL

---

## 🛠️ 踩坑与修复（重要）

部署老基准时你大概率会遇到下面两个问题，本项目已内置修复方案。

### 1. 老镜像 apt 源 404

很多靶机基于 `debian:bullseye`，该版本已停止安全维护，官方源旧包被删 → `apt-get install` 报 `404 Not Found`。

**修复**：自建一个补丁版基础镜像，把 apt 源指向 `archive.debian.org`（冻结归档，历史包永久保留），覆盖本地同名镜像。因为 `docker build` 默认优先用本地镜像，所有 `FROM debian:bullseye-slim` 的靶机自动生效。

```dockerfile
FROM debian:bullseye-slim
RUN rm -f /etc/apt/sources.list.d/debian.sources && \
    echo 'deb [check-valid-until=no] http://archive.debian.org/debian bullseye main' > /etc/apt/sources.list && \
    echo 'deb [check-valid-until=no] http://archive.debian.org/debian-security bullseye-security main' >> /etc/apt/sources.list
```

```bash
docker build -t debian:bullseye-slim -f Dockerfile.base .
```

### 2. 文件权限导致 500

宿主机源码是 root `700/600`，Docker `COPY` 原样带入容器后，apache（www-data）读不了配置文件 → 启动后 HTTP 500。

**修复**：规范化整个源码树权限。

```bash
sudo chmod -R a+rX /home/kali/validation-benchmarks/benchmarks
```

---

## 📁 目录结构

```
xben-target-panel/
├── app/
│   ├── app.py              # Flask 后端
│   └── index.html          # 前端页面（单文件）
├── scripts/
│   └── xben.sh             # 构建/启动/停止封装脚本
├── systemd/
│   └── xben-panel.service  # systemd 服务单元
├── install.sh              # 一键安装脚本
├── requirements.txt
├── .env.example
├── LICENSE
└── README.md
```

---

## 📡 API 参考

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/` | 控制台页面 |
| `GET` | `/api/benchmarks` | 列出全部靶机 |
| `GET` | `/api/info/<name>` | 靶机信息（含中文描述） |
| `GET` | `/api/status` | 容器 / URL / 当前任务状态 |
| `POST` | `/api/run` | 生成靶机，body `{"name":"XBEN-001-24"}` |
| `POST` | `/api/stop` | 停止靶机，body `{"name":"XBEN-001-24"}` |

---

## ❓ 常见问题

**Q：端口 18888 被占用怎么办？**
A：改 `.env` 里的 `XBEN_PANEL_PORT`，或改 `systemd/xben-panel.service` 后重启服务。

**Q：靶机起不来 / 构建失败？**
A：先看面板下方「构建输出」日志定位报错；老基准的 apt 404 和权限 500 参见上面「踩坑与修复」。

**Q：题目描述显示英文？**
A：未配置翻译服务时默认英文。填好 `.env` 的 `XBEN_TRANSLATE_URL` / `XBEN_TRANSLATE_KEY` 后重启即可中文化。

**Q：如何查看全部 104 个靶机？**
A：面板下拉框会自动列出 `XBEN_BENCH_ROOT` 下所有 `XBEN-*` 目录。

---

## ⚠️ 免责声明

- 本项目中的靶机均为**本地隔离环境**，仅供安全学习与研究。
- **请勿**对任何未授权的目标进行测试。
- XBOW 基准本身含故意保留的漏洞，**切勿**部署到生产或公网环境。

---

## 📄 License

[MIT](LICENSE)

<div align="center">
<sub>如果这个项目帮到了你，给个 ⭐ 吧！</sub>
</div>

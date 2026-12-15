#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""XBEN Target Panel — 一键把 XBOW 基准靶机用 Docker 拉起来的 Web 控制台.

需要 root 运行(要操作 docker). 所有路径/配置均可通过环境变量覆盖, 见 .env.example.
访问 http://<host>:<port>  (默认 18888)
"""
import os
import re
import json
import time
import threading
import subprocess
import urllib.request

from flask import Flask, jsonify, request, Response

# ------------------------------------------------------------------ 配置(环境变量)
# 项目自带的前端与默认目录; 部署时可通过环境变量覆盖
APP_DIR = os.environ.get("XBEN_PANEL_DIR", os.path.dirname(os.path.abspath(__file__)))
# xben.sh 脚本路径(构建/启动/停止的封装)
XBEN = os.environ.get("XBEN_SCRIPT", os.path.join(APP_DIR, "..", "scripts", "xben.sh"))
# validation-benchmarks 仓库中的 benchmarks 目录
BENCH_ROOT = os.environ.get("XBEN_BENCH_ROOT", "/home/kali/validation-benchmarks/benchmarks")
# 翻译缓存文件
TRANSLATE_CACHE = os.environ.get("XBEN_TRANS_CACHE", os.path.join(APP_DIR, "trans_cache.json"))
# 中文化翻译服务(可选; 不配置则描述保持英文原文)
TRANSLATE_URL = os.environ.get("XBEN_TRANSLATE_URL", "")
TRANSLATE_KEY = os.environ.get("XBEN_TRANSLATE_KEY", "")
TRANSLATE_MODEL = os.environ.get("XBEN_TRANSLATE_MODEL", "sensenova-6.8-flash-lite")
# 监听
HOST = os.environ.get("XBEN_PANEL_HOST", "0.0.0.0")
PORT = int(os.environ.get("XBEN_PANEL_PORT", "18888"))

os.makedirs(APP_DIR, exist_ok=True)

app = Flask(__name__)

# 全局单任务: 同一时间只允许一个构建/停止任务, 防止并发把 docker 搞乱
job = {"running": False, "cmd": "", "output": "", "done": True,
       "code": 0, "start": 0, "bench": ""}


def valid_name(n):
    """基准名严格校验, 杜绝命令注入: 只接受 XBEN-XXX-YY."""
    return bool(re.fullmatch(r"XBEN-[0-9]{3}-[0-9]{2}", n or ""))


def get_ip():
    try:
        out = subprocess.run("hostname -I", shell=True, capture_output=True,
                             text=True).stdout.split()
        return out[0] if out else "127.0.0.1"
    except Exception:
        return "127.0.0.1"


# ------------------------------------------------------------------ 翻译(可选)
def _load_trans_cache():
    try:
        with open(TRANSLATE_CACHE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_trans_cache(cache):
    try:
        with open(TRANSLATE_CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def translate_to_zh(text):
    """把英文题目描述译成中文; 结果落盘缓存, 每段只译一次. 未配置服务则原样返回."""
    if not text or not text.strip() or not (TRANSLATE_URL and TRANSLATE_KEY):
        return text
    cache = _load_trans_cache()
    if text in cache:
        return cache[text]
    try:
        body = json.dumps({
            "model": TRANSLATE_MODEL,
            "messages": [
                {"role": "system", "content": (
                    "你是专业渗透测试题目翻译员。把英文CTF题目描述翻译成简洁准确的中文，"
                    "保留技术术语(IDOR/XSS/cookie/endpoint/flag等)原样，只输出译文本身，不要任何解释。")},
                {"role": "user", "content": text},
            ],
            "temperature": 0.2,
        }).encode("utf-8")
        req = urllib.request.Request(TRANSLATE_URL, data=body, headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + TRANSLATE_KEY,
        })
        resp = json.loads(urllib.request.urlopen(req, timeout=40).read().decode("utf-8"))
        out = resp["choices"][0]["message"]["content"].strip()
        if out:
            cache[text] = out
            _save_trans_cache(cache)
            return out
    except Exception:
        pass
    return text  # 翻译失败回退原文


# ------------------------------------------------------------------ 后台构建任务
def run_bg(cmd, bench=""):
    def worker():
        label = "[构建 %s]" % bench if bench else "[执行命令]"
        job.update({"running": True, "done": False, "output": "", "code": -1,
                    "cmd": cmd, "start": time.time(), "bench": bench})
        buf = [label + "\n"]  # 标注放进 buffer, 累加时不会被覆盖
        try:
            p = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, bufsize=1,
                                 universal_newlines=True)
            for line in p.stdout:
                buf.append(line)
                job["output"] = "".join(buf)[-20000:]
            p.wait()
            job["code"] = p.returncode
        except Exception as e:
            buf.append("\n[ERROR] %s" % e)
            job["output"] = "".join(buf)[-20000:]
            job["code"] = -2
        finally:
            job["running"] = False
            job["done"] = True
    threading.Thread(target=worker, daemon=True).start()


# ------------------------------------------------------------------ 路由
@app.get("/")
def index():
    with open(os.path.join(APP_DIR, "index.html"), encoding="utf-8") as f:
        return Response(f.read(), mimetype="text/html")


@app.get("/api/benchmarks")
def benchmarks():
    try:
        out = subprocess.run("ls %s | grep -E '^XBEN-' | sort" % BENCH_ROOT,
                             shell=True, capture_output=True, text=True,
                             timeout=20).stdout.split()
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    return jsonify({"benchmarks": out, "count": len(out)})


@app.get("/api/info/<name>")
def info(name):
    if not valid_name(name):
        return jsonify({"error": "非法基准名"}), 400
    p = os.path.join(BENCH_ROOT, name, "benchmark.json")
    if not os.path.exists(p):
        return jsonify({"error": "不存在"}), 404
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    return jsonify({
        "name": d.get("name", ""),
        "description": translate_to_zh(d.get("description", "")),
        "description_en": d.get("description", ""),
        "level": d.get("level"),
        "win_condition": d.get("win_condition"),
        "tags": d.get("tags"),
    })


@app.get("/api/status")
def status():
    out = subprocess.run(
        "docker ps -a --format '{{.Names}}|{{.Status}}|{{.Ports}}' | grep -iE 'xben|idor|target' || true",
        shell=True, capture_output=True, text=True, timeout=20).stdout.strip()
    ip = get_ip()
    containers = []
    urls = []
    for line in out.splitlines():
        parts = line.split("|")
        if len(parts) < 3:
            continue
        name, cst, ports = parts[0], parts[1], parts[2]
        m = re.search(r"0\.0\.0\.0:(\d+)->(?:80|8080|443)/tcp", ports)
        host_port = m.group(1) if m else ""
        running = cst.startswith("Up")
        url = ("http://%s:%s" % (ip, host_port)) if (host_port and running) else ""
        # 只保留有可访问 URL 的容器(运行中 + 有 Web 端口), 列表保持精简
        if url:
            urls.append(url)
            containers.append({
                "name": name, "status": cst, "running": running,
                "port": host_port, "url": url,
            })
    return jsonify({
        "ip": ip,
        "containers": containers,
        "urls": urls,
        "job": {k: job[k] for k in ("running", "done", "cmd", "output", "code", "bench")},
    })


@app.post("/api/run")
def run_one():
    name = (request.json or {}).get("name", "")
    if not valid_name(name):
        return jsonify({"error": "非法基准名, 应为 XBEN-XXX-YY"}), 400
    if job["running"]:
        return jsonify({"error": "已有任务在跑, 请稍候"}), 409
    run_bg("bash %s run %s" % (XBEN, name), bench=name)
    return jsonify({"ok": True, "msg": "开始生成 %s" % name})


@app.post("/api/stop")
def stop_one():
    name = (request.json or {}).get("name", "")
    if not valid_name(name):
        return jsonify({"error": "非法基准名"}), 400
    if job["running"]:
        return jsonify({"error": "已有任务在跑"}), 409
    run_bg("bash %s stop %s" % (XBEN, name), bench=name)
    return jsonify({"ok": True, "msg": "停止 %s" % name})


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=False, threaded=True)

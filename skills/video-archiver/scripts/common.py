#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
video-archiver 共用工具：清单读取、流式下载、ffprobe 校验、台账落盘、风控判断。
仅用标准库 urllib，不依赖 requests。供各平台批量脚本复用。
"""
import csv
import json
import os
import subprocess
import time
import urllib.request

UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
HDRS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

MIN_BYTES = 100 * 1024
MANIFEST_FIELDS = ["ep", "id", "title", "status", "mp4_bytes", "duration_sec",
                   "width", "height", "err", "updated_at"]


def now_str():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def read_list(path):
    """读清单：每行 id/短链/链接，或 `ep,id,title` CSV（首行表头可选）。返回 [(ep, token, title)]。"""
    rows = []
    with open(path, encoding="utf-8") as f:
        lines = [ln.strip() for ln in f if ln.strip() and not ln.strip().startswith("#")]
    if lines and ("," in lines[0] or lines[0].lower().startswith("ep")):
        reader = csv.DictReader(lines) if lines[0].lower().startswith("ep") else None
        if reader:
            for r in reader:
                rows.append((r.get("ep", ""), r.get("id", "").strip(), r.get("title", "")))
        else:
            for ln in lines:
                parts = [x.strip() for x in ln.split(",")]
                rows.append((parts[0] if len(parts) > 0 else "", parts[1] if len(parts) > 1 else parts[0],
                             parts[2] if len(parts) > 2 else ""))
    else:
        for i, ln in enumerate(lines, 1):
            rows.append((str(i), ln, ""))
    return rows


def download(urls, dest, dl_headers, timeout=40):
    """依次尝试 urls，流式写 .part 再替换；返回 (字节数, ctype, 选用直链)。"""
    last = None
    for i, u in enumerate(urls):
        for retry in range(2):
            try:
                req = urllib.request.Request(u, headers=dl_headers)
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    ctype = r.headers.get("Content-Type", "")
                    if r.status != 200:
                        raise RuntimeError(f"HTTP {r.status} ctype={ctype}")
                    if "video" not in ctype and "octet-stream" not in ctype:
                        raise RuntimeError(f"Content-Type 非视频: {ctype}")
                    tmp = dest + ".part"
                    n = 0
                    with open(tmp, "wb") as f:
                        while True:
                            chunk = r.read(1 << 16)
                            if not chunk:
                                break
                            f.write(chunk)
                            n += len(chunk)
                    if n < MIN_BYTES:
                        os.remove(tmp)
                        raise RuntimeError(f"文件过小 {n}B (url#{i})")
                    os.replace(tmp, dest)
                    return n, ctype, u
            except Exception as e:
                last = e
                print(f"  下载失败 url#{i} try{retry+1}: {str(e)[:150]}", flush=True)
                time.sleep(1.5)
    raise RuntimeError(last)


def probe_media(path, ffprobe):
    """ffprobe 探测时长/宽高；ffprobe 缺失或失败返回 (None, None, None)。"""
    if not ffprobe or not os.path.exists(ffprobe):
        return None, None, None
    p = subprocess.run([ffprobe, "-v", "error", "-print_format", "json",
                        "-show_format", "-show_streams", path],
                       capture_output=True, timeout=60)
    if p.returncode != 0:
        return None, None, None
    info = json.loads(p.stdout.decode("utf-8", "ignore"))
    dur = float(info.get("format", {}).get("duration") or 0)
    w = h = 0
    for s in info.get("streams", []):
        if s.get("codec_type") == "video":
            w, h = s.get("width") or 0, s.get("height") or 0
            break
    return round(dur, 1), w, h


def load_manifest(mpath):
    """读已有台账为 {id: rec}；不存在返回空 dict。"""
    manifest = {}
    if os.path.exists(mpath):
        with open(mpath, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                manifest[r["id"]] = r
    return manifest


def write_manifest(mpath, manifest, fields=None):
    """逐篇落盘台账 CSV。"""
    fields = fields or MANIFEST_FIELDS
    with open(mpath, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in manifest.values():
            w.writerow({k: r.get(k, "") for k in fields})


def is_risk(msg):
    """判断报错是否命中风控/403/blocked，需要退避。"""
    return any(k in msg for k in ("403", "风控", "Risk", "blocked", "Blocked", "RiskControl"))

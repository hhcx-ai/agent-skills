#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
开工前环境自检：报 Python / yt-dlp / ffprobe / ffmpeg 的版本与路径，
校验 scripts/*.py 可编译、脚本与参考文档齐全。标准库实现。

用法:
  python check_env.py

退出码: 0=关键项齐全；1=有缺失或编译失败。
"""
import os
import shutil
import subprocess
import sys
import py_compile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(HERE)
REFS = os.path.join(ROOT, "references")

results = []  # (level, item, detail)


def which(name):
    return shutil.which(name)


def version_of(bin_path, args):
    try:
        p = subprocess.run([bin_path] + args, capture_output=True, timeout=20, text=True)
        out = (p.stdout or p.stderr or "").strip().splitlines()
        return out[0] if out else "(无版本输出)"
    except Exception as e:
        return f"调用失败: {str(e)[:80]}"


def check_tool(name, args, optional=False):
    path = which(name)
    if path:
        results.append(("OK", name, f"{path}  {version_of(path, args)}"))
        return True
    results.append(("WARN" if optional else "MISSING", name, "未在 PATH 找到"))
    return False


def main():
    results.append(("OK", "python", f"{sys.executable}  {sys.version.split()[0]}"))

    check_tool("yt-dlp", ["--version"], optional=True)   # B站/兜底路线需要
    check_tool("ffprobe", ["-version"], optional=True)  # 成片校验
    check_tool("ffmpeg", ["-version"], optional=True)

    # 脚本编译
    py_files = [f for f in os.listdir(SCRIPTS) if f.endswith(".py")]
    bad = []
    for f in sorted(py_files):
        try:
            py_compile.compile(os.path.join(SCRIPTS, f), doraise=True)
        except Exception as e:
            bad.append(f"{f}: {str(e)[:60]}")
    if bad:
        for b in bad:
            results.append(("MISSING", "py 编译", b))
    else:
        results.append(("OK", "py 编译", f"{len(py_files)} 个脚本全部通过"))

    # 必备脚本/文档存在性
    must_files = [
        "scripts/common.py", "scripts/douyin_probe.py", "scripts/douyin_batch.py",
        "scripts/xhs_probe.py", "scripts/xhs_batch.py",
        "scripts/bili_download.ps1", "scripts/archive_probe.py",
        "scripts/check_env.py", "scripts/manifest_report.py",
        "scripts/postprocess.py", "scripts/selftest.py",
        "references/platform-matrix.md", "references/pitfalls.md",
        "references/douyin.md", "references/bilibili.md", "references/xiaohongshu.md",
    ]
    for rel in must_files:
        p = os.path.join(ROOT, rel.replace("/", os.sep))
        results.append(("OK" if os.path.exists(p) else "MISSING", rel, "" if os.path.exists(p) else "缺失"))

    # 输出
    level_icon = {"OK": "[OK] ", "WARN": "[WARN] ", "MISSING": "[XX] "}
    fail = 0
    for level, item, detail in results:
        if level == "MISSING":
            fail += 1
        print(f"{level_icon[level]}{item}: {detail}")

    print("\n说明: yt-dlp / ffprobe / ffmpeg 为可选；抖音、小红书自研脚本仅用标准库 urllib，"
          "ffprobe 缺失时批量脚本跳过校验只记字节数。")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()

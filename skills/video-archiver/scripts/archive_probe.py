#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一探针入口：丢一个链接 / id 进来，自动判平台（抖音 / 小红书 / B站），
路由到对应提取器，统一输出平台、id、标题、时长、宽高、直链；--head 做流校验。

用法:
  python archive_probe.py <链接|id> [--head]
  python archive_probe.py 7639338500759866678 --head
  python archive_probe.py https://xhslink.com/o/xxxx --head
  python archive_probe.py https://www.bilibili.com/video/BV1FtUBzEEC8/

退出码: 0=识别并取到元数据/直链; 1=识别失败或解析失败; 2=无可用播放地址
"""
import os
import re
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
from douyin_probe import expand_id, parse_share, pick_play_urls, DL_HDRS as DY_DL  # noqa: E402
from xhs_probe import resolve_url, parse_page, DL_HDRS as XHS_DL  # noqa: E402


def detect(token):
    t = token.strip()
    if re.fullmatch(r"\d{15,25}", t):
        return "douyin"
    if "douyin.com" in t or "iesdouyin.com" in t:
        return "douyin"
    if "xhslink.com" in t or "xiaohongshu.com" in t:
        return "xhs"
    if "bilibili.com" in t or re.match(r"^BV[0-9A-Za-z]{10}$", t) or re.fullmatch(r"av\d+", t):
        return "bili"
    return None


def head_check(url, dl_headers):
    try:
        req = urllib.request.Request(url, headers=dl_headers)
        with urllib.request.urlopen(req, timeout=30) as r:
            head = r.read(262144)
            ctype = r.headers.get("Content-Type", "")
            ok = "video" in ctype or "octet-stream" in ctype
            print(f"[HEAD] status={r.status} ctype={ctype} 读到={len(head)}B 魔数={head[:12].hex()} 可用={ok}")
    except Exception as e:
        print(f"[HEAD] 直链校验失败: {e}")
        return False
    return True


def run_douyin(token, do_head):
    aid = expand_id(token)
    item = parse_share(aid)
    if item.get("images"):
        print("平台: 抖音")
        print(f"aweme_id = {aid}")
        print("[WARN] 图集类型，非视频，无播放直链")
        return 2
    video = item.get("video") or {}
    urls = pick_play_urls(item)
    print("平台: 抖音")
    print(f"aweme_id = {aid}")
    print("标题:", (item.get("desc") or "")[:60])
    print("时长(秒):", video.get("duration"), " 宽高:", video.get("width"), "x", video.get("height"))
    if not urls:
        print("[FAIL] 无可用播放地址")
        return 2
    print(f"候选直链 {len(urls)} 条:")
    for u in urls:
        print("  ", u[:130])
    if do_head and not head_check(urls[0], DY_DL):
        return 2
    return 0


def run_xhs(token, do_head):
    final, note_id = resolve_url(token)
    req = urllib.request.Request(final, headers={"User-Agent": common.UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        html = r.read().decode("utf-8", "ignore")
    info = parse_page(html)
    urls = info.get("urls") or []
    print("平台: 小红书")
    print(f"note_id = {note_id}")
    print("标题:", info.get("title", "")[:60] or "(未取到)")
    print("时长(秒):", info.get("duration"))
    if not urls:
        print("[FAIL] 无可用播放地址（可能为图集/受限笔记）")
        return 2
    print(f"候选直链 {len(urls)} 条:")
    for u in urls:
        print("  ", u[:130])
    if do_head and not head_check(urls[0], XHS_DL):
        return 2
    return 0


def run_bili(token, do_head):
    # B站实际取流走 bili_download.ps1；这里用 yt-dlp 模拟列出元数据，不下载。
    url = token if token.startswith("http") else f"https://www.bilibili.com/video/{token}/"
    print("平台: B站")
    print("说明: 批量/多 P 下载走 scripts/bili_download.ps1；此处仅 yt-dlp 模拟探测。")
    try:
        out = subprocess.run(
            ["yt-dlp", "--simulate", "--no-playlist",
             "--print", "%(title)s|%(duration)s|%(width)sx%(height)s|%(id)s", url],
            capture_output=True, timeout=60, text=True)
        if out.returncode != 0:
            print("[FAIL] yt-dlp 探测失败:", (out.stderr or "")[:200])
            return 1
        line = out.stdout.strip().splitlines()[0]
        title, dur, wh, bid = (line.split("|") + [""] * 4)[:4]
        print("BV/av:", bid)
        print("标题:", title[:60])
        print("时长(秒):", dur, " 宽高:", wh)
        return 0
    except FileNotFoundError:
        print("[FAIL] 未找到 yt-dlp，请在 PATH 安装或用 bili_download.ps1")
        return 1


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    do_head = "--head" in sys.argv
    if not args:
        print(__doc__)
        sys.exit(1)
    token = args[0]

    platform = detect(token)
    if platform is None:
        print(f"[FAIL] 未识别平台: {token}")
        sys.exit(1)
    try:
        if platform == "douyin":
            code = run_douyin(token, do_head)
        elif platform == "xhs":
            code = run_xhs(token, do_head)
        else:
            code = run_bili(token, do_head)
    except Exception as e:
        print(f"[FAIL] {e}")
        sys.exit(1)
    sys.exit(code or 0)


if __name__ == "__main__":
    main()

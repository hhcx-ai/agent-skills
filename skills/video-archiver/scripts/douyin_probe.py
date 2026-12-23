#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
抖音单集探针：给定 aweme_id 或 v.douyin.com 短链，解析分享页内嵌数据，
返回可下载直链并做头校验。仅用标准库 urllib，免 requests / 免 cookie。

用法:
  python douyin_probe.py <aweme_id 或短链> [--head]
  python douyin_probe.py 7639338500759866678 --head
  python douyin_probe.py https://v.douyin.com/xxxx/ --head

退出码: 0=解析到直链; 1=分享页解析失败; 2=无可用播放地址
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
HDRS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
}
DL_HDRS = {"User-Agent": UA, "Referer": "https://www.iesdouyin.com/"}


def http_get(url, headers, timeout=25, max_bytes=None):
    """返回 (status, ctype, body)。max_bytes 限制只读前 N 字节。"""
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        ctype = r.headers.get("Content-Type", "")
        if max_bytes is None:
            body = r.read()
        else:
            body = r.read(max_bytes)
        return r.status, ctype, body


def expand_id(token):
    """短链跟随 302，从最终 URL 正则取 19 位 aweme_id；已是 id 直接返回。"""
    token = token.strip()
    if re.fullmatch(r"\d{15,25}", token):
        return token
    m = re.search(r"/video/(\d{15,25})", token)
    if m:
        return m.group(1)
    if "douyin.com" in token:
        try:
            # 跟随重定向，urlopen 会暴露最终地址
            req = urllib.request.Request(token, headers=HDRS)
            with urllib.request.urlopen(req, timeout=25) as r:
                final = r.geturl()
            m = re.search(r"/video/(\d{15,25})", final)
            if m:
                return m.group(1)
        except Exception as e:
            raise RuntimeError(f"短链展开失败: {e}")
    raise RuntimeError(f"无法从输入识别 aweme_id: {token}")


def find_key(obj, key, max_depth=40):
    stack = [(obj, 0)]
    while stack:
        cur, d = stack.pop()
        if d > max_depth:
            continue
        if isinstance(cur, dict):
            if key in cur:
                return cur[key]
            for v in cur.values():
                if isinstance(v, (dict, list)):
                    stack.append((v, d + 1))
        elif isinstance(cur, list):
            for v in cur:
                if isinstance(v, (dict, list)):
                    stack.append((v, d + 1))
    return None


def parse_share(aweme_id, retries=3):
    url = f"https://www.iesdouyin.com/share/video/{aweme_id}/"
    last = None
    for attempt in range(1, retries + 1):
        try:
            st, _, body = http_get(url, HDRS, timeout=25)
            if st != 200:
                raise RuntimeError(f"HTTP {st}")
            html = body.decode("utf-8", "ignore")
            idx = html.find("window._ROUTER_DATA")
            if idx < 0:
                raise RuntimeError("window._ROUTER_DATA 未找到（页面空壳/被风控）")
            eq = html.find("=", idx)
            data, _ = json.JSONDecoder().raw_decode(html[eq + 1:].lstrip())
            vir = find_key(data, "videoInfoRes")
            if not vir:
                raise RuntimeError("videoInfoRes 缺失")
            items = vir.get("item_list") or []
            if not items:
                raise RuntimeError("item_list 为空")
            return items[0]
        except Exception as e:
            last = e
            print(f"  解析失败 attempt {attempt}/{retries}: {str(e)[:160]}", flush=True)
            if attempt < retries:
                time.sleep(2 + attempt * 0.5)
    raise RuntimeError(last)


def pick_play_urls(item):
    video = item.get("video") or {}
    cands = []
    for key in ("play_addr", "play_addr_h264", "play_addr_265", "download_addr"):
        a = video.get(key)
        if isinstance(a, dict):
            for u in (a.get("url_list") or []):
                if isinstance(u, str) and u:
                    cands.append(u.replace("/playwm/", "/play/"))
    uniq, seen = [], set()
    for u in cands:
        if u not in seen:
            seen.add(u)
            uniq.append(u)
    return uniq


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    do_head = "--head" in sys.argv
    if not args:
        print(__doc__)
        sys.exit(1)
    token = args[0]

    try:
        aid = expand_id(token)
    except Exception as e:
        print(f"[FAIL] {e}")
        sys.exit(1)
    print(f"aweme_id = {aid}")

    try:
        item = parse_share(aid)
    except Exception as e:
        print(f"[FAIL] 解析失败: {e}")
        sys.exit(1)

    video = item.get("video") or {}
    stats = item.get("statistics") or {}
    print("标题:", (item.get("desc") or "")[:60])
    print("时长(秒):", video.get("duration"), " 宽高:", video.get("width"), "x", video.get("height"))
    print("点赞:", stats.get("digg_count"), " 评论:", stats.get("comment_count"))
    if item.get("images"):
        print("[WARN] 图集类型，非视频，无播放直链")
        sys.exit(2)

    urls = pick_play_urls(item)
    if not urls:
        print("[FAIL] 无可用播放地址")
        sys.exit(2)
    print(f"候选直链 {len(urls)} 条:")
    for u in urls:
        print("  ", u[:130])

    if do_head:
        try:
            st, ctype, head = http_get(urls[0], DL_HDRS, timeout=30, max_bytes=262144)
            magic = head[:12].hex()
            ok = "video" in ctype or "octet-stream" in ctype
            print(f"[HEAD] status={st} ctype={ctype} 读到={len(head)}B 魔数={magic} 直链可用={ok}")
        except Exception as e:
            print(f"[HEAD] 直链校验失败: {e}")
            sys.exit(2)


if __name__ == "__main__":
    main()

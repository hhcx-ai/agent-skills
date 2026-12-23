#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小红书单集探针：给定 xhslink 短链 / discovery/item 链接 / note_id，
跟随重定向取完整落地 URL（保留 xsec_token），解析页面 SSR 内嵌 JSON，
返回各档位 mp4 直链并做头校验。仅用标准库 urllib，免 requests / 免 cookie。

用法:
  python xhs_probe.py <短链|笔记链接|note_id> [--head]
  python xhs_probe.py https://xhslink.com/o/2ZEB2eg35DD --head
  python xhs_probe.py https://www.xiaohongshu.com/discovery/item/6b06718f...?xsec_token=... --head

退出码: 0=解析到直链; 1=分享页解析失败; 2=无可用播放地址
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
import urllib.parse

UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
HDRS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
}
DL_HDRS = {"User-Agent": UA, "Referer": "https://www.xiaohongshu.com/"}

NOTE_ID_RE = re.compile(r"/(?:explore|discovery/item)/([0-9a-f]{20,24})")


def http_get(url, headers, timeout=25, max_bytes=None):
    """返回 (status, ctype, body, final_url)。max_bytes 限制只读前 N 字节。"""
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        ctype = r.headers.get("Content-Type", "")
        body = r.read() if max_bytes is None else r.read(max_bytes)
        return r.status, ctype, body, r.geturl()


def resolve_url(token):
    """短链跟随 302，返回 (final_url, note_id)。已是落地链/裸 id 直接规整。"""
    token = token.strip()
    m = NOTE_ID_RE.search(token)
    if m:
        note_id = m.group(1)
        final = token if token.startswith("http") else f"https://www.xiaohongshu.com/explore/{note_id}"
        return final, note_id
    if re.fullmatch(r"[0-9a-f]{20,24}", token):
        return f"https://www.xiaohongshu.com/explore/{token}", token
    if token.startswith("http"):
        _, _, body, final = http_get(token, HDRS)
        m2 = NOTE_ID_RE.search(final)
        if m2:
            return final, m2.group(1)
        raise RuntimeError("跳转后未识别到 note_id")
    raise RuntimeError(f"无法从输入识别笔记: {token}")


def _unescape(s):
    # 解 JSON 转义的 \u002F -> / 、\/ -> /；URL 为 ASCII，安全
    s = s.replace("\\u002F", "/").replace("\\/", "/")
    return s


def parse_page(html, retries=3):
    """从 SSR 内嵌转义 JSON 提取标题/时长/直链。返回 dict。"""
    last = None
    for attempt in range(1, retries + 1):
        try:
            if "你访问的页面不见了" in html:
                raise RuntimeError("笔记已删/被限流（页面不见了）")
            if "master_url" not in html and "originVideoKey" not in html:
                raise RuntimeError("页面未注入视频数据（空壳/登录墙/风控）")

            title = ""
            tm = re.search(r'\\?"title\\?":\\?"([^"\\]{2,80})', html)
            if tm:
                title = _unescape(tm.group(1))
            if not title:
                dm2 = re.search(r'\\?"desc\\?":\\?"([^"\\]{2,80})', html)
                if dm2:
                    title = _unescape(dm2.group(1))

            dur = None
            dm = re.search(r'\\?"video_duration\\?":(\d+)', html)
            if dm:
                dur = round(int(dm.group(1)) / 1000, 2)
            else:
                durs = [int(x) for x in re.findall(r'\\?"duration\\?":(\d+)', html)]
                if durs:
                    dur = round(max(durs) / 1000, 2)

            def _str_fields(key):
                """兼容转义/未转义态，提取字符串值列表。"""
                return re.findall(r'\\?"' + key + r'\\?":\\?"(.*?)\\?"', html)

            urls = []
            for u in _str_fields("master_url"):
                urls.append(_unescape(u))
            bk = re.search(r'\\?"backup_urls\\?":\[(.*?)\]', html)
            if bk:
                for u in re.findall(r'https?://[^\s"\\]+', bk.group(1)):
                    urls.append(_unescape(u))
            for k in _str_fields("originVideoKey"):
                key = _unescape(k)
                urls.append("https://sns-video-bd.xhscdn.com/" + key)

            uniq, seen = [], set()
            for u in urls:
                if u and u not in seen:
                    seen.add(u)
                    uniq.append(u)
            return {"title": title, "duration": dur, "urls": uniq}
        except Exception as e:
            last = e
            print(f"  解析失败 attempt {attempt}/{retries}: {str(e)[:160]}", flush=True)
            if attempt < retries:
                time.sleep(2 + attempt * 0.5)
    raise RuntimeError(last)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    do_head = "--head" in sys.argv
    if not args:
        print(__doc__)
        sys.exit(1)
    token = args[0]

    try:
        final, note_id = resolve_url(token)
    except Exception as e:
        print(f"[FAIL] {e}")
        sys.exit(1)
    print(f"note_id = {note_id}")
    print(f"落地页 = {final[:150]}")

    try:
        st, _, body, _ = http_get(final, HDRS)
        if st != 200:
            raise RuntimeError(f"HTTP {st}")
        info = parse_page(body.decode("utf-8", "ignore"))
    except Exception as e:
        print(f"[FAIL] 解析失败: {e}")
        sys.exit(1)

    print("标题:", info["title"][:60] if info["title"] else "(未取到)")
    print("时长(秒):", info["duration"])
    if not info["urls"]:
        print("[FAIL] 无可用播放地址")
        sys.exit(2)

    print(f"候选直链 {len(info['urls'])} 条:")
    for u in info["urls"]:
        print("  ", u[:130])

    if do_head:
        try:
            st, ctype, head, _ = http_get(info["urls"][0], DL_HDRS, timeout=30, max_bytes=262144)
            magic = head[:12].hex()
            ok = "video" in ctype or "octet-stream" in ctype
            print(f"[HEAD] status={st} ctype={ctype} 读到={len(head)}B 魔数={magic} 直链可用={ok}")
        except Exception as e:
            print(f"[HEAD] 直链校验失败: {e}")
            sys.exit(2)


if __name__ == "__main__":
    main()

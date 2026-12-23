#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小红书批量归档：读清单逐篇展开短链、解析 SSR 取各档位直链、落盘 video.mp4，
ffprobe 校验并写 manifest.csv 台账。标准库 urllib，免 requests / 免 cookie。

清单文件格式（任选其一）:
  1) 每行一个 xhslink 短链 / discovery/item 链接 / note_id，# 开头为注释
  2) CSV: ep,id,title（首行表头可选）

用法:
  python xhs_batch.py --list notes.txt --out ./归档 --ffprobe <ffprobe路径>
  python xhs_batch.py --list notes.csv --out ./归档

参数:
  --list     清单文件路径（必填）
  --out      成片输出根目录（必填）
  --ffprobe  ffprobe 可执行路径；留空则在 PATH 中查找，找不到则跳过校验
  --sleep    每篇间隔秒数，默认 0.7
  --backoff  命中风控/403 暂停秒数，默认 300
"""
import argparse
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
from xhs_probe import resolve_url, parse_page, DL_HDRS, UA  # noqa: E402


def pick_url(urls):
    """优先高清档（路径段 _537），否则取第一条。"""
    if not urls:
        return None
    for u in urls:
        if "_537" in u:
            return u
    return urls[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ffprobe", default="")
    ap.add_argument("--sleep", type=float, default=0.7)
    ap.add_argument("--backoff", type=float, default=300)
    args = ap.parse_args()

    ffprobe = args.ffprobe or "ffprobe"
    if not os.path.exists(ffprobe):
        ffprobe = "ffprobe"
    os.makedirs(args.out, exist_ok=True)
    mpath = os.path.join(args.out, "manifest.csv")

    rows_in = common.read_list(args.list)
    manifest = common.load_manifest(mpath)
    fields = common.MANIFEST_FIELDS
    done = fail = skip = 0

    for ep, token, title in rows_in:
        try:
            final, note_id = resolve_url(token)
        except Exception as e:
            print(f"[{ep}] FAIL 识别 note: {e}")
            fail += 1
            continue
        d = os.path.join(args.out, f"{ep.zfill(3)}_{note_id}")
        mp4 = os.path.join(d, "video.mp4")
        rec = manifest.get(note_id, {})
        rec.update({"ep": ep, "id": note_id, "title": title[:80]})

        if os.path.exists(mp4) and os.path.getsize(mp4) > common.MIN_BYTES:
            print(f"[{ep}] skip 已存在 {os.path.getsize(mp4)//1024}KB")
            skip += 1
            manifest[note_id] = rec
            continue

        os.makedirs(d, exist_ok=True)
        try:
            req = urllib.request.Request(final, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                html = r.read().decode("utf-8", "ignore")
            info = parse_page(html)
            urls = info.get("urls") or []
            chosen = pick_url(urls)
            if not chosen:
                raise RuntimeError("无可用播放地址（可能为图集/受限笔记）")
            n, ctype, _ = common.download([chosen], mp4, DL_HDRS)
            dur, w, h = common.probe_media(mp4, ffprobe)
            rec.update({"status": "success", "mp4_bytes": n, "duration_sec": dur,
                        "width": w, "height": h, "title": info.get("title", title)[:80],
                        "err": "", "updated_at": common.now_str()})
            print(f"[{ep}] OK {n//1024}KB dur={dur} {w}x{h}")
            done += 1
        except Exception as ex:
            msg = str(ex).replace("\n", " ")[:300]
            rec.update({"status": "failed", "err": msg, "updated_at": common.now_str()})
            print(f"[{ep}] FAIL {msg[:180]}")
            fail += 1
            if common.is_risk(msg):
                print(f"  命中风控，暂停 {args.backoff}s")
                time.sleep(args.backoff)
        manifest[note_id] = rec

        common.write_manifest(mpath, manifest, fields)
        time.sleep(args.sleep)

    print(f"\n结束: 成功={done} 跳过={skip} 失败={fail} 共{len(rows_in)}篇")


if __name__ == "__main__":
    main()

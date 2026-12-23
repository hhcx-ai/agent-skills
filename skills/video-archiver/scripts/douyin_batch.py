#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
抖音批量归档：读清单逐集解析分享页、取无水印直链、落盘 video.mp4，
ffprobe 校验并写 manifest.csv 台账。标准库 urllib，免 requests / 免 cookie。

清单文件格式（任选其一）:
  1) 每行一个 aweme_id 或 v.douyin.com 短链，# 开头为注释
  2) CSV: ep,id,title（首行表头可选）

用法:
  python douyin_batch.py --list eps.txt --out ./归档 --ffprobe <ffprobe路径>
  python douyin_batch.py --list eps.csv --out ./归档

参数:
  --list     清单文件路径（必填）
  --out      成片输出根目录（必填）
  --ffprobe  ffprobe 可执行路径；留空则在 PATH 中查找，找不到则跳过校验
  --sleep    每集间隔秒数，默认 0.7
  --backoff  命中风控/403 暂停秒数，默认 300
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
from douyin_probe import expand_id, parse_share, pick_play_urls, DL_HDRS  # noqa: E402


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
        ffprobe = "ffprobe"  # 退到 PATH
    os.makedirs(args.out, exist_ok=True)
    mpath = os.path.join(args.out, "manifest.csv")

    rows_in = common.read_list(args.list)
    manifest = common.load_manifest(mpath)
    fields = common.MANIFEST_FIELDS
    done = fail = skip = 0

    for ep, token, title in rows_in:
        try:
            aid = expand_id(token)
        except Exception as e:
            print(f"[{ep}] FAIL 识别 id: {e}")
            fail += 1
            continue
        d = os.path.join(args.out, f"{ep.zfill(3)}_{aid}")
        mp4 = os.path.join(d, "video.mp4")
        rec = manifest.get(aid, {})
        rec.update({"ep": ep, "id": aid, "title": title[:80]})

        if os.path.exists(mp4) and os.path.getsize(mp4) > common.MIN_BYTES:
            print(f"[{ep}] skip 已存在 {os.path.getsize(mp4)//1024}KB")
            skip += 1
            manifest[aid] = rec
            continue

        os.makedirs(d, exist_ok=True)
        try:
            item = parse_share(aid)
            if item.get("images"):
                raise RuntimeError("图集类型，非视频")
            urls = pick_play_urls(item)
            if not urls:
                raise RuntimeError("无可用播放地址")
            n, ctype, _ = common.download(urls, mp4, DL_HDRS)
            dur, w, h = common.probe_media(mp4, ffprobe)
            rec.update({"status": "success", "mp4_bytes": n, "duration_sec": dur,
                        "width": w, "height": h, "err": "", "updated_at": common.now_str()})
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
        manifest[aid] = rec

        common.write_manifest(mpath, manifest, fields)
        time.sleep(args.sleep)

    print(f"\n结束: 成功={done} 跳过={skip} 失败={fail} 共{len(rows_in)}集")


if __name__ == "__main__":
    main()

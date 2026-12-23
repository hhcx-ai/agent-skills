#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
台账复核：合并一个或多个归档目录下的 manifest.csv，统计成功/失败/跳过、
总字节、总时长、分辨率分布、失败明细与缺集，可选导出合并台账。

用法:
  python manifest_report.py --dir ./归档
  python manifest_report.py --dir ./合集A --dir ./合集B --csv merged.csv
  python manifest_report.py --file ./归档/manifest.csv

参数:
  --dir   归档根目录（可多次给），递归查找其中的 manifest.csv
  --file  直接指定 manifest.csv（可多次给）
  --csv   可选，导出合并后的台账 CSV 路径
"""
import argparse
import csv
import glob
import os
import sys

FIELDS = ["ep", "id", "title", "status", "mp4_bytes", "duration_sec",
          "width", "height", "err", "updated_at"]


def load_csv(path, manifest):
    n = 0
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not r.get("id"):
                continue
            manifest[r["id"]] = r
            n += 1
    return n


def collect(args):
    paths = list(args.file or [])
    for d in args.dir or []:
        paths += glob.glob(os.path.join(d, "**", "manifest.csv"), recursive=True)
    manifest = {}
    for p in paths:
        if os.path.exists(p):
            load_csv(p, manifest)
    return paths, manifest


def human_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def fmt_dur(sec):
    sec = int(round(float(sec or 0)))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", action="append", default=[])
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--csv", default="")
    args = ap.parse_args()

    paths, manifest = collect(args)
    if not manifest:
        print("[FAIL] 未读到任何 manifest.csv 记录")
        sys.exit(1)

    rows = list(manifest.values())
    status_count = {}
    bytes_total = 0.0
    dur_total = 0.0
    res_dist = {}
    failed = []
    eps = []

    for r in rows:
        st = r.get("status", "") or "(空)"
        status_count[st] = status_count.get(st, 0) + 1
        try:
            b = float(r.get("mp4_bytes") or 0)
            if st == "success":
                bytes_total += b
        except ValueError:
            b = 0
        try:
            if st == "success":
                dur_total += float(r.get("duration_sec") or 0)
        except ValueError:
            pass
        if st == "success":
            wh = f"{r.get('width') or '?'}x{r.get('height') or '?'}"
            res_dist[wh] = res_dist.get(wh, 0) + 1
        elif st == "failed":
            failed.append(r)
        ep = (r.get("ep") or "").strip()
        if ep.isdigit():
            eps.append(int(ep))

    print("== 台账复核报告 ==")
    print(f"台账文件: {len(paths)} 个；记录总数: {len(rows)}")
    for st, n in sorted(status_count.items()):
        print(f"  {st}: {n}")
    print(f"成片总大小: {human_size(bytes_total)}")
    print(f"总时长: {fmt_dur(dur_total)}")
    if res_dist:
        print("分辨率分布:")
        for wh, n in sorted(res_dist.items(), key=lambda x: -x[1]):
            print(f"  {wh}: {n}")

    if eps:
        full = set(range(1, max(eps) + 1))
        missing = sorted(full - set(eps))
        if missing:
            print(f"缺集(按 ep 序号, 1..{max(eps)}): {', '.join(str(e) for e in missing)}")
        else:
            print(f"缺集: 无（1..{max(eps)} 齐全）")

    if failed:
        print(f"\n失败明细 {len(failed)} 条:")
        for r in failed:
            print(f"  [{r.get('ep','')}] {r.get('id','')} {r.get('title','')[:30]} -- {r.get('err','')[:100]}")

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            for r in manifest.values():
                w.writerow({k: r.get(k, "") for k in FIELDS})
        print(f"\n合并台账已导出: {args.csv}")


if __name__ == "__main__":
    main()

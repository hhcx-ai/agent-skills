#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
回归样本回放：用内置已知活样本逐条跑探针，确认站点改版没把提取器打挂。
- PASS  = 识别平台并取到元数据/直链
- WARN  = 样本失效/被限流/网络不可达（样本本身问题，不算链路坏）
- FAIL  = 提取器报错或字段全空（链路需要排查）

用法:
  python selftest.py            # 跑全部内置样本
  python selftest.py --only douyin,xhs

退出码: 0=无 FAIL；1=存在 FAIL。
"""
import argparse
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archive_probe as ap  # noqa: E402

# (platform, token, 备注)。样本失效时把对应条目注释或替换为新活样本。
SAMPLES = [
    ("douyin", "7639338500759866678", "初心 EP1"),
    ("xhs", "https://xhslink.com/o/2ZEB2eg35DD", "小红书活笔记"),
    ("bili", "BV1FtUBzEEC8", "持械入宋合集"),
]

WARN_KEYS = ("不见了", "空壳", "风控", "受限", "403", "超时", "不可达",
             "timeout", "blocked", "Blocked", "RiskControl", "网络")

ROUTE = {
    "douyin": ap.run_douyin,
    "xhs": ap.run_xhs,
    "bili": ap.run_bili,
}


def classify(msg, code):
    if code == 0:
        return "PASS", ""
    if any(k in msg for k in WARN_KEYS):
        return "WARN", msg[:120]
    return "FAIL", (msg or f"退出码 {code}")[:120]


def main():
    ap_args = argparse.ArgumentParser()
    ap_args.add_argument("--only", default="", help="逗号分隔，只跑指定平台")
    args = ap_args.parse_args()
    only = {x.strip() for x in args.only.split(",") if x.strip()}

    results = []
    for platform, token, note in SAMPLES:
        if only and platform not in only:
            continue
        print(f"\n===== [{platform}] {note}  {token} =====")
        try:
            code = ROUTE[platform](token, do_head=False)
            status, detail = classify("", code)
        except Exception as e:
            detail = f"{type(e).__name__}: {e}"
            status, detail = classify(detail, 1)
            traceback.print_exc(limit=1)
        results.append((platform, note, status, detail))
        print(f"  -> {status} {detail}")

    print("\n===== 回归汇总 =====")
    cnt = {"PASS": 0, "WARN": 0, "FAIL": 0}
    for platform, note, status, detail in results:
        cnt[status] += 1
        print(f"  [{status}] {platform:6} {note} {detail}")
    print(f"\nPASS={cnt['PASS']}  WARN={cnt['WARN']}  FAIL={cnt['FAIL']}")
    sys.exit(1 if cnt["FAIL"] else 0)


if __name__ == "__main__":
    main()

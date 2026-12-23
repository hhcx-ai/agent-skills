# -*- coding: utf-8 -*-
"""锚点体检自包含回归测试（随技能包分发，不依赖任何外部数据）。

运行：python tests/test_anchor_check.py
覆盖：正常卡通过、错配锚点被拦、锚点不存在被拦、跨块 related_blocks 通过、向后兼容。
"""
import json
import os
import sys
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V = ROOT / 'scripts' / 'validate_cards.py'

BLOCKS = [
    {"block_id": "B-CONCLUSION", "text":
        "2025 年新晋白金里历史占两席，《绍宋》《北宋穿越指南》；"
        "科举文是黑马赛道，三戒大师《状元郎》。策略：只发第一本。"},
    {"block_id": "B-LIST", "text":
        "本期三江一共 16 本作品列表：仙侠、都市、体育、轻小说，逐条如下。"},
    {"block_id": "B-PC", "text": "这个电脑的配置还能用吗？装了哪些软件？"},
    {"block_id": "B-EXTRA", "text": "补充：三江推荐位每期约 17 本，历史分类缺席。"},
]


def make_card(cid, block_id, related=None):
    src = {"session_id": "s1", "date": "2026-09-27", "file": "x.md",
           "block_id": block_id}
    if related:
        src["related_blocks"] = related
    return {
        "card_id": cid,
        "title": "起点三江赛道分析：历史文稀有、科举文黑马",
        "topic": "调研结论",
        "memory_type": "fact",
        "confidence": "confirmed",
        "summary": "2026-09 起点三江推荐位统计显示历史文稀缺，同期 2025 新晋白金中历史占两席，"
                   "科举文被点名为黑马赛道，与现有骨架吻合，值得作为窄门机会尝试。",
        "key_points": [
            "《绍宋》《北宋穿越指南》为 2025 新晋白金历史文",
            "科举文为黑马赛道（三戒大师《状元郎》等）",
            "策略：只发第一本，用网文玩法重新包装",
        ],
        "source": src,
        "created_at": "2026-11-05T19:00:00+08:00",
        "tags": ["起点", "赛道"],
    }


def run(cards, use_blocks=True, strict=True):
    d = tempfile.mkdtemp(prefix='anchor_selftest_')
    cp = os.path.join(d, 'cards.json')
    bp = os.path.join(d, 'blocks.json')
    with open(cp, 'w', encoding='utf-8') as f:
        json.dump(cards, f, ensure_ascii=False)
    with open(bp, 'w', encoding='utf-8') as f:
        json.dump(BLOCKS, f, ensure_ascii=False)
    cmd = [sys.executable, str(V), '--input', cp]
    if use_blocks:
        cmd += ['--blocks-json', bp]
    if strict:
        cmd.append('--strict')
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    finally:
        for p in (cp, bp):
            try:
                os.unlink(p)
            except OSError:
                pass
        try:
            os.rmdir(d)
        except OSError:
            pass


def main():
    cases = []

    rc, out = run([make_card('KB-2026-11-05-901', 'B-CONCLUSION')])
    cases.append(('正常卡通过', rc == 0, out))

    rc, out = run([make_card('KB-2026-11-05-902', 'B-LIST')])
    cases.append(('错配锚点被拦下', rc == 1 and '锚点疑似错配' in out, out))

    rc, out = run([make_card('KB-2026-11-05-903', 'NO-SUCH-BLOCK')])
    cases.append(('不存在的锚点被拦下', rc == 1 and '锚点失效' in out, out))

    rc, out = run([make_card('KB-2026-11-05-904', 'B-LIST',
                             related=['B-CONCLUSION', 'B-EXTRA'])])
    cases.append(('跨块 related_blocks 通过', rc == 0, out))

    rc, out = run([make_card('KB-2026-11-05-905', 'B-LIST')], use_blocks=False)
    cases.append(('不传 --blocks-json 向后兼容', rc == 0, out))

    ok = True
    for name, passed, out in cases:
        print('[%s] %s' % ('PASS' if passed else 'FAIL', name))
        if not passed:
            for line in out.strip().splitlines():
                print('       ' + line[:160])
        ok &= passed
    print('\n自包含回归测试：%d/%d 通过' % (sum(1 for _, p, _ in cases if p), len(cases)))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()

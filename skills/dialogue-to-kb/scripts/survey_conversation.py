# -*- coding: utf-8 -*-
"""对话盘点脚本：从导出的对话 Markdown 中提取统计信息，帮助 Agent 快速了解对话内容分布。

用法：
    python survey_conversation.py --input <对话md文件或目录> [--top-words 30]

输出：控制台统计摘要（消息数/天数/词频/时间范围），并生成 <input> 旁的《盘点概览.md》。
"""
import os
import re
import sys
import glob
import argparse
import collections
import datetime

USER_RE = re.compile(r'^### 👤 你 · (\d{2}-\d{2} \d{2}:\d{2})', re.M)
ASSIST_RE = re.compile(r'^### 🤖 我 · (\d{2}-\d{2} \d{2}:\d{2})', re.M)
DAY_RE = re.compile(r'^# (\d{4}-\d{2}-\d{2})', re.M)
TOOL_RE = re.compile(r'^> 🛠 (\w+)\s', re.M)


def collect_files(path):
    if os.path.isfile(path):
        return [path]
    pats = glob.glob(os.path.join(path, '*.md'))
    # 排除分章版（避免重复统计），优先统计"完整对话记录"
    full = [p for p in pats if '完整对话记录' in os.path.basename(p)]
    if full:
        return full
    return sorted(pats)


def tokenize(text):
    # 中文按字组词（bigram 近似），英文按词
    cjk = re.findall(r'[\u4e00-\u9fff]{2,}', text)
    words = []
    for seg in cjk:
        for i in range(len(seg) - 1):
            words.append(seg[i:i + 2])
    words += [w.lower() for w in re.findall(r'[a-zA-Z][a-zA-Z0-9_\-\.]{1,}', text)]
    return words


def survey(path):
    text = open(path, encoding='utf-8').read()
    n_user = len(USER_RE.findall(text))
    n_assist = len(ASSIST_RE.findall(text))
    days = DAY_RE.findall(text)
    tools = collections.Counter(TOOL_RE.findall(text))

    # 时间范围（取 user 消息时间）
    times = USER_RE.findall(text)
    # 去掉正文里可能重复的标题行（正文含 ### 的除外），以第一个为准简单处理
    # 直接按出现顺序取首尾
    start = times[0] if times else ''
    end = times[-1] if times else ''

    # 词频（去掉工具调用/常见词）
    body = re.sub(r'<details>.*?</details>', '', text, flags=re.S)
    body = re.sub(r'### [👤🤖] .*?\n', '', body)
    stop = set('的 了 是 我 你 他 她 它 这 那 就 都 也 在 有 和 与 或 不 没 很 一个 什么 怎么 可以 我们 你们 他们 还是 但是 因为 所以 如果 然后 现在 这样 那样 那个 这个 一下 一点 一些 自己 咱们 咱们 东西 时候 问题 觉得 知道 应该 需要 看看 说的 回事 干嘛 干啥 还有 没有 不是 就是 只是 但是 而且 或者 对于 关于 通过 进行 已经 现在 今天 明天 昨天 之前 之后 一次 一下 起来 出来 过去 过来 直接 基本 大概 其实 确实 可能 肯定 一定 非常 特别 真的 反正 算了 好吧 哈哈 嗯 啊 哦 呢 吧 吗 呀 啦 呗 行 好 可以 能 想 要 说 看 做 弄 搞 用 给 让 把 被 在 到 从 对 比 按 跟 和 与 或 及 等 之类 比如 例如 就是 也就是说 这样子 怎么样 多少 几个 一些 一个 一种 之类'.split())
    words = tokenize(body)
    freq = collections.Counter(w for w in words if w not in stop and len(w) >= 2)
    top = freq.most_common(30)

    return {
        'path': path, 'n_user': n_user, 'n_assist': n_assist,
        'days': sorted(set(days)), 'tools': tools.most_common(10),
        'start': start, 'end': end, 'top_words': top,
    }


def main():
    ap = argparse.ArgumentParser(description='盘点导出的对话 Markdown，输出统计摘要与概览文件')
    ap.add_argument('--input', required=True, help='对话 md 文件或目录')
    ap.add_argument('--top-words', type=int, default=30, help='Top 词数（默认 30）')
    args = ap.parse_args()

    files = collect_files(args.input)
    if not files:
        print('未找到对话文件'); sys.exit(1)

    all_results = []
    for f in files:
        r = survey(f)
        all_results.append(r)
        print(f"== {os.path.basename(f)} ==")
        print(f"  用户消息: {r['n_user']} | 助手消息: {r['n_assist']} | 覆盖天数: {len(r['days'])}")
        print(f"  时间范围: {r['start']} ~ {r['end']}")
        if r['tools']:
            print(f"  高频工具: {', '.join(f'{n}×{c}' for n, c in r['tools'][:5])}")
        print(f"  Top 词: {', '.join(w for w, _ in r['top_words'][:15])}")

    # 生成概览文件（放在输入文件所在目录）
    base = os.path.dirname(args.input) if os.path.isfile(args.input) else args.input
    out = os.path.join(base, '盘点概览.md')
    with open(out, 'w', encoding='utf-8') as f:
        f.write("# 对话盘点概览\n\n")
        for r in all_results:
            f.write(f"## {os.path.basename(r['path'])}\n\n")
            f.write(f"- 用户消息：{r['n_user']} 条\n- 助手消息：{r['n_assist']} 条\n")
            f.write(f"- 覆盖日期：{', '.join(r['days']) or '未知'}\n")
            f.write(f"- 时间范围：{r['start']} ~ {r['end']}\n")
            if r['tools']:
                f.write(f"- 高频工具：{', '.join(f'{n}（{c}次）' for n, c in r['tools'])}\n")
            f.write(f"\n### Top 关键词\n\n")
            f.write(' | '.join(f'{w}（{c}）' for w, c in r['top_words'][:args.top_words] or []))
            f.write('\n\n---\n\n')
    print('概览文件:', out)


if __name__ == '__main__':
    main()

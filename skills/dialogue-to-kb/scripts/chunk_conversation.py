# -*- coding: utf-8 -*-
"""对话切块脚本：把导出的对话 Markdown 切成时间连贯的"回合块"（一条用户消息 + 其后的助手回复），
作为知识库原文层的入库单元。切块质量是 RAG 检索质量的第一决定因素，回合块同时保留：
说话人、时间戳、正文细节 —— 三要素齐全才能保证"谁说的、什么时候、细节是什么"。

用法：
    python chunk_conversation.py --input <对话md文件> [--out-dir <输出目录>]

输出：
    <out-dir>/blocks.json          —— 全部块的结构化索引（block_id/时间/说话人/正文）
    <out-dir>/blocks/<block_id>.md —— 每块一个独立文件（含元数据头 + 逐字正文）

块命名：<会话日期>_<序号三位>（如 2026-11-05_001），同一天内递增。
"""
import os
import re
import sys
import json
import bisect
import argparse

USER_RE = re.compile(r'^### 👤 你 · (\d{2}-\d{2} \d{2}:\d{2})', re.M)
ASSIST_RE = re.compile(r'^### 🤖 我 · (\d{2}-\d{2} \d{2}:\d{2})', re.M)


def parse_messages(text):
    """解析消息标题行，返回 [(kind, time, start_line)]，kind: user/assist

    2026-11-07 性能修复：行号改为增量累计。原来每条消息都 text.count('\\n', 0,
    m.start()) 从全文开头数一遍，30MB / 上万条消息的超大会话会退化成 O(n^2)。
    输出与优化前完全一致。
    """
    msgs, line_no, last = [], 0, 0
    for m in re.finditer(r'^### ([👤🤖]) .*?(\d{2}-\d{2} \d{2}:\d{2})', text, re.M):
        line_no += text.count('\n', last, m.start())
        last = m.start()
        kind = 'user' if m.group(1) == '👤' else 'assist'
        msgs.append({'kind': kind, 'time': m.group(2), 'line': line_no})
    return msgs


def chunk_messages(text, msgs):
    """按回合切块：user 消息 + 其后直到下一条 user 前的 assist 回复"""
    # 分章头（# YYYY-MM-DD）行号列表，用于给块标注正确日期
    day_headers, _ln, _last = [], 0, 0
    for m in re.finditer(r'^# (\d{4}-\d{2}-\d{2})', text, re.M):
        _ln += text.count('\n', _last, m.start())
        _last = m.start()
        day_headers.append((m.group(1), _ln))
    day_lines = [h[1] for h in day_headers]
    lines = text.split('\n')          # 全文只切一次
    chunks = []
    # 找到所有 user 消息的位置
    user_idx = [i for i, m in enumerate(msgs) if m['kind'] == 'user']
    for k, ui in enumerate(user_idx):
        start_line = msgs[ui]['line']
        end_line = msgs[user_idx[k + 1]]['line'] if k + 1 < len(user_idx) else None
        seg = lines[start_line:end_line]
        block_text = '\n'.join(seg).strip('\n')

        # 本块内的说话人与时间范围
        # msgs 按行号升序，直接切片等价于原全量过滤
        block_msgs = msgs[ui:user_idx[k + 1]] if k + 1 < len(user_idx) else msgs[ui:]
        times = [m['time'] for m in block_msgs if m['kind'] == 'user']
        start_time = times[0] if times else (block_msgs[0]['time'] if block_msgs else '')
        assist_count = sum(1 for m in block_msgs if m['kind'] == 'assist')

        # 取块开始之前最近的分章头作为日期
        date = day_headers[0][0] if day_headers else ''
        j = bisect.bisect_right(day_lines, start_line) - 1
        if j >= 0:
            date = day_headers[j][0]

        chunks.append({
            'block_id': None,  # 稍后填
            'date': date,
            'start_time': start_time,
            'end_time': block_msgs[-1]['time'] if block_msgs else start_time,
            'n_turns': len(block_msgs),
            'n_assist': assist_count,
            'text': block_text,
        })
    return chunks


def main():
    ap = argparse.ArgumentParser(description='把导出的对话 Markdown 切成回合块（原文层入库单元）')
    ap.add_argument('--input', required=True, help='对话 md 文件（conversation-export 完整版）')
    ap.add_argument('--out-dir', default='blocks', help='输出目录（默认 ./blocks）')
    args = ap.parse_args()

    text = open(args.input, encoding='utf-8').read()
    msgs = parse_messages(text)
    if not msgs:
        print('未解析到消息标题，确认输入是 conversation-export 完整版格式')
        sys.exit(1)

    chunks = chunk_messages(text, msgs)
    # 块 ID 按各自日期编号（同一天内递增）
    os.makedirs(os.path.join(args.out_dir, 'blocks'), exist_ok=True)
    day_counts = {}
    for c in chunks:
        d = c['date']
        day_counts[d] = day_counts.get(d, 0) + 1
        c['block_id'] = f"{d.replace('-', '')}_{day_counts[d]:03d}"
        fname = c['block_id'] + '.md'
        header = (f"# 块 {c['block_id']}\n\n"
                  f"- 日期：{d}\n- 时间：{c['start_time']} ~ {c['end_time']}\n"
                  f"- 消息数：{c['n_turns']}（用户 1 + 助手 {c['n_assist']}）\n\n---\n\n")
        with open(os.path.join(args.out_dir, 'blocks', fname), 'w', encoding='utf-8') as f:
            f.write(header + c['text'] + '\n')

    with open(os.path.join(args.out_dir, 'blocks.json'), 'w', encoding='utf-8') as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)

    dates = sorted(set(c['date'] for c in chunks))
    print(f'切块完成：{len(chunks)} 个回合块（覆盖日期 {", ".join(dates)}）')
    print(f'输出：{os.path.join(args.out_dir, "blocks.json")} + blocks/ 目录')


if __name__ == '__main__':
    main()

# -*- coding: utf-8 -*-
"""通用会话导出脚本：把 Agent 会话存档（assignment.md + trajectory.jsonl）导出为可读 Markdown。

用途：对话留底 / 知识库素材收集。任意豆包/WorkBuddy/自建 Agent 会话都可用。

用法：
    python export_conversation.py --session-dir <会话目录> --out-dir <输出目录> [--name 显示名]
    python export_conversation.py --input-json <消息.json/.jsonl> --out-dir <输出目录> [--name 显示名]
    python export_conversation.py --session-dir <会话目录> --format json    # 额外导出结构化 JSON
    python export_conversation.py --session-dir <会话目录> --format all     # md + json

- --session-dir：既可传 `system` 目录（含 assignment.md + trajectory.jsonl），
  也可传 `.sessions\会话ID` 根目录（自动 glob 查找 agent system 子目录）。
- --input-json：通用消息文件（WorkBuddy conversation-exporter 导出、DeepSeek Harness 存档等）。
  接受 JSON 数组或 JSONL，每条消息字段：role(user/assistant)、content、ts_raw/timestamp/time/created_at（可选）、tool_calls（可选）。
- --out-dir：输出目录，默认当前目录。
- --name：会话显示名，默认取目录名/会话 ID。
- --format：md（默认）/ json / all。

产出：
    <out-dir>/会话导出_<name>/会话完整对话记录_<name>.md   （完整版，按天分节）
    <out-dir>/会话导出_<name>/会话_<YYYY-MM-DD>_<name>.md （按天分章版）
    <out-dir>/会话导出_<name>/会话消息_<name>.json        （--format json/all，结构化消息，供知识库直接吞）

对齐逻辑（已在 38451183327741698 实测验证）：
- trajectory.jsonl 行号 = 时间序，含 user/assistant/tool 全往返；assignment.md 记录用户消息逐字原文 + UTC 时间戳。
- assignment 中混有 <system-reminder> 注入块与空块，须过滤；assignment 可能比 trajectory 多若干真实用户消息（补录）。
- user 消息时间戳 = 双指针内容匹配 assignment；assistant 沿用上一条 user 时间。
- tool_calls[].function.arguments 可能是 dict，需 json.dumps 而非 .strip()。
"""
import json
import re
import os
import sys
import argparse
import datetime


def parse_assignment(path):
    """解析 assignment.md -> [(timestamp_utc, content), ...] 按出现顺序。
    过滤 system-reminder 注入块与空内容（它们不是用户消息）。"""
    text = open(path, encoding='utf-8').read()
    items = []
    for m in re.finditer(r'## \[([^\]]+)\][^\n]*\n([\s\S]*?)(?=\n## \[|\Z)', text):
        ts_raw = m.group(1).strip()
        content = m.group(2).strip()
        if content.startswith('<system-reminder>') or not content:
            continue
        items.append((ts_raw, content))
    return items


def parse_trajectory(path):
    """解析 trajectory.jsonl -> [{idx, role, content, tool_calls}, ...]。
    只保留 user / assistant 消息；tool 消息跳过（信息已在 assistant.tool_calls 中）。"""
    msgs = []
    lines = open(path, encoding='utf-8').readlines()
    for i, ln in enumerate(lines):
        try:
            o = json.loads(ln)
        except Exception:
            continue
        role = o.get('role')
        if role not in ('user', 'assistant'):
            continue
        c = o.get('content')
        content = c if isinstance(c, str) else ''
        tool_calls = o.get('tool_calls') or []
        msgs.append({'idx': i, 'role': role, 'content': content.strip(), 'tool_calls': tool_calls})
    return msgs


def load_generic_messages(path):
    """解析通用消息文件（JSON 数组或 JSONL）-> [{role, content, ts_raw, tool_calls}]。
    供 WorkBuddy conversation-exporter 导出、DeepSeek Harness 等自建会话使用。"""
    raw = open(path, encoding='utf-8').read().strip()
    if raw.startswith('['):
        items = json.loads(raw)
    else:
        items = [json.loads(ln) for ln in raw.splitlines() if ln.strip()]
    msgs = []
    for i, o in enumerate(items):
        role = str(o.get('role', '')).lower()
        if role not in ('user', 'assistant', 'assistant_message', 'human', 'model'):
            continue
        role = 'user' if role in ('user', 'human') else 'assistant'
        c = o.get('content')
        content = c if isinstance(c, str) else (json.dumps(c, ensure_ascii=False) if c else '')
        if not content.strip():
            continue
        ts_raw = (o.get('ts_raw') or o.get('timestamp') or o.get('time')
                  or o.get('created_at') or o.get('create_time') or '')
        tool_calls = o.get('tool_calls') or []
        msgs.append({'idx': i, 'role': role, 'content': content.strip(), 'ts_raw': ts_raw, 'tool_calls': tool_calls})
    if not msgs:
        sys.exit(f'未从 {path} 解析到消息：需 JSON 数组或 JSONL，字段含 role/content，可选 ts_raw/timestamp/time/created_at')
    return msgs


def ts_to_beijing(ts_raw):
    """时间戳 -> (北京时间 'MM-DD HH:MM', 日期 'YYYY-MM-DD')。
    支持 ISO8601（含 Z/UTC 偏移）与 unix 秒/毫秒（int/float/数字字符串）。"""
    try:
        s = str(ts_raw).strip()
        if s.isdigit() or (s.replace('.', '', 1).isdigit() and '.' in s):
            # unix 秒（10 位）/ 毫秒（13 位）
            num = float(s)
            if num > 1e12:
                num /= 1000.0
            dt = datetime.datetime.fromtimestamp(num, datetime.timezone.utc)
        else:
            if s.endswith('Z'):
                s = s[:-1] + '+00:00'
            dt = datetime.datetime.fromisoformat(s)
        dt = dt.astimezone(datetime.timezone(datetime.timedelta(hours=8)))
        return dt.strftime('%m-%d %H:%M'), dt.strftime('%Y-%m-%d')
    except Exception:
        return '', ''


def tool_summary(tc, max_len=120):
    """工具调用 -> 一行摘要"""
    name = tc.get('function', {}).get('name', '?')
    args_raw = tc.get('function', {}).get('arguments', '')
    if isinstance(args_raw, (dict, list)):
        args = json.dumps(args_raw, ensure_ascii=False)
    else:
        args = str(args_raw).strip().replace('\n', ' ')
    if len(args) > max_len:
        args = args[:max_len] + '…'
    return f"🛠 {name} {args}"


def resolve_session_dir(session_dir):
    """把用户传入的目录解析为包含 assignment.md + trajectory.jsonl 的 system 目录。
    支持直接传 system 目录，或传 .sessions\会话ID 根目录自动查找。"""
    cand = session_dir
    # 直接命中：目录里就有两个文件
    if os.path.isfile(os.path.join(cand, 'assignment.md')) and os.path.isfile(os.path.join(cand, 'trajectory.jsonl')):
        return cand
    # 兜底：在传入目录下递归找含两个文件的子目录（取第一个）
    for root, dirs, files in os.walk(session_dir):
        if 'assignment.md' in files and 'trajectory.jsonl' in files:
            return root
    raise FileNotFoundError(
        f"在 {session_dir} 下找不到同时含 assignment.md 与 trajectory.jsonl 的目录。\n"
        "请传包含这两个文件的 system 目录，或传 .sessions\\会话ID 根目录，或改用 --input-json。"
    )


def assemble_messages(msgs, extra):
    """按天分组组装消息 -> (day_blocks: {day: [line,...]}, msgs_meta: [{role,content,ts_bj,day,tool_calls}]).
    补录消息（extra: [(ts_raw, content)]）会插到开头。"""
    day_blocks = {}
    cur_day = None
    meta = []
    for ts_raw, content in extra:
        ts_bj, day = ts_to_beijing(ts_raw)
        day_key = day or '未知日期'
        block = day_blocks.setdefault(day_key, [])
        block.append(f"### 👤 你 · {ts_bj}\n\n{content}\n")
        meta.append({'role': 'user', 'content': content, 'ts_bj': ts_bj, 'day': day_key, 'tool_calls': []})
    for m in msgs:
        ts_bj, day = ts_to_beijing(m.get('ts_raw') or '')
        if day:
            cur_day = day
        day_key = day or cur_day or '未知日期'
        block = day_blocks.setdefault(day_key, [])
        tool_calls = m.get('tool_calls') or []
        if m['role'] == 'user':
            line = f"### 👤 你 · {ts_bj}\n\n{m['content']}\n"
        else:
            line = f"### 🤖 我 · {ts_bj}\n\n{m['content']}\n"
            if tool_calls:
                line += "\n<details><summary>工具调用（{n} 次）</summary>\n\n{sums}\n</details>\n".format(
                    n=len(tool_calls), sums='\n'.join('> ' + tool_summary(tc) for tc in tool_calls))
        block.append(line)
        meta.append({'role': m['role'], 'content': m['content'], 'ts_bj': ts_bj, 'day': day_key,
                     'tool_calls': [{'name': tc.get('function', {}).get('name', '?'),
                                     'arguments': tc.get('function', {}).get('arguments', '')} for tc in tool_calls]})
    return day_blocks, meta


def compute_stats(meta):
    """导出统计摘要：消息数/天数/时间范围/高频工具（借鉴 conversation-exporter 的统计能力）"""
    n_user = sum(1 for m in meta if m['role'] == 'user')
    n_assist = sum(1 for m in meta if m['role'] == 'assistant')
    days = sorted({m['day'] for m in meta if m['day'] and m['day'] != '未知日期'})
    tool_names = [tc['name'] for m in meta for tc in m.get('tool_calls', [])]
    freq = {}
    for t in tool_names:
        freq[t] = freq.get(t, 0) + 1
    top_tools = sorted(freq.items(), key=lambda kv: -kv[1])[:5]
    # 时间范围（北京时间的首末）
    times = [m['ts_bj'] for m in meta if m.get('ts_bj')]
    start = min(times) if times else '?'
    end = max(times) if times else '?'
    return n_user, n_assist, days, (start, end), top_tools


def render_outputs(day_blocks, meta, extra, name, out_dir, fmt):
    """渲染 md 完整版 + 分章版 +（可选）json 结构化导出。"""
    safe_name = re.sub(r'[\\/:*?"<>|]', '_', name)
    os.makedirs(out_dir, exist_ok=True)

    n_user, n_assist, days, (t_start, t_end), top_tools = compute_stats(meta)
    stats_line = (f"统计：用户 {n_user} 条 / 助手 {n_assist} 条，"
                  f"{len(days)} 天（{'、'.join(days) or '?'}），时间 {t_start} ~ {t_end}"
                  + (f"，高频工具 {'、'.join(f'{t}({c})' for t, c in top_tools)}" if top_tools else ''))

    # 完整版
    full_path = os.path.join(out_dir, f'会话完整对话记录_{safe_name}.md')
    header = (
        f"# 会话完整对话记录 · {safe_name}\n\n"
        "> 来源：assignment.md（用户消息逐字原文 + 时间戳）与 trajectory.jsonl（完整往返）；"
        "或通用消息 JSON（--input-json）\n"
        f"> 覆盖：{n_user} 条用户消息 + 助手回复（含补录 {len(extra)} 条仅存档记录）\n"
        f"> {stats_line}\n"
        "> 说明：工具调用折叠为摘要行（点击展开）；正文逐字保留；时间戳为北京时间。\n\n---\n\n"
    )
    with open(full_path, 'w', encoding='utf-8') as f:
        f.write(header)
        for d in sorted(day_blocks.keys()):
            f.write(f"\n# {d}\n\n")
            f.write('\n'.join(day_blocks[d]))
            f.write('\n')

    # 分章版
    for d, lines in day_blocks.items():
        p = os.path.join(out_dir, f'会话_{d}_{safe_name}.md')
        with open(p, 'w', encoding='utf-8') as f:
            f.write(f"# 会话对话记录 · {safe_name} · {d}\n\n> 摘自《会话完整对话记录_{safe_name}.md》，本文件为该日分章。\n\n---\n\n")
            f.write('\n'.join(lines))
            f.write('\n')

    # 结构化 JSON（供知识库直接吞）
    if fmt in ('json', 'all'):
        jp = os.path.join(out_dir, f'会话消息_{safe_name}.json')
        with open(jp, 'w', encoding='utf-8') as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        return full_path, jp
    return full_path, None


def main():
    ap = argparse.ArgumentParser(description='导出 Agent 会话存档为可读 Markdown（完整版 + 按天分章版）')
    ap.add_argument('--session-dir', default='',
                    help='会话目录：含 assignment.md + trajectory.jsonl 的 system 目录，或 .sessions\\<会话ID> 根目录')
    ap.add_argument('--input-json', default='',
                    help='通用消息文件（JSON 数组或 JSONL，字段 role/content/ts_raw），WorkBuddy 导出或自建会话用')
    ap.add_argument('--out-dir', default='.', help='输出目录（默认当前目录）')
    ap.add_argument('--name', default='', help='会话显示名（默认取目录名）')
    ap.add_argument('--format', default='md', choices=['md', 'json', 'all'],
                    help='输出格式：md（默认）/ json（结构化消息）/ all（两者）')
    args = ap.parse_args()

    if not args.session_dir and not args.input_json:
        ap.error('必须提供 --session-dir 或 --input-json 之一')

    extra = []
    if args.input_json:
        msgs = load_generic_messages(args.input_json)
        name = args.name or os.path.splitext(os.path.basename(args.input_json))[0]
        print(f'通用消息输入: {len(msgs)} 条（{sum(1 for m in msgs if m["role"] == "user")} 用户 / '
              f'{sum(1 for m in msgs if m["role"] == "assistant")} 助手）')
    else:
        sys_dir = resolve_session_dir(args.session_dir)
        asgn_items = parse_assignment(os.path.join(sys_dir, 'assignment.md'))
        msgs = parse_trajectory(os.path.join(sys_dir, 'trajectory.jsonl'))
        traj_user = sum(1 for m in msgs if m['role'] == 'user')
        print(f'源: {sys_dir}')
        print(f'assignment 用户消息: {len(asgn_items)} | trajectory user: {traj_user}')

        # 找 assignment 中有、trajectory user 中没有的条目（补录，如首条"这回可以了吧"）
        traj_user_contents = {m['content'] for m in msgs if m['role'] == 'user'}
        extra = [(ts, c) for ts, c in asgn_items if c not in traj_user_contents]
        if extra:
            print(f'补录 {len(extra)} 条仅存档记录的消息:', [c[:20] for _, c in extra])

        # 时间戳对齐：双指针内容匹配
        asgn_i = 0
        last_ts = None
        pre_ts = extra[0][0] if extra else None  # 首条时间戳，供开头流浪 assistant 段使用
        for m in msgs:
            if m['role'] == 'user':
                while asgn_i < len(asgn_items) and asgn_items[asgn_i][1] != m['content']:
                    asgn_i += 1
                if asgn_i < len(asgn_items):
                    m['ts_raw'] = asgn_items[asgn_i][0]
                    asgn_i += 1
                else:
                    m['ts_raw'] = None
                last_ts = m['ts_raw']
            else:
                m['ts_raw'] = last_ts if last_ts is not None else pre_ts

        name = args.name or os.path.basename(os.path.normpath(sys_dir))

    total_ts = sum(1 for m in msgs if m.get('ts_raw'))
    print(f'消息总数: {len(msgs)} | 已配时间戳: {total_ts} | 未配: {len(msgs) - total_ts}')

    day_blocks, meta = assemble_messages(msgs, extra)
    n_user, n_assist, days, (t_start, t_end), top_tools = compute_stats(meta)
    print(f'统计: 用户 {n_user} / 助手 {n_assist} | {len(days)} 天（{"、".join(days) or "?"}）| {t_start} ~ {t_end}')
    if top_tools:
        print('高频工具:', ', '.join(f'{t}({c})' for t, c in top_tools))

    safe_name = re.sub(r'[\\/:*?"<>|]', '_', name)
    out_dir = os.path.join(args.out_dir, f'会话导出_{safe_name}')
    full_path, json_path = render_outputs(day_blocks, meta, extra, name, out_dir, args.format)

    print('完整版:', full_path)
    print('分章版:', [os.path.join(out_dir, f'会话_{d}_{safe_name}.md') for d in sorted(day_blocks.keys())])
    if json_path:
        print('结构化 JSON:', json_path)


if __name__ == '__main__':
    main()

# -*- coding: utf-8 -*-
"""历史存量对话归集器（conversation-export 技能 · 通用版）

把散落在各个 AI 客户端的导出文件「盘清楚 + 收进来」，全程只读源文件：

  1) 扫描 --inbox 下的导出文件，识别格式；
  2) 归一成标准对话 Markdown（与 export_conversation.py 的产出同构）；
  3) 用用户消息 SHA1 指纹与 --blocks-json 已有原文块比对，标注重复/新增；
  4) 产出 归集清单.md 与 collect_index.json（含幂等 session_key）。

用法：
  python collect_inbox.py --inbox <收件箱> [--out <归一目录>] [--blocks-json <blocks.json>]
  python collect_inbox.py --inbox <收件箱> --list-only        # 只盘点，不写归一文件
  python collect_inbox.py --selftest                          # 内置样本自测，不碰任何真实目录

约定：
- 不修改、不移动、不删除任何源文件；
- 幂等：同一路径 + 同一内容 -> 同一 session_key，重复跑不会生成第二份；
- 时间戳：源导出若写明「沿用上一行时间」，绝不推断补齐，见 SKILL.md「时间戳可信度」。
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import tempfile

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

SUPPORTED = {'.md', '.markdown', '.txt', '.json', '.jsonl'}

# 严格消息头：必须同时有角色图标与 MM-DD HH:MM 时刻。
# 豆包 DOM 导出的正文里常有 "### 1.1 车型概况" 这类小标题，
# 用宽松的 "### " 或只判 "### 👤" 会把正文标题当成消息。
MSG = re.compile(r'^### ([👤🤖]) [^\n]*?(\d{2}-\d{2} \d{2}:\d{2})[^\n]*$', re.M)
USER_HEAD = re.compile(r'^### 👤 [^\n]*$', re.M)
ROLE_LINE = re.compile(r'^\s*(?:用户|我|Q|Question|Human|👤|提问者)\s*[:：]\s*(.+)$', re.M)
AI_LINE = re.compile(r'^\s*(?:助手|AI|豆包|DeepSeek|ChatGPT|A|Answer|Assistant|🤖|回答)\s*[:：]\s*(.+)$', re.M)

FORMAT_NAME = {
    'dom_md': '豆包/网页版 DOM 逐条导出 Markdown（可直入管线）',
    'standard_md': '标准对话 Markdown（可直入管线）',
    'chat_json': '结构化消息 JSON（批量导出工具常见）',
    'qa_md': '通用问答文本（用户:/助手:）',
    'wb_jsonl': 'WorkBuddy / Agent 逐行 JSON 轨迹（需专用通道）',
    'doc': '资料文档 / 无法识别（不自动归一）',
    'binary': '二进制 / 无法解码',
}


def read_text(path):
    try:
        raw = open(path, 'rb').read()
    except OSError:
        return None, ''
    for enc in ('utf-8-sig', 'utf-8', 'gb18030'):
        try:
            s = raw.decode(enc)
        except UnicodeDecodeError:
            continue
        # 关键坑：CRLF / LF 混用会让消息标题正则与指纹全部失效，必须先统一
        return s.replace('\r\n', '\n').replace('\r', '\n'), enc
    return None, ''


def sha(s):
    return hashlib.sha1(re.sub(r'\s+', '', s).encode('utf-8', 'ignore')).hexdigest()[:16]


def classify(path, text):
    ext = os.path.splitext(path)[1].lower()
    if text is None:
        return 'binary'
    head = text[:200000]
    n_msg = len(MSG.findall(head))
    if n_msg >= 2:
        # DOM 逐条导出带「> 说明：时间戳仅在有 datetime 时给出」声明
        return 'dom_md' if 'datetime' in head[:1000] or '会话 ID' in head[:1000] else 'standard_md'
    if USER_HEAD.search(head) and len(USER_HEAD.findall(head)) >= 2:
        return 'standard_md'
    if ext in ('.json', '.jsonl') or head.lstrip().startswith(('[', '{')):
        try:
            data = json.loads(text)
            msgs = data if isinstance(data, list) else (data.get('messages') or data.get('conversations') or [])
            if isinstance(msgs, list) and msgs and isinstance(msgs[0], dict) and \
                    any(k in msgs[0] for k in ('role', 'content', 'text')):
                return 'chat_json'
        except (ValueError, TypeError):
            pass
    if ext == '.jsonl' or (head.lstrip().startswith('{') and '"role"' in head[:2000]):
        return 'wb_jsonl'
    if len(ROLE_LINE.findall(head)) >= 2 and len(AI_LINE.findall(head)) >= 2:
        return 'qa_md'
    return 'doc'


def user_messages(text):
    """标准/DOM Markdown 里每条用户消息的正文（去掉标题行）。"""
    out = []
    parts = re.split(r'^### [👤🤖] [^\n]*$', text, flags=re.M)
    # split 的第 i+1 段对应第 i 个标题；用 finditer 拿角色更稳
    heads = list(re.finditer(r'^### ([👤🤖])[^\n]*$', text, re.M))
    for i, m in enumerate(heads):
        if m.group(1) != '👤':
            continue
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        body = text[m.end():end].strip()
        if body:
            out.append(body)
    return out


def ts_parts(value, fallback):
    dt = None
    if isinstance(value, (int, float)):
        try:
            dt = datetime.datetime.fromtimestamp(value / 1000 if value > 1e11 else value)
        except (ValueError, OSError, OverflowError):
            dt = None
    elif isinstance(value, str):
        for fmt in ('%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d'):
            try:
                dt = datetime.datetime.strptime(value[:19], fmt)
                break
            except ValueError:
                continue
        if dt is None:
            m = re.search(r'(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})', value)
            if m:
                dt = datetime.datetime(*[int(x) for x in m.groups()])
    if dt is None:
        dt = fallback
    return dt.strftime('%Y-%m-%d'), dt.strftime('%m-%d %H:%M')


def render(name, source, fmt, turns):
    out = ['# 会话对话记录 · %s' % name, '',
           '> 来源：`%s` ｜ 归集器自动归一 ｜ 原始格式：%s' % (source, FORMAT_NAME.get(fmt, fmt)),
           '> 说明：逐字保留消息正文；原始时间戳缺失时按文件时间推断，**不可当硬事实引用**。',
           '', '---', '']
    last_day = None
    for date, mdhm, role, body in turns:
        if date != last_day:
            out += ['# %s' % date, '']
            last_day = date
        icon = '👤 你' if role == 'user' else '🤖 我'
        out += ['### %s · %s' % (icon, mdhm), '', body.strip(), '']
    return '\n'.join(out).rstrip() + '\n'


def normalize(path, text, fmt, mtime):
    """返回 (markdown or None, 用户消息列表, 说明)"""
    stem = os.path.splitext(os.path.basename(path))[0]
    fallback = datetime.datetime.fromtimestamp(mtime)
    if fmt in ('dom_md', 'standard_md'):
        return text, user_messages(text), '已是标准格式，原样保留'
    if fmt == 'chat_json':
        try:
            data = json.loads(text)
        except ValueError:
            return None, [], 'JSON 解析失败'
        msgs = data if isinstance(data, list) else (data.get('messages') or data.get('conversations') or [])
        turns, users = [], []
        for i, m in enumerate(msgs):
            if not isinstance(m, dict):
                continue
            role = str(m.get('role', '')).lower()
            if role in ('user', 'human', '我', '用户'):
                role = 'user'
            elif role in ('assistant', 'ai', 'bot', '豆包', '助手'):
                role = 'assist'
            else:
                continue
            body = m.get('content') or m.get('text') or m.get('message') or ''
            if isinstance(body, (list, dict)):
                body = json.dumps(body, ensure_ascii=False)
            if not str(body).strip():
                continue
            date, mdhm = ts_parts(m.get('timestamp') or m.get('time') or m.get('create_time'),
                                  fallback + datetime.timedelta(minutes=i))
            turns.append((date, mdhm, role, str(body)))
            if role == 'user':
                users.append(str(body))
        return (render(stem, os.path.basename(path), fmt, turns) if turns else None), users, \
            'JSON 消息 %d 条 -> 标准 Markdown' % len(turns)
    if fmt == 'qa_md':
        turns, users, cur, buf = [], [], None, []
        for ln in text.split('\n') + ['__END__']:
            mu, ma = ROLE_LINE.match(ln), AI_LINE.match(ln)
            new = 'user' if mu else ('assist' if ma else None)
            if new or ln == '__END__':
                if cur and buf:
                    body = '\n'.join(buf).strip()
                    if body:
                        date, mdhm = ts_parts(None, fallback + datetime.timedelta(minutes=len(turns)))
                        turns.append((date, mdhm, cur, body))
                        if cur == 'user':
                            users.append(body)
                buf = []
                if new:
                    cur = new
                    first = (mu or ma).group(1).strip()
                    if first:
                        buf.append(first)
                continue
            if cur:
                buf.append(ln)
        return (render(stem, os.path.basename(path), fmt, turns) if turns else None), users, \
            '问答行 %d 条 -> 标准 Markdown' % len(turns)
    # wb_jsonl / doc / binary 一律不自动归一：强行猜会污染原始材料
    return None, [], '需专用通道或人工确认，未自动归一'


def kb_hashes(blocks_json):
    """库内用户消息指纹集合（去重依据）。

    优先读同目录的 blocks.jsonl 逐行流式扫描：指纹集合本身只有几十 MB，
    不必为它把 200MB 的数组整份解析成对象（那是 OOM 的根源）。
    """
    if not blocks_json or not os.path.isfile(blocks_json):
        return set()
    hs = set()
    jsonl = os.path.splitext(blocks_json)[0] + '.jsonl'
    try:
        if os.path.isfile(jsonl):
            with open(jsonl, encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    b = json.loads(line)
                    for body in user_messages(str(b.get('text') or '')):
                        hs.add(sha(body))
        else:
            blocks = json.load(open(blocks_json, encoding='utf-8'))
            for b in blocks:
                for body in user_messages(str(b.get('text') or '')):
                    hs.add(sha(body))
    except (OSError, ValueError):
        return set()
    return hs


def iter_files(root):
    if not os.path.isdir(root):
        return
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if not d.startswith('.') and d not in ('归一', '__pycache__')]
        for f in sorted(fn):
            if os.path.splitext(f)[1].lower() in SUPPORTED:
                p = os.path.join(dp, f)
                if os.path.getsize(p) >= 100:
                    yield p


def run(inbox, out, blocks_json, list_only=False):
    inbox = os.path.abspath(inbox)
    out = os.path.abspath(out or os.path.join(os.path.dirname(inbox), '归一'))
    known = kb_hashes(blocks_json)
    rows = []
    for p in iter_files(inbox):
        rel = os.path.relpath(p, inbox).replace('\\', '/')
        text, enc = read_text(p)
        fmt = classify(p, text)
        mt = os.path.getmtime(p)
        md, users, note = normalize(p, text, fmt, mt) if text else (None, [], '无法解码')
        # 幂等键：相对路径 + 内容指纹；同名同内容重跑不会生成第二份
        key = 'ARC_%s_%s' % (sha(rel)[:8], sha(text or '')[:8])
        hits = sum(1 for u in users if sha(u) in known) if users else 0
        ratio = (100.0 * hits / len(users)) if users else 0
        if not md:
            status, detail = '待人工', note
        elif users and ratio >= 70:
            status, detail = '已入库·重复', '用户消息指纹重合 %.0f%%，不重复入库' % ratio
        else:
            # 用词刻意保守：这是「指纹粗筛」而非入库结论。
            # 原文块切分可能把用户消息截断，指纹对不上 ≠ 没入库。
            status, detail = '待复核·可归一', '用户消息 %d 条 / 指纹重合 %.0f%%（粗筛）' % (len(users), ratio)
        dest = ''
        if md and not list_only and status != '已入库·重复':
            os.makedirs(out, exist_ok=True)
            dest = os.path.join(out, key + '.md')
            # 幂等：内容没变就不重写，避免下游 mtime 触发无意义重建
            if not os.path.isfile(dest) or read_text(dest)[0] != md:
                open(dest, 'w', encoding='utf-8', newline='\n').write(md)
        rows.append({
            'rel': rel, 'format': fmt, 'encoding': enc, 'bytes': os.path.getsize(p),
            'n_users': len(users), 'overlap_pct': round(ratio, 1), 'status': status,
            'detail': detail, 'session_key': key, 'normalized': dest,
            'msg_headers': len(MSG.findall(text or '')),
        })
    return rows, out, known


def write_outputs(rows, out, known, inbox, list_only, report=None):
    # --list-only 语义：一个文件都不写，只往 stdout 打印摘要。
    if list_only and not report:
        return '', ''
    base = os.path.dirname(report) if report else (os.path.dirname(out) if out else os.getcwd())
    idx = os.path.join(base, 'collect_index.json')
    rep = report or os.path.join(base, '归集清单.md')
    from collections import Counter
    c = Counter(r['status'] for r in rows)
    payload = {
        'generated_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'inbox': inbox, 'out': out, 'list_only': list_only,
        'n_files': len(rows), 'status': dict(c),
        'kb_user_fingerprints': len(known), 'rows': rows,
    }
    open(idx, 'w', encoding='utf-8').write(json.dumps(payload, ensure_ascii=False, indent=2))
    lines = ['# 历史存量对话归集清单', '',
             '> 生成：%s ｜ 收件箱：`%s` ｜ 只读盘点' % (
                 payload['generated_at'], inbox), '',
             '| 状态 | 数量 | 含义 |', '|---|---|---|']
    for k, label in (('待复核·可归一', '指纹未高重合，需与主库清单核对后决定是否切块'),
                     ('已入库·重复', '指纹与库内已有原文块重合 ≥70%，跳过'),
                     ('待人工', 'JSONL 轨迹 / 资料文档 / 无法解码，不自动猜')):
        lines.append('| %s | %d | %s |' % (k, c.get(k, 0), label))
    lines += ['', '库内用户消息指纹 **%d** 条；`session_key` 由「相对路径 + 内容」生成，'
              '同一文件重跑不产生第二份归一结果。' % len(known), '',
              '> **口径警告**：重合率是「该文件的用户消息指纹落在库内指纹集合里的比例」。'
              '原文块切分时可能把消息正文截断，指纹对不上 **不等于没入库**；'
              '「待复核·可归一」只是粗筛提示，是否入库必须与主库清单 / `blocks.json` 核对，'
              '**不能当作「还有 N 个会话未入库」的结论**。', '',
              '## 逐文件', '',
              '| 文件 | 格式 | 消息头 | 用户消息 | 重合 | 状态 |', '|---|---|---:|---:|---:|---|']
    for r in rows:
        lines.append('| `%s` | %s | %d | %d | %.0f%% | %s |' % (
            r['rel'], r['format'], r['msg_headers'], r['n_users'], r['overlap_pct'], r['status']))
    lines += ['', '## 时间戳可信度', '',
              'DOM 导出常写明「时间戳仅在有 datetime 时给出，缺失行沿用上一行时间」。'
              '**不得推断补齐时间**：`00:00` 是占位，与上一条相同的非 `00:00` 是沿用值，'
              '两者都不能当硬事实引用。分级应由下游 `trace_timestamps.py` 完成。', '']
    open(rep, 'w', encoding='utf-8').write('\n'.join(lines))
    return idx, rep


def selftest():
    with tempfile.TemporaryDirectory() as t:
        inbox = os.path.join(t, 'inbox')
        os.makedirs(inbox)
        dom = ('# 测试\n\n> 会话 ID：123\n> 说明：时间戳仅在有 datetime 时给出，缺失行沿用上一行时间。\n\n'
               '# 2026-04-08\n\n### 👤 你 · 04-08 00:00\n\n碱式碳酸锌复合膜怎么形成\n\n'
               '### 🤖 我 · 04-08 00:00\n\n氧化锌与水汽、二氧化碳反应\n\n'
               '### 1.1 正文小标题\n\n不该被当成消息\n\n'
               '### 👤 你 · 04-08 09:12\n\n那钝化呢\n\n'
               '### 🤖 我 · 04-08 09:12\n\n电极表面形成氧化膜\n')
        # CRLF 混用 + 重复文件，验证统一换行与幂等
        open(os.path.join(inbox, 'a.md'), 'w', encoding='utf-8', newline='').write(
            dom.replace('\n', '\r\n'))
        open(os.path.join(inbox, 'b.md'), 'w', encoding='utf-8').write(dom)
        open(os.path.join(inbox, 'c.json'), 'w', encoding='utf-8').write(json.dumps([
            {'role': 'user', 'content': '开路电位实测值', 'timestamp': '2026-04-09 10:00:00'},
            {'role': 'assistant', 'content': '约 0.81 V', 'timestamp': '2026-04-09 10:01:00'},
        ], ensure_ascii=False))
        open(os.path.join(inbox, 'd.md'), 'w', encoding='utf-8').write(
            '用户：这是问答体，用来验证通用问答文本的归一能力\n'
            '助手：好的，正文逐字保留，不做摘要\n'
            '用户：第二条用户消息，顺便把文件长度撑过最小阈值\n'
            '助手：收到，这一条同样逐字保留\n')
        out = os.path.join(t, '归一')
        rows, out2, known = run(inbox, out, None)
        assert classify('x.md', dom) == 'dom_md', 'DOM 格式识别失败'
        assert len(MSG.findall(dom)) == 4, '严格正则把正文小标题当成了消息'
        assert user_messages(dom) == ['碱式碳酸锌复合膜怎么形成', '那钝化呢'], '用户消息抽取错误'
        assert all(r['status'] == '待复核·可归一' for r in rows if r['rel'] in ('a.md', 'b.md', 'c.json', 'd.md')), \
            '存在应归一却被判待人工/重复的文件'
        # 幂等：再跑一次，session_key 不变、归一文件数与 mtime 不变
        key_a1 = [r['session_key'] for r in rows if r['rel'] == 'a.md'][0]
        before = {f: os.path.getmtime(os.path.join(out, f)) for f in os.listdir(out)}
        rows_again, _, _ = run(inbox, out, None)
        key_a2 = [r['session_key'] for r in rows_again if r['rel'] == 'a.md'][0]
        after = {f: os.path.getmtime(os.path.join(out, f)) for f in os.listdir(out)}
        assert key_a1 == key_a2, '幂等失败：同一文件重跑 session_key 变了'
        assert before == after, '幂等失败：重复跑重写了归一文件'
        # 去重：把 a.md 正文塞进假 blocks.json
        bj = os.path.join(t, 'blocks.json')
        json.dump([{'text': dom}], open(bj, 'w', encoding='utf-8'), ensure_ascii=False)
        rows2, _, known2 = run(inbox, out, bj, list_only=True)
        assert len(known2) == 2, '库内指纹抽取错误'
        assert all(r['status'] == '已入库·重复' for r in rows2 if r['rel'] in ('a.md', 'b.md')), \
            '指纹去重失效'
        print('selftest OK | 文件 %d | 库内指纹 %d | 归一 %d 份 | 严格正则 4 条消息头' % (
            len(rows), len(known2), len(before)))
        print('  状态:', {s: sum(1 for r in rows if r['status'] == s) for s in
                      set(r['status'] for r in rows)})


def main():
    ap = argparse.ArgumentParser(description='历史存量对话归集器（只读源、可重复跑）')
    ap.add_argument('--inbox', help='收件箱目录（含各种导出文件）')
    ap.add_argument('--out', help='归一输出目录，默认 <inbox 同级>/归一')
    ap.add_argument('--blocks-json', help='已有 blocks.json，用于指纹去重')
    ap.add_argument('--list-only', action='store_true', help='只盘点，不写任何文件')
    ap.add_argument('--report', help='显式指定清单输出路径（默认与归一目录同级）')
    ap.add_argument('--selftest', action='store_true', help='内置样本自测')
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not a.inbox:
        ap.error('需要 --inbox，或用 --selftest')
    rows, out, known = run(a.inbox, a.out, a.blocks_json, a.list_only)
    idx, rep = write_outputs(rows, out, known, os.path.abspath(a.inbox),
                             a.list_only, a.report)
    from collections import Counter
    c = Counter(r['status'] for r in rows)
    print('文件 %d ｜ 待复核 %d ｜ 已入库·重复 %d ｜ 待人工 %d ｜ 库内指纹 %d' % (
        len(rows), c.get('待复核·可归一', 0), c.get('已入库·重复', 0),
        c.get('待人工', 0), len(known)))
    print('（待复核是粗筛提示，不等于未入库；须与主库清单核对）')
    if rep:
        print('清单 ->', rep)
    if idx:
        print('索引 ->', idx, '｜归一目录 ->', out)


if __name__ == '__main__':
    main()

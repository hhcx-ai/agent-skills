# -*- coding: utf-8 -*-
"""知识卡片入库脚本：把校验过的卡片写入知识库（三轨：卡片 + 原文块 + 索引锚点）。

后端：
1. 本地 JSON 库（默认，零依赖）：<out-dir>/knowledge_cards/，每卡一个 md + 一个 index.json
2. 本地 SQLite 副本（--db，纯标准库 sqlite3）：FTS5 全文检索，作 AnythingLLM 之外的本地备选
3. AnythingLLM（--anythingllm-url + ANYTHINGLLM_API_KEY）：POST /api/v1/document/raw-text

用法：
    python ingest_cards.py --input cards.json [--out-dir 输出目录]
    python ingest_cards.py --input cards.json --blocks-json blocks.json   # 三轨：同时入原文块
    python ingest_cards.py --input cards.json --db knowledge.db           # 追加 SQLite FTS5 副本
    python ingest_cards.py --input cards.json --anythingllm-url http://localhost:3001

增量语义（--mode）：
    update（默认）：按 card_id 更新；同 title 卡片视为同一知识点，覆盖更新原条目（不新增）
    append：只追加库中不存在的 card_id，已有的跳过
    new：全部按新卡写入（同 title 也新建独立卡，用于内容冲突的平行整理）

其他产物：
    export.jsonl —— 一行一卡的互操作导出（可喂给 MyChatArchive/kg-memory-mcp 等外部工具）
    blocks_chapter_index.md —— blocks>100 时按日期生成章节导航索引（摘要文本由 Agent 补充）
"""
import os
import json
import sys
import sqlite3
import argparse
import datetime
import hashlib
import urllib.request
import urllib.error

# 原文块写入清单：记录每个 blocks/<id>.md 落盘时的内容哈希 + 大小 + mtime。
# 只在显式传 --incremental-blocks 时启用，默认行为（每块无条件重写）保持不变。
BLOCK_MANIFEST = 'blocks_manifest.json'


def card_to_text(card):
    """卡片 -> 入库用纯文本（含结构化前缀，利于 RAG 检索）"""
    lines = [f"# {card.get('title', '')}",
             f"主题：{card.get('topic', '')}"]
    if card.get('memory_type'):
        lines.append(f"记忆类型：{card['memory_type']}")
    lines.append(f"摘要：{card.get('summary', '')}")
    kp = card.get('key_points', [])
    if kp:
        lines.append("要点：")
        lines += [f"- {k}" for k in kp]
    if card.get('entities'):
        lines.append(f"实体：{', '.join(card['entities'])}")
    if card.get('relations'):
        lines.append(f"关联：{', '.join(card['relations'])}")
    if card.get('tags'):
        lines.append(f"标签：{', '.join(card['tags'])}")
    src = card.get('source', {})
    lines.append(f"来源：会话 {src.get('session_id', '?')} / {src.get('date', '?')} / {src.get('file', '?')}"
                 + (f" / 会话ID {src.get('conversation_id')}" if src.get('conversation_id') else '')
                 + (f" / 块 {src.get('block_id', '?')}" if src.get('block_id') else ''))
    return '\n'.join(lines)


def load_index(out_dir):
    """读现有索引（追加合并，保留历史卡片）"""
    idx_path = os.path.join(out_dir, 'index.json')
    if os.path.isfile(idx_path):
        try:
            return json.load(open(idx_path, encoding='utf-8-sig'))
        except Exception:
            return []
    return []


def write_index(out_dir, index):
    with open(os.path.join(out_dir, 'index.json'), 'w', encoding='utf-8') as f:
        json.dump(index, f, ensure_ascii=False, indent=2)


def ingest_local(cards, out_dir, mode):
    """本地 JSON 库：每卡一个 .md 文件 + 总 index.json（追加合并，不覆盖已有索引）"""
    os.makedirs(out_dir, exist_ok=True)
    index = load_index(out_dir)
    by_id = {entry.get('card_id'): entry for entry in index}
    by_title = {}
    for entry in index:
        t = (entry.get('card') or {}).get('title')
        if t:
            by_title.setdefault(t, entry)

    added, updated, skipped = 0, 0, 0
    for card in cards:
        cid = card.get('card_id', f'KB-{datetime.date.today().isoformat()}-{len(index):03d}')
        target = by_id.get(cid)
        if target is None and mode != 'new':
            # 同 title 去重：视为同一知识点，更新旧条目（保留旧 card_id）
            t = card.get('title')
            if t and t in by_title:
                target = by_title[t]
                print(f'  [去重] {card.get("title", "")} 已存在为 {target["card_id"]}，更新该条（{mode} 模式）')
                cid = target['card_id']

        if target is not None and mode == 'append':
            skipped += 1
            continue

        fname = cid + '.md'
        with open(os.path.join(out_dir, fname), 'w', encoding='utf-8') as f:
            f.write(card_to_text(card) + '\n')

        if target is not None:
            # 同 ID 已存在：更新该条（内容以本次为准）
            target['card'] = card
            updated += 1
        else:
            entry = {'card_id': cid, 'file': fname, 'card': card}
            index.append(entry)
            by_id[cid] = entry
            if card.get('title'):
                by_title.setdefault(card['title'], entry)
            added += 1

    write_index(out_dir, index)
    return added, updated, skipped, len(index)


def block_content(b):
    """单个原文块 md 的完整落盘内容（与旧版逐字节一致，勿改格式）。"""
    bid = b.get('block_id')
    header = (f"# 块 {bid}\n\n- 日期：{b.get('date', '')}\n"
              f"- 时间：{b.get('start_time', '')} ~ {b.get('end_time', '')}\n"
              f"- 消息数：{b.get('n_turns', '')}（用户 1 + 助手 {b.get('n_assist', '')}）\n\n---\n\n")
    return header + b.get('text', '') + '\n'


def write_block_files(blocks, out_dir, incremental=False, force_full=False):
    """把块写成 blocks/<id>.md，返回 (写入数, 跳过数)。

    incremental=True 时用 blocks_manifest.json 跳过「输入内容没变且磁盘文件没被
    动过」的块：校验 sha256(将要写入的内容) + 目标文件 size/mtime_ns 三者一致才跳。
    因此下列情况都会自动回退为重写，不会留下陈旧文件：
      输入块内容变了 / md 被手工改动或删除 / 清单丢失或损坏 /
      曾用非增量模式全量重写过（mtime 全变，下一轮会自愈式重写一次）。
    force_full=True 强制全量重写并重建清单。
    """
    blk_dir = os.path.join(out_dir, 'blocks')
    os.makedirs(blk_dir, exist_ok=True)
    mpath = os.path.join(out_dir, BLOCK_MANIFEST)
    old = {}
    if incremental and not force_full and os.path.isfile(mpath):
        try:
            old = json.load(open(mpath, encoding='utf-8')).get('blocks', {})
        except Exception:
            old = {}
    new = {}
    written = skipped = 0
    for b in blocks:
        bid = b.get('block_id')
        if not bid:
            continue
        content = block_content(b)
        digest = hashlib.sha256(content.encode('utf-8')).hexdigest()
        target = os.path.join(blk_dir, bid + '.md')
        rec = old.get(bid)
        if incremental and not force_full and rec and os.path.isfile(target):
            st = os.stat(target)
            if (rec.get('sha256') == digest
                    and st.st_size == rec.get('size')
                    and st.st_mtime_ns == rec.get('mtime_ns')):
                new[bid] = rec
                skipped += 1
                continue
        with open(target, 'w', encoding='utf-8') as f:
            f.write(content)
        st = os.stat(target)
        new[bid] = {'sha256': digest, 'size': st.st_size,
                    'mtime_ns': st.st_mtime_ns}
        written += 1
    if incremental:
        tmp = mpath + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'version': 1, 'blocks': new}, f, ensure_ascii=False)
        os.replace(tmp, mpath)
    return written, skipped


def _iter_jsonl(path):
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def write_block_files_stream(blocks_iter, out_dir, incremental=False,
                             force_full=False):
    """流式版 write_block_files：遍历一次、清单只在末尾写一次。

    逐块判定与 write_block_files 完全一致（sha256 + 文件 size/mtime_ns 三者
    都一致才跳过），区别只是不要求把全部块驻留在内存里。
    """
    blk_dir = os.path.join(out_dir, 'blocks')
    os.makedirs(blk_dir, exist_ok=True)
    mpath = os.path.join(out_dir, BLOCK_MANIFEST)
    old = {}
    if incremental and not force_full and os.path.isfile(mpath):
        try:
            old = json.load(open(mpath, encoding='utf-8')).get('blocks', {})
        except Exception:
            old = {}
    new = {}
    written = skipped = added = 0
    for b in blocks_iter:
        bid = b.get('block_id')
        if not bid:
            continue
        if bid not in new and bid not in old:
            added += 1
        content = block_content(b)
        digest = hashlib.sha256(content.encode('utf-8')).hexdigest()
        target = os.path.join(blk_dir, bid + '.md')
        rec = old.get(bid)
        if incremental and not force_full and rec and os.path.isfile(target):
            st = os.stat(target)
            if (rec.get('sha256') == digest
                    and st.st_size == rec.get('size')
                    and st.st_mtime_ns == rec.get('mtime_ns')):
                new[bid] = rec
                skipped += 1
                continue
        with open(target, 'w', encoding='utf-8') as f:
            f.write(content)
        st = os.stat(target)
        new[bid] = {'sha256': digest, 'size': st.st_size,
                    'mtime_ns': st.st_mtime_ns}
        written += 1
    if incremental:
        tmp = mpath + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'version': 1, 'blocks': new}, f, ensure_ascii=False)
        os.replace(tmp, mpath)
    return written, skipped, added, new


def ingest_blocks_stream(blocks_iter_factory, out_dir, incremental=False,
                         force_full=False):
    """流式原文块入库：blocks/<id>.md + blocks.json 全部边读边写。

    blocks_iter_factory 需可重复调用（内部走两遍：一遍写 md 与统计，
    一遍写 知识库/blocks.json 与章节索引），正文始终一次只驻留一块。
    """
    os.makedirs(os.path.join(out_dir, "blocks"), exist_ok=True)
    written, skipped, added, manifest = write_block_files_stream(
        blocks_iter_factory(), out_dir, incremental, force_full)
    if incremental:
        print(f"原文块文件: 写入 {written} / 跳过未变 {skipped}（内容哈希清单）")

    meta = []
    blk_json = os.path.join(out_dir, "blocks.json")
    tmp = blk_json + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("[")
        first = True
        for b in blocks_iter_factory():
            if not b.get("block_id"):
                continue
            meta.append({"block_id": b.get("block_id"), "date": b.get("date", "?")})
            if not first:
                f.write(",")
            first = False
            f.write(chr(10) + "  " + json.dumps(b, ensure_ascii=False,
                                                 separators=(",", ":")))
        f.write(chr(10) + "]" + chr(10))
    os.replace(tmp, blk_json)
    return added, len(manifest), meta


def ingest_blocks(blocks, out_dir, incremental=False, force_full=False):
    """原文块入库：blocks.json + blocks/<block_id>.md（追加合并，不覆盖已有）"""
    blk_dir = os.path.join(out_dir, 'blocks')
    os.makedirs(blk_dir, exist_ok=True)
    blk_json = os.path.join(out_dir, 'blocks.json')
    existing = []
    if os.path.isfile(blk_json):
        try:
            existing = json.load(open(blk_json, encoding='utf-8-sig'))
        except Exception:
            existing = []
    known = {b.get('block_id') for b in existing}
    merged = {b.get('block_id'): b for b in existing}
    added = 0
    valid = []
    for b in blocks:
        bid = b.get('block_id')
        if not bid:
            continue
        if bid not in known:
            added += 1
        merged[bid] = b
        valid.append(b)
    n_w, n_s = write_block_files(valid, out_dir, incremental, force_full)
    if incremental:
        print(f'原文块文件: 写入 {n_w} / 跳过未变 {n_s}（内容哈希清单）')
    with open(blk_json, 'w', encoding='utf-8') as f:
        json.dump([merged[k] for k in sorted(merged)], f, ensure_ascii=False, indent=2)
    return added, len(merged)


def chapter_index(index, blocks, out_dir):
    """blocks>100 时生成按日期的章节导航索引（摘要文本由 Agent 补充）"""
    if not blocks or len(blocks) <= 100:
        return None
    by_day = {}
    for b in blocks:
        by_day.setdefault(b.get('date', '?'), []).append(b.get('block_id', ''))
    card_by_block = {}
    for entry in index:
        bid = (entry.get('card') or {}).get('source', {}).get('block_id')
        if bid:
            card_by_block.setdefault(bid, []).append(entry.get('card_id'))
    lines = ['# 章节索引（按日期）', '']
    for d in sorted(by_day):
        bids = by_day[d]
        lines.append(f'## {d}（{len(bids)} 块）')
        lines.append(f'- 范围：{bids[0]} ~ {bids[-1]}')
        hits = [c for b in bids for c in card_by_block.get(b, [])]
        if hits:
            lines.append(f'- 关联卡片：{", ".join(sorted(set(hits)))}')
        lines.append('')
    p = os.path.join(out_dir, 'blocks_chapter_index.md')
    with open(p, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    return p


def export_jsonl(index, out_dir):
    """互操作导出：一行一卡 JSONL（追加合并，按 card_id 去重）"""
    p = os.path.join(out_dir, 'export.jsonl')
    seen = {}
    if os.path.isfile(p):
        try:
            for ln in open(p, encoding='utf-8'):
                ln = ln.strip()
                if ln:
                    o = json.loads(ln)
                    seen[o.get('card_id')] = o
        except Exception:
            seen = {}
    for entry in index:
        seen[entry.get('card_id')] = entry.get('card')
    with open(p, 'w', encoding='utf-8') as f:
        for o in seen.values():
            f.write(json.dumps(o, ensure_ascii=False) + '\n')
    return p


def ingest_sqlite(index, db_path):
    """SQLite 副本：全量重建（读 JSON 索引合并后整体回写），FTS5 全文检索，纯标准库"""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute('CREATE TABLE IF NOT EXISTS cards('
                'card_id TEXT PRIMARY KEY, title TEXT, topic TEXT, memory_type TEXT, '
                'summary TEXT, key_points TEXT, entities TEXT, relations TEXT, tags TEXT, '
                'confidence TEXT, source TEXT, created_at TEXT, body TEXT)')
    cur.execute('DELETE FROM cards')
    for entry in index:
        c = entry.get('card') or {}
        cur.execute('INSERT INTO cards VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)', (
            c.get('card_id', entry.get('card_id', '')),
            c.get('title', ''), c.get('topic', ''),
            c.get('memory_type', ''), c.get('summary', ''),
            json.dumps(c.get('key_points', []), ensure_ascii=False),
            json.dumps(c.get('entities', []), ensure_ascii=False),
            json.dumps(c.get('relations', []), ensure_ascii=False),
            json.dumps(c.get('tags', []), ensure_ascii=False),
            c.get('confidence', ''),
            json.dumps(c.get('source', {}), ensure_ascii=False),
            c.get('created_at', ''),
            card_to_text(c),
        ))
    # FTS5 全文检索：优先 trigram 分词（中文按字符切、支持单字/短词；英文/数字需 ≥3 字符），
    # 旧 SQLite 不支持时降级默认 unicode61（中文连续串整词，需前缀查询或 LIKE 兜底）
    cur.execute('DROP TABLE IF EXISTS cards_fts')
    tokenizer = 'unicode61'
    try:
        cur.execute('CREATE VIRTUAL TABLE cards_fts USING fts5(card_id, body, tokenize="trigram")')
        tokenizer = 'trigram'
    except Exception:
        cur.execute('DROP TABLE IF EXISTS cards_fts')
        cur.execute('CREATE VIRTUAL TABLE cards_fts USING fts5(card_id, body)')
    cur.execute('INSERT INTO cards_fts(card_id, body) SELECT card_id, body FROM cards')
    conn.commit()
    conn.close()
    return tokenizer


def ingest_anythingllm(cards, base_url, api_key):
    """AnythingLLM raw-text 入库（需管理员 API key）"""
    if not api_key:
        print('未设置 ANYTHINGLLM_API_KEY 环境变量，跳过 AnythingLLM 入库')
        return 0
    url = base_url.rstrip('/') + '/api/v1/document/raw-text'
    ok = 0
    for card in cards:
        payload = {
            'text': card_to_text(card),
            'metadata': {k: card.get(k) for k in ('card_id', 'title', 'topic', 'memory_type', 'tags', 'confidence', 'source')},
        }
        req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'),
                                     headers={'Content-Type': 'application/json',
                                              'Authorization': f'Bearer {api_key}'},
                                     method='POST')
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read().decode('utf-8'))
                print(f'  AnythingLLM: {card.get("card_id")} -> {body.get("message", "ok")}')
                ok += 1
        except urllib.error.HTTPError as e:
            print(f'  AnythingLLM 失败 {card.get("card_id")}: HTTP {e.code} {e.read().decode("utf-8")[:200]}')
        except Exception as e:
            print(f'  AnythingLLM 失败 {card.get("card_id")}: {e}')
    return ok


def main():
    ap = argparse.ArgumentParser(description='知识卡片入库：本地 JSON 库 / SQLite / AnythingLLM')
    ap.add_argument('--input', required=True, help='卡片 JSON 文件（validate_cards.py 校验过的）')
    ap.add_argument('--blocks-json', default='', help='原文块 blocks.json（传了才入原文块，三轨入库）')
    ap.add_argument('--out-dir', default='knowledge_cards', help='本地库输出目录（默认 ./knowledge_cards）')
    ap.add_argument('--mode', default='update', choices=['update', 'append', 'new'],
                    help='增量语义：update（默认，同 title 去重更新）/ append（只加新卡）/ new（全新建卡）')
    ap.add_argument('--db', default='', help='SQLite 副本路径（如 knowledge.db），写入 FTS5 全文检索库')
    ap.add_argument('--anythingllm-url', default='', help='AnythingLLM 地址（如 http://localhost:3001），设置后同时入库 AnythingLLM')
    ap.add_argument('--blocks-jsonl', default='',
                    help='原文块 JSONL（一行一块）；给了就走流式入库，不整份载入 blocks.json')
    ap.add_argument('--incremental-blocks', action='store_true',
                    help='原文块 md 按内容哈希跳过未变块（默认关闭，保持逐块全量重写的旧行为）')
    ap.add_argument('--force-full-blocks', action='store_true',
                    help='与 --incremental-blocks 同用：强制全量重写并重建哈希清单')
    args = ap.parse_args()

    data = json.load(open(args.input, encoding='utf-8-sig'))
    cards = data if isinstance(data, list) else [data]
    print(f'待入库卡片: {len(cards)} 张（--mode {args.mode}）')

    n_add, n_upd, n_skip, total = ingest_local(cards, args.out_dir, args.mode)
    print(f'本地 JSON 库: 新增 {n_add} / 更新 {n_upd} / 跳过 {n_skip}，索引共 {total} 条 → {args.out_dir}')

    blocks = []
    if args.blocks_json:
        jsonl = args.blocks_jsonl
        if jsonl and os.path.isfile(jsonl):
            b_add, b_total, blocks = ingest_blocks_stream(
                lambda: _iter_jsonl(jsonl), args.out_dir,
                incremental=args.incremental_blocks,
                force_full=args.force_full_blocks)
            print(f'原文块: 新增 {b_add}，共 {b_total} 块 → {args.out_dir}\\blocks')
            print('原文块入库：流式（峰值内存与库大小无关）')
        else:
            blocks = json.load(open(args.blocks_json, encoding='utf-8-sig'))
            b_add, b_total = ingest_blocks(
                blocks, args.out_dir,
                incremental=args.incremental_blocks,
                force_full=args.force_full_blocks)
            print(f'原文块: 新增 {b_add}，共 {b_total} 块 → {args.out_dir}\\blocks')
    else:
        print('未传 --blocks-json，跳过原文块入库（仅卡片轨）')

    # 章节索引（blocks>100 时）
    index = load_index(args.out_dir)
    chap = chapter_index(index, blocks, args.out_dir)
    if chap:
        print(f'章节索引（>100 块，按日期导航）: {chap}')

    # 互操作导出
    jl = export_jsonl(index, args.out_dir)
    print(f'互操作导出 export.jsonl: {jl}（{len(index)} 条）')

    # SQLite 副本
    if args.db:
        tokenizer = ingest_sqlite(index, args.db)
        print(f'SQLite 副本: {args.db}（FTS5 {tokenizer} 分词可用）')

    if args.anythingllm_url:
        api_key = os.environ.get('ANYTHINGLLM_API_KEY', '')
        k = ingest_anythingllm(cards, args.anythingllm_url, api_key)
        print(f'AnythingLLM: {k}/{len(cards)} 入库成功')
    else:
        print('未指定 --anythingllm-url，仅写入本地库')


if __name__ == '__main__':
    main()

# -*- coding: utf-8 -*-
"""补齐 ingest_cards.py --db 的缺口：把原文块写进 SQLite FTS5。

实测发现：官方 ingest_cards.py 在 --db 模式下只建 cards / cards_fts，
原文块仅落盘为 blocks.json 与 blocks/*.md，从未写入 SQLite。
因此「全文检索」实际上只覆盖卡片层；未建卡的会话是检索黑洞。

本脚本幂等：DROP + 重建 blocks / blocks_fts，不触碰 cards / cards_fts，
不改任何 md 文件。可在每次 ingest 之后固定调用。

用法：
  python scripts/build_block_fts.py --blocks-json <知识库目录>/blocks.json \
      --db <知识库目录>/knowledge.db
"""
import argparse
import json
import os
import re
import sqlite3

NUM_RE = re.compile(r'(?<!\d)(\d{15,19})(?!\d)')


def sid_of(b):
    v = str(b.get('session_id') or '').strip()
    if v:
        return v
    for key in ('session', 'source_file'):
        m = NUM_RE.search(str(b.get(key) or ''))
        if m:
            return m.group(1)
    return ''


def load_blocks(path):
    d = json.load(open(path, encoding='utf-8'))
    if isinstance(d, dict):
        d = d.get('blocks') or []
    if not isinstance(d, list):
        raise SystemExit('blocks.json 结构无法识别：需要数组或 {"blocks": [...]}')
    return d


def main():
    ap = argparse.ArgumentParser(description='把原文块灌进 SQLite FTS5（幂等）')
    ap.add_argument('--blocks-json', required=True, help='ingest 产出的 blocks.json')
    ap.add_argument('--db', required=True, help='ingest --db 指向的 knowledge.db')
    a = ap.parse_args()
    if not os.path.isfile(a.blocks_json):
        raise SystemExit('找不到 %s，请先运行 ingest_cards.py' % a.blocks_json)
    if not os.path.isfile(a.db):
        raise SystemExit('找不到 %s，请先运行 ingest_cards.py --db' % a.db)

    blocks = load_blocks(a.blocks_json)
    con = sqlite3.connect(a.db)
    cur = con.cursor()
    cur.execute('DROP TABLE IF EXISTS blocks_fts')
    cur.execute('DROP TABLE IF EXISTS blocks')
    cur.execute('''CREATE TABLE blocks (
        block_id TEXT PRIMARY KEY,
        session TEXT,
        session_id TEXT,
        date TEXT,
        source_file TEXT,
        body TEXT
    )''')
    cur.execute('''CREATE VIRTUAL TABLE blocks_fts USING fts5(
        block_id UNINDEXED, session UNINDEXED, body, tokenize="trigram"
    )''')

    for b in blocks:
        bid = str(b.get('block_id') or '')
        if not bid:
            continue
        sess = str(b.get('session') or b.get('title') or '')
        body = b.get('text') or b.get('body') or ''
        row = (bid, sess, sid_of(b), str(b.get('date') or ''),
               str(b.get('source_file') or ''), body)
        cur.execute('INSERT INTO blocks VALUES (?,?,?,?,?,?)', row)
        cur.execute('INSERT INTO blocks_fts (block_id, session, body) VALUES (?,?,?)',
                    (bid, sess, body))
    con.commit()

    n = cur.execute('SELECT COUNT(*) FROM blocks').fetchone()[0]
    f = cur.execute('SELECT COUNT(*) FROM blocks_fts').fetchone()[0]
    chars = cur.execute('SELECT SUM(LENGTH(body)) FROM blocks').fetchone()[0]
    con.close()
    print('原文块 FTS：blocks %d / blocks_fts %d / 正文 %s 字符'
          % (n, f, format(chars or 0, ',')))
    if n != len(blocks) or f != len(blocks):
        raise SystemExit('块数不一致（源 %d / 表 %d / 索引 %d），构建失败'
                         % (len(blocks), n, f))


if __name__ == '__main__':
    main()

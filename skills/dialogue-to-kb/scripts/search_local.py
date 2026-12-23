# -*- coding: utf-8 -*-
"""本地 SQLite 全文检索：一次查「卡片层 + 原文块层」，零第三方依赖。

配套 build_block_fts.py 使用。FTS5 trigram 要求查询词 >= 3 字符；
2 字及以下的中文短词自动降级为 LIKE 子串扫描，否则会静默漏检。
多个词用空格分隔表示 AND。

用法：
  python scripts/search_local.py "碱式碳酸锌" --db <知识库目录>/knowledge.db
  python scripts/search_local.py "钝化" --db <知识库目录>/knowledge.db --scope blocks
  python scripts/search_local.py "氯离子 钝化" --db <知识库目录>/knowledge.db --limit 5 --json
"""
import argparse
import json
import os
import re
import sqlite3


def split_terms(q):
    return [t for t in re.split(r'\s+', q.strip()) if t]


def match_expr(terms):
    return ' AND '.join('"%s"' % t.replace('"', '""') for t in terms)


def snippet(text, terms, width=110):
    low = text.lower()
    pos = -1
    for t in terms:
        p = low.find(t.lower())
        if p >= 0 and (pos < 0 or p < pos):
            pos = p
    if pos < 0:
        s = text[:width * 2]
    else:
        a = max(0, pos - width // 2)
        s = text[a:a + width * 2]
    s = re.sub(r'\s+', ' ', s).strip()
    return ('…' if pos > width // 2 else '') + s + '…'


def table_exists(con, name):
    return con.execute(
        "SELECT 1 FROM sqlite_master WHERE type IN ('table','view') AND name=?",
        (name,)).fetchone() is not None


def rows_for(con, table, terms, limit):
    """返回 (行列表, 模式)。table: 'cards' | 'blocks'。"""
    plain = table
    idcol = 'card_id' if table == 'cards' else 'block_id'
    auxcol = 'title' if table == 'cards' else 'session'
    fts = 'cards_fts' if table == 'cards' else 'blocks_fts'

    if all(len(t) >= 3 for t in terms):
        try:
            if table == 'cards':
                # cards_fts 只有 card_id/body，标题要回 cards 表取
                raw = list(con.execute(
                    'SELECT card_id, body, bm25(cards_fts) AS score FROM cards_fts '
                    'WHERE cards_fts MATCH ? ORDER BY score LIMIT ?',
                    (match_expr(terms), limit)))
                titles = dict(con.execute('SELECT card_id, title FROM cards'))
                return [(cid, titles.get(cid, cid), body) for cid, body, _ in raw], 'fts'
            raw = list(con.execute(
                'SELECT block_id, session, body, bm25(blocks_fts) AS score FROM blocks_fts '
                'WHERE blocks_fts MATCH ? ORDER BY score LIMIT ?',
                (match_expr(terms), limit)))
            return [(bid, sess or '', body) for bid, sess, body, _ in raw], 'fts'
        except sqlite3.OperationalError:
            pass  # 特殊字符导致 MATCH 失败时回退 LIKE

    where = ' AND '.join(['body LIKE ?'] * len(terms))
    sql = ('SELECT %s, %s, body FROM %s WHERE %s LIMIT ?'
           % (idcol, auxcol, plain, where))
    args = ['%' + t + '%' for t in terms] + [limit]
    return list(con.execute(sql, args)), 'like'


def search(db, query, scope='all', limit=8):
    terms = split_terms(query)
    if not terms:
        raise ValueError('查询词不能为空')
    if not os.path.isfile(db):
        raise SystemExit('找不到 %s，请先运行 ingest_cards.py --db' % db)
    con = sqlite3.connect(db)
    out = {'query': query, 'scope': scope, 'modes': {}, 'cards': [], 'blocks': []}
    base = os.path.dirname(os.path.abspath(db))
    try:
        for key, table in (('cards', 'cards'), ('blocks', 'blocks')):
            if scope not in ('all', key):
                continue
            if not table_exists(con, table):
                out['modes'][key] = '表不存在'
                continue
            if not table_exists(con, table + '_fts') and key == 'blocks':
                out['modes'][key] = '缺 blocks_fts，请先运行 build_block_fts.py'
                continue
            rows, mode = rows_for(con, table, terms, limit)
            out['modes'][key] = mode
            for rid, aux, body in rows:
                out[key].append({
                    'card_id' if key == 'cards' else 'block_id': rid,
                    'title' if key == 'cards' else 'session': aux,
                    'snippet': snippet(body, terms),
                    'file': os.path.join(base, '%s.md' % rid) if key == 'cards'
                            else os.path.join(base, 'blocks', '%s.md' % rid),
                })
    finally:
        con.close()
    return out


def main():
    ap = argparse.ArgumentParser(description='本地知识库全文检索（卡片层 + 原文块层）')
    ap.add_argument('query', help='查询词，多个词用空格分隔表示 AND')
    ap.add_argument('--db', required=True, help='knowledge.db 路径')
    ap.add_argument('--scope', default='all', choices=['all', 'cards', 'blocks'])
    ap.add_argument('--limit', type=int, default=8)
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    a = ap.parse_args()
    res = search(a.db, a.query, a.scope, a.limit)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return
    print('\n查询：%s ｜ 范围：%s ｜ 模式：%s\n'
          % (res['query'], res['scope'],
             ' / '.join('%s=%s' % kv for kv in res['modes'].items())))
    for key, label in (('cards', '卡片层'), ('blocks', '原文块层')):
        if a.scope not in ('all', key):
            continue
        rows = res[key]
        print('── %s %d 条 ──────────────────────────' % (label, len(rows)))
        for i, r in enumerate(rows, 1):
            rid = r.get('card_id') or r.get('block_id')
            head = r.get('title') or (r.get('session') or '')[:46]
            print('  %2d. [%s] %s' % (i, rid, head))
            print('      %s' % r['snippet'])
            print('      → %s' % r['file'])
        if not rows:
            note = res['modes'].get(key, '')
            tail = '' if note in ('', 'fts', 'like') else '（%s）' % note
            print('  （无命中）' + tail)
    print()


if __name__ == '__main__':
    main()

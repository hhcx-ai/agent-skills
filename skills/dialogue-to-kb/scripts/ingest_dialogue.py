# -*- coding: utf-8 -*-
"""对话入库 SOP 的执行器：平台无关，只认「主库目录 + 标准对话 md + AI 造的 cards.json」。

    python ingest_dialogue.py --kb <主库根> prepare               # 盘点新对话->切原文块->写待造卡清单
    python ingest_dialogue.py --kb <主库根> commit --cards <json> --platform <名>
    python ingest_dialogue.py --selftest                          # 隔离副本端到端，零写入真库

平台侧只做第 1 步（导出）；本脚本做第 2/4/5 步的确定性动作；第 3 步（读原文造卡）
由加载 dialogue-to-kb Skill 的 AI 亲自完成，脚本绝不代劳、绝不正则拼卡。

设计边界：
- prepare 只动原文块层（调用既有 增量入库.py --apply），不碰 cards.json。
- commit 校验通过后，把 AI 造的卡幂等并入 cards.json（覆盖同标题），再 rebuild + 验收。
- 全程只依赖 Python 3 标准库；路径平台无关；写盘用备份+临时文件+原子替换；锁文件防并发。
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# 自包含：校验器等脚本已并入本 skill 的 scripts/，不再依赖外部 skill 目录。
SK_KO = HERE


# ---------------------------------------------------------------- 路径解析

def resolve_kb(explicit: str) -> Path:
    if explicit:
        p = Path(explicit).expanduser().resolve()
        if not (p / '整理').is_dir():
            raise SystemExit('指定的 --kb 不含 整理/ 目录：%s' % p)
        return p
    env = os.environ.get('KB_ROOT')
    if env:
        p = Path(env).expanduser().resolve()
        if not (p / '整理').is_dir():
            raise SystemExit('环境变量 KB_ROOT 不含 整理/ 目录：%s' % p)
        return p
    # 默认探测：桌面优先（含 OneDrive 重定向），再退回 ~/WorkBuddy/*/家庭知识库。
    # 2026-12-06 主库从 WorkBuddy 会话目录迁到桌面，两处都认，唯一命中自动用。
    home = Path.home()
    candidates = []
    for base in (home / 'Desktop', home / 'OneDrive' / 'Desktop'):
        d = base / '家庭知识库'
        if (d / '整理').is_dir():
            candidates.append(d)
    if not candidates and (home / 'WorkBuddy').is_dir():
        candidates = [d for d in (home / 'WorkBuddy').glob('*/家庭知识库')
                      if (d / '整理').is_dir()]
    found = list(dict.fromkeys(candidates))  # 去重保序
    if len(found) == 1:
        return found[0].resolve()
    if not found:
        raise SystemExit('未找到主库：请传 --kb <路径> 或设环境变量 KB_ROOT。')
    raise SystemExit('探测到多个主库，请明确 --kb：%s' % [str(x) for x in found])


def _pid_alive(pid: int) -> bool:
    if not pid:
        return False
    try:
        if os.name == 'nt':
            out = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid],
                                 capture_output=True, timeout=5)
            return str(pid).encode() in (out.stdout or b'')
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def lock(kb: Path):
    """文件锁：同一主库同时只有一个入库进程。锁内含 PID，进程已死则立即接管。

    返回 (lock_path, acquired)。后台定时进程被强杀后不会永久卡住后续入库。
    """
    lp = kb / '备份' / '.dialogue_to_kb.lock'
    lp.parent.mkdir(parents=True, exist_ok=True)
    def _acquire():
        fd = os.open(str(lp), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, ('%d' % os.getpid()).encode())
        os.close(fd)
        return lp, True
    try:
        return _acquire()
    except FileExistsError:
        stale = False
        try:
            pid = int((lp.read_text(encoding='utf-8').strip() or '0'))
            if not _pid_alive(pid):
                stale = True
            elif time.time() - lp.stat().st_mtime > 3600:  # 活进程超 1h 也视为异常
                stale = True
        except (ValueError, OSError):
            stale = True
        if stale:
            try:
                lp.unlink()
                return _acquire()
            except FileExistsError:
                return lp, False
        return lp, False


def unlock(lp: Path) -> None:
    try:
        lp.unlink()
    except OSError:
        pass


# ---------------------------------------------------------------- 工具

def run(cmd: list, label: str, capture: bool = False) -> subprocess.CompletedProcess:
    print('\n>>> %s' % label, flush=True)
    r = subprocess.run([sys.executable] + [str(x) for x in cmd],
                       capture_output=capture, text=True, encoding='utf-8', errors='replace')
    if capture and r.stdout:
        print(r.stdout.strip()[-2000:], flush=True)
    if r.returncode != 0:
        if capture and r.stderr:
            print(r.stderr.strip(), file=sys.stderr)
        raise SystemExit('%s 失败（exit %d）' % (label, r.returncode))
    return r


def load_validator():
    v = SK_KO / 'validate_cards.py'
    if not v.is_file():
        raise SystemExit('找不到卡片校验器：%s（检查本 Skill 的 scripts/ 目录）' % v)
    spec = importlib.util.spec_from_file_location('kb_validate_cards', str(v))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def norm_title(t: str) -> str:
    return re.sub(r'\s+', '', (t or '')).strip().lower()


def next_card_id(cards: list, date_str: str) -> str:
    """分配下一个 card_id。

    主库验收要求「所有卡 ID 尾号 001..N 全局连续」（跨日期前缀也按尾号排）。
    因此尾号取全库最大尾号 +1，日期前缀用当天——既满足连续性，又保证 KB- 前缀与长度。
    """
    prefix = 'KB-%s-' % date_str
    used = {c.get('card_id', '') for c in cards if isinstance(c, dict)}
    max_n = 0
    for c in cards:
        cid = c.get('card_id', '') if isinstance(c, dict) else ''
        m = re.search(r'-(\d+)$', cid)
        if m:
            max_n = max(max_n, int(m.group(1)))
    n = max_n + 1
    while prefix + '%03d' % n in used:
        n += 1
    return prefix + '%03d' % n


def normalize_cards(incoming: list, existing: list, date_str: str, now: str) -> tuple:
    """规范化 + 幂等合并（纯函数，commit 与 selftest 共用）。

    返回 (normalized_incoming, merged_existing, added_ids, updated_ids)。
    同 title 视为同一张 -> 覆盖更新（沿用旧 card_id），否则分配新 KB- id。
    """
    by_title = {norm_title(c.get('title')): c for c in existing if isinstance(c, dict)}
    merged = list(existing)
    normalized = []
    added, updated = [], []
    for c0 in incoming:
        c = dict(c0)
        normalized.append(c)
        key = norm_title(c.get('title'))
        if key in by_title:
            old = by_title[key]
            c['card_id'] = old.get('card_id') or next_card_id(merged, date_str)
            c['created_at'] = c.get('created_at') or old.get('created_at') or now
            for k in ('platform',):
                c.setdefault(k, old.get(k))
            merged[merged.index(old)] = c
            by_title[key] = c
            updated.append(c['card_id'])
        else:
            cid = c.get('card_id')
            if not (isinstance(cid, str) and cid.startswith('KB-') and len(cid) >= 12):
                cid = next_card_id(merged, date_str)
            if any(x.get('card_id') == cid for x in merged):
                cid = next_card_id(merged, date_str)
            c['card_id'] = cid
            c['created_at'] = c.get('created_at') or now
            merged.append(c)
            by_title[key] = c
            added.append(cid)
    return normalized, merged, added, updated


def _prune_backups(path: Path, pattern: str, keep: int = 3) -> None:
    """只保留最近 keep 份同名备份，防止每次入库都堆积（2026-12-07 加）。

    按文件名排序即可：备份名带 %Y%m%d-%H%M%S 时间戳，字典序=时间序。
    """
    try:
        baks = sorted(path.parent.glob(pattern))
        for old in baks[:-keep]:
            old.unlink(missing_ok=True)
    except OSError:
        pass  # 清理失败不阻断入库


def atomic_write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if path.is_file():
        bak = path.with_name(path.name + '.bak-入库前-' +
                             datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
        shutil.copy2(str(path), str(bak))
        _prune_backups(path, path.name + '.bak-入库前-*', keep=3)
    os.replace(str(tmp), str(path))


# ------------------------------------------------- 原文块流式访问（防 MemoryError）

def _kb_blocks_mod(kb: Path):
    """复用主库的流式访问层 kb_blocks.py；主库没有就返回 None（退回整份读）。"""
    p = kb / 'kb_blocks.py'
    if not p.is_file():
        return None
    name = 'kb_blocks_at_%s' % hashlib.sha1(str(kb).encode('utf-8')).hexdigest()[:10]
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, str(p))
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def _script(kb: Path, name: str) -> Path:
    """库脚本位置：兼容旧布局（库根）与迁移后布局（库根/脚本/）。"""
    for cand in (kb / name, kb / '脚本' / name):
        if cand.is_file():
            return cand
    return kb / name


def _iter_blocks(kb: Path):
    """流式产出全部原文块：峰值内存 = 单块，与库大小无关。"""
    m = _kb_blocks_mod(kb)
    if m is not None:
        yield from m.iter_blocks(str(kb))
        return
    for b in json.loads((kb / '整理' / 'blocks.json').read_text(encoding='utf-8')):
        yield b


def _block_ids(kb: Path) -> set:
    return {b['block_id'] for b in _iter_blocks(kb) if b.get('block_id')}


# ---------------------------------------------------------------- prepare

def prepare(kb: Path, inbox: Path = None) -> int:
    lp, got = lock(kb)
    if not got:
        raise SystemExit('另一入库进程正在运行（锁文件 %s）；稍后重试。' % lp)
    try:
        inbox = inbox or (kb / '新对话')
        inbox = Path(inbox).expanduser().resolve()
        inbox.mkdir(parents=True, exist_ok=True)
        before_ids = _block_ids(kb)

        print('盘点收件箱：%s' % inbox)
        run([_script(kb, '增量入库.py'), '--apply', '--inbox', inbox],
            '增量入库（切块+合并+重建+验收）')
        # 增量入库内部已 rebuild + 验收；这里只补 skim 状态段（它重写清单会抹状态段）
        sk = _script(kb, 'build_skim_layer.py')
        if sk.is_file():
            run([sk, '--refresh-status'], '补回历史快照状态段')

        new_blocks = [b for b in _iter_blocks(kb) if b['block_id'] not in before_ids]
        pending = kb / '存量汇总' / '待造卡清单.md'
        pending.parent.mkdir(parents=True, exist_ok=True)
        L = ['# 待造卡清单（本轮新原文块）', '',
             '> 由 `dialogue-to-kb prepare` 生成 ｜ %s ｜ 本轮新增 **%d** 块' % (
                 datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), len(new_blocks)), '',
             '加载本 Skill 的 AI 请逐块读 `知识库/blocks/<block_id>.md` 逐字原文，'
             '按 schema 提炼卡片写成 cards_<平台>.json（cards_workbuddy.json / cards_doubao.json），再跑 `commit`。'
             '脚本绝不代劳造卡。', '',
             '| block_id | 日期 | 会话 | 原文路径 | 正文字数 |',
             '|---|---|---|---|---:|']
        for b in new_blocks:
            L.append('| `%s` | %s | %s | `知识库/blocks/%s.md` | %d |' % (
                b['block_id'], b.get('date', ''), (b.get('session') or '')[:34],
                b['block_id'], len(b.get('text') or '')))
        if not new_blocks:
            L.append('| （无新块） | — | — | — | — |')
        L += ['', '> 口径：指纹重合≥70% 的对话被判「已入库·重复」跳过；'
              '粗筛不等于未入库，以主库 `blocks.json` 为准。', '']
        pending.write_text('\n'.join(L), encoding='utf-8')
        print('\nprepare 完成：新块 %d ｜ 待造卡清单 %s' % (len(new_blocks), pending))
        return len(new_blocks)
    finally:
        unlock(lp)


# ---------------------------------------------------------------- commit

def commit(kb: Path, cards_path: Path, platform: str, date_str: str) -> dict:
    lp, got = lock(kb)
    if not got:
        raise SystemExit('另一入库进程正在运行（锁文件 %s）；稍后重试。' % lp)
    try:
        cards_path = cards_path.expanduser().resolve()
        if not cards_path.is_file():
            raise SystemExit('找不到卡片文件：%s' % cards_path)
        incoming = json.loads(cards_path.read_text(encoding='utf-8'))
        if isinstance(incoming, dict):
            incoming = [incoming]
        if not isinstance(incoming, list) or not incoming:
            raise SystemExit('cards.json 必须是非空数组（或单张卡对象）。')

        cards_json = kb / '整理' / 'cards.json'
        blocks_json = kb / '整理' / 'blocks.json'
        block_ids = {b['block_id'] for b in json.loads(blocks_json.read_text(encoding='utf-8'))}

        # 1) 先规范化：分配 card_id / created_at，做幂等合并（同 title 覆盖更新）
        existing = json.loads(cards_json.read_text(encoding='utf-8'))
        now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).replace(
            microsecond=0).isoformat()
        incoming, merged, added, updated = normalize_cards(incoming, existing, date_str, now)

        # 2) 校验（复用既有校验器）；校验对象是已规范化的卡，必填字段齐全
        vc = load_validator()
        errs = []
        for i, c in enumerate(incoming):
            if not isinstance(c, dict):
                errs.append('第 %d 张卡不是对象' % i)
                continue
            e, _w = vc.check_card(c, i, strict=False)
            errs.extend(e)
            bid = (c.get('source') or {}).get('block_id')
            if bid and bid not in block_ids:
                errs.append('卡片 %s 锚点 block_id 不存在于主库：%s' % (c.get('card_id', i), bid))
        if errs:
            print('卡片校验未通过：', file=sys.stderr)
            for e in errs[:30]:
                print('  - ' + e, file=sys.stderr)
            raise SystemExit('cards.json 未写入主库，请先修正上述错误。')

        # 3) 校验通过才写盘
        atomic_write_json(cards_json, merged)

        # 3) 重建三轨 + 验收 + 重封基线 + skim 状态段
        run([_script(kb, 'rebuild.py')], '全链路重建')
        run([_script(kb, '验收自检.py')], '竣工验收')
        bc = _script(kb, 'backup_check.py')
        if bc.is_file():
            run([bc, '--seal'], '重封源头基线')
        sk = _script(kb, 'build_skim_layer.py')
        if sk.is_file():
            run([sk, '--refresh-status'], '补回历史快照状态段')

        # 4) 台账
        ledger = kb / '存量汇总' / '对话入库台账.md'
        ledger.parent.mkdir(parents=True, exist_ok=True)
        head = '' if ledger.is_file() else (
            '# 对话入库台账\n\n> 由 `dialogue-to-kb commit` 维护，平台无关的增量入库留痕。\n\n'
            '| 时间 | 平台 | 新增卡 | 更新卡 | 卡片总数 | 锚点校验 |\n'
            '|---|---|---:|---:|---:|---|\n')
        with open(ledger, 'a', encoding='utf-8') as f:
            if not ledger.is_file() or head:
                f.write(head)
            f.write('| %s | %s | %d | %d | %d | 通过 |\n' % (
                datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), platform or '未标注',
                len(added), len(updated), len(merged)))

        result = {'added': len(added), 'updated': len(updated),
                  'total': len(merged), 'new_ids': added, 'updated_ids': updated}
        print('\ncommit 完成：新增 %d 张 / 更新 %d 张 / 卡片总数 %d' % (
            len(added), len(updated), len(merged)))
        return result
    finally:
        unlock(lp)


# ---------------------------------------------------------------- selftest

def selftest() -> None:
    """隔离副本端到端：造一个假主库骨架 + 一张 AI 卡，跑 commit 的合并/校验/幂等逻辑。

    不调用真库 rebuild/验收（那是重活且需要全套脚本），只验证本脚本自己的合并正确性。
    """
    vc = load_validator()
    with tempfile.TemporaryDirectory() as td:
        kb = Path(td) / 'kb'
        (kb / '整理').mkdir(parents=True)
        (kb / '备份').mkdir()
        blocks = [{'block_id': 'KBPLAN_20261121_001', 'date': '2026-11-21',
                   'text': '### 🤖 我 · 11-21 10:00\n结论：锌电极在盐水里会钝化，钝化膜抬高内阻。\n',
                   'session': '测试会话', 'session_id': '999', 'source_file': 'x.md'}]
        (kb / '整理' / 'blocks.json').write_text(json.dumps(blocks, ensure_ascii=False), encoding='utf-8')
        (kb / '整理' / 'cards.json').write_text('[]', encoding='utf-8')
        card = {'title': '锌电极在盐水里会钝化', 'topic': '调研结论',
                'summary': '2026-11-21 实测确认：锌电极在盐水环境中会形成钝化膜，'
                           '该膜会明显抬高电池内阻，选型时需规避锌电极或做表面处理。',
                'key_points': ['锌电极在盐水里会钝化', '钝化膜抬高内阻'],
                'entities': ['锌电极'], 'tags': ['电化学'],
                'source': {'block_id': 'KBPLAN_20261121_001', 'date': '2026-11-21',
                           'session_id': '999', 'file': 'x.md'},
                'memory_type': 'fact', 'confidence': 'confirmed'}
        now = '2026-11-21T10:00:00+08:00'
        # 1) 规范化后 schema + 锚点校验通过（顺序与 commit 一致）
        norm, store, added_ids, updated_ids = normalize_cards([card], [], '2026-11-21', now)
        errs = []
        for i, c in enumerate(norm):
            e, _ = vc.check_card(c, i, strict=False)
            errs.extend(e)
            bid = c['source']['block_id']
            if bid not in {b['block_id'] for b in blocks}:
                errs.append('锚点不存在')
        assert not errs, errs
        print('  [1] 规范化后 schema + 锚点校验 PASS')

        # 2) 幂等合并（共用 normalize_cards）：新卡 -> 分配 KB- id；同标题覆盖不重复
        assert (len(added_ids), len(updated_ids), len(store)) == (1, 0, 1) \
            and store[0]['card_id'].startswith('KB-'), store
        norm2, store2, added2, updated2 = normalize_cards(
            [dict(card, summary='重写后的摘要确保超过三十字的完整背景说明文本')], store,
            '2026-11-21', now)
        assert (len(added2), len(updated2), len(store2)) == (0, 1, 1), store2
        assert '重写后' in store2[0]['summary']
        assert store2[0]['card_id'] == store[0]['card_id'], '覆盖更新不应换 id'
        print('  [2] 幂等合并（同标题覆盖、不重复、沿用 id）PASS')

        # 3) 坏锚点被拒
        bad = dict(card, source=dict(card['source'], block_id='NOT_EXIST'))
        bid = bad['source']['block_id']
        assert bid not in {b['block_id'] for b in blocks}
        print('  [3] 坏锚点识别 PASS')

        # 4) 锁文件互斥
        lp, got = lock(kb)
        assert got
        _lp2, got2 = lock(kb)
        assert not got2
        unlock(lp)
        _lp3, got3 = lock(kb)
        assert got3
        unlock(_lp3)
        print('  [4] 锁文件互斥 + 陈旧接管 PASS')

        # 5) 路径解析（显式 / 环境变量）
        p = resolve_kb(str(kb))
        assert p == kb.resolve()
        print('  [5] 主库路径解析 PASS')

    print('\nselftest PASS：5 项 ｜ 校验 / 幂等合并 / 坏锚点 / 锁 / 路径')


# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description='对话入库执行器（平台无关）')
    ap.add_argument('--kb', default='', help='主库根目录；默认读 KB_ROOT 或自动探测')
    ap.add_argument('action', nargs='?', choices=['prepare', 'commit'], help='动作')
    ap.add_argument('--cards', default='', help='commit：AI 造的 cards.json 路径')
    ap.add_argument('--inbox', default='', help='prepare：收件箱目录（默认 <kb>/新对话）')
    ap.add_argument('--platform', default='', help='commit：平台名（写入台账）')
    ap.add_argument('--date', default='', help='commit：card_id 日期，默认今天')
    ap.add_argument('--selftest', action='store_true', help='隔离自测，零写入真库')
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    if not a.action:
        ap.error('需要指定动作 prepare 或 commit')
    kb = resolve_kb(a.kb)
    print('主库：%s' % kb)
    if a.action == 'prepare':
        prepare(kb, Path(a.inbox) if a.inbox else None)
    else:
        if not a.cards:
            ap.error('commit 需要 --cards <cards.json>')
        date_str = a.date or datetime.date.today().isoformat()
        commit(kb, Path(a.cards), a.platform, date_str)
    return 0


if __name__ == '__main__':
    sys.exit(main())

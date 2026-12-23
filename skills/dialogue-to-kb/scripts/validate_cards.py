# -*- coding: utf-8 -*-
"""知识卡片校验脚本：校验 Agent 生成的知识卡片 JSON 是否符合 schema。

用法：
    python validate_cards.py --input cards.json [--blocks-json blocks.json] [--strict]

- cards.json 须为卡片对象数组（或单个对象）。
- 校验必填字段、类型、枚举值；非严格模式下缺失"建议字段"只警告。
- 敏感信息检查：summary/key_points/title 中出现疑似密钥明文（sk-、Bearer、password=、api_key=、token=）时警告。
- summary 长度下限：≥30 字（三级摘要兜底规则，过简会警告）。
- 锚点体检（传 --blocks-json 时启用，v3 新增）：
  1) source.block_id 必须存在于原文块索引（硬错误，零误报）；
  2) 从 title/summary/key_points 提取"可核对的硬实体"（反引号代码、《书名》、
     英文/数字/型号/命令参数、≥2 位数字），回查锚点原文块；
     零命中判为疑似错配（错误），低命中给警告。
     只核对硬实体而非通用词，避免把"概括改写"误判成错配。
- 不传 --blocks-json 时行为与 v2 完全一致（向后兼容）。
- 通过返回退出码 0；有错误返回 1 并列出问题。
"""
import json
import os
import re
import sys
import argparse

REQUIRED = ['card_id', 'title', 'topic', 'summary', 'key_points', 'source', 'created_at']
TOPICS = ['设备参数', '架构决策', '方案设计', '调研结论', '用户偏好', '流程规范', '待办事项']
CONFIDENCES = ['confirmed', 'draft', 'disputed']
MEMORY_TYPES = ['decision', 'learning', 'preference', 'fact', 'context']
SUMMARY_MIN_LEN = 30

# 敏感信息模式：提炼时若把密钥明文写进卡片，警告提醒（借鉴 kg-memory-mcp 敏感过滤）
SENSITIVE_RE = re.compile(
    r'(sk-[A-Za-z0-9]{8,}|Bearer\s+[A-Za-z0-9._-]{8,}|'
    r'password\s*[=:]\s*\S+|api[_-]?key\s*[=:]\s*\S+|'
    r'secret\s*[=:]\s*\S+|token\s*[=:]\s*[A-Za-z0-9._-]{8,})',
    re.I,
)

# 锚点体检：这些是"到处都有"的通用词，不能拿来证明卡片与某个块的对应关系
GENERIC_TOKENS = {
    'md', 'json', 'yaml', 'api', 'url', 'http', 'https', 'html', 'csv', 'txt',
    'skill', 'skills', 'python', 'workbuddy', 'anythingllm', 'index', 'blocks',
    'block', 'card', 'cards', 'source', 'key', 'keys', 'points', 'summary',
    'title', 'topic', 'tag', 'tags', 'file', 'files', 'the', 'and', 'for',
    'with', 'use', 'using', 'get', 'set', 'run', 'add', 'new', 'all', 'one',
    'pdf', 'doc', 'docx', 'ppt', 'pptx', 'ai', 'llm', 'rag', 'db', 'sql',
    'sqlite', 'fts', 'app', 'pc', 'nas', 'iot', 'usb', 'wifi', 'lan', 'wan',
    'mac', 'yes', 'no', 'ok', 'true', 'false', 'utf', 'utf8', 'ascii', 'log',
    'logs', 'cmd', 'exe', 'v1', 'v2', 'v3', 'v4', 'v5',
}
# 管线自身产物名/脚本名：属于实现细节，不是"结论出自哪个块"的证据，
# 原文对话通常只用中文描述而不写文件名，拿它们回查会误判。
PIPELINE_TOKENS = {
    'ingest_cards.py', 'validate_cards.py', 'chunk_conversation.py',
    'survey_conversation.py', 'export_conversation.py', 'index.json',
    'blocks.json', 'cards.json', 'export.jsonl', 'knowledge.db',
    'blocks-json', 'input-json', 'out-dir', 'anythingllm-url',
    'source.block_id', 'related_blocks', 'key_points', 'memory_type',
    'card_id', 'block_id', 'session_id', 'created_at', 'word_count',
    'confidence', 'summary', 'entities', 'relations', 'chapter_index',
}
GENERIC_TOKENS |= PIPELINE_TOKENS
ANCHOR_MIN_TOKENS = 2      # 少于 2 个硬实体时不判断（避免误报）
ANCHOR_WARN_RATIO = 0.25  # 命中率低于此值且实体数 >=3 时给警告


def check_card(card, idx, strict=False):
    """返回 (errors, warnings)"""
    errs, warns = [], []
    if not isinstance(card, dict):
        return [f'卡片 #{idx} 不是对象'], []

    for field in REQUIRED:
        if field not in card or card[field] in (None, '', []):
            errs.append(f'卡片 {card.get("card_id", idx)} 缺少必填字段: {field}')

    if 'topic' in card and card['topic'] not in TOPICS:
        warns.append(f'卡片 {card.get("card_id", idx)} topic 不在分类表内: {card["topic"]}')

    if 'confidence' in card and card['confidence'] not in CONFIDENCES:
        warns.append(f'卡片 {card.get("card_id", idx)} confidence 非法: {card["confidence"]}')

    if 'memory_type' in card and card['memory_type'] not in MEMORY_TYPES:
        warns.append(f'卡片 {card.get("card_id", idx)} memory_type 非法: {card["memory_type"]}（应为 {"/".join(MEMORY_TYPES)}）')

    if 'word_count' in card and not isinstance(card['word_count'], (int, float)):
        warns.append(f'卡片 {card.get("card_id", idx)} word_count 必须是数字')

    relations = card.get('relations')
    if relations is not None:
        if not isinstance(relations, list) or any(not isinstance(r, str) or ':' not in r for r in relations):
            errs.append(f'卡片 {card.get("card_id", idx)} relations 必须是 "类型:KB-xxx" 字符串数组')
        else:
            bad = [r for r in relations if not r.split(':', 1)[1].startswith('KB-')]
            if bad:
                warns.append(f'卡片 {card.get("card_id", idx)} relations 指向非卡片 ID: {bad}')

    if not isinstance(card.get('key_points', []), list) or len(card.get('key_points', [])) == 0:
        errs.append(f'卡片 {card.get("card_id", idx)} key_points 必须是非空数组')
    elif any(not isinstance(kp, str) or not kp.strip() for kp in card['key_points']):
        errs.append(f'卡片 {card.get("card_id", idx)} key_points 含空项')

    for lst_field in ('entities', 'tags'):
        v = card.get(lst_field)
        if v is not None and (not isinstance(v, list) or any(not isinstance(x, str) for x in v)):
            errs.append(f'卡片 {card.get("card_id", idx)} {lst_field} 必须是字符串数组')

    src = card.get('source')
    if src is not None:
        if not isinstance(src, dict):
            errs.append(f'卡片 {card.get("card_id", idx)} source 必须是对象')
        else:
            for sf in ('session_id', 'date', 'file'):
                if sf not in src or not src[sf]:
                    warns.append(f'卡片 {card.get("card_id", idx)} source 缺 {sf}（追溯原文会失败）')
            if not src.get('block_id'):
                warns.append(f'卡片 {card.get("card_id", idx)} source 缺 block_id（无法回溯原文块）')

    # summary 长度下限（三级摘要兜底：过简会警告，让 Agent 补全）
    summary = card.get('summary', '')
    if isinstance(summary, str) and len(summary.strip()) < SUMMARY_MIN_LEN:
        warns.append(f'卡片 {card.get("card_id", idx)} summary 过简（{len(summary.strip())} 字 < {SUMMARY_MIN_LEN}），请补全背景')

    # 敏感信息检查
    text_blob = ' '.join([
        str(card.get('title', '')),
        str(card.get('summary', '')),
        ' '.join(card.get('key_points', []) if isinstance(card.get('key_points'), list) else []),
    ])
    for m in SENSITIVE_RE.finditer(text_blob):
        warns.append(f'卡片 {card.get("card_id", idx)} 疑似含密钥明文: "{m.group(0)[:40]}"，请替换为占位符')

    # card_id 格式
    cid = card.get('card_id', '')
    if cid and not (cid.startswith('KB-') and len(cid) >= 12):
        warns.append(f'卡片 {cid} card_id 建议格式 KB-YYYY-MM-DD-NNN')

    if strict:
        errs += warns
        warns = []
    return errs, warns


def extract_anchor_tokens(card):
    """提取卡片里"可核对"的硬实体：代码、书名、英文/型号/命令、独立数字。"""
    parts = [str(card.get('title', '')), str(card.get('summary', ''))]
    kps = card.get('key_points', [])
    if isinstance(kps, list):
        parts.extend(str(x) for x in kps)
    text = ' '.join(parts)
    tokens = set()
    for m in re.finditer(r'`([^`]{2,60})`', text):
        w = m.group(1).strip()
        if w:
            tokens.add(('code', w))
    for m in re.finditer(r'《([^》]{1,30})》', text):
        tokens.add(('cn', m.group(1)))
    for m in re.finditer(r'[A-Za-z0-9][A-Za-z0-9._~@/+\-]{2,}', text):
        w = m.group(0).strip('.-_/@+~')
        if len(w) >= 3 and w.lower() not in GENERIC_TOKENS:
            tokens.add(('ascii', w))
    for m in re.finditer(r'(?<![A-Za-z0-9])\d{2,}(?![A-Za-z0-9])', text):
        tokens.add(('num', m.group(0)))
    return tokens


def anchor_check(card, block_map, known_ids=None):
    """返回 (errors, warnings, checked_flag, n_tokens, n_hit)

    支持 source.related_blocks：结论跨多个原文块时列出附加块 ID，
    校验时把主块 + 附加块正文合并后回查硬实体，避免把跨块综合卡误判为错配。
    """
    cid = card.get('card_id', '?')
    src = card.get('source') or {}
    if not isinstance(src, dict):
        return [], [], False, 0, 0
    bid = src.get('block_id')
    if not bid:
        return [], [], False, 0, 0          # 缺 block_id 由 check_card 提示
    related = src.get('related_blocks') or []
    if related and not isinstance(related, list):
        return ([f'卡片 {cid} source.related_blocks 必须是字符串数组'], [], True, 0, 0)
    ids = list(dict.fromkeys([bid] + [r for r in related if isinstance(r, str) and r]))
    universe = known_ids if known_ids is not None else block_map
    missing = [x for x in ids if x not in universe]
    if missing:
        return ([f'卡片 {cid} 锚点失效：{missing} 不在原文块索引中'], [], True, 0, 0)
    text = '\n'.join(block_map[x] for x in ids)
    where = bid if len(ids) == 1 else f'{bid} 等 {len(ids)} 个块'
    low = text.lower()
    tokens = extract_anchor_tokens(card)
    # 只用"区分度强"的实体判定：中文书名、反引号代码、含字母的英文/型号词。
    # 纯数字与年份（2025/16/17…）几乎每个块都有，会把错配的命中率稀释到看不出来。
    strong = {t for t in tokens if t[0] in ('cn', 'code') or
              (t[0] == 'ascii' and re.search(r'[A-Za-z]', t[1]))}
    n = len(strong)
    if n < ANCHOR_MIN_TOKENS:
        return [], [], True, 0, 0           # 强实体太少，不判断（避免误报）
    hit, missed = 0, []
    for kind, w in strong:
        ok = (w in text) if kind == 'cn' else (w.lower() in low)
        if ok:
            hit += 1
        else:
            missed.append(w)
    errs, warns = [], []
    if hit == 0:
        sample = '、'.join(sorted(missed)[:5])
        errs.append(f'卡片 {cid} 锚点疑似错配：{n} 个可核对实体（{sample}…）在 {where} 中一个都找不到')
    elif n >= 3 and hit / n < ANCHOR_WARN_RATIO:
        warns.append(f'卡片 {cid} 锚点支撑偏弱：仅 {hit}/{n} 个实体命中 {where}，请确认结论是否在这些块')
    return errs, warns, True, n, hit


def main():
    ap = argparse.ArgumentParser(description='校验知识卡片 JSON 是否符合 schema')
    ap.add_argument('--input', required=True, help='卡片 JSON 文件')
    ap.add_argument('--blocks-json', help='原文块 blocks.json（启用锚点体检：块存在性 + 硬实体回查）')
    ap.add_argument('--strict', action='store_true', help='严格模式：警告也视为错误')
    args = ap.parse_args()

    try:
        data = json.load(open(args.input, encoding='utf-8-sig'))
    except Exception as e:
        print(f'无法读取 {args.input}: {e}')
        sys.exit(1)

    cards = data if isinstance(data, list) else [data]
    block_map, known_ids = {}, None
    if args.blocks_json:
        # 锚点体检只需要「卡片引用到的块」的正文 + 「全库块 ID」的存在性。
        # 优先走同目录的 blocks.jsonl 流式读：正文按需取，峰值与库大小无关；
        # 没有 jsonl 时退回原来的全量读法（保持对其它主库的兼容）。
        try:
            needed = set()
            for c in cards:
                if isinstance(c, dict):
                    src = c.get('source') or {}
                    if isinstance(src, dict):
                        if src.get('block_id'):
                            needed.add(src['block_id'])
                        for r in (src.get('related_blocks') or []):
                            if isinstance(r, str) and r:
                                needed.add(r)
            jsonl = os.path.splitext(args.blocks_json)[0] + '.jsonl'
            if os.path.isfile(jsonl):
                known_ids = set()
                with open(jsonl, encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        b = json.loads(line)
                        bid = b.get('block_id')
                        if not bid:
                            continue
                        known_ids.add(bid)
                        if bid in needed:
                            block_map[bid] = b.get('text', '')
                print(f'锚点体检已启用：全库 {len(known_ids)} 个原文块，'
                      f'按需载入 {len(block_map)} 个（流式，未整份读入）')
            else:
                bl = json.load(open(args.blocks_json, encoding='utf-8-sig'))
                block_map = {b['block_id']: b.get('text', '') for b in bl
                             if isinstance(b, dict) and b.get('block_id')}
                print(f'锚点体检已启用：载入 {len(block_map)} 个原文块')
        except Exception as e:
            print(f'无法读取 {args.blocks_json}: {e}')
            sys.exit(1)
    all_errs, all_warns = [], []
    checked = skipped = 0
    total_tokens = total_hit = 0
    for i, c in enumerate(cards):
        e, w = check_card(c, i, args.strict)
        if block_map and isinstance(c, dict):
            ae, aw, done, n, k = anchor_check(c, block_map, known_ids)
            if args.strict:
                e += ae + aw
            else:
                e += ae
                w += aw
            if done:
                checked += 1
                total_tokens += n
                total_hit += k
            else:
                skipped += 1
        all_errs += e
        all_warns += w

    for w in all_warns:
        print(f'[警告] {w}')
    for e in all_errs:
        print(f'[错误] {e}')

    if block_map:
        ratio = (total_hit / total_tokens) if total_tokens else 0
        print(f'锚点体检：{checked} 张已核 / {skipped} 张跳过，硬实体命中 {total_hit}/{total_tokens}（{ratio:.0%}）')

    if all_errs:
        print(f'\n校验失败：{len(all_errs)} 个错误')
        sys.exit(1)
    if all_warns:
        print(f'\n校验通过（{len(cards)} 张卡片，{len(all_warns)} 个警告）')
    else:
        print(f'\n校验通过：{len(cards)} 张卡片')
    sys.exit(0)


if __name__ == '__main__':
    main()

# 知识卡片 Schema

一段对话/一个主题整理成的**结构化知识单元**。Agent 从对话导出文本中提取，一张卡片 = 一个可独立入库、可检索的知识点。

## 卡片结构（JSON）

```json
{
  "card_id": "KB-2026-11-03-001",
  "title": "K80 Pro 内存定谳 16GB",
  "topic": "设备参数",
  "memory_type": "decision",
  "summary": "K80 Pro 内存确定为 16GB，此前 12G 记忆来自小米11 的 12+4G（4G 虚拟内存）规格，两台手机记混。",
  "key_points": [
    "K80 Pro = 16GB（定案）",
    "小米11 = 12+4G（4G 为虚拟内存，不计入物理池）",
    "内存池合计 58G = 手机 42G + 电脑 16G"
  ],
  "entities": ["K80 Pro", "小米11", "内存"],
  "relations": ["related:KB-2026-11-03-202"],
  "tags": ["设备", "内存", "定案"],
  "source": {
    "session_id": "38451183327741698",
    "conversation_id": "38451183327741698",
    "date": "2026-11-03",
    "file": "会话完整对话记录_原会话.md",
    "block_id": "20261103_019",
    "related_blocks": ["20261103_021"]
  },
  "confidence": "confirmed",
  "language": "zh",
  "platform": "doubao",
  "word_count": 120,
  "created_at": "2026-11-05T14:30:00+08:00"
}
```

## 字段说明

| 字段 | 必填 | 类型 | 说明 |
|------|------|------|------|
| `card_id` | ✅ | string | 唯一 ID：`KB-<YYYY-MM-DD>-<序号>` |
| `title` | ✅ | string | 一句话标题（≤30 字） |
| `topic` | ✅ | string | 主题分类（见下方分类表） |
| `memory_type` | 建议 | string | 记忆类型（见下方枚举），标出这张卡是哪种知识 |
| `summary` | ✅ | string | 2-4 句要点总结，可独立理解；**≥30 字**，避免过简 |
| `key_points` | ✅ | string[] | 3-8 条要点/结论/事实 |
| `entities` | 建议 | string[] | 涉及的设备/人名/项目名/技术名 |
| `relations` | 建议 | string[] | 与其他卡的关联：`related:KB-xxx`、`contradicts:KB-xxx`、`follows:KB-xxx` |
| `tags` | 建议 | string[] | 检索标签（2-5 个） |
| `source` | ✅ | object | 来源追溯：session_id/date/file |
| `source.conversation_id` | 建议 | string | 会话 ID（用于跨会话去重/链接） |
| `source.block_id` | 建议 | string | **原文块锚点**（chunk_conversation.py 的 block_id），指向对应原文块，检索/跳转用 |
| `source.related_blocks` | 可选 | string[] | 结论跨多个回合块时的**附加锚点**；校验器会把主块 + 附加块正文合并后回查硬实体，避免跨块综合卡被误判为错配 |
| `confidence` | 建议 | string | `confirmed`（用户/实证定案）/ `draft`（推测、待验证）/ `disputed`（有争议） |
| `language` | 建议 | string | 卡片语言：zh/en（默认 zh） |
| `platform` | 建议 | string | 来源平台：doubao / workbuddy / deepseek / 自建 |
| `word_count` | 建议 | number | summary+key_points 总字数（排除元数据），入库统计用 |
| `created_at` | ✅ | string | ISO8601 时间 |

## 主题分类表（topic）

| topic | 含义 | 示例标题 |
|-------|------|----------|
| 设备参数 | 某设备的规格/参数定案 | "K80 Pro 内存定谳 16GB" |
| 架构决策 | 方案/架构层面的定案 | "网络出口机不挪网段" |
| 方案设计 | 具体技术方案/路线 | "K2 隔离段放自建 IoT" |
| 调研结论 | 对外部事物的调研结果 | "retro-go 有意思（拓展）" |
| 用户偏好 | 用户明确的偏好/习惯 | "探索方案偏好酷/物尽其用" |
| 流程规范 | 工作流/方法论 | "对话导出→卡片→入库管线" |
| 待办事项 | 未定/待拍板事项 | "APK 网盘链接 11-10 到期需转存" |

## 记忆类型（memory_type，借鉴 Memento 知识层五类）

| 类型 | 含义 | 示例 |
|------|------|------|
| `decision` | 定案/决策（含否决了什么） | "K80 Pro=16G 定案" |
| `learning` | 经验/教训/踩坑修复 | "assignment 混有 system-reminder 需过滤" |
| `preference` | 用户偏好/习惯 | "浏览器必须用本机带登录态" |
| `fact` | 非显然的事实 | "ADT 拼机实测 1.2~2.5 tok/s" |
| `context` | 背景/上下文快照 | "白天攒夜里整理的工作流" |

## 提炼规则

1. **只提炼有长期价值的**：定案、结论、偏好、方案、调研结果。流水账、客套、过程性争吵不生成卡片。
2. **卡片要能独立理解**：summary 写全（含背景），不写"见上文/如之前所述"；摘要至少 2 句（≥30 字），太简略的补全。
3. **按主题分组，不按时间线**：同一话题的多条结论合并成一张；不同话题分开。跨多条消息的同一结论，宁可并卡也不拆。
4. **重决策、取舍、结论，轻过程细节**：key_points 放"定了什么、为什么、否了什么"；过程性争论/碎碎念不写进卡片（原文块会留着）。
5. **敏感信息过滤**：提炼时剔除 API key、密码、token、密钥明文（如 `sk-...`、`password=`、`Bearer ...`、`api_key=`）；如必须记录"哪类密钥放哪"，写占位符（如 `<API_KEY>`）并标 `draft`。validate 会做二次检查。
6. **confused 用 confidence 标注**：定案标 `confirmed`，用户说过但没实证的标 `draft`，双方有争议的标 `disputed` 并注明争议点。
7. **保留来源**：source 必须填，知识库靠它回溯原文；跨会话整理时填 conversation_id。
8. **实体用正式名**：设备用全名（K80 Pro、小米11），不用"那个手机"。
9. **卡片是索引不是原文**：卡片负责"定位到细节"，原文细节在 blocks/ 里。提炼时找到对应回合块，把 block_id 填进 source.block_id，保证卡片→原文块一键可达。若一条结论分散在多个回合块，用 `source.related_blocks` 列出其余块，不要硬塞一个不对的块。`validate_cards.py --blocks-json` 会自动回查锚点里的硬实体，贴错书架号会直接报错。
10. **三级摘要兜底**（摘要生成困难时按级降级，保证有产出）：完整摘要 → 要点列表 → 截断保留首尾各一句；降级后 summary 仍须 ≥30 字，否则并入 key_points。

## 分层关系（为什么卡片是索引）

```
卡片（元数据+总结+锚点）  ←→  原文块（逐字细节，chunk_conversation.py 切分）
   │ 检索命中卡片               │ 检索命中原文
   └─ 人工：看卡片 → 跳原文块 ──┘ 机器：双命中混合检索
```

## 入库去重与增量（ingest_cards.py 规则）

- **同 title 卡片**：视为同一知识点的更新版本，ingest 默认按 `--mode update` 覆盖更新原 card_id（不新增）。
- **`--mode append`**：只把本次新增的卡片追加入库，不覆盖已有（用于增量整理）。
- **`--mode new`**：强制新建独立卡（同主题重复讨论但内容冲突时用）。
- **跨会话同知识点**：靠 `source.conversation_id` + title 判定，避免同一结论在多会话反复入库。

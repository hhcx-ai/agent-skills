# 知识卡片 Schema（对话入库 Skill 用）

AI 通读原文块后，按本规范提炼卡片，写成 `cards_<平台>.json`（WorkBuddy→`cards_workbuddy.json`，豆包→`cards_doubao.json`；数组，每张卡一个对象，不要用通用名 `cards.json`）。**`card_id` 必须留空或省略——由 commit 脚本统一分配。** 不要手填自定义 ID：主库验收要求所有卡 ID 尾号 `001..N` 全局连续，手填（如 `KB-当天-001`）会与既有卡尾号冲突、导致验收失败。脚本会自动取全库最大尾号 +1（如当前 441 张则下一张为 `...-442`）。

## 字段

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `title` | string | 是 | 一句话标题，尽量含硬实体（产品名/型号/数字），便于去重与检索 |
| `topic` | string | 否 | 主题分类，如「架构决策」「调研结论」「流程规范」 |
| `summary` | string | 是 | ≥30 字，写全背景+结论，能独立理解，不依赖上下文 |
| `key_points` | string[] | 是 | 2–8 条要点，每条是可独立引用的事实/结论 |
| `entities` | string[] | 否 | 关键实体（人名/产品/型号/概念） |
| `tags` | string[] | 否 | 检索标签 |
| `source` | object | 是 | 溯源锚点，见下 |
| `memory_type` | string | 否 | decision / learning / preference / fact / context |
| `confidence` | string | 否 | confirmed（实证/定案）/ draft（推测）/ disputed（有争议） |
| `language` | string | 否 | 默认 zh |
| `word_count` | number | 否 | summary 字数，可省 |

## source 溯源锚点

```json
"source": {
  "block_id": "INC_xxxxxxxx_yyyyyyyy_001",
  "related_blocks": ["INC_...002"],
  "date": "2026-11-21",
  "session_id": "3845...",
  "file": "会话完整对话记录_xxx.md"
}
```

- `block_id` **必填**，且必须是本轮 `待造卡清单.md` 里列出的真实块 ID（commit 会校验命中主库 `blocks.json`，不存在就拒绝整批）。
- 结论跨多块时，主锚点放 `block_id`，其余写进 `related_blocks`（字符串数组）。
- `date` / `session_id` / `file` 从清单对应块的元数据抄，缺失会警告但不拦截。

## 提炼纪律

1. **只提炼有长期价值的**：定案、结论、偏好、方案、调研结果。流水账、客套、过程性争吵不造卡。宁缺毋滥。
2. **按主题分组，不按时间线**：同一话题的多条结论合并成一张；不同话题分开。
3. **卡片要能独立理解**：summary ≥30 字写全背景，避免「这个」「上面那个」等指代。
4. **锚点要能对回原文**：key_points 里出现的硬实体（《书名》、反引号代码、型号、命令、独立数字），应能在锚点块逐字原文中找到——commit 的锚点体检会回查。
5. **敏感过滤**：剔除 API key / 密码 / token 明文（如 `sk-`、`Bearer`、`password=`），必要处写占位符。
6. **时间戳口径**：豆包 DOM 导出有 A 硬时刻 / B 沿用 / C 占位三级；B/C 不可当硬事实写进结论。

## 最小可提交样例

```json
[
  {
    "title": "锌电极在盐水里会钝化，选型需规避",
    "topic": "调研结论",
    "summary": "2026-11-21 实测确认：锌电极在盐水环境中会形成钝化膜，该膜会明显抬高电池内阻，因此在需要低内阻的场景选型时应规避锌电极或做表面处理。",
    "key_points": [
      "锌电极在盐水里会钝化",
      "钝化膜会抬高电池内阻",
      "低内阻场景需规避或做表面处理"
    ],
    "entities": ["锌电极", "钝化膜"],
    "tags": ["电化学", "选型"],
    "source": {
      "block_id": "INC_xxxxxxxx_yyyyyyyy_001",
      "related_blocks": [],
      "date": "2026-11-21",
      "session_id": "38451588953739010",
      "file": "会话完整对话记录_电池方案.md"
    },
    "memory_type": "fact",
    "confidence": "confirmed",
    "language": "zh"
  }
]
```

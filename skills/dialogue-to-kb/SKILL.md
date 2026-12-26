---
name: dialogue-to-kb
description: 平台无关的家庭知识库全流程 SOP：导出对话→切原文块→AI 通读造卡→幂等合并→重建→验收。内置标准的对话 Markdown 导出格式与全部脚本，任何 AI（WorkBuddy / 豆包 / 其他）加载本份即可独立完成从会话存档到知识库入库的全流程。当用户要求「导出对话/把聊天记录导出成文件/会话留底/存档对话/整理对话生成知识卡片/盘点对话内容/把对话入库/整理进知识库/新增对话自动生成卡片入库/跑一次知识库同步/给知识库加内容」，或定时任务触发「对话入库」时使用。
---

# Dialogue to KB 对话入库（自包含全流程版）

把对话从存档一路跑成「原文块 + 知识卡片」入主库。本 Skill **自包含**：导出格式、切块、造卡规范、校验器、合并器全部内置，不依赖任何其他 skill 目录。WorkBuddy、豆包或其他 AI 加载这一份即可成为知识库的 producer——**谁加载谁造卡**，产物走同一套契约、同一个主库。

> 本 Skill 由原 `conversation-export` + `knowledge-organize` + `dialogue-to-kb` 三份合并而来（2026-12-06）。脚本与触发词全部保留，旧 skill 目录已清理。

## 核心原则（先读，别越界）

1. **知识库是主体，AI 是 producer**。本 Skill 不绑定任何平台；平台差异只在「怎么把本平台对话导成标准 md」这一步，后面的切块/造卡/合并/重建对所有平台一视同仁。
2. **卡片由加载本 Skill 的 AI 亲自读原文后提炼**——这是唯一不能交给脚本的环节。脚本只做确定性动作（导出、切块、校验、合并、重建、验收）。谁的对话谁造卡：WorkBuddy 的对话由 WorkBuddy 造，豆包的由豆包造。
3. **绝不自动造卡**：禁止用正则/模板拼卡（`extract_conclusions.py` 那类只是给人定位的候选句，不是卡）。AI 通读理解后写的卡是卡片唯一正当来源，直接入库、**无人工确认环节**——但**默认不造卡**：每张卡先过第 3 步的造卡三问（`工具/card_gate.py`，答卷 `gate_<平台>.json`），无答卷不造。
4. **幂等**：同一对话重复跑不产生第二份块或第二张卡；块 ID 与 card_id 由内容确定性生成。
5. **只追加不破坏**：不改已有块的 ID、不删已有卡；源文件只读。
6. **卡是事实源，专题是定稿**：`专题/*.md` 是给人读的一页纸（"我的档案""家庭IT现状"这种横截面），靠 front-matter 的 `covers` 声明依赖哪些卡、`covers_hash` 记下当时指纹。卡片一改，`工具/topic_check.py` 就把该专题标 `stale` 提醒重核。**专题写"现在是什么"，不写"怎么推出来的"**——过程留在卡里。密码、证件号等敏感值只放专题（`privileged: true`），**绝不写进 cards.json / blocks.json**，否则会被检索、索引和检索日志带出去。

## 目录与路径（平台无关）

- 主库根目录：环境变量 `KB_ROOT`，或 `--kb` 参数。默认按「桌面（含 OneDrive 重定向）→ `~/WorkBuddy/*/<知识库目录名>`」顺序探测，唯一命中时自动用。换机器/换用户时优先用 `KB_ROOT` 显式指定，不要把本机绝对路径写进脚本。
- 主库内：`整理/blocks.json` + `整理/cards.json` 是两个源头；派生层 `知识库/` 由 `rebuild.py` 重建。
- 本 Skill 目录结构（全部自包含）：
  - `scripts/ingest_dialogue.py` — 定时增量入口（prepare / commit / selftest）
  - `scripts/export_conversation.py` — 会话存档 → 逐字 Markdown（方式 A/B/C）
  - `scripts/collect_inbox.py` — 散落对话文件归集 + 指纹去重
  - `scripts/survey_conversation.py` — 盘点对话、生成概览
  - `scripts/chunk_conversation.py` — 切原文块
  - `scripts/validate_cards.py` — 卡片 schema + 锚点体检
  - `scripts/ingest_cards.py` — 三轨入库（本地 JSON / SQLite / AnythingLLM）
  - `scripts/build_block_fts.py` — 补原文块全文索引（`--db` 模式必做）
  - `scripts/search_local.py` — 本地检索（卡片层 + 原文层）
  - `references/knowledge-card-schema.md` — 造卡规范（主用）
  - `references/knowledge-card-schema-full.md` — 完整字段表参考（手工整理时用）
  - `references/platform-setup.md` — WorkBuddy / 豆包接入与定时注册
  - `tests/test_anchor_check.py` — 锚点体检测试
- 所有脚本只依赖 Python 3 标准库，Windows / Linux 通用。

## 第一部分 · 对话导出（原 conversation-export）

### 何时单独导出

- 用户要导出某段对话为可读文件（"导出这个会话""把聊天记录存成 Markdown"）
- 用户要"留底""存档""找回细节"——落盘只有摘要、找不到原文时
- 知识库管线的第 1 步：先把原始对话导出，再盘点/切块/造卡/入库

### 运行方式

```bash
# 方式 A：豆包/WorkBuddy 本地存档（assignment.md + trajectory.jsonl）
python <skill>/scripts/export_conversation.py --session-dir <会话目录> --out-dir <输出目录> [--name <显示名>]

# 方式 B：通用消息文件（WorkBuddy conversation-exporter 导出的 JSON、DeepSeek Harness 自建 JSONL）
python <skill>/scripts/export_conversation.py --input-json <消息.json/.jsonl> --out-dir <输出目录> [--name <显示名>]

# 方式 C：同时导出结构化 JSON（--format json/all）
python <skill>/scripts/export_conversation.py --session-dir <会话目录> --format all --out-dir <输出目录>
```

- `--session-dir`：传含 `assignment.md` + `trajectory.jsonl` 的 system 目录，或 `.sessions\<会话ID>` 根目录（自动查找）。豆包桌面端典型位置：`C:\Users\<用户>\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.sessions\<会话ID>\agents\<agent_id>\system\`。
- `--input-json`：JSON 数组或 JSONL，字段 `role`/`content`，可选 `ts_raw`/`timestamp`/`time`/`created_at`/`tool_calls`。存量 WorkBuddy 会话、自研模型会话都走这一入口。
- `--out-dir`：输出目录（默认当前目录）；`--name`：显示名；`--format`：`md`（默认）/ `json` / `all`。

产出（`<out-dir>/会话导出_<name>/`）：
- `会话完整对话记录_<name>.md` — 全部消息逐字、按天分节、工具调用折叠为摘要行，头部含导出统计
- `会话_<YYYY-MM-DD>_<name>.md` — 每天一个分章文件
- `会话消息_<name>.json` — `--format json/all` 时产出，结构化消息数组

### 标准对话 Markdown 格式（全平台统一，豆包必读）

**方式 D：豆包网页/桌面端 DOM 逐条导出不走脚本**。大量历史会话以 `<会话ID>_<标题>.md` 形式逐条抓下，格式形如：

```markdown
# 标题
> 会话 ID：38420200761199362
> 来源：豆包网页版会话正文（DOM 逐条抓取）
> 说明：正文逐字保留；时间戳仅在有 datetime 时给出，缺失行沿用上一行时间。
# 2026-04-08
### 👤 你 · 04-08 00:00
我需要能下载的ppt
### 🤖 我 · 04-08 00:00
……
```

这类文件**已经是标准对话 Markdown**，不要（也不应该）再跑 `export_conversation.py` 重排版，直接投递进 `新对话/` 即可。实测 245 个会话走的就是这条通道。

统一契约：头部含 `# 标题` / `> 会话 ID：\d+`，正文为 `### 👤 你 · MM-DD HH:MM` 与 `### 🤖 我 · MM-DD HH:MM` 交替的消息块。**豆包官方 CLI 导出也必须先转成这个格式**（见第一部分第 1 步的豆包 CLI 流程）。

### 对齐原理与坑（脚本已处理，无需手动干预）

- **时间戳来源**：`assignment.md` 的 `## [UTC时间] 需求` 块；`trajectory.jsonl` 行号即时间序但无时间字段
- **必须过滤**：assignment 中混有 `<system-reminder>` 注入块和空块，不是用户消息
- **补录机制**：assignment 可能比 trajectory 多若干真实用户消息，脚本自动补录到完整版开头和对应分章
- **时间戳对齐**：用户消息按内容双指针匹配 assignment；助手消息沿用上一条用户消息时间
- **工具调用**：只留一行摘要（工具名 + 参数截断），正文逐字保留；`tool_calls[].function.arguments` 可能是 dict，脚本已处理

### 历史存量归集

```bash
python <skill>/scripts/collect_inbox.py --inbox <收件箱> --blocks-json <库>/blocks.json --list-only
python <skill>/scripts/collect_inbox.py --inbox <收件箱> --blocks-json <库>/blocks.json --out <归一目录> --report <归集清单.md>
python <skill>/scripts/collect_inbox.py --selftest
```

- 只读源文件，不移动/不改名/不删除；只有 `--out` 与 `--report` 指定处会写入。
- 格式识别：`dom_md` / `standard_md` / `chat_json` / `qa_md` / `wb_jsonl` / `doc`。JSONL 轨迹、资料文档**不自动归一**——猜错格式会污染原始材料，需人工确认或走专用通道。
- 去重基准是 `--blocks-json` 里全部 `### 👤` 用户消息的 SHA1 指纹（去空白后取前 16 位）；单文件重合 ≥70% 判「已入库·重复」。**粗筛不等于未入库**——原文块切分可能截断正文，对不上不等于没入库，以主库块清单为准。
- 幂等键 `ARC_<路径hash>_<内容hash>_`：同一路径同一内容重跑不产生第二份归一结果。

### 时间戳可信度（别造事实）

豆包 DOM 导出写明「时间戳仅在有 datetime 时给出，缺失行沿用上一行时间」。**绝不推断补时间**：

| 级别 | 判定 | 能不能当硬事实 |
|---|---|---|
| **A 硬时刻** | 非 `00:00` 且相对上一条变化 | 可以 |
| **B 沿用值** | 非 `00:00` 但与上一条完全相同 | **不能**，只作排序参考 |
| **C 占位值** | `00:00`（优先判定，即使与上一条相同也算 C） | **不能** |

日期来自导出文件的 `# YYYY-MM-DD` 分章，可信度高于时刻。实测把沿用值误判成 A 会凭空多出 90 个「硬时刻」。

### 导出验证

1. 完整版头部含会话 ID/时间戳说明，首条用户消息无遗漏
2. 抽查中段：时间戳为北京时间（UTC+8）、对话上下文连贯、工具调用是 `<details>` 折叠块
3. 分章版与完整版对应天内容一致
4. `--format json` 输出可被 `json.load` 解析，消息数与完整版一致
5. 归集器 `--selftest` 全绿；`--list-only` 前后目录文件数不变；归一产物里 `### 👤`/`### 🤖` 消息头数与源文件一致

### 导出已知坑（真机实测踩过）

- **严格消息头正则**：DOM 正文混着 `### 1.1 车型概况` 之类小标题。消息识别必须是 `^### ([👤🤖]) .*?(\d{2}-\d{2} \d{2}:\d{2})`，只判 `### ` 或只判角色图标都会误判，实测 245 会话曾因此出错。
- **CRLF / LF 混用**：会让消息标题正则与 SHA1 指纹双重失效，读进来先统一 `\n`。
- **编码**：`utf-8-sig` → `utf-8` → `gb18030` 依次降级，别硬读 `encoding='utf-8'`。
- 块 ID 常带 `ARC_<hash>_` 前缀，且 `session_id` 可能为 `None`，会话 ID 藏在 `session` / `source_file` 字段里；按前缀或字段名硬假设会漏块。

## 第二部分 · 分层设计（为什么三轨）

行业实践（RAG 个人对话库）：检索质量 = 切块质量 × 混合表示（总结+原文）。三层各司其职，细节永不丢：

| 层 | 产物 | 作用 |
|---|---|---|
| 原文层 | blocks/（回合块，逐字） | 细节本体，检索召回原文 |
| 总结层 | 卡片（summary/key_points） | 提高命中、给人快速概览 |
| 索引层 | 卡片 source.block_id | 卡片→原文块锚点，一键可达 |

## 第三部分 · 定时任务完整入库（原 dialogue-to-kb 主流程）

一个平台的定时任务，唤醒该平台的 AI 加载本 Skill 后，按下述 5 步执行。任一步失败即停，不推进游标。平台接入与定时注册细节见 `references/platform-setup.md`。

### 第 1 步：导出本平台新对话

把本平台「上次游标之后的新对话」导成标准对话 Markdown，扔进主库的 `新对话/` 收件箱。怎么导是各平台自己的事，产物格式统一即可：

- **WorkBuddy**：`python <kb>/增量通道/wb_export.py --session <会话.jsonl>`，或让 `sync_sources.py` 的 `wb_jsonl` 适配器自动做。
- **豆包（首选，2026-11 起）**：走官方 CLI，覆盖手机/云端开启、本机没有 `.sessions` 存档的会话。
  1. `doubao --list --json --all` 取 `session_id / title / updated_at`（`has_more` 为真时用 `--cursor` 续页），与 `备份/cli_export_state.json` 比对，只处理新会话或 `updated_at` 更晚的；
  2. `doubao --export <session_id>` 导出 `[{query,response}]`（无时间字段，属官方固定格式）；
  3. 转标准 md：`python <kb>/工具/cli_export_to_md.py --json <导出json> --id <id> --title <标题> --end "<updated_at 的 MM-DD HH:MM>" --out <kb>/对话来源/豆包导出`；
  4. 成功后把 `session_id / content_hash / updated_at / exported_at` 写回 `备份/cli_export_state.json`，保证重复跑不重复导出。
- **豆包网页/桌面端（备用）**：DOM 逐条导出的 `会话_*.md` 已是标准格式（见本 Skill 第一部分「方式 D」），直接投递；仅在 CLI 结构性失效时用。
- **其他平台**：用本 Skill 的 `export_conversation.py --input-json` 转成统一 md。
- 投递后仍可调 `python <kb>/脚本/sync_sources.py --dry-run` 预检、`python <kb>/脚本/sync_sources.py` 把 `对话来源/` 里的 md 复制进 `新对话/` 并增量入库（含去重与游标）。2026-12-07 起主库脚本统一归拢到 `<kb>/脚本/` 子目录，调用时须带该前缀。

> **豆包时间口径（A 方案）**：CLI 导出不含任何时间字段；标准 md 的末条消息用 `--list --json` 的 `updated_at`（真实发送时刻），其余以末条为锚、每 2 分钟往前**推定**，标题必须标「真实·末条」/「推定」，推定值不得当硬事实写进卡片。

### 第 2 步：切原文块

```bash
python <skill>/scripts/ingest_dialogue.py --kb <kb根> prepare
```

`prepare` 盘点 `新对话/`，把可归一的 md 切成原文块、幂等并入 `整理/blocks.json`，并在 `存量汇总/待造卡清单.md` 列出本轮**新块**的 `block_id` 与逐字原文路径。**此步只动原文块层，不碰 cards.json。**

手工整理单份对话时，也可用 `scripts/survey_conversation.py` 盘点 + `scripts/chunk_conversation.py` 切块，走第二部分的分层管线。

### 第 3 步：AI 读原文、过造卡闸、造卡（核心，脚本不代劳）

**默认不造卡（2026-12-26 起）**。读完一个会话，默认结论是「这轮不造」——要造卡，得逐张把下面三问答出来，答卷写进 `新对话\gate_<平台>.json`。读过的每个会话都要在答卷里落一条（造卡 / 不造卡 + 一句 why）；判「不造卡」的顺手 `session_queue.py --skip`，下轮才不会又被捞出来。

为什么要翻这个默认：12 月产卡 1232 张（≈47 张/天）、96.8% 的 confidence 是默认值 `confirmed`——「读完就得产出几张」一旦成默认动作，卡片就退化成会话摘要。

#### 3.1 取会话：会话级队列（`card_queue.py` 已废止，别再调）

```bash
python <kb>/工具/session_queue.py --sync
python <kb>/工具/session_queue.py --take                 # 生成 备份\阅读包.md（默认 12 万字预算，整篇铺开）
python <kb>/工具/session_queue.py --skip <会话名> --reason "纯过程记录"
```

- **整篇通读，不挑代表块**：全库会话字数中位数只有 1.2 万字，截断会丢掉中间的推导和口径变化。
- 同一会话的多条结论合并成 1~3 张卡，不要一块一卡。阅读包头部写的「建议 N 张」是上限，不是指标。
- **不要**从 `存量汇总/待造卡清单.md` 里挑块：那只是「最近一次导入」的快照，每轮重写，旧账会消失，看不出真实积压。

#### 3.2 造卡三问（每张新卡逐条作答）

| 问 | 答卷字段 | 算过 | 不过怎么办 |
|---|---|---|---|
| 1 谁会问 | `q1_ask` | 一句真实人话问句（≥8 字，不许是标题复述） | 写不出来 = 没人用 → 不造 |
| 2 结论还是过程 | `q2_kind` | 只能填 `结论` | 填 `过程` → 留原文层（原文本来就能全文/语义检索） |
| 3 它怎么死 | `q3_lifetime` | 什么条件下失效 / 被什么推翻；写「长期有效」要给理由 | 答不出 = 没想清 → 不造，或回去把原文读清 |

「库里有没有类似的」不在三问里，归第 3.5 步 `conflict_check.py --gate`。三问管**值不值得造**，预检管**造了会不会重复**。

答卷骨架（`python 工具\card_gate.py --template` 直接打出来照抄）：

```json
{
  "platform": "doubao",
  "date": "2026-12-26",
  "sessions": [
    {"session_id": "38461650938659842",
     "file": "会话完整对话记录_38461650938659842_解决远程提权确认不便问题.md",
     "decision": "造卡", "why": "一句话：这个会话定下了什么",
     "rejected": ["只讨论没定案的：……（留原文，不造）"],
     "cards": [{"title": "与 cards_<平台>.json 里一字不差",
                "q1_ask": "……", "q2_kind": "结论", "q3_lifetime": "……"}]},
    {"session_id": "38460907176243714", "decision": "不造卡", "why": "纯选品比价，无定案"}
  ]
}
```

#### 3.3 过闸

```bash
python "<库根>/工具/card_gate.py" --cards <cards_<平台>.json路径>      # 默认读同目录 gate_<平台>.json
```

退出码 2（commit 别跑）：没答卷 / 缺哪一问 / 填占位词（无·略·待补…）/ 问 1 抄标题 / 问 2 填了过程 / 卡片所在会话没登记或登记成「不造卡」/ 判了不造卡却没写 why。
退出码 0：打印本轮「读几个会话、造几张、不造几个、弃选几条」，也就是本轮的造卡率。

#### 3.4 写卡（`cards_<平台>.json`）

按 `references/knowledge-card-schema.md` 提炼，写成 `cards_<平台>.json`（WorkBuddy→`cards_workbuddy.json`，豆包→`cards_doubao.json`），放在 `新对话/`。

**不要用通用名 `cards.json`**：两个平台各写各的文件，通用名会让后跑的覆盖先跑的，卡片直接丢。

提炼要点：
- 只提炼有长期价值的：定案、结论、偏好、方案、调研结果；流水账/客套/过程争吵不造卡（三问就是帮这条落地）。
- 按主题分组，不按时间线；同一话题多条结论合并成一张。
- `memory_type`：decision / learning / preference / fact / context；`confidence`：confirmed / draft / disputed（**是状态机不是打分**）。
- `source.block_id` 填本轮真实存在的块 ID；跨多块时其余 ID 放进 `source.related_blocks`。
- `related_blocks` 只记「结论从哪几段话抽出来的」，**不追覆盖率，空着是常态**（全库 8.7%）。别事后用相似度或实体命中反推补，判不准——实测前几名全是「豆包 / Markdown」这类泛词块和同段原文的重复副本。要顺藤摸瓜找同一次对话的其他结论，用 `视图\会话索引.md`。
- summary ≥30 字写全背景；剔除 API key / token 明文。
- `card_id` **留空或省略**，脚本统一分配。**绝不要手填自定义 ID**，否则尾号冲突会让「卡片 ID 连续且唯一」验收失败。
- 完整字段表与 AnythingLLM 等三轨说明见 `references/knowledge-card-schema-full.md`。

### 第 3.5 步：入库冲突预检（commit 前必过）

```bash
python "<库根>/工具/conflict_check.py" --cards <cards_<平台>.json路径> --gate
```

对每张新卡查库里讲同一批东西的旧卡，判 `重复 / 冲突 / 细化 / 无关` 四档：

| 判定 | 怎么处置 |
|---|---|
| 重复 | **别新增**。但先读旧卡正文核对——确属同一条才 `superseded_by` 作废旧卡，**不要照提示直接按 title 覆盖** |
| 冲突 | 同一件事的新结论：改旧卡，旧卡 `status: superseded` + `superseded_by: 新卡号` |
| 细化 | 新增，新卡 `relations: ["细化:旧卡号"]` |
| 无关 | 新增，**不建关系**（弱相关不写边） |

**闸门分两档**：只有高置信（标题相似 ≥0.8 或正文相似 ≥0.85）的重复/冲突才退出码 2 硬拦；中等置信只打 `[WARN]`、退出码 0，提示人工先读旧卡。

**「重复」必须当线索看，不能当结论**：共享实体只说明"讲同一批东西"，同一台机器上可以有一百件不相干的事。2026-12-26 实测过误报：两句小说章节卡只共享 `["柏渊","陆一舟"]` 两个角色名、实体重合度就 1.0，被判重复——照提示覆盖会毁掉整章卡。判据是「标题或正文的相似证据」，实体重合只用来召回候选。

关系词只有五种：`依赖 / 细化 / 更正 / 冲突 / 取代`，语义是"从本卡看对方"，且**一条边只写在后出现的那张卡上**。整卡作废用 `superseded_by` 字段而不是边。`同组` 已废弃——同一主题由组和桶表达，不必再补边。详见 `references/knowledge-card-schema.md`。

判不准就不建关系——宁缺毋滥。

### 第 4 步：校验 + 合并 + 重建 + 验收（一条命令）

```bash
python <skill>/scripts/ingest_dialogue.py --kb <kb根> commit --cards <cards_<平台>.json路径> --platform <平台名>
```

`commit` 依次做：schema 校验 → 锚体检体（block_id 命中主库）→ 卡片幂等并入 `整理/cards.json` → 调 `rebuild.py` 重建三轨（末尾会顺带刷新五个派生视图：组视图 / 组索引 / 体检报告 / 会话索引 / 专题状态）→ 调 `验收自检.py` → 重封源头基线 → 补 skim 状态段 → 写 `存量汇总/对话入库台账.md`。任何一步失败即中止，cards.json 不写入主库。手工改完卡要单独刷视图就用 `工具\refresh_views.py`；`视图/专题状态.md` 里出现 `stale` 说明这轮改动推翻或修正了某篇专题引用过的卡，要去把专题正文核一遍再跑 `工具\topic_check.py --verify <名字>`。

手工入库或迁移时可用 `scripts/validate_cards.py --input cards.json --blocks-json blocks.json --strict`（校验器已内置，锚点体检自动回查硬实体）+ `scripts/ingest_cards.py`。`--db` 模式必须补跑 `scripts/build_block_fts.py --blocks-json <库>/blocks.json --db <库>/knowledge.db`，否则「全文检索」只覆盖卡片层，未建卡的会话是检索黑洞。固定顺序：`validate → ingest → build_block_fts → 追加章节摘要 → 生成总览`（ingest 每次重建 `blocks_chapter_index.md`，章节摘要必须在它之后写）。

### 第 5 步：确认

`commit` 输出 `新增 X 张卡 / 更新 Y 张 / 块 Z` 即为本轮入库结果。至此新对话的原文块与卡片都进入主库，全文/语义/导航三轨可检索。

## 第四部分 · 幂等与安全

- 块：沿用 `增量入库.py` 的 `INC_` 前缀 + 内容 hash，同对话重跑先移除同前缀旧块再追加，ID 稳定。
- 卡：以 `title` 归一化为键；同标题已存在则**覆盖更新**（不新增重复卡），新卡分配 `KB-` 前缀 ID。
- 写盘一律「备份 → 临时文件 → 原子替换」；重建失败可 `snapshot.py --restore latest --force` 回滚。
- commit 全程在锁文件保护下进行，两个平台同时定时触发不会互相踩踏。
- 两个平台的定时器错开时间（WorkBuddy 22:30、豆包 23:00），避免排队。

## 第五部分 · 三轨后端与检索

- **本地 JSON 库**：随时可建，适合先跑通流程、攒卡片。
- **SQLite FTS5 副本**（`--db`）：本地全文检索，零依赖；`ingest_cards.py --db` 只建卡片表，原文块必须补跑 `build_block_fts.py`。
- **本地检索** `scripts/search_local.py`：trigram 分词（中文 3 字及以上子串、英文/数字 ≥3 字符），**2 字及以下中文短词自动降级 `LIKE`**；多词 AND。FTS 表达式遇特殊字符解析失败时同样回退 LIKE。一次返回卡片层与原文块层命中及对应 md 路径。FTS5 trigram 对 2 字词**静默 0 命中、不报错**，别把「0 命中」读成「库里没有」。
- **AnythingLLM + ChromaDB**（主规划 §6 目标形态）：台式机装好后填 `--anythingllm-url` 即切，卡片/块文本格式不变。
- **互操作**：入库自动产 `export.jsonl`，可迁移到 MyChatArchive/kg-memory-mcp 等外部工具。
- 校验器只把《书名》、反引号代码、ASCII 复合词、独立数字当强实体；给卡片标题加中文书名号但原文无此词会造成误报。

## 已知边界（如实口径）

- 豆包 DOM 导出时间戳有 A 硬时刻 / B 沿用 / C 占位三级，B/C 不可当硬事实；卡片里不要把沿用时刻写成确定结论。
- 指纹重合 ≥70% 的对话判「已入库·重复」跳过；粗筛不等于未入库，以主库块清单为准。
- 新块暂无卡片的，列进 `存量汇总/增量待提炼清单.md`，下次定时或直接补卡。
- 定时任务需要各平台自己注册（WorkBuddy 自动化 / Windows 计划任务），本 Skill 只负责被触发后怎么跑；注册脚本见 `references/platform-setup.md`。
- 卡片内容由 Agent 从对话提炼，属于解释性产物；涉及定案类结论应带 confidence 标注。

## 自测与验证

```bash
python <skill>/scripts/ingest_dialogue.py --selftest     # 5 项隔离副本端到端，零写入主库
python <skill>/scripts/collect_inbox.py --selftest       # 归集器 CRLF/严格正则/幂等/去重
python <kb>/验收自检.py                                   # 主库 23 项
```

commit 后看 `存量汇总/对话入库台账.md` 有本平台记录、`知识库总览.md` 卡片数增加，即接入成功。

# 平台接入说明（加载 + 定时任务）

本 Skill **自包含**：导出格式、切块、造卡规范、校验器、合并器全在本目录内，**两个平台加载同一份即可，不依赖任何其他 skill**。WorkBuddy 和豆包共用同一个主库目录——知识库是中心，平台只是 producer。差异只在两点：**怎么导出本平台对话**，以及**在哪个平台注册定时器**。造卡与入库的 SOP 完全一致。

## 通用前提（两个平台都要）

- 本机有 Python 3（脚本只用标准库）。
- 主库目录可达，通过环境变量 `KB_ROOT` 指向它，或每次传 `--kb`。
- Skill 目录：`~/.workbuddy/skills/dialogue-to-kb/`（WorkBuddy）；豆包加载同一目录的 `SKILL.md`、`references/`、`scripts/`。

## WorkBuddy 接入

**加载 Skill**：本目录已在 WorkBuddy 技能目录，重启会话后自动可加载。触发词见 SKILL.md 的 description（导出对话 / 整理知识库 / 把对话入库 / 知识库同步 等）。

**注册定时任务**：用 WorkBuddy 的自动化能力（对话里说「每天 22:30 把今天的对话入库」），触发词写入自动化 prompt：

```
加载 dialogue-to-kb Skill，跑一次完整对话入库：
1) 用 sync_sources.py 采集本平台新对话到 新对话/；
2) ingest_dialogue.py prepare；
3) 读 待造卡清单 逐块造卡写 cards_workbuddy.json；
4) ingest_dialogue.py commit --cards <路径>/cards_workbuddy.json --platform workbuddy。
（豆包侧备好的 cards_doubao.json 存在时，再补一次 commit，署名 doubao）
```

也可用 Windows 计划任务直接跑采集脚本（造卡仍需 AI 介入，纯脚本定时任务只能入原文块）。见主库 `安装计划任务.bat`。

## 豆包接入

豆包桌面端在本机运行、能读写本机文件时，接入分两件事：

**1) 导出本平台对话**：在豆包里让它把新对话按 DOM 格式导出到主库 `对话来源/豆包导出/`。标准格式见**本 Skill 的 SKILL.md「第一部分 · 对话导出」→「标准对话 Markdown 格式」章节**（含完整示例）；网页版 DOM 逐条导出的 `会话_*.md` 已是该格式，直接投递，不要重排。豆包官方 CLI 导出（手机/云端会话）按 SKILL.md「第 1 步」的四步流程转 md。

**2) 加载 SOP + 定时**：把本目录的 `SKILL.md`、`references/`、`scripts/` 作为豆包的自定义技能/知识文件加载，或用一条自定义指令固定住核心流程：

```
你是家庭知识库的豆包 producer。每次触发时：
1) 把本平台自上次以来的新对话导出成标准对话 md，放进 <KB_ROOT>/新对话/；
2) 运行 python <skill>/scripts/ingest_dialogue.py --kb <KB_ROOT> prepare；
3) 先 python <KB_ROOT>/工具/session_queue.py --sync 重算会话队列，再 --take 生成 备份\阅读包.md，整篇通读；默认不造卡，要造的每张卡先在 新对话\gate_<平台>.json 里答完三问（q1_ask / q2_kind=结论 / q3_lifetime），跑 python <KB_ROOT>/工具/card_gate.py --cards <KB_ROOT>/新对话/cards_doubao.json 过闸（退出码 2 就停）；读过的会话判不造卡的用 session_queue.py --skip 记一句 why；按 references/knowledge-card-schema.md 写 cards_doubao.json；再造 python <KB_ROOT>/工具/conflict_check.py --cards <KB_ROOT>/新对话/cards_doubao.json --gate；
4) 运行 python <skill>/scripts/ingest_dialogue.py --kb <KB_ROOT> commit --cards <KB_ROOT>/新对话/cards_doubao.json --platform doubao；
5) 报告本轮新增/更新卡片数，以及造卡闸的「读几个会话 / 造几张 / 不造几个」。
```

在豆包的定时任务/自动化里设每天固定时间触发这条指令即可。若豆包无法在本地跑命令，退一步：豆包只负责导出 md + 写 cards_doubao.json 文本，由本机 WorkBuddy 的定时任务统一执行 prepare/commit——两个平台的卡仍由各自 AI 提炼，只是执行器合一。

## 两个平台同时跑的安全

- `ingest_dialogue.py` 用 `备份/.dialogue_to_kb.lock` 文件锁串行化；一个在跑时另一个会提示稍后重试。
- 块、卡都幂等：同一对话/同标题重复入库不产生副本，只覆盖更新。
- 建议两个平台的定时器错开时间（如 WorkBuddy 22:30、豆包 23:00），避免排队。
- 两个平台各写各的卡文件（`cards_workbuddy.json` / `cards_doubao.json`），不要写通用名 `cards.json`。

## 验证接入成功

```bash
python <skill>/scripts/ingest_dialogue.py --selftest        # 5 项自测全绿
python <skill>/scripts/collect_inbox.py --selftest          # 归集器自测
python <skill>/scripts/ingest_dialogue.py --kb <KB_ROOT> prepare   # 能列待造卡清单
python <kb>/验收自检.py                                     # 23 项全过
```

commit 后看 `存量汇总/对话入库台账.md` 有本平台记录、`知识库总览.md` 卡片数增加，即接入成功。

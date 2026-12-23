---
name: family-kb
description: 回答涉及既往决策、项目定案、设备参数、家庭自动化、脚本路径、时间线这类「以前聊过的事」之前，先检索本机「家庭知识库」再作答，并按卡片 ID 标注出处。用户提到知识库、之前定过什么、我们讨论过、某项目的结论，或问题答案本身依赖历史对话时使用。只读，不写库。
user-invocable: true
---

# 家庭知识库：答前先检索

库里存的是用户过去全部对话的定案级结论（约 1700 张结论卡 + 2.2 万个原文块）。凡答案「在他以前的对话里」，先查库再答，不要凭印象复述。

## 0. 先定位库根

按顺序试，第一个存在的就是 `KB_ROOT`：

1. 环境变量 `KB_ROOT`
2. `~/Desktop/家庭知识库`（Windows 即 `C:\Users\<用户名>\Desktop\家庭知识库`）
3. `~/OneDrive/Desktop/家庭知识库`（历史位置，可能已不存在）

PowerShell 探测：

```powershell
$kb = if ($env:KB_ROOT) { $env:KB_ROOT } elseif (Test-Path "$env:USERPROFILE\Desktop\家庭知识库\脚本\search.py") { "$env:USERPROFILE\Desktop\家庭知识库" } else { "$env:USERPROFILE\OneDrive\Desktop\家庭知识库" }
Test-Path "$kb\脚本\search.py"
```

bash 探测：

```bash
for d in "${KB_ROOT:-}" "$HOME/Desktop/家庭知识库" "$HOME/OneDrive/Desktop/家庭知识库"; do
  [ -n "$d" ] && [ -f "$d/脚本/search.py" ] && { echo "KB_ROOT=$d"; break; }
done
```

三处都不存在，就直接说「没找到知识库，请指一下路径」，不要猜路径硬扫。

## 1. 什么时候必须查

命中任一即查：

- 问既往结论：「之前定的是哪个」「这个方案最后怎么定的」「我们讨论过…吗」
- 问项目或作品细节：具体项目名、剧集名、设备型号、脚本名、机器名
- 问具体参数、编号、卡号、路径、时间线、版本号
- 用户说「查一下知识库」「库里有没有」

不必查：通用知识、纯工具操作、明显与个人历史无关的即时问题。

## 2. 怎么查

**优先走 HTTP**（检索服务通常常驻 8765，查询会自动落 `日志\query_log.jsonl`）：

```
GET http://127.0.0.1:8765/api/search?q=<关键词>&scope=all&limit=5
GET http://127.0.0.1:8765/api/card?id=<卡片ID>
GET http://127.0.0.1:8765/api/block?id=<块ID>
GET http://127.0.0.1:8765/api/stat
```

注意：这些接口都是 **GET**，用 POST 会返回 501。中文关键词要 URL 编码。

**服务没起或需要确定性输出时，直接调脚本**：

```powershell
python "$kb\脚本\search.py" "查询词" --limit 5 --json
```

- `--scope cards` 只看结论卡，`--scope blocks` 只看原文逐字，默认两边都给
- `--no-semantic` 只走关键词；`--semantic-only` 只走语义（用于措辞不同时的召回对比）
- 结果空或明显跑偏：换同义词、项目代号、英文名再查一次再下结论

## 3. 答案怎么写

1. 先给结论再给依据；结论来自哪张卡就标哪张，形如 `KB-2026-11-05-275`，需要时补 `知识库/KB-2026-11-05-275.md`
2. 卡片状态照实说：`disputed`（口径冲突未裁决）、`draft`（带未拍板项）、`superseded`（已被推翻）——不能把 disputed 当定案讲
3. 库里没有就直说「库里没有这条」，再给相邻命中或建议补卡；**不许拿相近卡片凑答案**
4. 同一话题库里有多张卡且口径冲突时，把冲突摆出来让用户裁决，不要自己挑一张当结论

## 4. 服务未启动怎么报

连接失败（拒绝连接、超时）说明「检索服务未启动」，并给启动命令：

```powershell
python "$kb\脚本\ensure_service.py" --start
```

排查用 `--status`，停用 `--stop`。**不要把服务故障说成「查无此项」**。

## 5. 边界

- 只读：不写卡、不改库、不跑 rebuild。要入库走 `dialogue-to-kb`（写侧 skill）的 commit 流程
- 不把整段原文倒给用户：默认给摘要级结论，用户要逐字原文再展开
- 检索结果只用于回答用户本人，不外传、不联网上传

## 6. 给支持 MCP 的宿主（可选）

宿主若支持挂 stdio MCP，可直接把 `脚本\mcp_server.py` 挂成服务，得到 5 个只读工具
`kb_search / kb_get_card / kb_get_block / kb_cite / kb_status`，效果等价于上面的 HTTP 接口。
配置片段：`python "$kb\脚本\mcp_server.py" --config`。

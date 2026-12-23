# alumni-status-trace

用公开信息核查一批人（同学、校友、前同事）毕业或离职后的现状——现在在哪个单位、什么岗位、什么城市，每条结论配一个能点开的出处。

输入一份姓名名单，输出一份 Markdown / Word 报告：总览表 + 逐人明细（现状、学历表、工作履历表、职业资格与证书、出处）。

## 两条铁律

1. **姓名必须和单位（或年份）同时出现才算命中**，只有姓名相同的搜索结果一律当同名他人。
2. **查不到就写查不到**，不拿弱线索凑结论。

其余规则见 [`SKILL.md`](skills/alumni-status-trace/SKILL.md)，判定与消歧细则见 [`references/evidence-rules.md`](skills/alumni-status-trace/references/evidence-rules.md)。

## 快速开始

### 1. 在 Claude Code 里装（插件市场）

```
/plugin marketplace add hhcx-ai/alumni-status-trace
/plugin install alumni-status-trace
```

装完直接说：

> 用 alumni-status-trace 查这批人的去向：`名单.xlsx`

### 2. 其他 Agent：手动放目录

这个仓库同时是一个标准 skill，把其中的 `skills/alumni-status-trace/` 整个目录放进所用 Agent 的 skills 目录即可，例如：

```bash
git clone https://github.com/hhcx-ai/alumni-status-trace.git /tmp/ast
cp -r /tmp/ast/skills/alumni-status-trace ~/.claude/skills/alumni-status-trace
```

（豆包同理，放到其 `user_skills/` 目录下。）

Skill 会先向你索取线索（旧通讯录、班级群导出、你记得的单位和城市），再按信源可靠性逐批检索，最后出报告。

### 3. 直接跑脚本出报告

```bash
pip install -r requirements.txt

python3 skills/alumni-status-trace/scripts/build_report.py \
    skills/alumni-status-trace/examples/people.sample.json \
    -o 报告.md --docx 报告.docx
```

`people.sample.json` 是脱敏虚构样例，三个人的档案覆盖了「在 / 查不到 / 只有弱线索」三种写法，改它比从空文件写快。

### 4. 从零做一次核查

按 `SKILL.md` 的六步走：确认输入 → 建档案 JSON → 按信源可靠性检索 → 判定与消歧 → 出稿 → 自检。

## 目录结构

```
.claude-plugin/
  marketplace.json          插件市场清单（供 /plugin marketplace add 读取）
  plugin.json               插件元信息
skills/alumni-status-trace/
  SKILL.md                  主流程：输入、检索、判定、出稿、自检、不要做的事
  references/
    sources.md              信源清单：七类入口、检索式、判据、坑（可按行业自行扩展）
    evidence-rules.md       消歧规则：硬锚点、渠道分档、11 类常见误判
    report-format.md        档案 JSON 字段定义 + 报告模板 + 合并去重规则
    input-prep.md           可选输入的准备：群聊导出、邮箱旧档、通讯录、多源名单合并
  scripts/
    build_report.py         JSON → Markdown / docx（支持图片转 JPEG 后插入）
  examples/
    people.sample.json      脱敏虚构样例
```

## 报告长什么样

```markdown
## 二、38 人总览

| 姓名 | 现状 | 依据 |
| --- | --- | --- |
| 张一 | 在某石化公司任工艺工程师，常驻某市。 | 单位官网团队页 + 2024 年职称公示 |

## 三、逐人明细

### 张一

现状：在某石化公司任工艺工程师，常驻某市。

**学历**　最高学历：硕士研究生（未见博士阶段公开记录）

| 起止 | 学校 | 专业／院系 | 学历学位 | 备注 |
| --- | --- | --- | --- | --- |
| 2009.09–2013.06 | 某大学 | 化学工程与工艺 | 本科／学士 | 毕设：某催化剂的制备与表征 |
| 2013.09–2016.06 | 某大学 | 化学工程 | 硕士研究生 | 导师：某某 |

**工作履历**

| 起止 | 单位 | 部门／岗位 | 负责内容 |
| --- | --- | --- | --- |
| 2021.03–至今 | 某研究院 | 某研究室 高级工程师 | 某中试装置建设与运行 |
```

## 依赖

- Python 3.9+
- `python-docx`（出 docx 用，缺失时只出 Markdown）
- `Pillow`（把 WEBP 等转成 JPEG 再插入，否则会被 python-docx 静默丢掉）

## 边界与伦理

- 只处理**公开可查**的信息：单位官网、政府与行业公示、署名论文与专利、企业工商、公开报道。
- 不碰需要登录他人账号才能看的内容、付费人物库、社交平台私密动态；不拿招聘网站找普通人简历。
- 报告里不写身份证号、不写完整手机号（必要时遮蔽中间四位）、不写住址与账号口令。
- 只为自己有正当理由了解的人做核查（同学、同事、公开名单）；结果用于骚扰、画像贩卖、催收等用途不在授权范围。

## 局限

- 中文姓名同名极多，没有出生年、单位、年份一类硬锚点时，只能给"疑似"。
- 一线运行岗、转行者、出国人员、自营个体户的公开痕迹很少，常落到"查不到"。
- 各站反爬与页面结构会变，链接失效是常态；信源清单是起点不是全集。

## 贡献

新增信源请按 `skills/alumni-status-trace/references/sources.md` 的格式补：**查什么 → 去哪查 → 检索式 → 判据 → 坑**，并写清它比现有信源强在哪。只增加"某种行业怎么查"也欢迎。

## 许可证

MIT，见 [`LICENSE`](LICENSE)。

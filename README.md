# agent-skills

用公开信息核查一批人（同学、校友、前同事）毕业或离职后的现状——现在在哪个单位、什么岗位、什么城市，每条结论配一个能点开的出处。

输入一份姓名名单，输出一份 Markdown / Word 报告：总览表 + 逐人明细（现状、学历表、工作履历表、职业资格与证书、出处）。

## 两条铁律

1. **姓名必须和单位（或年份）同时出现才算命中**，只有姓名相同的搜索结果一律当同名他人。
2. **查不到就写查不到**，不拿弱线索凑结论。

其余规则见 [`SKILL.md`](skills/alumni-status-trace/SKILL.md)，判定与消歧细则见 [`references/evidence-rules.md`](skills/alumni-status-trace/references/evidence-rules.md)。

## 快速开始

### 1. 安装

```bash
npx skills add hhcx-ai/agent-skills -g
```

自动识别本机装了哪些 agent（Claude Code、Cursor、Codex、Copilot 等 78 种），装到各自的 skills 目录。`-g` 为全局安装（所有项目通用），去掉则只装当前项目。

豆包不在支持列表内，用它的话把本仓库的 `skills/alumni-status-trace/` 目录复制进豆包的技能目录即可。

装完直接说：

> 用 alumni-status-trace 查这批人的去向：`名单.xlsx`

Skill 会先向你索取线索（旧通讯录、班级群导出、你记得的单位和城市），再按信源可靠性逐批检索，最后出报告。

### 2. 直接跑脚本出报告

```bash
pip install -r requirements.txt

python3 skills/alumni-status-trace/scripts/build_report.py \
    skills/alumni-status-trace/examples/people.sample.json \
    -o 报告.md --docx 报告.docx
```

`people.sample.json` 是脱敏虚构样例，三个人的档案覆盖了「在 / 查不到 / 只有弱线索」三种写法，改它比从空文件写快。

### 3. 从零做一次核查

按 `SKILL.md` 的六步走：确认输入 → 建档案 JSON → 按信源可靠性检索 → 判定与消歧 → 出稿 → 自检。

## 目录结构

```
.claude-plugin/
  marketplace.json          插件市场清单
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
skills/video-archiver/
  SKILL.md                  视频成片归档与全平台研判主流程
  references/               平台路线、下载卡点、全平台矩阵、坑位清单
  scripts/                  抖音/B站/小红书下载脚本、探针入口、环境自检、台账复核、后处理(ASR/抽帧)
skills/dialogue-to-kb/
  SKILL.md                  对话入库全流程 SOP：导出→切块→造卡→幂等合并→重建→验收
  references/               卡片 schema 规范、平台接入与定时注册
  scripts/                  导出、归集、切块、校验、合并、本地检索等标准库脚本
  tests/                    锚点体检测试
skills/sanjiang-weekly/
  SKILL.md                  起点三江推荐位 + 新书榜全量周度分析，合成单文件 HTML 周报
skills/letv-s40-air-l/
  SKILL.md                  乐视 S40 Air L 去广告、精简、ADB 常开、极简桌面替换
  references/               设备/分区、完整命令、踩坑救砖、桌面编译签名
  scripts/                  tvconfig 补丁、v1 平台签名
  assets/launcher/          极简桌面源码
home-assistant/huawei-smarthome/
  prod_2LIZ.py              达伦神灯 X30 Pro 适配器（非官方华为鸿蒙智联集成）
  README.md                 安装步骤、实体映射、实测结论与已知限制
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

## 另含：video-archiver

公开视频/短剧合集的成片采集、批量下载、校验归档与全平台可行性研判。已落地三条脚本路线：抖音（短链解析分享页取无水印直链、清单批量与台账）、B站（yt-dlp 多 P 合集、音画合并 mp4、ffprobe 校验）、小红书（短链展开解析取各档位直链、清单批量与台账）；另维护全平台矩阵与补充工具链、统一探针入口、环境自检、台账复核和后处理（ASR 转写、抽帧）工具。不处理付费 DRM/大会员/登录后不可见内容。

安装方式同 alumni：把 `skills/video-archiver/` 目录复制进所用 agent 的技能目录即可。

## 另含：dialogue-to-kb

对话入库全流程 SOP：把各平台会话导出成标准 Markdown → 切原文块 → AI 通读造卡 → 幂等合并 → 重建索引 → 验收。自包含，脚本只用 Python 3 标准库，WorkBuddy / 豆包 / 其他 agent 加载同一份即可成为知识库 producer。主库目录用环境变量 `KB_ROOT` 指定，不写死本机绝对路径。

## 另含：sanjiang-weekly

起点中文网「三江·网文新风」当期推荐位与新书榜的全量周度分析：抓约 17 本书的详情、作者背景与前三章免费正文逐本拆解，另做新书榜并重点筛新人作者，最后合成一份单文件 HTML 周报。含篇幅下限、榜单名次连续性校验、验证版先行等踩坑口径。

## 另含：letv-s40-air-l

老乐视 S40 Air L（S40AirL / H5000 / MStar 918 / Android 4.3）去 15 秒开机广告、精简预装、ADB 常开、用平台签名的极简桌面替换原桌面。原机是 **EUI 8.0.080S_0724（`V2202RCN02C080080B07241S`）**：没有可见 ADB 入口，147 按过一次但没查 5555、未完成验证；全部步骤只在 **EUI 6.0.069S（`V2202RCN02C060069B04231S`）** 上验证成功。包含实测脚本 `tvconfig_patch.py`（把 `/tvconfig/video.ts` 目录项改名为 `video.bk`）、`sign_apk_v1.py`（v1 平台签名 APK）、`apply_system_patch.py`（用已测试的 system 块补丁从原版 6.0.069S dump 生成精简镜像），以及极简桌面源码。完整步骤见 [`skills/letv-s40-air-l/SKILL.md`](skills/letv-s40-air-l/SKILL.md)。

## 另含：home-assistant

家里 Home Assistant（WSL2 / Docker，HA Container）的自制设备适配器。`home-assistant/huawei-smarthome/` 下是达伦阿拉丁神灯 X30 Pro（prod 2LIZ）的非官方华为鸿蒙智联集成适配器 `prod_2LIZ.py`，含实体映射、协议字段备忘与实测结论；依赖第三方插件 [duanyudan86/ha-huawei-smarthome](https://github.com/duanyudan86/ha-huawei-smarthome)，本目录只放自制适配器、不拷插件源码。

## 许可证

MIT，见 [`LICENSE`](LICENSE)。

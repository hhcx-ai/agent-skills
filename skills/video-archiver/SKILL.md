---
name: video-archiver
description: 公开视频/短剧合集的成片采集、批量下载、校验归档与全平台可行性研判。已落地脚本：抖音（aweme_id/短链解析分享页取无水印直链、清单批量下载与台账）、B站（yt-dlp 多 P 合集、音画合并 mp4、ffprobe 校验）、小红书（短链展开解析 SSR 取各档位直链、清单批量与台账）。另维护全平台矩阵与补充工具链（videodl/N_m3u8DL-RE/Streamlink/浏览器扩展等），并提供统一探针入口、环境自检、台账复核工具与共用库。YouTube/TikTok/微博/西瓜/快手/视频号/长视频付费站/短剧 App 各属哪条路线、用什么工具、卡点在哪、要什么凭证。适用于给定链接先判平台再选路线、排查下载卡点/风控/空壳/签名墙。不处理付费 DRM/大会员/登录后不可见内容，不做剧本拆解与剧情分析。
---

# 视频成片归档与全平台研判

三条已落地脚本路线（抖音 / B站 / 小红书）按来源选脚本；其他平台先查矩阵选路线，细节与卡点进对应 reference。另有统一探针入口、环境自检与台账复核工具（见末尾"工具脚本"）。

## 路线速选

| 来源 | 取流方式 | 脚本 | 关键限制 |
|---|---|---|---|
| 抖音（已知 id/短链） | 手机 UA 解析分享页内嵌 JSON → snssdk 直链 | `scripts/douyin_probe.py`、`scripts/douyin_batch.py` | 合集/主页清单免登录拿不到；直链多为 720p |
| B站合集 | yt-dlp 原生取流，多 P 用 `?p=` | `scripts/bili_download.ps1` | 匿名上限 1080P；搬运源画幅/清晰度参差 |
| 小红书 | 手机 UA 展开短链 → 解析 SSR 内嵌 JSON → xhscdn 各档位直链 | `scripts/xhs_probe.py`、`scripts/xhs_batch.py`（亦可 yt-dlp 直出） | 受限/私密/高清档才要 cookie；直链 sign/t 时效短；图集非视频 |
| 其他平台 | 先判类别再选路线（直链 / 专用解析器 / 嗅探抓包 / 加密不可碰） | 无专用脚本，走矩阵补充工具链 | 见 `references/platform-matrix.md` |

## 其他平台

拿到非抖音/B站链接，先翻 `references/platform-matrix.md` 的决策流程与总表：
- **A 类可直链**：小红书（已实测）、YouTube、TikTok、微博、西瓜、Vimeo 等，多数先试 yt-dlp，受限再补 cookie。
- **B 类专用解析器/嗅探**：快手先走 videodl 专用客户端或 downvid 解析器，失败转浏览器 CDP 嗅探；微信视频号走嗅探工具/PC 缓存还原/抓包。
- **C 类加密不可碰**：长视频付费站 DRM、红果/河马等加密短剧 App，第三方不主动采集。
- **补充工具链**：N_m3u8DL-RE/CLI 合并 m3u8/mpd，Streamlink 录直播，浏览器扩展 FetchV/Stream Recorder 抓流，详见矩阵"补充下载工具链"。

## 开工前自检
1. 跑 `python scripts/check_env.py`：一次性核对 python / yt-dlp / ffprobe / ffmpeg 版本路径、脚本可编译、必备文档齐全；缺关键项会报 `[XX]`。
2. 抖音/小红书批量脚本仅用标准库 `urllib`，不需要装 requests；ffprobe 缺失时跳过校验只记字节数。
3. 下载类任务先跑探针/单集验证取流，再放量批量。

## 抖音

- 单集探针（id 或短链，打印元数据与直链，`--head` 做流校验）：
  ```
  python scripts/douyin_probe.py <aweme_id|短链> --head
  ```
- 批量归档（清单文件：每行 id/短链，或 `ep,id,title` CSV）：
  ```
  python scripts/douyin_batch.py --list eps.txt --out ./归档 --ffprobe <ffprobe路径>
  ```
  断点续跑：成品存在且 >100KB 跳过；manifest.csv 逐集落盘；命中风控暂停 300s。

- 链路细节、字段路径、清单卡点、已验证死路、附件兜底：见 `references/douyin.md`。

## B站

- 合集批量下载（BV 号或合集 URL，`-OnlyP` 可选只下指定 P）：
  ```
  pwsh -File scripts/bili_download.ps1 -Url "https://www.bilibili.com/video/<BV>/" -Out ./归档/成片
  ```
- 多 P 必须用 URL `?p=<序号>`；不要用 `--no-playlist --playlist-items`（会取成 p1 重复流）。
- 格式串 `30080+bestaudio/30077+bestaudio/30064+bestaudio`，回落 720P。

- 参数、格式码、清单校验、搬运源核查、候选选择：见 `references/bilibili.md`。

## 小红书

- 单篇探针（xhslink 短链 / 笔记链接 / note_id，打印元数据与各档位直链，`--head` 做流校验）：
  ```
  python scripts/xhs_probe.py <短链|链接|note_id> --head
  ```
- 批量归档（清单：每行短链/链接/note_id，或 `ep,id,title` CSV）：
  ```
  python scripts/xhs_batch.py --list notes.txt --out ./归档 --ffprobe <ffprobe路径>
  ```
  优先选 `_537` 高清档；断点续跑、manifest.csv 逐篇落盘、命中风控暂停 300s 与抖音批量一致。
- 公开活笔记匿名可下；受限/私密笔记、要更高清档位时再补 `web_session` cookie。直链带 `sign`/`t` 时效短，解析后尽快下载。

- 链路细节、字段路径、档位与备份域、已验证死路：见 `references/xiaohongshu.md`。

## 工具脚本

- **统一探针入口** `scripts/archive_probe.py`：丢链接/id 自动判平台（抖音 / 小红书 / B站），路由到对应提取器，统一输出元数据与直链；`--head` 做流校验。
  ```
  python scripts/archive_probe.py <链接|id> --head
  ```
  B站在此仅 yt-dlp 模拟探测，批量/多 P 仍走 `bili_download.ps1`。
- **环境自检** `scripts/check_env.py`：版本/路径/编译/文档齐全度核对，见"开工前自检"。
- **台账复核** `scripts/manifest_report.py`：合并多个归档目录的 manifest.csv，统计成功/失败/跳过、总字节、总时长、分辨率分布、失败明细与缺集，可导出合并台账。
  ```
  python scripts/manifest_report.py --dir ./合集A --dir ./合集B --csv merged.csv
  ```
- **后处理流水线** `scripts/postprocess.py`：成片抽帧（默认每 6s 一帧）+ 16kHz 单声道 wav，可选 `--asr` 调 faster-whisper 出 asr.json/ep.srt/transcript.txt/segments.jsonl。长片按固定 `--max-sec`（默认 60s）均分切段、流式读切片低内存，模型可外部传入复用；`transcript.txt` 非空即断点跳过，转写完删临时 wav。默认 `--model base`、`--beam 1`（老 CPU 档位）；ASR 未装 faster_whisper 时跳过并提示。坑位见 references/pitfalls.md 第 25-28 条。
  ```
  python scripts/postprocess.py --video ./001_xxx/video.mp4 --ffmpeg <ffmpeg路径> --ffprobe <ffprobe路径>
  python scripts/postprocess.py --video video.mp4 --asr --model base
  ```
- **回归回放** `scripts/selftest.py`：内置各平台活样本逐条跑探针，判定 PASS/WARN/FAIL；样本失效算 WARN，提取器链路坏才算 FAIL。长时间不用回来先跑一遍确认没被站点改版打挂。
  ```
  python scripts/selftest.py            # 全量
  python scripts/selftest.py --only douyin,xhs
  ```
- **共用库** `scripts/common.py`：清单读取、流式下载、ffprobe 校验、台账落盘、风控判断，供各批量脚本复用，不单独运行。

## 踩坑与结论
下载前先翻 `references/pitfalls.md`：空壳页面判定、合集签名墙、cookie DPAPI 不可解、多 P 取重、方形画布、半截文件防护、脚本编码等实测结论都在里面。

## 边界
- 只做成片下载、校验、台账与抽帧/ASR 后处理（`postprocess.py`）；剧情拆解、人物谱系分析属另一条创作链路，不在本 skill 范围。
- 付费专栏、大会员、登录后不可见内容、DRM 加密付费剧、红果/番茄/河马等小程序内加密剧集不在本 skill 采集范围；只在矩阵里标注可行性与卡点。

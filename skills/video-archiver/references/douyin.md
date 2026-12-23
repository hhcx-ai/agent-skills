# 抖音（含红果/小程序）采集链路

## 目录
- [适用边界](#适用边界)
- [单集下载（已验证可跑通）](#单集下载已验证可跑通)
- [清单获取（卡点）](#清单获取卡点)
- [已验证死路](#已验证死路)
- [附件/网盘兜底](#附件网盘兜底)
- [后处理链路（可选）](#后处理链路可选)
- [实测环境与工具](#实测环境与工具)

## 适用边界
- 本路线只解决**已知 aweme_id / 短链**的单集成片下载。
- 不解决合集全量清单、主页零散作品、付费专栏、红果小程序内剧集（这些见下节卡点与死路）。

## 单集下载（已验证可跑通）

### 流程
1. **识别 id**：输入是 19 位 aweme_id，或 `v.douyin.com/xxxx/` 短链；短链跟随 302，从最终 URL 正则 `/video/(\d+)` 取 id。
2. **请求分享页**：手机 Safari UA GET `https://www.iesdouyin.com/share/video/{id}/`。
   - UA 必须是手机 Safari：`Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1`
   - 头：`Accept: text/html,...`、`Accept-Language: zh-CN,zh;q=0.9`。
3. **解析内嵌 JSON**：页面里找 `window._ROUTER_DATA`，取 `=` 后用 `JSONDecoder.raw_decode` 解出；递归查找键 `videoInfoRes` → `item_list[0]`。
4. **取播放地址**：在 `item.video` 下依次取 `play_addr`、`play_addr_h264`、`play_addr_265`、`download_addr`，每组的 `url_list`；把 `/playwm/` 替换为 `/play/` 去水印，去重。
5. **下载直链**：`aweme.snssdk.com` 域名，请求头带 `Referer: https://www.iesdouyin.com/` 和同一 UA；流式写 `.part` 再 `os.replace`；校验 `Content-Type` 含 `video`/`octet-stream`、大小 >100KB。

### 实测结论（2026-12-22，本机免登录）
- 4 个不同合集真实 id 全部解析到直链、流返回 `video/mp4`、mp4 魔数 `ftyp isom`。
- 直链默认 `ratio=720p`；分享页里的宽高字段不等于成片实际分辨率，**成片以 ffprobe 探测为准**。
- 解析失败重试 3 次，间隔 2–3s；连续请求间隔 0.7s。
- 图集类型（`item.images` 非空）不是视频，跳过。

### 字段注意
- 分享页 `video.duration` 单位是**毫秒**，不要直接当秒用。
- `statistics.digg_count` 点赞、`comment_count` 评论仅供台账记录。

## 清单获取（卡点）

### 合集列表接口
- 接口：`/aweme/v1/web/series/aweme/?series_id={mix_id}&count=300`。
- **必须在浏览器页面上下文里原生 fetch**，前端自动补 `a_bogus` 等签名；免登录在浏览器里可一次返回全量。
- 脚本/urllib 直连被拦：`douyin.com` 返回 `200` 但 body 仅 `blocked`（7 字节）；`iesdouyin.com` 返回 `403 blocked`。
- 合集 HTML 页（`douyin.com/collection/{mix_id}/1`、`iesdouyin.com/collection/{mix_id}/`）免登录是 **72914 字节空壳**：无 `_ROUTER_DATA`、无 19 位 id、无 title。

### 主页零散作品
- 接口 `aweme/post/` 返回 `403 ArgusSecurity`，缺登录 cookie 与 `uifid` 指纹，未登录无法翻页。
- 要补齐：已登录浏览器（扫码）或开源采集器扫码授权环境。

### 现实可行做法
- 合集首屏免登录能看到前几条；全量 id 靠外部备好的索引（CSV/任务单内嵌 JSON）喂给批量脚本。
- 半自动：手机/已登录浏览器逐条分享短链，攒成清单文件，批量脚本读取。

## 已验证死路（勿重复试）
- **yt-dlp 抖音提取器**：走 web detail JSON 接口，未登录 `403`，提示需要 fresh cookies；合集 URL 直接 `Unsupported URL`。
- **本地浏览器 cookie**：DPAPI 加密，沙箱内解不开；不要指望导出 Edge/Chrome cookie 直接喂脚本。
- **红果/番茄小程序**：`novelquickapp`、`fqnovelstatic` 等 schema，yt-dlp 不识别；专辑走后端签名接口。
- **未登录 web 搜索/主页/合集页**：返回空壳，拿不到 `_ROUTER_DATA`。

## 附件/网盘兜底
部分成片不在抖音直链上，挂在 WorkBuddy 文档附件或网盘：
- 网盘文件：内置 skill `drive/get_download_link.py --node-id <nid>` 换下载链。
- 文档附件：内置 skill `attachment/attachment.py download --node-id <nid> --attachment-id <aid>`。
- 换出的 URL 用 urllib 续传（`Range: bytes=`），按预期字节数校验，不符重试 4 次。

## 后处理链路（可选）
下载成片后的标准流水线（与下载脚本分离，按需另起），已落地为 `scripts/postprocess.py`：
1. ffmpeg 抽 16kHz 单声道 16bit PCM wav（`--no-audio` 可跳过）。
2. 每 6 秒抽一帧 jpg（`--frame-every` 可调，`--no-frame` 可跳过）。
3. `--asr` 调 faster-whisper（small / int8 / zh / beam=5 / VAD）转写 asr.json、ep.srt、transcript.txt；未装 faster_whisper 时跳过并提示。
4. 转写完成删临时 wav；长片后续可按 `silencedetect` 分块再逐块转写合并。
5. 产物落在成片同级 `_post/`；断点跳过已存在的帧与音频。

## 实测环境与工具
- Python 3.13，批量脚本仅用标准库 `urllib`，**不依赖 requests**。
- ffprobe/ffmpeg 用于成片校验与后处理；找不到 ffprobe 时下载脚本跳过校验、只记录字节数。
- 风控/403/blocked：批量脚本暂停 300s 再续跑；产物完整的集次断点跳过。

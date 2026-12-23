# 全平台下载可行性矩阵

> 调研日期 2026-12-22。平台策略、提取器可用性会变，**清单只作初判，具体链接以实测为准**：先 `yt-dlp --simulate --print "%(extractor)s"` 或探针识别，再决定路线。
> 合规前提：只下载自己有权保存/离线观看的内容，遵守平台条款与版权。

## 目录
- [一、快速决策流程](#一快速决策流程)
- [二、平台矩阵总表](#二平台矩阵总表)
- [三、A 类：可直链下载](#三a-类可直链下载)
- [四、B 类：专用解析器 / 嗅探抓包](#四b-类专用解析器--嗅探抓包)
- [五、C 类：加密/付费，第三方基本不可碰](#五c-类加密付费第三方基本不可碰)
- [六、通用兜底手段](#六通用兜底手段)
- [七、凭证与风控](#七凭证与风控)

## 一、快速决策流程
1. 判链接域名/平台，对照下表。
2. 有 yt-dlp 提取器：先 `yt-dlp --simulate <url>` 看能否列出格式；受限再补 cookie。
3. 无提取器或解析失败：转浏览器 CDP 嗅探 / 抓包，或判断是否属 C 类加密不可碰。
4. 下载后必做校验：Content-Type、字节数、魔数、ffprobe 时长/宽高。

## 二、平台矩阵总表

> 实测列：2026-12-22 台式（yt-dlp 2026.12.12）+ 云主机 vm（yt-dlp 2025.09.26，升级源 403 未升）。✓=识别并可取流；△=识别到但要 cookie/退化；✗=无提取器或本机网络不可达；—=未取到真实样本，按提取器清单与公开结论判断。

| 平台 | yt-dlp 提取器 | 可行路线 | 主要卡点 | 凭证 | 本机实测 | 结论 |
|---|---|---|---|---|---|---|
| B站 | BiliBili / SeriesList / CollectionList 等 | yt-dlp 直下 | 多 P 参数、搬运源画质参差 | 匿名 1080P | ✓ 6P 清单识别、单 P 取流时长正常 | 可下，见 bilibili.md |
| 抖音 | Douyin（web 接口 403） | 自研分享页解析 | 合集/主页清单签名墙 | 匿名可下，清单受限 | ✓ 自研探针解析+直链 200/mp4/ftyp isom | 单集可下，见 douyin.md |
| 西瓜视频 | Ixigua | yt-dlp | 需 cookie | cookie | △ 双机一致报 "Cookies are needed" | 带 cookie 再试 |
| 小红书 | XiaoHongShu | yt-dlp / 自研 SSR 解析（`scripts/xhs_probe.py`、`xhs_batch.py`） | 受限/私密笔记、更高清档位 | 受限笔记才要 cookie `web_session` | ✓ 活笔记（带 xsec_token 分享链）未登录直出 720×1280 HEVC 15.74s、1,286,702B；旧删稿返回"页面不见了" | 活笔记先自研脚本/yt-dlp，失败走 SSR 兜底，见 xiaohongshu.md |
| 微博视频 | WeiboVideo / WeiboUser | yt-dlp / videodl 微博客户端 | detail 链接提取不到 id；手机端 SSR 空壳 | 部分需 cookie | △ [Weibo] failed to obtain id；需标准状态链接 + 登录态 | 带 cookie 再试，失败转嗅探 |
| YouTube | youtube 全家桶 | yt-dlp | 年龄/地区/受限、po_token | cookie / 代理 | ✗ 台式 10054 重置、vm 503，双机不可达 | 代理环境下主力可下 |
| TikTok | TikTok / vm.tiktok | yt-dlp | 部分子模块 BROKEN、区域限制 | 部分需 cookie | ✗ 台式 SSL/超时、vm 503，双机不可达 | 代理环境先试，失败转嗅探 |
| Instagram | Instagram / InstagramIOS | yt-dlp | user 模块 BROKEN、登录墙 | cookie | ✗ 本机不可达 | 不稳定 |
| Facebook | facebook / facebook:reel | yt-dlp | 登录/隐私限制 | cookie | — | 视帖子可见性 |
| Twitter/X | twitter 系列 | yt-dlp | 登录墙、媒体限制 | cookie | — | 公开推文可试 |
| Vimeo | vimeo 系列 | yt-dlp | 隐私密码、会员 | 视设置 | — | 公开可下 |
| Dailymotion / PeerTube / Rumble / Twitch | 同名提取器 | yt-dlp | 地区/直播 | 视情况 | — | 公开可下 |
| 快手 | 无（yt-dlp） | videodl Kuaishou 客户端 / downvid 专用解析器 / CDP 嗅探 | 动态加载、会话校验；第三方解析接口稳定性不定 | 浏览器会话/第三方解析 | ✗ yt-dlp Unsupported URL；专用解析器待实测 | 先专用解析器，失败 CDP 嗅探 |
| 微信视频号 | 无 | 嗅探工具 / PC 缓存还原 / 抓包 | 封闭协议、缓存加密分片 | 微信 PC 会话 | ✗ Unsupported URL | 难度高，见下 |
| 腾讯视频 | vqq:video / vqq:series | 提取器在但退化 | DRM 加密；页面数据提取失败 | — | △ 识别到，但 pinia/OG 取不到、title/generic、duration NA | 付费 DRM 不可碰；非 DRM 片段也不可靠 |
| 爱奇艺 | iqiyi（仅公开） | yt-dlp（非 DRM 部分） | DRM 加密 | — | — | 付费 DRM 不可碰 |
| 优酷 | youku / youku:show | yt-dlp（非 DRM 部分） | DRM 加密 | — | — | 付费 DRM 不可碰 |
| 芒果TV | MangoTV | yt-dlp（非 DRM 部分） | DRM 加密 | — | — | 付费 DRM 不可碰 |
| 红果/河马等短剧 App | 无 | App 内离线 / 第三方下载器 / MCP | 私有目录分片加密、链接时效短 | 部分会员/付费 | ✗ 无公开 web 域名 | 受限，见下 |

## 三、A 类：可直链下载

### B站
已实测闭环，参数与坑见 `bilibili.md`。匿名可取 1080P h264；多 P 用 URL `?p=`；格式码 30080/30077/30064 回落。

### 抖音
已实测单集闭环，见 `douyin.md`。注意：yt-dlp 自带 Douyin 提取器走 web detail JSON，未登录 403；自研路线走分享页 SSR `_ROUTER_DATA` 反而通。合集/主页清单拿不到。

### 小红书
- 已落地自研脚本：`scripts/xhs_probe.py`（单篇探针，`--head` 流校验）、`scripts/xhs_batch.py`（清单批量 + ffprobe + manifest.csv 台账），标准库 urllib，免 cookie；亦可直接用 yt-dlp 内置 `XiaoHongShu` 提取器。成熟开源方案 `JoeanAmier/XHS-Downloader`（API/MCP、断点续传、识别图文/视频/LivePhoto）。
- **实测（2026-12-22，活笔记带 xsec_token 分享链）**：未登录直出，720×1280 HEVC + AAC、15.74s、1,286,702B；说明普通公开视频**不是必须 cookie**。cookie `web_session` 主要用于受限/私密笔记、更高清档位或批量访问。
- **分享链接格式**：`xhslink.com/xxx` 短链 → 跟随 302 落 `www.xiaohongshu.com/discovery/item/{note_id}?xsec_token=...&xsec_source=app_share`；解析时要带上 xsec_token，否则可能被风控。
- **自研 SSR 兜底字段**（页面未被删/限流时才注入；HTML 里是转义 JSON，键为 `\"master_url\"`/`\"backup_urls\"`）：
  - `title`：笔记标题；`desc`：话题标签文本；时长取 `video_duration`（毫秒），回落 `duration`，注意别取到 `duration=16` 这类杂项小值。
  - `master_url`：各档位 mp4 直链（路径段 `_259` 低清、`_537` 高清，仅示意，以实际为准）；`backup_urls`：备份 CDN（`sns-bak-v6.xhscdn.com`）。
  - 链接内 `\u002F` 解码为 `/`；直链带 `sign` 与 `t`，**时效短**，取到及时下载。
  - 旧路径参考：含水印 `<meta name="og:video">`；无水印 `originVideoKey` 拼 `https://sns-video-bd.xhscdn.com/` 尾部。
- **实测注意**：笔记已删/被限流时页面标题为"你访问的页面不见了"，HTML 无 master_url/originVideoKey，此时 No video formats 是样本失效，不是提取器坏。
- 图文笔记不是视频，按图片/ LivePhoto 处理。

### 西瓜视频
yt-dlp `Ixigua` 提取器；双机（台式/vm）未带 cookie 均报 "Cookies (not necessarily logged in) are needed"，带 cookie 再试；失败多为会话/签名问题，转浏览器嗅探。

### 微博视频
`WeiboVideo` / `WeiboUser`；实测 `weibo.com/uid/detail/mid` 详情页提取器报 "failed to obtain id"，手机端 `m.weibo.cn/status/mid` 为 SSR 空壳。需标准状态/视频链接 + 登录 cookie；公开视频先试 yt-dlp，反爬或时效失效时带 cookie。另有 `videodl` 的 Weibo 客户端（修复过防盗链）可作第二路线。

### YouTube
- yt-dlp 主力；匿名多数普通视频可下。
- 年龄限制、地区限制、受限视频：补 `--cookies cookies.txt` 或 `--cookies-from-browser`；部分客户端需要 po_token；地区限制用 `--proxy` / `--geo-verification-proxy`。
- IP 脏或高频请求会被强制登录，注意节奏。

### TikTok / Instagram / Facebook / Twitter(X) / Vimeo 等
- 先用对应提取器 `--simulate`；失败多为登录墙、隐私设置或区域限制，补 cookie。
- 标注 BROKEN 的子模块（如 instagram:user、tiktok:effect/sound/tag）不要依赖，转浏览器嗅探。

## 四、B 类：专用解析器 / 嗅探抓包

### 快手
- yt-dlp 无提取器；视频流动态加载、需真实浏览器会话。
- 路线：CDP 连接已登录浏览器，嗅探网络里的 mp4/m3u8/分片清单；或抓包取带签名的播放地址（注意时效）。
- 不要假设直链可拼，签名参数由页面脚本运行时生成。

### 微信视频号
- 封闭协议，流走微信客户端内部通道，缓存为加密分片，没有公开分享直链。
- 可选路线（按稳定性排序）：
  1. **嗅探工具**：`res-downloader`（较稳，可嗅探视频/图片/标题）、`wechatVideoDownload`（支持自动下载、转 mp4；大文件 >4G 易失败）。
  2. **PC 微信缓存还原**：播放后从 PC 端缓存目录找加密/无后缀分片，改名还原；版本更新路径会变。
  3. **抓包**：PC 端微信抓 `stodownload` 等接口取地址；协议更新后可能失效。
  4. **接口 MCP**：经元宝会话 cookie 调 `finder-preview/api/feed/get_feed_info` 取 `finder.video.qq.com` 直链（无需解密）；需元宝 cookie。
- 直播/回放流单独处理，大文件注意 4G 限制与解密失败风险。

## 五、C 类：加密/付费，第三方基本不可碰

### 长视频付费站（腾讯/爱奇艺/优酷/芒果）
- 付费版权内容叠加 **DRM**：分片本身是密文，解密密钥由 license 服务器按设备/授权下发，只在可信客户端内解密。
- 即使把分片全拉下来，没有授权密钥也无法解码；破解 DRM 属另一维度且法律越界，**不在本 skill 范围**。
- yt-dlp 上的 iqiyi/youku/MangoTV/vqq 提取器只面向公开、非 DRM 的内容；遇到会员/付费剧默认判不可碰。
- **本机实测（2026-12-22）**：腾讯 vqq:video 虽识别到页面，但 pinia 数据与 OpenGraph 都提取失败，title 落为 generic、duration NA，提取器对当前页面结构已退化，非 DRM 片段也不可靠；不要指望它稳定取流。
- 官方 App 的"离线缓存"是加密私有格式，锁在沙箱里，只能官方播放器回放，不等于可导出文件。

### 红果 / 河马等短剧 App
- 离线下载多为 App 内功能，部分是会员专属；缓存放在应用私有目录（Android 11+ 对 `Android/data` 受限），分片、加密、改名，文件管理器通常看不到也播不了。
- 第三方下载器/付费 MCP 路线：可按单集 video_id 取各清晰度 **加密 MP4 + decryption_key**，本地用 ffmpeg 解密；下载地址**时效短**，取到要及时下。
- 小程序/H5 专辑走后端签名接口，yt-dlp 不认其 schema；未登录风控墙常见。
- 合规与稳定性都差，仅作了解，不主动批量采集。

## 六、通用兜底手段

- **浏览器 CDP 嗅探**：动态加载、需真实会话、静态链接里找不到的资源，用已登录浏览器观察视频/音频/直播流/m3u8/API 响应，再取地址。代表工具思路：XiaDown 这类"yt-dlp + 浏览器嗅探"双引擎。
- **m3u8 下载**：拿到播放清单后，用 N_m3u8DL-RE、CBox 或 `ffmpeg -i <m3u8> -c copy out.mp4` 合并；加密清单需对应 key。
- **分片/签名**：播放地址带动态签名，过期即失效；直接发请求不执行页面脚本会被会话校验拒绝。
- **流式落盘**：先写 `.part` 再替换，校验大小/类型/魔数后定正式文件。

### 补充下载工具链（yt-dlp 之外）

| 工具 | 类型 | 适用 | 备注 |
|---|---|---|---|
| videodl / videofetch（CharlesPikachu/videodl） | 纯 Python 多客户端解析器 | yt-dlp 缺的国内站：快手、皮皮虾、皮皮搞笑、美拍、微视、度小视、好看、虎牙、酷6、六间房、绿洲、网易公开课、1905、新片场、学习强国、懂车帝、开眼、CCtalk、A站、百度贴吧、56、CCTV 等 | VIP/付费片走第三方解析接口（VideoFK/SnapAny/SENJiexi 等），稳定性与合规性存疑，先解析公开片段 |
| N_m3u8DL-RE | CLI，跨平台，MIT | DASH/HLS/MSS，点播+直播，AES 解密，`--auto-select` 选最优轨道 | 拿到 m3u8/mpd 清单后的主力合并工具 |
| N_m3u8DL-CLI | CLI，Windows | HLS 并行分片、AES-128、自定义 header | RE 的 Go/.NET 重写版补 DASH |
| Streamlink | CLI，BSD | 直播专长（Twitch/YouTube Live/BBC iPlayer） | 不擅长点播归档 |
| BBDown / Lux | CLI，中文 | B 站及部分国内站的补充解析 | 视目标站点选用 |
| 浏览器扩展 FetchV / Stream Recorder | MV3 扩展 | 页面内抓 HLS/m3u8/MP4/WebM，保护视频可录制 | 无 CLI 环境时的嗅探兜底 |
| JDownloader2 | GUI | 通用直链/HLS 接管 | HLS 音视频分离需 ffmpeg 合并；直播只能下到中途 |
| 兜底定位 | — | F12 → Network 找 m3u8/mp4 → 喂 yt-dlp 或 N_m3u8DL-RE | 先判协议再选工具 |

### yt-dlp 已有的国内/中长尾提取器（本机 2026.12.12 清单）
BiliBili 全家桶、Douyin、Ixigua、XiaoHongShu、Weibo/WeiboUser/WeiboVideo、Zhihu、toutiao、Sina、Sohu/SohuV、PearVideo、CCTV、56.com、netease(mv/program/...)、qqmusic(mv)、iqiyi、youku/youku:show、MangoTV、vqq:video/vqq:series。
**无提取器**：快手、微信视频号、红果/番茄/河马短剧、皮皮虾、美拍、微视、虎牙（直播）、懂车帝视频、新片场等——这些走 videodl 专用客户端或 CDP 嗅探。

## 七、凭证与风控

- **cookie 来源**：`--cookies-from-browser chrome/edge/firefox` 或导出 Netscape 格式 `cookies.txt`；服务器无浏览器时把 cookie 文件当密钥保管，过期重导。
- **本机浏览器 cookie 限制**：Windows 下浏览器 cookie 经 DPAPI 加密，沙箱内常解不开；优先让用户在浏览器里导出 cookies.txt，而不是尝试解密本地数据库。
- **节奏**：串行、间隔、退避；命中 403/风控/blocked 暂停后再续；产物完整断点跳过。
- **校验**：HTTP 200 不代表成功；必须核 Content-Type、字节数、mp4 魔数（`ftyp isom`）、ffprobe 时长。

## 参考线索（2026-12 外部调研，时效以实测为准）

- yt-dlp 官方提取器与 solutions：https://yt-dlp.org/solutions ；cookie 说明：https://ytdlp.org/guides/yt-dlp-cookies
- 小红书开源下载器：https://mygit.top/repository/679219059 ；PyPI xhs-auto-down：https://pypi.org/project/xhs-auto-down/
- 双引擎（yt-dlp + CDP 嗅探）下蛋 XiaDown：https://github.com/arnoldhao/xiadown ；V2EX 讨论：https://v2ex.com/t/1215687
- 全平台嗅探/直播抓取汇总：https://www.bilibili.com/read/mobile?id=44400602&opus_fallback=1
- 视频号嗅探：res-downloader https://github.com/putyy/res-downloader ；wechatVideoDownload https://github.com/qiye45/wechatVideoDownload
- 视频号元宝 cookie → finder 直链 MCP：https://lobehub.com/mcp/demielcaitlinxk441-pixel-video-link-mcp
- 视频号 PC 缓存还原：https://bbs.csdn.net/weixin_42116058/article/details/100496334
- 红果缓存私有目录/分片加密说明：https://cj.sina.com.cn/articles/view/7879995964/1d5af323c068019xm8 ；抓包讨论：https://bbs.binmt.cc/thread-145360-1-1.html
- 河马剧场会员下载：https://app.3dmgame.com/gl/589608.html
- 红果 MCP（加密 MP4 + decryption_key，ffmpeg 解密）：https://www.mcpbundles.com/skills/mcp-socialdatax-mcp-cc11e3780a
- 第三方红果下载器（非官方，额度/付费）：https://hongguodownloader.com/blog/what-is-hongguo-downloader/
- 小红书直链解析（og:video / originVideoKey 拼 sns-video-bd）：https://iecho.cc/posts/decode-xiaohongshu-video-url
- videodl 多客户端解析器（快手/皮皮虾/美拍等国内站）：https://github.com/CharlesPikachu/videodl ；PyPI https://pypi.org/project/videofetch/
- N_m3u8DL-RE（DASH/HLS/MSS，点播+直播）：https://gitee.com/anysharp/N_m3u8DL-RE ；N_m3u8DL-CLI https://github.com/nilaoda/N_m3u8DL-CLI
- downvid（Electron+yt-dlp，抖音/快手专用解析器优先）：https://hdatf.com/insights/yxxbc--downvid
- 全平台工具选型综述（含 FetchV/Stream Recorder/Streamlink/BBDown）：https://onehack.us/t/download-any-video-online-the-complete-2025-2026-bible/306805
- DRM 与"看得见存不下"原理：https://developer.cloud.tencent.cn/article/2786951?policyId=1004

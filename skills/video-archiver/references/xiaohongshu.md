# 小红书采集链路

## 目录
- [适用边界](#适用边界)
- [单篇下载（已验证可跑通）](#单篇下载已验证可跑通)
- [字段与档位注意](#字段与档位注意)
- [清单获取](#清单获取)
- [已验证死路](#已验证死路)
- [实测环境与工具](#实测环境与工具)

## 适用边界
- 本路线只解决**已知短链 / 笔记链接 / note_id** 的单篇视频成片下载。
- 不解决账号主页全量清单、私密/受限笔记、图文笔记取图、LivePhoto（这些见下节卡点与死路）。
- 公开活笔记匿名可下；`web_session` cookie 只在受限/私密笔记、要更高清档位或批量高频时才补。

## 单篇下载（已验证可跑通）

### 脚本
- 探针：`scripts/xhs_probe.py <短链|链接|note_id> --head`
  - 打印 note_id、落地 URL、标题、时长、各档位直链；`--head` 用首条直链做流校验（status / Content-Type / 字节数 / mp4 魔数）。
- 批量：`scripts/xhs_batch.py --list notes.txt --out ./归档 --ffprobe <ffprobe路径>`
  - 清单：每行短链/链接/note_id，或 `ep,id,title` CSV；优先选 `_537` 高清档。
  - 断点续跑：成品存在且 >100KB 跳过；manifest.csv 逐篇落盘；命中风控暂停 300s。

### 流程
1. **识别笔记**：输入 `xhslink.com/o/xxxx` 短链、`www.xiaohongshu.com/(explore|discovery/item)/{note_id}` 链接，或裸 note_id（20–24 位十六进制）。短链跟随 302，从最终 URL 正则取 note_id；落地 URL 必须保留 query 里的 `xsec_token`、`xsec_source`。
2. **请求页面**：手机 Safari UA GET 落地页；UA 与抖音探针一致（iPhone 17_0 Mobile Safari）。
3. **解析 SSR 内嵌 JSON**：HTML 里是**转义 JSON**（键写成 `\"master_url\"`）。提取：
   - `title`：标题；`desc`：话题标签文本（标题取不到时回落）。
   - `video_duration`：视频时长毫秒，回落 `duration`；别取到 `duration=16` 这类杂项小值。
   - `master_url`：各档位 mp4 直链；`backup_urls`：备份 CDN 数组；`originVideoKey`：无水印兜底拼键。
4. **解码直链**：串内 `\u002F`、`\/` 还原为 `/`；去重。
5. **下载直链**：`xhscdn.com` 域名，请求头带 `Referer: https://www.xiaohongshu.com/` 和同一 UA；流式写 `.part` 再 `os.replace`；校验 Content-Type 含 `video`/`octet-stream`、大小 >100KB。

### 实测结论（2026-12-22，本机免登录）
- 活笔记（带 xsec_token 分享链）未登录直出：720×1280、HEVC + AAC、15.74s、1,286,702B；HEAD 200 / `video/mp4` / 魔数 `ftyp isom`。
- 直链路径段 `_259` 低清、`_537` 高清（档位标识以实际 URL 为准）；备份域 `sns-bak-v6.xhscdn.com`。
- 直链带 `sign` 与 `t`，**时效短**，解析后尽快下载；过期重新展开短链取新链。

## 字段与档位注意
- 页面未注入视频数据（空壳/登录墙/风控）时，HTML 既无 `master_url` 也无 `originVideoKey`，判解析失败重试 3 次。
- 笔记已删/被限流：页面文案"你访问的页面不见了"，此时 No video formats 是**样本失效**，不是提取器坏（勿拿旧删稿判断链路好坏）。
- 图文笔记（无视频流）不是视频，跳过；按图片/LivePhoto 另处理。
- 分享页里的宽高字段不等于成片实际分辨率，**成片以 ffprobe 探测为准**。

## 清单获取
- 账号主页作品清单走登录态与前端签名，脚本/urllib 直连拿不到；现实做法：手机逐条分享短链攒成清单文件，喂给批量脚本。
- 批量高频访问被风控时，补 `web_session` cookie 并拉长间隔；cookie 从浏览器导出 Netscape 格式，不要指望本地 DPAPI 解库。

## 已验证死路（勿重复试）
- **yt-dlp 对受限/私密笔记**：未登录可能直接 No video formats，需补 cookie；公开活笔记一般可直出。
- **无 xsec_token 的裸 note_id 链接**：可能被风控拦在空壳页；优先用分享落地的完整 URL。
- **本地浏览器 cookie**：DPAPI 加密，沙箱内解不开；让用户导出 cookies.txt。

## 实测环境与工具
- Python 3.13，脚本仅用标准库 `urllib`，**不依赖 requests**。
- ffprobe/ffmpeg 用于成片校验；找不到 ffprobe 时批量脚本跳过校验、只记录字节数。
- 风控/403/blocked：批量脚本暂停 300s 再续跑；产物完整的篇目断点跳过。

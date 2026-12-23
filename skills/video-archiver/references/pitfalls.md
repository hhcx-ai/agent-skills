# 踩坑与 Lesson Learned（实测结论）

> 按"现象 → 结论 → 处置"记录，避免下次重复踩。

## 抖音

1. **别把分享页误判成空壳**
   - 现象：未登录担心分享页也拿不到数据。
   - 结论：`iesdouyin.com/share/video/{id}/` 带手机 UA 能解析出 `_ROUTER_DATA`，单集下载免登录可跑通；真正空壳的是合集页、主页页、web 搜索页。
   - 处置：单集走分享页解析；清单另想办法。

2. **合集清单脚本直连必被拦**
   - 现象：脚本请求 series/aweme 接口拿全量集数。
   - 结论：接口要浏览器上下文补 `a_bogus` 签名；直连返回 `blocked` 或 `403`。
   - 处置：清单靠外部索引/半自动攒短链；不要在脚本里硬拼签名参数。

3. **yt-dlp 对抖音基本不可用**
   - 现象：想用 yt-dlp 一把梭抖音。
   - 结论：提取器走 web detail JSON，未登录 403 要 fresh cookie；合集 URL 不支持。
   - 处置：抖音用自带 urllib 探针/批量脚本；cookie 别指望从本机浏览器 DPAPI 解出来。

4. **直链分辨率/时长别信页面字段**
   - 现象：分享页报 1080×1920、duration 毫秒。
   - 结论：直链实际常是 720p；成片以 ffprobe 探测为准。
   - 处置：下载后 ffprobe 读宽高/时长入台账。

5. **图集不是视频**
   - 现象：某些条目取到 `images` 列表。
   - 结论：图集无播放直链。
   - 处置：识别后跳过，记 failed/skip 原因。

6. **风控要退避，不要硬刷**
   - 现象：命中 403/风控/blocked。
   - 结论：连续硬刷会加重限制。
   - 处置：暂停 300s 再续；串行间隔 0.7s；manifest 断点续跑，产物完整跳过。

7. **半截文件防护**
   - 现象：下载中断留下残缺 mp4。
   - 处置：先写 `.part`，校验大小与 Content-Type 通过后再 `os.replace` 成正式文件。

## B站

8. **多 P 参数写错会静默取重**
   - 现象：合集各 P 下完，字节和时长都和 p1 一样。
   - 结论：`--no-playlist --playlist-items` 在该场景被忽略，多 P 都取到 p1 流。
   - 处置：URL 直接带 `?p=<序号>`；下完逐 P 比对时长/字节，发现重复立即删重重下。

9. **flat 清单拿不到时长**
   - 现象：flat-playlist 输出 duration/title 为 NA。
   - 结论：flat 模式不解析详情。
   - 处置：序号用 flat；时长对照下载后 ffprobe，或非 flat dump-json。

10. **搬运源画幅/清晰度参差**
    - 现象：成片是 1080×1080 方形画布，或只有 720P。
    - 结论：源片封装/压制问题，不是下载损坏。
    - 处置：ffprobe 记录实际宽高与 DAR；选源时优先原生竖屏、1080P 可匿名取流的合集。

## 通用

11. **HTTP 200 不等于下载成功**
    - 处置：必须校验 Content-Type、字节数、mp4 魔数（`ftyp isom`）、时长，任一不符记 failed。

12. **脚本编码**
    - 现象：Windows PowerShell 5.1 读取无 BOM 的 UTF-8 `.ps1`，中文按 GBK 解析乱码。
    - 处置：ps1 内容尽量用 ASCII；中文标题等动态内容由程序运行时读取，不硬写进脚本。

13. **工具路径先实测**
    - 处置：跑脚本前先确认 python/yt-dlp/ffprobe/ffmpeg 实际路径；`where`/`Get-Command` 查不到就停下报错，不要假设在 PATH。

14. **提取器存在 ≠ 能取流**
    - 现象：`--list-extractors` 里有某平台条目。
    - 结论：提取器只代表识别域名；未登录、区域限制、改版、子模块 BROKEN 都会让解析/取流失败。
    - 处置：先 `--simulate` 看能否列出格式，失败按矩阵转嗅探或判不可碰。

15. **cookie 会过期，且本机数据库解不开**
    - 现象：服务器/沙箱里要 cookie，直接读浏览器本地库。
    - 结论：Windows cookie 经 DPAPI 加密，沙箱解不出；cookie 随会话过期。
    - 处置：让用户在浏览器导出 Netscape `cookies.txt`，或 `--cookies-from-browser`；过期重导。

16. **DRM 分片拉下来也没用**
    - 现象：付费站抓到一堆加密分片/m3u8。
    - 结论：分片是密文，密钥由 license 按可信客户端下发；没有授权无法解码。
    - 处置：判为不可碰，不花时间拼分片/找解密；官方离线缓存同理，是加密私有格式。

17. **第三方下载器/付费 MCP 有额度与时效**
    - 现象：短剧 App 走第三方工具或 MCP 取加密 MP4 + key。
    - 结论：下载地址时效短，取到要及时落盘；免费额度/会员限制常见，加密文件需本地 ffmpeg 用 key 解密。
    - 处置：只在明确授权、个人收藏前提下使用；产物同样过魔数/ffprobe 校验。

18. **海外站点本机直连不可达**
    - 现象：YouTube/TikTok/Instagram 连页面都打不开（台式 10054 重置、SSL 失败、超时；vm 出口 503）。
    - 结论：不是提取器问题，是本机网络出口被拦；必须走代理（`--proxy`）后再测。
    - 处置：先 `--simulate` 判连通；连不通就不要反复重试，换代理环境。

19. **长视频站提取器可能已退化**
    - 现象：腾讯 vqq:video 识别到页面，但 pinia/OG 数据全提取失败，title generic、duration NA。
    - 结论：提取器存在不等于能解析；站点改版后旧提取器会静默退化。
    - 处置：`--simulate` 先看元数据是否正常；元数据为空/ generic 即判不可靠，不强行下载。

20. **样本已删/限流 ≠ 提取器坏**
    - 现象：小红书旧笔记解析出 "No video formats found"，页面标题"你访问的页面不见了"。
    - 结论：页面 SSR 没注入 og:video / originVideoKey，是样本失效或被风控；换一条活笔记再判。
    - 处置：先看 HTML 标题和是否含目标字段；空壳先归因样本/登录态，不要直接判提取器不可用。

21. **微博链接格式会影响提取器**
    - 现象：`weibo.com/uid/detail/mid` 详情页报 "failed to obtain id"，`m.weibo.cn/status/mid` 返回 SSR 空壳。
    - 结论：Weibo 提取器期望标准状态/视频链接；detail 中转页与手机端壳页面拿不到媒体数据。
    - 处置：优先用 `v.weibo.com/xxx` 或标准状态链接；补登录 cookie；仍失败转浏览器嗅探。

22. **小红书分享链要带 xsec_token**
    - 现象：只给裸 `xiaohongshu.com/explore/{note_id}` 解析不出流；带 `xsec_token=...&xsec_source=app_share` 的落地链才行。
    - 结论：短链 `xhslink.com/xxx` 先跟随 302 取完整落地 URL，token 是访问鉴权参数。
    - 处置：保留跳转后的完整查询串再喂 yt-dlp / 自研解析；裸 id 被风控时别误判成提取器坏。

23. **不要默认小红书必须 cookie**
    - 现象：以为无 cookie 只能低清。
    - 结论：实测公开活笔记未登录就出 720×1280；cookie `web_session` 只在受限/私密笔记、更高清或批量访问时才需要。
    - 处置：先匿名 `--simulate`，失败再补 cookie；直链带 `sign`/`t` 时效短，取到及时落盘。

24. **第三方解析接口不等于官方可用路线**
    - 现象：videodl/downvid 等把 VIP/付费片转给在线解析服务（VideoFK/SnapAny 等）。
    - 结论：这类接口随时可能失效、限速或夹带合规风险；只作公开片段的补充，不作为付费 DRM 内容的通道。
    - 处置：先尝试 yt-dlp / 专用客户端直连；第三方解析结果同样过魔数/ffprobe 校验；付费 DRM 内容仍判不可碰。

## ASR 后处理（faster-whisper）

25. **av 与 faster-whisper 版本不兼容，别降级 av**
    - 现象：转写阶段报 `TypeError: open() got an unexpected keyword argument 'metadata_errors'`。
    - 结论：faster-whisper 1.2.1 的 `audio.py` 调 `av.open(..., metadata_errors="ignore")`，而 PyAV 19.1.0 已移除该参数；两者均为 PyPI 最新，Python 3.13 上未必有旧版 av wheel。
    - 处置：绕开 av 解码——`wave` 标准库读 16k 单声道 PCM，转 float32 numpy 数组直接喂 `model.transcribe()`（见 `postprocess.py` 的 `_load_wav_np`）；不要走降级 av 路线。

26. **老 CPU 用 base 模型，模型走 HF 镜像**
    - 现象：老四核（i5-4590 级）+8G 内存，跑 small 模型慢且吃内存。
    - 结论：老 CPU 降 `base`/int8 可跑通；模型权重默认从 huggingface.co 拉取，本机需先设 `HF_ENDPOINT=https://hf-mirror.com` 并预缓存。
    - 处置：老机器档位 base；探针先取 3 分钟片段测倍率与误识率，再决定全量。漫剧旁白+对白混叠时 base 人名/俚语误识偏高，拆解阶段按已知人物名单校正。

27. **长片静音检测会超 600s 被杀，直接固定切段**
    - 现象：7h 级长片调 `silencedetect`，子进程在 `subprocess.run(timeout=600)` 内解码不完被杀，整片转写中断。
    - 结论：静音点只用于优化切点，缺失也能按固定时长兜底切；为它额外解码一遍全片，在老 CPU 上代价过大。
    - 处置：批量排队时跳过静音检测，直接按固定 60s 均分切段；`vad_filter` 会滤掉无语音段，切点落在句中影响有限。单集短片仍可走静音点优化。

28. **长片/批量转写要流式读音频 + 断点续跑**
    - 现象：整段 wav 一次性 `_load_wav_np` 进内存，7.78h 音频 float32 数组约 1.8GB，8G 机器逼近 OOM；中途崩溃整片重来。
    - 结论：常驻内存只放当前段（≤60s，约 10MB），用完 `del` + `gc.collect()`；模型只加载一次跨片复用；逐段追加 `segments.jsonl` 便于观测进度。
    - 处置：队列脚本按秒区间 `wave.setpos/readframes` 流式读切片；以 `transcript.txt` 非空作为该片完成标记，重跑自动跳过已完成片；单片 try/except 记 ERROR 后继续下一片，不中断整队。

# 设备与固件笔记（实测）

换固件或换批次先重新核对，不要照搬分区名、块号和版本。

## 先确认是不是这台

| 项目 | 实测值 |
| --- | --- |
| 产品名称 / 机型 | `S40AirL` / Letv S40 Air L |
| 硬件版本 | `H5000` |
| 平台 | MStar 918（`mstarnapoli`） |
| Android | 4.3（API 18） |
| ADB | TCP 5555；7100 是乐视自有服务，不是 adbd |
| `ro.product.model` | `Letv_S40_Air`（不带 L，不能只靠它区分 S40 Air 和 S40 Air L） |
| 机身特征 | 无红色指示灯，只有底部 `LETV` 白灯；机身右侧只有一个开关机键，没有 S40 Air 非 L 的多按键排 |
| 原机 EUI | `8.0.080S_0724` |
| 原机软件版本 | `V2202RCN02C080080B07241S` |
| 最终验证 EUI | `6.0.069S` |
| 最终验证软件版本 | `V2202RCN02C060069B04231S` |
| 最终 build | `full_mstarnapoli-userdebug 4.3 V2202RCN02C060069B04231S 1.1.18 test-keys` |
| ADB | 5555 |
| 平台证书 | AOSP platform testkey，CN=Android，SHA-256 `C8:A2:E9:BC:CF:59:7C:2F:B6:DC:66:BE:E2:93:FC:13:F2:FC:47:EC:77:BC:6B:2B:0D:52:C1:1F:51:19:2A:B8` |

查看方式：`设置 → 关于` 看产品名称/硬件版本/EUI/软件版本（本机该页只显示 `S40AirL / H5000`，不显示“全配/小时代/2015”分支）；ADB 通时看 `getprop ro.product.model`、`getprop ro.build.display.id`、`getprop ro.build.version.release`。注意 `ro.product.model` 是通用名 `Letv_S40_Air`。

## 版本时间线（实测）

| 阶段 | 版本 | 软件版本 / build | 实测结论 |
| --- | --- | --- | --- |
| 原机 | EUI 8.0.080S_0724 | `V2202RCN02C080080B07241S` | **没有可见 ADB 入口**：2580 没 adb debug，开发者选项空壳/报错。**147 按过一次，但当时只看界面“毫无反应”、没查 5555，所以不算验证过**；147 无界面提示，是否能把 5555 静默打开未知。整套 root 流程未在 8.0 验证。 |
| 过渡 | EUI 5.0.034S | `V640R360C034B07035S`；`full_mstarnapoli-userdebug 4.3 V640R360C034B07035S 1.1.18 test-keys` | 从 8.0 通过系统内离线更新降到此版。147 按过但当时电视没网，未当场验证；恢复出厂后 5555 实测可连。跳过开机向导后 WiFi 开关打不开，设置里恢复出厂后 WiFi 正常。当时只拿到 uid 1000 的 TVHelper 临时通道、没走 root，且没挡住 OTA。 |
| 过渡 | EUI 5.8.045S | `5.8.045S` | 被 OTA 升到此版；使用期间 WiFi 正常。恢复出厂后按 147、信号源列表消失，5555 实测可连；当时只 `pm disable` 5 个包，没走 root，重启后被 `/data/.autoupdate` 重装并又 OTA 到 6.0。 |
| **最终验证** | **EUI 6.0.069S** | `V2202RCN02C060069B04231S`；`full_mstarnapoli-userdebug 4.3 V2202RCN02C060069B04231S 1.1.18 test-keys` | 先经 OTA 到此版；中途因停用原桌面卡 LOGO，用 3692 Recovery 清数据回到恢复出厂的 6.0.069S。147 可开 ADB；Dirty Cow root、精简 `/system`、极简桌面、ADB 常开、清 `/fastplay`、改 `/tvconfig` 全都在这个恢复出厂后的 6.0.069S 上完成并验收。 |

说明：5.0 / 5.8 当时反复被 OTA 覆盖，是因为没先处理系统升级、也没走 root 删 `/system` 的正确路线，不代表这两个版本不能用。若要在 5.x 停留：先处理 `systemupgrade`、`/data/.autoupdate`、`/cache/update.zip` 等 OTA 入口，再按最终 root 流程验证（未实测）。

## 其他机型/版本怎么参考

| 情况 | 建议 |
| --- | --- |
| 同 S40 Air L、同 6.0.069S | 可参考本仓库流程；写 `/system`、`/tvconfig` 前仍要重查分区/块号和 MD5。 |
| 同 S40 Air L、不同版本 | 先记录版本并测试 147 + `adb connect <TV_IP>:5555`；8.0 无可见入口且 147 未完成验证，不要直接断言行或不行；5.x 先防 OTA 再按 root 路线验证。不要盲目再降级。 |
| 同叫 S40 Air L、不同硬件批次 | 网传有“全配/小时代/2015”等分支，但本机关于页只显示 `S40AirL / H5000`，看不出分支。刷第三方整包前必须查铭牌、容量、屏参和遥控，不要按型号名猜包。 |
| 其他 918 机型（S40 Air 非 L、S50 Air、S43 Air、X3-40/X3-43 等） | 只参考方法，不照搬参数。先核对完整型号/硬件版本、`ro.build.display.id`、物理按键布局、分区表（`ls -l /dev/block/platform/*/by-name/` 或 `cat /proc/partitions`）、platform 签名、原桌面包名/`sharedUserId`/`versionCode`、Dirty Cow 是否适用、`/tvconfig` 布局。尤其 S40 Air 非 L 背面有多个按键，本机的单个开关机键和 3692/3695 不能直接套。 |
| 928 / 938 平台或其它 Android 版本 | 不能照搬。平台/Android 不同，ADB、root 漏洞、分区、桌面签名方案都要重新找；只借用“先核对版本 → 147 静默验证 → 备份 → root → 改系统/桌面 → 验收”的检查顺序。 |
| 型号未知 | 先看铭牌和设置页确认身份；未确认前不要写分区、不要装本仓库的桌面 APK。 |

## 可参考的外部资料（只借思路，不当本机结论）

- `jchliao/s50air-aerial`：S50 Air / Android 4.3 的不刷机去广告与换桌面记录。同代不同机型，只能参考步骤；包名、分区、按键必须重查。
- `clrs520/letv-tv-ad-free`：在超4 X50（938）上实测，918/928 只标“方法可迁移”。只能参考检查顺序，不能照抄命令和包名。
- `aiAdzari/letv-legacy-tv-guide`：记录老乐视 147 是静默打开 ADB 的后门；具体固件是否适用仍要自己按完查 5555。
- ZNDS / iFix 的乐视固件索引与平台表：可帮助辨认 S40 Air L 的分支和 918 平台，但转载多、链接常失效；刷第三方整包前核对型号、批次和屏参。

## 分区（本机实测，仅对应 6.0.069S）

| 节点 | 内容 | 说明 |
| --- | --- | --- |
| `mmcblk0p9` | `/system` | 精简、换桌面相关改动 |
| `mmcblk0p10` | fastplay | 在线广告缓存：`boot/`、`cache/`、`shutdown/`、`adconf.xml`、`playinfo.xml`、`dateconf.xml` |
| `mmcblk0p13` | tvconfig | 32 MB ext4，含 `video.ts`；只改根目录项所在的一个 4096 字节块 |

## 临时 root / procmem

- 本机 Android 4.3 上 Dirty Cow 实测可用；换内核/换固件要重新验证漏洞是否适用。
- 每次冷启动后 root 失效，需重打。
- 命令：`/data/local/tmp/dcow2 /data/local/tmp/rootshell /system/xbin/procmem`，然后 `/system/xbin/procmem id` 应为 `uid=0(root)`。
- 带参数或多命令写进 `/data/local/tmp/x.sh`（LF 换行）再 `/system/xbin/procmem /data/local/tmp/x.sh`。
- `input keyevent` 直接跑被 `INJECT_EVENTS` 拒绝，放进 root 脚本可执行（26 = 电源键，只能待机/关机，不能唤醒）。

## 极简桌面

- 原桌面 `com.stv.launcher`，`versionCode=20170509`，约 240 MB。
- 自制桌面：`package="com.stv.launcher"`、`android:sharedUserId="android.uid.system"`、`versionCode="20170510"`，`MAIN + HOME/DEFAULT/MONKEY/LEANBACK_LAUNCHER`。
- 安装后必须冷重启让旧进程退出；实测常驻约 26 MB。
- 其它机型/版本必须先查原桌面的包名、`sharedUserId`、签名和 `versionCode`，不能直接套这个 APK。

## 开机广告

1. 在线广告下到 `/fastplay/`，由 `/applications/bin/tvos` 播放。
2. 清掉 `/fastplay` 后，`MSrv_Advert_Player` 会回退播放 `/tvconfig/video.ts`（约 6.39 MB，15 秒）。
3. `tvconfig` 根目录项里 `video.ts` 是 8 字节；改成等长 `video.bk` 后找不到文件即跳过，无需改 `tvos`。
4. 本机 dump 命中块 **1164**（4096 字节块）：
   - 原块 MD5 `7ffb99029e76739b1899316b80f8d890`
   - 改后 MD5 `d276044cce5c9ed565bf05fe9325f00f`
5. 路由器可选屏蔽：`intark.letv.com`、`g3com.cp21.ott.cibntv.net`、`ark.cp21.ott.cibntv.net`。

## ADB 常开

- 属性：`persist.letv.debuggable=1`，落盘 `/data/property/persist.letv.debuggable`。
- 冷启动后不按 147，`adb connect <TV_IP>:5555` 能连即成功。

## App 兼容（Android 4.3 实测）

| 应用 | 包名 | 版本 | 结果 |
| --- | --- | --- | --- |
| 银河奇异果 | `com.gitvdemo.video` | 17.0.0 | 正常 |
| 云视听极光 | `com.ktcp.video` | 20.6.0 | 正常 |
| 云视听小电视 | `com.xiaodianshi.tv.yst` | 1.8.9 | 正常 |
| CIBN 酷喵 | `com.cibn.tv` | 14.0.1.3 | 闪退 |
| CIBN 酷喵旧版 | `com.cibn.tv` | 9.6.1.1 | 正常 |
| Kodi | `org.xbmc.kodi` | 16.1 | 正常 |
| Kodi | `org.xbmc.kodi` | 17.6 | 需要 Android 5.0，装不上 |

保留系统播放器 `com.stv.videoplayer` 与文件管理器 `com.stv.filemanager`。

## 入口与恢复（区分实测/未实测）

- **147 开 ADB（静默，无界面提示）**：遥控器 `信号源 → 1 → 4 → 7`。按对后**不会显示 ADB 开关/提示**，只是实际打开 5555；判断标准只有电脑 `adb connect <TV_IP>:5555` 能连上。6.0.069S 上实测重启后按即可；5.8 恢复出厂后按到信号源列表消失、5555 可连；5.0 按过但当时无网络未当场验证，恢复出厂后 5555 实测可连；8.0 按过一次但只看界面、没查 5555，未完成验证，效果未知。不看界面有没有变化。
- **2580 工程菜单（实测无 ADB 项）**：`信号源 → 2 → 5 → 8 → 0`。只确认 `Factory Mode = OFF`；改成 On 会进老化模式（闪屏/彩条/雪花），且对开 ADB 没帮助。不要点 Factory Reset、Burning Mode、升级、Remote Repair。
- **老化模式退出**：长按遥控器 `静音` 键约 5 秒退出；随后回 2580 把 `Factory Mode` 改回 `OFF`（不改回，下次重启可能再次进入）。
- **Recovery 清数据（实测成功，救过卡 LOGO）**：39 键遥控器 `3 → 6 → 9 → 2 → 电源键`；超摇 3：`设置 → 音量加 → 频道加 → 频道减 → 音量减 → 电源键`。这是清数据，不是强刷固件；会清掉 WiFi 配置和停用状态，救回后要重开 ADB/重新处理。
- **U 盘强刷组合键（尝试过但未成功）**：官方资料写 `3 → 6 → 9 → 5 → 电源键`、`3 → 6 → 9 → 1 → 电源键`。当时准备过 034S `update.zip`（U 盘压成 8G FAT32），并在 `Factory Mode=On` 时按过 `3695`，屏幕是老化彩条/绿屏，从未出现升级界面或进度条；`3691` 未试。实际降级是从系统内 `设置 → 系统更新 → 离线更新` 刷入 034S。
- **TVHelper 临时通道（不是 U 盘，不是 root）**：5.0 上通过 ADB 把重签名的 `tvhelper.apk` 推到 `/sdcard/Download/`，用系统安装器装，拿到 `uid=1000(system)` 执行通道，只能 `pm disable`，不能改 `/system`。5.8 上做好过 v2 方案但最终没用（改走恢复出厂 + 147）；6.0 走 root 之后卸载。
- **官方 034S 包（实测刷过）**：通过系统内离线更新刷入，build 为 `full_mstarnapoli-userdebug 4.3 V640R360C034B07035S 1.1.18 test-keys`（5.0.034S）；刷完后跳过向导曾出现 WiFi 开关异常，设置里恢复出厂后 WiFi 与 5555 均正常。系统会继续 OTA。
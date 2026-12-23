# 设备与固件笔记（实测）

换固件或换批次先重新核对，不要照搬分区名、块号和版本。

## 版本时间线（实测）

| 阶段 | 版本 | 软件版本 / build | 实测结论 |
| --- | --- | --- | --- |
| 原机 | EUI 8.0.080S_0724 | `V2202RCN02C080080B07241S` | ADB 入口被删：2580 没有 adb debug，147 不生效，连点版本号进开发者选项会报错/卡住。**本流程不适用，未验证成功。** |
| 过渡 | EUI 5.0.034S | `5.0.034S`（官方 034S 包元数据 `V640R360C034B07035S`） | 147 能开 ADB；WiFi 开关曾异常，恢复出厂后恢复；系统会自动 OTA。**不推荐停留。** |
| 过渡 | EUI 5.8.045S | `5.8.045S` | 147 需重按/恢复出厂后生效；临时停用过 5 个包，后被 OTA 升到 6.0。 |
| **最终验证** | **EUI 6.0.069S** | `V2202RCN02C060069B04231S`；`full_mstarnapoli-userdebug 4.3 V2202RCN02C060069B04231S 1.1.18 test-keys` | WiFi 正常，147 可开 ADB；Dirty Cow root、精简 `/system`、极简桌面、ADB 常开、清 `/fastplay`、改 `/tvconfig` 全都在此版本完成并验收。 |

只适用于 S40 Air L（S40AirL / 硬件 H5000 / MStar 918 / Android 4.3）的 6.0.069S；其他机型、平台或固件未验证。

## 基本身份

| 项目 | 值 |
| --- | --- |
| 机型 | Letv S40 Air L（S40AirL，硬件 H5000） |
| 平台 | MStar 918（`mstarnapoli`） |
| Android | 4.3（API 18） |
| 原机系统 | EUI 8.0.080S_0724 / `V2202RCN02C080080B07241S` |
| 最终验证系统 | EUI 6.0.069S / `V2202RCN02C060069B04231S` |
| 构建 | `full_mstarnapoli-userdebug 4.3 V2202RCN02C060069B04231S 1.1.18 test-keys` |
| ADB | 5555 |
| 平台证书 | AOSP platform testkey，CN=Android，SHA-256 `C8:A2:E9:BC:CF:59:7C:2F:B6:DC:66:BE:E2:93:FC:13:F2:FC:47:EC:77:BC:6B:2B:0D:52:C1:1F:51:19:2A:B8` |

## 分区（本机实测）

| 节点 | 内容 | 说明 |
| --- | --- | --- |
| `mmcblk0p9` | `/system` | 精简、换桌面相关改动 |
| `mmcblk0p10` | fastplay | 在线广告缓存：`boot/`、`cache/`、`shutdown/`、`adconf.xml`、`playinfo.xml`、`dateconf.xml` |
| `mmcblk0p13` | tvconfig | 32 MB ext4，含 `video.ts`；只改根目录项所在的一个 4096 字节块 |

## 临时 root / procmem

- 每次冷启动后 root 失效，需重打。
- 命令：`/data/local/tmp/dcow2 /data/local/tmp/rootshell /system/xbin/procmem`，然后 `/system/xbin/procmem id` 应为 `uid=0(root)`。
- 带参数或多命令写进 `/data/local/tmp/x.sh`（LF 换行）再 `/system/xbin/procmem /data/local/tmp/x.sh`。
- `input keyevent` 直接跑被 `INJECT_EVENTS` 拒绝，放进 root 脚本可执行（26 = 电源键，只能待机/关机，不能唤醒）。

## 极简桌面

- 原桌面 `com.stv.launcher`，`versionCode=20170509`，约 240 MB。
- 自制桌面：`package="com.stv.launcher"`、`android:sharedUserId="android.uid.system"`、`versionCode="20170510"`，`MAIN + HOME/DEFAULT/MONKEY/LEANBACK_LAUNCHER`。
- 安装后必须冷重启让旧进程退出；实测常驻约 26 MB。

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

- **147 开 ADB（实测开成功，但界面不可见）**：遥控器 `信号源 → 1 → 4 → 7`。按对后**不会显示 ADB 开关/提示**，只是实际打开 5555；判断标准只有电脑 `adb connect <TV_IP>:5555` 能连上。6.0.069S 上重启后按即可；5.0/5.8 表现不稳定（有版本要慢按或恢复出厂后才生效）；8.0 不生效。
- **2580 工程菜单（实测无 ADB 项）**：`信号源 → 2 → 5 → 8 → 0`。只确认 `Factory Mode = OFF`；改成 On 会进彩条/老化模式，且对开 ADB 没帮助。不要点 Factory Reset、Burning Mode、升级、Remote Repair。
- **Recovery 清数据（实测成功，救过卡 LOGO）**：39 键遥控器待机状态 `3 → 6 → 9 → 2 → 电源键`；超摇 3：`设置 → 音量加 → 频道加 → 频道减 → 音量减 → 电源键`。这是清数据，不是强刷固件；会清掉 WiFi 配置和停用状态，救回后要重开 ADB/重新处理。
- **U 盘强刷组合键（仅官方资料，未实测）**：`3 → 6 → 9 → 5 → 电源键`、`3 → 6 → 9 → 1 → 电源键`。本次降级实际用的是系统内 `设置 → 系统更新 → 离线更新` 官方 034S 包；U 盘组合键不是已跑通路径。
- **官方 034S 包（实测刷过）**：通过系统内离线更新刷入，版本为 5.0.034S；之后系统会继续 OTA 升级。
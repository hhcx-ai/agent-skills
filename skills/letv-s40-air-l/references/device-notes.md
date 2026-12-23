# 设备与固件笔记（实测）

换固件或换批次先重新核对，不要照搬分区名、块号和版本。

## 先确认是不是这台

| 项目 | 实测值 |
| --- | --- |
| 产品名称 / 机型 | `S40AirL` / Letv S40 Air L |
| 硬件版本 | `H5000` |
| 平台 | MStar 918（`mstarnapoli`） |
| Android | 4.3（API 18） |
| 原机 EUI | `8.0.080S_0724` |
| 原机软件版本 | `V2202RCN02C080080B07241S` |
| 最终验证 EUI | `6.0.069S` |
| 最终验证软件版本 | `V2202RCN02C060069B04231S` |
| 最终 build | `full_mstarnapoli-userdebug 4.3 V2202RCN02C060069B04231S 1.1.18 test-keys` |
| ADB | 5555 |
| 平台证书 | AOSP platform testkey，CN=Android，SHA-256 `C8:A2:E9:BC:CF:59:7C:2F:B6:DC:66:BE:E2:93:FC:13:F2:FC:47:EC:77:BC:6B:2B:0D:52:C1:1F:51:19:2A:B8` |

查看方式：`设置 → 关于` 看产品名称/硬件版本/EUI/软件版本；ADB 通时看 `getprop ro.product.model`、`getprop ro.build.display.id`、`getprop ro.build.version.release`。

## 版本时间线（实测）

| 阶段 | 版本 | 软件版本 / build | 实测结论 |
| --- | --- | --- | --- |
| 原机 | EUI 8.0.080S_0724 | `V2202RCN02C080080B07241S` | **没有可见 ADB 入口**：2580 没 adb debug，开发者选项空壳/报错。**147 当时未验证**；147 无界面提示，是否能把 5555 静默打开未知。整套 root 流程未在 8.0 验证。 |
| 过渡 | EUI 5.0.034S | `5.0.034S`（官方 034S 包元数据 `V640R360C034B07035S`） | 从 8.0 通过系统内离线更新降到此版。147 实测能开 ADB；跳过开机向导后 WiFi 开关打不开，设置里恢复出厂后 WiFi 正常；系统会自动 OTA。当时只做表面停用、没走 root。 |
| 过渡 | EUI 5.8.045S | `5.8.045S` | 被 OTA 升到此版。147 实测能开 ADB（恢复出厂后）；当时只 `pm disable` 5 个包，没走 root，重启后被 `/data/.autoupdate` 重装并又 OTA 到 6.0。 |
| **最终验证** | **EUI 6.0.069S** | `V2202RCN02C060069B04231S`；`full_mstarnapoli-userdebug 4.3 V2202RCN02C060069B04231S 1.1.18 test-keys` | 147 可开 ADB；Dirty Cow root、精简 `/system`、极简桌面、ADB 常开、清 `/fastplay`、改 `/tvconfig` 全都在此版本完成并验收。 |

说明：5.0 / 5.8 当时反复被 OTA 覆盖，是因为没先处理系统升级、也没走 root 删 `/system` 的正确路线，不代表这两个版本不能用。若要在 5.x 停留：先处理 `systemupgrade`、`/data/.autoupdate`、`/cache/update.zip` 等 OTA 入口，再按最终 root 流程验证（未实测）。

## 其他机型/版本怎么参考

| 情况 | 建议 |
| --- | --- |
| 同 S40 Air L、同 6.0.069S | 可参考本仓库流程；写 `/system`、`/tvconfig` 前仍要重查分区/块号和 MD5。 |
| 同 S40 Air L、不同版本 | 先记录版本并测试 147 + `adb connect <TV_IP>:5555`；8.0 无可见入口且 147 未验证，不要直接断言行或不行；5.x 先防 OTA 再按 root 路线验证。不要盲目再降级。 |
| 其他 918 机型（S40 Air 非 L、S50 Air、S43 Air、X3-40/X3-43 等） | 只参考方法，不照搬参数。重新核对：完整型号/硬件版本、`ro.build.display.id`、分区表（`ls -l /dev/block/platform/*/by-name/` 或 `cat /proc/partitions`）、platform 签名、原桌面包名/`sharedUserId`/`versionCode`、Dirty Cow 是否适用、`/tvconfig` 布局。 |
| 928 / 938 平台或其它 Android 版本 | 不适用。平台/Android 不同，ADB、root 漏洞、分区、桌面签名方案都要重新找；只借用“先核对版本 → 147 静默验证 → 备份 → root → 改系统/桌面 → 验收”的顺序。 |
| 型号未知 | 先看铭牌和设置页确认身份；未确认前不要写分区、不要装本仓库的桌面 APK。 |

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

- **147 开 ADB（静默，无界面提示）**：遥控器 `信号源 → 1 → 4 → 7`。按对后**不会显示 ADB 开关/提示**，只是实际打开 5555；判断标准只有电脑 `adb connect <TV_IP>:5555` 能连上。6.0.069S 上实测重启后按即可；5.0 可用；5.8 需重按/恢复出厂后生效；8.0 当时未验证，效果未知。
- **2580 工程菜单（实测无 ADB 项）**：`信号源 → 2 → 5 → 8 → 0`。只确认 `Factory Mode = OFF`；改成 On 会进老化模式（闪屏/彩条/雪花），且对开 ADB 没帮助。不要点 Factory Reset、Burning Mode、升级、Remote Repair。
- **老化模式退出**：长按遥控器 `静音` 键约 5 秒退出；随后回 2580 把 `Factory Mode` 改回 `OFF`（不改回，下次重启可能再次进入）。
- **Recovery 清数据（实测成功，救过卡 LOGO）**：39 键遥控器待机状态 `3 → 6 → 9 → 2 → 电源键`；超摇 3：`设置 → 音量加 → 频道加 → 频道减 → 音量减 → 电源键`。这是清数据，不是强刷固件；会清掉 WiFi 配置和停用状态，救回后要重开 ADB/重新处理。
- **U 盘强刷组合键（仅官方资料，未实测）**：`3 → 6 → 9 → 5 → 电源键`、`3 → 6 → 9 → 1 → 电源键`。当时为降 5.0 准备过 034S `update.zip` 和强刷键，但最终是从系统内 `设置 → 系统更新 → 离线更新` 刷入；强刷键不是跑通路径。
- **U 盘安装 TVHelper（当时走过，非最终方案）**：5.8 上 ADB 不通时，用 U 盘装过自制的 `tvhelper_v2.apk` 来以系统身份跑脚本；后来恢复出厂、6.0 上走 root 后这个临时工具被卸载，不是最终流程。
- **官方 034S 包（实测刷过）**：通过系统内离线更新刷入，版本为 5.0.034S；之后系统会继续 OTA 升级。
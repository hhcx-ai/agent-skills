# 设备与固件笔记（实测）

换固件或换批次先重新核对，不要照搬分区名、块号和版本。

## 基本身份

| 项目 | 值 |
| --- | --- |
| 机型 | Letv S40 Air L |
| 平台 | MStar 918（`mstarnapoli`） |
| Android | 4.3（API 18） |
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

## 入口与恢复

- 开 ADB：遥控器 **信号源 → 1 → 4 → 7**（部分版本无效）。
- Recovery 清数据：39 键遥控器 **3 → 6 → 9 → 2 → 电源键**；超摇 3 **设置 → 音量加 → 频道加 → 频道减 → 音量减 → 电源键**。
- 工程菜单：**信号源 → 2 → 5 → 8 → 0**，确认 `Factory Mode = OFF`。
- 官方 U 盘包可救回；刷回后可能被 OTA 升级。
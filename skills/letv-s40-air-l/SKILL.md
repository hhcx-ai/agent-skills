---
name: letv-s40-air-l
description: 针对老乐视电视（已验证 Letv S40 Air L / MStar 918 / Android 4.3 / build V2202RCN02C060069B04231S）去开机广告、精简系统、永久开启 ADB、用平台签名极简桌面替换原桌面，以及救砖和安装 Android 4.3 兼容 App 的实战 skill。用户提到乐视电视精简、15 秒广告、极简桌面、ADB 常开/147、Dirty Cow、procmem、tvconfig/video.ts、fastplay、persist.letv.debuggable、S40 Air L 刷机/去预装时使用。
---

# 乐视 S40 Air L 改造

## 原则

- 动手前先读 `references/pitfalls.md`；设备和分区事实见 `references/device-notes.md`；完整命令见 `references/playbook.md`。
- 先核对 `ro.build.display.id`、当前桌面包、ADB 状态，再操作。
- 顺序固定：**先保住原桌面和备份 → 再精简 → 换桌面 → ADB 常开 → 最后改 tvconfig**。
- 换固件/批次要重新确认分区和块号，不照搬 1164。

## 红线

1. 不要先停用/卸载 `com.stv.launcher`，会卡 LOGO。用同包名、同 `sharedUserId`、平台签名、`versionCode` 更高的替身覆盖安装。
2. 不用 `adb reboot`，曾导致半关机、`/data` 只读。用遥控器/电源开关冷重启。
3. 2580 工程菜单的 `Factory Mode` 保持 `OFF`；改成 On 会进彩条/老化模式。
4. 改 `/system`、`/tvconfig` 前必须整块备份并核对 MD5。
5. 不把私有平台密钥、系统镜像、第三方 APK 提交进仓库。

## 步骤

### 1. 确认设备与 ADB

```powershell
adb connect <TV_IP>:5555
adb -s <TV_IP>:5555 shell "getprop ro.build.display.id; getprop ro.product.model; getprop persist.letv.debuggable"
adb -s <TV_IP>:5555 shell "dumpsys package com.stv.launcher | grep -E 'versionCode|codePath'"
```

- 构建号应为文首所列；不是就先重新评估。
- 连不上：遥控器按 **信号源 → 1 → 4 → 7**（147）。仍不行看 `references/pitfalls.md` 的“ADB / root 的坑”。

### 2. 临时 root

用 Dirty Cow 把 `/system/xbin/procmem` 替换为 root 替身：

```powershell
adb push dcow2 rootshell /data/local/tmp/
adb shell "chmod 755 /data/local/tmp/dcow2 /data/local/tmp/rootshell"
adb shell "/data/local/tmp/dcow2 /data/local/tmp/rootshell /system/xbin/procmem"
adb shell "/system/xbin/procmem id"
```

确认输出 `uid=0(root)`。每次冷重启后要重打。带参数或多命令写成 `/data/local/tmp/*.sh`（LF 换行）再 `procmem /data/local/tmp/x.sh` 执行。

### 3. 备份

整块备份并拉回电脑核对 MD5：

- `/dev/block/mmcblk0p9` → system
- `/dev/block/mmcblk0p10` → fastplay
- `/dev/block/mmcblk0p13` → tvconfig

脚本见 `references/playbook.md` 第 3 节。

### 4. 精简预装（可选，高风险）

- 先 `pm disable <包>`，冷重启确认桌面、设置、信号源、文件管理器、播放器正常；再删除/停用其余预装。
- 保留：`com.stv.launcher`（新桌面）、设置、信号源管理、`com.stv.filemanager`、`com.stv.videoplayer`、输入法/LeKey、必要 system 组件。
- 不要动 `framework.jar`、`services.jar`、`lib`、`build.prop`。
- 具体命令见 `references/playbook.md` 第 4 节。

### 5. 替换极简桌面

- 源码在 `assets/launcher/`，构建/签名见 `references/launcher-build.md`。
- 必须满足：`package="com.stv.launcher"`、`sharedUserId="android.uid.system"`、平台签名、`versionCode` 高于 20170509（当前为 20170510）。
- 安装：

```powershell
adb push launcher_signed.apk /data/local/tmp/launcher.apk
adb shell '/system/xbin/procmem "pm install -r /data/local/tmp/launcher.apk"'
adb shell '/system/xbin/procmem "pm path com.stv.launcher"'
```

- 安装后旧桌面进程仍在内存，**必须冷重启**；不要用 force-stop 代替。重启后焦点应为 `com.stv.launcher/.activity.Launcher`。
- 卡 LOGO 的救法见 `references/pitfalls.md`。

### 6. ADB 常开

```powershell
adb shell '/system/xbin/procmem "setprop persist.letv.debuggable 1"'
adb shell "getprop persist.letv.debuggable"
```

确认 `/data/property/persist.letv.debuggable` 内容为 `1`。冷重启后不按 147，直接 `adb connect <TV_IP>:5555` 能连上即成功。

### 7. 去 15 秒开机广告

1. 清 `/fastplay` 缓存：`boot/`、`cache/`、`shutdown/`、`adconf.xml`、`playinfo.xml`、`dateconf.xml`。重启看是否还播；可选在路由器屏蔽 `intark.letv.com`、`g3com.cp21.ott.cibntv.net`、`ark.cp21.ott.cibntv.net`。
2. 若仍播放，根因是 `/applications/bin/tvos` 找不到在线广告时回退播放 `/tvconfig/video.ts`。本机命中块 1164，不要改 `tvos` 二进制。
3. 在电脑上生成补丁：

```bash
python scripts/tvconfig_patch.py check tvconfig.img
python scripts/tvconfig_patch.py patch tvconfig.img -o tvconfig_patched.img --block-out tvcfgblk.bin
```

4. 把 `tvcfgblk.bin` 推到电视，通过 root 脚本 `busybox dd if=/data/local/tmp/tvcfgblk.bin of=/dev/block/mmcblk0p13 bs=4096 seek=<块号> conv=notrunc`，`sync` 后回读该块 MD5 比对。命令模板见 `references/playbook.md` 第 7 节。
5. 冷重启验收：无 15 秒广告，`/tvconfig/video.bk` 存在，桌面/Wi-Fi/信号源正常。

### 8. 装 App 与验收

- Kodi 用 16.1（17.6 要求 Android 5.0）；优酷用 9.6.1.1；爱奇艺 TV 17.0.0、腾讯 TV 20.6.0、B 站 TV 1.8.9 实测可启动。
- ADB 常开后直接 `adb push` + `procmem "pm install -r"`，一次装一个，启动确认存活再装下一个。
- 最终检查：桌面焦点正确、`persist.letv.debuggable=1`、`adbd` running、`video.ts` 不存在、`/fastplay` 无广告文件、无异常第三方驻留。
- 清理 `/data/local/tmp` 临时文件。待机后 ADB 断开且无法唤醒，开机仍需遥控器/红外。

## 参考文件

- `references/device-notes.md` — 设备、分区、广告链路、兼容版本
- `references/playbook.md` — 每步完整命令
- `references/pitfalls.md` — 红线、失败路径、救砖
- `references/launcher-build.md` — 极简桌面编译、签名、安装
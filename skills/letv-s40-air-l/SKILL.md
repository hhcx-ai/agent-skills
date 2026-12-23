---
name: letv-s40-air-l
description: 针对老乐视电视做去开机广告、精简系统、永久开启 ADB、平台签名极简桌面替换和救砖的实战 skill。仅最终验证过 Letv S40 Air L（S40AirL / H5000 / MStar 918 / Android 4.3）的 EUI 6.0.069S（build V2202RCN02C060069B04231S）；原机 EUI 8.0.080S 无可视 ADB 入口，147 按过一次但未核对 5555、未完成验证。用户提到乐视 S40 Air L、15 秒广告、极简桌面、ADB 常开/147、2580、Dirty Cow、procmem、tvconfig/video.ts、fastplay、persist.letv.debuggable 时使用。
---

# 乐视 S40 Air L 改造

## 机型与版本前提（先核对，别套错）

- **实测机器**：产品名 `S40AirL` / 硬件 `H5000` / MStar 918（`mstarnapoli`）/ Android 4.3；原机 **EUI 8.0.080S_0724**，软件版本 `V2202RCN02C080080B07241S`。
- **唯一最终验证版本**：**EUI 6.0.069S**，软件版本 `V2202RCN02C060069B04231S`，build `full_mstarnapoli-userdebug 4.3 V2202RCN02C060069B04231S 1.1.18 test-keys`。是经 OTA 到此版、又用 3692 清数据回到恢复出厂的 6.0.069S；下面“最终实际步骤”都在这个版本完成并验收。
- **原机 8.0.080S**：没有可见 ADB 入口（2580 没 adb debug、开发者选项空壳/报错）；**147 按过一次，但当时只看界面、没查 5555，不算验证过**，是否能把 5555 静默打开未知，整套流程未在 8.0 验证。
- **5.0.034S / 5.8.045S**：中间版本；5.0 按过 147 但当时无网，恢复出厂后 5555 实测可连；5.8 恢复出厂后 147 可连、期间 WiFi 正常。当时只做 `pm disable`、没走 root 路线、也没处理 OTA，所以反复被重装/升级，不能据此说版本不能改造。想停在 5.x 用最终方法：先防 OTA，再按 root 路线做（未验证）。
- 只完整验证过 S40 Air L / 918 / Android 4.3 的 6.0.069S。注意 `ro.product.model` 只返回 `Letv_S40_Air`；本机无红灯、右侧只有一个开关机键。其它机型/版本/批次先看 `references/device-notes.md`，不要照搬分区号、块号、按键和桌面版本。

## 原则

- 先核对 `ro.build.display.id` 是否为 `V2202RCN02C060069B04231S`；不是就停下，按 `references/device-notes.md` 重新评估。
- 动手前读 `references/pitfalls.md`；设备与版本事实见 `references/device-notes.md`；命令见 `references/playbook.md`。
- 顺序固定：**保住原桌面和备份 → 精简 `/system` → 换桌面 → ADB 常开 → 最后改 `/tvconfig`**。

## 红线

1. 不要先停用/卸载 `com.stv.launcher`，会卡 LOGO。用同包名、同 `sharedUserId`、平台签名、`versionCode` 更高的极简桌面覆盖安装。
2. 不用 `adb reboot`，曾导致半关机、`/data` 只读。用遥控器/电源开关冷重启。
3. 2580 的 `Factory Mode` 保持 `OFF`；改成 On 会进老化模式（闪屏/彩条/雪花）。恢复：长按遥控器 `静音` 键约 5 秒退出，再进 2580 改回 `OFF`（不改回重启会复发）。
4. 改 `/system`、`/tvconfig` 前必须整块备份并核对 MD5。
5. 不把私有平台密钥、系统镜像、第三方 APK 提交进仓库。

## 步骤

### 1. 核对版本并确认 ADB

```powershell
adb connect <TV_IP>:5555
adb -s <TV_IP>:5555 shell "getprop ro.build.display.id; getprop ro.product.model; getprop persist.letv.debuggable"
adb -s <TV_IP>:5555 shell "dumpsys package com.stv.launcher | grep -E 'versionCode|codePath'"
```

- `ro.build.display.id` 应为 `full_mstarnapoli-userdebug 4.3 V2202RCN02C060069B04231S 1.1.18 test-keys`。
- 连不上就按遥控器 `信号源 → 1 → 4 → 7`（147）。**147 没有可见开关/提示，只是把 ADB 5555 打开**；不要等界面提示，直接 `adb connect` 验证。信号源列表可能消失也可能不变，不能靠界面判断。8.0 当时按过一次但没查 5555，不等于已判定无效。
- 2580（`信号源 → 2 → 5 → 8 → 0`）在这台 8.0/5.0 上都没有 ADB 开关，不用翻；只用于确认 `Factory Mode=OFF`。

### 2. 临时 root

```powershell
adb push dcow2 rootshell /data/local/tmp/
adb shell "chmod 755 /data/local/tmp/dcow2 /data/local/tmp/rootshell"
adb shell "/data/local/tmp/dcow2 /data/local/tmp/rootshell /system/xbin/procmem"
adb shell "/system/xbin/procmem id"
```

确认输出 `uid=0(root)`。每次冷重启后要重打。带参数或多命令写成 `/data/local/tmp/*.sh`（LF）再 `procmem /data/local/tmp/x.sh`。

### 3. 备份

整块备份并拉回电脑核对 MD5：`mmcblk0p9`（system）、`mmcblk0p10`（fastplay）、`mmcblk0p13`（tvconfig）。脚本见 `references/playbook.md` 第 3 节。

### 4. 精简 `/system`（先验证再删）

- 先 `pm disable` 验证一个开机周期：桌面、设置、信号源、文件管理器、播放器都正常，再动手删。
- 最终做法是 root 下删除 `/system/app` 里确认无用的预装 apk、删除 `/system/etc/installpkg.conf`、清理 `/system/plugin`。只停用不留根，OTA/兜底重装会复活。
- 也可以离线用 `scripts/apply_system_patch.py sys_orig.img -o sys_slim.img` 生成当时实测的精简 `system` 镜像（只接受原版 6.0.069S dump，MD5 校验）；写回仍需 root `dd`。
- 保留：`com.stv.launcher`、设置、信号源管理、`com.stv.filemanager`、`com.stv.videoplayer`、输入法/LeKey、必要 system 组件。
- 不要动 `framework.jar`、`services.jar`、`lib`、`build.prop`。

### 5. 替换极简桌面

- 源码在 `assets/launcher/`，构建/签名见 `references/launcher-build.md`。
- 必须满足：`package="com.stv.launcher"`、`sharedUserId="android.uid.system"`、平台签名、`versionCode` 高于 20170509（现为 20170510）。
- 安装后旧桌面进程仍在内存，**必须冷重启**；不要用 force-stop 代替。重启后焦点应为 `com.stv.launcher/.activity.Launcher`。

### 6. ADB 常开

```powershell
adb shell '/system/xbin/procmem "setprop persist.letv.debuggable 1"'
adb shell "getprop persist.letv.debuggable"
```

确认 `/data/property/persist.letv.debuggable` 内容为 `1`。冷重启后不按 147，直接 `adb connect <TV_IP>:5555` 能连上即成功。

### 7. 去 15 秒开机广告

1. 清 `/fastplay` 缓存：`boot/`、`cache/`、`shutdown/`、`adconf.xml`、`playinfo.xml`、`dateconf.xml`。重启看是否还播；可选在路由器屏蔽 `intark.letv.com`、`g3com.cp21.ott.cibntv.net`、`ark.cp21.ott.cibntv.net`。
2. 若仍播放，根因是 `/applications/bin/tvos` 找不到在线广告时回退播放 `/tvconfig/video.ts`（约 15 秒）。不要改 `tvos` 二进制。
3. 生成补丁并写回单个块：

```bash
python scripts/tvconfig_patch.py check tvconfig.img
python scripts/tvconfig_patch.py patch tvconfig.img -o tvconfig_patched.img --block-out tvcfgblk.bin
```

把 `tvcfgblk.bin` 推到电视，用 root 脚本 `busybox dd if=/data/local/tmp/tvcfgblk.bin of=/dev/block/mmcblk0p13 bs=4096 seek=<块号> conv=notrunc`，`sync` 后回读该块 MD5 比对（本机块号 1164，改后 MD5 `d276044cce5c9ed565bf05fe9325f00f`）。冷重启验收。

### 8. 装 App 与验收

- Kodi 16.1（17.6 要求 Android 5.0）；优酷 9.6.1.1；爱奇艺 TV 17.0.0、腾讯 TV 20.6.0、B 站 TV 1.8.9 实测可启动。
- 最终检查：桌面焦点正确、`persist.letv.debuggable=1`、`adbd` running、`video.ts` 不存在、`/fastplay` 无广告文件、无异常第三方驻留。
- 待机后 ADB 断开且无法唤醒，开机仍需遥控器/红外。

## 救砖 / Recovery

- 卡 LOGO：39 键遥控器 `3 → 6 → 9 → 2 → 电源键` 进 Recovery 清数据（实测有效，救过停用原桌面导致的卡 LOGO）；超摇 3：`设置 → 音量加 → 频道加 → 频道减 → 音量减 → 电源键`。会清掉配置和停用状态。
- 2580 只确认 `Factory Mode=OFF`，别点 Factory Reset/Burning Mode；误开 Factory Mode 进老化模式时，长按遥控器静音键约 5 秒退出，再回 2580 改回 `OFF`。
- U 盘 034S 包实际走 `设置 → 系统更新 → 离线更新`；`3695` 按过但没进升级界面，`3691` 未试，不要把这两组键当已验证的救砖路径。

## 参考文件

- `references/device-notes.md` — 机型身份、版本时间线、其他机型参考、分区、广告链路
- `references/playbook.md` — 每步完整命令
- `references/pitfalls.md` — 红线、弯路、救砖
- `references/launcher-build.md` — 极简桌面编译、签名、安装
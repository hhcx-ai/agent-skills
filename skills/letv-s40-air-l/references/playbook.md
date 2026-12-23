# 完整操作手册（Letv S40 Air L）

`<TV_IP>` 换成电视实际 IP；`$adb` 换成你的 `adb` 路径。脚本一律用 LF 换行。

> 先核对版本：本手册只在 **EUI 6.0.069S / `V2202RCN02C060069B04231S`** 上验证成功。其它版本先看 `references/device-notes.md`，不要直接套；原机 EUI 8.0.080S 没有可见 ADB 入口，147 按过一次但没查 5555，未完成验证。

## 1. 连接与确认

```powershell
$adb = "adb"
$tv = "<TV_IP>:5555"
& $adb connect $tv
& $adb -s $tv shell "getprop ro.build.display.id; getprop ro.product.model; getprop persist.letv.debuggable"
& $adb -s $tv shell "dumpsys package com.stv.launcher | busybox grep -E 'versionCode|versionName|codePath'"
```

- `ro.build.display.id` 应为 `full_mstarnapoli-userdebug 4.3 V2202RCN02C060069B04231S 1.1.18 test-keys`；不是这个版本就停下，按 `references/device-notes.md` 的适用表重新评估（8.0 没有可见入口，147 按过一次但没查 5555、未完成验证；5.x 先处理 OTA 再验证）。
- 连不上时遥控器按 `信号源 → 1 → 4 → 7`（147）。**147 没有可见开关/提示，只是实际打开 5555**；按完直接再 `adb connect`，不能靠屏幕判断。
- 2580（`信号源 → 2 → 5 → 8 → 0`）没有 ADB 开关，只确认 `Factory Mode=OFF`。
- 记下原桌面的 `versionCode`、`codePath`。

## 2. 临时 root

把适用于该机的 Dirty Cow 工具（`dcow2`、`rootshell`，本仓库不附带二进制）推到电视：

```powershell
& $adb -s $tv push .\dcow2 /data/local/tmp/dcow2
& $adb -s $tv push .\rootshell /data/local/tmp/rootshell
& $adb -s $tv shell "chmod 755 /data/local/tmp/dcow2 /data/local/tmp/rootshell"
& $adb -s $tv shell "/data/local/tmp/dcow2 /data/local/tmp/rootshell /system/xbin/procmem"
& $adb -s $tv shell "/system/xbin/procmem id"
```

看到 `uid=0(root)` 才继续。冷重启后要重打。需要多命令时写成 `/data/local/tmp/x.sh`，`chmod 755`，再 `procmem /data/local/tmp/x.sh`；输出文件先 `touch` 并 `chmod 666`。

## 3. 备份三个分区

`dump.sh`：

```sh
#!/system/bin/sh
busybox dd if=/dev/block/mmcblk0p9  of=/data/local/tmp/sys_orig.img  bs=1M
busybox dd if=/dev/block/mmcblk0p10 of=/data/local/tmp/fastplay.img  bs=1M
busybox dd if=/dev/block/mmcblk0p13 of=/data/local/tmp/tvconfig.img bs=1M
sync
ls -l /data/local/tmp/sys_orig.img /data/local/tmp/fastplay.img /data/local/tmp/tvconfig.img > /data/local/tmp/dump_done.txt
```

```powershell
& $adb -s $tv push .\dump.sh /data/local/tmp/dump.sh
& $adb -s $tv shell "chmod 755 /data/local/tmp/dump.sh; touch /data/local/tmp/dump_done.txt; chmod 666 /data/local/tmp/dump_done.txt"
& $adb -s $tv shell "/system/xbin/procmem /data/local/tmp/dump.sh"
& $adb -s $tv shell "busybox cat /data/local/tmp/dump_done.txt"
& $adb -s $tv pull /data/local/tmp/sys_orig.img .\sys_orig.img
& $adb -s $tv pull /data/local/tmp/fastplay.img .\fastplay.img
& $adb -s $tv pull /data/local/tmp/tvconfig.img .\tvconfig.img
Get-FileHash .\sys_orig.img,.\fastplay.img,.\tvconfig.img -Algorithm MD5 | Format-Table
```

备份落盘后再继续。后续删掉电视上的大镜像：`rm -f /data/local/tmp/sys_orig.img /data/local/tmp/fastplay.img /data/local/tmp/tvconfig.img`。

## 4. 精简预装（先验证再删）

先列系统包：

```powershell
& $adb -s $tv shell "pm list packages -s"
& $adb -s $tv shell "ls /system/app; ls /system/plugin"
```

`pm_disable.sh`：

```sh
#!/system/bin/sh
pm disable <包名1>
pm disable <包名2>
```

```powershell
& $adb -s $tv push .\pm_disable.sh /data/local/tmp/pm_disable.sh
& $adb -s $tv shell "chmod 755 /data/local/tmp/pm_disable.sh"
& $adb -s $tv shell "/system/xbin/procmem /data/local/tmp/pm_disable.sh"
```

冷重启观察：桌面、设置、信号源、文件管理器、播放器正常，再确认删除清单。**最终做法是在 root 下直接删除 `/system/app` 里对应 apk、删除 `/system/etc/installpkg.conf`、清理 `/system/plugin`**；只 `pm disable` 会被 OTA/兜底服务重装复活。删前先把拟删 apk 拉回电脑留底，白名单见 `SKILL.md`。

```sh
# 示例：root 下按确认后的清单删，不要整目录清空
rm -f /system/app/<已确认的apk>
rm -f /system/etc/installpkg.conf
rm -rf /system/plugin/<已确认的插件目录>
sync
```

## 5. 替换极简桌面

编译/签名见 `references/launcher-build.md`，得到 `launcher_signed.apk` 后：

```powershell
& $adb -s $tv push .\launcher_signed.apk /data/local/tmp/launcher.apk
& $adb -s $tv shell "md5sum /data/local/tmp/launcher.apk"
& $adb -s $tv shell '/system/xbin/procmem "pm install -r /data/local/tmp/launcher.apk"'
& $adb -s $tv shell '/system/xbin/procmem "pm path com.stv.launcher"'
& $adb -s $tv shell '/system/xbin/procmem "dumpsys package com.stv.launcher | busybox grep -E versionCode|versionName|codePath"'
```

`versionCode` 应为 `20170510`，`codePath` 指向 `/data/app/...`。安装后**冷重启**（关电源开关/拔电 10 秒），重启后确认焦点：

```powershell
& $adb -s $tv shell '/system/xbin/procmem "dumpsys window | busybox grep -E mCurrentFocus|mFocusedApp"'
```

应显示 `com.stv.launcher/.activity.Launcher`。

## 6. ADB 常开

```powershell
& $adb -s $tv shell '/system/xbin/procmem "setprop persist.letv.debuggable 1"'
& $adb -s $tv shell "getprop persist.letv.debuggable"
& $adb -s $tv shell '/system/xbin/procmem "ls -l /data/property/persist.letv.debuggable; cat /data/property/persist.letv.debuggable"'
```

冷重启后不按 147，直接：

```powershell
& $adb disconnect
& $adb connect <TV_IP>:5555
& $adb -s <TV_IP>:5555 shell "getprop persist.letv.debuggable; getprop init.svc.adbd"
```

返回 `1` 且 `adbd` 为 `running` 即成功。

## 7. 去 15 秒开机广告

### 7.1 清 `/fastplay`

`clean_fastplay.sh`：

```sh
#!/system/bin/sh
rm -rf /fastplay/boot /fastplay/cache /fastplay/shutdown
rm -f /fastplay/adconf.xml /fastplay/playinfo.xml /fastplay/dateconf.xml
sync
ls -laR /fastplay > /data/local/tmp/fastplay_after.txt 2>&1
```

执行后冷重启观察。若仍有广告，做 7.2。

### 7.2 把 `tvconfig/video.ts` 改名为 `video.bk`

```powershell
python scripts\tvconfig_patch.py check .\tvconfig.img
python scripts\tvconfig_patch.py patch .\tvconfig.img -o .\tvconfig_patched.img --block-out .\tvcfgblk.bin
```

记下脚本输出的 `fs_block`（本机为 1164）。`apply_tvcfg.sh` 中 `<BLOCK>` 换成该块号：

```sh
#!/system/bin/sh
busybox dd if=/data/local/tmp/tvcfgblk.bin of=/dev/block/mmcblk0p13 bs=4096 seek=<BLOCK> conv=notrunc 2>/data/local/tmp/dd.log
sync
busybox dd if=/dev/block/mmcblk0p13 bs=4096 skip=<BLOCK> count=1 2>/dev/null | busybox md5sum > /data/local/tmp/v_blk.txt 2>&1
```

```powershell
& $adb -s $tv push .\tvcfgblk.bin /data/local/tmp/tvcfgblk.bin
& $adb -s $tv push .\apply_tvcfg.sh /data/local/tmp/apply_tvcfg.sh
& $adb -s $tv shell "chmod 755 /data/local/tmp/apply_tvcfg.sh; touch /data/local/tmp/dd.log /data/local/tmp/v_blk.txt; chmod 666 /data/local/tmp/dd.log /data/local/tmp/v_blk.txt"
& $adb -s $tv shell "/system/xbin/procmem /data/local/tmp/apply_tvcfg.sh"
& $adb -s $tv shell "busybox cat /data/local/tmp/dd.log /data/local/tmp/v_blk.txt"
```

回读块 MD5 应等于脚本输出的改后 MD5（本机 `d276044cce5c9ed565bf05fe9325f00f`）。冷重启验收：无 15 秒广告，桌面/Wi-Fi/信号源正常。

可选：路由器屏蔽 `intark.letv.com`、`g3com.cp21.ott.cibntv.net`、`ark.cp21.ott.cibntv.net`。

## 8. 安装 Kodi / 视频 App

```powershell
& $adb -s $tv push .\app.apk /data/local/tmp/app.apk
& $adb -s $tv shell '/system/xbin/procmem "pm install -r /data/local/tmp/app.apk"'
& $adb -s $tv logcat -c
& $adb -s $tv shell '/system/xbin/procmem "monkey -p <pkg> -c android.intent.category.LAUNCHER 1"'
Start-Sleep 12
& $adb -s $tv shell "ps | busybox grep <pkg>"
& $adb -s $tv logcat -d | Select-String -Pattern "FATAL|AndroidRuntime|died|SIG: 9"
```

一次装一个，验证存活再装下一个；测完 `am force-stop <pkg>`。版本见 `references/device-notes.md`。

## 9. 最终验收

```powershell
& $adb connect <TV_IP>:5555
& $adb -s <TV_IP>:5555 shell "getprop persist.letv.debuggable; getprop init.svc.adbd"
& $adb -s <TV_IP>:5555 shell '/system/xbin/procmem "dumpsys window | busybox grep -E mCurrentFocus|mFocusedApp"'
& $adb -s <TV_IP>:5555 shell "busybox ls -la /tvconfig | busybox grep video; cat /fastplay/playinfo.xml 2>/dev/null | busybox head -40"
& $adb -s <TV_IP>:5555 shell "pm list packages -3"
```

确认桌面焦点正确、`persist.letv.debuggable=1`、`adbd` running、`/tvconfig/video.bk` 存在且无 `video.ts`、`/fastplay` 无广告配置、第三方 App 只有预期的几个。清理 `/data/local/tmp` 临时文件。

## 10. 卡 LOGO / 按键救砖边界

- **Recovery 清数据（实测有效）**：39 键遥控器 `3 → 6 → 9 → 2 → 电源键`；超摇 3：`设置 → 音量加 → 频道加 → 频道减 → 音量减 → 电源键`。停用原桌面卡 LOGO 后靠这个救回；会清掉 WiFi 配置和停用状态，救回后要重开 ADB 并重做改动。
- **2580 工程菜单**：`信号源 → 2 → 5 → 8 → 0`，只把 `Factory Mode` 确认回 `OFF`；不要点 Factory Reset、Burning Mode、升级、Remote Repair。如果误开 `Factory Mode` 进了老化模式（闪屏/彩条/雪花），先长按遥控器 `静音` 键约 5 秒退出，再回 2580 改回 `OFF`。
- **U 盘强刷键（试过但未成功）**：官方资料写 `3 → 6 → 9 → 5 → 电源键`、`3 → 6 → 9 → 1 → 电源键`。当时准备过 034S `update.zip` 并把 U 盘压成 8G FAT32；在 `Factory Mode=On` 时按过 `3695`，屏幕是老化彩条/绿屏，从未出现升级界面或进度条；`3691` 未试。实际降级走的是系统内 `设置 → 系统更新 → 离线更新` 官方 034S 包。
- **TVHelper 不是 U 盘安装**：5.0 上是 ADB 推到 `/sdcard/Download/` 再用系统安装器装，拿到的只是 `uid=1000(system)`，不是 root；5.8 的 v2 方案最终没用；6.0 root 后卸载。
- **147 只负责静默开 ADB**：不提供恢复菜单，也不会显示开关；按完只能用 `adb connect <TV_IP>:5555` 验证。8.0 上按过一次但没查 5555，不能提前判定无效；5.0 按过但当时无网，恢复出厂后 5555 实测可连；5.8 恢复出厂后可用。

待机验证：root 脚本 `input keyevent 26` 可待机，但之后 ADB 断开且不能唤醒。不要测试 `adb reboot`。
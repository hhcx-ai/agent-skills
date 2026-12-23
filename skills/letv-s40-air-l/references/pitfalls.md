# 红线、踩坑与救砖

> 版本前提：这台机器的原机是 EUI 8.0.080S_0724；最终只在 EUI 6.0.069S 上验证成功。8.0 没有可见 ADB 入口；147 在 8.0 上按过一次，但只看界面、没查 5555，不算验证过，不能断言无效；整套流程未在 8.0 验证。

## 走过的弯路（纠正后的说法）

| 做过的事 | 事实 | 结论 |
| --- | --- | --- |
| 在 8.0 上找可见 ADB 开关：2580、开发者选项 | 2580 没 adb debug，开发者选项空壳/报错；**147 按过一次，但当时只看界面“毫无反应”，没查 5555** | 8.0 整套流程未验证；要试 147 就直接按完拿 `adb connect` 测 5555，别看界面 |
| 8.0 还没测明白 147 就主动降到 5.0.034S | 5.0 按过 147 但当时没网，未当场验证；恢复出厂后 5555 实测可连。跳过开机向导后出现过 WiFi 开关打不开，设置里恢复出厂后 WiFi 恢复正常 | 降级本身是当时走了弯路，不是 5.0 版本不能用 |
| 在 5.0 / 5.8 只做 `pm disable`、没走 root | 5.0 只用 TVHelper 拿到 uid 1000（不是 root）；5.8 恢复出厂后 147 可连。两版都没删 `/system`、没清 `/data/.autoupdate` 和 `systemupgrade`，停用项被重装后又 OTA 到 6.0 | 当时工作没做对；不代表这两个版本不能按最终 root 路线改造（先防 OTA，未验证）。5.8 期间 WiFi 正常 |
| 2580 里把 `Factory Mode` 改 On | 进老化模式（闪屏/彩条/雪花），没有 ADB 作用 | 保持 `OFF`；误开就长按遥控器静音键约 5 秒退出，再回 2580 改回 `OFF` |
| 2580 里找 adb debug 开关 | 实测 8.0 / 5.0 都没有这个项 | 不要再翻 |
| 系统设置里点预装 App“卸载” | 只卸更新版，重启回退到 `/system` 出厂版 | 无意义；必须 root 改 `/system` |
| 只做 `pm disable` 不扎根 | OTA / `/data/.autoupdate` 重装会覆盖，停用项复活 | 只能临时验证，最终要删 `/system`、删 `installpkg.conf` |
| `adb reboot` 软重启 | 曾半关机、`/data` 只读，装应用失败 | 不要用；硬件断电/遥控器重启 |
| U 盘强刷：034S `update.zip`、压成 8G FAT32、按 `3695` | 在 `Factory Mode=On` 时按 `3695` 出现的是老化彩条/绿屏，从未出现升级界面或进度条，不能算刷机成功；`3691` 没试 | 实际降级是 Factory Mode 改回 OFF 后走系统内离线更新；不要把 U 盘强刷当主路径 |
| TVHelper 临时通道 | 5.0 通过 ADB 推到 `/sdcard/Download/` 再用系统安装器装，拿到 uid 1000 system，不是 root；5.8 的 v2 方案没实际用；6.0 root 后卸载 | 只能临时停包，不能代替 root；不是 U 盘安装 |

真正有效的做法：**6.0.069S → 147 静默开 ADB → Dirty Cow 临时 root → 整块备份 → root 删 `/system` + `installpkg.conf` → 同包名平台签名极简桌面 → `persist.letv.debuggable=1` → 清 `/fastplay`、改名 `/tvconfig/video.ts`**。

## 会变砖/卡死的操作

1. **停用或卸载原桌面 `com.stv.launcher`**
   - 结果：没有可用 HOME，开机卡 LOGO。
   - 救法：Recovery 清数据（会恢复停用项）；官方资料说 U 盘 034S 包可救回，但未实测。
   - 正确做法：不要停用原桌面，用同包名/同 `sharedUserId`/平台签名的极简桌面覆盖。

2. **把 2580 工程菜单的 `Factory Mode` 改成 On**
   - 结果：进老化模式，闪屏/彩条/雪花。
   - 恢复：**长按遥控器 `静音` 键约 5 秒退出**；退出后进 `信号源 → 2 → 5 → 8 → 0`，把 `Factory Mode` 改回 `OFF`（不改回，下次重启可能又进老化模式）。
   - 不要点 Factory Reset、Burning Mode、升级、Remote Repair。

3. **执行 `adb reboot`**
   - 结果：曾半关机、`/data` 变只读，装应用全失败。
   - 处理：不要软重启，直接关电源开关/拔电等 10 秒再开。

4. **一次删太多 `/system` 文件**
   - 先用 `pm disable` 跑一个开机周期验证，再删；不要动 `framework.jar`、`services.jar`、`lib`、`build.prop`。
   - 保留设置、信号源管理、`com.stv.filemanager`、`com.stv.videoplayer`、输入法/LeKey、`com.stv.launcher`。

## ADB / root 的坑

- **147（信号源 → 1 → 4 → 7）没有可见效果**：不会弹 ADB 开关或提示，只是实际打开 5555；唯一判断标准是电脑 `adb connect <TV_IP>:5555` 能连上。不要因为屏幕没变化就反复按或以为无效。
- 147 在不同版本上的已知情况：6.0.069S 实测可用；5.8 恢复出厂后可连；5.0 按过但当时无网未验证，恢复出厂后 5555 实测可连；**8.0 按过一次但没查 5555，未完成验证，效果未知**。不要把“界面没变/没看见开关”当成失败。
- 7100 是乐视自有服务，不是 adbd；判断 ADB 只看 5555 能否 `adb connect`。
- 2580 不开 ADB，只确认 `Factory Mode=OFF`。
- `procmem` 带参数多命令不一定执行：写入 `/data/local/tmp/x.sh`（LF 换行），`chmod 755`，再 `/system/xbin/procmem /data/local/tmp/x.sh`。输出文件先 `touch` 并 `chmod 666`。
- `input keyevent` 直接跑会报 `INJECT_EVENTS`；放进 root 脚本可模拟电源键（26），但只能待机/关机，不能唤醒。
- 每次冷重启后先 `/system/xbin/procmem id` 确认还是 root，再执行 `pm install`/`dd`。
- 不要把 5555 暴露到公网；该机 ADB 没有配对确认。

## 精简的坑

- 系统设置里点“卸载”只移除更新版，出厂版仍在 `/system`，重启会回来。
- 预装视频 App 会互相挤内存，装完逐个启动验证后 `am force-stop`；B 站曾常驻约 470 MB。
- 离线改 ext4 镜像后先 `e2fsck -fn` 检查，写回前核对修改块 MD5。

## 桌面替换的坑

- 包名、`sharedUserId`、平台签名、`versionCode` 任一不对都会装不上或 HOME 起不来；必须冷重启让旧桌面退出。
- Android 4.3 只认 v1 JAR 签名。新版 `cryptography` 的 `PKCS7SignatureBuilder` 不允许 SHA-1，所以用本仓库 `sign_apk_v1.py`。
- 不要把厂商私有 `platform.pk8` 提交仓库；AOSP testkey 是公开的。
- 换机型/换固件先查原桌面身份；不能直接把本仓库的 `launcher_signed.apk` 套到别的机器。

## 开机广告的坑

- 只清 `/fastplay` 不够，tvos 会回退播放 `/tvconfig/video.ts`。
- 不要改 `/applications/bin/tvos` 二进制，容易丢失信号源/遥控功能；让 `video.ts` 找不到更稳。
- `video.ts` → `video.bk` 是等长改名，只改目录项内 2 字节；用脚本定位块号，换固件必须重查，不能直接套 1164。

## 救砖入口（实测 vs 资料）

- **实测有效**：39 键遥控器 `3 → 6 → 9 → 2 → 电源键` 进 Recovery 清数据，停用原桌面卡 LOGO 后靠这个救回。超摇 3 是 `设置 → 音量加 → 频道加 → 频道减 → 音量减 → 电源键`。**这是清数据，不是刷固件**；会清掉 WiFi 配置和停用状态。
- **尝试过但未成功**：U 盘强刷 `3695` 在 `Factory Mode=On` 时按过，只看到老化彩条/绿屏，没有升级界面；`3691` 未试。实际降级用 `设置 → 系统更新 → 离线更新` 官方 034S 包；这两组键不要当已验证的救砖路径。
- **2580**：`信号源 → 2 → 5 → 8 → 0`，只用来确认 `Factory Mode=OFF`；Factory Mode 误开进老化模式时，先长按静音键 5 秒退出，再回 2580 改回 `OFF`。

## 其他

- Kodi 17.6 要求 Android 5.0，4.3 只能用 16.1。
- 优酷 14.0.1.3 隐私弹窗后闪退，换 9.6.1.1。
- 5.0.034S 跳过开机向导后 WiFi 开关曾无反应，设置里恢复出厂后恢复；不要把这个说成“5.0 固件不能用”。5.8 期间 WiFi 正常。
- `ro.product.model` 是通用名 `Letv_S40_Air`，不带 L；本机没有红色指示灯、右侧只有一个开关机键，不能套 S40 Air 非 L 的多按键操作。
- 电视待机后 ADB 断开且无法唤醒，开机要遥控器或红外；智能插座只能通电，DLNA 不能替代遥控器。
# 红线、踩坑与救砖

> 版本前提：原机是 EUI 8.0.080S_0724；本流程只在 EUI 6.0.069S 上验证成功。8.0 上 ADB 入口被删，不适用。

## 已经确认是弯路，不要再做

| 做过的事 | 结果 | 结论 |
| --- | --- | --- |
| 在 EUI 8.0.080S 上找 ADB：2580、147、连点版本号开发者选项 | 2580 没 adb debug；147 不生效；开发者选项空壳/报错卡住 | 8.0 不适用，别再重复；必须先换到验证版本 |
| 主动降到 5.0.034S | 147 能开 ADB，但 WiFi 开关出过问题（恢复出厂才恢复），系统又自动 OTA | 无意义弯路，不要在这个版本停留 |
| 2580 里把 `Factory Mode` 改 On | 进彩条/绿屏老化模式；对 ADB 没帮助 | 保持 `OFF`，误开就改回 |
| 2580 里找 adb debug 开关 | 实测 8.0/5.0 都没有这个项 | 不要再翻 |
| 系统设置里点预装 App“卸载” | 只卸更新版，重启回退到 `/system` 出厂版 | 无意义；必须 root 改 `/system` |
| 只做 `pm disable` 不停根 | OTA/兜底服务会重装或覆盖，停用项复活 | 只能临时验证，最终要删 `/system`、删 `installpkg.conf` |
| `adb reboot` 软重启 | 曾半关机、`/data` 只读，装应用失败 | 不要用；硬件断电/遥控器重启 |
| U 盘组合键 `3695` / `3691` 强刷 | 官方资料有，但本次没实测成功 | 只作备选；实际降级走系统内离线更新 |

真正有效的做法：**6.0.069S → 147 静默开 ADB → Dirty Cow 临时 root → 整块备份 → root 删 `/system` + `installpkg.conf` → 同包名平台签名极简桌面 → `persist.letv.debuggable=1` → 清 `/fastplay`、改名 `/tvconfig/video.ts`**。

## 会变砖/卡死的操作

1. **停用或卸载原桌面 `com.stv.launcher`**
   - 结果：没有可用 HOME，开机卡 LOGO。
   - 救法：Recovery 清数据（会恢复停用项）；官方 U 盘 034S 包按资料可救回但未实测。
   - 正确做法：不要停用原桌面，用同包名/同 `sharedUserId`/平台签名的极简桌面覆盖。

2. **把 2580 工程菜单的 `Factory Mode` 改成 On**
   - 结果：循环彩条/绿屏，像老化模式。
   - 救法：回 2580 改为 `OFF`；卡住可长按遥控器静音键 5 秒退出。不要点 Factory Reset、Burning Mode、升级、Remote Repair。

3. **执行 `adb reboot`**
   - 结果：曾半关机、`/data` 变只读，装应用全失败。
   - 处理：不要软重启，直接关电源开关/拔电等 10 秒再开。

4. **一次删太多 `/system` 文件**
   - 先用 `pm disable` 跑一个开机周期验证，再删；不要动 `framework.jar`、`services.jar`、`lib`、`build.prop`。
   - 保留设置、信号源管理、`com.stv.filemanager`、`com.stv.videoplayer`、输入法/LeKey、`com.stv.launcher`。

## ADB / root 的坑

- **147（信号源 → 1 → 4 → 7）没有可见效果**：不会弹 ADB 开关或提示，只是实际打开 5555；唯一判断标准是电脑 `adb connect <TV_IP>:5555` 能连上。不要因为屏幕没变化就反复按或以为无效。
- 147 在不同版本上表现不一致：8.0 不生效；5.0 可用；5.8 需重按/恢复出厂；6.0.069S 上作为最终验证前置条件。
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

## 开机广告的坑

- 只清 `/fastplay` 不够，tvos 会回退播放 `/tvconfig/video.ts`。
- 不要改 `/applications/bin/tvos` 二进制，容易丢失信号源/遥控功能；让 `video.ts` 找不到更稳。
- `video.ts` → `video.bk` 是等长改名，只改目录项内 2 字节；用脚本定位块号，换固件必须重查，不能直接套 1164。

## 救砖入口（实测 vs 资料）

- **实测有效**：39 键遥控器待机状态 `3 → 6 → 9 → 2 → 电源键` 进 Recovery 清数据，卡 LOGO 后靠这个救回。超摇 3 是 `设置 → 音量加 → 频道加 → 频道减 → 音量减 → 电源键`。**这是清数据，不是刷固件**；会清掉 WiFi 配置和停用状态。
- **未实测**：U 盘强刷 `3 → 6 → 9 → 5 → 电源键` / `3 → 6 → 9 → 1 → 电源键` 来自官方资料；本次降级实际用 `设置 → 系统更新 → 离线更新` 官方 034S 包。
- **2580**：`信号源 → 2 → 5 → 8 → 0`，只用来确认 `Factory Mode=OFF`。

## 其他

- Kodi 17.6 要求 Android 5.0，4.3 只能用 16.1。
- 优酷 14.0.1.3 隐私弹窗后闪退，换 9.6.1.1。
- 5.0.034S 的 Wi-Fi 开关曾无反应，恢复出厂后恢复；这是旧版问题，不是最终验证版本。
- 电视待机后 ADB 断开且无法唤醒，开机要遥控器或红外；智能插座只能通电，DLNA 不能替代遥控器。
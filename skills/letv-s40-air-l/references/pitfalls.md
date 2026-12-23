# 红线、踩坑与救砖

## 会变砖/卡死的操作

1. **停用或卸载原桌面 `com.stv.launcher`**
   - 结果：没有可用 HOME，开机卡 LOGO。
   - 救法：Recovery 清数据（会恢复停用项），或 U 盘刷官方 034S 包。
   - 正确做法：不要停用原桌面，用同包名/同 `sharedUserId`/平台签名的极简桌面覆盖。

2. **把 2580 工程菜单的 `Factory Mode` 改成 On**
   - 结果：循环彩条/绿屏，像老化模式。
   - 救法：回 2580 改为 `OFF`；卡住可长按遥控器静音键 5 秒退出。不要点 Factory Reset、Burning Mode、升级、Remote Repair。

3. **执行 `adb reboot`**
   - 结果：曾半关机、`/data` 变只读，装应用全失败。
   - 处理：不要软重启，直接关电源开关/拔电等 10 秒再开。

4. **一次删太多 `/system` 文件**
   - 先 `pm disable` 跑一个开机周期验证，再删；不要动 `framework.jar`、`services.jar`、`lib`、`build.prop`。
   - 保留设置、信号源管理、`com.stv.filemanager`、`com.stv.videoplayer`、输入法/LeKey、`com.stv.launcher`。

## ADB / root 的坑

- 147（信号源 → 1 → 4 → 7）不是每个固件都有效；目标是拿到一次 ADB 后写入 `persist.letv.debuggable=1`。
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

## 其他

- Kodi 17.6 要求 Android 5.0，4.3 只能用 16.1。
- 优酷 14.0.1.3 隐私弹窗后闪退，换 9.6.1.1。
- 某些降级包刷完 Wi-Fi 开关无反应，恢复出厂/重置后恢复，先别判硬件坏。
- 电视待机后 ADB 断开且无法唤醒，开机要遥控器或红外；智能插座只能通电，DLNA 不能替代遥控器。
# 乐视 S40 Air L 去广告与极简桌面

## 这台机器是什么（实测身份）

| 项目 | 值 |
| --- | --- |
| 产品名称 / 机型 | S40AirL / Letv S40 Air L |
| 硬件版本 | H5000 |
| 平台 | MStar 918（`mstarnapoli`） |
| Android | 4.3（API 18） |
| 原机系统 | EUI 8.0.080S_0724 |
| 原机软件版本 | `V2202RCN02C080080B07241S` |
| 最终验证系统 | EUI 6.0.069S |
| 最终验证软件版本 | `V2202RCN02C060069B04231S` |
| 最终 build | `full_mstarnapoli-userdebug 4.3 V2202RCN02C060069B04231S 1.1.18 test-keys` |
| 分区 | `mmcblk0p9`=system，`mmcblk0p10`=fastplay，`mmcblk0p13`=tvconfig（32MB ext4） |

**所有最终改动只在 EUI 6.0.069S 上完成并验收。**

## 版本时间线（先核对，别套错）

| 版本 | 软件/版本 | 当时实测情况 |
| --- | --- | --- |
| 原机 EUI 8.0.080S_0724 | `V2202RCN02C080080B07241S` | **没有可见的 ADB 入口**：2580 工程菜单无 adb debug，开发者选项是空壳/报错。**147 当时没验证过**；147 本身是无界面提示的静默后门，所以 8.0 上按 147 后 5555 能不能开，不确定。整套 root/删包流程未在 8.0 验证。 |
| EUI 5.0.034S | `5.0.034S` | 中间版本，从 8.0 用系统内离线更新降到此版。147 实测能开 ADB。跳过开机向导后出现过 WiFi 开关打不开，在设置里恢复出厂后 WiFi 正常；**不是这个版本不能用**。当时只做表面停用、没走 root，且没挡住 OTA。 |
| EUI 5.8.045S | `5.8.045S` | 中间版本，被 OTA 升到此版。147 实测能开 ADB（恢复出厂后）。当时只 `pm disable` 了 5 个包，没走 root 路线，重启后被 `/data/.autoupdate` 重装并又被 OTA 到 6.0。 |
| **EUI 6.0.069S** | `V2202RCN02C060069B04231S` | **最终验证版本**。147 可开 ADB；Dirty Cow root、精简 `/system`、极简桌面替换、ADB 常开、`/fastplay` 清理、`/tvconfig/video.ts` 改名的全部最终操作都在此版本完成。 |

5.0 / 5.8 没成为最终验证版本，是因为当时**没走 root 正确路线、也没处理自动 OTA**，不代表版本本身不能改造。如果要在 5.0 / 5.8 上套最终方法：先处理系统升级（`systemupgrade`、`/data/.autoupdate`、`/cache/update.zip` 等）防止被 OTA 覆盖，再做 root、删 `/system`、ADB 常开；思路可行，但未验证。

8.0 也不要因为“看不到 ADB 开关”就断言 147 无效：要测就直接按 147，然后用电脑试 `adb connect <TV_IP>:5555`；未测过，不保证成功。

## 适用与参考：不一样怎么做

| 情况 | 能否直接照做 | 建议 |
| --- | --- | --- |
| 同机型、同平台、同 **6.0.069S / `V2202RCN02C060069B04231S`** | 可直接参考 | 动 `/system`、`/tvconfig` 前仍要重新核对分区和 MD5。 |
| 同是 S40 Air L，但版本不同（8.0 / 5.0 / 5.8 或其他） | **不能直接照搬**，只作参考 | 先记版本、测试 147 能否开 5555；8.0 无可见入口且 147 未验证；5.x 若要用，先防 OTA 再按 root 路线验证。 |
| 其他 918 机型（S40 Air 非 L、S50 Air、S43 Air、X3-40/X3-43 等） | **只参考思路** | 同芯片不保证同分区/同固件；必须重查分区名、platform 签名、桌面包名/versionCode、`tvconfig` 布局和块号。 |
| 928 / 938 平台或其他 Android 版本 | **不适用** | 平台和 Android 都不同；只参考检查清单和安全顺序，按自己机型重新查 ADB/root/分区方案。 |
| 不知道具体型号 | 先别动手 | 看机身铭牌和 `设置 → 关于`：产品名称 / 硬件版本 / EUI / 软件版本；或 `getprop ro.product.model`、`getprop ro.build.display.id`，确认后再选参考方案。 |

## 最终实际步骤（在 6.0.069S 上）

1. **开 ADB**：遥控器按 `信号源 → 1 → 4 → 7`。它**不会弹出“ADB 已打开”的开关或提示**，只是把 5555 打开；唯一可靠判据是电脑 `adb connect <TV_IP>:5555` 能连上（界面是否变化不作数）。
2. **核对版本**：`adb shell getprop ro.build.display.id`，必须是 `V2202RCN02C060069B04231S` 那版。
3. **临时 root**：Dirty Cow 替换 `/system/xbin/procmem`，确认 `/system/xbin/procmem id` 为 `uid=0(root)`。冷重启后失效，要重打。
4. **备份**：整块 dump `mmcblk0p9`（system）、`mmcblk0p10`（fastplay）、`mmcblk0p13`（tvconfig）回电脑并核对 MD5。
5. **精简 `/system`**：先用 `pm disable` 验证一个开机周期，确认无副作用后用 root 删除 `/system/app` 里的预装 apk、删除 `/system/etc/installpkg.conf`，并清理 `/system/plugin`。保留桌面、设置、信号源、`com.stv.filemanager`、`com.stv.videoplayer`、LeKey/输入法。不要动桌面 `com.stv.launcher`。
6. **替换极简桌面**：用 `assets/launcher/` 编译同包名 `com.stv.launcher`、同 `sharedUserId=android.uid.system`、平台签名、`versionCode` 更高的 APK，`pm install -r` 覆盖安装，**冷重启**生效。
7. **ADB 常开**：`setprop persist.letv.debuggable 1`，确认 `/data/property/persist.letv.debuggable` 为 `1`，冷重启后不按 147 也能直接连 5555。
8. **去 15 秒广告**：先清 `/fastplay` 的 `boot/ cache/ shutdown/ adconf.xml playinfo.xml dateconf.xml`；若仍播放，用 `scripts/tvconfig_patch.py` 把 `/tvconfig/video.ts` 目录项改名为等长的 `video.bk`，只写回修改的 4096 字节块（本机命中块 1164），冷重启验收。
9. **装 App**：Kodi 16.1；优酷 9.6.1.1；爱奇艺 TV 17.0.0、腾讯 TV 20.6.0、B 站 TV 1.8.9。

详细命令见 `SKILL.md` 和 `references/playbook.md`。

## 走过的弯路：哪些不要再做

- **8.0 上在 2580/开发者选项里反复找可见 ADB 开关**：无效。但 147 是静默后门，当时没测过，不能断言 8.0 上 147 无效。
- **8.0 还没测 147 就主动降到 5.0.034S**：是当时的错误路线；降级后跳过开机向导出现过 WiFi 开关异常，恢复出厂后恢复。不是 5.0 这个版本不能改造，是当时没走对方法。
- **在 5.0/5.8 只做 `pm disable`、不 root 改 `/system`**：当时做的是表面工作，OTA/`/data/.autoupdate` 一重装就复活；不能据此判断版本不行。
- **2580 的 `Factory Mode` 改成 On**：没有任何 ADB 作用，还会进老化模式（闪屏/彩条/雪花）。恢复：**长按遥控器 `静音` 键约 5 秒退出；退出后进 `信号源 → 2 → 5 → 8 → 0` 把 `Factory Mode` 改回 `OFF`**，不改回下次重启还会进。不要点 Factory Reset、Burning Mode、升级、Remote Repair。
- **系统设置里点“卸载”**：只卸更新版，重启回退到出厂版。
- **`adb reboot`**：曾出现半关机、`/data` 变只读；一律断电/遥控器重启。
- **U 盘那条路**：当时准备过 034S `update.zip` 和 `3695`/`3691` 强刷键，也在 5.8 上搞过 U 盘安装 TVHelper 绕过 ADB；强刷键最终未实测，实际降级用的是 `设置 → 系统更新 → 离线更新` 官方 034S 包。不要再把 U 盘强刷当主路径。

## 救砖 / Recovery

- **实测可用**：39 键遥控器待机状态按 `3 → 6 → 9 → 2 → 电源键` 进 Recovery 清数据（卡 LOGO 后靠这个救回）；超摇 3 是 `设置 → 音量加 → 频道加 → 频道减 → 音量减 → 电源键`。会清掉配置和停用状态。
- 2580 工程菜单（`信号源 → 2 → 5 → 8 → 0`）只确认 `Factory Mode = OFF`，没有 ADB 开关，不要点 Factory Reset/Burning Mode。
- 官方资料还提过 U 盘 034S 包可救回（未实测，且会回到旧版本）。

## 仓库内容

```text
letv-s40-air-l/
├── SKILL.md                  # 给 AI agent 执行的工作流
├── references/
│   ├── device-notes.md       # 设备身份、版本时间线、分区、广告链路
│   ├── playbook.md           # 每一步完整命令
│   ├── pitfalls.md           # 红线、弯路、救砖
│   └── launcher-build.md     # 极简桌面编译与平台签名
├── scripts/
│   ├── tvconfig_patch.py     # 定位并改名 ext4 里的 video.ts
│   └── sign_apk_v1.py        # base.apk + classes.dex → v1 平台签名 APK
└── assets/launcher/          # 极简桌面源码
```

## 说明

- 本仓库不含官方固件、第三方 APK、视频内容或厂商私钥。
- 平台签名使用公开的 AOSP platform testkey；目标机器若用厂商自定义 key，请换用自己的平台密钥且不要提交私钥。
- 与乐视官方无关，改机有风险，仅用于自己的设备。

MIT License
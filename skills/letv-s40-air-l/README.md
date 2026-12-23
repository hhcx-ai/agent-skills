# 乐视 S40 Air L 去广告与极简桌面

## 这台机器是什么（实测身份）

| 项目 | 值 |
| --- | --- |
| 产品名称 / 机型 | S40AirL / Letv S40 Air L |
| 硬件版本 | H5000 |
| 平台 | MStar 918（`mstarnapoli`） |
| Android | 4.3（API 18） |
| ADB | TCP 5555；7100 是乐视自有服务，不是 adbd |
| 系统属性里的型号 | `ro.product.model` 返回 `Letv_S40_Air`（不带 L，不能只靠它区分 S40 Air 和 S40 Air L） |
| 机身特征 | 没有红色指示灯，只有底部 `LETV` 白灯；右侧只有一个开关机键，没有 S40 Air 那种多按键排 |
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
| 原机 EUI 8.0.080S_0724 | `V2202RCN02C080080B07241S` | **没有可见的 ADB 入口**：2580 工程菜单无 adb debug，开发者选项是空壳/报错。**按过一次 147，但当时只看界面“毫无反应”，没有查 5555，所以不算验证过**；147 是无界面提示的静默后门，8.0 上 5555 能不能开仍未知。整套 root/删包流程未在 8.0 验证。 |
| EUI 5.0.034S | `V640R360C034B07035S`（`full_mstarnapoli-userdebug 4.3 V640R360C034B07035S 1.1.18 test-keys`） | 中间版本，从 8.0 用系统内离线更新降到此版。147 按过，但当时电视没网，未当场验证；恢复出厂后 5555 实测可连。跳过开机向导后出现过 WiFi 开关打不开，在设置里恢复出厂后 WiFi 正常；**不是这个版本不能用**。当时只拿到 uid 1000 的临时通道、没走 root，且没挡住 OTA。 |
| EUI 5.8.045S | `5.8.045S` | 中间版本，被 OTA 升到此版；使用期间 WiFi 正常。恢复出厂后按 147、信号源列表消失，5555 实测可连。当时只 `pm disable` 了 5 个包，没走 root 路线，重启后被 `/data/.autoupdate` 重装并又被 OTA 到 6.0。 |
| **EUI 6.0.069S** | `V2202RCN02C060069B04231S` | **最终验证版本**。先经 OTA 到此版；中途因停用原桌面卡 LOGO，用 3692 Recovery 清数据回到恢复出厂的 6.0.069S；Dirty Cow root、精简 `/system`、极简桌面替换、ADB 常开、`/fastplay` 清理、`/tvconfig/video.ts` 改名的全部最终操作都在这个恢复出厂后的 6.0.069S 上完成。 |

5.0 / 5.8 没成为最终验证版本，是因为当时**没走 root 正确路线、也没处理自动 OTA**，不代表版本本身不能改造。如果要在 5.0 / 5.8 上套最终方法：先处理系统升级（`systemupgrade`、`/data/.autoupdate`、`/cache/update.zip` 等）防止被 OTA 覆盖，再做 root、删 `/system`、ADB 常开；思路可行，但未验证。

8.0 也不要因为“看不到 ADB 开关”或按 147 后界面没变化就断言无效：要测就直接按 147，然后用电脑试 `adb connect <TV_IP>:5555`；8.0 上未完成验证，不保证成功。

## 适用与参考：不一样怎么做

| 情况 | 能否直接照做 | 建议 |
| --- | --- | --- |
| 同机型、同平台、同 **6.0.069S / `V2202RCN02C060069B04231S`** | 可直接参考 | 动 `/system`、`/tvconfig` 前仍要重新核对分区和 MD5。 |
| 同是 S40 Air L，但版本不同（8.0 / 5.0 / 5.8 或其他） | **不能直接照搬**，只作参考 | 先记版本、测试 147 能否开 5555；8.0 无可视入口且 147 未完成验证；5.x 若要用，先防 OTA 再按 root 路线验证。 |
| 同叫 S40 Air L，但属于“全配/小时代/2015”等不同批次 | **先确认批次，别猜** | 本机关于页只显示 `S40AirL / H5000`，看不出这些分支名。刷第三方整包前核对机身铭牌、存储容量、屏参/遥控；不同批次的屏参和固件不能混刷。 |
| 其他 918 机型（S40 Air 非 L、S50 Air、S43 Air、X3-40/X3-43 等） | **只参考思路** | 同芯片不保证同分区/同按键/同固件；S40 Air 非 L 背面按键布局就与本机不同。必须重查分区名、platform 签名、桌面包名/versionCode、`tvconfig` 布局和块号；3692/3695 等按键也不能照搬。 |
| 928 / 938 平台或其他 Android 版本 | **不能照搬** | 平台和 Android 都不同；只参考“先核对版本 → 测 147 → 备份 → root → 改系统/桌面 → 验收”的检查顺序，ADB、root、分区、签名方案都要按自己机型重新查。 |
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

## 离线精简镜像脚本（可选）

仓库带了当时在测试机上实际写入过的两块 system 补丁（`assets/system-patches/`），以及把它们合并的 `scripts/apply_system_patch.py`。它只接受本机那份未改动的 6.0.069S `system` dump，校验 MD5 后生成精简镜像：

```bash
python scripts/apply_system_patch.py sys_orig.img -o sys_slim.img
```

- 输入必须是 536870912 字节的原版 dump，MD5 `eb2c61603e07a999e4cd631276695840`；不对会拒绝。
- 输出 `sys_slim.img` MD5 应为 `6d4bfacdbb5c0cbf80b76b983fb1e378`。
- 只改 `system` 分区（删预装、`installpkg.conf`、购物插件）；**不含**极简桌面、ADB 常开、`/fastplay` 清理和 `/tvconfig` 改名，这些仍按上面步骤做。
- 这是离线生成镜像的脚本，不是可直接卡刷的官方包；写回电视仍需 root 下 `dd`，不要交给官方 Recovery 刷。

## 走过的弯路：哪些不要再做

- **8.0 上在 2580/开发者选项里反复找可见 ADB 开关**：无效。147 在 8.0 上按过一次，但当时只看界面“毫无反应”、没查 5555，所以不能算验证过，也不能断言 8.0 上 147 无效。
- **8.0 还没测明白 147 就主动降到 5.0.034S**：是当时的错误路线；降级后跳过开机向导出现过 WiFi 开关异常，恢复出厂后恢复。不是 5.0 这个版本不能改造，是当时没走对方法。
- **在 5.0/5.8 只做 `pm disable`、不 root 改 `/system`**：当时做的是表面工作，OTA/`/data/.autoupdate` 一重装就复活；不能据此判断版本不行。
- **2580 的 `Factory Mode` 改成 On**：没有任何 ADB 作用，还会进老化模式（闪屏/彩条/雪花）。恢复：**长按遥控器 `静音` 键约 5 秒退出；退出后进 `信号源 → 2 → 5 → 8 → 0` 把 `Factory Mode` 改回 `OFF`**，不改回下次重启还会进。不要点 Factory Reset、Burning Mode、升级、Remote Repair。
- **系统设置里点“卸载”**：只卸更新版，重启回退到出厂版。
- **`adb reboot`**：曾出现半关机、`/data` 变只读；一律断电/遥控器重启。
- **U 盘强刷那条路**：准备过官方 034S 包改名为 `update.zip`，也把 29.3G U 盘压成 8G FAT32；但在 `Factory Mode=On` 的状态下按 `3695` 看到的是老化彩条/绿屏，从未出现升级界面或进度条，不能算强刷成功；`3691` 没试。实际降级是退出老化、`Factory Mode` 改回 `OFF` 后，走 `设置 → 系统更新 → 离线更新` 官方 034S 包。
- **TVHelper 不是 U 盘装的**：5.0 上是通过 ADB 推到 `/sdcard/Download/tvhelper.apk`，再用系统安装器装，拿到的是 `uid=1000(system)` 的命令通道，不是 root，也不能删 `/system`；5.8 的 v2 方案做好了但最终没用（用户改走恢复出厂 + 147）；6.0 走 root 后被卸载。

## 救砖 / Recovery

- **实测可用**：39 键遥控器按 `3 → 6 → 9 → 2 → 电源键` 进 Recovery 清数据（停用原桌面卡 LOGO 后靠这个救回）；超摇 3 是 `设置 → 音量加 → 频道加 → 频道减 → 音量减 → 电源键`。这是清数据，不是刷机；会清掉配置和停用状态。
- 2580 工程菜单（`信号源 → 2 → 5 → 8 → 0`）只确认 `Factory Mode = OFF`，没有 ADB 开关，不要点 Factory Reset/Burning Mode。
- U 盘 034S 包实际是通过 `设置 → 系统更新 → 离线更新` 刷入的；`3695` 按过但没进升级界面，`3691` 未试；不要把这两组键当已验证的救砖路径。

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
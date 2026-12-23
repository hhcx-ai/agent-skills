# 乐视 S40 Air L 去广告与极简桌面

机型：**Letv S40 Air L**（S40AirL / 硬件 H5000 / MStar 918 / Android 4.3）。

**最终验证版本：EUI 6.0.069S**，软件版本 `V2202RCN02C060069B04231S`，build `full_mstarnapoli-userdebug 4.3 V2202RCN02C060069B04231S 1.1.18 test-keys`。所有最终改动都在这个版本完成并验收。

## 版本与适用范围（先核对）

| 版本 | 软件/版本 | 当时实测情况 |
| --- | --- | --- |
| 原机 EUI 8.0.080S_0724 | `V2202RCN02C080080B07241S` | **原系统**。ADB 入口被删：2580 工程菜单没有 adb debug，147 不生效，连点版本号进开发者选项会报错/卡住。**8.0 上未验证成功，也进不了后续 root/删包流程，不要照做。** |
| EUI 5.0.034S | `5.0.034S` | 中间版本。147 能开 ADB；但版本太老，WiFi 开关曾出现打不开（恢复出厂后恢复），且系统仍会自动 OTA。**不推荐停留。** |
| EUI 5.8.045S | `5.8.045S` | 中间版本。147 需重按/恢复出厂后才生效；临时停用过 5 个包，随后系统又被 OTA 升到 6.0。 |
| **EUI 6.0.069S** | `V2202RCN02C060069B04231S` | **最终验证版本**。WiFi 正常，147 可开 ADB；Dirty Cow root、精简 `/system`、极简桌面替换、ADB 常开、`/fastplay` 清理、`/tvconfig/video.ts` 改名的全部最终操作都在此版本完成。 |

适用范围：只在这台 **S40 Air L / 918 / Android 4.3** 上验证过；S40 Air（非 L）、其它 918 机型、928/938 平台不要直接套。换固件后分区和块号要重新确认。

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

- **在 8.0 上找 ADB 入口**（2580、147、开发者选项）：实测全不通，白折腾；8.0 不适用于本方案。
- **主动降到 5.0.034S**：没带来收益，还遇到 WiFi 开关异常；最终还是要升到 6.0.069S。
- **把 2580 的 `Factory Mode` 改成 On**：会进彩条/老化模式，一点 ADB 作用都没有；保持 `OFF`，误开就改回 `OFF`。
- **只靠 `pm disable`**：OTA/兜底重装会把停用项复活，最终要 root 删 `/system`、删 `installpkg.conf` 并处理升级包。
- **在系统设置里点“卸载”**：只卸更新版，重启回退到出厂版。
- **用 `adb reboot`**：曾出现半关机、`/data` 变只读；一律断电/遥控器重启。
- **U 盘组合键 `3695` / `3691`**：官方资料里的强刷键，本次没有实测成功；实际降级用的是 `设置 → 系统更新 → 离线更新` 官方 034S 包。

## 救砖 / Recovery

- **实测可用**：39 键遥控器待机状态按 `3 → 6 → 9 → 2 → 电源键` 进 Recovery 清数据（卡 LOGO 后靠这个救回）；超摇 3 是 `设置 → 音量加 → 频道加 → 频道减 → 音量减 → 电源键`。会清掉配置和停用状态。
- 2580 工程菜单（`信号源 → 2 → 5 → 8 → 0`）只确认 `Factory Mode = OFF`，没有 ADB 开关，不要点 Factory Reset/Burning Mode。
- 官方资料还写了 U 盘 034S 包可救回（未实测，且会回到旧版本并继续 OTA）。

## 仓库内容

```text
letv-s40-air-l/
├── SKILL.md                  # 给 AI agent 执行的工作流
├── references/
│   ├── device-notes.md       # 版本时间线、设备事实、分区、广告链路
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
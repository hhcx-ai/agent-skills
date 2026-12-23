# 乐视 S40 Air L 去广告与极简桌面

把 **Letv S40 Air L（MStar 918 / Android 4.3）** 改成去开机广告、无预装推荐、ADB 常开的电视。基于一次真实改造整理：包含可直接加载的 `SKILL.md`、脚本和跑通过的极简桌面源码。

## 最终实际步骤

1. **连上 ADB**：开机后 `adb connect <TV_IP>:5555`；连不上用遥控器按 `信号源 → 1 → 4 → 7` 打开 ADB。
2. **拿临时 root**：用 Dirty Cow 把 `/system/xbin/procmem` 换成 root 替身，确认 `/system/xbin/procmem id` 为 `uid=0(root)`。冷重启后失效，需要重打。
3. **备份分区**：把 `/dev/block/mmcblk0p9`（system）、`mmcblk0p10`（fastplay）、`mmcblk0p13`（tvconfig）整块 dump 回电脑并核对 MD5。
4. **精简预装**：先 `pm disable` 验证一个开机周期，保留桌面/设置/信号源/文件管理器/播放器，确认无副作用再处理 `/system` 里的 apk。不要停用 `com.stv.launcher`。
5. **替换极简桌面**：用 `assets/launcher/` 编译出与原桌面同包名 `com.stv.launcher`、同 `sharedUserId=android.uid.system`、平台签名且 `versionCode` 更高的 APK，`pm install -r` 覆盖安装，然后**冷重启**生效。
6. **ADB 常开**：`setprop persist.letv.debuggable 1`，确认 `/data/property/persist.letv.debuggable` 为 `1`，冷重启后不按 147 也能直接连 5555。
7. **去 15 秒广告**：先清 `/fastplay` 的 `boot/ cache/ shutdown/ adconf.xml playinfo.xml dateconf.xml`；若仍有广告，用 `scripts/tvconfig_patch.py` 把 `/tvconfig/video.ts` 的目录项改名为等长的 `video.bk`，只写回修改的 4096 字节块，冷重启验收。
8. **装播放器/App**：Android 4.3 用 Kodi 16.1；优酷用 9.6.1.1，爱奇艺 TV 17.0.0、腾讯 TV 20.6.0、B 站 TV 1.8.9 实测可启动。

详细命令见 `SKILL.md` 和 `references/playbook.md`。

## 仓库内容

```text
letv-s40-air-l/
├── SKILL.md                  # 给 AI agent 执行的工作流
├── references/
│   ├── device-notes.md       # 设备事实、分区、广告链路、兼容版本
│   ├── playbook.md           # 每一步的完整命令
│   ├── pitfalls.md           # 红线、踩坑、救砖
│   └── launcher-build.md     # 极简桌面编译与平台签名
├── scripts/
│   ├── tvconfig_patch.py     # 定位并改名 ext4 里的 video.ts
│   └── sign_apk_v1.py        # base.apk + classes.dex → v1 平台签名 APK
└── assets/launcher/          # 极简桌面源码（Manifest + Java）
```

## 红线

- 不要停用/卸载原 `com.stv.launcher` 后再装桌面——没有可用 HOME 会卡 LOGO；正确做法是同包名平台签名覆盖。
- 不要用 `adb reboot`：曾出现半关机、`/data` 只读；统一用电源开关断电重启。
- 不要改 2580 工程菜单的 `Factory Mode` 为 On：会进彩条/老化模式，退出后确认改回 Off。
- 写 `/system`、`/tvconfig` 前必须整块备份并核对 MD5。
- 不提交厂商私有密钥、系统镜像或别人的 APK。

## 说明

- 本仓库不含官方固件、第三方 APK、音乐/视频内容或厂商私钥。
- 签名使用公开的 AOSP platform testkey；目标机器若用厂商自定义 key，请换用自己的平台密钥且不要提交私钥。
- 与乐视官方无关，改机有风险，仅用于自己的设备。

MIT License
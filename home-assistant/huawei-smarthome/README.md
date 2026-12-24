# 达伦阿拉丁神灯 X30 Pro（prod 2LIZ）HA 适配器

给非官方华为鸿蒙智联 Home Assistant 集成补的一台设备适配器：`prod_2LIZ.py`。

## 设备

- 型号：达伦阿拉丁神灯 X30 Pro（投影 + 顶灯一体）
- prod_id：`2LIZ`，deviceTypeId 098，WiFi 直连云端，制造商达伦，固件 1.0.0
- 生态：鸿蒙智联 / HarmonyOS Connect（非华为自有品牌）
- 实测环境：Home Assistant Container（WSL2 / Docker），HA 2026.12.3

## 依赖的第三方集成

本目录只放本适配器，不拷贝第三方插件源码。插件本体来自：

- 仓库：<https://github.com/duanyudan86/ha-huawei-smarthome>
- domain：`huawei_smarthome`，iot_class `cloud_push`
- 依赖：`cryptography>=42.0.0`、`paho-mqtt>=2.0.0`（由插件 manifest 声明，HA 自动安装）
- 许可证以该仓库为准（GPL-3.0）。适配器仅通过插件内部 `api.EntitySpec` / `context.DeviceContext` 契约对接。

## 安装

1. 先按上面第三方仓库的说明把 `huawei_smarthome` 集成装进 HA 的 `custom_components/`。
2. 把本目录的 `prod_2LIZ.py` 放到插件的适配器目录：

   ```
   custom_components/huawei_smarthome/device_adapters/prod_2LIZ.py
   ```

3. 重启 HA（`docker restart homeassistant` 或前端重载）。
4. 在 HA 前端「设置 → 设备与服务 → 添加集成」里选 Huawei SmartHome，用华为智慧生活账号登录；登录是 config_flow 走前端，账号密码不写进 `configuration.yaml`。
5. 插件 loader 按 `prod_<prodId>.py` 自动扫描，文件名与适配器内 `prod_id` 保持一致即可，无需改注册表。

## 适配器暴露的实体

| 平台 | 实体 | 说明 |
| --- | --- | --- |
| switch | 电源 | 投影仪开关 |
| switch | 灯光开关 | 顶灯开关（与投影主机是两套独立功能） |
| number | 音量 | 0–13 |
| number | 主灯亮度 / 氛围灯亮度 | 0–100 |
| number | 主灯色温 / 氛围灯色温 | 0–100 |
| select | 灯光模式 | 观影 / 全灯 / 学习 / 全暖（只写不上报） |
| select | 数字变焦 | 1–5 档 |
| button | 方向/功能键 | 上、下、左、右、确认、返回、主页、菜单、阿拉丁模式 |
| button | 焦距加 / 焦距减 | |
| button | 位置加 / 位置减 | |
| button | 四角矫正 | |
| sensor | 网络信息 | 诊断类：SSID、IP、BSSID、RSSI、信号格数 |

## 实测结论（2026-12-24，台式机 HA Container）

双向实测通过（云端 ACK 200 + 设备回推值匹配）：

- 音量、灯光开关、主/氛围灯亮度、主/氛围灯色温。

- 远程关机生效（投影画面关闭，顶灯保持亮）。

云端接受命令、现场物理效果待用时再验：方向/功能键、调焦、位置、四角矫正、数字变焦、灯光模式。

## 已知限制

- **远程开机不可用**：发开机命令云端返回 200，但投影唤不亮。对照官方华为智慧生活 App 同样无法远程开机、提示关机后须手动开启，判定为设备固件 / 云端限制，不是适配器问题，不要再换通道尝试。
- 关机类设备不回推 `off`，HA 实体可能卡在旧值，判断生效以现场物理现象为准。
- 只写不上报的服务（灯光模式、变焦等），实体状态可能为空，属预期。

## 协议字段备忘（来自设备云端 Profile）

```
switch.on                  bool RW  电源开关
controlKey.mode            enum RW  上0 下1 左2 右3 确认4 返回5 主页6 菜单7 阿拉丁模式9
digitalzoom.digitalzoom    enum RW  数字变焦 1档..5档
light.lightmode            enum W   观影1 全灯2 学习3 全暖4
light.lightswtich          bool RW  灯光开关
light.lightlevel1/2        int RW 0-100 主灯/氛围灯亮度
light.colortemp1/2         int RW 0-100 主灯/氛围灯色温
focus.plus / subtract      bool W   焦距加 / 减
volume1.volume             int RW 0-13 音量
position.plus / subtract   bool W   位置加 / 减
correct.correct            bool W   四角矫正
netInfo.*                  R   只读：intensity / BSSID / IP / SSID / RSSI
```

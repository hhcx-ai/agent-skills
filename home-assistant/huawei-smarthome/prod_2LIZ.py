"""User-contributed protocol for Huawei product 2LIZ (达伦阿拉丁神灯 X30 Pro).

Device: 投影仪(deviceTypeId 098), WiFi 直连云端, 制造商达伦, 固件 1.0.0.

Profile services (method: RW 可读可写 / W 只写按键 / R 只读):
- switch.on                 bool RW  电源开关
- controlKey.mode           enum RW  方向/功能键: 上0 下1 左2 右3 确认4 返回5 主页6 菜单7 阿拉丁模式9
- digitalzoom.digitalzoom   enum RW  数字变焦 1档..5档
- light.lightmode           enum W   灯光模式: 观影1 全灯2 学习3 全暖4 (只写不上报)
- light.lightswtich         bool RW  灯光开关
- light.lightlevel1         int RW 0-100 主灯亮度
- light.lightlevel2         int RW 0-100 氛围灯亮度
- light.colortemp1          int RW 0-100 主灯色温
- light.colortemp2          int RW 0-100 氛围灯色温
- focus.plus / focus.subtract bool W 焦距加 / 焦距减 (长按字段不暴露)
- volume1.volume            int RW 0-13 音量
- position.plus / position.subtract bool W 位置加 / 位置减
- correct.correct           bool W  四角矫正
- netInfo.*                 R 只读: 信号强度 / BSSID / IP / SSID / RSSI

说明: 只写不上报的服务, HA 实体状态可能为空; 每条命令需真机回推确认后才算可用。
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .api import EntitySpec
from .context import DeviceContext


# ---- 枚举常量 (controlKey.mode) ------------------------------------------

_CONTROL_KEYS: tuple[tuple[str, int], ...] = (
    ("上", 0),
    ("下", 1),
    ("左", 2),
    ("右", 3),
    ("确认", 4),
    ("返回", 5),
    ("主页", 6),
    ("菜单", 7),
    ("阿拉丁模式", 9),
)

# netInfo.intensity enumVal -> 信号格数
_SIGNAL_BARS: dict[str, int] = {"20": 0, "40": 1, "60": 2, "80": 3, "100": 4}


# ---- 工具函数 ------------------------------------------------------------

def _service(
    profile: Mapping[str, Any] | None, sid: str
) -> Mapping[str, Any] | None:
    if not profile:
        return None
    for service in profile.get("services", ()):
        if isinstance(service, Mapping) and service.get("serviceId") == sid:
            return service
    return None


def _char(
    profile: Mapping[str, Any] | None, sid: str, name: str
) -> Mapping[str, Any] | None:
    service = _service(profile, sid)
    if service is None:
        return None
    for field in service.get("characteristics", ()):
        if isinstance(field, Mapping) and field.get("characteristicName") == name:
            return field
    return None


def _enum_options(
    profile: Mapping[str, Any] | None, sid: str, name: str
) -> list[tuple[str, str]]:
    """Return [(label, enumVal_str), ...] from the Profile enumList."""
    field = _char(profile, sid, name)
    if not field:
        return []
    options: list[tuple[str, str]] = []
    for opt in field.get("enumList", ()):
        if isinstance(opt, Mapping):
            label = str(opt.get("descCh") or opt.get("enumVal"))
            options.append((label, str(opt.get("enumVal"))))
    return options


def _enum_value_to_label(
    options: list[tuple[str, str]], value: Any
) -> str | None:
    if value is None:
        return None
    raw = str(value)
    for label, val in options:
        if val == raw:
            return label
    return raw


def _enum_label_to_value(
    options: list[tuple[str, str]], label: str
) -> str | None:
    for item_label, val in options:
        if item_label == label:
            return val
    return None


def _int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return None


def _bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        if value.casefold() in {"1", "true", "on"}:
            return True
        if value.casefold() in {"0", "false", "off"}:
            return False
    if isinstance(value, (int, float)):
        return bool(value)
    return None


# ---- 命令动作 ------------------------------------------------------------

async def _send_bool(context: DeviceContext, sid: str, field: str, on: bool) -> None:
    await context.async_send_service(sid, {field: 1 if on else 0})


async def _send_int(
    context: DeviceContext, sid: str, field: str, value: Any
) -> None:
    number = _int(value)
    if number is None:
        raise ValueError(f"{sid}.{field} 需要整数, 收到 {value!r}")
    await context.async_send_service(sid, {field: number})


def _key_press(sid: str, field: str, value: int) -> dict[str, Any]:
    async def press(context: DeviceContext, _data: Mapping[str, Any]) -> None:
        await context.async_send_service(sid, {field: value})

    return {"press": press}


# ---- 适配器 --------------------------------------------------------------

class Product2LIZAdapter:
    """达伦阿拉丁神灯 X30 Pro (prod 2LIZ) 适配器。"""

    prod_id = "2LIZ"

    def entities(self, context: DeviceContext) -> tuple[EntitySpec, ...]:
        profile = context.profile
        entities: list[EntitySpec] = []

        # ---- switch: 电源 -------------------------------------------------
        if context.has_service("switch"):

            def power_state(device: DeviceContext) -> Mapping[str, Any]:
                return {"is_on": _bool(device.value("switch", "on"))}

            entities.append(
                EntitySpec(
                    platform="switch",
                    key="power",
                    name="电源",
                    state=power_state,
                    actions={
                        "turn_on": lambda c, _d: _send_bool(c, "switch", "on", True),
                        "turn_off": lambda c, _d: _send_bool(c, "switch", "on", False),
                    },
                )
            )

        # ---- switch: 灯光开关 ---------------------------------------------
        if context.has_service("light"):

            def light_switch_state(device: DeviceContext) -> Mapping[str, Any]:
                return {"is_on": _bool(device.value("light", "lightswtich"))}

            entities.append(
                EntitySpec(
                    platform="switch",
                    key="light_switch",
                    name="灯光开关",
                    state=light_switch_state,
                    actions={
                        "turn_on": lambda c, _d: _send_bool(c, "light", "lightswtich", True),
                        "turn_off": lambda c, _d: _send_bool(c, "light", "lightswtich", False),
                    },
                )
            )

        # ---- number: 音量 0-13 -------------------------------------------
        if context.has_service("volume1"):

            def volume_state(device: DeviceContext) -> Mapping[str, Any]:
                return {"native_value": _int(device.value("volume1", "volume"))}

            entities.append(
                EntitySpec(
                    platform="number",
                    key="volume",
                    name="音量",
                    state=volume_state,
                    metadata={"min": 0, "max": 13, "step": 1, "unit": "级"},
                    actions={
                        "set_value": lambda c, d: _send_int(c, "volume1", "volume", d["value"]),
                    },
                )
            )

        # ---- number: 主/氛围灯亮度与色温 0-100 ---------------------------
        light_numbers: tuple[tuple[str, str, str, str], ...] = (
            ("main_brightness", "主灯亮度", "lightlevel1"),
            ("amb_brightness", "氛围灯亮度", "lightlevel2"),
            ("main_colortemp", "主灯色温", "colortemp1"),
            ("amb_colortemp", "氛围灯色温", "colortemp2"),
        )
        if context.has_service("light"):
            for key, name, field in light_numbers:
                def make_state(field: str):
                    def state(device: DeviceContext) -> Mapping[str, Any]:
                        return {"native_value": _int(device.value("light", field))}
                    return state

                entities.append(
                    EntitySpec(
                        platform="number",
                        key=key,
                        name=name,
                        state=make_state(field),
                        metadata={"min": 0, "max": 100, "step": 1},
                        actions={
                            "set_value": (
                                lambda c, d, f=field: _send_int(c, "light", f, d["value"])
                            ),
                        },
                    )
                )

        # ---- select: 灯光模式 (只写不上报) -------------------------------
        if context.has_service("light"):
            mode_options = _enum_options(profile, "light", "lightmode")
            if mode_options:

                def light_mode_state(device: DeviceContext) -> Mapping[str, Any]:
                    value = _int(device.value("light", "lightmode"))
                    return {"current_option": _enum_value_to_label(mode_options, value)}

                async def select_light_mode(
                    context: DeviceContext, data: Mapping[str, Any]
                ) -> None:
                    val = _enum_label_to_value(mode_options, data["option"])
                    if val is None:
                        raise ValueError(f"unknown light mode: {data['option']}")
                    await context.async_send_service("light", {"lightmode": int(val)})

                entities.append(
                    EntitySpec(
                        platform="select",
                        key="light_mode",
                        name="灯光模式",
                        state=light_mode_state,
                        metadata={"options": [label for label, _ in mode_options]},
                        actions={"select_option": select_light_mode},
                    )
                )

        # ---- select: 数字变焦档位 ---------------------------------------
        if context.has_service("digitalzoom"):
            zoom_options = _enum_options(profile, "digitalzoom", "digitalzoom")
            if zoom_options:

                def zoom_state(device: DeviceContext) -> Mapping[str, Any]:
                    value = _int(device.value("digitalzoom", "digitalzoom"))
                    return {"current_option": _enum_value_to_label(zoom_options, value)}

                async def select_zoom(
                    context: DeviceContext, data: Mapping[str, Any]
                ) -> None:
                    val = _enum_label_to_value(zoom_options, data["option"])
                    if val is None:
                        raise ValueError(f"unknown zoom: {data['option']}")
                    await context.async_send_service(
                        "digitalzoom", {"digitalzoom": int(val)}
                    )

                entities.append(
                    EntitySpec(
                        platform="select",
                        key="zoom",
                        name="数字变焦",
                        state=zoom_state,
                        metadata={"options": [label for label, _ in zoom_options]},
                        actions={"select_option": select_zoom},
                    )
                )

        # ---- button: 方向/功能键 (controlKey) -----------------------------
        if context.has_service("controlKey"):
            for label, val in _CONTROL_KEYS:
                entities.append(
                    EntitySpec(
                        platform="button",
                        key=f"key_{val}",
                        name=label,
                        state=lambda _d: {},
                        actions=_key_press("controlKey", "mode", val),
                    )
                )

        # ---- button: 调焦 / 位置 / 矫正 ---------------------------------
        if context.has_service("focus"):
            entities.append(
                EntitySpec(
                    platform="button",
                    key="focus_plus",
                    name="焦距加",
                    state=lambda _d: {},
                    actions=_key_press("focus", "plus", 1),
                )
            )
            entities.append(
                EntitySpec(
                    platform="button",
                    key="focus_subtract",
                    name="焦距减",
                    state=lambda _d: {},
                    actions=_key_press("focus", "subtract", 1),
                )
            )

        if context.has_service("position"):
            entities.append(
                EntitySpec(
                    platform="button",
                    key="position_plus",
                    name="位置加",
                    state=lambda _d: {},
                    actions=_key_press("position", "plus", 1),
                )
            )
            entities.append(
                EntitySpec(
                    platform="button",
                    key="position_subtract",
                    name="位置减",
                    state=lambda _d: {},
                    actions=_key_press("position", "subtract", 1),
                )
            )

        if context.has_service("correct"):
            entities.append(
                EntitySpec(
                    platform="button",
                    key="correct",
                    name="四角矫正",
                    state=lambda _d: {},
                    actions=_key_press("correct", "correct", 1),
                )
            )

        # ---- sensor: 网络信息 (只读) -------------------------------------
        if context.has_service("netInfo"):

            def net_info_state(device: DeviceContext) -> Mapping[str, Any]:
                intensity = device.value("netInfo", "intensity")
                bars = _SIGNAL_BARS.get(str(intensity)) if intensity is not None else None
                attributes: dict[str, Any] = {
                    "IP": device.value("netInfo", "IP"),
                    "MAC地址": device.value("netInfo", "BSSID"),
                    "RSSI": _int(device.value("netInfo", "RSSI")),
                    "信号格数": bars,
                }
                return {
                    "native_value": device.value("netInfo", "SSID"),
                    "extra_state_attributes": attributes,
                }

            entities.append(
                EntitySpec(
                    platform="sensor",
                    key="net_info",
                    name="网络信息",
                    state=net_info_state,
                    metadata={"entity_category": "diagnostic"},
                )
            )

        return tuple(entities)


ADAPTER = Product2LIZAdapter()

# aioesphomeapi is intentionally NOT installed: Home Assistant's benchmark environment lacked it,
# so the ESPHome enum and info types are Unknown. That is the condition under which the records appear.
from enum import StrEnum

from aioesphomeapi import ClimateInfo, ClimateMode, ClimateSwingMode, NumberInfo
from aioesphomeapi import NumberMode as EsphomeNumberMode

from enum_mapper import EsphomeEnumMapper


class HVACMode(StrEnum):
    OFF = "off"


class NumberMode(StrEnum):
    AUTO = "auto"
    BOX = "box"


_CLIMATE_MODES: EsphomeEnumMapper[ClimateMode, HVACMode] = EsphomeEnumMapper({ClimateMode.OFF: HVACMode.OFF})
_SWING_MODES: EsphomeEnumMapper[ClimateSwingMode, str] = EsphomeEnumMapper({ClimateSwingMode.OFF: "off"})
NUMBER_MODES: EsphomeEnumMapper[EsphomeNumberMode, NumberMode] = EsphomeEnumMapper(
    {EsphomeNumberMode.AUTO: NumberMode.AUTO, EsphomeNumberMode.BOX: NumberMode.BOX}
)


class ClimateEntity:
    _attr_hvac_modes: list[HVACMode]
    _attr_swing_modes: list[str] | None


class NumberEntity:
    _attr_mode: NumberMode


class EsphomeClimateEntity(ClimateEntity):
    def _on_static_info_update(self, static_info: ClimateInfo) -> None:
        # homeassistant/components/esphome/climate.py:140 (HO5)
        self._attr_hvac_modes = [_CLIMATE_MODES.from_esphome(mode) for mode in static_info.supported_modes]
        # homeassistant/components/esphome/climate.py:150 (HO6)
        self._attr_swing_modes = [_SWING_MODES.from_esphome(mode) for mode in static_info.supported_swing_modes]


class EsphomeNumber(NumberEntity):
    def _on_static_info_update(self, static_info: NumberInfo) -> None:
        # homeassistant/components/esphome/number.py:55 (HO7)
        if mode := static_info.mode:
            self._attr_mode = NUMBER_MODES.from_esphome(mode)
        else:
            self._attr_mode = NumberMode.AUTO

"""Entité climat."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    SWING_OFF,
    SWING_ON,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CURRENT_TEMP_SCALE,
    DP_CURRENT_TEMP,
    DP_FAN,
    DP_HSWING,
    DP_MODE,
    DP_POWER,
    DP_TARGET_TEMP,
    DP_TO_FAN,
    DP_TO_MODE,
    DP_VSWING,
    FAN_TO_DP,
    HSWING_OFF,
    HSWING_ON,
    MODE_TO_DP,
    TEMP_MAX,
    TEMP_MIN,
    VSWING_OFF,
    VSWING_ON,
)
from .coordinator import InventorConfigEntry
from .entity import ClimEntity

NATIVE_TEMPERATURES = hasattr(ClimateEntity, "native_current_temperature")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InventorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([InventorClimate(entry.runtime_data, "climate")])


class InventorClimate(ClimEntity, ClimateEntity):
    """La clim elle-même."""

    _attr_name = None  # prend le nom de l'appareil
    _attr_hvac_modes = [HVACMode.OFF, *(HVACMode(m) for m in MODE_TO_DP)]
    _attr_fan_modes = list(FAN_TO_DP)
    _attr_swing_modes = [SWING_ON, SWING_OFF]
    _attr_swing_horizontal_modes = [SWING_ON, SWING_OFF]
    _attr_min_temp = TEMP_MIN
    _attr_max_temp = TEMP_MAX
    _attr_target_temperature_step = 1
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.SWING_MODE
        | ClimateEntityFeature.SWING_HORIZONTAL_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    @property
    def hvac_mode(self) -> HVACMode | None:
        if self.dp(DP_POWER) is False:
            return HVACMode.OFF
        mode = DP_TO_MODE.get(self.dp(DP_MODE))
        return HVACMode(mode) if mode else None

    def _target(self) -> float | None:
        return self.dp(DP_TARGET_TEMP)

    def _current(self) -> float | None:
        value = self.dp(DP_CURRENT_TEMP)
        if value is None:
            return None
        return value / CURRENT_TEMP_SCALE

    # Celsius uniquement : en Fahrenheit la clim utilise d'autres DP (23, 24).
    # HA 2026.12 renomme les températures en native_* (les anciens noms
    # cesseront de marcher en 2027.11) : on fournit ceux de la version en place.
    if NATIVE_TEMPERATURES:
        _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
        native_target_temperature = property(_target)
        native_current_temperature = property(_current)
    else:
        _attr_temperature_unit = UnitOfTemperature.CELSIUS
        target_temperature = property(_target)
        current_temperature = property(_current)

    @property
    def fan_mode(self) -> str | None:
        return DP_TO_FAN.get(self.dp(DP_FAN))

    @property
    def swing_mode(self) -> str:
        return SWING_ON if self.dp(DP_VSWING) == VSWING_ON else SWING_OFF

    @property
    def swing_horizontal_mode(self) -> str:
        return SWING_ON if self.dp(DP_HSWING) == HSWING_ON else SWING_OFF

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            await self.async_set({DP_POWER: False})
            return
        await self.async_set({DP_POWER: True, DP_MODE: MODE_TO_DP[hvac_mode]})

    async def async_turn_on(self) -> None:
        await self.async_set({DP_POWER: True})

    async def async_turn_off(self) -> None:
        await self.async_set({DP_POWER: False})

    async def async_set_temperature(self, **kwargs: Any) -> None:
        values: dict[str, Any] = {}
        if (mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            if mode == HVACMode.OFF:
                values[DP_POWER] = False
            else:
                values[DP_POWER] = True
                values[DP_MODE] = MODE_TO_DP[mode]
        if (temp := kwargs.get(ATTR_TEMPERATURE)) is not None:
            values[DP_TARGET_TEMP] = round(temp)
        if values:
            await self.async_set(values)

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        await self.async_set({DP_FAN: FAN_TO_DP[fan_mode]})

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        await self.async_set(
            {DP_VSWING: VSWING_ON if swing_mode == SWING_ON else VSWING_OFF}
        )

    async def async_set_swing_horizontal_mode(self, swing_horizontal_mode: str) -> None:
        await self.async_set(
            {DP_HSWING: HSWING_ON if swing_horizontal_mode == SWING_ON else HSWING_OFF}
        )

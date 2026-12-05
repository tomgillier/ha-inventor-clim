"""Écran de la clim (affichage de la température)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DP_DISPLAY
from .coordinator import InventorConfigEntry
from .entity import ClimEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InventorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([ClimDisplay(entry.runtime_data, "light_display")])


class ClimDisplay(ClimEntity, LightEntity):
    _attr_translation_key = "display"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}

    @property
    def is_on(self) -> bool | None:
        value = self.dp(DP_DISPLAY)
        return None if value is None else bool(value)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.async_set({DP_DISPLAY: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.async_set({DP_DISPLAY: False})

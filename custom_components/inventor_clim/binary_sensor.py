"""Défaut signalé par la clim."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DP_FAULT
from .coordinator import InventorConfigEntry
from .entity import ClimEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InventorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([ClimProblem(entry.runtime_data, "binary_sensor_problem")])


class ClimProblem(ClimEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self) -> bool | None:
        value = self.dp(DP_FAULT)
        return None if value is None else value != 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"code_defaut": self.dp(DP_FAULT)}

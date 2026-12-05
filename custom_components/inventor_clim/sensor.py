"""Capteur de particules fines (si la clim en a un)."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfDensity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DP_PM25
from .coordinator import InventorConfigEntry
from .entity import ClimEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InventorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([ClimPM25(entry.runtime_data, "sensor_pm25")])


class ClimPM25(ClimEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.PM25
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfDensity.MICROGRAMS_PER_CUBIC_METER
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    # Les modèles sans capteur renvoient toujours 0 : désactivé par défaut.
    _attr_entity_registry_enabled_default = False

    @property
    def native_value(self) -> int | None:
        return self.dp(DP_PM25)

"""Base commune des entités."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ClimCoordinator

# Suffixes d'identifiant unique, identiques à ceux de Tuya Local pour pouvoir
# reprendre ses entités sans changer leur entity_id.
UNIQUE_KEYS = {
    "climate",
    "light_display",
    "switch_emergency_heat",
    "switch_quiet",
    "switch_sleep",
    "switch_health",
    "switch_turbo",
    "switch_anti_frost",
    "switch_self_clean",
    "switch_anti_mould",
    "sensor_pm25",
    "binary_sensor_problem",
    "select_motion_detection",
    "select_vertical_swing",
    "select_horizontal_swing",
}


def device_info(device_id: str, name: str) -> dict[str, Any]:
    """Description de l'appareil dans le registre de HA."""
    return {
        "identifiers": {(DOMAIN, device_id)},
        "name": name,
        "manufacturer": "Inventor",
        "model": "Comfort (Tuya)",
    }


class ClimEntity(CoordinatorEntity[ClimCoordinator]):
    """Entité liée à une clim."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ClimCoordinator, key: str) -> None:
        super().__init__(coordinator)
        assert key in UNIQUE_KEYS
        self._attr_unique_id = f"{coordinator.device_id}-{key}"
        self._attr_device_info = DeviceInfo(
            **device_info(coordinator.device_id, coordinator.config_entry.title)
        )

    def dp(self, dp: str) -> Any:
        """Valeur actuelle d'un DP (None si inconnue)."""
        return (self.coordinator.data or {}).get(dp)

    async def async_set(self, values: dict[str, Any]) -> None:
        await self.coordinator.async_set(values)

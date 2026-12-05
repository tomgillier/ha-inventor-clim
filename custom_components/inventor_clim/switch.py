"""Interrupteurs (modes et fonctions de la clim)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    DP_ANTI_FROST,
    DP_ANTI_MOULD,
    DP_EMERGENCY_HEAT,
    DP_HEALTH,
    DP_QUIET,
    DP_SELF_CLEAN,
    DP_SLEEP,
    DP_TURBO,
)
from .coordinator import InventorConfigEntry
from .entity import ClimEntity


@dataclass(frozen=True, kw_only=True)
class ClimSwitchDescription(SwitchEntityDescription):
    dp: str


SWITCHES = (
    ClimSwitchDescription(
        key="switch_emergency_heat",
        dp=DP_EMERGENCY_HEAT,
        translation_key="emergency_heat",
    ),
    ClimSwitchDescription(
        key="switch_quiet",
        dp=DP_QUIET,
        translation_key="quiet",
        entity_category=EntityCategory.CONFIG,
    ),
    ClimSwitchDescription(
        key="switch_sleep",
        dp=DP_SLEEP,
        translation_key="sleep",
        entity_category=EntityCategory.CONFIG,
    ),
    ClimSwitchDescription(
        key="switch_health",
        dp=DP_HEALTH,
        translation_key="health",
        entity_category=EntityCategory.CONFIG,
    ),
    ClimSwitchDescription(
        key="switch_turbo",
        dp=DP_TURBO,
        translation_key="turbo",
        entity_category=EntityCategory.CONFIG,
    ),
    ClimSwitchDescription(
        key="switch_anti_frost", dp=DP_ANTI_FROST, translation_key="anti_frost"
    ),
    ClimSwitchDescription(
        key="switch_self_clean", dp=DP_SELF_CLEAN, translation_key="self_clean"
    ),
    ClimSwitchDescription(
        key="switch_anti_mould", dp=DP_ANTI_MOULD, translation_key="anti_mould"
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InventorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(ClimSwitch(entry.runtime_data, d) for d in SWITCHES)


class ClimSwitch(ClimEntity, SwitchEntity):
    entity_description: ClimSwitchDescription

    def __init__(self, coordinator, description: ClimSwitchDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        value = self.dp(self.entity_description.dp)
        return None if value is None else bool(value)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.async_set({self.entity_description.dp: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.async_set({self.entity_description.dp: False})

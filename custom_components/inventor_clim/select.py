"""Listes de choix : position des volets, détection de présence."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    DP_HSWING,
    DP_MOTION,
    DP_VSWING,
    HSWING_OPTIONS,
    MOTION_OPTIONS,
    VSWING_OPTIONS,
)
from .coordinator import InventorConfigEntry
from .entity import ClimEntity


@dataclass(frozen=True, kw_only=True)
class ClimSelectDescription(SelectEntityDescription):
    dp: str
    values: dict[str, str]  # option → valeur DP


SELECTS = (
    ClimSelectDescription(
        key="select_vertical_swing",
        dp=DP_VSWING,
        values=VSWING_OPTIONS,
        translation_key="vertical_swing",
        entity_category=EntityCategory.CONFIG,
    ),
    ClimSelectDescription(
        key="select_horizontal_swing",
        dp=DP_HSWING,
        values=HSWING_OPTIONS,
        translation_key="horizontal_swing",
        entity_category=EntityCategory.CONFIG,
    ),
    ClimSelectDescription(
        key="select_motion_detection",
        dp=DP_MOTION,
        values=MOTION_OPTIONS,
        translation_key="motion_detection",
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InventorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(ClimSelect(entry.runtime_data, d) for d in SELECTS)


class ClimSelect(ClimEntity, SelectEntity):
    entity_description: ClimSelectDescription

    def __init__(self, coordinator, description: ClimSelectDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._attr_options = list(description.values)
        self._by_value = {v: k for k, v in description.values.items()}

    @property
    def current_option(self) -> str | None:
        return self._by_value.get(self.dp(self.entity_description.dp))

    async def async_select_option(self, option: str) -> None:
        await self.async_set(
            {self.entity_description.dp: self.entity_description.values[option]}
        )

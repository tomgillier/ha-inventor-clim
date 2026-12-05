"""Clim Inventor (locale) : pilotage local des clims Inventor Comfort (Tuya)."""

from __future__ import annotations

import logging

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from .const import CONF_DEVICE_ID, CONF_MIGRATE_FROM, DOMAIN
from .coordinator import ClimCoordinator, InventorConfigEntry
from .entity import UNIQUE_KEYS, device_info

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.CLIMATE,
    Platform.LIGHT,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

TUYA_LOCAL = "tuya_local"


async def async_setup_entry(hass: HomeAssistant, entry: InventorConfigEntry) -> bool:
    """Démarre une clim."""
    coordinator = ClimCoordinator(hass, entry)
    if entry.data.get(CONF_MIGRATE_FROM):
        _migrate_from_tuya_local(hass, entry)
    # Pas de async_config_entry_first_refresh : si la clim est injoignable au
    # démarrage, ses entités apparaissent « indisponibles » et la recherche
    # d'IP se lance quand même, au lieu de bloquer l'entrée en erreur.
    await coordinator.async_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: InventorConfigEntry) -> bool:
    """Arrête une clim."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await hass.async_add_executor_job(entry.runtime_data.client.close)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: InventorConfigEntry) -> None:
    """Nettoie l'éventuel avertissement « injoignable »."""
    ir.async_delete_issue(hass, DOMAIN, f"unreachable_{entry.data[CONF_DEVICE_ID]}")


def _migrate_from_tuya_local(hass: HomeAssistant, entry: InventorConfigEntry) -> None:
    """Reprend les entités d'une entrée Tuya Local désactivée.

    Les entités gardent leur entity_id, leur historique, leur nom et leur
    pièce : seul l'intégration qui les fournit change. L'entrée Tuya Local
    reste en place (désactivée) pour pouvoir revenir en arrière.
    """
    old_entry_id = entry.data[CONF_MIGRATE_FROM]
    device_id = entry.data[CONF_DEVICE_ID]
    old_entry = hass.config_entries.async_get_entry(old_entry_id)
    if old_entry is not None and old_entry.disabled_by is None:
        _LOGGER.warning(
            "Migration de %s reportée : l'entrée Tuya Local est encore active",
            entry.title,
        )
        return

    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    new_device = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id, **device_info(device_id, entry.title)
    )
    old_device = dev_reg.async_get_device_by_identifier(
        (TUYA_LOCAL, device_id), old_entry_id
    )
    if old_device is not None:
        dev_reg.async_update_device(
            new_device.id,
            area_id=old_device.area_id,
            name_by_user=old_device.name_by_user,
        )

    moved = 0
    prefix = f"{device_id}-"
    for reg_entry in er.async_entries_for_config_entry(ent_reg, old_entry_id):
        if reg_entry.platform != TUYA_LOCAL:
            continue
        if not reg_entry.unique_id.startswith(prefix):
            continue
        if reg_entry.unique_id[len(prefix) :] not in UNIQUE_KEYS:
            continue
        try:
            ent_reg.async_update_entity_platform(
                reg_entry.entity_id,
                DOMAIN,
                new_config_entry_id=entry.entry_id,
                new_device_id=new_device.id,
            )
            # Tuya Local désactivait certaines entités : on garde le choix
            # de l'utilisateur, mais on réactive celles qu'il n'a pas touchées
            # et que l'entrée Tuya Local désactivée aurait cachées.
            if reg_entry.disabled_by is er.RegistryEntryDisabler.CONFIG_ENTRY:
                ent_reg.async_update_entity(reg_entry.entity_id, disabled_by=None)
            moved += 1
        except ValueError as err:
            _LOGGER.warning("Entité %s non reprise : %s", reg_entry.entity_id, err)

    _LOGGER.warning("%s : %d entités reprises depuis Tuya Local", entry.title, moved)
    data = {k: v for k, v in entry.data.items() if k != CONF_MIGRATE_FROM}
    hass.config_entries.async_update_entry(entry, data=data)

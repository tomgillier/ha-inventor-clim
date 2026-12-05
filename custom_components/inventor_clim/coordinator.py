"""Interrogation périodique d'une clim et suivi automatique de son IP."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_PROTOCOL_VERSION,
    DOMAIN,
    FAILURES_BEFORE_RELOCATE,
    RELOCATE_COOLDOWN,
    SCAN_INTERVAL,
)
from .device import ClimClient, TuyaError, locate

_LOGGER = logging.getLogger(__name__)

type InventorConfigEntry = ConfigEntry[ClimCoordinator]


class ClimCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Lit les DP toutes les 15 s ; retrouve la clim si son IP change."""

    config_entry: InventorConfigEntry

    def __init__(self, hass: HomeAssistant, entry: InventorConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=SCAN_INTERVAL,
        )
        self.device_id: str = entry.data[CONF_DEVICE_ID]
        self.client = ClimClient(
            self.device_id,
            entry.data[CONF_HOST],
            entry.data[CONF_LOCAL_KEY],
            entry.data[CONF_PROTOCOL_VERSION],
        )
        self._failures = 0
        self._last_relocate = None

    @property
    def issue_id(self) -> str:
        return f"unreachable_{self.device_id}"

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            dps = await self.hass.async_add_executor_job(self.client.status)
        except TuyaError as err:
            self._failures += 1
            if self._failures >= FAILURES_BEFORE_RELOCATE:
                if await self._async_relocate():
                    try:
                        dps = await self.hass.async_add_executor_job(self.client.status)
                    except TuyaError as err2:
                        raise UpdateFailed(str(err2)) from err2
                    return self._ok(dps)
                self._raise_issue()
            raise UpdateFailed(f"{self.client.host} ne répond pas ({err})") from err
        return self._ok(dps)

    def _ok(self, dps: dict[str, Any]) -> dict[str, Any]:
        if self._failures >= FAILURES_BEFORE_RELOCATE:
            ir.async_delete_issue(self.hass, DOMAIN, self.issue_id)
        self._failures = 0
        # Les clims n'envoient parfois qu'une partie des DP : on fusionne.
        return {**(self.data or {}), **dps}

    async def _async_relocate(self) -> bool:
        """Cherche la clim sur le réseau ; met à jour l'IP si elle a changé."""
        now = dt_util.utcnow()
        if self._last_relocate and now - self._last_relocate < RELOCATE_COOLDOWN:
            return False
        self._last_relocate = now
        new_ip = await self.hass.async_add_executor_job(
            locate, self.device_id, self.client.local_key, self.client.protocol
        )
        if not new_ip or new_ip == self.client.host:
            return False
        _LOGGER.warning(
            "%s : nouvelle IP %s (avant %s), configuration mise à jour",
            self.config_entry.title,
            new_ip,
            self.client.host,
        )
        await self.hass.async_add_executor_job(self.client.set_host, new_ip)
        # Pas de rechargement : le client utilise déjà la nouvelle IP
        # (voir async_update_listener dans __init__.py).
        self.hass.config_entries.async_update_entry(
            self.config_entry,
            data={**self.config_entry.data, CONF_HOST: new_ip},
        )
        return True

    def _raise_issue(self) -> None:
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            self.issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="unreachable",
            translation_placeholders={
                "name": self.config_entry.title,
                "host": self.client.host,
            },
        )

    async def async_set(self, values: dict[str, Any]) -> None:
        """Envoie des valeurs puis met à jour l'état affiché."""
        try:
            await self.hass.async_add_executor_job(self.client.set_dps, values)
        except TuyaError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        # Affichage immédiat (optimiste), puis relecture réelle.
        self.async_set_updated_data({**(self.data or {}), **values})
        await self.async_request_refresh()

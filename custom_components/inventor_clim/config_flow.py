"""Assistant d'ajout et de reconfiguration.

Principes : on ne perd jamais ce qui a été saisi (les formulaires sont
réaffichés pré-remplis en cas d'erreur), et tout se corrige après coup avec
« Reconfigurer » sans supprimer l'appareil.
"""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntryDisabler,
    ConfigFlow,
    ConfigFlowResult,
)
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_MIGRATE_FROM,
    CONF_PROTOCOL_VERSION,
    DEFAULT_PROTOCOL,
    DOMAIN,
    PROTOCOL_VERSIONS,
)
from .device import TuyaError, locate, scan_network, test_connection

_LOGGER = logging.getLogger(__name__)

TUYA_LOCAL = "tuya_local"
AUTO = "auto"
CONF_DEVICE = "device"
CONF_ENTRY = "entry"
CONF_SAVE_ANYWAY = "save_anyway"

PROTOCOL_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[AUTO, *(str(v) for v in PROTOCOL_VERSIONS)],
        mode=SelectSelectorMode.DROPDOWN,
    )
)
PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _protocol(value: Any) -> float | None:
    return None if value in (None, "", AUTO) else float(value)


class InventorClimConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ajout d'une clim."""

    VERSION = 1

    def __init__(self) -> None:
        self._found: dict[str, dict[str, Any]] = {}
        self._device: dict[str, Any] = {}

    # --- Choix de la méthode ---------------------------------------------
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        options = ["scan", "manual"]
        if self._tuya_local_candidates():
            options.insert(0, "import_tuya_local")
        return self.async_show_menu(step_id="user", menu_options=options)

    # --- Recherche sur le réseau -------------------------------------------
    async def async_step_scan(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self._device = dict(self._found[user_input[CONF_DEVICE]])
            return await self.async_step_credentials()

        configured = {
            e.unique_id for e in self._async_current_entries(include_ignore=False)
        }
        devices = await self.hass.async_add_executor_job(scan_network)
        self._found = {
            d["device_id"]: d for d in devices if d["device_id"] not in configured
        }
        if not self._found:
            return self.async_show_menu(
                step_id="scan_empty", menu_options=["scan", "manual"]
            )
        options = [
            SelectOptionDict(
                value=d["device_id"],
                label=(
                    f"{d['host']} — {d['device_id']}"
                    + ("" if d["supported"] else " (modèle non reconnu)")
                ),
            )
            for d in sorted(
                self._found.values(), key=lambda d: (not d["supported"], d["host"])
            )
        ]
        return self.async_show_form(
            step_id="scan",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_DEVICE): SelectSelector(
                        SelectSelectorConfig(
                            options=options, mode=SelectSelectorMode.LIST
                        )
                    )
                }
            ),
        )

    # --- Saisie manuelle -----------------------------------------------------
    async def async_step_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self._device = {
                "device_id": user_input[CONF_DEVICE_ID].strip(),
                "host": user_input[CONF_HOST].strip(),
                "protocol": _protocol(user_input[CONF_PROTOCOL_VERSION]),
            }
            return await self.async_step_credentials()
        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_DEVICE_ID): str,
                    vol.Required(CONF_HOST): str,
                    vol.Required(
                        CONF_PROTOCOL_VERSION, default=AUTO
                    ): PROTOCOL_SELECTOR,
                }
            ),
        )

    # --- Nom et clé locale ---------------------------------------------------
    async def async_step_credentials(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        placeholders = {"error": ""}
        device = self._device
        if user_input is not None:
            await self.async_set_unique_id(device["device_id"])
            self._abort_if_unique_id_configured()
            try:
                protocol, _ = await self.hass.async_add_executor_job(
                    test_connection,
                    device["device_id"],
                    device["host"],
                    user_input[CONF_LOCAL_KEY].strip(),
                    device.get("protocol"),
                )
            except TuyaError as err:
                errors["base"] = "cannot_connect"
                placeholders["error"] = str(err)
            else:
                return self.async_create_entry(
                    title=user_input[CONF_NAME].strip(),
                    data={
                        CONF_DEVICE_ID: device["device_id"],
                        CONF_HOST: device["host"],
                        CONF_LOCAL_KEY: user_input[CONF_LOCAL_KEY].strip(),
                        CONF_PROTOCOL_VERSION: protocol,
                    },
                )
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME): str,
                vol.Required(CONF_LOCAL_KEY): PASSWORD,
            }
        )
        return self.async_show_form(
            step_id="credentials",
            # Pré-remplissage avec la saisie précédente : rien à retaper.
            data_schema=self.add_suggested_values_to_schema(
                schema, user_input or {CONF_NAME: "Clim"}
            ),
            errors=errors,
            description_placeholders={
                "device_id": device["device_id"],
                "host": device["host"],
                **placeholders,
            },
        )

    # --- Reprise depuis Tuya Local ---------------------------------------------
    def _tuya_local_candidates(self) -> dict[str, Any]:
        configured = {
            e.unique_id for e in self._async_current_entries(include_ignore=False)
        }
        return {
            e.entry_id: e
            for e in self.hass.config_entries.async_entries(TUYA_LOCAL)
            if e.data.get(CONF_DEVICE_ID)
            and e.data.get(CONF_LOCAL_KEY)
            and e.data[CONF_DEVICE_ID] not in configured
        }

    async def async_step_import_tuya_local(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        candidates = self._tuya_local_candidates()
        errors: dict[str, str] = {}
        placeholders = {"error": ""}
        if user_input is not None and user_input[CONF_ENTRY] in candidates:
            old = candidates[user_input[CONF_ENTRY]]
            config = {**old.data, **old.options}
            device_id = config[CONF_DEVICE_ID]
            await self.async_set_unique_id(device_id)
            self._abort_if_unique_id_configured()
            host, key = config.get(CONF_HOST, ""), config[CONF_LOCAL_KEY]
            protocol = _protocol(config.get(CONF_PROTOCOL_VERSION)) or DEFAULT_PROTOCOL
            try:
                protocol, _ = await self.hass.async_add_executor_job(
                    test_connection, device_id, host, key, protocol
                )
            except TuyaError as err:
                # L'IP a peut-être changé : on cherche la clim par son ID.
                new_host = await self.hass.async_add_executor_job(
                    locate, device_id, key, protocol
                )
                if new_host:
                    host = new_host
                else:
                    errors["base"] = "cannot_connect"
                    placeholders["error"] = str(err)
            if not errors:
                # Tuya Local est désactivé (pas supprimé) : ses entités sont
                # reprises au démarrage de la nouvelle entrée.
                await self.hass.config_entries.async_set_disabled_by(
                    old.entry_id, ConfigEntryDisabler.USER
                )
                return self.async_create_entry(
                    title=old.title,
                    data={
                        CONF_DEVICE_ID: device_id,
                        CONF_HOST: host,
                        CONF_LOCAL_KEY: key,
                        CONF_PROTOCOL_VERSION: protocol,
                        CONF_MIGRATE_FROM: old.entry_id,
                    },
                )
        if not candidates:
            return self.async_abort(reason="no_tuya_local")
        options = [
            SelectOptionDict(
                value=e.entry_id,
                label=f"{e.title} ({e.data.get(CONF_HOST, '?')})",
            )
            for e in candidates.values()
        ]
        return self.async_show_form(
            step_id="import_tuya_local",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ENTRY): SelectSelector(
                        SelectSelectorConfig(
                            options=options, mode=SelectSelectorMode.LIST
                        )
                    )
                }
            ),
            errors=errors,
            description_placeholders=placeholders,
        )

    # --- Reconfigurer ------------------------------------------------------------
    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        placeholders = {"error": ""}
        current = {
            CONF_HOST: entry.data[CONF_HOST],
            CONF_LOCAL_KEY: entry.data[CONF_LOCAL_KEY],
            CONF_PROTOCOL_VERSION: str(entry.data[CONF_PROTOCOL_VERSION]),
        }
        if user_input is not None:
            device_id = entry.data[CONF_DEVICE_ID]
            host = user_input.get(CONF_HOST, "").strip()
            key = user_input[CONF_LOCAL_KEY].strip()
            protocol = _protocol(user_input[CONF_PROTOCOL_VERSION])
            if not host:
                # Champ vide : chercher la clim sur le réseau.
                host = (
                    await self.hass.async_add_executor_job(
                        locate, device_id, key, protocol or DEFAULT_PROTOCOL
                    )
                    or ""
                )
                if not host:
                    errors[CONF_HOST] = "not_found"
            if host and not errors:
                try:
                    protocol, _ = await self.hass.async_add_executor_job(
                        test_connection, device_id, host, key, protocol
                    )
                except TuyaError as err:
                    if not user_input.get(CONF_SAVE_ANYWAY):
                        errors["base"] = "cannot_connect"
                        placeholders["error"] = str(err)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_HOST: host,
                        CONF_LOCAL_KEY: key,
                        CONF_PROTOCOL_VERSION: protocol or DEFAULT_PROTOCOL,
                    },
                )
        schema = vol.Schema(
            {
                vol.Optional(CONF_HOST): str,
                vol.Required(CONF_LOCAL_KEY): PASSWORD,
                vol.Required(CONF_PROTOCOL_VERSION): PROTOCOL_SELECTOR,
                vol.Optional(CONF_SAVE_ANYWAY, default=False): BooleanSelector(),
            }
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                schema, user_input or current
            ),
            errors=errors,
            description_placeholders={
                "name": entry.title,
                "device_id": entry.data[CONF_DEVICE_ID],
                **placeholders,
            },
        )

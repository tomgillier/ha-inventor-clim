"""Entités, commandes et suivi d'IP."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant.components.climate import HVACMode
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.inventor_clim.const import DOMAIN

from .conftest import DEVICE_ID, KEY

CO = "custom_components.inventor_clim.coordinator"


async def _setup(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=DEVICE_ID,
        title="Clim couloir",
        data={
            "device_id": DEVICE_ID,
            "host": "192.168.1.22",
            "local_key": KEY,
            "protocol_version": 3.5,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_etat_et_commandes(hass, fake_client):
    await _setup(hass)
    state = hass.states.get("climate.clim_couloir")
    assert state.state == HVACMode.OFF
    assert state.attributes["current_temperature"] == 23
    assert state.attributes["temperature"] == 24
    assert state.attributes["fan_mode"] == "auto"
    assert state.attributes["swing_mode"] == "off"
    assert state.attributes["swing_horizontal_mode"] == "on"
    assert hass.states.get("light.clim_couloir_ecran") or hass.states.get(
        "light.clim_couloir_display"
    )

    await hass.services.async_call(
        "climate",
        "set_temperature",
        {"entity_id": "climate.clim_couloir", "temperature": 21, "hvac_mode": "heat"},
        blocking=True,
    )
    client = fake_client.instances[-1]
    assert client.sent[-1] == {"1": True, "4": "hot", "2": 21}
    assert hass.states.get("climate.clim_couloir").state == HVACMode.HEAT

    await hass.services.async_call(
        "climate",
        "set_swing_mode",
        {"entity_id": "climate.clim_couloir", "swing_mode": "on"},
        blocking=True,
    )
    assert client.sent[-1] == {"117": "ud_0c"}


async def test_ip_retrouvee_automatiquement(hass, fake_client):
    """La clim passe de 1.22 à 1.16 : après 3 échecs, elle est retrouvée."""
    entry = await _setup(hass)
    from custom_components.inventor_clim.device import TuyaError

    def status(self):
        if self.host != "192.168.1.16":
            raise TuyaError("901: Network Error")
        return dict(self.dps)

    with (
        patch.object(fake_client, "status", status),
        patch(f"{CO}.locate", return_value="192.168.1.16") as locate,
    ):
        for _ in range(3):
            await entry.runtime_data.async_refresh()
        assert locate.call_count == 1
    assert entry.data["host"] == "192.168.1.16"
    assert hass.states.get("climate.clim_couloir").state == HVACMode.OFF


async def test_alerte_si_clim_introuvable(hass, fake_client):
    entry = await _setup(hass)
    fake_client.fail = True
    with patch(f"{CO}.locate", return_value=None):
        for _ in range(3):
            await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    assert hass.states.get("climate.clim_couloir").state == "unavailable"
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"unreachable_{DEVICE_ID}")


async def test_temporisation_recherche_et_fin_de_l_alerte(hass, fake_client):
    entry = await _setup(hass)
    fake_client.fail = True
    with patch(f"{CO}.locate", return_value=None) as locate:
        for _ in range(6):
            await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert locate.call_count == 1
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, f"unreachable_{DEVICE_ID}")

    fake_client.fail = False
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, f"unreachable_{DEVICE_ID}") is None
    assert hass.states.get("climate.clim_couloir").state == HVACMode.OFF

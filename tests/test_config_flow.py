"""Assistant de configuration."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.inventor_clim.const import DOMAIN
from custom_components.inventor_clim.device import TuyaError

from .conftest import DEVICE_ID, DPS, KEY

CF = "custom_components.inventor_clim.config_flow"


async def test_manual_garde_la_saisie_apres_erreur(hass, fake_client):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "manual"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"device_id": DEVICE_ID, "host": "192.168.1.22", "protocol_version": "auto"},
    )
    assert result["step_id"] == "credentials"

    with patch(f"{CF}.test_connection", side_effect=TuyaError("914: bad key")):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": "Clim couloir", "local_key": "mauvaise"}
        )
    assert result["errors"] == {"base": "cannot_connect"}
    # La saisie est conservée dans le formulaire réaffiché.
    suggested = {
        str(k): k.description.get("suggested_value")
        for k in result["data_schema"].schema
        if k.description
    }
    assert suggested["name"] == "Clim couloir"

    with patch(f"{CF}.test_connection", return_value=(3.5, DPS)):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": "Clim couloir", "local_key": KEY}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["host"] == "192.168.1.22"
    assert result["data"]["protocol_version"] == 3.5


async def test_scan_propose_les_clims(hass, fake_client):
    found = [
        {
            "device_id": DEVICE_ID,
            "host": "192.168.1.16",
            "protocol": 3.5,
            "product_key": "keycnvksyhjcrg8t",
            "supported": True,
        },
    ]
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch(f"{CF}.scan_network", return_value=found):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "scan"}
        )
    assert result["step_id"] == "scan"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"device": DEVICE_ID}
    )
    assert result["step_id"] == "credentials"
    with patch(f"{CF}.test_connection", return_value=(3.5, DPS)):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": "Clim", "local_key": KEY}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["host"] == "192.168.1.16"


async def test_reprise_tuya_local_avec_ip_changee(hass, fake_client):
    """Cas réel : Tuya Local pointe sur 1.10, la clim est passée en 1.16."""
    old = MockConfigEntry(
        domain="tuya_local",
        title="Clim Salle à manger",
        data={
            "device_id": DEVICE_ID,
            "host": "192.168.1.10",
            "local_key": KEY,
            "protocol_version": 3.5,
            "type": "inventor_comfort_airconditioner",
        },
    )
    old.add_to_hass(hass)
    ent_reg = er.async_get(hass)
    for domain, key in (
        ("climate", "climate"),
        ("switch", "switch_quiet"),
        ("select", "select_temperature_unit"),
    ):
        ent_reg.async_get_or_create(
            domain,
            "tuya_local",
            f"{DEVICE_ID}-{key}",
            config_entry=old,
            suggested_object_id=f"clim_salle_a_manger_{key}",
        )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert "import_tuya_local" in result["menu_options"]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "import_tuya_local"}
    )
    with (
        patch(f"{CF}.test_connection", side_effect=TuyaError("901")),
        patch(f"{CF}.locate", return_value="192.168.1.16"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"entry": old.entry_id}
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["host"] == "192.168.1.16"
    assert "migrate_from" not in result["result"].data  # migration faite

    assert old.disabled_by is config_entries.ConfigEntryDisabler.USER
    clim = ent_reg.async_get("climate.clim_salle_a_manger_climate")
    assert clim.platform == DOMAIN
    assert clim.config_entry_id == result["result"].entry_id
    assert clim.disabled_by is None
    assert hass.states.get("climate.clim_salle_a_manger_climate") is not None
    # Entité non gérée ici : laissée à Tuya Local.
    unit = ent_reg.async_get("select.clim_salle_a_manger_select_temperature_unit")
    assert unit.platform == "tuya_local"


async def test_reconfigurer_ip_vide_cherche_la_clim(hass, fake_client):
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
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    with (
        patch(f"{CF}.locate", return_value="192.168.1.16"),
        patch(f"{CF}.test_connection", return_value=(3.5, DPS)),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"local_key": KEY, "protocol_version": "3.5", "save_anyway": False},
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["host"] == "192.168.1.16"


async def test_reconfigurer_enregistrer_quand_meme(hass, fake_client):
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=DEVICE_ID,
        title="Clim",
        data={
            "device_id": DEVICE_ID,
            "host": "192.168.1.22",
            "local_key": KEY,
            "protocol_version": 3.5,
        },
    )
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    with patch(f"{CF}.test_connection", side_effect=TuyaError("901")):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                "host": "192.168.1.50",
                "local_key": KEY,
                "protocol_version": "3.5",
                "save_anyway": False,
            },
        )
        assert result["errors"] == {"base": "cannot_connect"}
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                "host": "192.168.1.50",
                "local_key": KEY,
                "protocol_version": "3.5",
                "save_anyway": True,
            },
        )
        await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["host"] == "192.168.1.50"

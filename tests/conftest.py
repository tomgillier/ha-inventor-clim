"""Fixtures communes."""

from __future__ import annotations

from typing import ClassVar
from unittest.mock import patch

import pytest

DEVICE_ID = "bf0000000000000000abcd"
KEY = "0123456789abcdef"

# État réel relevé sur une Inventor Comfort MFV (clim couloir).
DPS = {
    "1": False,
    "2": 24,
    "3": 46,
    "4": "cold",
    "5": "auto",
    "12": False,
    "13": True,
    "18": 0,
    "19": "c",
    "102": 0,
    "106": False,
    "107": False,
    "108": False,
    "109": False,
    "110": False,
    "113": "cancel",
    "114": False,
    "116": 0,
    "117": "ud_02",
    "118": "lr_07",
    "119": False,
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


class FakeClient:
    """Remplace ClimClient : garde les DP en mémoire."""

    instances: ClassVar[list[FakeClient]] = []
    fail = False

    def __init__(self, device_id, host, local_key, protocol):
        self.device_id, self.host = device_id, host
        self.local_key, self.protocol = local_key, float(protocol)
        self.dps = dict(DPS)
        self.sent: list[dict] = []
        FakeClient.instances.append(self)

    def status(self):
        from custom_components.inventor_clim.device import TuyaError

        if FakeClient.fail:
            raise TuyaError("901: Network Error")
        return dict(self.dps)

    def set_dps(self, values):
        self.sent.append(values)
        self.dps.update(values)

    def set_host(self, host):
        self.host = host

    def close(self):
        pass


@pytest.fixture
def fake_client():
    FakeClient.instances = []
    FakeClient.fail = False
    with patch("custom_components.inventor_clim.coordinator.ClimClient", FakeClient):
        yield FakeClient

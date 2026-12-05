"""Dialogue local avec une clim Tuya (bibliothèque tinytuya).

Toutes les fonctions de ce module sont bloquantes : Home Assistant les appelle
dans son pool de threads (`hass.async_add_executor_job`).
"""

from __future__ import annotations

import contextlib
import ipaddress
import logging
import threading
from typing import Any

import tinytuya

from .const import PRODUCT_KEYS, PROTOCOL_VERSIONS

_LOGGER = logging.getLogger(__name__)


class TuyaError(Exception):
    """La clim n'a pas répondu ou a refusé la commande."""


class ClimClient:
    """Connexion à une clim : un seul échange à la fois (un verrou).

    Les clims Tuya en protocole 3.4/3.5 n'acceptent qu'une connexion locale à
    la fois : on garde donc une seule socket, refermée à la moindre erreur.
    """

    def __init__(
        self, device_id: str, host: str, local_key: str, protocol: float
    ) -> None:
        self.device_id = device_id
        self.host = host
        self.local_key = local_key
        self.protocol = float(protocol)
        self._lock = threading.Lock()
        self._dev: tinytuya.Device | None = None

    def _device(self) -> tinytuya.Device:
        if self._dev is None:
            dev = tinytuya.Device(
                self.device_id,
                address=self.host,
                local_key=self.local_key,
                version=self.protocol,
                connection_timeout=5,
                connection_retry_limit=1,
                connection_retry_delay=1,
                persist=True,
            )
            self._dev = dev
        return self._dev

    def _reset(self) -> None:
        if self._dev is not None:
            with contextlib.suppress(Exception):  # fermeture au mieux
                self._dev.close()
            self._dev = None

    def close(self) -> None:
        """Ferme la connexion (déchargement de l'intégration)."""
        with self._lock:
            self._reset()

    def set_host(self, host: str) -> None:
        """Change l'IP (la prochaine requête ouvre une nouvelle connexion)."""
        with self._lock:
            self._reset()
            self.host = host

    @staticmethod
    def _check(result: Any) -> dict[str, Any]:
        if not isinstance(result, dict):
            raise TuyaError("réponse vide")
        if "Error" in result:
            raise TuyaError(f"{result.get('Err')}: {result.get('Error')}")
        return result

    def status(self) -> dict[str, Any]:
        """Renvoie tous les DP de la clim."""
        with self._lock:
            try:
                result = self._check(self._device().status())
            except TuyaError:
                self._reset()
                raise
            except Exception as err:  # tinytuya lève parfois des erreurs socket
                self._reset()
                raise TuyaError(str(err)) from err
            dps = result.get("dps")
            if not isinstance(dps, dict):
                self._reset()
                raise TuyaError("réponse sans DP")
            return dps

    def set_dps(self, values: dict[str, Any]) -> None:
        """Envoie une ou plusieurs valeurs de DP."""
        with self._lock:
            try:
                dev = self._device()
                if len(values) == 1:
                    ((dp, value),) = values.items()
                    result = dev.set_value(dp, value)
                else:
                    result = dev.set_multiple_values(values)
                # Une réponse None est normale si la clim répond plus tard.
                if result is not None:
                    self._check(result)
            except TuyaError:
                self._reset()
                raise
            except Exception as err:
                self._reset()
                raise TuyaError(str(err)) from err


def test_connection(
    device_id: str, host: str, local_key: str, protocol: float | None
) -> tuple[float, dict[str, Any]]:
    """Teste la connexion ; protocole None = essayer les versions connues.

    Renvoie (protocole qui marche, DP lus) ou lève TuyaError.
    """
    versions = [protocol] if protocol else PROTOCOL_VERSIONS
    last: Exception | None = None
    for version in versions:
        client = ClimClient(device_id, host, local_key, version)
        try:
            return version, client.status()
        except TuyaError as err:
            last = err
        finally:
            client.close()
    raise TuyaError(str(last))


def _is_lan_ip(ip: str | None) -> bool:
    try:
        addr = ipaddress.ip_address(ip or "")
    except ValueError:
        return False
    return addr.version == 4 and addr.is_private and not addr.is_loopback


def scan_network() -> list[dict[str, Any]]:
    """Cherche les clims Tuya du réseau local (diffusion UDP).

    Renvoie une liste de {device_id, host, protocol, product_key, supported}.
    """
    try:
        found = tinytuya.deviceScan(verbose=False, maxretry=8, poll=False)
    except OSError as err:
        _LOGGER.debug("Scan impossible : %s", err)
        return []
    devices = []
    for ip, info in found.items():
        device_id = info.get("gwId") or info.get("id")
        if not device_id or not _is_lan_ip(ip):
            continue
        product_key = info.get("productKey")
        devices.append(
            {
                "device_id": device_id,
                "host": ip,
                "protocol": float(info.get("version") or 3.5),
                "product_key": product_key,
                "supported": product_key in PRODUCT_KEYS,
            }
        )
    return devices


def locate(device_id: str, local_key: str, protocol: float) -> str | None:
    """Retrouve l'IP actuelle d'une clim par son identifiant.

    L'IP trouvée n'est acceptée que si la clim y répond avec SA clé locale :
    une mauvaise IP (passerelle Docker, autre appareil…) échoue forcément à
    l'échange chiffré. Cela évite l'erreur qui a fait désactiver la
    relocalisation automatique de Tuya Local (make-all/tuya-local#5713).
    """
    try:
        found = tinytuya.find_device(dev_id=device_id)
    except OSError as err:
        _LOGGER.debug("Recherche de %s impossible : %s", device_id, err)
        return None
    ip = (found or {}).get("ip")
    if not _is_lan_ip(ip):
        return None
    try:
        test_connection(device_id, ip, local_key, protocol)
    except TuyaError as err:
        _LOGGER.warning(
            "Clim %s annoncée en %s mais injoignable avec sa clé : %s",
            device_id,
            ip,
            err,
        )
        return None
    return ip

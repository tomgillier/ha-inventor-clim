"""Constantes de l'intégration Clim Inventor (locale).

Les numéros de DP (« data points » Tuya) et leurs valeurs viennent de la
description `inventor_comfort_airconditioner.yaml` de Tuya Local (licence MIT,
https://github.com/make-all/tuya-local), vérifiés sur une Inventor Comfort MFV.
"""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "inventor_clim"

CONF_DEVICE_ID = "device_id"
CONF_LOCAL_KEY = "local_key"
CONF_PROTOCOL_VERSION = "protocol_version"
# Entrée Tuya Local dont on reprend les entités (historique, noms, pièces).
CONF_MIGRATE_FROM = "migrate_from"

DEFAULT_PROTOCOL = 3.5
PROTOCOL_VERSIONS = [3.5, 3.4, 3.3, 3.1]
# Port TCP des appareils Tuya en local.
TUYA_PORT = 6668

# Identifiants produit Tuya (productKey) des clims prises en charge.
PRODUCT_KEYS = {"keycnvksyhjcrg8t", "9xvzf8c0bg33eenj"}

SCAN_INTERVAL = timedelta(seconds=15)
# Échecs d'interrogation consécutifs avant de chercher la clim sur le réseau.
FAILURES_BEFORE_RELOCATE = 3
# Délai minimal entre deux recherches de l'IP d'une même clim.
RELOCATE_COOLDOWN = timedelta(minutes=5)

# --- DP ---------------------------------------------------------------------
DP_POWER = "1"
DP_TARGET_TEMP = "2"
DP_CURRENT_TEMP = "3"  # température mesurée x2 (voir CURRENT_TEMP_SCALE)
DP_MODE = "4"
DP_FAN = "5"
DP_EMERGENCY_HEAT = "12"
DP_DISPLAY = "13"
DP_HUMIDITY = "18"
DP_TEMP_UNIT = "19"
DP_PM25 = "102"
DP_HEALTH = "106"
DP_TURBO = "107"
DP_QUIET = "108"
DP_SLEEP = "109"
DP_ANTI_FROST = "110"
DP_MOTION = "113"
DP_SELF_CLEAN = "114"
DP_FAULT = "116"
DP_VSWING = "117"
DP_HSWING = "118"
DP_ANTI_MOULD = "119"

TEMP_MIN = 16
TEMP_MAX = 30
# DP 3 : température mesurée multipliée par 2 (46 → 23 °C).
CURRENT_TEMP_SCALE = 2

# Mode HA → valeur DP 4.
MODE_TO_DP = {
    "heat_cool": "auto",
    "cool": "cold",
    "dry": "wet",
    "heat": "hot",
    "fan_only": "wind",
}
DP_TO_MODE = {v: k for k, v in MODE_TO_DP.items()}

FAN_TO_DP = {"auto": "auto", "low": "low", "medium": "mid", "high": "high"}
DP_TO_FAN = {v: k for k, v in FAN_TO_DP.items()}

# Oscillation : valeurs DP 117 (vertical) et 118 (horizontal).
VSWING_ON, VSWING_OFF = "ud_0c", "ud_00"
HSWING_ON, HSWING_OFF = "lr_07", "lr_00"

# Positions des volets (clé de traduction → valeur DP).
VSWING_OPTIONS = {
    "top": "ud_02",
    "upper": "ud_04",
    "middle": "ud_06",
    "lower": "ud_08",
    "bottom": "ud_0a",
    "swing": "ud_0c",
    "stop": "ud_00",
    "health_cool": "ud_01",
    "health_heat": "ud_03",
}
HSWING_OPTIONS = {
    "leftmost": "lr_03",
    "left": "lr_04",
    "middle": "lr_00",
    "right": "lr_05",
    "rightmost": "lr_06",
    "swing": "lr_07",
}
MOTION_OPTIONS = {"cancel": "cancel", "avoid": "avoid", "follow": "follow"}

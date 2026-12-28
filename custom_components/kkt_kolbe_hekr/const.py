"""Constants for the KKT Kolbe Hekr integration."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "kkt_kolbe_hekr"

CONF_DEVICE_ID: Final = "device_id"
CONF_CTRL_KEY: Final = "ctrl_key"
CONF_ACCESS_DATA: Final = "access_data"

SCAN_INTERVAL: Final = timedelta(seconds=3)
SPEED_COUNT: Final = 4

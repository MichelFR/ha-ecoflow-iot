"""Home Assistant version gate.

Kept free of any import newer Home Assistant versions introduced, so the package
and its config flow still load on an older core and can explain why they refuse
to run, instead of failing with "Invalid handler specified".
Keep in sync with ``homeassistant`` in hacs.json.
"""

from __future__ import annotations

from homeassistant.const import MAJOR_VERSION, MINOR_VERSION, __version__ as HA_VERSION

MIN_HA_VERSION: tuple[int, int] = (2026, 11)
MIN_HA_VERSION_STR = f"{MIN_HA_VERSION[0]}.{MIN_HA_VERSION[1]}"

HA_SUPPORTED: bool = (MAJOR_VERSION, MINOR_VERSION) >= MIN_HA_VERSION

UNSUPPORTED_MESSAGE = (
    f"EcoFlow IoT requires Home Assistant {MIN_HA_VERSION_STR} or newer; "
    f"this is Home Assistant {HA_VERSION}. Update Home Assistant, or install "
    "an older EcoFlow IoT release."
)

__all__ = [
    "HA_SUPPORTED",
    "HA_VERSION",
    "MIN_HA_VERSION",
    "MIN_HA_VERSION_STR",
    "UNSUPPORTED_MESSAGE",
]

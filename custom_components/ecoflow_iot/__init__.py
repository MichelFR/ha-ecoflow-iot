"""The EcoFlow IoT integration.

The real setup lives in ``integration.py``. It is imported only on a supported
Home Assistant version (see ``compat.py``), because Home Assistant imports this
package before the config flow. On an older core the integration logs and shows
a clear "requires Home Assistant X" message instead of failing to import.
"""

from __future__ import annotations

import logging

from .compat import HA_SUPPORTED, UNSUPPORTED_MESSAGE

if HA_SUPPORTED:
    from .integration import (  # noqa: F401
        EcoFlowConfigEntry,
        async_setup_entry,
        async_unload_entry,
    )
else:
    from homeassistant.exceptions import ConfigEntryError

    _LOGGER = logging.getLogger(__name__)
    _LOGGER.error(UNSUPPORTED_MESSAGE)

    async def async_setup_entry(hass, entry) -> bool:
        """Refuse to set up on an unsupported Home Assistant version."""
        raise ConfigEntryError(UNSUPPORTED_MESSAGE)

    async def async_unload_entry(hass, entry) -> bool:
        """Nothing was set up, so there is nothing to unload."""
        return True

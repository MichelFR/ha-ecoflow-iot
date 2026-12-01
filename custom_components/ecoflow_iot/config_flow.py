"""Config flow entry point for the EcoFlow IoT integration.

The real flow lives in ``flow.py`` and uses APIs from newer Home Assistant
versions. On an older core a minimal flow is registered instead, which aborts
with a "requires Home Assistant X" message rather than "Invalid handler
specified".
"""

from __future__ import annotations

from .compat import HA_SUPPORTED, HA_VERSION, MIN_HA_VERSION_STR

if HA_SUPPORTED:
    from .flow import EcoFlowConfigFlow, EcoFlowOptionsFlow  # noqa: F401
else:
    from homeassistant.config_entries import ConfigFlow

    from .const import DOMAIN

    class EcoFlowConfigFlow(ConfigFlow, domain=DOMAIN):
        """Placeholder flow that explains the version requirement."""

        VERSION = 1

        async def async_step_user(self, user_input=None):
            """Abort with the minimum Home Assistant version."""
            return self.async_abort(
                reason="unsupported_ha_version",
                description_placeholders={
                    "min_version": MIN_HA_VERSION_STR,
                    "ha_version": HA_VERSION,
                },
            )

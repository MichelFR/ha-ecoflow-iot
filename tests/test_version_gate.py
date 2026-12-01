"""On an old Home Assistant the package and config flow still import and explain why.

Home Assistant imports the package ``__init__`` before ``config_flow``; if either
fails to import, the user only sees "Invalid handler specified" (issue #35).
Each case runs in a fresh interpreter with a stubbed ``homeassistant``.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "custom_components"
TESTS = Path(__file__).resolve().parent

_CASE = r"""
import asyncio, sys, types

MAJOR, MINOR = {major}, {minor}

sys.path.insert(0, {tests!r})
import ha_stubs  # generic homeassistant stubs
del sys.modules["ecoflow_iot"]  # load the real package, not the test stub
vol = types.ModuleType("probatio")  # HA 2026.11+ schema library
vol.__getattr__ = ha_stubs._module_getattr
sys.modules["probatio"] = vol

const = types.ModuleType("homeassistant.const")
const.MAJOR_VERSION, const.MINOR_VERSION = MAJOR, MINOR
const.__version__ = f"{{MAJOR}}.{{MINOR}}.0"
const.__getattr__ = ha_stubs._module_getattr
sys.modules["homeassistant.const"] = const

HANDLERS = {{}}
class ConfigFlow:
    def __init_subclass__(cls, domain=None, **k):
        if domain: HANDLERS[domain] = cls
    def async_abort(self, *, reason, description_placeholders=None):
        return {{"type": "abort", "reason": reason, "ph": description_placeholders}}
ce = types.ModuleType("homeassistant.config_entries")
ce.ConfigFlow = ConfigFlow
ce.__getattr__ = ha_stubs._module_getattr
sys.modules["homeassistant.config_entries"] = ce

class ConfigEntryError(Exception): pass
exc = types.ModuleType("homeassistant.exceptions")
exc.ConfigEntryError = ConfigEntryError
exc.__getattr__ = ha_stubs._module_getattr
sys.modules["homeassistant.exceptions"] = exc

sys.path.insert(0, {root!r})
import ecoflow_iot
from ecoflow_iot import config_flow

flow = HANDLERS["ecoflow_iot"]
{checks}
print("OK")
"""

_OLD_CHECKS = r"""
assert "ecoflow_iot.integration" not in sys.modules
assert "ecoflow_iot.flow" not in sys.modules
res = asyncio.run(flow().async_step_user())
assert res["reason"] == "unsupported_ha_version", res
assert res["ph"] == {"min_version": "2026.11", "ha_version": "2026.10.0"}, res
try:
    asyncio.run(ecoflow_iot.async_setup_entry(None, None))
except ConfigEntryError as err:
    assert "2026.11" in str(err)
else:
    raise AssertionError("setup should fail on old HA")
"""

_NEW_CHECKS = r"""
assert "ecoflow_iot.integration" in sys.modules
assert flow is sys.modules["ecoflow_iot.flow"].EcoFlowConfigFlow
assert ecoflow_iot.async_setup_entry is sys.modules["ecoflow_iot.integration"].async_setup_entry
"""


def _run(major: int, minor: int, checks: str) -> None:
    code = _CASE.format(
        major=major, minor=minor, root=str(ROOT), tests=str(TESTS), checks=checks
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True
    )
    assert out.returncode == 0 and "OK" in out.stdout, out.stderr or out.stdout


def test_old_ha_explains_requirement() -> None:
    _run(2026, 10, _OLD_CHECKS)


def test_supported_ha_loads_real_flow() -> None:
    _run(2026, 11, _NEW_CHECKS)


if __name__ == "__main__":
    test_old_ha_explains_requirement()
    test_supported_ha_loads_real_flow()
    print("test_version_gate: OK")

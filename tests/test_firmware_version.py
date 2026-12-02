"""Firmware version decoding for the device registry (Stream ``sysVer``/``iotVersion``).

Values are from a real Stream diagnostics dump before and after an OTA update.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ha_stubs  # noqa: E402,F401  (stubs homeassistant before the imports below)

from ecoflow_iot.devices.base import EcoFlowDevice  # noqa: E402
from ecoflow_iot.devices.helpers import packed_version  # noqa: E402
from ecoflow_iot.devices.solar_systems.stream import (  # noqa: E402
    StreamDevice,
    StreamMicroinverterDevice,
)


def test_packed_version_decodes_major_in_high_byte():
    assert packed_version(33620049) == "2.1.0.81"
    assert packed_version(16777750) == "1.0.2.22"
    assert packed_version("16777747") == "1.0.2.19"


def test_packed_version_unreported_values():
    assert packed_version(None) is None
    assert packed_version(0) is None
    assert packed_version(4294967295) is None  # sysLoaderVer "not set"
    assert packed_version(True) is None
    assert packed_version("V0.0.0") is None


def test_stream_firmware_combines_main_and_iot():
    quota = {"sysVer": 33620049, "iotVersion": 16777750}
    for cls in (StreamDevice, StreamMicroinverterDevice):
        assert cls("BK11-1").firmware_version(quota) == "2.1.0.81 (IoT 1.0.2.22)"


def test_stream_firmware_partial_or_missing():
    dev = StreamDevice("BK11-1")
    assert dev.firmware_version({"sysVer": 33620049}) == "2.1.0.81"
    assert dev.firmware_version({"iotVersion": 16777750}) == "IoT 1.0.2.22"
    assert dev.firmware_version({}) is None


def test_base_device_has_no_firmware():
    assert EcoFlowDevice("X").firmware_version({"sysVer": 33620049}) is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")

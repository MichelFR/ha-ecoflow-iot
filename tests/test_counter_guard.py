"""Invalid readings on TOTAL_INCREASING sensors surface as None.

A negative, bool or non-numeric value on a lifetime energy counter is a
firmware glitch. Recording it would make Home Assistant see a meter reset and
double-count energy in the statistics, so the sensor reports unknown instead.
Measurement sensors keep negative values (e.g. battery power).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ha_stubs  # noqa: E402,F401
from ecoflow_iot import sensor  # noqa: E402
from ecoflow_iot.devices.base import Platform  # noqa: E402
from ecoflow_iot.devices.solar_systems.stream import StreamDevice  # noqa: E402
from ecoflow_iot.entity import counter_or_none  # noqa: E402

fails = 0


def check(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'OK ' if ok else 'XX '} {label}: got {got!r} want {want!r}")


class Probe(sensor.EcoFlowSensor):
    """Real EcoFlowSensor value path over a fixed quota (no coordinator)."""

    def __init__(self, desc, quota):
        self.entity_description = desc
        self.quota = quota

    @property
    def _quota(self):
        return self.quota


check("None -> None", counter_or_none(None), None)
check("negative -> None", counter_or_none(-1), None)
check("negative float -> None", counter_or_none(-0.5), None)
check("bool -> None", counter_or_none(True), None)
check("junk str -> None", counter_or_none("N/A"), None)
check("nan -> None", counter_or_none(float("nan")), None)
check("zero kept", counter_or_none(0), 0)
check("float kept", counter_or_none(12.5), 12.5)
check("numeric str kept", counter_or_none("12.5"), "12.5")

dev = StreamDevice("BK11ZE1B2H5K2510")
meter = {"online": 1, "model": "SMR", "totalPwr": -300.0}
glitch_q = {"localMeter": {**meter, "totalImportKwh": -1, "totalExportKwh": True}}
dyn = {d.key: d for d in dev.dynamic_entity_descriptions(Platform.SENSOR, glitch_q)}

check("import energy negative -> None",
      Probe(dyn["local_meter_import_energy"], glitch_q).native_value, None)
check("export energy bool -> None",
      Probe(dyn["local_meter_export_energy"], glitch_q).native_value, None)
check("measurement power keeps negative",
      Probe(dyn["local_meter_power"], glitch_q).native_value, -300.0)

ok_q = {"localMeter": {**meter, "totalImportKwh": 1234.5, "totalExportKwh": 0}}
check("import energy real value",
      Probe(dyn["local_meter_import_energy"], ok_q).native_value, 1234.5)
check("export energy zero kept",
      Probe(dyn["local_meter_export_energy"], ok_q).native_value, 0)

print("\nRESULT:", "PASS" if not fails else f"{fails} FAIL")
sys.exit(1 if fails else 0)

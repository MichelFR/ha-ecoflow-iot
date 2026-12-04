"""Integral energy sensors follow a device-side counter when one is reported.

The Stream's ``powGetBpCms`` can't tell charge from discharge in passthrough
mode (it reports the flow through the battery as a positive number), so the
power-integrated split counts everything as charging. When the device reports
its own lifetime counters (``accuChgEnergy``/``accuDsgEnergy``) the sensor adds
their increases instead, and falls back to integrating power without them.
"""

from __future__ import annotations

import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ha_stubs  # noqa: E402,F401
from ecoflow_iot import sensor  # noqa: E402


class Probe(sensor.EcoFlowIntegralSensor):
    def __init__(self):
        self._energy_wh = 0.0
        self._last_power = None
        self._last_ts = None
        self._written_wh = None
        self._written_ts = None
        self.power = 1000.0
        self.counter = None
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.coordinator = types.SimpleNamespace(update_interval=timedelta(seconds=60))

    def _current_power(self):
        return self.power

    def _current_counter(self):
        return self.counter

    def async_write_ha_state(self):
        pass

    def step(self, seconds, counter=None):
        self.now += timedelta(seconds=seconds)
        self.counter = counter
        self._accumulate(write=True)


probe: Probe
sensor.dt_util = types.SimpleNamespace(utcnow=lambda: probe.now)

fails = 0


def check(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'OK ' if ok else 'XX '} {label}: got {got!r} want {want!r}")


probe = Probe()
probe._accumulate(write=True)
probe.step(180)
probe.step(180)
check("no counter: integrates power (1 kW, 6 min)", round(probe._energy_wh, 3), 100.0)

probe.step(60, counter=51_000.0)
check("first counter sample only seeds", round(probe._energy_wh, 3), 100.0)
probe.step(60, counter=51_040.0)
check("counter increase is added", round(probe._energy_wh, 3), 140.0)
probe.power = 5000.0
probe.step(3 * 3600, counter=51_100.0)
check("counter ignores power and the gap limit", round(probe._energy_wh, 3), 200.0)
probe.step(60, counter=51_100.0)
check("unchanged counter adds nothing", round(probe._energy_wh, 3), 200.0)
probe.step(60, counter=10.0)
check("counter reset re-seeds without adding", round(probe._energy_wh, 3), 200.0)
probe.step(60, counter=30.0)
check("counts again after a reset", round(probe._energy_wh, 3), 220.0)

probe.power = 1000.0
probe.step(60, counter=None)
check("counter gone: power restarts without bridging", round(probe._energy_wh, 3), 220.0)
probe.step(180)
probe.step(180)
check("then integrates power again", round(probe._energy_wh, 3), 320.0)
probe.step(60, counter=500.0)
check("counter back: re-seeds, no double count", round(probe._energy_wh, 3), 320.0)

print(f"\nRESULT: {'PASS' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)

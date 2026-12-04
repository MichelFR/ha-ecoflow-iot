"""Integral energy sensors do not bridge long gaps between samples (issue #36).

Averaging two readings across a long dropout invents energy that was never
measured, e.g. a phantom solar spike at night. The gap limit scales with the
configured poll interval (3 polls, at least 5 minutes).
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
    def __init__(self, poll_seconds):
        self._energy_wh = 0.0
        self._last_power = None
        self._last_ts = None
        self._written_wh = None
        self._written_ts = None
        self.power = 1000.0
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.coordinator = types.SimpleNamespace(
            update_interval=timedelta(seconds=poll_seconds)
            if poll_seconds
            else None
        )

    def _current_power(self):
        return self.power

    def _current_counter(self):
        return None

    def async_write_ha_state(self):
        pass

    def step(self, seconds):
        self.now += timedelta(seconds=seconds)
        self._accumulate(write=True)


probe: Probe
sensor.dt_util = types.SimpleNamespace(utcnow=lambda: probe.now)

fails = 0


def check(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'OK ' if ok else 'XX '} {label}: got {got!r} want {want!r}")


# Default 60 s poll -> limit is the 5 min floor.
probe = Probe(60)
check("60 s poll: max gap is 5 min floor", probe._max_gap(), timedelta(minutes=5))
probe._accumulate(write=True)
probe.step(300)
check("1 kW over exactly 5 min integrated", round(probe._energy_wh, 3), 83.333)
probe.step(301)
check("1 kW over 5 min 1 s gap skipped", round(probe._energy_wh, 3), 83.333)
probe.step(36)
check("integration resumes after the gap", round(probe._energy_wh, 3), 93.333)

# Long poll interval -> limit scales to 3 polls so HTTP-only setups still count.
probe = Probe(600)
check("600 s poll: max gap is 30 min", probe._max_gap(), timedelta(minutes=30))
probe._accumulate(write=True)
probe.step(600)
check("1 kW over one 10 min poll integrated", round(probe._energy_wh, 3), 166.667)
probe.step(3 * 3600)
check("1 kW over 3 h dropout skipped", round(probe._energy_wh, 3), 166.667)

# No interval on the coordinator -> falls back to the default poll.
probe = Probe(None)
check("no interval: default floor", probe._max_gap(), timedelta(minutes=5))

print(f"\nRESULT: {'PASS' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)

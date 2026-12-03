"""Opt-in raw power trace logs a device's trace_keys exactly as received (#36)."""

from __future__ import annotations

import logging
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ha_stubs  # noqa: E402,F401
from ecoflow_iot import coordinator  # noqa: E402
from ecoflow_iot.devices.solar_systems.stream import StreamDevice  # noqa: E402

fails = 0


def check(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'OK ' if ok else 'XX '} {label}: got {got!r} want {want!r}")


class Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines: list[str] = []

    def emit(self, record):
        self.lines.append(record.getMessage())


SN = "BK11ZE1B2H5K2510"
fake = types.SimpleNamespace(devices={SN: StreamDevice(SN)})
trace = coordinator.EcoFlowCoordinator._trace
cap = Capture()
log = coordinator._TRACE_LOGGER
log.addHandler(cap)
log.propagate = False

check("trace logger name", log.name, "ecoflow_iot.trace")

push = {"powGetPvSum": 3792.8, "powGetSysGrid": 0, "cmsBattSoc": 95}

log.setLevel(logging.INFO)
trace(fake, SN, "mqtt", push)
check("off by default: nothing logged", cap.lines, [])

log.setLevel(logging.DEBUG)
trace(fake, SN, "mqtt", push)
check(
    "logs only traced keys present in the push",
    cap.lines[-1],
    "BK11…510 mqtt powGetPvSum=3792.8 powGetSysGrid=0",
)

n = len(cap.lines)
trace(fake, SN, "mqtt", {"cmsBattSoc": 95})
check("push without traced keys: nothing logged", len(cap.lines), n)

trace(fake, "BK99UNKNOWN00000", "http", push)
check("unknown device: nothing logged", len(cap.lines), n)

trace(fake, SN, "http", {"powGetPvSum": 0.0})
check("source label kept", cap.lines[-1], "BK11…510 http powGetPvSum=0.0")

print(f"\nRESULT: {'PASS' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)

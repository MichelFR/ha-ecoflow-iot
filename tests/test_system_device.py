"""Multi-unit Stream systems get their own device (issues #42, #44).

A system entity is keyed by systemGroupId, not by a unit's serial, and reads
whichever member is online. It must keep its identity and value when the
units swap MASTER/SLAVE roles.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ha_stubs  # noqa: E402,F401
from ecoflow_iot import sensor  # noqa: E402
from ecoflow_iot.coordinator import EcoFlowCoordinator  # noqa: E402
from ecoflow_iot.devices.base import Platform  # noqa: E402
from ecoflow_iot.devices.solar_systems.stream import StreamDevice  # noqa: E402

fails = 0


def check(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'OK ' if ok else 'XX '} {label}: got {got!r} want {want!r}")


GROUP = 1711538177


def unit(role, soc, cap, bp=0.0, grid=0.0, group=GROUP):
    return {
        "systemGroupId": group,
        "distributedDeviceStatus": role,
        "bmsBattSoc": soc,
        "bmsDesignCap": cap,
        "powGetBpCms": bp,
        "gridConnectionPower": grid,
    }


def make_coordinator(quotas):
    coord = types.SimpleNamespace(
        devices={sn: StreamDevice(sn) for sn in quotas},
        data={sn: types.SimpleNamespace(quota=dict(q), online=True) for sn, q in quotas.items()},
        parent_device_ids={},
        pushed_sn=None,
        firmware_version=lambda sn: None,
    )
    coord.system_groups = lambda: EcoFlowCoordinator.system_groups(coord)
    coord.system_source_sn = lambda g: EcoFlowCoordinator.system_source_sn(coord, g)
    coord.link = lambda: EcoFlowCoordinator._link_systems(coord)
    coord.link()
    return coord


coord = make_coordinator({
    "BK61A": unit("MASTER", 46.0, 3840, bp=-700.0, grid=666.0),
    "BK11B": unit("SLAVE", 46.0, 1920, grid=33.0),
    "BK99C": unit("MASTER", 80.0, 1920, group=5),  # a single-unit system elsewhere
})
check("only the multi-unit system is a group", coord.system_groups(), {str(GROUP): ["BK61A", "BK11B"]})

descs = {d.key: d for d in StreamDevice("x").system_entity_descriptions(Platform.SENSOR)}


def system_sensor(key):
    s = sensor.EcoFlowSensor(coord, "BK61A", descs[key], system_group=str(GROUP))
    s.coordinator = coord
    return s


power = system_sensor("battery_power")
check("unique id follows the system, not the unit", power._attr_unique_id, f"system_{GROUP}_battery_power")
check("reads the first online member", power._source_sn, "BK61A")
check("system battery power", power.native_value, -700.0)
check("system battery level", system_sensor("battery_level").native_value, 46.0)

unit_sensor = sensor.EcoFlowSensor(coord, "BK61A", descs["battery_power"])
check("unit entity keeps its serial id", unit_sensor._attr_unique_id, "BK61A_battery_power")

# The roles swap and the old MASTER drops offline: same entity, still a value.
coord.data["BK61A"].quota.update(distributedDeviceStatus="SLAVE", powGetBpCms=0.0)
coord.data["BK61A"].online = False
coord.data["BK11B"].quota.update(distributedDeviceStatus="MASTER", powGetBpCms=-650.0)
coord.link()
check("after role swap reads the online member", power._source_sn, "BK11B")
check("after role swap value follows the new MASTER", power.native_value, -650.0)
check("still the same unique id", power._attr_unique_id, f"system_{GROUP}_battery_power")

# Pushes: a system entity updates for any member, never for other devices.
coord.pushed_sn = "BK61A"
check("push from a member is handled", power._ignores_push(), False)
coord.pushed_sn = "BK99C"
check("push from another system ignored", power._ignores_push(), True)
check("unit entity ignores other units' pushes", unit_sensor._ignores_push(), True)
coord.pushed_sn = None
check("poll tick is handled", power._ignores_push(), False)

# The system falls apart (one unit left): the device has no source any more.
del coord.data["BK11B"]
del coord.devices["BK11B"]
coord.link()
check("single unit left: no group", coord.system_groups(), {})
check("single unit left: source falls back to the bound unit", power._source_sn, "BK61A")
check("single unit left: system values cleared", power.native_value, None)

print(f"\nRESULT: {'PASS' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)

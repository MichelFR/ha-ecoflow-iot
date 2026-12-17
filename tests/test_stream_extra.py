"""Extra Stream sensors/binary sensors reverse-engineered from real quota.

Pins the mappings added from a live diagnostics dump: the calendar-SoH /
MOSFET-temp / cell-delta battery health sensors, total-AC-power and grid-status
sensors, the off-grid / water-ingress / Problem binary sensors, and the
inverter-temperature fallback (invNtcTemp3 -> invTempNtc) plus the storm-guard
availability guard.

Run directly: ``python3 tests/test_stream_extra.py``.
"""

import sys
import types
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class Auto(str):
    def __getattr__(self, name):
        return Auto(f"{self}.{name}")


@dataclass(frozen=True, kw_only=True)
class StubEntityDescription:
    key: str = ""
    name: Any = None
    device_class: Any = None
    native_unit_of_measurement: Any = None
    state_class: Any = None
    entity_category: Any = None
    entity_registry_enabled_default: bool = True
    options: Any = None
    native_min_value: Any = None
    native_max_value: Any = None
    native_step: Any = None
    mode: Any = None
    translation_key: Any = None
    icon: Any = None
    suggested_display_precision: Any = None


def _make_component(modname):
    m = types.ModuleType(modname)

    def __getattr__(name, _m=m):
        if name.endswith("EntityDescription"):
            return StubEntityDescription
        return Auto(name)

    m.__getattr__ = __getattr__
    return m


def install_ha_stub():
    ha = types.ModuleType("homeassistant")
    ha.__path__ = []
    sys.modules["homeassistant"] = ha
    comps = types.ModuleType("homeassistant.components")
    comps.__path__ = []
    sys.modules["homeassistant.components"] = comps
    for c in ("sensor", "binary_sensor", "switch", "number", "select", "light", "button"):
        sys.modules[f"homeassistant.components.{c}"] = _make_component(
            f"homeassistant.components.{c}"
        )
    const = types.ModuleType("homeassistant.const")
    const.__getattr__ = lambda name: Auto(name)
    sys.modules["homeassistant.const"] = const
    exc = types.ModuleType("homeassistant.exceptions")
    exc.HomeAssistantError = type("HomeAssistantError", (Exception,), {})
    sys.modules["homeassistant.exceptions"] = exc


install_ha_stub()
root = Path(__file__).resolve().parents[1] / "custom_components"
sys.path.insert(0, str(root))
pkg = types.ModuleType("ecoflow_iot")
pkg.__path__ = [str(root / "ecoflow_iot")]
sys.modules["ecoflow_iot"] = pkg

from ecoflow_iot.devices.base import Platform  # noqa: E402
from ecoflow_iot.devices.helpers import quota_get  # noqa: E402
from ecoflow_iot.devices.solar_systems.stream import StreamDevice  # noqa: E402

fails = 0


def check(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'OK ' if ok else 'XX '} {label}: got {got!r} want {want!r}")


def raw_value(desc, quota):
    """Mirror EcoFlowEntity._raw_value for the test."""
    if desc.quota_value_fn is not None:
        return desc.quota_value_fn(quota)
    value = quota_get(quota, desc.mqtt_key)
    if value is None:
        return None
    return desc.value_fn(value) if desc.value_fn is not None else value


def available(desc, quota):
    return desc.available_fn is None or desc.available_fn(quota)


dev = StreamDevice("BK11ZE1B2H5K2510")
SENS = {d.key: d for d in dev.entity_descriptions(Platform.SENSOR)}
BIN = {d.key: d for d in dev.entity_descriptions(Platform.BINARY_SENSOR)}
NUM = {d.key: d for d in dev.entity_descriptions(Platform.NUMBER)}
LIGHTS = {d.key: d for d in dev.entity_descriptions(Platform.LIGHT)}

# --- battery health ---------------------------------------------------------
check("calendar_soh present", "calendar_soh" in SENS, True)
check("calendar SoH value", raw_value(SENS["calendar_soh"], {"calendarSoh": 88.0}), 88.0)
check("mos_temp value", raw_value(SENS["mos_temp"], {"maxMosTemp": 42}), 42)
check("max cell temp value", raw_value(SENS["max_cell_temp"], {"maxCellTemp": 38}), 38)
check("min cell temp value", raw_value(SENS["min_cell_temp"], {"minCellTemp": 34}), 34)
check("cell temps default-disabled", SENS["max_cell_temp"].entity_registry_enabled_default, False)
check("cell temp flagged undocumented", SENS["min_cell_temp"].undocumented, True)
check("cell_vol_delta value", raw_value(SENS["cell_vol_delta"], {"maxVolDiff": 1}), 1)
check("cell_vol_delta default-disabled", SENS["cell_vol_delta"].entity_registry_enabled_default, False)
check("cycle_soh value rounds", raw_value(SENS["cycle_soh"], {"cycleSoh": 99.9967}), 100.0)
check("max cell vol value", raw_value(SENS["max_cell_vol"], {"maxCellVol": 3361}), 3361)
check("min cell vol value", raw_value(SENS["min_cell_vol"], {"minCellVol": 3352}), 3352)
check("cell vols default-disabled", SENS["min_cell_vol"].entity_registry_enabled_default, False)
check("heater temp value", raw_value(SENS["heater_temp"], {"maxHeatfilmTemp": 35}), 35)
check("accu chg gated when absent", available(SENS["accu_chg_energy"], {}), False)
check("accu chg available when reported", available(SENS["accu_chg_energy"], {"accuChgEnergy": 24894}), True)

# --- status -----------------------------------------------------------------
check("ac_total_power rounds", raw_value(SENS["ac_total_power"], {"acTotalActivePower": 677.4123}), 677.41)
check("grid status passthrough", raw_value(SENS["grid_connection_status"], {"gridConnectionSta": "PANEL_FEED_GRID"}), "PANEL_FEED_GRID")
check("avail charge power value", raw_value(SENS["avail_charge_power"], {"curAvaiToBmsPower": 804}), 804)
check("ai target hidden w/o aiTouValid", available(SENS["ai_tou_target_soc"], {"aiTouTargetSoc": 93, "aiTouValid": False}), False)
check("ai target shown when valid", available(SENS["ai_tou_target_soc"], {"aiTouTargetSoc": 93, "aiTouValid": True}), True)
check("ai target value", raw_value(SENS["ai_tou_target_soc"], {"aiTouTargetSoc": 93}), 93)
check("ac standby value", raw_value(SENS["ac_standby_time"], {"acStandbyTime": 120}), 120)
check("grid code strips prefix", raw_value(SENS["grid_code"], {"gridCodeSelection": "GRID_STD_CODE_VDE_4105"}), "VDE_4105")
check("device role value", raw_value(SENS["device_role"], {"distributedDeviceStatus": "SLAVE", "seriesConnectDeviceStatus": "MASTER"}), "SLAVE")
check("device role unavailable without distributed status", available(SENS["device_role"], {"seriesConnectDeviceStatus": "MASTER"}), False)
check("device role enabled by default", SENS["device_role"].entity_registry_enabled_default, True)
check("local IP decodes little-endian", raw_value(SENS["local_ip"], {"iotIpAddress": 464693440}), "192.168.178.27")
check("gateway IP decodes little-endian", raw_value(SENS["gateway_ip"], {"iotGatewayAddress": 28485824}), "192.168.178.1")
check("local IP unset -> None", raw_value(SENS["local_ip"], {"iotIpAddress": 0}), None)
check("local IP hidden when absent", available(SENS["local_ip"], {}), False)
check("local IP shown when present", available(SENS["local_ip"], {"iotIpAddress": 464693440}), True)
check("local IP default-disabled", SENS["local_ip"].entity_registry_enabled_default, False)
check("has_meter reads nested cloudMetter", raw_value(BIN["has_meter"], {"cloudMetter": {"hasMeter": True}}), True)
check("meter phase A reads nested", raw_value(SENS["meter_phase_a"], {"cloudMetter": {"phaseAPower": 42.0}}), 42.0)
check("meter phase A reads flattened", raw_value(SENS["meter_phase_a"], {"cloudMetter.phaseAPower": 41.0}), 41.0)
check("meter phase B reads nested", raw_value(SENS["meter_phase_b"], {"cloudMetter": {"phaseBPower": 43.0}}), 43.0)
check("meter phase C reads flattened", raw_value(SENS["meter_phase_c"], {"cloudMetter.phaseCPower": 44.0}), 44.0)
check("meter phases disabled by default", [SENS[f"meter_phase_{p}"].entity_registry_enabled_default for p in "abc"], [False] * 3)

check("remaining energy from SoC x capacity", raw_value(SENS["remain_energy"], {"cmsBattSoc": 60.0, "cmsBattFullEnergy": 1920}), 1152.0)
check("remaining energy None without SoC", raw_value(SENS["remain_energy"], {"cmsBattFullEnergy": 1920}), None)
check("remaining energy unavailable without capacity", available(SENS["remain_energy"], {"cmsBattSoc": 60.0}), False)
check("remaining energy disabled by default", SENS["remain_energy"].entity_registry_enabled_default, False)

MASTER_Q = {"distributedDeviceStatus": "MASTER", "cmsBattSoc": 94.0, "bmsBattSoc": 94.0, "cmsBattFullEnergy": 5760, "bmsDesignCap": 1920}
SLAVE_Q = {"distributedDeviceStatus": "SLAVE", "cmsBattSoc": 0.0, "bmsBattSoc": 93.0, "cmsBattFullEnergy": 0, "bmsDesignCap": 1920}
check("master battery = system SoC", raw_value(SENS["cms_batt_soc"], MASTER_Q), 94.0)
# Issue #37: the MASTER's capacity is its own pack; the system total is separate.
check("master capacity = own pack capacity", raw_value(SENS["full_energy"], MASTER_Q), 1920)
check("master remaining energy follows system SoC", raw_value(SENS["remain_energy"], MASTER_Q), 5414.4)
SYS = {d.key: d for d in dev.dynamic_entity_descriptions(Platform.SENSOR, MASTER_Q)}
check("multi-unit master gets system capacity", raw_value(SYS["system_full_energy"], MASTER_Q), 5760)
check("slave has no system capacity", [d.key for d in dev.dynamic_entity_descriptions(Platform.SENSOR, SLAVE_Q)], [])
SINGLE_Q = {"distributedDeviceStatus": "MASTER", "cmsBattFullEnergy": 3840, "bmsDesignCap": 3840}
check("single unit has no system capacity", [d.key for d in dev.dynamic_entity_descriptions(Platform.SENSOR, SINGLE_Q)], [])
check("single unit capacity", raw_value(SENS["full_energy"], SINGLE_Q), 3840)
check("capacity falls back to cms without bms", raw_value(SENS["full_energy"], {"cmsBattFullEnergy": 3840}), 3840)
check("slave battery = own pack SoC", raw_value(SENS["cms_batt_soc"], SLAVE_Q), 93.0)
check("slave capacity = own pack capacity", raw_value(SENS["full_energy"], SLAVE_Q), 1920)
check("slave remaining energy from own pack", raw_value(SENS["remain_energy"], SLAVE_Q), 1785.6)
check("single unit battery unchanged", raw_value(SENS["cms_batt_soc"], {"cmsBattSoc": 61.0}), 61.0)

# Issue #36: the main unit's powGetPvSum covers the whole system and sometimes
# carries grid-charge / battery power. It is checked against every unit's strings.
from ecoflow_iot.devices.solar_systems.stream import StreamMicroinverterDevice  # noqa: E402

GROUP = 1711538177
MAIN_Q = {"systemGroupId": GROUP, "powGetPv": 40.0, "powGetPv2": 30.0, "powGetPv3": 0.0, "powGetPv4": 0.0}
PANELS_Q = {"systemGroupId": GROUP, "powGetPv": 100.0, "powGetPv2": 60.0, "powGetPv3": 0.0, "powGetPv4": 0.0}
NO_PANELS_Q = {"systemGroupId": GROUP, "powGetPv": 0.0, "powGetPv2": 0.0}
peers = [(StreamDevice("BK11"), PANELS_Q), (StreamDevice("BK31"), NO_PANELS_Q)]
S = "_systemPvStringPower"
SS = "_systemSolarPower"


def sysv(q, ps):
    return dev.system_values(q, ps)


check("system strings sum every unit", sysv(MAIN_Q, peers)[S], 230.0)
check("other system excluded", {k: v for k, v in sysv(MAIN_Q, [(StreamDevice("X"), {**PANELS_Q, "systemGroupId": 7})]).items() if k in (S, SS)}, {S: 70.0, SS: None})
check("missing group id still links", sysv({k: v for k, v in MAIN_Q.items() if k != "systemGroupId"}, peers)[S], 230.0)
check("microinverter not part of the system", sysv(MAIN_Q, [(StreamMicroinverterDevice("BK99"), PANELS_Q)])[S], 70.0)
check("unit without string keys -> no check", sysv(MAIN_Q, [(StreamDevice("BK31"), {"systemGroupId": GROUP, "powGetPvSum": 0.0})])[S], None)

# Issue #41: powGetPvSum is the whole system's solar and sits on one unit (not
# necessarily the MASTER); the others report 0. Trace from the reporter's
# 3-unit system: BK61 sum=233 own=75, BK11 sum=0 own=161, BK31 none.
check("system solar = the unit carrying the sum", sysv({**MAIN_Q, "powGetPvSum": 0.0}, [(StreamDevice("BK11"), {**PANELS_Q, "powGetPvSum": 233.0}), (StreamDevice("BK31"), {**NO_PANELS_Q, "powGetPvSum": 0.0})])[SS], 233.0)
check("system solar checked against all strings", sysv({**MAIN_Q, "powGetPvSum": 2409.0}, [(StreamDevice("BK11"), {**PANELS_Q, "powGetPvSum": 0.0}), (StreamDevice("BK31"), {**NO_PANELS_Q, "powGetPvSum": 0.0})])[SS], 230.0)
check("single unit has no system solar", sysv({**MAIN_Q, "powGetPvSum": 70.0}, [])[SS], None)

PV = SENS["pv_total"]
SOLAR_E = {d.key: d for d in dev.entity_descriptions(Platform.SENSOR)}["solar_energy"]
check("unit solar = own strings, not the system sum", raw_value(PV, {**PANELS_Q, "powGetPvSum": 0.0}), 160.0)
check("unit carrying the system sum shows only its strings", raw_value(PV, {**MAIN_Q, "powGetPvSum": 233.0}), 70.0)
check("unit solar ignores phantom sum", raw_value(PV, {**NO_PANELS_Q, "powGetPvSum": 2409.0}), 0.0)
check("negative string clamps to 0", raw_value(PV, {"powGetPv": -3.0, "powGetPv2": 5.0}), 5.0)
check("solar energy integrates own strings", SOLAR_E.power_fn({**PANELS_Q, "powGetPvSum": 0.0}), 160.0)
check("solar available with strings only", available(PV, {"powGetPv": 1.0}), True)
check("solar unavailable without data", available(PV, {}), False)
# Fallback without per-string fields keeps the #36 check.
check("no strings: genuine sum kept", raw_value(PV, {"powGetPvSum": 238.0, S: 241.4}), 238.0)
check("no strings: sum slightly above strings kept", raw_value(PV, {"powGetPvSum": 260.0, S: 230.0}), 260.0)
check("no strings: grid charge as solar -> strings", raw_value(PV, {"powGetPvSum": 2409.05, S: 251.9}), 251.9)
check("no strings: unfiltered without system", raw_value(PV, {"powGetPvSum": 2409.0}), 2409.0)
check("no strings: negative sum clamps to 0", raw_value(PV, {"powGetPvSum": -3.0}), 0.0)

MASTER_SYS_Q = {"distributedDeviceStatus": "MASTER", SS: 233.0}
SYS_SOLAR = {d.key: d for d in dev.dynamic_entity_descriptions(Platform.SENSOR, MASTER_SYS_Q)}
check("master gets system solar sensors", sorted(k for k in SYS_SOLAR if k.startswith("system_solar")), ["system_solar_energy", "system_solar_power"])
check("system solar power value", raw_value(SYS_SOLAR["system_solar_power"], MASTER_SYS_Q), 233.0)
check("system solar energy integrates system value", SYS_SOLAR["system_solar_energy"].power_fn(MASTER_SYS_Q), 233.0)
check("slave has no system solar", [d.key for d in dev.dynamic_entity_descriptions(Platform.SENSOR, {"distributedDeviceStatus": "SLAVE", SS: 233.0})], [])
check("single-unit master has no system solar", [d.key for d in dev.dynamic_entity_descriptions(Platform.SENSOR, {"distributedDeviceStatus": "MASTER", SS: None})], [])

check("time to full real value", raw_value(SENS["chg_rem_time"], {"cmsChgRemTime": 136}), 136)
check("time to full 5939 -> unknown", raw_value(SENS["chg_rem_time"], {"cmsChgRemTime": 5939}), None)
check("time to empty 5938 -> unknown", raw_value(SENS["dsg_rem_time"], {"cmsDsgRemTime": 5938}), None)

check("no local meter -> no dynamic sensors", dev.dynamic_entity_descriptions(Platform.SENSOR, {"localMeter": {"online": 0, "model": "NONE", "sn": ""}}), [])
check("meter discovery via model", dev.dynamic_entity_descriptions(Platform.SENSOR, {"localMeter": {"online": 0, "model": "SMR"}}) != [], True)
METER_Q = {"localMeter": {"online": 1, "model": "SMR", "totalPwr": 512.5, "totalImportKwh": 1234.5, "totalExportKwh": 99.9, "phaseAPower": 100.0, "phaseAVol": 230.1, "phaseACur": 0.5}}
DYN = {d.key: d for d in dev.dynamic_entity_descriptions(Platform.SENSOR, METER_Q)}
check("local meter sensor count", len(DYN), 12)
check("local meter power (nested)", raw_value(DYN["local_meter_power"], METER_Q), 512.5)
check("local meter power (flattened)", raw_value(DYN["local_meter_power"], {"localMeter.totalPwr": 300.0}), 300.0)
check("local meter import kWh", raw_value(DYN["local_meter_import_energy"], METER_Q), 1234.5)
check("local meter export kWh", raw_value(DYN["local_meter_export_energy"], METER_Q), 99.9)
check("local meter phase A voltage", raw_value(DYN["local_meter_phase_a_voltage"], METER_Q), 230.1)
check("local meter unavailable when offline", available(DYN["local_meter_power"], {"localMeter": {"online": 0}}), False)
check("local meter available when online", available(DYN["local_meter_power"], METER_Q), True)

# --- inverter-temp fallback -------------------------------------------------
inv = SENS["inv_temp"]
check("inv_temp prefers invNtcTemp3", raw_value(inv, {"invNtcTemp3": 50, "invTempNtc": 58}), 50)
check("inv_temp falls back to invTempNtc", raw_value(inv, {"invTempNtc": 58}), 58)
check("inv_temp available via fallback", available(inv, {"invTempNtc": 58}), True)
check("inv_temp unavailable w/o either", available(inv, {}), False)

# --- binary sensors ---------------------------------------------------------
off = BIN["off_grid"]
check("off_grid on when islanded", bool(raw_value(off, {"sysOffgrid": True})), True)
check("off_grid off on grid", bool(raw_value(off, {"sysOffgrid": False})), False)

water = BIN["water_ingress"]
check("water ingress clear", bool(raw_value(water, {"waterInFlag": 0})), False)
check("water ingress detected", bool(raw_value(water, {"waterInFlag": 1})), True)

prob = BIN["problem"]
check("problem clear -> False", raw_value(prob, {"errCode": 0, "allErrCode": 0}), False)
check("problem set via errCode", raw_value(prob, {"errCode": 7}), True)
check("problem set via devErrcode list", raw_value(prob, {"devErrcodeList": {"devErrcode": [12]}}), True)
check("problem empty err list -> False", raw_value(prob, {"devErrcodeList": {"devErrcode": []}}), False)
check("problem set via bmsProtectState1", raw_value(prob, {"bmsProtectState1": 4}), True)
check("problem set via bmsAlarmState2", raw_value(prob, {"bmsAlarmState2": 1}), True)
check("problem clear incl. protect/alarm", raw_value(prob, {"bmsProtectState1": 0, "bmsAlarmState2": 0}), False)
check("problem set via invFault", raw_value(prob, {"invFault": 3}), True)
check("problem set via gridFault", raw_value(prob, {"gridFault": 1}), True)
check("problem set via dabFaultLock", raw_value(prob, {"dabFaultLock": 1}), True)
check("problem clear incl. pcs registers", raw_value(prob, {"gridFault": 0, "invFault": 0, "pfcFault": 0, "dabFault": 0, "mpptFaultComm": 0}), False)
check("problem ignores mpptPv4Fault", raw_value(prob, {"errCode": 0, "mpptPv4Fault": 16}), False)
check("problem unknown w/o fields -> None", raw_value(prob, {}), None)
check("problem unavailable w/o fields", available(prob, {}), False)
check("problem available when clear", available(prob, {"errCode": 0}), True)

# --- storm-guard guard ------------------------------------------------------
storm = BIN["storm_guard"]
check("storm guard hidden when absent", available(storm, {}), False)
check("storm guard shown when present", available(storm, {"stormPatternEnable": False}), True)

# --- LED light (was a brightness number; now a light, off = 0%) -------------
check("led_brightness number removed", "led_brightness" in NUM, False)
led = LIGHTS["led"]
check("led reads brightness %", raw_value(led, {"brightness": 100}), 100)
check("led set 40% -> cfgBrightness", led.command_fn(40, {}), {"cfgBrightness": 40})
check("led off -> cfgBrightness 0", led.command_fn(0, {}), {"cfgBrightness": 0})
check("led available when present", available(led, {"brightness": 100}), True)

# --- undocumented flag ------------------------------------------------------
check("led flagged undocumented", led.undocumented, True)
check("calendar_soh flagged undocumented", SENS["calendar_soh"].undocumented, True)
check("problem flagged undocumented", BIN["problem"].undocumented, True)
# A documented entity stays unflagged.
check("battery SoC NOT flagged", SENS["cms_batt_soc"].undocumented, False)

# Issues #42/#44: the system's totals live on their own device, keyed by
# systemGroupId, so they don't move when the MASTER changes. Field values from
# the reporter's 3-unit system (issue #37 diagnostics).
J_MASTER = {"systemGroupId": GROUP, "distributedDeviceStatus": "MASTER", "bmsBattSoc": 46.0, "bmsDesignCap": 3840,
            "cmsBattSoc": 45.0, "cmsBattFullEnergy": 7680, "powGetBpCms": -700.136, "powGetSysLoad": 700.136,
            "gridConnectionPower": 666.1933, "powGetSysGrid": 0.0, "powGetPvSum": 0.0, "powGetPv": 0.0}
J_SLAVE = {"systemGroupId": GROUP, "distributedDeviceStatus": "SLAVE", "bmsBattSoc": 46.0, "bmsDesignCap": 1920,
           "powGetBpCms": 0.0, "powGetSysLoad": 0.0, "gridConnectionPower": 0.0, "powGetPvSum": 0.0, "powGetPv": 0.0}
J_ELECT = {"systemGroupId": GROUP, "distributedDeviceStatus": "ELECTION", "bmsBattSoc": 43.0, "bmsDesignCap": 1920,
           "powGetBpCms": 0.0, "powGetSysLoad": 0.0, "gridConnectionPower": 33.004597, "powGetPvSum": 0.0, "powGetPv": 0.0}
jv = sysv(J_SLAVE, [(StreamDevice("BK61"), J_MASTER), (StreamDevice("BK31"), J_ELECT)])
check("system capacity = sum of packs", jv["_sysBattCap"], 7680.0)
check("system SoC weighted by capacity", jv["_sysBattSoc"], 45.2)
check("system remaining energy", jv["_sysBattRemain"], 3475.2)
check("system battery power = MASTER's", jv["_sysBattPower"], -700.136)
check("system load = MASTER's", jv["_sysLoadPower"], 700.136)
check("system grid = MASTER's powGetSysGrid, not the AC ports", jv["_sysGridPower"], 0.0)
gv = sysv(J_SLAVE, [(StreamDevice("BK61"), {**J_MASTER, "powGetSysGrid": 420.5}), (StreamDevice("BK31"), J_ELECT)])
check("system grid import follows powGetSysGrid", gv["_sysGridPower"], 420.5)
check("every unit computes the same values", sysv(J_MASTER, [(StreamDevice("BK11"), J_SLAVE), (StreamDevice("BK31"), J_ELECT)]), jv)
no_master = sysv({**J_ELECT, "powGetBpCms": -650.0}, [(StreamDevice("BK11"), J_SLAVE), (StreamDevice("BK61"), {**J_MASTER, "distributedDeviceStatus": "ELECTION", "powGetBpCms": 0.0})])
check("mid-election: non-zero unit carries battery power", no_master["_sysBattPower"], -650.0)
check("single unit: no system values", sysv(J_MASTER, [])["_sysBattCap"], None)
check("other group not summed", sysv(J_MASTER, [(StreamDevice("X"), {**J_SLAVE, "systemGroupId": 7})])["_sysBattCap"], None)
check("pack without capacity -> no SoC", sysv(J_MASTER, [(StreamDevice("BK11"), {**J_SLAVE, "bmsDesignCap": None})])["_sysBattSoc"], None)
check("system group id", dev.system_group(J_MASTER), str(GROUP))
check("no group id -> no system", dev.system_group({}), None)
check("zero group id -> no system", dev.system_group({"systemGroupId": 0}), None)

SYSD = {d.key: d for d in dev.system_entity_descriptions(Platform.SENSOR)}
check("system device keys unique", len(SYSD), len(dev.system_entity_descriptions(Platform.SENSOR)))
check("system device sensors", sorted(SYSD), sorted([
    "battery_level", "battery_capacity", "battery_energy_remaining", "battery_power", "solar_power",
    "load_power", "grid_power", "battery_charge_energy", "battery_discharge_energy", "solar_energy",
    "grid_import_energy", "grid_export_energy"]))
JQ = {**J_SLAVE, **jv, "_systemSolarPower": 233.0}
check("system battery value", raw_value(SYSD["battery_level"], JQ), 45.2)
check("system solar value", raw_value(SYSD["solar_power"], JQ), 233.0)
check("system discharge integrates battery power", SYSD["battery_discharge_energy"].power_fn(JQ), 700.136)
check("system charge 0 while discharging", SYSD["battery_charge_energy"].power_fn(JQ), 0.0)
check("system solar energy integrates system solar", SYSD["solar_energy"].power_fn(JQ), 233.0)
check("system grid power is import positive (no sign flip)", raw_value(SYSD["grid_power"], {"_sysGridPower": 420.5}), 420.5)
check("system grid import energy", SYSD["grid_import_energy"].power_fn({"_sysGridPower": 420.5}), 420.5)
check("system grid export 0 while importing", SYSD["grid_export_energy"].power_fn({"_sysGridPower": 420.5}), 0.0)
check("system grid export energy", SYSD["grid_export_energy"].power_fn({"_sysGridPower": -300.0}), 300.0)
check("system grid has no grid role", SYSD["grid_power"].grid_role, None)
check("system sensors unavailable without data", available(SYSD["battery_power"], {}), False)
check("no system device on other platforms", dev.system_entity_descriptions(Platform.SWITCH), [])

print(f"\nRESULT: {'PASS' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)

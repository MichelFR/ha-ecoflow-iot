"""STREAM 5000: system-wide sensors keep their keys and get "System" names.

The STREAM 5000 API reports only whole-system energy-flow values (#38), so its
sensors are named "System …" with ``system_*`` translation keys. The entity
keys must stay as they were (unique IDs), and every new translation key must
exist in strings.json and both translation files.

Run directly: ``python3 tests/test_stream_5000.py`` (or with pytest).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ha_stubs  # noqa: F401
from ecoflow_iot.devices.solar_systems.stream_5000 import _SENSORS

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "ecoflow_iot"

# key -> translation_key; the keys predate the "System" naming.
EXPECTED = {
    "cms_batt_soc": "system_batt_soc",
    "pv_total": "system_pv_power",
    "bat_power": "system_bat_power",
    "sys_load": "system_load_power",
    "grid_power": "system_grid_power",
    "on_grid_power": "system_inverter_power",
    "solar_energy": "system_solar_energy",
    "grid_import_energy": "system_grid_import_energy",
    "grid_export_energy": "system_grid_export_energy",
    "battery_charge_energy": "system_battery_charge_energy",
    "battery_discharge_energy": "system_battery_discharge_energy",
}


def test_keys_unchanged_and_system_translation_keys():
    got = {d.key: d.translation_key for d in _SENSORS}
    assert got == EXPECTED, got


def test_names_say_system():
    for desc in _SENSORS:
        assert desc.name.startswith("System "), desc.name


def test_translations_present():
    files = [
        COMPONENT / "strings.json",
        COMPONENT / "translations" / "en.json",
        COMPONENT / "translations" / "de.json",
    ]
    for path in files:
        sensors = json.loads(path.read_text())["entity"]["sensor"]
        for tk in EXPECTED.values():
            assert sensors.get(tk, {}).get("name"), f"{path.name}: {tk}"
    en = json.loads((COMPONENT / "translations" / "en.json").read_text())
    for desc in _SENSORS:
        assert en["entity"]["sensor"][desc.translation_key]["name"] == desc.name


if __name__ == "__main__":
    test_keys_unchanged_and_system_translation_keys()
    test_names_say_system()
    test_translations_present()
    print("OK")

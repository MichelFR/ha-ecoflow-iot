"""Diagnostics redact serials and location, also inside flattened quota keys.

Issue #45: the SHP2's ``pd303_mc.area`` (the home's address and coordinates)
and ``…packSn`` under dotted keys slipped through, because Home Assistant's
async_redact_data only matches whole keys.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ha_stubs  # noqa: E402,F401
from ecoflow_iot.diagnostics import REDACTED, _redact  # noqa: E402

quota = {
    "pd303_mc.area": "1 Example Street, 12.34,-56.78",
    "hs_yj751_bms_slave_addr.1.packSn": "SERIAL123",
    "pd303_mc.backupIncreInfo.Energy1Info.devInfo.modelInfo.sn": "SERIAL456",
    "packSn": "SERIAL789",
    "loadChInfo": {"info": [{"chName": "Kitchen", "sn": "SERIAL000"}]},
    "pd303_mc.masterIncreInfo.gridVol": 122,
    "snapshotCount": 3,
    "gridSnapshot": "kept",
    "latitude": None,
}
out = _redact({"options": {"access_key": "AK", "poll_interval": 60}, "devices": {"HD31-1": {"quota": quota}}})
q = out["devices"]["HD31-1"]["quota"]
checks = {
    "address in flattened key": q["pd303_mc.area"] == REDACTED,
    "pack serial in flattened key": q["hs_yj751_bms_slave_addr.1.packSn"] == REDACTED,
    "nested modelInfo.sn": q["pd303_mc.backupIncreInfo.Energy1Info.devInfo.modelInfo.sn"] == REDACTED,
    "plain key still redacted": q["packSn"] == REDACTED,
    "inside lists of dicts": q["loadChInfo"]["info"][0] == {"chName": "Kitchen", "sn": REDACTED},
    "access key redacted": out["options"]["access_key"] == REDACTED,
    "ordinary values kept": q["pd303_mc.masterIncreInfo.gridVol"] == 122 and out["options"]["poll_interval"] == 60,
    "only whole segments match": q["snapshotCount"] == 3 and q["gridSnapshot"] == "kept",
    "None left as None": q["latitude"] is None,
}
fails = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(f"{'OK ' if ok else 'XX '} {name}")
print(f"\nRESULT: {'PASS' if not fails else f'{len(fails)} FAILED'}")
sys.exit(1 if fails else 0)

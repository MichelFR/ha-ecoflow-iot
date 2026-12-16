# Home Assistant Energy Dashboard setup

This guide explains which EcoFlow entities to use in **Settings → Energy**, and the
sign conventions that trip people up. It walks through the **Stream** family in detail,
then lists the equivalent sensors on the rest of the fleet.

## Two kinds of sensor

The Energy Dashboard has two layers, and each category dialog reflects them:

- **Energy** (`Wh`/`kWh`, `device_class: energy`, `state_class: total_increasing`) —
  **required**. This drives the history graphs, long-term statistics and cost tracking.
- **Power** (`W`, `state_class: measurement`) — **optional** (since HA **2025.12**). It
  only adds the real-time "watts flowing" overlay; it does *not* feed statistics or cost.
  The battery dialog also takes an optional **state-of-charge (%)** sensor.

So you can always leave the power/SoC fields empty — the dashboard still works fully
from the energy sensors.

## Adding the battery (Home Assistant 2026.12+)

Since 2026.12, adding a home battery first asks **what your battery measures**:

- **Only total in and out** ← **pick this for every EcoFlow device.** Then select
  **Battery charge energy** (into the battery) and **Battery discharge energy** (out of
  the battery). Home Assistant estimates where that energy came from and went to.
- **Separately for grid, solar and home** — needs four meters (charged from grid,
  charged from solar, discharged to home, discharged to grid). None of the EcoFlow
  developer API schemas report the battery's flows split by source or destination
  (Stream, STREAM 5000 and PowerOcean only give net battery, PV, grid and load power), so
  the integration doesn't provide these sensors. Splitting them in the integration would
  only move Home Assistant's own estimate into the integration, so it doesn't.

**Battery capacity** can now come from a sensor instead of a number you type in. It must
report the *usable* capacity in Wh/kWh — not the remaining energy. Use:

| Device | Capacity sensor |
|---|---|
| Stream (Ultra / Ultra X / AC / AC Pro / Pro) | **Battery capacity** (diagnostic) |
| Smart Home Panel | **Backup full capacity** (diagnostic) |
| Smart Home Panel 2 | per battery port: **Full capacity** (diagnostic, disabled by default) |
| Delta Pro 3 | **Battery design capacity** (diagnostic, disabled by default; the design value, not aged capacity) |

Diagnostic sensors are still selectable; enable the disabled ones first. Other devices
report capacity in mAh only, which the Energy dashboard can't use — type the kWh in
instead. Don't pick **Battery energy remaining**: that's the charge left, not the capacity.

## Stream → dashboard mapping

All energy sensors below are `total_increasing` Wh and **enabled by default**. The
grid/solar/socket/battery energy sensors are *derived* by integrating the device's live
power (the Stream developer API does not report cumulative energy in its live quota).

| Energy dialog field | Energy sensor (required) | Power sensor (optional) | Power type |
|---|---|---|---|
| **Solar panels** → *Solar production energy* | **Solar energy** | Solar power | — |
| **Grid** → *Grid consumption* (energy consumed from the grid) | **Grid import energy** | Grid power | **Standard** |
| **Grid** → *Return to grid* (energy returned to the grid) | **Grid export energy** | (same Grid power sensor) | — |
| **Battery** → *Energy going into the battery* | **Battery charge energy** | Battery power | **Inverted** |
| **Battery** → *Energy coming out of the battery* | **Battery discharge energy** | (same Battery power sensor) | — |
| **Battery** → *Battery state of charge sensor* | — | **Battery** (SoC) | — |
| **Individual devices** | **AC socket 1 energy** / **AC socket 2 energy** | — | — |

> The **Stream Microinverter** has no battery and no AC sockets, so only the solar and
> grid rows apply to it.

### Several Stream units in one system

A system of two or more Stream units also gets its own device, **EcoFlow Stream
system**, with the totals of all units (each unit's page shows it under *Connected via*): **Solar energy**, **Grid import energy**,
**Grid export energy**, **Battery charge energy**, **Battery discharge energy**, their
power sensors, plus **Battery** (SoC), **Battery capacity** and **Battery energy
remaining**. These stay on that device when the units swap MASTER/SLAVE roles, so
use them in the Energy dashboard instead of the per-unit sensors (the table above,
with the same names, on the system device). Don't add both, or the energy is counted
twice.

For **Battery capacity**, pick the system device's sensor: it is the sum of every
unit's pack.

The per-unit sensors stay as they were, for per-unit graphs. The *System solar power*,
*System solar energy* and *System battery capacity* sensors on the MASTER unit are
still there too, but they move to another unit whenever the MASTER changes.

## Other devices

The same derived `Wh` sensors (enabled by default, integrated from the device's live
power) are now exposed across the fleet. Pick the matching entity for each Energy
Dashboard field:

| Derived sensor(s) | Devices |
|---|---|
| **Solar energy** (Solar production) | Delta 2 / 2 Max / 3 Max / 3 Max Plus / Pro / Pro 3 / Pro Ultra, River 2 Pro, PowerStream, PowerOcean, Power Kits, Wave |
| **Battery charge / discharge energy** (Home battery in/out) | Delta 2 / 2 Max, Delta Max, Delta Pro, Power Kits, Glacier *(separate in/out sensors)*; PowerOcean, PowerStream *(single signed sensor — see caveat)* |
| **Grid import / export energy** (Grid consumption / Return) | PowerOcean, Smart Home Panel II *(single signed sensor — see caveat)* |
| **Energy** / **Energy consumption** (Individual devices) | Smart Plug, Wave |
| **Home energy** (whole-home load) | Smart Home Panel II |

Devices that expose only device-total power and no battery-specific reading
(Delta 3 Max / 3 Max Plus / Pro 3 / Pro Ultra, River 2 Pro) get **Solar energy** only —
there's no clean battery in/out signal to integrate. Smart Home Panel (v1) keeps its
native daily `Grid energy today` counter.

## Sign conventions (Standard vs Inverted)

These only matter for the optional **power** overlay ("Type of power measurement"). HA's
**Standard** means *positive = consumption / draw*. Match it as follows:

- **Grid power → Standard.** Our `Grid power` (`gridConnectionPower`) is positive when
  importing and negative when feeding in — that *is* HA's standard grid convention.
- **Battery power → Inverted.** Our `Battery power` (`powGetBpCms`) is positive when
  **charging** and negative when discharging. HA's standard battery convention is the
  opposite (positive = discharge), so choose **Inverted**.

"Two sensors" doesn't apply — we expose a single signed power sensor for grid and for
battery, not separate import/export or charge/discharge power sensors.

**Verify empirically after saving:** with the battery clearly charging, or the grid
clearly importing (load on, no sun), the live flow should point the right way. If it's
reversed, flip Standard ↔ Inverted.

## Common pitfall — don't swap import/export

The two grid energy fields are easy to mix up:

- *Grid consumption* = energy consumed **from** the grid → **Grid import energy**
- *Return to grid* = energy returned **to** the grid → **Grid export energy**

If swapped, your consumption and return — and any cost/feed-in tracking — will be
backwards. (Tell-tale: the auto-filled display name shows the wrong sensor.)

## Accuracy notes

- **Derived energy is integrated from live power.** Totals are monotonic
  (`total_increasing`), **restored across restarts** so statistics stay continuous, and
  integration **pauses while the device is offline** rather than guessing across the gap.
- **Grid sensors measure the Stream's own grid port**, not a whole-house meter, so they
  reflect the device's exchange with the grid and can drift from your utility meter.
- **Stream battery energy follows the device's own counters when it reports them.**
  Newer Stream firmware reports lifetime charged/discharged totals (`accuChgEnergy` /
  `accuDsgEnergy`, not in the documented schema). While they're present, **Battery
  charge energy** / **Battery discharge energy** add the counters' increases instead of
  integrating `Battery power`; without them they integrate power as before. The
  separate **Total charged / Total discharged** sensors expose the raw counters and stay
  **disabled by default**, since they'd duplicate the two above.
- **Passthrough mode:** with the battery set to pass solar straight through to the
  grid, `Battery power` (`powGetBpCms`) reports the flow *through* the battery as a
  positive number, not the net charge or discharge. Integrated alone, that counts all of
  it as charging and almost nothing as discharging (fixed by the counters above). For
  the same reason, leave the battery's **power** field empty in the Energy dashboard
  while you use passthrough: no setting makes it show the right direction.
- **Signed-sensor sign convention may need flipping.** Where battery or grid energy is
  derived from a *single signed* reading — PowerOcean (`bpPwr`, `sysGridPwr`), PowerStream
  (`batInputWatts`), Smart Home Panel II (`gridWatt`) — the charge/discharge or
  import/export split assumes a sign convention that isn't fully documented. If the two
  look swapped (e.g. discharge climbs while charging), just select the opposite sensor in
  the dialog, or open an issue and the default will be corrected.

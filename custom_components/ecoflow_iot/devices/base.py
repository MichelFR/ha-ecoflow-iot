"""Base device abstraction and entity-description types.

A device subclass declares its entity descriptions per platform and how to turn a
control request into a command payload. Everything device-specific lives in a
subclass (e.g. :mod:`stream`); the platform files stay generic.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntityDescription
from homeassistant.components.button import ButtonEntityDescription
from homeassistant.components.light import LightEntityDescription
from homeassistant.components.number import NumberEntityDescription
from homeassistant.components.select import SelectEntityDescription
from homeassistant.components.sensor import SensorEntityDescription
from homeassistant.components.switch import SwitchEntityDescription
from homeassistant.const import Platform

# A function that, given a single quota value, returns the entity's native value.
ValueFn = Callable[[Any], Any]
# A function that, given the full quota map, decides if the entity is available.
AvailableFn = Callable[[Mapping[str, Any]], bool]
# A function that, given the requested value and the current quota, returns the
# ``params`` payload for a set command.
CommandFn = Callable[[Any, Mapping[str, Any]], dict[str, Any]]


class GridRole(Enum):
    """How an entity derives its value from a *signed* grid-power source.

    The source field (``mqtt_key``) is first normalised to the Home Assistant
    grid convention (import positive, export negative) according to the
    ``invert_grid_sign`` option, then the role selects what the entity exposes.
    Used for Stream's ``gridConnectionPower``, whose firmware sign is the
    opposite of HA's convention (see :data:`const.DEFAULT_INVERT_GRID_SIGN`).
    """

    SIGNED = "signed"  # the normalised signed power itself (W)
    IMPORT = "import"  # max(signed, 0): instantaneous power drawn from the grid
    EXPORT = "export"  # max(-signed, 0): instantaneous power fed to the grid

    def leg_power(self, signed: float) -> float:
        """Non-negative power for the IMPORT/EXPORT leg of a signed grid value.

        ``signed`` is W in HA convention (import positive, export negative).
        """
        if self is GridRole.IMPORT:
            return max(signed, 0.0)
        if self is GridRole.EXPORT:
            return max(-signed, 0.0)
        raise ValueError(f"leg_power is only defined for IMPORT/EXPORT, not {self}")


@dataclass(frozen=True)
class ChildDevice:
    """A logical part of a device (extra battery, module, circuit).

    Entities that set ``child_device`` are attached to a Home Assistant child
    device of the main device instead of the main device itself. ``key`` must be
    unique within the device and stable: it becomes part of the child device's
    identifier (``{sn}_{key}``), so changing it creates a new child device.
    """

    key: str
    name: str


@dataclass(frozen=True, kw_only=True)
class _EcoFlowDescription:
    """Fields shared by every EcoFlow entity description."""

    mqtt_key: str = ""
    value_fn: ValueFn | None = None
    # Computes the value from the whole quota map (overrides mqtt_key lookup).
    quota_value_fn: Callable[[Mapping[str, Any]], Any] | None = None
    available_fn: AvailableFn | None = None
    http_only: bool = False
    # Reverse-engineered from live device data and NOT part of EcoFlow's
    # documented API; may change or stop working after a firmware/app update.
    # Surfaced with a ⚠️ flag and a warning in the generated device docs.
    undocumented: bool = False
    # Placeholder values for a translated entity name (e.g. the time window of a
    # dynamic base-load period); applied as _attr_translation_placeholders.
    translation_placeholders: Mapping[str, str] | None = None
    # When set, the entity derives its value from the signed grid-power field
    # ``mqtt_key`` (normalised via the ``invert_grid_sign`` option) per the role.
    grid_role: GridRole | None = None
    # Computes a dynamic icon from the full quota map (e.g. a charging battery);
    # returns None to fall back to the static/automatic device-class icon.
    icon_fn: Callable[[Mapping[str, Any]], str | None] | None = None
    # Attach the entity to a child device of the main device (see ChildDevice).
    child_device: ChildDevice | None = None
    # Computes additional state attributes from the full quota map.
    attributes_fn: Callable[[Mapping[str, Any]], Mapping[str, Any]] | None = None


@dataclass(frozen=True, kw_only=True)
class EcoFlowSensorEntityDescription(_EcoFlowDescription, SensorEntityDescription):
    """Describes a read-only sensor."""


# Given the full quota map, return the instantaneous power (in W) to integrate,
# or None to pause integration (value missing / device offline).
PowerFn = Callable[[Mapping[str, Any]], float | None]


@dataclass(frozen=True, kw_only=True)
class EcoFlowIntegralSensorEntityDescription(EcoFlowSensorEntityDescription):
    """A sensor that integrates an instantaneous power (W) into energy (Wh).

    For devices that report power but no cumulative energy counter (e.g. Stream
    grid/solar): the sensor platform accumulates ``power_fn(quota) * dt`` over
    time and reports a monotonically increasing Wh total, usable directly as an
    Energy-Dashboard source. ``power_fn`` should return a non-negative value (or
    None) so the running total only ever increases.

    ``power_fn`` is optional when ``grid_role`` is set (IMPORT/EXPORT): the
    instantaneous power is then derived from the normalised signed grid field.

    ``counter_key`` names a device-side lifetime Wh counter for the same flow.
    While the quota carries it, the sensor adds the counter's increases instead
    of integrating power (exact, and right even where the power field can't
    tell the direction); it falls back to ``power_fn`` until the counter shows
    up. The entity keeps its own running total, so switching is seamless.
    """

    power_fn: PowerFn | None = None
    counter_key: str | None = None


@dataclass(frozen=True, kw_only=True)
class EcoFlowBinarySensorEntityDescription(
    _EcoFlowDescription, BinarySensorEntityDescription
):
    """Describes a read-only binary sensor."""


@dataclass(frozen=True, kw_only=True)
class EcoFlowSwitchEntityDescription(_EcoFlowDescription, SwitchEntityDescription):
    """Describes a controllable on/off switch."""

    command_fn: CommandFn


@dataclass(frozen=True, kw_only=True)
class EcoFlowNumberEntityDescription(_EcoFlowDescription, NumberEntityDescription):
    """Describes a controllable numeric setpoint."""

    command_fn: CommandFn


@dataclass(frozen=True, kw_only=True)
class EcoFlowSelectEntityDescription(_EcoFlowDescription, SelectEntityDescription):
    """Describes a controllable multi-option setting."""

    command_fn: CommandFn
    # Derives the currently-selected option from the full quota map.
    current_option_fn: Callable[[Mapping[str, Any]], str | None]


@dataclass(frozen=True, kw_only=True)
class EcoFlowLightEntityDescription(_EcoFlowDescription, LightEntityDescription):
    """Describes a brightness-controllable light.

    The source value (``mqtt_key``) is the device brightness as a percentage
    (0-100, 0 = off). ``command_fn`` receives the requested device percentage
    (0-100) and the current quota, and returns the set-command ``params``.
    """

    command_fn: CommandFn


@dataclass(frozen=True, kw_only=True)
class EcoFlowButtonEntityDescription(_EcoFlowDescription, ButtonEntityDescription):
    """Describes a one-shot action (e.g. start de-icing, beep).

    Buttons have no state, so ``mqtt_key`` is normally empty. ``command_fn`` is
    called with ``None`` as the value and the current quota, and returns the
    set-command ``params``.
    """

    command_fn: CommandFn


class EcoFlowDevice:
    """Base class for a supported EcoFlow device family."""

    model: str = "EcoFlow Device"
    sn_prefixes: tuple[str, ...] = ()
    # Raw quota keys written to the ``<package>.trace`` debug logger for every
    # MQTT push / HTTP snapshot that contains them, so a user can capture the
    # device's own readings (before any merging) when chasing bad values.
    trace_keys: tuple[str, ...] = ()

    def __init__(self, sn: str) -> None:
        """Bind the device to a serial number."""
        self.sn = sn

    @classmethod
    def matches(cls, sn: str, quota: Mapping[str, Any]) -> bool:
        """Return True if this class handles the given device.

        Default behaviour matches on the serial-number prefix; subclasses may
        override to inspect quota fields.
        """
        return any(sn.startswith(prefix) for prefix in cls.sn_prefixes)

    @property
    def model_name(self) -> str:
        """Return the model name shown in the device registry."""
        return self.model

    def firmware_version(self, quota: Mapping[str, Any]) -> str | None:
        """Return the firmware version for the device registry, if reported.

        Shown as the device's firmware on its Home Assistant device page. The
        default is None (unknown); devices whose quota carries a version
        override this.
        """
        return None

    def entity_descriptions(self, platform: Platform) -> list[_EcoFlowDescription]:
        """Return the entity descriptions for a platform (empty by default)."""
        return []

    def dynamic_entity_descriptions(
        self, platform: Platform, quota: Mapping[str, Any]
    ) -> list[_EcoFlowDescription]:
        """Return descriptions discovered from live ``quota`` (none by default).

        Unlike :meth:`entity_descriptions`, these depend on runtime data (e.g. a
        variable-length schedule) that may only arrive over MQTT after setup, so
        the platform adds them as the data appears rather than fixing them at
        setup time.
        """
        return []

    def system_values(
        self,
        quota: Mapping[str, Any],
        others: Sequence[tuple[EcoFlowDevice, Mapping[str, Any]]],
    ) -> dict[str, Any]:
        """Derived quota values that need the account's other devices.

        Called by the coordinator after every update with the other devices and
        their quotas; the result is merged into this device's quota. Use it for
        multi-unit systems where one unit's value can only be checked against
        its peers. Keys should start with ``_`` so they never clash with fields
        the device reports. Return a key with ``None`` to clear it.
        """
        return {}

    # Name of the Home Assistant device that holds a multi-unit system's
    # entities (see ``system_group``).
    system_model: str = "EcoFlow system"

    def system_group(self, quota: Mapping[str, Any]) -> str | None:
        """Id of the multi-unit system this unit belongs to, or None.

        Units of the same class that report the same id form a system. A system
        of two or more units gets its own Home Assistant device with the
        entities from ``system_entity_descriptions``. Those entities read the
        quota of any online member, so they must only use values every member
        carries alike (computed in ``system_values``). Unlike entities on a
        unit, they keep their identity when the units swap roles.
        """
        return None

    def system_entity_descriptions(
        self, platform: Platform
    ) -> list[_EcoFlowDescription]:
        """Entity descriptions of this unit's system device (none by default)."""
        return []

    def has_http_only_entities(self) -> bool:
        """Whether any entity on any platform is marked ``http_only``.

        Used by the coordinator to decide if the device needs the slow HTTP
        refresh while MQTT is connected.
        """
        return any(
            desc.http_only
            for platform in (
                Platform.BUTTON,
                Platform.SENSOR,
                Platform.BINARY_SENSOR,
                Platform.SWITCH,
                Platform.NUMBER,
                Platform.SELECT,
                Platform.LIGHT,
            )
            for desc in self.entity_descriptions(platform)
        )

    def build_command(self, command: dict[str, Any]) -> dict[str, Any]:
        """Map a ``command_fn`` result into the on-the-wire command payload.

        The default is identity: a device's ``command_fn`` returns the full
        command body (e.g. the legacy ``{"moduleType": .., "operateType": ..,
        "params": {..}}`` shape), and the coordinator adds ``sn``/``id``/
        ``version``. Devices that use a fixed routing envelope (e.g. Stream)
        override this to wrap the returned ``params``.
        """
        return command

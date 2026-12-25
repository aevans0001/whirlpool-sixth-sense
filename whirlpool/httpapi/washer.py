import logging
from dataclasses import dataclass, field
from typing import override

from ..washer import MachineState
from ..washer import Washer as BaseWasher
from .appliance import Appliance
from .capabilities import WasherCapabilityProfile

LOGGER = logging.getLogger(__name__)

ATTR_CYCLE_STATUS_SENSING = "WashCavity_CycleStatusSensing"
ATTR_CYCLE_STATUS_FILLING = "WashCavity_CycleStatusFilling"
ATTR_CYCLE_STATUS_SOAKING = "WashCavity_CycleStatusSoaking"
ATTR_CYCLE_STATUS_WASHING = "WashCavity_CycleStatusWashing"
ATTR_CYCLE_STATUS_RINSING = "WashCavity_CycleStatusRinsing"
ATTR_CYCLE_STATUS_SPINNING = "WashCavity_CycleStatusSpinning"
ATTR_CYCLE_STATUS_MACHINE_STATE = "Cavity_CycleStatusMachineState"
ATTR_CYCLE_STATUS_TIME_REMAINING = "Cavity_TimeStatusEstTimeRemaining"

ATTR_DISPENSE_1_LEVEL = "WashCavity_OpStatusBulkDispense1Level"
ATTR_DISPENSE_2_LEVEL = "WashCavity_OpStatusBulkDispense2Level"
ATTR_DOOR_OPEN = "Cavity_OpStatusDoorOpen"
ATTR_REMOTE_CONTROL_ENABLE = "XCat_RemoteSetRemoteControlEnable"

ATTR_CYCLE_SELECT = "WashCavity_CycleSetCycleSelect"
ATTR_TEMPERATURE = "WashCavity_CycleSetTemperature"
ATTR_SPIN_SPEED = "WashCavity_CycleSetSpinSpeed"
ATTR_SOIL_LEVEL = "WashCavity_CycleSetSoilLevel"
ATTR_EXTRA_RINSE = "WashCavity_CycleSetExtraRinseSelect"
ATTR_PRESOAK = "WashCavity_CycleSetPresoakTimed"
ATTR_CHANGE_STATUS_TEMPERATURE = "WashCavity_ChangeStatusTemperature"
ATTR_CHANGE_STATUS_SPIN_SPEED = "WashCavity_ChangeStatusSpinSpeed"
ATTR_CHANGE_STATUS_SOIL_LEVEL = "WashCavity_ChangeStatusSoilLevel"
ATTR_CHANGE_STATUS_EXTRA_RINSE = "WashCavity_ChangeStatusExtraRinse"
ATTR_CHANGE_STATUS_PRESOAK = "WashCavity_ChangeStatusPresoakTimed"

WASH_TEMPERATURE_VALUES: dict[str, int] = {
    "cold": 0,
    "cool": 1,
    "warm": 2,
    "hot": 3,
    "extra_hot": 4,
}
WASH_TEMPERATURE_REVERSE = {v: k for k, v in WASH_TEMPERATURE_VALUES.items()}

WASH_SPIN_SPEED_VALUES: dict[str, int] = {
    "off": 0,
    "low": 2,
    "medium": 3,
    "high": 4,
    "extra_high": 5,
}
WASH_SPIN_SPEED_REVERSE = {v: k for k, v in WASH_SPIN_SPEED_VALUES.items()}

WASH_SOIL_LEVEL_VALUES: dict[str, int] = {
    "light": 0,
    "normal": 1,
    "heavy": 2,
}
WASH_SOIL_LEVEL_REVERSE = {v: k for k, v in WASH_SOIL_LEVEL_VALUES.items()}

WASH_EXTRA_RINSE_VALUES: dict[str, int] = {"off": 0, "on": 1}
WASH_EXTRA_RINSE_REVERSE = {v: k for k, v in WASH_EXTRA_RINSE_VALUES.items()}

# Presoak is a DDM "List" attribute, not a range: only these four wire values
# (seconds) appear in any per-cycle Required block. Anything else is rejected.
WASH_PRESOAK_VALUES: dict[str, int] = {
    "off": 0,
    "30_min": 1800,
    "1_hour": 3600,
    "8_hour": 28800,
}
WASH_PRESOAK_REVERSE = {v: k for k, v in WASH_PRESOAK_VALUES.items()}

# ---------------------------------------------------------------------------
# Per-cycle capability table
# ---------------------------------------------------------------------------
# Machine-extracted from the WFW9620HBK3 DDM response at
# personality.capability[0].Capability.WashCavity.CapabilityData - one entry per
# WashCavity_CycleSetCycleSelect enum value. An attribute that appears in a
# cycle's Required (or Optional) block is available for that cycle; an attribute
# absent from the entry entirely is NOT available for that cycle.
#
# Only three shapes occur across all 38 cycles, which is why the table below can
# share frozensets rather than repeating literals:
#   Temperature  {0,1,2,3,4} everywhere EXCEPT the five Sanitize cycles, which
#                are locked to {4} (ExtraHot).
#   SpinSpeed    {0,3,4,5} (no Low) for the five Regular-family cycles
#                1/2/3/4/18; {0,2,3,4,5} for every other cycle that has spin.
#   SoilLevel    {0,1,2} for every cycle that has soil at all.
#
# IMPORTANT (evidence note): the DDM restricts the temperature ENUMERATION only
# for Sanitize. For every other cycle it lists all five temperatures and varies
# only the Default. Per-cycle temperature *caps* (for example "Quick is capped
# at Warm", or "Cold Wash is Cold-only") are NOT present in this DDM response
# and are deliberately NOT enforced here - enforcing them would block values the
# appliance's own capability data declares legal.
_TEMPERATURES_ALL = frozenset({0, 1, 2, 3, 4})
_TEMPERATURES_SANITIZE = frozenset({4})
_SPIN_SPEEDS_ALL = frozenset({0, 2, 3, 4, 5})
_SPIN_SPEEDS_NO_LOW = frozenset({0, 3, 4, 5})
_SOIL_LEVELS_ALL = frozenset({0, 1, 2})
_NO_VALUES: frozenset[int] = frozenset()


@dataclass(frozen=True)
class CycleCapability:
    """Which options the DDM declares available for one cycle.

    An empty value set, or a False flag, means the option does not exist for
    that cycle at all and must not be written while it is selected.

    The default_* fields record the DDM-proven initialization value for each
    option (the value the official Whirlpool app writes when selecting this
    cycle). None means the attribute is absent from this cycle's DDM
    CapabilityData and must not be included in the initialization payload.
    All default values are LEVEL B (static DDM-proven); see phase5c_ddm_results.json.
    """

    temperatures: frozenset[int] = field(default=_NO_VALUES)
    spin_speeds: frozenset[int] = field(default=_NO_VALUES)
    soil_levels: frozenset[int] = field(default=_NO_VALUES)
    presoak: bool = False
    extra_rinse: bool = False
    fan_fresh: bool = False
    steam: bool = False
    delay_time: bool = False
    # DDM-proven initialization defaults. None = attribute absent for this cycle.
    default_temperature: int | None = None
    default_spin_speed: int | None = None
    default_soil_level: int | None = None
    default_presoak: int | None = None
    default_extra_rinse: int | None = None
    default_fan_fresh: int | None = None
    default_steam: int | None = None


def _wash_cycle_capability(
    temperatures: frozenset[int],
    spin_speeds: frozenset[int],
    *,
    presoak: bool = True,
    steam: bool = True,
    default_temperature: int | None = None,
    default_spin_speed: int | None = None,
    default_soil_level: int | None = None,
) -> CycleCapability:
    """Build a normal (non-utility) wash cycle capability entry.

    Every normal cycle in this DDM offers soil level, extra rinse, fan fresh
    and delay time, so only the parts that actually vary are parameters.

    The fixed-at-zero defaults (extra_rinse, fan_fresh, presoak when supported,
    steam when supported) are set automatically from the boolean capability flags,
    matching the DDM pattern: every cycle initializes these to 0 (off) when the
    attribute is present at all.
    """
    return CycleCapability(
        temperatures=temperatures,
        spin_speeds=spin_speeds,
        soil_levels=_SOIL_LEVELS_ALL,
        presoak=presoak,
        extra_rinse=True,
        fan_fresh=True,
        steam=steam,
        delay_time=True,
        default_temperature=default_temperature,
        default_spin_speed=default_spin_speed,
        default_soil_level=default_soil_level,
        default_presoak=0 if presoak else None,
        default_extra_rinse=0,
        default_fan_fresh=0,
        default_steam=0 if steam else None,
    )


CYCLE_CAPABILITIES: dict[int, CycleCapability] = {
    # WashCycleNone - nothing selected, no options apply. No initialization
    # defaults (no cycle to initialize).
    0: CycleCapability(),
    # Regular family: SpinSpeedLow absent from all five.
    # DDM defaults from the private model capability capture (LEVEL B).
    1: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_NO_LOW,
        default_temperature=2,
        default_spin_speed=5,
        default_soil_level=1,
    ),
    2: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_NO_LOW,
        default_temperature=3,
        default_spin_speed=5,
        default_soil_level=1,
    ),
    3: _wash_cycle_capability(
        _TEMPERATURES_SANITIZE,
        _SPIN_SPEEDS_NO_LOW,
        presoak=False,
        default_temperature=4,
        default_spin_speed=5,
        default_soil_level=0,
    ),
    4: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_NO_LOW,
        default_temperature=2,
        default_spin_speed=5,
        default_soil_level=0,
    ),
    18: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_NO_LOW,
        steam=False,
        default_temperature=0,
        default_spin_speed=5,
        default_soil_level=2,
    ),
    # Category base cycles.
    5: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=2,
        default_spin_speed=2,
        default_soil_level=1,
    ),
    10: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=2,
        default_spin_speed=4,
        default_soil_level=2,
    ),
    11: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=2,
        default_spin_speed=5,
        default_soil_level=2,
    ),
    16: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=0,
        default_spin_speed=2,
        default_soil_level=0,
    ),
    22: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=2,
        default_spin_speed=4,
        default_soil_level=1,
    ),
    24: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=2,
        default_spin_speed=4,
        default_soil_level=0,
    ),
    # Colors compound cycles.
    44: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        steam=False,
        default_temperature=0,
        default_spin_speed=4,
        default_soil_level=0,
    ),
    46: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=3,
        default_spin_speed=4,
        default_soil_level=0,
    ),
    47: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=2,
        default_spin_speed=4,
        default_soil_level=0,
    ),
    48: _wash_cycle_capability(
        _TEMPERATURES_SANITIZE,
        _SPIN_SPEEDS_ALL,
        presoak=False,
        default_temperature=4,
        default_spin_speed=5,
        default_soil_level=0,
    ),
    49: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=0,
        default_spin_speed=2,
        default_soil_level=0,
    ),
    # Bulky compound cycles (Bulky+Sanitize does not exist).
    50: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        steam=False,
        default_temperature=0,
        default_spin_speed=4,
        default_soil_level=1,
    ),
    52: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=3,
        default_spin_speed=4,
        default_soil_level=1,
    ),
    53: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=2,
        default_spin_speed=4,
        default_soil_level=0,
    ),
    54: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=0,
        default_spin_speed=2,
        default_soil_level=0,
    ),
    # Delicates compound cycles.
    65: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        steam=False,
        default_temperature=0,
        default_spin_speed=2,
        default_soil_level=1,
    ),
    67: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=3,
        default_spin_speed=2,
        default_soil_level=1,
    ),
    68: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=2,
        default_spin_speed=2,
        default_soil_level=0,
    ),
    69: _wash_cycle_capability(
        _TEMPERATURES_SANITIZE,
        _SPIN_SPEEDS_ALL,
        presoak=False,
        default_temperature=4,
        default_spin_speed=5,
        default_soil_level=0,
    ),
    70: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=0,
        default_spin_speed=2,
        default_soil_level=0,
    ),
    # Towels compound cycles.
    82: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        steam=False,
        default_temperature=0,
        default_spin_speed=5,
        default_soil_level=2,
    ),
    84: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=3,
        default_spin_speed=5,
        default_soil_level=2,
    ),
    85: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=2,
        default_spin_speed=5,
        default_soil_level=0,
    ),
    86: _wash_cycle_capability(
        _TEMPERATURES_SANITIZE,
        _SPIN_SPEEDS_ALL,
        presoak=False,
        default_temperature=4,
        default_spin_speed=5,
        default_soil_level=0,
    ),
    87: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=0,
        default_spin_speed=2,
        default_soil_level=0,
    ),
    # Whites compound cycles.
    88: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        steam=False,
        default_temperature=0,
        default_spin_speed=4,
        default_soil_level=2,
    ),
    90: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=3,
        default_spin_speed=4,
        default_soil_level=2,
    ),
    91: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=2,
        default_spin_speed=4,
        default_soil_level=0,
    ),
    92: _wash_cycle_capability(
        _TEMPERATURES_SANITIZE,
        _SPIN_SPEEDS_ALL,
        presoak=False,
        default_temperature=4,
        default_spin_speed=5,
        default_soil_level=0,
    ),
    93: _wash_cycle_capability(
        _TEMPERATURES_ALL,
        _SPIN_SPEEDS_ALL,
        default_temperature=0,
        default_spin_speed=2,
        default_soil_level=0,
    ),
    # Utility cycles. Drain & Spin keeps spin / extra rinse / fan fresh only.
    # DDM default: SpinSpeed=5(ExtraHigh), ExtraRinse=0, FresheningSelect=0.
    # Temperature, SoilLevel, Presoak and Steam are absent from this cycle's
    # CapabilityData entirely and must not be written.
    8: CycleCapability(
        spin_speeds=_SPIN_SPEEDS_ALL,
        extra_rinse=True,
        fan_fresh=True,
        delay_time=True,
        default_spin_speed=5,
        default_extra_rinse=0,
        default_fan_fresh=0,
    ),
    # Clean Washer with affresh declares no per-cycle options at all beyond an
    # optional delay. Nothing else may be written while it is selected, and the
    # DDM rule engine additionally excludes it from the Modify command (W6).
    # No initialization defaults: no option attributes exist for this cycle.
    20: CycleCapability(delay_time=True),
}

# The per-cycle capability table, the option enums above and the utility cycle
# values are all taken from one model's DDM. Other washer models in this
# library use different cycle numbering and different enum values (the bundled
# WTW8127LW1 test fixture, for example, reports Temperature=5, which is not
# even a legal value on WFW9620HBK3), so every control built on this table is
# model-gated exactly like Fan Fresh and Steam already are. Other models keep
# their existing behaviour untouched and simply do not expose these controls
# until their own DDM has been captured.
CYCLE_OPTIONS_SUPPORTED_MODEL = "WFW9620HBK3"

ATTRVAL_MACHINE_STATE_STANDBY = "0"
ATTRVAL_MACHINE_STATE_SETTING = "1"
ATTRVAL_MACHINE_STATE_DELAY_COUNT_DOWN_MODE = "2"
ATTRVAL_MACHINE_STATE_DELAY_PAUSE = "3"
ATTRVAL_MACHINE_STATE_SMART_DELAY = "4"
ATTRVAL_MACHINE_STATE_SMART_GRID_PAUSE = "5"
ATTRVAL_MACHINE_STATE_PAUSE = "6"
ATTRVAL_MACHINE_STATE_RUNNING_MAIN_CYCLE = "7"
ATTRVAL_MACHINE_STATE_RUNNING_POST_CYCLE = "8"
ATTRVAL_MACHINE_STATE_EXCEPTIONS = "9"
ATTRVAL_MACHINE_STATE_COMPLETE = "10"
ATTRVAL_MACHINE_STATE_POWER_FAILURE = "11"
ATTRVAL_MACHINE_STATE_SERVICE_DIAGNOSTIC = "12"
ATTRVAL_MACHINE_STATE_FACTORY_DIAGNOSTIC = "13"
ATTRVAL_MACHINE_STATE_LIFE_TEST = "14"
ATTRVAL_MACHINE_STATE_CUSTOMER_FOCUS_MODE = "15"
ATTRVAL_MACHINE_STATE_DEMO_MODE = "16"
ATTRVAL_MACHINE_STATE_HARD_STOP_OR_ERROR = "17"
ATTRVAL_MACHINE_STATE_SYSTEM_INIT = "18"

MACHINE_STATE_MAP = {
    ATTRVAL_MACHINE_STATE_STANDBY: MachineState.Standby,
    ATTRVAL_MACHINE_STATE_SETTING: MachineState.Setting,
    ATTRVAL_MACHINE_STATE_DELAY_COUNT_DOWN_MODE: MachineState.DelayCountdownMode,
    ATTRVAL_MACHINE_STATE_DELAY_PAUSE: MachineState.DelayPause,
    ATTRVAL_MACHINE_STATE_SMART_DELAY: MachineState.SmartDelay,
    ATTRVAL_MACHINE_STATE_SMART_GRID_PAUSE: MachineState.SmartGridPause,
    ATTRVAL_MACHINE_STATE_PAUSE: MachineState.Pause,
    ATTRVAL_MACHINE_STATE_RUNNING_MAIN_CYCLE: MachineState.RunningMainCycle,
    ATTRVAL_MACHINE_STATE_RUNNING_POST_CYCLE: MachineState.RunningPostCycle,
    ATTRVAL_MACHINE_STATE_EXCEPTIONS: MachineState.Exceptions,
    ATTRVAL_MACHINE_STATE_COMPLETE: MachineState.Complete,
    ATTRVAL_MACHINE_STATE_POWER_FAILURE: MachineState.PowerFailure,
    ATTRVAL_MACHINE_STATE_SERVICE_DIAGNOSTIC: MachineState.ServiceDiagnostic,
    ATTRVAL_MACHINE_STATE_FACTORY_DIAGNOSTIC: MachineState.FactoryDiagnostic,
    ATTRVAL_MACHINE_STATE_LIFE_TEST: MachineState.LifeTest,
    ATTRVAL_MACHINE_STATE_CUSTOMER_FOCUS_MODE: MachineState.CustomerFocusMode,
    ATTRVAL_MACHINE_STATE_DEMO_MODE: MachineState.DemoMode,
    ATTRVAL_MACHINE_STATE_HARD_STOP_OR_ERROR: MachineState.HardStopOrError,
    ATTRVAL_MACHINE_STATE_SYSTEM_INIT: MachineState.SystemInit,
}


class Washer(BaseWasher, Appliance[WasherCapabilityProfile]):
    @override
    def get_machine_state(self) -> MachineState | None:
        state_raw = self._get_attribute(ATTR_CYCLE_STATUS_MACHINE_STATE)
        if state_raw is None:
            return None
        return MACHINE_STATE_MAP.get(state_raw, None)

    @override
    def get_cycle_status_sensing(self) -> bool | None:
        return self.attr_value_to_bool(self._get_attribute(ATTR_CYCLE_STATUS_SENSING))

    @override
    def get_cycle_status_filling(self) -> bool | None:
        return self.attr_value_to_bool(self._get_attribute(ATTR_CYCLE_STATUS_FILLING))

    @override
    def get_cycle_status_soaking(self) -> bool | None:
        return self.attr_value_to_bool(self._get_attribute(ATTR_CYCLE_STATUS_SOAKING))

    @override
    def get_cycle_status_washing(self) -> bool | None:
        return self.attr_value_to_bool(self._get_attribute(ATTR_CYCLE_STATUS_WASHING))

    @override
    def get_cycle_status_rinsing(self) -> bool | None:
        return self.attr_value_to_bool(self._get_attribute(ATTR_CYCLE_STATUS_RINSING))

    @override
    def get_cycle_status_spinning(self) -> bool | None:
        return self.attr_value_to_bool(self._get_attribute(ATTR_CYCLE_STATUS_SPINNING))

    @override
    def get_dispense_1_level(self) -> int | None:
        return self._get_int_attribute(ATTR_DISPENSE_1_LEVEL)

    @override
    def get_dispense_2_level(self) -> int | None:
        return self._get_int_attribute(ATTR_DISPENSE_2_LEVEL)

    @override
    def get_door_open(self) -> bool | None:
        return self.attr_value_to_bool(self._get_attribute(ATTR_DOOR_OPEN))

    @override
    def get_time_remaining(self) -> int | None:
        return self._get_int_attribute(ATTR_CYCLE_STATUS_TIME_REMAINING)

    @override
    def get_remote_control_enabled(self) -> bool | None:
        return self.attr_value_to_bool(self._get_attribute(ATTR_REMOTE_CONTROL_ENABLE))

    def get_cycle_select(self) -> int | None:
        """Return the raw WashCavity_CycleSetCycleSelect wire value."""
        return self._get_int_attribute(ATTR_CYCLE_SELECT)

    @override
    def is_cycle_options_model_supported(self) -> bool:
        """Return whether the per-cycle option table applies to this model."""
        return self.appliance_info.model_number == CYCLE_OPTIONS_SUPPORTED_MODEL

    def get_cycle_capability(self) -> CycleCapability | None:
        """Return the DDM capability entry for the currently selected cycle.

        Returns None when the model is not the one this table was captured
        from, when no data has been fetched yet, or when the appliance reports
        a cycle value that is not in the captured DDM enum. Callers treat None
        as "unknown", not as "nothing is allowed": an unknown cycle must not
        invent restrictions that there is no evidence for.
        """
        if not self.is_cycle_options_model_supported():
            return None
        raw = self.get_cycle_select()
        return None if raw is None else CYCLE_CAPABILITIES.get(raw)

    @override
    def temperature_changeable(self) -> bool | None:
        """Return the appliance-reported temperature changeability flag."""
        return self.attr_value_to_bool(
            self._get_attribute(ATTR_CHANGE_STATUS_TEMPERATURE)
        )

    @override
    def spin_speed_changeable(self) -> bool | None:
        """Return the appliance-reported spin speed changeability flag."""
        return self.attr_value_to_bool(
            self._get_attribute(ATTR_CHANGE_STATUS_SPIN_SPEED)
        )

    @override
    def soil_level_changeable(self) -> bool | None:
        """Return the appliance-reported soil level changeability flag."""
        return self.attr_value_to_bool(
            self._get_attribute(ATTR_CHANGE_STATUS_SOIL_LEVEL)
        )

    @override
    def extra_rinse_changeable(self) -> bool | None:
        """Return the appliance-reported extra rinse changeability flag."""
        return self.attr_value_to_bool(
            self._get_attribute(ATTR_CHANGE_STATUS_EXTRA_RINSE)
        )

    @override
    def presoak_changeable(self) -> bool | None:
        """Return the appliance-reported presoak changeability flag."""
        return self.attr_value_to_bool(self._get_attribute(ATTR_CHANGE_STATUS_PRESOAK))

    # ------------------------------------------------------------------
    # Model-level support for the per-cycle option controls
    # ------------------------------------------------------------------

    def _supports_option(self, attribute: str, change_attribute: str) -> bool:
        return (
            self.is_cycle_options_model_supported()
            and self.has_attribute(attribute)
            and self.has_attribute(change_attribute)
        )

    @override
    def supports_temperature(self) -> bool:
        """Return whether this appliance exposes the temperature control."""
        return self._supports_option(ATTR_TEMPERATURE, ATTR_CHANGE_STATUS_TEMPERATURE)

    @override
    def supports_spin_speed(self) -> bool:
        """Return whether this appliance exposes the spin speed control."""
        return self._supports_option(ATTR_SPIN_SPEED, ATTR_CHANGE_STATUS_SPIN_SPEED)

    @override
    def supports_soil_level(self) -> bool:
        """Return whether this appliance exposes the soil level control."""
        return self._supports_option(ATTR_SOIL_LEVEL, ATTR_CHANGE_STATUS_SOIL_LEVEL)

    @override
    def supports_extra_rinse(self) -> bool:
        """Return whether this appliance exposes the extra rinse control."""
        return self._supports_option(ATTR_EXTRA_RINSE, ATTR_CHANGE_STATUS_EXTRA_RINSE)

    @override
    def supports_presoak(self) -> bool:
        """Return whether this appliance exposes the presoak control."""
        return self._supports_option(ATTR_PRESOAK, ATTR_CHANGE_STATUS_PRESOAK)

    def _cycle_allows(self, name: str) -> bool:
        capability = self.get_cycle_capability()
        if capability is None:
            return True
        value = getattr(capability, name)
        return bool(value)

    @override
    def cycle_supports_temperature(self) -> bool:
        """Return whether the selected cycle offers a temperature setting."""
        return self._cycle_allows("temperatures")

    @override
    def cycle_supports_spin_speed(self) -> bool:
        """Return whether the selected cycle offers a spin speed setting."""
        return self._cycle_allows("spin_speeds")

    @override
    def cycle_supports_soil_level(self) -> bool:
        """Return whether the selected cycle offers a soil level setting."""
        return self._cycle_allows("soil_levels")

    @override
    def cycle_supports_extra_rinse(self) -> bool:
        """Return whether the selected cycle offers extra rinse."""
        return self._cycle_allows("extra_rinse")

    @override
    def cycle_supports_presoak(self) -> bool:
        """Return whether the selected cycle offers presoak."""
        return self._cycle_allows("presoak")

    @staticmethod
    def _allowed_keys(
        values: dict[str, int], allowed: frozenset[int] | None
    ) -> list[str]:
        if allowed is None:
            return list(values)
        return [key for key, value in values.items() if value in allowed]

    @override
    def get_supported_temperatures(self) -> list[str]:
        """Return the temperature option keys legal for the selected cycle."""
        capability = self.get_cycle_capability()
        allowed = None if capability is None else capability.temperatures
        return self._allowed_keys(WASH_TEMPERATURE_VALUES, allowed)

    @override
    def get_supported_spin_speeds(self) -> list[str]:
        """Return the spin speed option keys legal for the selected cycle."""
        capability = self.get_cycle_capability()
        allowed = None if capability is None else capability.spin_speeds
        return self._allowed_keys(WASH_SPIN_SPEED_VALUES, allowed)

    @override
    def get_supported_soil_levels(self) -> list[str]:
        """Return the soil level option keys legal for the selected cycle."""
        capability = self.get_cycle_capability()
        allowed = None if capability is None else capability.soil_levels
        return self._allowed_keys(WASH_SOIL_LEVEL_VALUES, allowed)

    @override
    def get_supported_extra_rinse_options(self) -> list[str]:
        """Return the extra rinse option keys legal for the selected cycle."""
        return (
            []
            if not self.cycle_supports_extra_rinse()
            else list(WASH_EXTRA_RINSE_VALUES)
        )

    @override
    def get_supported_presoak_options(self) -> list[str]:
        """Return the presoak option keys legal for the selected cycle."""
        return [] if not self.cycle_supports_presoak() else list(WASH_PRESOAK_VALUES)

    # ------------------------------------------------------------------
    # Per-cycle option getters
    # ------------------------------------------------------------------

    @override
    def get_temperature(self) -> str | None:
        """Return the current wash temperature option key."""
        raw = self._get_int_attribute(ATTR_TEMPERATURE)
        return None if raw is None else WASH_TEMPERATURE_REVERSE.get(raw)

    @override
    def get_spin_speed(self) -> str | None:
        """Return the current spin speed option key."""
        raw = self._get_int_attribute(ATTR_SPIN_SPEED)
        return None if raw is None else WASH_SPIN_SPEED_REVERSE.get(raw)

    @override
    def get_soil_level(self) -> str | None:
        """Return the current soil level option key."""
        raw = self._get_int_attribute(ATTR_SOIL_LEVEL)
        return None if raw is None else WASH_SOIL_LEVEL_REVERSE.get(raw)

    @override
    def get_extra_rinse(self) -> str | None:
        """Return the current extra rinse option key."""
        raw = self._get_int_attribute(ATTR_EXTRA_RINSE)
        return None if raw is None else WASH_EXTRA_RINSE_REVERSE.get(raw)

    @override
    def get_presoak(self) -> str | None:
        """Return the current presoak option key."""
        raw = self._get_int_attribute(ATTR_PRESOAK)
        return None if raw is None else WASH_PRESOAK_REVERSE.get(raw)

    async def _set_cycle_option(
        self,
        label: str,
        option: str,
        values: dict[str, int],
        attribute: str,
        supported: bool,
        cycle_supported: bool,
        allowed: frozenset[int] | None,
        changeable: bool | None,
    ) -> bool:
        if option not in values:
            raise ValueError(f"Unknown {label} option: {option!r}")
        if not supported:
            return False
        if not cycle_supported:
            raise ValueError(
                f"{label} is not available on the currently selected cycle"
            )
        value = values[option]
        if allowed is not None and value not in allowed:
            raise ValueError(
                f"{label} {option!r} is not valid for the currently selected cycle"
            )
        if changeable is not True:
            return False
        return await self.send_attributes({attribute: str(value)})

    @override
    async def set_temperature(self, option: str) -> bool:
        """Set the wash temperature (cold/cool/warm/hot/extra_hot)."""
        capability = self.get_cycle_capability()
        return await self._set_cycle_option(
            "temperature",
            option,
            WASH_TEMPERATURE_VALUES,
            ATTR_TEMPERATURE,
            self.supports_temperature(),
            self.cycle_supports_temperature(),
            None if capability is None else capability.temperatures,
            self.temperature_changeable(),
        )

    @override
    async def set_spin_speed(self, option: str) -> bool:
        """Set the spin speed (off/low/medium/high/extra_high)."""
        capability = self.get_cycle_capability()
        return await self._set_cycle_option(
            "spin speed",
            option,
            WASH_SPIN_SPEED_VALUES,
            ATTR_SPIN_SPEED,
            self.supports_spin_speed(),
            self.cycle_supports_spin_speed(),
            None if capability is None else capability.spin_speeds,
            self.spin_speed_changeable(),
        )

    @override
    async def set_soil_level(self, option: str) -> bool:
        """Set the soil level (light/normal/heavy)."""
        capability = self.get_cycle_capability()
        return await self._set_cycle_option(
            "soil level",
            option,
            WASH_SOIL_LEVEL_VALUES,
            ATTR_SOIL_LEVEL,
            self.supports_soil_level(),
            self.cycle_supports_soil_level(),
            None if capability is None else capability.soil_levels,
            self.soil_level_changeable(),
        )

    @override
    async def set_extra_rinse(self, option: str) -> bool:
        """Set extra rinse (off/on)."""
        return await self._set_cycle_option(
            "extra rinse",
            option,
            WASH_EXTRA_RINSE_VALUES,
            ATTR_EXTRA_RINSE,
            self.supports_extra_rinse(),
            self.cycle_supports_extra_rinse(),
            None,
            self.extra_rinse_changeable(),
        )

    @override
    async def set_presoak(self, option: str | int) -> bool:
        """Set the presoak timer.

        Accepts either an option key ('off', '30_min', '1_hour', '8_hour') or
        the raw wire value in seconds. The DDM declares presoak as a fixed
        four-value List, not a range, so any other number of seconds - 900,
        for example - is rejected rather than rounded or passed through.

        A raw value is normalised to its option key here, before the shared
        cycle-option helper is called, so that helper keeps a single, precise
        `option: str` parameter rather than having to accept the union and
        re-derive the key itself.

        bool is rejected explicitly. Python treats bool as a subclass of int,
        so without this guard set_presoak(False) would silently resolve to the
        0-second key ('off') through the reverse lookup, which is not a value
        this method is documented to accept.
        """
        key: str
        if isinstance(option, bool):
            raise ValueError(f"Unknown presoak option: {option!r}")
        if isinstance(option, int):
            resolved = WASH_PRESOAK_REVERSE.get(option)
            if resolved is None:
                raise ValueError(f"Unknown presoak option: {option!r}")
            key = resolved
        else:
            key = option
        return await self._set_cycle_option(
            "presoak",
            key,
            WASH_PRESOAK_VALUES,
            ATTR_PRESOAK,
            self.supports_presoak(),
            self.cycle_supports_presoak(),
            None,
            self.presoak_changeable(),
        )

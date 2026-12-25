from abc import ABC, abstractmethod
from enum import Enum

from .appliance import Appliance


class MachineState(Enum):
    Standby = 0
    Setting = 1
    DelayCountdownMode = 2
    DelayPause = 3
    SmartDelay = 4
    SmartGridPause = 5
    Pause = 6
    RunningMainCycle = 7
    RunningPostCycle = 8
    Exceptions = 9
    Complete = 10
    PowerFailure = 11
    ServiceDiagnostic = 12
    FactoryDiagnostic = 13
    LifeTest = 14
    CustomerFocusMode = 15
    DemoMode = 16
    HardStopOrError = 17
    SystemInit = 18


class Washer(Appliance, ABC):
    @abstractmethod
    def get_machine_state(self) -> MachineState | None:
        pass

    @abstractmethod
    def get_cycle_status_sensing(self) -> bool | None:
        pass

    @abstractmethod
    def get_cycle_status_filling(self) -> bool | None:
        pass

    @abstractmethod
    def get_cycle_status_soaking(self) -> bool | None:
        pass

    @abstractmethod
    def get_cycle_status_washing(self) -> bool | None:
        pass

    @abstractmethod
    def get_cycle_status_rinsing(self) -> bool | None:
        pass

    @abstractmethod
    def get_cycle_status_spinning(self) -> bool | None:
        pass

    @abstractmethod
    def get_dispense_1_level(self) -> int | None:
        pass

    def supports_dispense_level(self) -> bool:
        """Return whether ``get_dispense_1_level()`` is implemented.

        When this is ``False``, ``get_dispense_1_level()`` raises
        ``NotImplementedError``, so callers can skip the dispense level.
        """
        return True

    @abstractmethod
    def get_door_open(self) -> bool | None:
        pass

    @abstractmethod
    def get_time_remaining(self) -> int | None:
        pass

    def get_cycle_time_complete(self) -> int | None:
        """Return the Unix time (s) at which the running cycle is predicted to end.

        ``None`` when no cycle is running or the backend does not report it.
        """
        return None

    @abstractmethod
    def get_remote_control_enabled(self) -> bool | None:
        pass

    @abstractmethod
    def get_dispense_2_level(self) -> int | None:
        pass

    def is_cycle_options_model_supported(self) -> bool:
        return False

    def temperature_changeable(self) -> bool | None:
        return None

    def spin_speed_changeable(self) -> bool | None:
        return None

    def soil_level_changeable(self) -> bool | None:
        return None

    def extra_rinse_changeable(self) -> bool | None:
        return None

    def presoak_changeable(self) -> bool | None:
        return None

    def supports_temperature(self) -> bool:
        return False

    def supports_spin_speed(self) -> bool:
        return False

    def supports_soil_level(self) -> bool:
        return False

    def supports_extra_rinse(self) -> bool:
        return False

    def supports_presoak(self) -> bool:
        return False

    def cycle_supports_temperature(self) -> bool:
        return False

    def cycle_supports_spin_speed(self) -> bool:
        return False

    def cycle_supports_soil_level(self) -> bool:
        return False

    def cycle_supports_extra_rinse(self) -> bool:
        return False

    def cycle_supports_presoak(self) -> bool:
        return False

    def get_supported_temperatures(self) -> list[str]:
        return []

    def get_supported_spin_speeds(self) -> list[str]:
        return []

    def get_supported_soil_levels(self) -> list[str]:
        return []

    def get_supported_extra_rinse_options(self) -> list[str]:
        return []

    def get_supported_presoak_options(self) -> list[str]:
        return []

    def get_temperature(self) -> str | None:
        return None

    def get_spin_speed(self) -> str | None:
        return None

    def get_soil_level(self) -> str | None:
        return None

    def get_extra_rinse(self) -> str | None:
        return None

    def get_presoak(self) -> str | None:
        return None

    async def set_temperature(self, option: str) -> bool:
        return False

    async def set_spin_speed(self, option: str) -> bool:
        return False

    async def set_soil_level(self, option: str) -> bool:
        return False

    async def set_extra_rinse(self, option: str) -> bool:
        return False

    async def set_presoak(self, option: str | int) -> bool:
        return False

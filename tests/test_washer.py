from unittest.mock import AsyncMock

import pytest

from whirlpool.appliancesmanager import AppliancesManager
from whirlpool.httpapi.washer import Washer
from whirlpool.washer import MachineState


async def test_attributes(appliances_manager: AppliancesManager):
    washer = appliances_manager.washers[0]

    assert washer.get_machine_state() == MachineState.Standby
    assert washer.get_cycle_status_sensing() is False
    assert washer.get_cycle_status_filling() is False
    assert washer.get_cycle_status_soaking() is False
    assert washer.get_cycle_status_washing() is False
    assert washer.get_cycle_status_rinsing() is False
    assert washer.get_cycle_status_spinning() is False
    assert washer.get_dispense_1_level() == 4
    assert washer.get_dispense_2_level() is None
    assert washer.get_door_open() is True
    assert washer.get_time_remaining() == 4080


async def test_remote_control_enabled(appliances_manager: AppliancesManager):
    washer = appliances_manager.washers[0]
    assert washer.get_remote_control_enabled() is False

    raw_data = washer.get_raw_data()
    assert raw_data is not None
    raw_data["attributes"].pop("XCat_RemoteSetRemoteControlEnable")
    assert washer.get_remote_control_enabled() is None


async def test_secondary_dispenser_level(appliances_manager: AppliancesManager):
    washer = appliances_manager.washers[0]
    assert isinstance(washer, Washer)
    assert washer.get_dispense_2_level() is None
    assert washer.get_dispense_1_level() == 4

    raw_data = washer.get_raw_data()
    assert raw_data is not None
    raw_data["attributes"]["WashCavity_OpStatusBulkDispense2Level"] = {
        "value": "0",
        "updateTime": 0,
    }
    washer.update_attributes({"WashCavity_OpStatusBulkDispense2Level": 7}, 1)

    assert washer.get_dispense_2_level() == 7
    assert washer.get_dispense_1_level() == 4


async def test_supports_dispense_level(appliances_manager: AppliancesManager):
    assert appliances_manager.washers[0].supports_dispense_level() is True


@pytest.fixture
def option_washer(appliances_manager: AppliancesManager, monkeypatch: pytest.MonkeyPatch):
    washer = appliances_manager.washers[0]
    assert isinstance(washer, Washer)
    monkeypatch.setattr(Washer, "is_cycle_options_model_supported", lambda self: True)
    raw = washer.get_raw_data()
    assert raw is not None
    for attribute, value in {
        "WashCavity_CycleSetCycleSelect": "5",
        "WashCavity_CycleSetTemperature": "2",
        "WashCavity_CycleSetSpinSpeed": "2",
        "WashCavity_CycleSetSoilLevel": "1",
        "WashCavity_CycleSetExtraRinseSelect": "0",
        "WashCavity_CycleSetPresoakTimed": "0",
        "WashCavity_ChangeStatusTemperature": "1",
        "WashCavity_ChangeStatusSpinSpeed": "1",
        "WashCavity_ChangeStatusSoilLevel": "1",
        "WashCavity_ChangeStatusExtraRinse": "1",
        "WashCavity_ChangeStatusPresoakTimed": "1",
    }.items():
        raw["attributes"][attribute] = {"value": value, "updateTime": 0}
    return washer


@pytest.mark.parametrize(
    ("name", "attribute", "option", "wire"),
    [
        ("temperature", "Temperature", "cold", 0),
        ("temperature", "Temperature", "cool", 1),
        ("temperature", "Temperature", "warm", 2),
        ("temperature", "Temperature", "hot", 3),
        ("temperature", "Temperature", "extra_hot", 4),
        ("spin_speed", "SpinSpeed", "off", 0),
        ("spin_speed", "SpinSpeed", "low", 2),
        ("spin_speed", "SpinSpeed", "medium", 3),
        ("spin_speed", "SpinSpeed", "high", 4),
        ("spin_speed", "SpinSpeed", "extra_high", 5),
        ("soil_level", "SoilLevel", "light", 0),
        ("soil_level", "SoilLevel", "normal", 1),
        ("soil_level", "SoilLevel", "heavy", 2),
        ("extra_rinse", "ExtraRinseSelect", "off", 0),
        ("extra_rinse", "ExtraRinseSelect", "on", 1),
        ("presoak", "PresoakTimed", "off", 0),
        ("presoak", "PresoakTimed", "30_min", 1800),
        ("presoak", "PresoakTimed", "1_hour", 3600),
        ("presoak", "PresoakTimed", "8_hour", 28800),
    ],
)
async def test_option_mapping(
    option_washer: Washer,
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    attribute: str,
    option: str,
    wire: int,
):
    send = AsyncMock(return_value=True)
    monkeypatch.setattr(option_washer, "send_attributes", send)
    key = f"WashCavity_CycleSet{attribute}"
    assert await getattr(option_washer, f"set_{name}")(option)
    send.assert_awaited_once_with({key: str(wire)})
    raw = option_washer.get_raw_data()
    assert raw is not None
    raw["attributes"][key] = {"value": str(wire), "updateTime": 0}
    assert getattr(option_washer, f"get_{name}")() == option


@pytest.mark.parametrize("option", [900, -1, True, False, "invalid"])
async def test_invalid_presoak(
    option_washer: Washer, monkeypatch: pytest.MonkeyPatch, option: str | int
):
    send = AsyncMock()
    monkeypatch.setattr(option_washer, "send_attributes", send)
    with pytest.raises(ValueError):
        await option_washer.set_presoak(option)
    send.assert_not_awaited()


@pytest.mark.parametrize("seconds", [0, 1800, 3600, 28800])
async def test_numeric_presoak(
    option_washer: Washer, monkeypatch: pytest.MonkeyPatch, seconds: int
):
    send = AsyncMock(return_value=True)
    monkeypatch.setattr(option_washer, "send_attributes", send)
    assert await option_washer.set_presoak(seconds)
    send.assert_awaited_once_with({"WashCavity_CycleSetPresoakTimed": str(seconds)})


@pytest.mark.parametrize("flag", ["0", None])
async def test_temperature_not_changeable(
    option_washer: Washer, monkeypatch: pytest.MonkeyPatch, flag: str | None
):
    send = AsyncMock()
    monkeypatch.setattr(option_washer, "send_attributes", send)
    raw = option_washer.get_raw_data()
    assert raw is not None
    key = "WashCavity_ChangeStatusTemperature"
    if flag is None:
        raw["attributes"].pop(key)
    else:
        raw["attributes"][key] = {"value": flag, "updateTime": 0}
    assert await option_washer.set_temperature("warm") is False
    send.assert_not_awaited()


@pytest.mark.parametrize(
    ("cycle", "name", "option"),
    [(3, "temperature", "cold"), (1, "spin_speed", "low"),
     (3, "presoak", "30_min"), (20, "extra_rinse", "on"),
     (8, "soil_level", "heavy")],
)
async def test_cycle_restrictions(
    option_washer: Washer,
    monkeypatch: pytest.MonkeyPatch,
    cycle: int,
    name: str,
    option: str,
):
    send = AsyncMock()
    monkeypatch.setattr(option_washer, "send_attributes", send)
    raw = option_washer.get_raw_data()
    assert raw is not None
    raw["attributes"]["WashCavity_CycleSetCycleSelect"] = {
        "value": str(cycle),
        "updateTime": 0,
    }
    with pytest.raises(ValueError):
        await getattr(option_washer, f"set_{name}")(option)
    send.assert_not_awaited()


async def test_unsupported_option_model(
    appliances_manager: AppliancesManager, monkeypatch: pytest.MonkeyPatch
):
    washer = appliances_manager.washers[0]
    send = AsyncMock()
    monkeypatch.setattr(washer, "send_attributes", send)
    assert not washer.is_cycle_options_model_supported()
    assert not washer.supports_temperature()
    assert await washer.set_temperature("warm") is False
    send.assert_not_awaited()

# tests/test_simulator.py
"""차량 시뮬레이터 단위 테스트"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from vehicle_simulator import VehicleSimulator, DrivingPhase
from can_signals import CAN_DATABASE, get_all_signal_names, get_signal_info


class TestCANSignals:
    """CAN 신호 정의 테스트"""

    def test_database_not_empty(self):
        assert len(CAN_DATABASE) > 0

    def test_all_messages_have_signals(self):
        for name, msg in CAN_DATABASE.items():
            assert len(msg.signals) > 0, f"{name} has no signals"

    def test_signal_ranges_valid(self):
        for msg in CAN_DATABASE.values():
            for sig in msg.signals:
                assert sig.min_val <= sig.max_val, \
                    f"{sig.name}: min ({sig.min_val}) > max ({sig.max_val})"

    def test_get_all_signal_names(self):
        names = get_all_signal_names()
        assert "vehicle_speed" in names
        assert "engine_rpm" in names
        assert "battery_soc" in names

    def test_get_signal_info(self):
        info = get_signal_info("vehicle_speed")
        assert info["unit"] == "km/h"
        assert info["range"] == [0, 260]

    def test_get_signal_info_not_found(self):
        info = get_signal_info("nonexistent_signal")
        assert info == {}


class TestVehicleSimulator:
    """차량 시뮬레이터 테스트"""

    def test_initial_state(self):
        sim = VehicleSimulator()
        assert sim.speed == 0.0
        assert sim.rpm == 800.0  # 공회전
        assert sim.phase == DrivingPhase.IDLE
        assert sim.gear == 0  # P

    def test_tick_returns_all_signals(self):
        sim = VehicleSimulator()
        signals = sim.tick(dt=0.1)

        expected_keys = [
            "engine_rpm", "engine_temp", "throttle_position",
            "vehicle_speed", "odometer", "battery_soc",
            "battery_voltage", "battery_temp", "brake_pressure",
            "abs_active", "steering_angle", "gear_position",
            "_phase", "_timestamp",
        ]
        for key in expected_keys:
            assert key in signals, f"Missing signal: {key}"

    def test_speed_within_range(self):
        sim = VehicleSimulator()
        for _ in range(500):
            signals = sim.tick(dt=0.1)
            assert 0 <= signals["vehicle_speed"] <= 260

    def test_rpm_within_range(self):
        sim = VehicleSimulator()
        for _ in range(500):
            signals = sim.tick(dt=0.1)
            assert 0 <= signals["engine_rpm"] <= 8000

    def test_battery_soc_within_range(self):
        sim = VehicleSimulator()
        for _ in range(500):
            signals = sim.tick(dt=0.1)
            assert 0 <= signals["battery_soc"] <= 100

    def test_phase_transitions(self):
        """시뮬레이션이 여러 단계를 거치는지 확인"""
        sim = VehicleSimulator()
        phases_seen = set()
        for _ in range(1000):
            signals = sim.tick(dt=0.1)
            phases_seen.add(signals["_phase"])
        # 최소 3개 이상의 단계를 거쳐야 함
        assert len(phases_seen) >= 3, f"Only saw phases: {phases_seen}"

    def test_odometer_increases(self):
        sim = VehicleSimulator()
        initial_odo = sim.odometer
        # 가속 단계까지 진행
        for _ in range(200):
            sim.tick(dt=0.1)
        assert sim.odometer >= initial_odo

    def test_engine_temp_increases(self):
        """엔진 온도가 시간이 지남에 따라 상승"""
        sim = VehicleSimulator()
        initial_temp = sim.engine_temp
        for _ in range(500):
            sim.tick(dt=0.1)
        assert sim.engine_temp > initial_temp

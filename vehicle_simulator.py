# vehicle_simulator.py
# 현실적인 주행 시나리오 기반 차량 CAN 신호 생성기
# 차량의 물리적 거동을 단순화하여 시뮬레이션

import math
import random
import time
from enum import Enum
from typing import Dict

from can_signals import CAN_DATABASE


class DrivingPhase(Enum):
    """주행 단계"""
    IDLE = "idle"             # 공회전
    ACCELERATING = "accel"    # 가속
    CRUISING = "cruise"       # 정속 주행
    DECELERATING = "decel"    # 감속
    BRAKING = "braking"       # 급제동
    STOPPED = "stopped"       # 정차


class VehicleSimulator:
    """
    차량 디지털 트윈 시뮬레이터
    - 주행 시나리오에 따라 CAN 신호를 현실적으로 생성
    - 신호 간 물리적 상관관계 반영 (속도↑ → RPM↑, 브레이크→감속 등)
    """

    def __init__(self):
        # ── 차량 상태 변수 ──
        self.speed = 0.0              # km/h
        self.rpm = 800.0              # 공회전 RPM
        self.engine_temp = 25.0       # 시동 직후 온도
        self.throttle = 0.0           # %
        self.brake_pressure = 0.0     # bar
        self.steering_angle = 0.0     # degree
        self.battery_soc = 85.0       # %
        self.battery_voltage = 380.0  # V
        self.battery_temp = 25.0      # °C
        self.gear = 0                 # P
        self.odometer = 15230.5       # km
        self.abs_active = 0

        # ── 시뮬레이션 상태 ──
        self.phase = DrivingPhase.IDLE
        self.phase_timer = 0.0        # 현재 단계 경과 시간 (초)
        self.phase_duration = 3.0     # 현재 단계 목표 시간
        self.target_speed = 0.0
        self.tick_count = 0
        self.elapsed_sec = 0.0

        # 엔진 워밍업
        self._target_engine_temp = 90.0

    def _next_phase(self):
        """주행 시나리오 자동 전이"""
        transitions = {
            DrivingPhase.IDLE: (DrivingPhase.ACCELERATING, 2.0, 60.0),
            DrivingPhase.ACCELERATING: (DrivingPhase.CRUISING, 8.0, None),
            DrivingPhase.CRUISING: (DrivingPhase.DECELERATING, 5.0, 30.0),
            DrivingPhase.DECELERATING: (DrivingPhase.ACCELERATING, 3.0, 80.0),
            DrivingPhase.BRAKING: (DrivingPhase.STOPPED, 3.0, 0.0),
            DrivingPhase.STOPPED: (DrivingPhase.ACCELERATING, 2.0, 50.0),
        }

        # 랜덤 이벤트: 가끔 급제동
        if self.phase == DrivingPhase.CRUISING and random.random() < 0.05:
            self.phase = DrivingPhase.BRAKING
            self.phase_timer = 0.0
            self.phase_duration = 2.0
            self.target_speed = 0.0
            return

        if self.phase in transitions:
            next_phase, duration, target = transitions[self.phase]
            self.phase = next_phase
            self.phase_timer = 0.0
            self.phase_duration = duration + random.uniform(-1.0, 1.0)
            if target is not None:
                self.target_speed = target + random.uniform(-10, 10)
                self.target_speed = max(0, self.target_speed)

        # 기어 자동 설정
        if self.phase in (DrivingPhase.IDLE, DrivingPhase.STOPPED):
            self.gear = 0  # P
        elif self.speed > 0 or self.phase == DrivingPhase.ACCELERATING:
            self.gear = 3  # D

    def tick(self, dt: float = 0.1) -> Dict[str, float]:
        """
        한 스텝 시뮬레이션 (dt초 경과)
        Returns: 현재 전체 CAN 신호값 딕셔너리
        """
        self.tick_count += 1
        self.phase_timer += dt
        self.elapsed_sec += dt

        # 단계 전이 체크
        if self.phase_timer >= self.phase_duration:
            self._next_phase()

        # ── 물리 시뮬레이션 ──
        self._update_dynamics(dt)
        self._update_engine_temp(dt)
        self._update_battery(dt)
        self._update_steering(dt)
        self._add_sensor_noise()

        # 주행거리 누적
        self.odometer += (self.speed / 3600.0) * dt

        return self._collect_signals()

    def _update_dynamics(self, dt: float):
        """속도/RPM/스로틀/브레이크 업데이트"""
        if self.phase == DrivingPhase.IDLE:
            self.speed = max(0, self.speed - 1.0 * dt)
            self.throttle = 0.0
            self.brake_pressure = 0.0
            self.rpm = 800.0

        elif self.phase == DrivingPhase.ACCELERATING:
            accel_rate = random.uniform(8, 15)  # km/h per sec
            self.speed = min(self.target_speed, self.speed + accel_rate * dt)
            self.throttle = min(100, 30 + (self.speed / self.target_speed) * 50) if self.target_speed > 0 else 30
            self.brake_pressure = 0.0

        elif self.phase == DrivingPhase.CRUISING:
            self.speed += random.uniform(-0.5, 0.5)  # 미세 변동
            self.speed = max(20, self.speed)
            self.throttle = 15 + random.uniform(-3, 3)
            self.brake_pressure = 0.0

        elif self.phase == DrivingPhase.DECELERATING:
            decel_rate = random.uniform(5, 10)
            self.speed = max(self.target_speed, self.speed - decel_rate * dt)
            self.throttle = max(0, self.throttle - 10 * dt)
            self.brake_pressure = random.uniform(10, 30)

        elif self.phase == DrivingPhase.BRAKING:
            self.speed = max(0, self.speed - 25 * dt)
            self.throttle = 0.0
            self.brake_pressure = random.uniform(80, 150)
            self.abs_active = 1 if self.speed > 10 else 0

        elif self.phase == DrivingPhase.STOPPED:
            self.speed = 0.0
            self.throttle = 0.0
            self.brake_pressure = random.uniform(5, 15)
            self.abs_active = 0

        # RPM 계산: 속도와 기어에 따른 대략적 모델
        if self.speed < 1:
            self.rpm = 800.0  # 공회전
        else:
            # 간단한 RPM = f(speed) 모델
            self.rpm = 800 + self.speed * 35 + self.throttle * 10
        self.rpm = max(0, min(8000, self.rpm))

    def _update_engine_temp(self, dt: float):
        """엔진 온도: 서서히 목표 온도로 수렴 + 부하에 따른 변동"""
        heat_from_load = self.rpm / 8000.0 * 5.0  # 부하에 의한 발열
        target = self._target_engine_temp + heat_from_load
        # 1차 지연 시스템
        tau = 120.0  # 시정수 (초)
        self.engine_temp += (target - self.engine_temp) / tau * dt

    def _update_battery(self, dt: float):
        """배터리 상태 업데이트"""
        # SOC: 주행 시 서서히 감소, 회생제동 시 약간 증가
        if self.phase in (DrivingPhase.ACCELERATING, DrivingPhase.CRUISING):
            self.battery_soc -= 0.001 * dt * (self.speed / 100.0)
        elif self.phase in (DrivingPhase.DECELERATING, DrivingPhase.BRAKING):
            self.battery_soc += 0.0005 * dt  # 회생제동

        self.battery_soc = max(0, min(100, self.battery_soc))

        # 전압: SOC에 비례
        self.battery_voltage = 330 + (self.battery_soc / 100.0) * 70

        # 배터리 온도: 사용량에 따라 서서히 상승
        if self.speed > 0:
            self.battery_temp += 0.002 * dt
        self.battery_temp = min(60, self.battery_temp)

    def _update_steering(self, dt: float):
        """스티어링: 주행 중 미세 조향 시뮬레이션"""
        if self.speed > 5:
            # 차선 유지하는 듯한 미세 조향
            self.steering_angle += random.uniform(-2, 2)
            # 중앙으로 복원하는 힘
            self.steering_angle *= 0.95
        else:
            self.steering_angle *= 0.9

        self.steering_angle = max(-720, min(720, self.steering_angle))

    def _add_sensor_noise(self):
        """센서 노이즈 추가 (현실적인 신호 재현)"""
        self.speed += random.gauss(0, 0.1)
        self.rpm += random.gauss(0, 5)
        self.engine_temp += random.gauss(0, 0.05)
        self.battery_voltage += random.gauss(0, 0.2)

        # 범위 클램핑
        self.speed = max(0, min(260, self.speed))
        self.rpm = max(0, min(8000, self.rpm))

    def _collect_signals(self) -> Dict[str, float]:
        """현재 상태를 CAN 신호 딕셔너리로 반환"""
        return {
            "engine_rpm": round(self.rpm, 1),
            "engine_temp": round(self.engine_temp, 1),
            "throttle_position": round(self.throttle, 1),
            "vehicle_speed": round(self.speed, 2),
            "odometer": round(self.odometer, 1),
            "battery_soc": round(self.battery_soc, 1),
            "battery_voltage": round(self.battery_voltage, 1),
            "battery_temp": round(self.battery_temp, 1),
            "brake_pressure": round(self.brake_pressure, 1),
            "abs_active": int(self.abs_active),
            "steering_angle": round(self.steering_angle, 1),
            "gear_position": self.gear,
            # 메타 정보
            "_phase": self.phase.value,
            "_timestamp": round(self.elapsed_sec, 2),
        }


# 단독 실행 시 테스트
if __name__ == "__main__":
    sim = VehicleSimulator()
    for i in range(100):
        signals = sim.tick(dt=0.5)
        if i % 10 == 0:
            print(f"[{signals['_timestamp']:6.1f}s] "
                  f"Phase={signals['_phase']:8s}  "
                  f"Speed={signals['vehicle_speed']:6.1f}km/h  "
                  f"RPM={signals['engine_rpm']:6.0f}  "
                  f"Temp={signals['engine_temp']:5.1f}°C  "
                  f"SOC={signals['battery_soc']:5.1f}%")

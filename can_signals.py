# can_signals.py
# 차량 CAN 신호 정의 (실제 CAN DB(.dbc) 구조 참고)
# 각 신호는 CAN Message ID, 신호명, 단위, 범위, 업데이트 주기를 가짐

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class CANSignal:
    """개별 CAN 신호 정의"""
    name: str
    unit: str
    min_val: float
    max_val: float
    resolution: float  # 신호 해상도 (최소 변화 단위)
    offset: float = 0.0
    description: str = ""


@dataclass
class CANMessage:
    """CAN 메시지 정의 (하나의 CAN ID에 여러 신호 포함)"""
    msg_id: int          # CAN Message ID (hex)
    name: str
    dlc: int             # Data Length Code (bytes)
    cycle_ms: int        # 전송 주기 (ms)
    signals: List[CANSignal] = field(default_factory=list)


# ── 차량 CAN 메시지 데이터베이스 ──────────────────────────────

CAN_DATABASE: Dict[str, CANMessage] = {

    # 엔진 관련 메시지
    "engine_status": CANMessage(
        msg_id=0x100,
        name="EngineStatus",
        dlc=8,
        cycle_ms=10,
        signals=[
            CANSignal(
                name="engine_rpm",
                unit="rpm",
                min_val=0, max_val=8000,
                resolution=1.0,
                description="엔진 회전수"
            ),
            CANSignal(
                name="engine_temp",
                unit="°C",
                min_val=-40, max_val=150,
                resolution=0.1,
                description="엔진 냉각수 온도"
            ),
            CANSignal(
                name="throttle_position",
                unit="%",
                min_val=0, max_val=100,
                resolution=0.1,
                description="스로틀 포지션"
            ),
        ]
    ),

    # 차량 속도 관련 메시지
    "vehicle_speed": CANMessage(
        msg_id=0x200,
        name="VehicleSpeed",
        dlc=8,
        cycle_ms=20,
        signals=[
            CANSignal(
                name="vehicle_speed",
                unit="km/h",
                min_val=0, max_val=260,
                resolution=0.01,
                description="차량 속도"
            ),
            CANSignal(
                name="odometer",
                unit="km",
                min_val=0, max_val=999999,
                resolution=0.1,
                description="누적 주행거리"
            ),
        ]
    ),

    # 배터리/전장 관련 메시지 (EV/HEV)
    "battery_status": CANMessage(
        msg_id=0x300,
        name="BatteryStatus",
        dlc=8,
        cycle_ms=100,
        signals=[
            CANSignal(
                name="battery_soc",
                unit="%",
                min_val=0, max_val=100,
                resolution=0.1,
                description="배터리 잔량 (State of Charge)"
            ),
            CANSignal(
                name="battery_voltage",
                unit="V",
                min_val=0, max_val=450,
                resolution=0.1,
                description="배터리 전압"
            ),
            CANSignal(
                name="battery_temp",
                unit="°C",
                min_val=-40, max_val=80,
                resolution=0.1,
                description="배터리 온도"
            ),
        ]
    ),

    # 브레이크/안전 관련 메시지
    "brake_status": CANMessage(
        msg_id=0x400,
        name="BrakeStatus",
        dlc=8,
        cycle_ms=10,
        signals=[
            CANSignal(
                name="brake_pressure",
                unit="bar",
                min_val=0, max_val=200,
                resolution=0.1,
                description="브레이크 압력"
            ),
            CANSignal(
                name="abs_active",
                unit="",
                min_val=0, max_val=1,
                resolution=1.0,
                description="ABS 작동 상태 (0: OFF, 1: ON)"
            ),
        ]
    ),

    # 조향 관련 메시지
    "steering": CANMessage(
        msg_id=0x500,
        name="SteeringInfo",
        dlc=8,
        cycle_ms=10,
        signals=[
            CANSignal(
                name="steering_angle",
                unit="°",
                min_val=-720, max_val=720,
                resolution=0.1,
                description="스티어링 휠 각도"
            ),
        ]
    ),

    # 변속기 관련 메시지
    "transmission": CANMessage(
        msg_id=0x600,
        name="TransmissionInfo",
        dlc=8,
        cycle_ms=50,
        signals=[
            CANSignal(
                name="gear_position",
                unit="",
                min_val=0, max_val=8,
                resolution=1.0,
                description="기어 위치 (0:P, 1:R, 2:N, 3:D, 4~8:수동)"
            ),
        ]
    ),
}


def get_all_signal_names() -> List[str]:
    """전체 신호 이름 목록 반환"""
    names = []
    for msg in CAN_DATABASE.values():
        for sig in msg.signals:
            names.append(sig.name)
    return names


def get_signal_info(signal_name: str) -> dict:
    """특정 신호의 메타 정보 반환"""
    for msg in CAN_DATABASE.values():
        for sig in msg.signals:
            if sig.name == signal_name:
                return {
                    "msg_id": hex(msg.msg_id),
                    "msg_name": msg.name,
                    "signal": sig.name,
                    "unit": sig.unit,
                    "range": [sig.min_val, sig.max_val],
                    "resolution": sig.resolution,
                    "cycle_ms": msg.cycle_ms,
                    "description": sig.description,
                }
    return {}

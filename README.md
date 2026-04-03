# 🚗 CAN Digital Twin Dashboard

차량 CAN 신호를 실시간으로 시뮬레이션하고 웹 대시보드에서 모니터링하는 디지털 트윈 시스템입니다.

DevOps(Docker, CI/CD) 기반으로 구축되었으며, 실제 차량 ECU의 CAN 통신 구조를 참고하여 설계했습니다.

## 시스템 구조

```
┌─────────────────────────────────────────────────┐
│                  Web Browser                     │
│          (실시간 대시보드 - WebSocket)             │
└──────────────────────┬──────────────────────────┘
                       │ WebSocket (ws://...:8000/ws)
                       │
┌──────────────────────▼──────────────────────────┐
│              FastAPI Server (:8000)               │
│  ┌─────────────┐  ┌──────────────────────────┐  │
│  │  REST API    │  │  WebSocket Broadcaster   │  │
│  │  /api/...    │  │  (실시간 CAN 데이터 전송) │  │
│  └─────────────┘  └────────────┬─────────────┘  │
│                                │                 │
│  ┌─────────────────────────────▼──────────────┐  │
│  │        Vehicle Simulator (10Hz)             │  │
│  │  ┌──────────┐ ┌──────────┐ ┌────────────┐  │  │
│  │  │ Engine   │ │ Battery  │ │ Brake/     │  │  │
│  │  │ Model    │ │ Model    │ │ Steering   │  │  │
│  │  └──────────┘ └──────────┘ └────────────┘  │  │
│  └─────────────────────────────────────────────┘  │
│                                                   │
│  ┌─────────────────────────────────────────────┐  │
│  │        CAN Signal Database                  │  │
│  │  0x100: EngineStatus (RPM, Temp, Throttle)  │  │
│  │  0x200: VehicleSpeed (Speed, Odometer)      │  │
│  │  0x300: BatteryStatus (SOC, Voltage, Temp)  │  │
│  │  0x400: BrakeStatus (Pressure, ABS)         │  │
│  │  0x500: SteeringInfo (Angle)                │  │
│  │  0x600: TransmissionInfo (Gear)             │  │
│  └─────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────┘
         ▲ Docker Container (can-digital-twin)
```

## 주요 기능

- **CAN 신호 시뮬레이션**: 6개 CAN 메시지, 12개 신호를 현실적으로 생성 (10Hz)
- **주행 시나리오 자동 전이**: 공회전 → 가속 → 정속 → 감속 → 급제동 등
- **물리 모델 반영**: 속도-RPM 상관관계, 엔진 워밍업, 배터리 SOC 소모/회생제동
- **센서 노이즈**: 가우시안 노이즈로 현실적인 센서 출력 재현
- **실시간 웹 대시보드**: WebSocket 기반 실시간 모니터링
- **REST API**: 신호 메타 정보 조회, 서버 상태 확인
- **Docker 컨테이너화**: 단일 명령으로 배포 가능
- **CI/CD**: GitHub Actions로 테스트 자동화 및 Docker 빌드

## 기술 스택

| 영역 | 기술 |
|------|------|
| Backend | Python 3.11, FastAPI, WebSocket |
| Frontend | HTML5, CSS3, Canvas API, Vanilla JS |
| Container | Docker, Docker Compose |
| CI/CD | GitHub Actions |
| Test | pytest |

## 빠른 시작

### 방법 1: Docker Compose (권장)

```bash
git clone https://github.com/your-username/can-digital-twin.git
cd can-digital-twin
docker-compose up --build
```

브라우저에서 `http://localhost:8000` 접속

### 방법 2: 로컬 실행

```bash
# 의존성 설치
pip install -r backend/requirements.txt

# 서버 실행
cd backend
uvicorn server:app --host 0.0.0.0 --port 8000 --reload
```

### 방법 3: 시뮬레이터만 테스트

```bash
cd backend
python vehicle_simulator.py
```

## API 엔드포인트

| Method | Path | 설명 |
|--------|------|------|
| GET | `/` | 웹 대시보드 |
| GET | `/api/signals` | 전체 CAN 신호 목록 |
| GET | `/api/signals/{name}` | 특정 신호 상세 정보 |
| GET | `/api/status` | 서버/시뮬레이션 상태 |
| POST | `/api/simulator/reset` | 시뮬레이터 초기화 |
| WS | `/ws` | 실시간 CAN 데이터 스트림 |

## CAN 메시지 정의

| CAN ID | 메시지명 | 주기 | 포함 신호 |
|--------|---------|------|----------|
| 0x100 | EngineStatus | 10ms | RPM, 냉각수온도, 스로틀 |
| 0x200 | VehicleSpeed | 20ms | 차속, 주행거리 |
| 0x300 | BatteryStatus | 100ms | SOC, 전압, 배터리온도 |
| 0x400 | BrakeStatus | 10ms | 브레이크압력, ABS상태 |
| 0x500 | SteeringInfo | 10ms | 조향각 |
| 0x600 | TransmissionInfo | 50ms | 기어위치 |

## 테스트

```bash
cd backend
python -m pytest tests/ -v
```

## 프로젝트 구조

```
can-digital-twin/
├── backend/
│   ├── can_signals.py        # CAN 신호 데이터베이스 정의
│   ├── vehicle_simulator.py  # 차량 물리 시뮬레이터
│   ├── server.py             # FastAPI WebSocket 서버
│   ├── requirements.txt
│   └── tests/
│       └── test_simulator.py # 단위 테스트 (14개)
├── frontend/
│   └── index.html            # 실시간 대시보드 UI
├── Dockerfile
├── docker-compose.yml
├── .github/
│   └── workflows/
│       └── ci.yml            # GitHub Actions CI/CD
├── .gitignore
└── README.md
```

## 향후 확장 계획

- [ ] CAN DB (.dbc) 파일 파서 연동
- [ ] CAN Replay 기능 (기록된 데이터 재생)
- [ ] H/W 타겟 연동 (실제 CAN 인터페이스 → Agent PC)
- [ ] Kubernetes 배포 구성
- [ ] 시나리오별 테스트 프로그램 API 제공

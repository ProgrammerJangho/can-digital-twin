# server.py
# FastAPI 기반 WebSocket 서버
# 차량 시뮬레이터의 CAN 신호를 실시간으로 프론트엔드에 스트리밍

import asyncio
import json
from contextlib import asynccontextmanager
from typing import Set

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from vehicle_simulator import VehicleSimulator
from can_signals import CAN_DATABASE, get_all_signal_names, get_signal_info


# ── 전역 상태 ──────────────────────────────────────────
simulator = VehicleSimulator()
connected_clients: Set[WebSocket] = set()
simulation_running = True


async def simulation_loop():
    """백그라운드에서 시뮬레이션을 돌리며 연결된 모든 클라이언트에 브로드캐스트"""
    global simulation_running
    tick_interval = 0.1  # 100ms (10Hz)

    while simulation_running:
        signals = simulator.tick(dt=tick_interval)

        # 모든 연결된 클라이언트에 전송
        message = json.dumps({
            "type": "can_data",
            "data": signals,
        })

        disconnected = set()
        for client in connected_clients:
            try:
                await client.send_text(message)
            except Exception:
                disconnected.add(client)

        connected_clients.difference_update(disconnected)
        await asyncio.sleep(tick_interval)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """서버 시작/종료 시 시뮬레이션 루프 관리"""
    global simulation_running
    task = asyncio.create_task(simulation_loop())
    yield
    simulation_running = False
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


# ── FastAPI 앱 ──────────────────────────────────────────
app = FastAPI(
    title="CAN Digital Twin Server",
    description="차량 CAN 신호 디지털 트윈 웹서비스",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── REST API ────────────────────────────────────────────

@app.get("/api/signals")
async def list_signals():
    """전체 CAN 신호 목록 및 메타 정보 반환"""
    signals = []
    for msg in CAN_DATABASE.values():
        for sig in msg.signals:
            signals.append({
                "msg_id": hex(msg.msg_id),
                "msg_name": msg.name,
                "name": sig.name,
                "unit": sig.unit,
                "range": [sig.min_val, sig.max_val],
                "cycle_ms": msg.cycle_ms,
                "description": sig.description,
            })
    return {"signals": signals, "count": len(signals)}


@app.get("/api/signals/{signal_name}")
async def signal_detail(signal_name: str):
    """특정 신호의 상세 정보"""
    info = get_signal_info(signal_name)
    if not info:
        return {"error": f"Signal '{signal_name}' not found"}
    return info


@app.get("/api/status")
async def server_status():
    """서버 및 시뮬레이션 상태"""
    return {
        "status": "running",
        "connected_clients": len(connected_clients),
        "simulation_tick": simulator.tick_count,
        "simulation_time_sec": round(simulator.elapsed_sec, 1),
        "current_phase": simulator.phase.value,
    }


@app.post("/api/simulator/reset")
async def reset_simulator():
    """시뮬레이터 초기화"""
    global simulator
    simulator = VehicleSimulator()
    return {"status": "reset", "message": "시뮬레이터가 초기화되었습니다."}


# ── WebSocket ───────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    connected_clients.add(ws)
    print(f"[WS] Client connected. Total: {len(connected_clients)}")

    try:
        # 연결 시 신호 메타 정보 전송
        await ws.send_text(json.dumps({
            "type": "init",
            "signals": [
                {
                    "name": sig.name,
                    "unit": sig.unit,
                    "range": [sig.min_val, sig.max_val],
                    "description": sig.description,
                }
                for msg in CAN_DATABASE.values()
                for sig in msg.signals
            ]
        }))

        # 클라이언트로부터 메시지 수신 대기 (연결 유지)
        while True:
            data = await ws.receive_text()
            # 클라이언트 명령 처리 가능 (향후 확장)
            cmd = json.loads(data)
            if cmd.get("action") == "reset":
                global simulator
                simulator = VehicleSimulator()
                await ws.send_text(json.dumps({
                    "type": "info",
                    "message": "시뮬레이터 초기화됨"
                }))

    except WebSocketDisconnect:
        pass
    finally:
        connected_clients.discard(ws)
        print(f"[WS] Client disconnected. Total: {len(connected_clients)}")


# ── Static Files (프론트엔드) ───────────────────────────
# Docker에서는 frontend 디렉토리를 마운트
import os
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")

    @app.get("/")
    async def serve_frontend():
        return FileResponse(os.path.join(frontend_path, "index.html"))

#!/usr/bin/env python3
"""Relay server: sits in the middle so your PC (the agent) and your
browser (the controller) can find each other even behind NAT/firewalls.

Deploy this alone, e.g. on Render, same as your Telegram bot:
  start command: uvicorn relay:app --host 0.0.0.0 --port $PORT

How pairing works:
  - You pick a CODE yourself (e.g. a random 8-char string).
  - The agent connects to  wss://<your-relay>/ws/agent/<CODE>
  - The controller page connects to wss://<your-relay>/ws/controller/<CODE>
  - Whoever has the CODE can pair, so treat it like a password:
    long, random, and only shared between your own PC and your own browser.
  - Only one agent and one controller per CODE; a second attempt to
    claim the same side is rejected.
"""

import asyncio
import logging

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

app = FastAPI()

# code -> {"agent": WebSocket|None, "controller": WebSocket|None}
sessions: dict[str, dict] = {}


def _session(code: str) -> dict:
    return sessions.setdefault(code, {"agent": None, "controller": None})


async def _pump(src: WebSocket, dst_getter, label: str):
    """Forward whatever arrives on src to whatever dst_getter() currently
    returns, as long as it's connected. Handles both text and binary
    frames (binary is used for JPEG screenshot bytes)."""
    try:
        while True:
            msg = await src.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            dst = dst_getter()
            if dst is None:
                continue
            if "text" in msg and msg["text"] is not None:
                await dst.send_text(msg["text"])
            elif "bytes" in msg and msg["bytes"] is not None:
                await dst.send_bytes(msg["bytes"])
    except WebSocketDisconnect:
        pass
    except Exception:
        logging.exception(f"{label} pump error")


@app.websocket("/ws/agent/{code}")
async def agent_ws(websocket: WebSocket, code: str):
    sess = _session(code)
    if sess["agent"] is not None:
        await websocket.close(code=4001, reason="agent already connected for this code")
        return

    await websocket.accept()
    sess["agent"] = websocket
    logging.info(f"agent connected: {code}")

    try:
        await _pump(websocket, lambda: sess["controller"], "agent")
    finally:
        sess["agent"] = None
        logging.info(f"agent disconnected: {code}")


@app.websocket("/ws/controller/{code}")
async def controller_ws(websocket: WebSocket, code: str):
    sess = _session(code)
    if sess["controller"] is not None:
        await websocket.close(code=4001, reason="controller already connected for this code")
        return

    await websocket.accept()
    sess["controller"] = websocket
    logging.info(f"controller connected: {code}")

    try:
        await _pump(websocket, lambda: sess["agent"], "controller")
    finally:
        sess["controller"] = None
        logging.info(f"controller disconnected: {code}")


@app.get("/")
async def health():
    active = {c: {"agent": s["agent"] is not None, "controller": s["controller"] is not None}
              for c, s in sessions.items()}
    return {"status": "alive", "sessions": active}

#!/usr/bin/env python3
"""Windows agent. Run this ON THE PC you want to control.

It does nothing until YOU run it, and it prints every command it
executes to this console, so this window is your "being controlled"
indicator — don't minimize it while a session is active.

Setup:
  pip install websockets pyautogui pillow

Run:
  python agent.py --relay wss://your-relay.onrender.com --code YOUR-LONG-SECRET-CODE

Treat --code like a password. Anyone who has it can control this PC
for as long as this program is running, so:
  - make it long and random (not "1234")
  - never share it outside your own devices
  - close this program when you're not using it
"""

import argparse
import asyncio
import io
import json
import logging
import subprocess

import pyautogui
import websockets
from PIL import ImageGrab

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

pyautogui.FAILSAFE = True  # slam the mouse to a screen corner to abort any pyautogui action
FRAME_DELAY = 0.2  # ~5 fps; raise this number to use less bandwidth
JPEG_QUALITY = 40

KEYPRESS_MAP = {
    "enter": "enter", "tab": "tab", "esc": "escape", "backspace": "backspace",
    "delete": "delete", "up": "up", "down": "down", "left": "left", "right": "right",
    "win": "win", "ctrl_alt_del": None,  # blocked intentionally, see handle_command
}


async def screenshot_loop(ws):
    while True:
        try:
            img = ImageGrab.grab()
            buf = io.BytesIO()
            img.convert("RGB").save(buf, format="JPEG", quality=JPEG_QUALITY)
            await ws.send(buf.getvalue())
        except websockets.ConnectionClosed:
            return
        except Exception:
            logging.exception("screenshot failed")
        await asyncio.sleep(FRAME_DELAY)


def run_shell(cmd: str) -> str:
    try:
        result = subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=30
        )
        out = (result.stdout or "") + (result.stderr or "")
        return out[-4000:] if out else "(no output)"
    except subprocess.TimeoutExpired:
        return "(command timed out after 30s)"
    except Exception as e:
        return f"(error: {e})"


async def handle_command(ws, raw: str):
    try:
        cmd = json.loads(raw)
    except ValueError:
        return

    kind = cmd.get("type")
    logging.info(f"command: {cmd}")

    if kind == "move":
        pyautogui.moveTo(cmd["x"], cmd["y"], duration=0)

    elif kind == "click":
        pyautogui.click(cmd["x"], cmd["y"], button=cmd.get("button", "left"))

    elif kind == "doubleclick":
        pyautogui.doubleClick(cmd["x"], cmd["y"])

    elif kind == "scroll":
        pyautogui.scroll(int(cmd.get("dy", 0)))

    elif kind == "type":
        pyautogui.typewrite(cmd.get("text", ""), interval=0.01)

    elif kind == "keypress":
        key = KEYPRESS_MAP.get(cmd.get("key"))
        if key:
            pyautogui.press(key)
        # ctrl_alt_del and unknown keys are ignored on purpose —
        # that combo can't be sent programmatically on Windows anyway,
        # and silently ignoring unknown keys is safer than guessing.

    elif kind == "shell":
        output = run_shell(cmd.get("cmd", ""))
        await ws.send(json.dumps({"type": "shell_result", "output": output}))

    elif kind == "quality":
        global JPEG_QUALITY
        JPEG_QUALITY = max(10, min(90, int(cmd.get("value", JPEG_QUALITY))))


async def command_loop(ws):
    async for message in ws:
        if isinstance(message, str):
            await handle_command(ws, message)


async def run(relay: str, code: str):
    url = f"{relay.rstrip('/')}/ws/agent/{code}"
    while True:
        try:
            logging.info(f"connecting to {url}")
            async with websockets.connect(url, max_size=None) as ws:
                logging.info("connected — this PC can now be controlled until this window is closed")
                await asyncio.gather(screenshot_loop(ws), command_loop(ws))
        except Exception:
            logging.exception("connection lost, retrying in 5s")
            await asyncio.sleep(5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--relay", required=True, help="e.g. wss://your-relay.onrender.com")
    parser.add_argument("--code", required=True, help="your shared pairing secret")
    args = parser.parse_args()

    print("=" * 60)
    print(" REMOTE AGENT RUNNING — this PC is controllable while this")
    print(" window stays open. Close this window to stop.")
    print("=" * 60)

    asyncio.run(run(args.relay, args.code))

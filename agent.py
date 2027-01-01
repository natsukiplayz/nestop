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
FRAME_DELAY = 0.15  # ~6-7 fps; raise this number to use less bandwidth
JPEG_QUALITY = 75  # controller can override live with a {"type":"quality"} command

KEYPRESS_MAP = {
    "enter": "enter", "tab": "tab", "esc": "escape", "backspace": "backspace",
    "delete": "delete", "up": "up", "down": "down", "left": "left", "right": "right",
    "win": "win", "ctrl_alt_del": None,  # blocked intentionally, see handle_command
}

# Maps a browser KeyboardEvent.key value to the name pyautogui expects.
# Anything not listed here falls back to the raw key if it's a single
# printable character (e.g. "a", "1", ";"), and is otherwise ignored.
JS_KEY_MAP = {
    " ": "space", "ArrowUp": "up", "ArrowDown": "down", "ArrowLeft": "left",
    "ArrowRight": "right", "Enter": "enter", "Backspace": "backspace",
    "Tab": "tab", "Escape": "esc", "Delete": "delete", "Home": "home",
    "End": "end", "PageUp": "pageup", "PageDown": "pagedown",
    "CapsLock": "capslock", "Insert": "insert",
    "F1": "f1", "F2": "f2", "F3": "f3", "F4": "f4", "F5": "f5", "F6": "f6",
    "F7": "f7", "F8": "f8", "F9": "f9", "F10": "f10", "F11": "f11", "F12": "f12",
}

MOD_MAP = {"ctrl": "ctrl", "alt": "alt", "shift": "shift", "meta": "win"}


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

    elif kind == "mousedown":
        # Paired with mouseup by the controller for touch drags: this lets
        # a finger press-drag-release act like a real mouse drag (moving
        # icons, selecting text, etc), not just isolated taps.
        pyautogui.moveTo(cmd["x"], cmd["y"], duration=0)
        pyautogui.mouseDown(button=cmd.get("button", "left"))

    elif kind == "mouseup":
        pyautogui.moveTo(cmd["x"], cmd["y"], duration=0)
        pyautogui.mouseUp(button=cmd.get("button", "left"))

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

    elif kind == "keydown":
        raw_key = cmd.get("key", "")
        mods = [MOD_MAP[m] for m in cmd.get("mods", []) if m in MOD_MAP]

        # Never let the browser send the one OS combo it can't send anyway,
        # and don't bother mapping a bare modifier press (ctrl alone, etc).
        if raw_key in ("Control", "Alt", "Shift", "Meta"):
            return
        if "ctrl" in mods and "alt" in mods and raw_key == "Delete":
            return

        mapped = JS_KEY_MAP.get(raw_key)
        if mapped is None and len(raw_key) == 1:
            mapped = raw_key
        if mapped is None:
            return  # unrecognized key — ignore rather than guess

        if mods:
            pyautogui.hotkey(*mods, mapped)
        else:
            pyautogui.press(mapped)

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

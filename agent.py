"""Game add-on. Keep next to agent.py and run this instead:
   pip install pydirectinput
   python game_agent.py --relay wss://... --code YOUR-CODE
"""
import argparse, asyncio, json, logging, time
import pyautogui, pydirectinput
import agent

pyautogui.PAUSE = pydirectinput.PAUSE = 0
MOUSE = {"lmb": "left", "rmb": "right"}
ALLOWED = set("abcdefghijklmnopqrstuvwxyz0123456789") | {
    "space", "shift", "ctrl", "alt", "tab", "esc", "enter",
    "up", "down", "left", "right", "f1", "f2", "f3", "f4", "f5", "lmb", "rmb"}
held = {}  # key -> expiry time
original_handle, original_loop = agent.handle_command, agent.command_loop

def release(key):
    if held.pop(key, None) is None:
        return
    if key in MOUSE:
        pydirectinput.mouseUp(button=MOUSE[key])
    else:
        pydirectinput.keyUp(key)

async def handle(ws, raw):
    try:
        cmd = json.loads(raw)
        kind, key = cmd.get("type"), cmd.get("key")
    except (ValueError, AttributeError):
        return
    if kind not in ("hold", "release"):
        return await original_handle(ws, raw)
    if key not in ALLOWED:
        return
    if kind == "release":
        return release(key)
    if key not in held:
        logging.info(f"holding: {key}")
        if key in MOUSE:
            pydirectinput.mouseDown(button=MOUSE[key])
        else:
            pydirectinput.keyDown(key)
    held[key] = time.monotonic() + 1.5

async def watchdog():
    # lets go of keys if the phone stops responding
    while True:
        for key, until in list(held.items()):
            if time.monotonic() > until:
                release(key)
        await asyncio.sleep(0.2)

async def loop(ws):
    task = asyncio.create_task(watchdog())
    try:
        await original_loop(ws)
    finally:
        task.cancel()
        for key in list(held):
            release(key)

agent.handle_command, agent.command_loop = handle, loop

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--relay", required=True)
    p.add_argument("--code", required=True)
    a = p.parse_args()
    print("REMOTE AGENT RUNNING. Close this window to stop.")
    asyncio.run(agent.run(a.relay, a.code))

"""Interactive Windows desktop host for a private Tailscale connection."""

import asyncio
from collections import deque
import getpass
import hmac
import io
import json
import re
import secrets
import sys
import time
from urllib.parse import urlsplit

from aiohttp import WSMsgType, web

BUTTONS = {0: "left", 1: "middle", 2: "right"}
KEYS = {
    **{f"Key{letter.upper()}": letter for letter in "abcdefghijklmnopqrstuvwxyz"},
    **{f"Digit{digit}": digit for digit in "0123456789"},
    **{f"F{number}": f"f{number}" for number in range(1, 13)},
    "Enter": "enter", "NumpadEnter": "enter", "Space": "space",
    "Tab": "tab", "Backspace": "backspace", "Escape": "esc",
    "ArrowLeft": "left", "ArrowRight": "right",
    "ArrowUp": "up", "ArrowDown": "down", "Delete": "delete",
    "Home": "home", "End": "end", "PageUp": "pageup", "PageDown": "pagedown",
    "Insert": "insert", "ShiftLeft": "shiftleft", "ShiftRight": "shiftright",
    "ControlLeft": "ctrlleft", "ControlRight": "ctrlright",
    "AltLeft": "altleft", "AltRight": "altright",
    "MetaLeft": "winleft", "MetaRight": "winright",
    "Minus": "-", "Equal": "=", "BracketLeft": "[", "BracketRight": "]",
    "Backslash": "\\", "Semicolon": ";", "Quote": "'", "Backquote": "`",
    "Comma": ",", "Period": ".", "Slash": "/",
}


class Desktop:
    def __init__(self):
        import mss
        import pyautogui

        self.input = pyautogui
        self.input.PAUSE = 0
        self.capture = mss.mss()
        self.monitor = self.capture.monitors[1]
        self.keys = set()
        self.buttons = set()

    def jpeg(self):
        from PIL import Image

        screenshot = self.capture.grab(self.monitor)
        image = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
        image.thumbnail((1600, 1000))
        with io.BytesIO() as output:
            image.save(output, "JPEG", quality=65)
            return output.getvalue()

    def release(self):
        # A pointer on a fail-safe corner must still let us release held input.
        fail_safe = self.input.FAILSAFE
        self.input.FAILSAFE = False
        try:
            for key in self.keys:
                self.input.keyUp(key)
            for button in self.buttons:
                self.input.mouseUp(button=button)
        finally:
            self.keys.clear()
            self.buttons.clear()
            self.input.FAILSAFE = fail_safe

    def handle_input(self, message):
        kind = message.get("type")
        if kind in ("down", "up", "move"):
            x, y, button = (message.get(key) for key in ("x", "y", "button"))
            if not all(type(value) in (int, float) and 0 <= value <= 1 for value in (x, y)):
                return
            monitor = self.monitor
            self.input.moveTo(
                monitor["left"] + round(x * (monitor["width"] - 1)),
                monitor["top"] + round(y * (monitor["height"] - 1)),
            )
            if type(button) is int and button in BUTTONS:
                button = BUTTONS[button]
                if kind == "down":
                    self.input.mouseDown(button=button)
                    self.buttons.add(button)
                elif kind == "up":
                    self.input.mouseUp(button=button)
                    self.buttons.discard(button)
        elif kind in ("keydown", "keyup"):
            code = message.get("code")
            key = KEYS.get(code) if isinstance(code, str) else None
            if key and kind == "keydown":
                self.input.keyDown(key)
                self.keys.add(key)
            elif key and kind == "keyup":
                self.input.keyUp(key)
                self.keys.discard(key)
        elif kind == "wheel" and message.get("direction") in (-1, 1):
            self.input.scroll(int(message["direction"]))
        elif kind == "release":
            self.release()

    def close(self):
        try:
            self.release()
        finally:
            self.capture.close()


def parse_object(message):
    if message.type != WSMsgType.TEXT:
        return {}
    try:
        value = json.loads(message.data)
    except (ValueError, RecursionError):
        return {}
    return value if isinstance(value, dict) else {}


def create_app(origin, pin, desktop_factory=Desktop):
    failures = deque()
    active = False
    handshake_count = 0

    async def desktop(request):
        nonlocal active, handshake_count
        if request.headers.get("Origin") != origin:
            raise web.HTTPForbidden()
        if handshake_count >= 8:
            raise web.HTTPServiceUnavailable()
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=1024, compress=False)
        handshake_count += 1
        try:
            await ws.prepare(request)
            message = parse_object(await ws.receive(timeout=5))
        except asyncio.TimeoutError:
            await ws.close()
            return ws
        finally:
            handshake_count -= 1

        now = time.monotonic()
        while failures and now - failures[0] >= 60:
            failures.popleft()
        supplied = message.get("pin")
        if len(failures) >= 5:
            error = "locked"
        elif not isinstance(supplied, str) or not re.fullmatch(r"[0-9]{6}", supplied) or not hmac.compare_digest(supplied, pin):
            failures.append(now)
            error = "denied"
        elif active:
            error = "busy"
        else:
            error = None
            active = True
        if error:
            await ws.send_json({"status": error})
            await ws.close()
            return ws

        device = None
        try:
            try:
                device = desktop_factory()
                first = device.jpeg()
            except Exception as exc:
                print(f"画面取得エラー: {exc}", file=sys.stderr)
                await ws.send_json({"status": "screen"})
                return ws
            print("接続を開始しました。", flush=True)
            await ws.send_json({"status": "ok"})
            await ws.send_bytes(first)
            next_frame_at = time.monotonic() + 0.125
            async for incoming in ws:
                if incoming.type != WSMsgType.TEXT:
                    break
                command = parse_object(incoming)
                if command.get("type") == "frame":
                    await asyncio.sleep(max(0, next_frame_at - time.monotonic()))
                    await ws.send_bytes(device.jpeg())
                    next_frame_at = time.monotonic() + 0.125
                else:
                    device.handle_input(command)
        except (ConnectionError, asyncio.CancelledError):
            raise
        except Exception as exc:
            print(f"遠隔操作を終了しました: {exc}", file=sys.stderr)
        finally:
            try:
                if device is not None:
                    device.close()
            finally:
                active = False
                await ws.close()
                print("接続を終了しました。", flush=True)
        return ws

    app = web.Application()
    app.router.add_get("/", desktop)
    app.router.add_get("/desktop", desktop)
    return app


def main():
    origin = sys.argv[1]
    parsed = urlsplit(origin)
    if (parsed.scheme != "https" or not parsed.hostname or
            origin != f"https://{parsed.hostname}"):
        raise SystemExit("GitHub Pages の HTTPS オリジンを指定してください。")
    while True:
        pin = getpass.getpass("この起動中に使う6桁の PIN（Enter でランダム生成）: ")
        if not pin:
            pin = f"{secrets.randbelow(1_000_000):06d}"
            print(f"今回の PIN: {pin}")
            break
        if re.fullmatch(r"[0-9]{6}", pin):
            break
        print("半角数字6桁を入力してください。")
    print("共有中です。Ctrl+C で停止します。", flush=True)
    web.run_app(create_app(origin, pin), host="127.0.0.1", port=8765, access_log=None)


if __name__ == "__main__":
    main()

"""Interactive Windows desktop host behind Tailscale Funnel."""

import argparse
import asyncio
from collections import deque
import getpass
import hmac
import io
import json
import os
from pathlib import Path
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


def create_app(origin, pin, browser_key, registration_code=None, desktop_factory=Desktop):
    failures = deque()
    active = False
    handshake_count = 0
    registration_deadline = time.monotonic() + 300

    async def desktop(request):
        nonlocal active, handshake_count, registration_code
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
        key = message.get("browserKey")
        code = message.get("registrationCode")
        remembered = (isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9_-]{43}", key)
                      and hmac.compare_digest(key, browser_key))
        registering = (not remembered and registration_code is not None
                       and now < registration_deadline and isinstance(code, str)
                       and re.fullmatch(r"[A-Za-z0-9_-]{24}", code)
                       and hmac.compare_digest(code, registration_code))
        if not remembered and not registering:
            await ws.send_json({"status": "registration_required"})
            await ws.close()
            return ws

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
            response = {"status": "ok"}
            if registering:
                registration_code = None
                response["browserKey"] = browser_key
            await ws.send_json(response)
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
    app.router.add_get("/desktop", desktop)
    return app


def read_pin():
    prompt = "好きな半角数字6桁を入力して Enter（空欄なら自動生成）: "
    if sys.platform != "win32":
        return getpass.getpass(prompt)

    import msvcrt

    print(prompt, end="", flush=True)
    characters = []
    while True:
        character = msvcrt.getwch()
        if character in ("\x00", "\xe0"):
            msvcrt.getwch()  # Discard the scan code from a special key.
        elif character == "\x03":
            raise KeyboardInterrupt
        elif character == "\r":
            print()
            return "".join(characters)
        elif character == "\b":
            if characters:
                characters.pop()
                print("\b \b", end="", flush=True)
        elif character.isprintable():
            characters.append(character)
            print("*", end="", flush=True)


def load_browser_key(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="ascii") as file:
            file.write(secrets.token_urlsafe(32))
    except FileExistsError:
        pass
    key = path.read_text(encoding="ascii")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", key):
        raise SystemExit(f"ブラウザー登録ファイルが無効です: {path}")
    return key


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pages_url")
    parser.add_argument("hostname")
    parser.add_argument("--pair-browser", action="store_true")
    args = parser.parse_args()
    pages = urlsplit(args.pages_url)
    if (pages.scheme != "https" or not pages.hostname or
            pages.netloc != pages.hostname or pages.query or pages.fragment):
        raise SystemExit("GitHub Pages の HTTPS URL を指定してください。")
    if not re.fullmatch(r"(?:[a-z0-9-]+\.){2,}ts\.net", args.hostname):
        raise SystemExit("Tailscale の DNS 名を確認してください。")
    origin = f"https://{pages.netloc}"
    state_dir = Path(os.environ["LOCALAPPDATA"]) if sys.platform == "win32" else Path.home() / ".local" / "share"
    browser_key = load_browser_key(state_dir / "Desklink" / "browser-key")
    while True:
        pin = read_pin()
        if not pin:
            pin = f"{secrets.randbelow(1_000_000):06d}"
            print(f"今回の PIN: {pin}")
            break
        if re.fullmatch(r"[0-9]{6}", pin):
            print("入力した6桁で PIN を設定しました。")
            break
        print("半角数字6桁を入力してください。")
    registration_code = secrets.token_urlsafe(18) if args.pair_browser else None
    print(f"接続ページ: {args.pages_url}", flush=True)
    print(f"PC の接続先: {args.hostname}", flush=True)
    if registration_code:
        print(f"ブラウザー登録コード（5分間・1回限り）: {registration_code}", flush=True)
    print("共有を停止するには Ctrl+C を押してください。", flush=True)
    app = create_app(origin, pin, browser_key, registration_code)
    web.run_app(app, host="127.0.0.1", port=8765, access_log=None)


if __name__ == "__main__":
    main()

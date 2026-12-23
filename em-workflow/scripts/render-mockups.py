#!/usr/bin/env python3
"""render-mockups.py -- render HTML mockups to PNG with a headless browser.

Usage:
  render-mockups.py --out DIR [--timeout SECONDS] MOCKUP...

Writes `DIR/<mockup file name without extension>-<n>.png`, n from 1. A page
taller than SLICE_HEIGHT becomes several images, at most MAX_SLICES of them.
A page wider than MAX_WIDTH is cut there. `DIR` is created when missing.

Output (exit 0): one JSON object on one stdout line,
  {"images": [absolute paths], "skipped": null}
or, when nothing could be rendered,
  {"images": [], "skipped": "no-browser" | "render-failed"}
A wrong argument, a missing mockup included, is exit 2 with empty stdout.

The browser runs with its sandbox, a throwaway profile and name resolution
turned off, and is driven over the DevTools pipe (file descriptors 3 and 4).
"""

import argparse
import base64
import fcntl
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BROWSERS = ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser")
WIDTH = 1280
MAX_WIDTH = 2560
HEIGHT = 900
SLICE_HEIGHT = 1600
MAX_SLICES = 6


class RenderError(Exception):
    """The browser could not be driven to the end."""


class Browser:
    def __init__(self, executable, profile, deadline):
        self.deadline = deadline
        self.buffer = b""
        self.last_id = 0
        self.events = []
        child_in, self.write_fd = os.pipe()
        self.read_fd, child_out = os.pipe()
        # Above 4, so that neither dup2 below overwrites the other's source.
        high_in = fcntl.fcntl(child_in, fcntl.F_DUPFD_CLOEXEC, 10)
        high_out = fcntl.fcntl(child_out, fcntl.F_DUPFD_CLOEXEC, 10)

        def attach_pipe():
            os.dup2(high_in, 3)
            os.dup2(high_out, 4)

        try:
            self.process = subprocess.Popen(
                [
                    executable,
                    "--headless=new",
                    "--remote-debugging-pipe",
                    f"--user-data-dir={profile}",
                    "--no-first-run",
                    "--hide-scrollbars",
                    "--host-resolver-rules=MAP * ~NOTFOUND",
                    "about:blank",
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=False,
                start_new_session=True,
                preexec_fn=attach_pipe,
            )
        except BaseException:
            os.close(self.write_fd)
            os.close(self.read_fd)
            raise
        finally:
            for fd in (child_in, child_out, high_in, high_out):
                os.close(fd)

    def _receive(self):
        while b"\0" not in self.buffer:
            remaining = self.deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.read_fd], [], [], remaining)[0]:
                raise RenderError("timeout")
            chunk = os.read(self.read_fd, 1 << 20)
            if not chunk:
                raise RenderError("browser exited")
            self.buffer += chunk
        raw, self.buffer = self.buffer.split(b"\0", 1)
        return json.loads(raw)

    def call(self, method, params=None, session=None):
        self.last_id += 1
        message = {"id": self.last_id, "method": method, "params": params or {}}
        if session:
            message["sessionId"] = session
        os.write(self.write_fd, json.dumps(message).encode() + b"\0")
        while True:
            reply = self._receive()
            if reply.get("id") == self.last_id:
                if "error" in reply:
                    raise RenderError(method)
                return reply["result"]
            self.events.append(reply.get("method"))

    def wait_event(self, method):
        while method not in self.events:
            self.events.append(self._receive().get("method"))

    def close(self):
        try:
            self.deadline = time.monotonic() + 3
            self.call("Browser.close")
            self.process.wait(timeout=3)
        except (RenderError, OSError, ValueError, subprocess.TimeoutExpired):
            pass
        try:
            # The browser's own session: only processes this script started.
            os.killpg(self.process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self.process.wait()
        os.close(self.write_fd)
        os.close(self.read_fd)


def render(browser, mockup, out):
    target = browser.call("Target.createTarget", {"url": "about:blank"})["targetId"]
    session = browser.call(
        "Target.attachToTarget", {"targetId": target, "flatten": True}
    )["sessionId"]
    browser.call(
        "Emulation.setDeviceMetricsOverride",
        {"width": WIDTH, "height": HEIGHT, "deviceScaleFactor": 1, "mobile": False},
        session,
    )
    browser.call("Page.enable", session=session)
    browser.events.clear()
    browser.call("Page.navigate", {"url": mockup.as_uri()}, session)
    browser.wait_event("Page.loadEventFired")
    size = browser.call("Page.getLayoutMetrics", session=session)["cssContentSize"]
    total = max(int(size["height"]), 1)
    images = []
    for index, top in enumerate(range(0, total, SLICE_HEIGHT)[:MAX_SLICES], start=1):
        clip = {
            "x": 0,
            "y": top,
            "width": min(max(int(size["width"]), WIDTH), MAX_WIDTH),
            "height": min(SLICE_HEIGHT, total - top),
            "scale": 1,
        }
        shot = browser.call(
            "Page.captureScreenshot",
            {"format": "png", "captureBeyondViewport": True, "clip": clip},
            session,
        )
        image = out / f"{mockup.stem}-{index}.png"
        image.write_bytes(base64.b64decode(shot["data"]))
        images.append(str(image))
    browser.call("Target.closeTarget", {"targetId": target})
    return images


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("mockups", nargs="+", type=Path)
    args = parser.parse_args()
    for mockup in args.mockups:
        if not mockup.is_file():
            parser.error(f"not a file: {mockup}")

    executable = next(filter(None, map(shutil.which, BROWSERS)), None)
    images, skipped = [], None
    if executable is None:
        skipped = "no-browser"
    else:
        out = args.out.resolve()
        try:
            out.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
                browser = Browser(executable, profile, time.monotonic() + args.timeout)
                try:
                    for mockup in args.mockups:
                        images += render(browser, mockup.resolve(), out)
                finally:
                    browser.close()
        except (RenderError, OSError, ValueError, KeyError):
            images, skipped = [], "render-failed"
    print(json.dumps({"images": images, "skipped": skipped}))


if __name__ == "__main__":
    signal.signal(signal.SIGPIPE, signal.SIG_IGN)
    main()

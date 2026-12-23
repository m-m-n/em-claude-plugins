"""scripts/render-mockups.py: renders mockups to PNG through a headless browser
and skips, without failing, when it cannot. A fake browser speaks the DevTools
pipe protocol, so no real browser is needed.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parent.parent / "em-workflow" / "scripts" / "render-mockups.py"
)

FAKE_BROWSER = """\
#!{python}
import base64, json, os, sys
open({log!r}, "a").write(json.dumps(sys.argv[1:]) + "\\n")
mode, width, height = {mode!r}, {width}, {height}
if mode == "exit":
    sys.exit(3)
buffer = b""
def send(message):
    os.write(4, json.dumps(message).encode() + b"\\0")
while True:
    chunk = os.read(3, 65536)
    if not chunk:
        break
    buffer += chunk
    while b"\\0" in buffer:
        raw, buffer = buffer.split(b"\\0", 1)
        call = json.loads(raw)
        method, result = call["method"], {{}}
        open({log!r}, "a").write(json.dumps([method, call.get("params")]) + "\\n")
        if mode == "hang":
            continue
        if method == "Target.createTarget":
            result = {{"targetId": "t"}}
        elif method == "Target.attachToTarget":
            result = {{"sessionId": "s"}}
        elif method == "Page.getLayoutMetrics":
            result = {{"cssContentSize": {{"width": width, "height": height}}}}
        elif method == "Page.captureScreenshot":
            result = {{"data": base64.b64encode(b"PNG").decode()}}
        send({{"id": call["id"], "result": result}})
        if method == "Page.navigate":
            send({{"method": "Page.loadEventFired", "sessionId": "s", "params": {{}}}})
        if method == "Browser.close":
            sys.exit(0)
"""


class RenderMockupsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.out = self.root / "out"
        self.log = self.root / "log"
        self.mock = self.root / "screen-main.html"
        self.mock.write_text("<!DOCTYPE html><p>x</p>", encoding="utf-8")

    def install_browser(self, mode="ok", width=1280, height=900):
        path = self.bin / "google-chrome-stable"
        path.write_text(
            FAKE_BROWSER.format(
                python=sys.executable,
                log=str(self.log),
                mode=mode,
                width=width,
                height=height,
            ),
            encoding="utf-8",
        )
        path.chmod(0o755)

    def run_script(self, *mockups, timeout="10"):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--out", str(self.out), "--timeout", timeout]
            + [str(m) for m in mockups],
            env={**os.environ, "PATH": str(self.bin)},
            capture_output=True,
            text=True,
            timeout=60,
        )

    def result(self, *mockups, **kwargs):
        process = self.run_script(*mockups, **kwargs)
        self.assertEqual(process.returncode, 0, process.stderr)
        return json.loads(process.stdout)

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_renders_one_image_per_short_mockup(self):
        self.install_browser()
        image = self.out / "screen-main-1.png"
        self.assertEqual(
            self.result(self.mock), {"images": [str(image)], "skipped": None}
        )
        self.assertEqual(image.read_bytes(), b"PNG")

    def test_a_tall_page_is_cut_into_slices_covering_all_of_it(self):
        self.install_browser(height=3500)
        self.assertEqual(len(self.result(self.mock)["images"]), 3)
        clips = [
            call[1]["clip"] for call in self.calls() if call[0] == "Page.captureScreenshot"
        ]
        self.assertEqual(
            [(c["y"], c["height"]) for c in clips], [(0, 1600), (1600, 1600), (3200, 300)]
        )

    def test_a_huge_page_is_capped_in_width_and_number_of_slices(self):
        self.install_browser(width=10**7, height=10**7)
        self.assertEqual(len(self.result(self.mock)["images"]), 6)
        widths = {
            call[1]["clip"]["width"]
            for call in self.calls()
            if call[0] == "Page.captureScreenshot"
        }
        self.assertEqual(widths, {2560})

    def test_the_browser_gets_no_network_and_keeps_its_sandbox(self):
        self.install_browser()
        self.result(self.mock)
        argv = self.calls()[0]
        self.assertIn("--host-resolver-rules=MAP * ~NOTFOUND", argv)
        self.assertNotIn("--no-sandbox", argv)

    def test_no_browser_is_a_skip(self):
        self.assertEqual(
            self.result(self.mock), {"images": [], "skipped": "no-browser"}
        )

    def test_a_browser_that_exits_is_a_skip(self):
        self.install_browser(mode="exit")
        self.assertEqual(
            self.result(self.mock), {"images": [], "skipped": "render-failed"}
        )

    def test_a_browser_that_hangs_is_a_skip(self):
        self.install_browser(mode="hang")
        self.assertEqual(
            self.result(self.mock, timeout="1"),
            {"images": [], "skipped": "render-failed"},
        )

    def test_a_missing_mockup_is_an_argument_error(self):
        self.install_browser()
        process = self.run_script(self.root / "none.html")
        self.assertEqual(process.returncode, 2)
        self.assertEqual(process.stdout, "")


if __name__ == "__main__":
    unittest.main()

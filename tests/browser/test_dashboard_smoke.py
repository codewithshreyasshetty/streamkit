"""Browser smoke test for the local StreamKit dashboard.

Starts the real dashboard server on an ephemeral localhost port and loads
it in Chromium via Playwright. No external services are contacted.
"""

import socket
import subprocess
import sys
import time
import unittest
import urllib.request

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - exercised only without Playwright
    sync_playwright = None


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@unittest.skipUnless(
    sync_playwright,
    "Playwright is not installed; install requirements-browser.txt to run "
    "the dashboard browser smoke test.",
)
class DashboardBrowserSmokeTest(unittest.TestCase):
    def test_dashboard_loads_without_page_errors(self):
        port = _free_port()
        base_url = f"http://127.0.0.1:{port}"
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamkit",
                "dashboard",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            deadline = time.time() + 30
            while True:
                if process.poll() is not None:
                    output = process.stdout.read() if process.stdout else ""
                    self.fail(f"dashboard exited early:\n{output}")
                try:
                    with urllib.request.urlopen(base_url, timeout=2) as response:
                        self.assertEqual(response.status, 200)
                    break
                except Exception:
                    if time.time() > deadline:
                        raise
                    time.sleep(0.25)

            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    page_errors = []
                    page.on("pageerror", lambda error: page_errors.append(str(error)))
                    response = page.goto(base_url, wait_until="domcontentloaded")
                    self.assertIsNotNone(response)
                    self.assertTrue(response.ok)
                    self.assertIn("StreamKit", page.title())
                    main = page.locator("main").first
                    main.wait_for(state="visible")
                    self.assertTrue(main.is_visible())
                    self.assertEqual(page_errors, [])
                finally:
                    browser.close()
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    unittest.main()

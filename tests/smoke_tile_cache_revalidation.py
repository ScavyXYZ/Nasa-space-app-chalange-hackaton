"""A fresh HTTP-cached wrong tile must not bypass current server validation."""
import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import re
import subprocess
from threading import Thread
from urllib.parse import urlsplit

from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

from smoke_atlas_coordinates import color
from smoke_partial_atlas_coordinates import expected

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/zoom"


async def run():
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["node", "frontend/node_modules/esbuild/bin/esbuild", "tests/atlas_fixture.ts",
                    "--bundle", "--format=iife", '--define:import.meta.env={"VITE_API_BASE_URL":""}',
                    "--outfile=artifacts/zoom/cache-fixture.js"],
                   cwd=ROOT, check=True, capture_output=True)
    script = (OUT / "cache-fixture.js").read_bytes()
    version = re.search(rb"validated-\d+", script).group().decode()
    target = f"/api/atlas/tiles/ctx-global/8/93/117?v={version}"
    poisoned, target_requests = True, []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            path = urlsplit(self.path).path
            if path.startswith("/api/atlas/tiles/"):
                z, y, x = map(int, path.split("/")[-3:])
                is_target = self.path == target
                if is_target:
                    target_requests.append(dict(self.headers))
                rgb = (240, 0, 240) if is_target and poisoned else color(z, y, x)
                image = Image.new("RGB", (256, 256), rgb)
                ImageDraw.Draw(image).rectangle((20, 35, 75, 95), fill=(250, 250, 250))
                stream = io.BytesIO()
                image.save(stream, format="PNG")
                data, media = stream.getvalue(), "image/png"
            elif path == "/fixture.js":
                data, media = script, "text/javascript"
            else:
                data, media = b'<html><body><script src="/fixture.js"></script></body></html>', "text/html"
            self.send_response(200)
            self.send_header("Content-Type", media)
            # Deliberately emulate the old API's full-day freshness policy.
            self.send_header("Cache-Control", "public, max-age=86400")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            try:
                self.wfile.write(data)
            except ConnectionError:
                pass  # The viewer cancels offscreen/prefetch requests on disposal.

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page(viewport={"width": 800, "height": 600}, reduced_motion="reduce")
            # Do not use page.route: Playwright routing disables the HTTP cache.
            await page.goto(f"http://127.0.0.1:{server.server_port}/")
            for _ in range(2):
                await page.evaluate("async url=>{const r=await fetch(url);await r.arrayBuffer()}", target)
            assert len(target_requests) == 1, "Fixture must actually warm a fresh browser cache entry"
            poisoned = False
            await page.evaluate("atlasFixture.view(-97.150761,24.024217,3)")
            await page.wait_for_function("atlasFixture.status()?.ready===atlasFixture.status()?.total&&atlasFixture.status()?.total>0")
            assert len(target_requests) == 2, "Fresh but invalid old imagery bypassed server revalidation"
            checked = bad = 0
            for sample in await page.evaluate("atlasFixture.samples()"):
                pixel = expected(sample, 8)
                if pixel is None:
                    continue
                checked += 1
                bad += max(abs(a - b) for a, b in zip(sample["rgb"], pixel)) > 12
            assert checked > 100 and bad / checked < .03, (checked, bad)
            report = {"cached_requests_before_validation": 1, "requests_after_validation": len(target_requests),
                      "checked": checked, "bad": bad}
            (OUT / "cache-revalidation-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(json.dumps(report, indent=2))
            await page.evaluate("atlasFixture.dispose()")
            await browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


if __name__ == "__main__":
    asyncio.run(run())

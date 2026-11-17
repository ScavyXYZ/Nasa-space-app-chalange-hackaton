"""A delayed offscreen atlas must not replace a restored, cached view."""
import argparse
import asyncio
import io
import tempfile
from pathlib import Path

from PIL import Image
from playwright.async_api import async_playwright

from browser_bundle import bundle_fixture


async def run(url):
    stream = io.BytesIO()
    Image.new("RGB", (256, 256), (230, 0, 230)).save(stream, format="PNG")
    release = asyncio.Event()
    delayed = False
    errors = []
    with tempfile.TemporaryDirectory(prefix="tile-view-race-") as directory:
        bundle = Path(directory) / "fixture.js"
        bundle_fixture("tests/atlas_fixture.ts", str(bundle))
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page(reduced_motion="reduce")
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.route("**/atlas-fixture", lambda route: route.fulfill(
                body="<html><body></body></html>", content_type="text/html"))

            async def tile(route):
                if delayed:
                    await release.wait()
                try:
                    await route.fulfill(body=stream.getvalue(), content_type="image/png")
                except Exception:
                    pass  # Moving back legitimately aborts offscreen requests.

            await page.route("**/api/atlas/tiles/**", tile)
            await page.goto(url + "/atlas-fixture")
            await page.add_script_tag(content=bundle.read_text(encoding="utf-8"))
            await page.evaluate("atlasFixture.view(-97.15,24.02,6)")
            await page.wait_for_function(
                "atlasFixture.status()?.ready>0&&atlasFixture.status()?.ready===atlasFixture.status()?.total")
            delayed = True
            await page.evaluate("atlasFixture.view(30,24.02,6)")
            await page.wait_for_function("atlasFixture.status()?.ready===0")
            await page.evaluate("atlasFixture.view(-97.15,24.02,6)")
            await page.wait_for_timeout(250)
            release.set()
            await page.wait_for_timeout(1000)
            samples = await page.evaluate("atlasFixture.samples()")
            coverage = sum(
                r > 80 and b > 80 and g < min(r, b) * .4
                for r, g, b in (sample["rgb"] for sample in samples)
            ) / len(samples)
            assert coverage > .95, f"Restored view overwritten by late tiles: {coverage=}"
            status = await page.evaluate("atlasFixture.status()")
            assert status["ready"] == status["total"], status
            assert not errors, errors
            await browser.close()
            print(f"PASS: cached view retained after late offscreen tiles ({coverage:.1%})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8003")
    asyncio.run(run(parser.parse_args().url))

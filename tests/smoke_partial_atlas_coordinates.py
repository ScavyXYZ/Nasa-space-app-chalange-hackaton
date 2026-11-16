"""Check geographic pixel identity while native/preview tiles arrive out of order."""
import argparse
import asyncio
import io
import json
import math
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

from smoke_atlas_coordinates import color

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/zoom"


def expected(sample, level):
    span = 180 / 2**level
    tx, ty = (sample["lon"] + 180) / span, (90 - sample["lat"]) / span
    px, py = tx % 1 * 256, ty % 1 * 256
    # Exclude interpolation boundaries, including the orientation marker.
    if min(px, py, 256 - px, 256 - py) < 4:
        return None
    if 16 < px < 80 and 31 < py < 100:
        if not (24 < px < 71 and 39 < py < 91):
            return None
        return (250, 250, 250)
    return color(level, int(ty), int(tx))


async def run(url):
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["node", "frontend/node_modules/esbuild/bin/esbuild", "tests/atlas_fixture.ts",
                    "--bundle", "--format=iife", '--define:import.meta.env={"VITE_API_BASE_URL":""}',
                    "--outfile=artifacts/zoom/partial-coordinate-fixture.js"],
                   cwd=ROOT, check=True, capture_output=True)
    errors, delivered, reports = [], set(), []
    release_native, release_preview = asyncio.Event(), asyncio.Event()
    partial = False
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 800, "height": 600}, reduced_motion="reduce")
        page.on("pageerror", lambda error: errors.append(str(error)))
        await page.route("**/atlas-fixture", lambda r: r.fulfill(body="<html><body></body></html>", content_type="text/html"))

        async def tile(route):
            z, y, x = map(int, urlsplit(route.request.url).path.split("/")[-3:])
            if partial:
                if z >= 9 and (x + y) % 3:
                    await release_native.wait()
                elif z < 9:
                    await release_preview.wait()
            # One permanent failure exercises a correctly cropped parent.
            if z == 9 and (x + y) % 17 == 0:
                await route.fulfill(status=502, body="Invalid upstream tile")
                return
            image = Image.new("RGB", (256, 256), color(z, y, x))
            ImageDraw.Draw(image).rectangle((20, 35, 75, 95), fill=(250, 250, 250))
            stream = io.BytesIO()
            image.save(stream, format="PNG")
            delivered.add((z, y, x))
            await route.fulfill(body=stream.getvalue(), content_type="image/png")

        await page.route("**/api/atlas/tiles/**", tile)
        await page.goto(url + "/atlas-fixture")
        await page.add_script_tag(content=(OUT / "partial-coordinate-fixture.js").read_text(encoding="utf-8"))

        async def check(label):
            status = await page.evaluate("atlasFixture.status()")
            samples = await page.evaluate("atlasFixture.samples()")
            checked = bad = 0
            examples = []
            for sample in samples:
                candidates = []
                boundary = False
                for level in {key[0] for key in delivered}:
                    span = 180 / 2**level
                    key = (level, math.floor((90 - sample["lat"]) / span),
                           math.floor((sample["lon"] + 180) / span))
                    if key not in delivered:
                        continue
                    pixel = expected(sample, level)
                    if pixel is None:
                        boundary = True
                        break
                    candidates.append(pixel)
                if boundary or not candidates:
                    continue
                checked += 1
                if not any(max(abs(a - b) for a, b in zip(sample["rgb"], pixel)) <= 12 for pixel in candidates):
                    bad += 1
                    if len(examples) < 3:
                        examples.append({**sample, "candidates": candidates})
            report = {"phase": label, "checked": checked, "bad": bad, "status": status, "examples": examples}
            reports.append(report)
            assert checked > 100 and bad / checked < .03, report

        await page.evaluate("atlasFixture.view(-97.150761,24.024217,3)")
        await page.wait_for_function("atlasFixture.status()?.ready===atlasFixture.status()?.total&&atlasFixture.status()?.total>0")
        await check("warm native atlas")
        partial = True
        await page.evaluate("atlasFixture.view(-97.150761,24.024217,6)")
        await page.wait_for_function("atlasFixture.status()?.zoom===9&&atlasFixture.status()?.ready>3")
        await check("partial zoom with cached geographic overlap")
        release_preview.set()
        await page.wait_for_timeout(350)
        await check("late overview must not replace native pixels with another location")
        for offset in [.35, .8, 1.2]:
            await page.evaluate("lon=>atlasFixture.view(lon,24.024217,6)", -97.150761 + offset)
            await page.wait_for_timeout(250)
            await check(f"partial pan {offset}")
        release_native.set()
        await page.wait_for_function("atlasFixture.status()?.ready+atlasFixture.status()?.fallback===atlasFixture.status()?.total")
        await check("complete native and parent fallback")
        await page.evaluate("atlasFixture.view(-97.150761,24.024217,3)")
        await page.wait_for_timeout(250)
        await check("cached zoom out")
        assert not errors, errors
        await browser.close()
    (OUT / "partial-coordinate-report.json").write_text(json.dumps(reports, indent=2), encoding="utf-8")
    print(json.dumps([{k: v for k, v in report.items() if k not in ("examples", "status")} for report in reports], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8003")
    asyncio.run(run(parser.parse_args().url))

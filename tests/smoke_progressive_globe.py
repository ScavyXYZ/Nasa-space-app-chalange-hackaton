"""The first view should not depend on the large global JPEG or worker support."""
import argparse
import asyncio

from playwright.async_api import async_playwright


async def run(url):
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for block_worker in (False, True):
            page = await browser.new_page(viewport={"width": 1280, "height": 900})
            release = asyncio.Event()
            workers, errors = [], []
            page.on("worker", lambda worker: workers.append(worker.url))
            page.on("pageerror", lambda error: errors.append(str(error)))

            async def delay(route):
                await release.wait()
                await route.continue_()

            await page.route("**/api/assets/mars-global.jpg", delay)
            if block_worker:
                await page.add_init_script("window.Worker=class {constructor(){throw Error('Worker unavailable')}}")
            await page.goto(url, wait_until="domcontentloaded")
            await page.wait_for_selector('.globe-canvas[data-ready=true][data-overview-level="0"]')
            release.set()
            await page.wait_for_selector('.globe-canvas[data-overview-level="3"]')
            await page.get_by_role("button", name="Zoom in on Mars", exact=True).evaluate(
                "b=>{for(let i=0;i<8;i++)b.click()}")
            await page.wait_for_function("""()=>{
                const d=document.querySelector('.globe-canvas').dataset
                return +d.detailZoom>3 && +d.detailReady>0 && d.renderScale==='1'
            }""")
            if not block_worker:
                assert any("tileDecoder.worker" in name for name in workers), workers
            assert not errors, errors
            print("PASS preview, full texture and decoding", "without worker" if block_worker else "in worker")
            await page.close()
        await browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8003")
    asyncio.run(run(parser.parse_args().url))

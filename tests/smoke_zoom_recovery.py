"""Temporary upstream outages should clear without moving the camera."""
import argparse
import io
from urllib.parse import urlsplit

from PIL import Image
from playwright.sync_api import sync_playwright, expect


def run(url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
        errors, levels = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        stream = io.BytesIO()
        Image.new("RGB", (512, 512), (120, 115, 105)).save(stream, format="PNG")
        outage = True
        atlas = False

        def tile(route):
            endpoint = urlsplit(route.request.url)
            layer, z, _, _ = endpoint.path.split("/")[-4:]
            z = int(z)
            if layer == "ctx-global":
                levels.append(z)
            if layer == "ctx-global" and outage and z == (5 if atlas else 12):
                if "fallback=true" not in endpoint.query:
                    route.fulfill(status=503, body="Temporary error")
                    return
                z -= 1
            route.fulfill(body=stream.getvalue(), content_type="image/png",
                          headers={"X-Imagery-Source-LOD": str(z)})

        page.route("**/api/atlas/tiles/**", tile)
        page.goto(url)
        globe = page.get_by_test_id("mars-globe")
        expect(globe).to_have_attribute("data-ready", "true", timeout=60000)
        button = page.get_by_role("button", name="Zoom in on Mars", exact=True)
        button.evaluate("b=>{for(let i=0;i<40;i++)b.click()}")
        expect(globe).to_have_attribute("data-detail-zoom", "12", timeout=20000)
        page.wait_for_function("""()=>{
            const d=document.querySelector('[data-testid=mars-globe]').dataset
            return d.detailZoom==='12' && +d.detailFallback>0 && d.detailFallback===d.detailTotal
        }""")
        before = globe.get_attribute("data-camera-zoom")
        outage = False
        page.wait_for_function("""()=>{
            const d=document.querySelector('[data-testid=mars-globe]').dataset
            return +d.detailReady>0 && d.detailReady===d.detailTotal && d.detailFallback==='0'
        }""")
        assert before == globe.get_attribute("data-camera-zoom")
        assert max(levels) == 12, levels
        print("Globe recovered", globe.get_attribute("data-detail-ready"), "native tiles")
        atlas = outage = True
        page.get_by_role("button", name="2D atlas", exact=True).click()
        host = page.get_by_test_id("atlas-map")
        expect(host).to_have_attribute("data-zoom", "2")
        for z in range(3, 6):
            host.locator(".leaflet-control-zoom-in").click()
            expect(host).to_have_attribute("data-zoom", str(z))
        selector = 'img[data-tile-url*="ctx-global/5/"]'
        page.wait_for_selector(selector+'[data-source-lod="4"]')
        outage = False
        page.wait_for_function("""selector=>{
            const images=[...document.querySelectorAll(selector)]
            return images.length>0 && images.every(i=>i.dataset.sourceLod==='5' && i.naturalWidth===512)
        }""", arg=selector)
        expect(host).to_have_attribute("data-zoom", "5")
        print("Atlas recovered", host.locator(selector).count(), "native tiles")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8003")
    run(parser.parse_args().url)

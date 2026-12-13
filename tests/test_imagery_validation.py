import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from fastapi.testclient import TestClient
from algorithms.imagery_validation import valid_tile, matches_parent
from backend.main import create_app


def png():
    stream=io.BytesIO()
    Image.new("RGB",(256,256),(70,120,180)).save(stream,format="PNG")
    return stream.getvalue()


class TileValidationTests(unittest.TestCase):
    def test_unique_misplaced_tile_rejected_and_correct_ancestor_used(self):
        import numpy as np
        yy,xx=np.mgrid[:256,:256]
        pixels=(120+50*np.sin(xx/13)+40*np.cos(yy/17)).astype("uint8")
        parent=Image.fromarray(pixels)
        correct=parent.crop((128,128,256,256)).resize((256,256),Image.Resampling.BILINEAR)
        wrong=parent.crop((0,0,128,128)).resize((256,256),Image.Resampling.BILINEAR)
        def encode(image):
            stream=io.BytesIO();image.save(stream,format="PNG");return stream.getvalue()
        self.assertTrue(matches_parent(encode(correct),encode(parent),3,1))
        self.assertFalse(matches_parent(encode(wrong),encode(parent),3,1))
        base=Path(os.environ.get("LOCALAPPDATA",tempfile.gettempdir()))/"Temp/opencode"
        base.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as directory:
            root=Path(directory);folder=root/"data/processed/atlas";folder.mkdir(parents=True)
            (folder/"tiles.json").write_text(json.dumps([{
                "id":"ctx-global","matrices":["0","1"],"verify_registration":True,
                "template":"https://astro.arcgis.com/arcgis/rest/services/OnMars/CTX1/MapServer/tile/{TileMatrix}/{TileRow}/{TileCol}",
                "format":"image/png","style":"default","matrix_set":"default"}]))
            for key,image in [("0/0/1",parent),("1/1/3",wrong)]:
                path=folder/f"tiles/ctx-global/{key}.tile"
                path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(encode(image))
            with TestClient(create_app(root)) as client:
                self.assertEqual(client.get("/api/atlas/tiles/ctx-global/1/1/3").status_code,502)
                response=client.get("/api/atlas/tiles/ctx-global/1/1/3?fallback=true")
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.headers["X-Imagery-Source-LOD"],"0")
                result=Image.open(io.BytesIO(response.content)).convert("L")
                np.testing.assert_array_equal(np.asarray(result),np.asarray(correct))

    def test_failed_ancestors_checked_once_per_request(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "data/processed/atlas"
            folder.mkdir(parents=True)
            (folder / "tiles.json").write_text(json.dumps([{
                "id": "ctx-global", "matrices": list(map(str, range(13))),
                "verify_registration": True, "style": "default", "matrix_set": "default",
                "template": "https://astro.arcgis.com/arcgis/rest/services/OnMars/CTX1/MapServer/tile/{TileMatrix}/{TileRow}/{TileCol}",
                "format": "image/png"}]))
            for level in range(13):
                path = folder / f"tiles/ctx-global/{level}/0/0.tile"
                path.parent.mkdir(parents=True)
                path.write_bytes(png())
            with TestClient(create_app(root)) as client, patch("backend.main.matches_parent", return_value=False) as compare:
                response = client.get("/api/atlas/tiles/ctx-global/12/0/0?fallback=true")
                self.assertEqual(response.status_code, 502)
                self.assertLessEqual(compare.call_count, 12)
                compare.return_value = True
                self.assertEqual(client.get("/api/atlas/tiles/ctx-global/12/0/0?fallback=true").status_code, 200)

    def test_concurrent_requests_share_one_download_and_report_actual_format(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from time import sleep

        stream = io.BytesIO()
        Image.new("RGB", (256, 256), (70, 120, 180)).save(stream, format="JPEG")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "data/processed/atlas"
            folder.mkdir(parents=True)
            (folder / "tiles.json").write_text(json.dumps([{
                "id": "ctx-global", "matrices": ["0"], "style": "default", "matrix_set": "default",
                "template": "https://astro.arcgis.com/arcgis/rest/services/OnMars/CTX1/MapServer/tile/{TileMatrix}/{TileRow}/{TileCol}",
                "format": "image/png"}]))

            def upstream(url, timeout):
                sleep(.1)
                response = io.BytesIO(stream.getvalue())
                response.headers = {"content-type": "image/jpeg"}
                response.geturl = lambda: url
                return response

            barrier = Barrier(4)
            def fetch(_):
                barrier.wait(timeout=10)
                return client.get("/api/atlas/tiles/ctx-global/0/0/1",
                                  headers={"Origin": "http://127.0.0.1:5173"})

            with patch.dict(os.environ, {"LOCALAPPDATA": directory}), patch("backend.main.urlopen", side_effect=upstream) as remote:
                with TestClient(create_app(root)) as client, ThreadPoolExecutor(4) as pool:
                    results = list(pool.map(fetch, range(4)))
                self.assertEqual(remote.call_count, 1)
                for result in results:
                    self.assertEqual(result.content, stream.getvalue())
                    self.assertEqual(result.headers["content-type"], "image/jpeg")
                    self.assertIn("X-Imagery-Source-LOD", result.headers["access-control-expose-headers"])

    def test_complete_image_required_not_just_png_header(self):
        content=png()
        self.assertTrue(valid_tile(content,256))
        for length in [0,40,len(content)//2,len(content)-16]:
            self.assertFalse(valid_tile(content[:length],256))
        self.assertFalse(valid_tile(content,512))
        self.assertFalse(valid_tile(b"<html>Gateway error</html>",256))

    def test_known_repeated_image_rejected_despite_different_png_encodings(self):
        image=Image.new("RGB",(256,256),(70,120,180))
        a=io.BytesIO();b=io.BytesIO()
        image.save(a,format="PNG",compress_level=1)
        image.save(b,format="PNG",compress_level=9)
        self.assertNotEqual(a.getvalue(),b.getvalue())
        fingerprint=hashlib.sha256(image.tobytes()).hexdigest()
        with patch("algorithms.imagery_validation.BAD_CTX_PIXEL_HASHES",{fingerprint}):
            for data in [a.getvalue(),b.getvalue()]:
                self.assertFalse(valid_tile(data,256,"ctx-global"))
                self.assertTrue(valid_tile(data,256,"viking-hd"))

    def test_corrupt_disk_cache_is_replaced_from_valid_upstream(self):
        base=Path(os.environ.get("LOCALAPPDATA",tempfile.gettempdir()))/"Temp/opencode"
        base.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as directory:
            root=Path(directory)
            folder=root/"data/processed/atlas";folder.mkdir(parents=True)
            url="https://trek.nasa.gov/tiles/Mars/test/0/0/0.png"
            (folder/"tiles.json").write_text(json.dumps([{
                "id":"mola","matrices":["0"],"template":url,
                "format":"image/png","style":"default","matrix_set":"default"}]))
            cache=root/"Temp/opencode/mars-explorer-tiles";cache.mkdir(parents=True)
            target=cache/(hashlib.sha256(url.encode()).hexdigest()+".tile")
            target.write_bytes(png()[:80])
            response=io.BytesIO(png())
            response.headers={"content-type":"image/png"}
            response.geturl=lambda:url
            with patch.dict(os.environ,{"LOCALAPPDATA":str(root)}):
                with patch("backend.main.urlopen",return_value=response) as upstream:
                    with TestClient(create_app(root)) as client:
                        result=client.get("/api/atlas/tiles/mola/0/0/0")
                        self.assertEqual(result.status_code,200)
                        self.assertTrue(valid_tile(result.content,256))
                        self.assertEqual(result.headers["cache-control"],"public, no-cache")
                        client.get("/api/atlas/tiles/mola/0/0/0")
                        self.assertEqual(upstream.call_count,1)
            self.assertEqual(target.read_bytes(),png())

    def test_display_fallback_crops_its_parent_not_a_neighbour(self):
        base=Path(os.environ.get("LOCALAPPDATA",tempfile.gettempdir()))/"Temp/opencode"
        base.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as directory:
            root=Path(directory);folder=root/"data/processed/atlas";folder.mkdir(parents=True)
            (folder/"tiles.json").write_text(json.dumps([{
                "id":"mola","matrices":["0","1"],
                "template":"https://trek.nasa.gov/tiles/Mars/test/{TileMatrix}/{TileRow}/{TileCol}.png",
                "format":"image/png","style":"default","matrix_set":"default"}]))
            parent=Image.new("RGB",(256,256),"red")
            parent.paste((0,0,200),(0,128,128,256))
            stream=io.BytesIO();parent.save(stream,format="PNG")
            def upstream(url,timeout):
                data=b"truncated" if "/1/" in url else stream.getvalue()
                response=io.BytesIO(data);response.headers={"content-type":"image/png"};response.geturl=lambda:url
                return response
            with patch.dict(os.environ,{"LOCALAPPDATA":str(root)}),patch("backend.main.urlopen",side_effect=upstream):
                with TestClient(create_app(root)) as client:
                    response=client.get("/api/atlas/tiles/mola/1/1/2?fallback=true")
                    self.assertEqual(response.status_code,200)
                    self.assertEqual(response.headers["X-Imagery-Source-LOD"],"0")
                    self.assertEqual(response.headers["cache-control"],"public, no-cache")
                    image=Image.open(io.BytesIO(response.content))
                    self.assertEqual(image.getpixel((128,128))[:3],(0,0,200))
                    native = folder / "tiles/mola/1/1/2.tile"
                    native.parent.mkdir(parents=True)
                    native.write_bytes(png())
                    retry = client.get("/api/atlas/tiles/mola/1/1/2?fallback=true")
                    self.assertEqual(retry.headers["X-Imagery-Source-LOD"], "1")
                    self.assertEqual(retry.content, png())

    def test_cached_repeated_ctx_image_is_rejected_and_its_own_parent_cropped(self):
        base=Path(os.environ.get("LOCALAPPDATA",tempfile.gettempdir()))/"Temp/opencode"
        base.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as directory:
            root=Path(directory);folder=root/"data/processed/atlas";folder.mkdir(parents=True)
            template="https://astro.arcgis.com/arcgis/rest/services/OnMars/CTX/MapServer/tile/{TileMatrix}/{TileRow}/{TileCol}"
            (folder/"tiles.json").write_text(json.dumps([{
                "id":"ctx-global","matrices":["0","1"],"template":template,
                "format":"image/png","style":"default","matrix_set":"default","native_tile_size":512}]))
            bad=Image.new("RGB",(512,512),(240,0,240))
            native=io.BytesIO();bad.save(native,format="PNG")
            fingerprint=hashlib.sha256(bad.tobytes()).hexdigest()
            parent=Image.new("RGB",(512,512),"red")
            parent.paste((30,100,170),(256,256,512,512))
            ancestor=io.BytesIO();parent.save(ancestor,format="PNG")
            url=template.replace("{TileMatrix}","1").replace("{TileRow}","1").replace("{TileCol}","3")
            cache=root/"Temp/opencode/mars-explorer-tiles";cache.mkdir(parents=True)
            target=cache/(hashlib.sha256(url.encode()).hexdigest()+".tile")
            target.write_bytes(native.getvalue())
            def upstream(url,timeout):
                response=io.BytesIO(native.getvalue() if "/tile/1/" in url else ancestor.getvalue())
                response.headers={"content-type":"image/png"};response.geturl=lambda:url
                return response
            with patch.dict(os.environ,{"LOCALAPPDATA":str(root)}), \
                 patch("algorithms.imagery_validation.BAD_CTX_PIXEL_HASHES",{fingerprint}), \
                 patch("backend.main.urlopen",side_effect=upstream):
                with TestClient(create_app(root)) as client:
                    result=client.get("/api/atlas/tiles/ctx-global/1/1/3?fallback=true")
                    self.assertEqual(result.status_code,200)
                    self.assertEqual(result.headers["X-Imagery-Source-LOD"],"0")
                    self.assertEqual(result.headers["cache-control"],"public, no-cache")
                    image=Image.open(io.BytesIO(result.content))
                    self.assertEqual(image.getpixel((128,128))[:3],(30,100,170))
                    self.assertFalse(target.exists(),"Rejected original must not stay in the disk cache")

    def test_source_upgrade_never_reuses_beta_workspace_or_disk_tiles(self):
        base=Path(os.environ.get("LOCALAPPDATA",tempfile.gettempdir()))/"Temp/opencode"
        base.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as directory:
            root=Path(directory);folder=root/"data/processed/atlas";folder.mkdir(parents=True)
            template="https://astro.arcgis.com/arcgis/rest/services/OnMars/CTX1/MapServer/tile/{TileMatrix}/{TileRow}/{TileCol}"
            (folder/"tiles.json").write_text(json.dumps([{
                "id":"ctx-global","matrices":["0"],"template":template,"cache_namespace":"ctx-global-v01",
                "format":"image/png","style":"default","matrix_set":"default"}]))
            old=io.BytesIO();Image.new("RGB",(256,256),"red").save(old,format="PNG")
            stale=folder/"tiles/ctx-global/0/0/0.tile"
            stale.parent.mkdir(parents=True);stale.write_bytes(old.getvalue())
            old_url=template.replace("CTX1/","CTX/").format(TileMatrix=0,TileRow=0,TileCol=0)
            cache=root/"Temp/opencode/mars-explorer-tiles";cache.mkdir(parents=True)
            (cache/(hashlib.sha256(old_url.encode()).hexdigest()+".tile")).write_bytes(old.getvalue())
            # A valid V01 workspace entry remains usable offline.
            current=folder/"tiles/ctx-global-v01/0/0/1.tile"
            current.parent.mkdir(parents=True);current.write_bytes(png())
            def upstream(url,timeout):
                self.assertEqual(url,template.format(TileMatrix=0,TileRow=0,TileCol=0))
                response=io.BytesIO(png())
                response.headers={"content-type":"image/png"};response.geturl=lambda:url
                return response
            with patch.dict(os.environ,{"LOCALAPPDATA":str(root)}),patch("backend.main.urlopen",side_effect=upstream) as fetch:
                with TestClient(create_app(root)) as client:
                    for x in (0,1,0):
                        result=client.get(f"/api/atlas/tiles/ctx-global/0/0/{x}")
                        self.assertEqual(result.status_code,200)
                        self.assertEqual(result.content,png())
                    self.assertEqual(fetch.call_count,1)


if __name__=="__main__":
    unittest.main()

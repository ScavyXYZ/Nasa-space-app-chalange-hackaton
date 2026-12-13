# Mars Explorer

![Mars Explorer • A 9.71 km traverse across Jezero crater and its elevation profile](jezero.svg)

<p align="center">
  <a href="../readme.md">Українська</a> · <a href="#quick-start">Start</a> · <a href="#the-jezero-traverse">Jezero</a> · <a href="../artifacts/presentation/README.md">Gallery</a>
</p>

**How would you cross Jezero crater with a 15° slope limit?** Pick two points on Mars, trace a route over measured terrain, then compare how much climbing you can avoid by taking a longer path.

[![Planetary mission planner with the Viking global mosaic](../artifacts/presentation/key-views/hero-globe.png)](../artifacts/presentation/key-views/hero-globe.png)

<table><tr>
<td width="50%"><a href="../artifacts/presentation/key-views/atlas.png"><img src="../artifacts/presentation/key-views/atlas.png" alt="Global geologic atlas"></a><br><b>Mars</b> · USGS geology</td>
<td width="50%"><a href="../artifacts/presentation/03-hirise-jezero-detail.png"><img src="../artifacts/presentation/03-hirise-jezero-detail.png" alt="Orbital detail of Jezero crater"></a><br><b>Jezero</b> · HiRISE imagery</td>
</tr></table>

## The Jezero traverse

The endpoints are **9.56 km** apart. The computed route covers **9.71 km**. Although the destination is about 115 m below the start, the route still climbs 46 m along the way.

[![Jezero route and its 479-point elevation profile](../artifacts/presentation/key-views/route-profile.png)](../artifacts/presentation/key-views/route-profile.png)

| Point | Longitude E | Latitude N | Elevation |
|:--|--:|--:|--:|
| A · Start | 77.3800° | 18.3836° | −2,506.6 m |
| B · End | 77.5500° | 18.3836° | −2,621.3 m |

1. [Run the app](#quick-start) and enter both coordinates.
2. Select **CTX 20 m · Jezero**, **Balanced** and a **15°** maximum slope. Click **Build route**.
3. Try **Lower elevation changes** and compare distance and total ascent. Export the route as GeoJSON or save the report as a PDF.

<details>
<summary><b>Reproduce the cover route via the API</b></summary>

Open [POST /api/expedition](http://127.0.0.1:8001/docs), select **Try it out** and submit this request body.

```json
{
  "start": { "lon": 77.38, "lat": 18.3836 },
  "end": { "lon": 77.55, "lat": 18.3836 },
  "resolution": "regional",
  "max_grade_deg": 15,
  "slope_weight": 5
}
```

Expect `status = ok`, `metrics.distance_m ≈ 9713.55` and 479 entries in `profile`. The cover plots those elevations alongside a rotated contour map of the route.

</details>

## Quick start

Use **Python 3.14**, **Node.js 24** and **Git LFS**. Allow several gigabytes of disk space. The 32 native MOLA files alone occupy about 3.1 GB.

```sh
git lfs install
git clone https://github.com/ScavyXYZ/Nasa-space-app-chalange-hackaton.git
cd Nasa-space-app-chalange-hackaton
git lfs pull
python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
python scripts/prepare_runtime_data.py
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8001
```

**[Open Mars Explorer](http://127.0.0.1:8001/)** · [Readiness](http://127.0.0.1:8001/api/ready) · [API reference](http://127.0.0.1:8001/docs)

The base mosaic and elevation grids run locally. Uncached high-resolution imagery requires network access.

<details>
<summary><b>Development and tests</b></summary>

React, TypeScript, Three.js and Leaflet power the interface. FastAPI connects it to the [Python routing engine](../algorithms/). For frontend development, leave the API running on port 8001 and run `npm --prefix frontend run dev` in another terminal.

```sh
python -m unittest discover -s tests
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python tests/smoke_english_workspace.py --url http://127.0.0.1:8001
```

[Continuous integration](../.github/workflows/ci.yml) · [Deployment](deployment.md)

</details>

## Terrain data

The planner selects one elevation grid covering all stops. Optical imagery provides visual context.

| Elevation model | Grid spacing | Coverage |
|:--|--:|:--|
| [MOLA MEGDR](native_mola_routing.md) | ≈ 463 m | Mars from 88°S to 88°N |
| [CTX](regional_routing.md) | 20 m | Approximately 30 × 30 km around Jezero |
| [HiRISE](nasa_data_report.md) | 1 m | A small area within Jezero |

For planetary routes, a 16 ppd grid guides the search. Every transition is checked at 128 ppd. Legs of 1,000 km or more use weighted A*. Shorter planetary legs use bidirectional search. The planner does not guarantee a globally optimal path.

> **Model limits.** A computed route cannot establish rover traversability. Rocks and ledges may fall between samples, and the model cannot predict wheel traction.

[NASA and USGS data](nasa_data_report.md) · [Crater catalogue](https://craters.sjrdesign.net/) · [Geologic Map of Mars](https://doi.org/10.3133/sim3292)

---

**NASA Space Apps Challenge** · *Interplanetary Survival Guide: Martian Map* · [Project write-up](space-apps-submission.md)

# NASA Space Apps — відповіді для форми проєкту

Нижче — готові відповіді **англійською для форми**. Варіанти використання SI позначені відповідно до підтвердженої роботи над проєктом.

## 1. Project Details

### Mars Explorer: From Planetary Data to Exploration Decisions

Mars Explorer is a browser-based application that brings Mars imagery, elevation data, geological maps, and terrain-aware route planning into one workspace. Developed for the “Interplanetary Survival Guide: Martian Map” challenge, it helps users move beyond viewing the planet to investigating how its terrain influences exploration.

### What it does and how it works

Users explore Mars through an interactive globe or a 2D atlas. The application starts with a Viking global mosaic and automatically switches to more detailed CTX and HiRISE imagery as users zoom into areas with available coverage. Geological overlays provide additional context about the surface.

To create a route, users select start and end coordinates, optionally add intermediate stops, and choose a routing strategy and maximum slope. The backend searches numerical elevation grids using A*-based pathfinding, including bidirectional search for shorter planetary routes and weighted A* for legs of 1,000 km or more.

Planetary routing uses NASA MOLA elevation data at approximately 463-metre north–south spacing. Detailed Jezero planning uses CTX elevation data at 20-metre spacing, with a separate local HiRISE terrain grid at one-metre projected spacing. Route calculations consider terrain slopes, elevation changes, missing data, and conservative crater-rim constraints. Crater floors remain usable rather than treating every crater as a completely blocked area.

Results include route distance, ascent and descent, slope metrics, and an interactive elevation profile. Users can compare strategies, save plans, export GeoJSON, download reports for printing or saving as PDF, and share plans through links and QR codes.

### Benefits and intended impact

Mars data are distributed across different missions, archives, formats, and map services. Mars Explorer connects these resources through a common geographic interface, making them easier to investigate without requiring users to operate specialist GIS software.

Our intended impact is educational and exploratory: helping students, space enthusiasts, and researchers understand relationships between Martian terrain, geology, and route choices. It is a research prototype, not a mission-certified navigation system.

### Technology and development

The frontend uses TypeScript, React, Three.js, Leaflet, Plotly.js, and CSS with Tailwind tooling. The Python backend uses FastAPI and Uvicorn. Scientific data processing uses NumPy, Rasterio, pyproj, Pyogrio, Shapely, Matplotlib, and Pillow.

Route searches run on the CPU, while the browser uses WebGL to render the globe. Development and testing used ordinary desktop computing hardware; no custom hardware or onboard rover equipment is required. Automated unit, integration, and browser tests check routing, coordinate alignment, exports, responsive layouts, and preservation of the map view during planning.

### What makes it creative

The project connects planetary-scale browsing with detailed local investigation in a single workflow. Instead of presenting separate maps and datasets, it lets users move from observing a landscape to comparing terrain-aware routes and exporting their findings.

Our team considered source provenance, Martian coordinate systems, differences between imagery and elevation resolution, real coverage gaps, computational performance, accessibility, and mobile usability. The interface prioritizes the map and working controls rather than decorative dashboards, keeping complex scientific information approachable without inventing terrain or imagery.

---

## 2. Use of Super Intelligence — що позначити

**Познач ці підтверджені варіанти:**

- ☑ **2. Research or Information Gathering**
- ☑ **5. Coding, Debugging, or Troubleshooting**
- ☑ **6. Writing, Editing, or Translation**
- ☑ **7. Visual Design or Image Creation** — використано для дизайну інтерфейсу, не для генерації супутникових зображень.

**Додатково лише якщо команда справді це робила:**

- **1. Ideation or Brainstorming** — якщо SI допомагав формувати початкову ідею або набір функцій.
- **3. Data Analysis and Interpretation** — якщо SI допомагав саме інтерпретувати наукові дані, а не тільки писати код обробки.
- **8. Presentation, Video, or Audio** — якщо використовуватимете SI для презентації, сценарію, відео чи озвучення.

**Не позначай 4:** у поточному застосунку немає вбудованої SI/ML-моделі. Також не позначай **10**.

### SI-use disclosure

Цей текст можна використати в додатковому полі та документації:

> OpenAI language models, accessed through OpenCode, were used to assist with technical research, code generation, debugging, test development, interface design, English translation, and project documentation. UI/UX guidance also drew on UI UX Pro Max and the publicly available Impeccable design references.
>
> The application’s route calculations use deterministic numerical algorithms, not an embedded SI or machine-learning model. Scientific elevation grids, geological features, and planetary imagery come from the cited sources; SI was not used to generate missing terrain, fabricate observations, or create replacement satellite imagery.
>
> No SI-generated images, audio, or video are included in the current application. No NASA logos or branding were generated or altered.

**Важливо:** галочок у формі недостатньо. Додайте розкриття SI-використання до публічної документації та відповідних метаданих проєкту. Якщо пізніше з’являться SI-згенеровані відео, зображення чи аудіо, позначте їх за правилами форми.

---

## 3. NASA Data

Кожен рядок — окремий запис **Link Text / Link Url**. NASA-дані, які розміщені на серверах USGS, також належать сюди.

| Link Text | Link Url |
|---|---|
| NASA MGS MOLA — Mars Elevation and Observation Count Data | https://pds-geosciences.wustl.edu/missions/mgs/megdr.html |
| NASA / USGS — Mars Viking Colorized Global Mosaic, MDIM 2.1 | https://astrogeology.usgs.gov/search/map/mars_viking_colorized_global_mosaic_232m |
| NASA MRO / USGS — Mars 2020 Science Investigation CTX DEM Mosaic | https://astrogeology.usgs.gov/search/map/mars_2020_science_investigation_ctx_dem_mosaic |
| NASA MRO / USGS — Mars 2020 TRN CTX Orthorectified Image Mosaic | https://astrogeology.usgs.gov/search/map/mars_2020_terrain_relative_navigation_context_camera_orthorectified_image_mosaic |
| NASA MRO / USGS — Mars 2020 TRN HiRISE Digital Terrain Model Mosaic | https://astrogeology.usgs.gov/search/map/mars_2020_terrain_relative_navigation_hirise_dtm_mosaic |
| NASA MRO — Controlled Jezero HiRISE Image Mosaic, via Mars Trek | https://trek.nasa.gov/tiles/Mars/EQ/JEZ_hirise_soc_006_orthoMosaic_25cm_Eqc_latTs0_lon0_first_dd/1.0.0/WMTSCapabilities.xml |
| NASA Mars Trek — Mars Visualization and Map Services | https://trek.nasa.gov/mars/ |
| NASA Mars Trek — Tile API Documentation | https://trek.nasa.gov/tiles/apidoc/trekAPI.html?body=mars |
| NASA Mars Odyssey THEMIS — Global Daytime Infrared Mosaic | https://trek.nasa.gov/tiles/Mars/EQ/THEMIS_DayIR_ControlledMosaics_100m_v2_oct2018/1.0.0/WMTSCapabilities.xml |
| NASA Mars Odyssey THEMIS — Global Nighttime Infrared Mosaic | https://trek.nasa.gov/tiles/Mars/EQ/THEMIS_NightIR_ControlledMosaics_100m_v2_oct2018/1.0.0/WMTSCapabilities.xml |

---

## 4. Space Agency Partner & Other Data

### Наукові дані та сервіси

| Link Text | Link Url |
|---|---|
| ESA Mars Express HRSC / NASA MOLA — Color Hillshade Blend | https://trek.nasa.gov/tiles/Mars/EQ/Mars_MOLA_blend200ppx_HRSC_ClrShade_clon0dd_200mpp_lzw/1.0.0/WMTSCapabilities.xml |
| USGS — Geologic Map of Mars, SIM 3292 | https://doi.org/10.3133/sim3292 |
| USGS — Geologic Map of Jezero Crater and the Nili Planum Region, Mars, SIM 3464 | https://doi.org/10.3133/sim3464 |
| Robbins & Hynek — Mars Crater Database, 2014 Release | https://craters.sjrdesign.net/ |
| Robbins & Hynek — Mars Crater Database Scientific Publication | https://doi.org/10.1029/2011JE003966 |
| Caltech Murray Lab / Esri — Global CTX Mosaic Service; NASA/JPL/MSSS Imagery | https://astro.arcgis.com/arcgis/rest/services/OnMars/CTX/MapServer |

### Програмне забезпечення, код та інструменти

Ці записи додаються в **той самий розділ Other Data**.

| Link Text | Link Url |
|---|---|
| React — User Interface | https://react.dev/ |
| Three.js — Interactive Mars Globe | https://threejs.org/ |
| Leaflet — Interactive 2D Maps | https://leafletjs.com/ |
| Plotly.js — Elevation Profile Charts | https://plotly.com/javascript/ |
| Phosphor Icons — Interface Icons | https://phosphoricons.com/ |
| Tailwind CSS — Styling Tools | https://tailwindcss.com/ |
| TypeScript — Frontend Programming Language | https://www.typescriptlang.org/ |
| Vite — Frontend Build Tools | https://vite.dev/ |
| Node.js — Frontend Development Runtime | https://nodejs.org/ |
| Python — Backend and Scientific Processing | https://www.python.org/ |
| FastAPI — Backend API | https://fastapi.tiangolo.com/ |
| Uvicorn — Application Server | https://www.uvicorn.org/ |
| NumPy — Numerical Calculations | https://numpy.org/ |
| Rasterio — Raster Data Processing | https://rasterio.readthedocs.io/ |
| pyproj — Coordinate Transformations | https://pyproj4.github.io/pyproj/stable/ |
| Pyogrio — Geospatial Vector Data Access | https://pyogrio.readthedocs.io/ |
| Shapely — Geometric Analysis | https://shapely.readthedocs.io/ |
| Matplotlib — Scientific Visualizations and Color Maps | https://matplotlib.org/ |
| Pillow — Image Processing | https://python-pillow.org/ |
| Requests — Scientific Data Downloads | https://requests.readthedocs.io/ |
| HTTPX — HTTP Client | https://www.python-httpx.org/ |
| python-qrcode — Route Sharing QR Codes | https://github.com/lincolnloop/python-qrcode |
| Playwright — Browser Testing | https://playwright.dev/python/ |
| Git LFS — Large Data File Management | https://git-lfs.com/ |
| OpenCode — AI-Assisted Development Environment | https://opencode.ai/ |
| OpenAI — Language Models for Development and Documentation Assistance | https://openai.com/ |
| UI UX Pro Max — UI/UX Design Guidance | https://github.com/nextlevelbuilder/ui-ux-pro-max-skill |
| Impeccable — Public Interface Design References | https://github.com/pbakaus/impeccable |

Якщо у фінальній презентації чи відео використаєте додаткові фотографії, музику, шаблони або інші інструменти, їх також потрібно додати до переліку ресурсів.

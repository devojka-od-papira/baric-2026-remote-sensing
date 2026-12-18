# Barič 2026: what the satellites saw

**English** · [Srpski](README.sr.md)

Open, reproducible remote sensing analysis of the explosion and fire at the Barič
industrial complex near Belgrade, Serbia (44.65° N, 20.25° E), on the night of
12 December 2026. The study combines freely available satellite data from several
missions to reconstruct what was observable from orbit before, during and after
the event.

**Interactive 3D viewer:** [`docs/`](docs/) (CesiumJS, English / Serbian).

## Contents

| Module | Data | Question |
|---|---|---|
| `baric.passes`, `baric.acquisitions` | CelesTrak GP elements, SGP4, ASF / CDSE scene catalogues | Which Earth observation satellites could image Barič between 12 and 20 December, and did Sentinel-1/2 actually record a scene? |
| `baric.meteosat` | EUMETSAT SEVIRI / FCI (3.9 µm), MTG LI | What did geostationary sensors record during the night (01:30–05:30 UTC)? |
| `baric.firms_passes` | NASA FIRMS VIIRS / MODIS NRT | In which passes were active fires detected, and in which not? |
| `baric.s2_change` | Sentinel-2 L2A | Where did the surface change (dNBR)? |
| `baric.hyp3_jobs`, `baric.coherence` | Sentinel-1 SLC via ASF HyP3 | Where did interferometric coherence drop? |
| `baric.hyp3_jobs`, `baric.rtc_change` | Sentinel-1 RTC via ASF HyP3 | Did radar backscatter change at the site? |
| `baric.exposure`, `baric.exposure_maps` | Overture Maps (OSM, Microsoft), HRSL population, Copernicus DEM | What stood and who lived within 500 m, 1 km and 2 km of the complex? |
| `baric.timeline` | Outputs of all modules above | What did each sensor record, and when (UTC, with uncertainty)? |
| `docs/` | All of the above | 3D visualisation on a globe |

## Repository structure

```
archive/          frozen inputs used for the results (GP elements, FIRMS CSVs, scene catalogues)
docs/             CesiumJS web viewer (GitHub Pages) and its data layers in docs/data/
outputs/          result tables and figures
src/baric/        Python package
tests/            unit tests (pip install -e ".[test]" && pytest)
data/             downloaded raw data (not tracked; created by the scripts)
```

## Installation

Requires Python 3.11 or newer. Orbit propagation uses `orbit_explorer` from the
companion project *satellite-orbit-explorer*, installed from a local clone.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ../satellite-orbit-explorer
pip install -e ".[eo]"          # the [eo] extra is needed for EUMETSAT, Sentinel-1 and Sentinel-2 processing
```

Without installing the package, prefix commands with `PYTHONPATH=src`.

Credentials are never stored in the repository. EUMETSAT Data Store access uses
the EUMETSAT account login (API v2, OAuth2, eumdac >= 4.0). Log in once; eumdac
saves a refreshable token in `~/.eumdac/tokens`:

```bash
eumdac auth --interactive     # prompts for the EUMETSAT username and password
python -m baric.meteosat diagnose   # should report "login: oauth2-token"
```

Accounts that sign in with Google have no EUMETSAT password; use
`python -m baric.meteosat login-browser` instead of `eumdac auth`. It opens the
EUMETSAT sign-in in the browser and asks you to paste the final address
(`https://api.eumetsat.int/cli#...`) back into the terminal. That address holds a
one-time code: paste it only into the terminal, never share it.

For non-interactive use, `EUMDAC_USER` and `EUMDAC_PW` can be set in the
environment or in a local, git-ignored `.env` file (see `.env.example`). The legacy
consumer key and secret (`EUMETSAT_CONSUMER_KEY`, `EUMETSAT_CONSUMER_SECRET`,
API v1) are used only when neither is available; EUMETSAT has replaced them with
the account login, and downloads with them can be refused (HTTP 403) even with
active data licences.

The NASA Earthdata token for ASF HyP3 is requested interactively at runtime.

## Workflow and results

### 1. Satellite passes

`orbit_explorer` currently reads `data/inputs/` relative to the working directory,
so this step is run from the satellite-orbit-explorer root:

```bash
cd ../satellite-orbit-explorer
python -m baric.passes ../baric-2026-remote-sensing/archive/gp/2026-12-13T0354Z ../baric-2026-remote-sensing/outputs/
```

Propagates frozen GP elements (snapshot of 13 Dec 2026, see `retrieved_utc.txt`) for Sentinel-1/2,
Landsat 8/9, NOAA-20/21 and Suomi NPP, and flags passes in which Barič was inside
the approximate instrument swath (Sentinel-1 right-looking geometry and daylight
for optical sensors are taken into account).
Outputs: `outputs/baric_passes.csv`, `outputs/baric_passes_in_swath.csv`,
`outputs/baric_passes.czml`.

A pass with Barič in the swath does not mean that a scene exists: Sentinel-1 does
not record on every pass, and a scene may not yet be published.
`baric.acquisitions` (run automatically by `baric.passes`, or on its own) compares
every Sentinel-1 / Sentinel-2 pass with the scene catalogues in `archive/catalog/`
and adds the columns `acquired` (`yes` / `no` / `unknown`), `scene_id` and
`catalog`. `unknown` means that no catalogue covers the pass time (including the
24 h before retrieval, for scenes not yet published); VIIRS passes are always
`unknown` here and are covered by `baric.firms_passes`. The viewer draws a short
segment for each Sentinel-1/2 pass: solid for a catalogued scene, dashed grey for
none, dotted white for unknown.

```bash
python -m baric.acquisitions outputs/ archive/catalog/ docs/data/
```

Example: Sentinel-1D passed on 12 Dec at 04:54:10 UTC with Barič 347 km from
nadir, just inside the approximate IW swath used by `baric.passes`, but no scene
covers Barič. ASF searches on 18 Dec 2026 (`archive/catalog/2026-12-18T1106Z/`)
show that Sentinel-1D did record IW scenes on that orbit (relative orbit 51), but
the eastern edge of the nearest scene footprint
(`S1D_IW_SLC__1SDV_20261212T045355_..._1990`) lies about 18 km west of Barič, and
no Sentinel-1 product of 12 Dec contains the site. The swath limits in
`baric.passes` are approximate, which matters most for passes near a swath edge.
The first post-event Sentinel-1 scene is S1C on 13 Dec, 04:45 UTC. Sentinel-1D on
15 Dec (16:25 UTC) and Sentinel-1A on 16 Dec (16:38 UTC) were also in the swath
without a scene; every Sentinel-2 pass from 13 to 16 Dec has a scene.

### 2. Geostationary observations (EUMETSAT)

```bash
python -m baric.meteosat collections        # check access
python -m baric.meteosat download li
python -m baric.meteosat analyze li         # -> outputs/baric_li_night.csv, docs/data/li_baric.geojson
python -m baric.meteosat download seviri    # or fci
python -m baric.meteosat analyze seviri     # -> outputs/baric_seviri_night.csv/.png/.gif, docs/data/seviri_baric.geojson
python -m baric.meteosat diagnose           # troubleshooting for HTTP 403 on download
```

The MTG Lightning Imager recorded five flashes on 12 December between
02:40:37 and 02:44:26 UTC (03:40–03:44 local time), about 8 km east-south-east
of the plant; the strongest lasted 3 s (617 events). No other LI activity was
recorded within 412 km that night (the nearest was over the Adriatic), so the
flashes are unlikely to be lightning and are consistent with an explosion or fire.
The ~8 km offset is of the order of one LI pixel at this latitude. Parallax does
not explain it: correcting a ground source placed at cloud-top height would move
it north-east, away from the plant (about 11 km for 5 km height).

Reported time of the event (`baric.EVENT_REPORTED_UTC`): these are times taken from
public statements, not times established by this analysis (sources accessed
18 Dec 2026). The Seismological Survey of Serbia
[reported](https://www.seismo.gov.rs/Eksplozija.pdf) more than ten detonations
within 15 minutes starting from 02:38 UTC (03:38 local time), the strongest at
02:40:37 UTC (03:40:37 local). The Ministry of Interior
[reported](https://www.novosti.rs/drustvo/vesti/1680015/zvanicno-oglasio-mup-eksploziji-namenskoj-prva-iskra-baric) that the Belgrade fire
brigade received the first call about an explosion at 02:14 UTC (03:14 local);
that is the time of the call, not of the explosion. Media citing residents give
about 02:30 UTC (03:30 local). The repository uses 02:38 UTC as the approximate
reference time. The first LI flash (02:40:37 UTC) falls in the same second as the
strongest reported detonation; the reported time is given to the second and its
exact definition (origin time or arrival at a station) is not stated. The analysis
window starts at 01:30 UTC, before all of the reported times.

### 3. Active fires (FIRMS)

```bash
python -m baric.firms_passes archive/firms outputs/   # -> outputs/baric_firms_passes.csv
```

`archive/firms/` holds two snapshots of the NASA FIRMS NRT files for Europe (rolling
7 days), retrieved 13 Dec 2026, 04:39 UTC and 18 Dec 2026, 11:03 UTC. For every
VIIRS / MODIS pass predicted by `baric.passes` from 12 Dec, 02:00 UTC, the module
counts FIRMS detections within 5 km of 44.6558° N, 20.2632° E and within ±10 min
of the pass. A pass is marked `in_archive` only if a snapshot holds data from that
satellite around the pass time (estimated from its earliest and latest record),
`not_in_archive` otherwise, and `no_data_for_satellite` when the files of that
satellite are empty.

| Time (UTC) | Satellite | Distance from nadir | FIRMS detections within 5 km |
|---|---|---:|---|
| 12 Dec 10:33:40 | NOAA-21 | 1048 km | 2 (FRP 78 and 32 MW) |
| 12 Dec 11:13:40 | Suomi NPP | 649 km | no data |
| 12 Dec 11:30:50 | NOAA-20 | 123 km | 0 |
| 12 Dec 12:13:50 | NOAA-21 | 874 km | 0 |
| 12 Dec 12:49:20 | Suomi NPP | 1207 km | no data |
| 12 Dec 23:46:50 | NOAA-20 | 1169 km | 0 |
| 13 Dec 00:30:00 | NOAA-21 | 166 km | 2 (FRP 6.9 and 5.0 MW) |
| 13 Dec 00:31:40 | Suomi NPP | 517 km | no data |
| 13 Dec 01:27:10 | NOAA-20 | 776 km | 1 (FRP 6.2 MW) |
| 13 Dec 02:06:40 | Suomi NPP | 1287 km | no data |

FIRMS detected heat at the site in three passes: NOAA-21 on 12 Dec at 10:34 UTC
and, in the night that followed, NOAA-21 at 00:30 and NOAA-20 at 01:28 UTC on
13 Dec. In three other NOAA passes on 12 Dec (11:30, 12:13 and 23:46 UTC) and in
every NOAA pass in the archive from 13 Dec, 10:15 UTC to 18 Dec, 01:33 UTC there was
no detection within 5 km. A pass without a detection can have several reasons,
for example cloud, smouldering below the detection threshold, a large viewing
angle or NRT processing delay; the data do not show which applies. The Suomi NPP
files are empty in both snapshots, so Suomi NPP passes are "no data", not "no
detection". The 13 Dec detections are only in the second snapshot: the first one
ended before those passes. The FIRMS NRT files have no `type` column (it exists
only in the standard archive product), so the detections carry no
FIRMS classification of the source; all five are flagged `daynight` D (12 Dec) or N
(13 Dec), with confidence high (78 MW) or nominal (the others).

### 4. Pre/post-event imagery

Scene catalogues are in `archive/catalog/` (ASF for Sentinel-1 SLC, Copernicus
Data Space Ecosystem for Sentinel-2 L2A).

| | Pre-event | Post-event |
|---|---|---|
| Sentinel-2 (tile 34TDQ) | S2C 1 Dec (tile cloud cover 4%), S2B 9 Dec (21%) | S2A 13 Dec (19%), S2C 14 Dec (51%), S2A/S2B 16 Dec |
| Sentinel-1 descending, relative orbit 153 | S1C 1 Dec, S1D 7 Dec, 04:45 UTC | S1C 13 Dec, 04:45 UTC |
| Sentinel-1 ascending, relative orbit 175 | S1C 2 Dec, S1D 8 Dec, 16:32 UTC | S1C 14 Dec, 16:32 UTC |

**Sentinel-1 coherence**

```bash
python -m baric.hyp3_jobs submit            # INSAR_GAMMA pairs
python -m baric.hyp3_jobs download          # -> data/hyp3/
python -m baric.coherence data/hyp3/corr outputs/
```

Outputs: `outputs/baric_coherence.png`, `outputs/baric_coherence.csv` and the
viewer layer `docs/data/coherence_loss_desc.png`. Coherence in the 7–13 Dec pair
dropped across the whole 8 × 8 km subset (most likely weather or soil conditions),
and somewhat more at the site than in the surroundings; on its own this is not
evidence of damage. RTC backscatter jobs for a pre/post comparison:
`python -m baric.hyp3_jobs rtc`, then `python -m baric.hyp3_jobs download rtc`.
The Earthdata token is read from `EARTHDATA_TOKEN` (environment or the git-ignored
`.env`); without it the commands prompt for it.
Each RTC scene is a ~3.7 GB zip, so `download rtc` handles one product at a time:
it downloads the zip, keeps only the VV and VH bands clipped to 20 × 20 km around
the FIRMS detection (`data/hyp3/rtc/`, ~15 MB per band) and deletes the zip. RTC
zips already in `data/hyp3/` are clipped and deleted first. Peak disk use is one
zip (~4 GB); re-running skips products that are already clipped. Anything outside
the clip is not kept, so a wider area needs a new download.

**Sentinel-1 backscatter change (RTC)**

```bash
python -m baric.hyp3_jobs download rtc               # -> data/hyp3/rtc/
python -m baric.rtc_change data/hyp3/rtc outputs/
```

Outputs: `outputs/baric_rtc_change.png` and `outputs/baric_rtc_change.csv`. Each
track compares one pre-event and one post-event scene on the same relative orbit
(descending 153: 7 → 13 Dec; ascending 175: 8 → 14 Dec); change = post − pre in dB.
The mean change within 300 m of the FIRMS detection is ranked against the same mean
for 144 discs of 300 m placed across the 2–5 km ring:

| Track | Pol. | Change at site (dB) | Ring discs, 5th–95th percentile (dB) | Site percentile |
|---|---|---|---|---|
| descending 153 | VV | +0.14 | −2.44 to +0.04 | 95.8 |
| descending 153 | VH | +0.55 | −3.17 to +0.33 | 96.5 |
| ascending 175 | VV | +0.86 | −0.68 to +1.66 | 91.7 |
| ascending 175 | VH | +2.29 | +0.44 to +3.47 | 84.0 |

On the descending track the site is near the top of the range of its surroundings;
on the ascending track it is within the range. The change maps also show a small
patch of increased backscatter just west of the 300 m circle in both tracks.
Limits: a backscatter change shows that the radar return changed, not why. Moisture,
rain, frost, vegetation, field work and wind on water also change it, and the two
tracks differ in overall level (the ring mean is −1.4 dB on one and +0.2 dB on the
other). Pre and post scenes come from two satellites (S1D, S1C); layover and shadow
are not masked; one pair per track gives no estimate of normal week-to-week change at
the site itself.

**Spectral change (dNBR), Sentinel-2**

```bash
python -m baric.s2_change data/s2 outputs docs/data 2026-11-24
python -m baric.s2_change data/s2 outputs - 2026-11-21     # control with a second pre-event date
```

Input: Copernicus Browser exports `data/s2/baric_<date>_raw.zip`. The 1 Dec scene
is 86% snow-covered and is not used. The strongest dNBR (0.93–0.98) is at
44.6558° N, 20.2632° E, along the eastern part of the complex, with about 2.3 ha
continuously above dNBR 0.27. The location is the same for both pre-event dates.
The result is described as spectral change, not as burned area: burn-severity
classes (such as USGS) are calibrated for vegetation fires, while on an industrial
site and in a village in December dNBR is also changed by debris, soot, removed
roofs and moisture. dNBR on built-up land is not a measure of fire severity.
`baric.s2_burn` remains as an alias of `baric.s2_change` for older commands.

### 5. 3D viewer

`docs/` is a CesiumJS viewer showing satellite tracks from the CZML file, FIRMS
detections, MTG LI flashes, the SEVIRI 3.9 µm hot pixel (whole pixel footprint), Sentinel-1 coherence loss and Sentinel-2 spectral change (dNBR). The
interface is available in English and Serbian (toggle in the panel, or `?lang=en`
/ `?lang=sr` in the URL).

```bash
python -m http.server -d docs 8000          # http://localhost:8000
```

GitHub Pages: Settings → Pages → Deploy from branch → `main` / `docs`.

### 6. Exposure within 500 m, 1 km and 2 km

```bash
pip install -e ".[exposure]"
python -m baric.exposure_maps               # tables, GeoJSON and figures in outputs/
```

Notebook: [`notebooks/exposure.ipynb`](notebooks/exposure.ipynb).

These figures describe **exposure**: what stood and who lived near the complex.
They are not estimates of casualties or damage, which come only from official sources.

Zones are measured from the boundary of the complex (OSM land-use polygon
„Прва Искра“ and adjacent industrial polygons, about 82 ha), excluding the complex
itself, as in land-use planning around hazardous sites (Seveso III, Art. 13).
The 500 m, 1 km and 2 km zones are descriptive distances from the boundary of the
complex; they are not tied to any assumption about the quantity or type of material
on site.
A second set of zones around the FIRMS fire location is in the same table.

| Zone from site boundary | Buildings | Modelled residents (HRSL) | of whom 60+ | of whom under 5 |
|---|---:|---:|---:|---:|
| 0–500 m | 1,045 | ≈ 1,720 | ≈ 380 | ≈ 80 |
| 500–1000 m | 1,782 | ≈ 2,940 | ≈ 650 | ≈ 140 |
| 1000–2000 m | 2,116 | ≈ 3,790 | ≈ 860 | ≈ 180 |
| **0–2000 m** | **4,943** | **≈ 8,450** | **≈ 1,900** | **≈ 400** |

The nearest school (OŠ „14. oktobar“) is about 365 m from the site boundary and
the nearest kindergarten about 641 m; the nearest healthcare facility is about
2.9 km away in Obrenovac. The complex and the
adjacent part of the village lie on the Sava floodplain (about 65–80 m a.s.l. in the
surface model), with no rising ground between the site and the nearest houses. The
higher zone maxima in the table (up to about 150–210 m) come from the hills south of
the village and from buildings and trees in the surface model.

![Exposure map](outputs/baric_exposure_map.png)

Outputs: `outputs/baric_exposure_zones.csv` (both zone sets, facility counts,
terrain), `baric_exposure_nearest.csv`, `baric_exposure_facilities.geojson`,
`baric_exposure_zones.geojson`, `baric_exposure_site.geojson`,
`baric_exposure_map.png`, `baric_exposure_population.png` and the interactive
`baric_exposure_map.html`.

Limitations:

- HRSL models where people lived around 2020; it is not a count of who was at home
  that night. It also assigns residents to some buildings inside the complex, which
  inflates the first 500 m of the fire-location zones; the main table therefore
  excludes the complex. GHSL GHS-POP was not reachable when this was run; pass a
  locally downloaded raster as `run(ghsl_path=...)` to add a `population_ghsl`
  column for comparison.
- Building counts include outbuildings (garages, sheds) and are not households.
  Most Microsoft footprints carry no use tag, so the nearest homes are probably
  closer than the nearest building tagged residential in OSM (277 m).
- Copernicus DEM is a surface model that includes trees and buildings.
- The OSM polygon need not match the legal site boundary or the layout of storage
  buildings; a Seveso-style analysis needs the official site plan.
- Names are kept only for OSM public facilities. Names of businesses and private
  practices from Overture places are not stored.

### 7. Timeline

```bash
python -m baric.timeline outputs/ docs/data/
```

Collects the existing outputs into one table of observations in UTC
(`outputs/baric_timeline.csv`), a figure (`outputs/baric_timeline.png`) and a
viewer layer (`docs/data/timeline.json`, EN/SR labels, shown on the viewer's time
bar). It downloads nothing and re-runs no analysis; a source whose input is missing
(for example FCI, not yet analysed) is skipped with a warning. Columns: `start_utc`,
`end_utc` (ISO 8601, Z), `start_local` (CET, for reference only), `source`,
`instrument`, `kind` (`detection` / `no_detection` / `acquisition` / `reported`),
`value`, `unit`, `distance_km`, `time_source`, `note`. Rows state what a sensor
recorded and when, not why; SEVIRI cycles are listed as acquisitions with the
measured 3.9 µm anomaly, without a detection threshold.

![Timeline](outputs/baric_timeline.png)

Each observation is an interval whose width is its time uncertainty, which differs
by source: reported times span the precision they were given with (a minute for
02:14 and 02:38 UTC, one second for 02:40:37 UTC, 15 min for the reported series);
LI flashes span start (to 1 s) plus duration; SEVIRI gives the line time from the
file for the peak cycle (02:40:59 UTC) and an estimate (cycle start + 9.5–11.5 min)
for the others; VIIRS passes are predicted times ±1 min (passes outside the FIRMS
archive are left out); Sentinel-1 scenes use the catalogue start and stop;
Sentinel-2 uses the datatake start plus up to 10 min until the site is sensed.

## Data sources and licences

Code is released under the [MIT licence](LICENSE). Data remain subject to the
licences of their providers: CelesTrak, EUMETSAT, NASA FIRMS, Copernicus
(Sentinel-1, Sentinel-2) via ASF and the Copernicus Data Space Ecosystem, and
OpenStreetMap contributors; exposure layers also use Overture Maps
(CDLA-Permissive-2.0, Microsoft ML Buildings), Meta/CIESIN HRSL (CC BY 4.0) and
Copernicus DEM GLO-30 (© DLR, © Airbus, ESA licence).

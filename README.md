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
| `baric.passes` | CelesTrak GP elements, SGP4 | Which Earth observation satellites could image Barič between 12 and 20 December? |
| `baric.meteosat` | EUMETSAT SEVIRI / FCI (3.9 µm), MTG LI | What did geostationary sensors record during the night (01:30–05:30 UTC)? |
| FIRMS archive | NASA FIRMS VIIRS / MODIS NRT | Were active fires detected? |
| `baric.s2_burn` | Sentinel-2 L2A | Where did the surface change (dNBR)? |
| `baric.hyp3_jobs`, `baric.coherence` | Sentinel-1 SLC via ASF HyP3 | Where did interferometric coherence drop? |
| `docs/` | All of the above | 3D visualisation on a globe |

## Repository structure

```
archive/          frozen inputs used for the results (GP elements, FIRMS CSVs, scene catalogues)
docs/             CesiumJS web viewer (GitHub Pages) and its data layers in docs/data/
outputs/          result tables and figures
src/baric/        Python package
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

Credentials are never stored in the repository. EUMETSAT keys are read from the
environment or from a local, git-ignored `.env` file:

```
EUMETSAT_CONSUMER_KEY=...
EUMETSAT_CONSUMER_SECRET=...
```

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

### 2. Geostationary observations (EUMETSAT)

```bash
python -m baric.meteosat collections        # check access
python -m baric.meteosat download li
python -m baric.meteosat analyze li         # -> outputs/baric_li_night.csv, docs/data/li_baric.geojson
python -m baric.meteosat download seviri    # or fci
python -m baric.meteosat analyze seviri     # -> outputs/baric_seviri_night.csv/.png/.gif
python -m baric.meteosat diagnose           # troubleshooting for HTTP 403 on download
```

The MTG Lightning Imager recorded five flashes on 12 December between
02:40:37 and 02:44:26 UTC (03:40–03:44 local time), about 8 km east-south-east
of the plant; the strongest lasted 3 s (617 events). No other LI activity was
recorded within 412 km that night (the nearest was over the Adriatic), so the
flashes are unlikely to be lightning and are consistent with an explosion or fire.
The ~8 km offset is of the order of one LI pixel at this latitude. Parallax does
not explain it: correcting a ground source placed at cloud-top height would move
it north-east, away from the plant (about 11 km for 5 km height). The analysis
window starts at 01:30 UTC, half an hour before the first reported explosions
(shortly after 03:00 local time).

### 3. Active fires (FIRMS)

`archive/firms/` holds the NASA FIRMS NRT files for Europe (7 days, retrieved
13 Dec 2026, 04:39 UTC). NOAA-21 VIIRS detected two fire pixels at Barič on
12 Dec at 10:34 UTC (FRP 78 and 32 MW), during the pass predicted by
`baric.passes` for 10:33:40 UTC.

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

**Sentinel-2 dNBR**

```bash
python -m baric.s2_burn data/s2 outputs docs/data 2026-11-24
python -m baric.s2_burn data/s2 outputs - 2026-11-21     # control with a second pre-event date
```

Input: Copernicus Browser exports `data/s2/baric_<date>_raw.zip`. The 1 Dec scene
is 86% snow-covered and is not used. The strongest dNBR (0.93–0.98) is at
44.6558° N, 20.2632° E, along the eastern part of the complex, with about 2.3 ha
continuously above 0.27 (USGS moderate severity). The location is the same for
both pre-event dates.

### 5. 3D viewer

`docs/` is a CesiumJS viewer showing satellite tracks from the CZML file, FIRMS
detections, MTG LI flashes, Sentinel-1 coherence loss and Sentinel-2 dNBR. The
interface is available in English and Serbian (toggle in the panel, or `?lang=en`
/ `?lang=sr` in the URL).

```bash
python -m http.server -d docs 8000          # http://localhost:8000
```

GitHub Pages: Settings → Pages → Deploy from branch → `main` / `docs`.

## Data sources and licences

Code is released under the [MIT licence](LICENSE). Data remain subject to the
licences of their providers: CelesTrak, EUMETSAT, NASA FIRMS, Copernicus
(Sentinel-1, Sentinel-2) via ASF and the Copernicus Data Space Ecosystem, and
OpenStreetMap contributors.

"""Pass versus acquisition: was a Sentinel-1 / Sentinel-2 scene actually recorded?

baric.passes tells where a satellite COULD image Barič; the scene catalogues in
archive/catalog/ tell where it DID. Each pass in baric_passes_in_swath.csv gets:

  acquired   yes      a catalogue scene of the same satellite matches the pass time
             no       the catalogue covers the pass time and holds no such scene
             unknown  no catalogue covers the pass time, or the instrument is not
                      catalogued here (VIIRS records continuously, see
                      baric.firms_passes; Landsat is not catalogued)
  scene_id   scene name of the match, if any
  catalog    catalogue file that decided yes / no

Matching: Sentinel-1 if the pass time lies within the scene start/stop ±S1_TOL_MIN;
Sentinel-2 if the product time is between S2_BEFORE_MIN before and S2_AFTER_MIN
after the pass (the L2A product time is the datatake sensing start, which can be
several minutes before the site is imaged). Catalogue files that cannot be read
are skipped with a warning.
A catalogue covers the period from the start date in its file name to its
retrieval time (folder or file-name time stamp, otherwise the end date at 00:00
UTC), minus PUBLICATION_MARGIN for scenes not yet published.

The CZML gets one short track segment per Sentinel-1 / Sentinel-2 pass: solid green
for "yes", dashed grey for "no", dotted white for "unknown".

    python -m baric.acquisitions [outputs/] [archive/catalog/] [docs/data/]

SR: Prelet naspram snimka: da li je scena Sentinel-1 / Sentinel-2 zaista snimljena?
baric.passes kaže gde je satelit MOGAO da snimi Barič, a katalozi scena u
archive/catalog/ gde JESTE snimio. Svaki prelet u baric_passes_in_swath.csv dobija
kolone acquired (yes: u katalogu postoji scena istog satelita u vreme preleta; no:
katalog pokriva vreme preleta, a takve scene nema; unknown: nijedan katalog ne
pokriva vreme preleta ili instrument ovde nije u katalogu: VIIRS snima stalno, vidi
baric.firms_passes, a Landsat nije u katalogu), scene_id (naziv scene) i catalog
(fajl kataloga). Uparivanje: Sentinel-1 ako je vreme preleta u intervalu scene
±S1_TOL_MIN, Sentinel-2 ako je vreme proizvoda između S2_BEFORE_MIN pre i
S2_AFTER_MIN posle preleta (vreme L2A proizvoda je početak niza snimanja, može biti
i više minuta pre nego što se snimi lokacija). Fajlovi kataloga koji ne mogu da se
pročitaju preskaču se uz upozorenje.
Katalog pokriva period od početnog datuma u nazivu fajla do trenutka preuzimanja
(vremenska oznaka foldera ili fajla, inače krajnji datum u 00:00 UTC), umanjen za
PUBLICATION_MARGIN zbog scena koje još nisu objavljene. CZML dobija po jedan kratak
segment putanje za svaki Sentinel-1 / Sentinel-2 prelet: puna zelena linija za "yes",
siva isprekidana za "no", bela tačkasta za "unknown".
"""

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

S1_TOL_MIN = 5
# Sentinel-2: the product time is the datatake start, so it precedes the pass over the
# site; accept products from S2_BEFORE_MIN before to S2_AFTER_MIN after the pass.
# SR: Sentinel-2: vreme proizvoda je početak niza snimanja, pa prethodi preletu iznad
# lokacije; prihvataju se proizvodi od S2_BEFORE_MIN pre do S2_AFTER_MIN posle preleta.
S2_BEFORE_MIN = 20
S2_AFTER_MIN = 2
PUBLICATION_MARGIN = timedelta(hours=24)
SEGMENT_MIN = 2  # CZML segment: ± minutes around the pass / ± minuta oko preleta
COLUMNS = ["acquired", "scene_id", "catalog"]

# Segment style per status (RGBA, dash length in pixels, 0 = solid).
# SR: Stil segmenta po statusu (RGBA, dužina crtice u pikselima, 0 = puna linija).
STYLE = {
    "yes": ([48, 209, 88, 255], 0),
    "no": ([150, 150, 150, 240], 16),
    "unknown": ([255, 255, 255, 190], 4),
}
LABEL = {
    "yes": "scene in the catalogue / scena postoji u katalogu",
    "no": "no scene in the catalogue / scene nema u katalogu",
    "unknown": "catalogue does not cover this time / katalog ne pokriva ovo vreme",
}

_STAMP = re.compile(r"(\d{4}-\d{2}-\d{2})T(\d{2})(\d{2})Z")
_DATES = re.compile(r"_(\d{4}-\d{2}-\d{2})_(\d{4}-\d{2}-\d{2})")


def utc(s: str) -> datetime:
    """Parse an ISO time (with Z or offset, or naive = UTC). / Parsira ISO vreme (naivno = UTC)."""
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def coverage(path: Path) -> tuple[datetime, datetime]:
    """Period covered by a catalogue file, from its name and folder (before the margin).

    SR: Period koji pokriva fajl kataloga, iz naziva fajla i foldera (pre umanjenja).
    """
    dates = _DATES.search(path.name)
    if not dates:
        raise ValueError(f"no start/end dates in catalogue name: {path.name}")
    start = utc(dates.group(1))
    end = utc(dates.group(2))
    # Retrieval time: folder name (2026-12-18T1106Z) or a suffix of the end date (..._2026-12-13T1045Z).
    # SR: Vreme preuzimanja: naziv foldera ili nastavak krajnjeg datuma u nazivu fajla.
    folder = _STAMP.fullmatch(path.parent.name)
    suffix = re.match(r"T(\d{2})(\d{2})Z", path.name[dates.end():])
    if folder:
        retrieved = utc(f"{folder.group(1)}T{folder.group(2)}:{folder.group(3)}")
    elif suffix:
        retrieved = utc(f"{dates.group(2)}T{suffix.group(1)}:{suffix.group(2)}")
    else:
        return start, end
    return start, min(end + timedelta(days=1), retrieved)


def load_catalogs(root: Path) -> list[dict]:
    """Scenes from every ASF Sentinel-1 SLC and CDSE Sentinel-2 L2A catalogue under root.

    Returns dicts with mission, platform, start, stop, scene_id, catalog, cov_start, cov_end.
    SR: Scene iz svih ASF Sentinel-1 SLC i CDSE Sentinel-2 L2A kataloga ispod root.
    """
    scenes = []
    for path in sorted(Path(root).rglob("*")):
        if path.suffix not in (".geojson", ".json"):
            continue
        try:
            if path.name.startswith("asf_s1_slc_"):
                mission = "SENTINEL-1"
                items = [(f["properties"]["platform"], f["properties"]["startTime"],
                          f["properties"]["stopTime"], f["properties"]["sceneName"])
                         for f in json.loads(path.read_text())["features"]]
            elif path.name.startswith("cdse_s2_l2a_"):
                mission = "SENTINEL-2"
                items = [("Sentinel-2" + v["Name"][2], v["ContentDate"]["Start"],
                          v["ContentDate"]["End"], v["Name"].removesuffix(".SAFE"))
                         for v in json.loads(path.read_text())["value"]]
            else:
                continue
            a, b = coverage(path)
            rel = path.relative_to(root).as_posix()
            parsed = [{"mission": mission, "platform": platform.upper(), "start": utc(t0),
                       "stop": utc(t1), "scene_id": name, "catalog": rel,
                       "cov_start": a, "cov_end": b}
                      for platform, t0, t1, name in items]
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
            # The whole file is skipped (json.JSONDecodeError is a ValueError).
            # SR: Preskače se ceo fajl (json.JSONDecodeError je ValueError).
            print(f"WARNING: skipping catalogue {path}: {e!r}", file=sys.stderr)
            continue
        # A catalogue with no scenes still counts as coverage. / Prazan katalog se i dalje računa kao pokrivenost.
        scenes.append({"mission": mission, "platform": None, "catalog": rel, "cov_start": a, "cov_end": b})
        scenes.extend(parsed)
    return scenes


def classify(passes: pd.DataFrame, scenes: list[dict]) -> pd.DataFrame:
    """Add acquired / scene_id / catalog columns to a pass table (copy).

    SR: Dodaje kolone acquired / scene_id / catalog tabeli preleta (kopija).
    """
    out = passes.drop(columns=[c for c in COLUMNS if c in passes.columns]).copy()
    res = []
    for r in out.itertuples():
        sat = str(r.satellite).upper()
        mission = sat[:10]
        if mission not in ("SENTINEL-1", "SENTINEL-2"):
            res.append(("unknown", None, None))
            continue
        t = utc(str(r.time_utc).replace(" ", "T"))
        same = [s for s in scenes if s["mission"] == mission]
        if mission == "SENTINEL-1":
            tol = timedelta(minutes=S1_TOL_MIN)
            match = lambda s: s["start"] - tol <= t <= s["stop"] + tol  # noqa: E731
        else:
            lo, hi = timedelta(minutes=S2_BEFORE_MIN), timedelta(minutes=S2_AFTER_MIN)
            match = lambda s: t - lo <= s["start"] <= t + hi  # noqa: E731
        hit = next((s for s in same if s["platform"] == sat and match(s)), None)
        if hit:
            res.append(("yes", hit["scene_id"], hit["catalog"]))
            continue
        cover = next((s for s in same if s["cov_start"] <= t <= s["cov_end"] - PUBLICATION_MARGIN), None)
        res.append(("no", None, cover["catalog"]) if cover else ("unknown", None, None))
    out[COLUMNS] = pd.DataFrame(res, index=out.index, columns=COLUMNS)
    return out


def czml_segments(doc: list[dict], table: pd.DataFrame) -> list[dict]:
    """Replace pass segments in a CZML document (from baric.passes) with styled ones.

    Positions are cut from each satellite's sampled track (FIXED frame, seconds from
    the document epoch), ±SEGMENT_MIN around the pass time.
    SR: Zamenjuje segmente preleta u CZML dokumentu (iz baric.passes) stilizovanim
    segmentima, isečenim iz uzorkovane putanje satelita ±SEGMENT_MIN oko preleta.
    """
    doc = [p for p in doc if not str(p.get("id", "")).startswith("pass/")]
    tracks = {p["id"]: p for p in doc if "position" in p and "epoch" in p.get("position", {})}
    for r in table[table.satellite.str.upper().str.startswith(("SENTINEL-1", "SENTINEL-2"))].itertuples():
        trk = tracks.get(r.satellite)
        if trk is None:
            continue
        epoch = utc(trk["position"]["epoch"])
        t = (utc(str(r.time_utc).replace(" ", "T")) - epoch).total_seconds()
        c = trk["position"]["cartesian"]
        pts = [c[i + 1:i + 4] for i in range(0, len(c), 4) if abs(c[i] - t) <= SEGMENT_MIN * 60]
        if len(pts) < 2:
            continue
        rgba, dash = STYLE[r.acquired]
        color = {"rgba": rgba}
        material = ({"polylineDash": {"color": color, "dashLength": dash}} if dash
                    else {"solidColor": {"color": color}})
        scene = f"<br>{r.scene_id}" if isinstance(r.scene_id, str) else ""
        doc.append({
            "id": f"pass/{r.satellite}/{r.time_utc}",
            "name": f"{r.satellite} {r.time_utc} UTC",
            "description": f"<b>{r.satellite}</b>, {r.time_utc} UTC ({r.time_local} local / lokalno), "
                           f"{r.nadir_offset_km} km<br>{LABEL[r.acquired]}{scene}<br>"
                           "In the swath does not mean a scene exists / "
                           "Prelet u zahvatu ne znači da snimak postoji.",
            "polyline": {"positions": {"cartesian": [x for p in pts for x in p]},
                         "width": 3 if r.acquired == "yes" else 2, "arcType": "NONE",
                         "material": material},
        })
    return doc


def run(out_dir: Path, catalog_dir: Path, docs_dir: Path | None = None) -> pd.DataFrame:
    """Annotate baric_passes_in_swath.csv and the CZML file(s) in place.

    SR: Dopunjuje baric_passes_in_swath.csv i CZML fajl(ove) na licu mesta.
    """
    csv = out_dir / "baric_passes_in_swath.csv"
    table = classify(pd.read_csv(csv), load_catalogs(catalog_dir))
    table.to_csv(csv, index=False)
    for d in filter(None, (out_dir, docs_dir)):
        czml = d / "baric_passes.czml"
        if czml.exists():
            czml.write_text(json.dumps(czml_segments(json.loads(czml.read_text()), table)))
    return table


if __name__ == "__main__":
    # CLI: python -m baric.acquisitions [outputs/] [archive/catalog/] [docs/data/] / Komandna linija
    a = sys.argv[1:]
    out = Path(a[0]) if a else Path("outputs")
    cat = Path(a[1]) if len(a) > 1 else Path("archive/catalog")
    docs = Path(a[2]) if len(a) > 2 else Path("docs/data")
    t = run(out, cat, docs if docs.exists() else None)
    s = t[t.satellite.str.upper().str.startswith(("SENTINEL-1", "SENTINEL-2"))]
    pd.set_option("display.width", 200)
    print(s[["satellite", "time_utc", "nadir_offset_km", "acquired", "scene_id"]].to_string(index=False))

"""One table of every observation of Barič, in UTC, each as an interval with its uncertainty.

The module only reads outputs that already exist; it downloads nothing and does not
re-run any analysis. Every row says what a sensor recorded (or that it recorded
nothing) and when, never why.

Sources (a missing input is skipped with a warning, so FCI can be added later
by adding one loader to SOURCES):

  reported  baric.EVENT_REPORTS          reported times; the interval is the reported
                                         span or the precision the time was given with
  LI        outputs/baric_li_night.csv   flash start + duration_ms
  SEVIRI    docs/data/seviri_baric.geojson (or outputs/baric_seviri_night.csv)
                                         time Barič was scanned in each 15-min cycle:
                                         from the file (peak cycle) or estimated
  FCI       docs/data/fci_baric.geojson (or outputs/baric_fci_night.csv), when it exists
  VIIRS     outputs/baric_firms_passes.csv  predicted pass ±1 min, with and without
                                         FIRMS detections (passes the archive does not
                                         cover are left out)
  S1, S2    archive/catalog/ scenes (S1 scene start/stop; S2 datatake start + 10 min),
            with the nadir distance of the matching pass from
            outputs/baric_passes_in_swath.csv (acquired == yes)

    python -m baric.timeline outputs/ docs/data/

Outputs: outputs/baric_timeline.csv, outputs/baric_timeline.png and
docs/data/timeline.json (EN/SR labels for the viewer).

SR: Jedna tabela svih opažanja Bariča u UTC, svako kao interval sa nesigurnošću.
Modul samo čita postojeće izlaze; ništa ne preuzima i ne pokreće analize ponovo.
Svaki red kaže šta je senzor zabeležio (ili da nije zabeležio ništa) i kada, nikad
zašto. Izvori su navedeni gore; izvor čiji ulaz ne postoji preskače se uz
upozorenje, pa se FCI kasnije dodaje jednom funkcijom u SOURCES. Izlaz:
outputs/baric_timeline.csv, outputs/baric_timeline.png i docs/data/timeline.json
(natpisi na EN i SR za pregledač).
"""

import csv
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from baric import EVENT_REPORTED_UTC, EVENT_REPORTS

LOCAL = timezone(timedelta(hours=1))  # CET, local time in Serbia / lokalno vreme u Srbiji
SITE_LAT, SITE_LON = 44.6558, 20.2632
PERIOD = ("2026-12-01T00:00:00Z", "2026-12-17T00:00:00Z")  # whole period 1-16 Dec / ceo period
NIGHT = ("2026-12-12T01:30:00Z", "2026-12-12T05:30:00Z")
VIIRS_PASS_MIN = 1  # ± minutes around a predicted VIIRS pass / ± minuta oko predviđenog preleta
S2_SENSING_MIN = 10  # site sensed within this many minutes after the datatake start / lokacija snimljena u ovoliko minuta
SEVIRI_EST = (9.5, 11.5)  # minutes after cycle start, estimated scan of Barič / minuti posle početka ciklusa

COLUMNS = ["start_utc", "end_utc", "start_local", "source", "instrument", "kind", "value",
           "unit", "distance_km", "time_source", "note"]
KINDS = ("detection", "no_detection", "acquisition", "reported")

# Lanes, top to bottom, with EN/SR labels. / Trake odozgo nadole, sa natpisima EN/SR.
LANES = {
    "reported": {"en": "Reported", "sr": "Prijavljeno"},
    "MTG LI": {"en": "MTG LI flashes", "sr": "MTG LI bljeskovi"},
    "SEVIRI": {"en": "SEVIRI 3.9 µm", "sr": "SEVIRI 3,9 µm"},
    "FCI": {"en": "FCI 3.8 µm", "sr": "FCI 3,8 µm"},
    "VIIRS": {"en": "VIIRS / FIRMS", "sr": "VIIRS / FIRMS"},
    "Sentinel-1": {"en": "Sentinel-1 SAR", "sr": "Sentinel-1 SAR"},
    "Sentinel-2": {"en": "Sentinel-2 MSI", "sr": "Sentinel-2 MSI"},
}
KIND_LABELS = {
    "detection": {"en": "detection", "sr": "detekcija"},
    "no_detection": {"en": "no detection", "sr": "bez detekcije"},
    "acquisition": {"en": "acquisition", "sr": "snimak"},
    "reported": {"en": "reported time", "sr": "prijavljeno vreme"},
}


# ------------------------------------------------------------------------------ time
def to_utc(value) -> datetime:
    """Parse a time to an aware UTC datetime; naive times are taken as UTC.

    Accepts ISO 8601 with Z or an offset, a space instead of T, or a datetime.
    SR: Pretvara vreme u UTC datetime; vreme bez zone smatra se UTC.
    """
    if isinstance(value, datetime):
        t = value
    else:
        t = datetime.fromisoformat(str(value).strip().replace(" ", "T").replace("Z", "+00:00"))
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)


def iso(t: datetime) -> str:
    """ISO 8601 UTC with Z, to the second (milliseconds when present).

    SR: ISO 8601 u UTC sa Z, na sekundu (milisekunde ako postoje).
    """
    t = to_utc(t)
    s = t.strftime("%Y-%m-%dT%H:%M:%S")
    if t.microsecond:
        s += f".{t.microsecond // 1000:03d}"
    return s + "Z"


def row(start, end, source, instrument, kind, value=None, unit="", distance_km=None,
        time_source="", note="") -> dict:
    """One timeline row; start/end are converted to UTC. / Jedan red; početak/kraj u UTC."""
    s, e = to_utc(start), to_utc(end)
    if e < s:
        raise ValueError(f"end before start: {s} > {e}")
    assert kind in KINDS, kind
    return {"start_utc": iso(s), "end_utc": iso(e),
            "start_local": s.astimezone(LOCAL).strftime("%Y-%m-%d %H:%M:%S CET"),
            "source": source, "instrument": instrument, "kind": kind,
            "value": value, "unit": unit, "distance_km": distance_km,
            "time_source": time_source, "note": note}


def km(lat, lon, lat0=SITE_LAT, lon0=SITE_LON) -> float:
    """Great-circle distance from the site, km. / Rastojanje od lokacije po velikom krugu, km."""
    p1, p2 = math.radians(lat0), math.radians(lat)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon - lon0) / 2) ** 2)
    return round(2 * 6371.0 * math.asin(math.sqrt(a)), 1)


def finite(v) -> float | None:
    """float, or None for empty / NaN / inf values (not valid in JSON).

    SR: float, ili None za prazne / NaN / beskonačne vrednosti (nisu ispravne u JSON-u).
    """
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


# --------------------------------------------------------------------------- sources
def reported(ctx: dict) -> list[dict]:
    """Reported times of the event (baric.EVENT_REPORTS). / Prijavljena vremena događaja."""
    return [row(a, b, "reported", src, "reported", time_source="reported (not established here)",
                note=f"{what}; {url}") for a, b, what, src, url in EVENT_REPORTS]


def li(ctx: dict) -> list[dict]:
    """MTG LI flashes: start time + duration_ms. / MTG LI bljeskovi: početak + duration_ms."""
    rows = []
    for r in read_csv(ctx["outputs"] / "baric_li_night.csv"):
        t0 = to_utc(r["time_utc"])
        rows.append(row(t0, t0 + timedelta(milliseconds=float(r["duration_ms"])), "MTG LI",
                        "Meteosat-12 LI", "detection", r["radiance"], "mW/m²/sr",
                        float(r["distance_km"]), "flash start from the file (to 1 s) + duration",
                        f"{r['events']} events, {r['groups']} groups; position accurate to ~1 LI pixel"))
    return rows


def geostationary(ctx: dict, name: str, repeat_min: float) -> list[dict]:
    """One row per repeat cycle: the 3.9 µm anomaly at Barič relative to the 20-60 km ring.

    Rows are acquisitions with the measured value, not detections: no threshold is applied.
    SR: Jedan red po ciklusu: anomalija na 3,9 µm u Bariču u odnosu na prsten 20-60 km.
    Redovi su snimci sa izmerenom vrednošću, a ne detekcije: prag se ne primenjuje.
    """
    gj = ctx["docs"] / f"{name.lower()}_baric.geojson"
    csv_path = ctx["outputs"] / f"baric_{name.lower()}_night.csv"
    if gj.exists():
        p = json.loads(gj.read_text())["features"][0]["properties"]
        day = p["scan_time_utc"][:10]
        series = [(hhmm, anom) for hhmm, anom, *_ in p["series"]]
        peak = (p["cycle_start_utc"], p["scan_time_utc"], p["scan_time_source"])
    elif csv_path.exists():
        day = NIGHT[0][:10]
        series = [(r["time_utc"], r["bt39_anomaly_K"]) for r in read_csv(csv_path)]
        peak = (None, None, None)
    else:
        raise FileNotFoundError(f"{gj} or {csv_path}")
    rows = []
    for hhmm, anom in series:
        cycle = to_utc(f"{day}T{hhmm}:00")
        if hhmm == peak[0] and peak[2] == "file":
            t0 = to_utc(peak[1])
            t1, src = t0 + timedelta(seconds=1), "line time from the file"
        elif name == "SEVIRI":
            t0, t1 = (cycle + timedelta(minutes=m) for m in SEVIRI_EST)
            src = "estimated from the scan geometry (~10.5 min after cycle start)"
        else:
            t0, t1, src = cycle, cycle + timedelta(minutes=repeat_min), "repeat cycle (scan time unknown)"
        rows.append(row(t0, t1, name, f"{name} 3.9 µm", "acquisition",
                        finite(anom), "K", None, src,
                        f"cycle {hhmm} UTC; value = 3.9 µm BT at Barič minus 20-60 km ring median"))
    return rows


def seviri(ctx: dict) -> list[dict]:
    return geostationary(ctx, "SEVIRI", 15)


def fci(ctx: dict) -> list[dict]:
    return geostationary(ctx, "FCI", 10)


def viirs(ctx: dict) -> list[dict]:
    """VIIRS passes with and without FIRMS detections (baric.firms_passes).

    SR: VIIRS preleti sa FIRMS detekcijama i bez njih (baric.firms_passes).
    """
    rows, skipped = [], 0
    for r in read_csv(ctx["outputs"] / "baric_firms_passes.csv"):
        if r["coverage"] != "in_archive":
            skipped += 1
            continue
        t = to_utc(r["time_utc"])
        n = int(r["detections"])
        rows.append(row(t - timedelta(minutes=VIIRS_PASS_MIN), t + timedelta(minutes=VIIRS_PASS_MIN),
                        "VIIRS", f"{r['satellite']} VIIRS", "detection" if n else "no_detection",
                        r["max_frp_mw"] or None, "MW (max FRP)" if n else "",
                        float(r["nadir_offset_km"]), "predicted pass (baric.passes) ±1 min",
                        f"{n} FIRMS detection(s) within 5 km, ±10 min; distance = from nadir"))
    if skipped:
        print(f"timeline: {skipped} VIIRS passes not covered by the FIRMS archive left out", file=sys.stderr)
    return rows


def _passes(ctx: dict) -> dict:
    """scene_id -> nadir offset of the matching pass (acquired == yes). / scene_id -> udaljenost od nadira."""
    p = ctx["outputs"] / "baric_passes_in_swath.csv"
    if not p.exists():
        return {}
    return {r["scene_id"]: (float(r["nadir_offset_km"]), r["time_utc"]) for r in read_csv(p)
            if r.get("acquired") == "yes" and r.get("scene_id")}


def _in_period(t: datetime) -> bool:
    return to_utc(PERIOD[0]) <= t < to_utc(PERIOD[1])


def sentinel1(ctx: dict) -> list[dict]:
    """Sentinel-1 SLC scenes over the site from the ASF catalogues. / Sentinel-1 scene iz ASF kataloga."""
    files = sorted(ctx["catalog"].rglob("asf_s1_slc_*.geojson"))
    if not files:
        raise FileNotFoundError(ctx["catalog"] / "asf_s1_slc_*.geojson")
    passes, rtc, seen, rows = _passes(ctx), {}, set(), []
    rtc_csv = ctx["outputs"] / "baric_rtc_change.csv"
    if rtc_csv.exists():
        for r in read_csv(rtc_csv):
            for k in ("pre", "post"):
                rtc.setdefault(r[k], f"RTC change pair {r['pre'][:8]} -> {r['post'][:8]} ({r['track']})")
    for f in files:
        for feat in json.loads(f.read_text())["features"]:
            p = feat["properties"]
            name = p["sceneName"]
            t0, t1 = to_utc(p["startTime"]), to_utc(p["stopTime"])
            if name in seen or not _in_period(t0):
                continue
            seen.add(name)
            off = passes.get(name, (None, None))[0]
            stamp = name.split("_")[5]
            note = f"{name}; {p['flightDirection'].lower()}, relative orbit {p['pathNumber']}"
            if stamp in rtc:
                note += f"; {rtc[stamp]}"
            rows.append(row(t0, t1, "Sentinel-1", f"{p['platform']} SAR IW", "acquisition",
                            distance_km=off, time_source="scene start/stop from the ASF catalogue",
                            note=note + ("; distance = from nadir" if off is not None else "")))
    return rows


def sentinel2(ctx: dict) -> list[dict]:
    """Sentinel-2 L2A products over the site from the CDSE catalogues. / Sentinel-2 proizvodi iz CDSE kataloga."""
    files = sorted(ctx["catalog"].rglob("cdse_s2_l2a_*.json"))
    if not files:
        raise FileNotFoundError(ctx["catalog"] / "cdse_s2_l2a_*.json")
    passes, seen, rows = _passes(ctx), set(), []
    for f in files:
        for v in json.loads(f.read_text())["value"]:
            name = v["Name"].removesuffix(".SAFE")
            t0 = to_utc(v["ContentDate"]["Start"])
            if name in seen or not _in_period(t0):
                continue
            seen.add(name)
            attrs = {a["Name"]: a["Value"] for a in v.get("Attributes") or []}
            cloud = attrs.get("cloudCover")
            off, pt = passes.get(name, (None, None))
            note = name + (f"; predicted pass {pt} UTC, distance = from nadir" if pt else "")
            rows.append(row(t0, t0 + timedelta(minutes=S2_SENSING_MIN), "Sentinel-2",
                            f"Sentinel-2{name[2]} MSI", "acquisition",
                            round(float(cloud), 1) if cloud is not None else None,
                            "% cloud (tile)" if cloud is not None else "", off,
                            "datatake start from the CDSE catalogue; the site is sensed within ~10 min after",
                            note))
    return rows


# Loaders in lane order; add FCI-like sources here. / Učitavači po redu traka.
SOURCES = {"reported": reported, "MTG LI": li, "SEVIRI": seviri, "FCI": fci,
           "VIIRS": viirs, "Sentinel-1": sentinel1, "Sentinel-2": sentinel2}


def build(outputs: Path, docs: Path, catalog: Path | None = None, sources: dict | None = None) -> list[dict]:
    """Collect rows from every source that has input, sorted by start_utc.

    SR: Skuplja redove iz svih izvora koji imaju ulaz, poređane po start_utc.
    """
    ctx = {"outputs": Path(outputs), "docs": Path(docs),
           "catalog": Path(catalog) if catalog else Path(outputs).resolve().parent / "archive" / "catalog"}
    rows = []
    for name, load in (sources or SOURCES).items():
        try:
            got = load(ctx)
        except FileNotFoundError as e:
            print(f"WARNING: timeline source {name} skipped, input missing: {e}", file=sys.stderr)
            continue
        rows += [r for r in got if _in_period(to_utc(r["start_utc"]))]
    rows.sort(key=lambda r: (r["start_utc"], r["end_utc"], r["source"]))
    return rows


# --------------------------------------------------------------------------- outputs
def write_csv(rows: list[dict], path: Path) -> None:
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows({k: ("" if r[k] is None else r[k]) for k in COLUMNS} for r in rows)


def write_json(rows: list[dict], path: Path) -> None:
    """Timeline for the CesiumJS viewer, with EN/SR lane and kind labels.

    SR: Vremenska traka za CesiumJS pregledač, sa natpisima traka i vrsta na EN i SR.
    """
    lanes = [k for k in LANES if any(r["source"] == k for r in rows)]
    doc = {
        "reference": {"time_utc": EVENT_REPORTED_UTC,
                      "en": "Reported time of the event (approx.)",
                      "sr": "Prijavljeno vreme događaja (približno)"},
        "note": {"en": "What each sensor recorded and when; times in UTC. Not an interpretation of cause.",
                 "sr": "Šta je koji senzor zabeležio i kada; vremena u UTC. Nije tumačenje uzroka."},
        "lanes": [{"id": k, **LANES[k]} for k in lanes],
        "kinds": KIND_LABELS,
        "items": [{"start": r["start_utc"], "end": r["end_utc"], "lane": r["source"],
                   "kind": r["kind"], "instrument": r["instrument"], "value": finite(r["value"]),
                   "unit": r["unit"]} for r in rows],
    }
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1, allow_nan=False) + "\n")


def plot(rows: list[dict], path: Path) -> None:
    """Two views (night of 12 Dec, 1-16 Dec), one lane per source.

    SR: Dva prikaza (noć 12. 12., 1-16. 12.), jedna traka po izvoru.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    blue, orange, ink, muted = "#257de0", "#f47230", "#191919", "#666666"
    lanes = [k for k in LANES if any(r["source"] == k for r in rows)]
    y = {k: len(lanes) - 1 - i for i, k in enumerate(lanes)}
    ref = to_utc(EVENT_REPORTED_UTC).replace(tzinfo=None)
    fig, axes = plt.subplots(2, 1, figsize=(12, 7.5), constrained_layout=True)
    for ax, (a, b), title, min_w in (
            (axes[0], NIGHT, "Night of 12 December 2026 (01:30-05:30 UTC)", timedelta(seconds=40)),
            (axes[1], PERIOD, "1-16 December 2026", timedelta(minutes=50))):
        t_a, t_b = to_utc(a).replace(tzinfo=None), to_utc(b).replace(tzinfo=None)
        for r in rows:
            s = to_utc(r["start_utc"]).replace(tzinfo=None)
            e = to_utc(r["end_utc"]).replace(tzinfo=None)
            if e < t_a or s > t_b:
                continue
            yy, w = y[r["source"]], max(e - s, min_w)
            if r["kind"] == "no_detection":
                ax.plot(s + (e - s) / 2, yy, "o", ms=8, mfc="white", mec=orange, mew=1.5, zorder=3)
            elif r["kind"] == "reported":
                ax.broken_barh([(mdates.date2num(s), w / timedelta(days=1))], (yy - 0.3, 0.6),
                               facecolors="none", edgecolors=ink, linewidth=1, zorder=3)
            else:
                c = orange if r["kind"] == "detection" else blue
                ax.broken_barh([(mdates.date2num(s), w / timedelta(days=1))], (yy - 0.3, 0.6),
                               facecolors=c, edgecolors="white", linewidth=0.5, zorder=2)
        ax.axvline(ref, color=ink, lw=1, ls="--", zorder=1)
        ax.set_xlim(t_a, t_b)
        ax.set_ylim(-0.7, len(lanes) - 0.3)
        ax.set_yticks([y[k] for k in lanes], [LANES[k]["en"] for k in lanes])
        ax.set_title(title, loc="left", fontsize=11, color=ink)
        ax.set_xlabel("UTC (local time CET = UTC+1)", color=muted)
        ax.grid(axis="x", color="#e6e6e6", lw=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        loc = mdates.MinuteLocator(byminute=[0, 30]) if ax is axes[0] else mdates.DayLocator()
        ax.xaxis.set_major_locator(loc)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M" if ax is axes[0] else "%d %b"))
    axes[0].legend(handles=[
        Patch(facecolor=orange, label="detection (interval)"),
        Line2D([], [], marker="o", ls="", mfc="white", mec=orange, mew=1.5, ms=8, label="no detection"),
        Patch(facecolor=blue, label="acquisition (interval)"),
        Patch(facecolor="none", edgecolor=ink, label="reported time (interval)"),
        Line2D([], [], color=ink, ls="--", lw=1, label=f"reference {EVENT_REPORTED_UTC[11:16]} UTC (reported, approx.)"),
    ], loc="upper right", fontsize=8.5, frameon=False)
    fig.suptitle("Barič: what each sensor recorded and when (UTC). Bars show time uncertainty; "
                 "short intervals are drawn at a minimum width.", fontsize=10, color=muted)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(argv: list[str] | None = None) -> None:
    """CLI: python -m baric.timeline <outputs_dir> <docs_data_dir> [catalog_dir].

    SR: Komandna linija: python -m baric.timeline <folder_outputs> <folder_docs_data> [folder_kataloga].
    """
    argv = sys.argv[1:] if argv is None else argv
    out = Path(argv[0]) if argv else Path("outputs")
    docs = Path(argv[1]) if len(argv) > 1 else Path("docs/data")
    rows = build(out, docs, Path(argv[2]) if len(argv) > 2 else None)
    write_csv(rows, out / "baric_timeline.csv")
    plot(rows, out / "baric_timeline.png")
    docs.mkdir(parents=True, exist_ok=True)
    write_json(rows, docs / "timeline.json")
    print(f"{len(rows)} rows -> {out / 'baric_timeline.csv'}, {out / 'baric_timeline.png'}, "
          f"{docs / 'timeline.json'}")


if __name__ == "__main__":
    main()

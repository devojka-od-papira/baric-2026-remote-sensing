"""VIIRS / MODIS passes over Barič, with and without FIRMS detections.

baric.passes predicts when a polar-orbiting fire sensor had Barič in its swath;
the FIRMS archive (archive/firms/<snapshot>/) holds what NASA FIRMS NRT actually
detected. For every VIIRS / MODIS pass after a start time this module counts the
FIRMS detections within RADIUS_KM of the site and within ±WINDOW_MIN of the pass.

A pass without detections is only reported as "no_detection" when the archive
holds data from that satellite up to the pass. FIRMS files are rolling 7-day
snapshots with an NRT delay, so the period each snapshot covers is estimated per
satellite from its earliest and latest record; passes outside every such period
(the whole ±WINDOW_MIN window must lie inside one period) are "not_in_archive",
and a satellite with no records in any file is "no_data_for_satellite". The
estimate is conservative: a snapshot can hold data for a pass after its last
record if nothing was detected anywhere in Europe in that pass. The number of
detections says nothing about why a pass had none (clouds, smouldering below the
detection threshold, viewing angle, NRT delay).

    python -m baric.firms_passes [archive/firms] [outputs/]

Output: outputs/baric_firms_passes.csv.

SR: VIIRS / MODIS preleti iznad Bariča, sa FIRMS detekcijama i bez njih.
baric.passes predviđa kada je senzor na polarnoj orbiti imao Barič u traci
snimanja; FIRMS arhiva (archive/firms/<snimak>/) sadrži ono što je NASA FIRMS NRT
zaista detektovao. Za svaki VIIRS / MODIS prelet posle početnog vremena modul
broji FIRMS detekcije u krugu od RADIUS_KM oko lokacije i u ±WINDOW_MIN od preleta.
Prelet bez detekcija označava se kao "no_detection" samo ako arhiva ima podatke
tog satelita do preleta. FIRMS fajlovi su sedmodnevni snimci sa NRT kašnjenjem,
pa se period koji svaki snimak pokriva procenjuje po satelitu iz najranijeg i
najkasnijeg zapisa; preleti van svih takvih perioda (ceo ±WINDOW_MIN prozor mora
biti unutar jednog perioda) su "not_in_archive", a satelit bez ijednog zapisa je
"no_data_for_satellite". Procena je približna: snimak
može imati podatke i za prelet posle poslednjeg zapisa u kome nigde u Evropi
ništa nije detektovano. Broj detekcija ne govori zašto ih u nekom
preletu nema (oblaci, tinjanje ispod praga detekcije, ugao gledanja, NRT kašnjenje).
"""

import math
import sys
from pathlib import Path

import pandas as pd

# Site: strongest Sentinel-2 change, next to the NOAA-21 detection (WGS84, degrees).
# SR: Lokacija: najjača promena na Sentinel-2, uz NOAA-21 detekciju (WGS84, stepeni).
SITE_LAT, SITE_LON = 44.6558, 20.2632
RADIUS_KM = 5.0  # search radius around the site / radijus pretrage oko lokacije
WINDOW_MIN = 10  # ± minutes around the predicted pass / ± minuta oko predviđenog preleta
SINCE_UTC = "2026-12-12T02:00:00Z"  # passes from this time on / preleti od ovog vremena
EARTH_R_KM = 6371.0

# baric.passes satellite name -> FIRMS file prefix. / Naziv satelita iz baric.passes -> prefiks FIRMS fajla.
FIRMS_FILE = {
    "NOAA 20 (JPSS-1)": "J1_VIIRS",
    "NOAA 21 (JPSS-2)": "J2_VIIRS",
    "SUOMI NPP": "SUOMI_VIIRS",
    "AQUA": "MODIS",
    "TERRA": "MODIS",
}
# FIRMS satellite code per file prefix (MODIS files hold both Aqua "A" and Terra "T").
# SR: FIRMS oznaka satelita po prefiksu fajla (MODIS fajlovi sadrže i Aqua "A" i Terra "T").
FIRMS_CODE = {"J1_VIIRS": {"N20"}, "J2_VIIRS": {"N21"}, "SUOMI_VIIRS": {"N", "1"},
              "MODIS": {"A", "T"}}
MODIS_CODE = {"AQUA": "A", "TERRA": "T"}

COLUMNS = ["time_utc", "satellite", "instrument", "nadir_offset_km", "detections",
           "max_frp_mw", "coverage", "archive_end_utc", "snapshots"]


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km (scalars or pandas Series).

    SR: Rastojanje po velikom krugu u km (skalari ili pandas Series).
    """
    import numpy as np

    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = p2 - p1, np.radians(lon2) - np.radians(lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * EARTH_R_KM * np.arcsin(np.sqrt(a))


Coverage = dict[str, list[tuple[pd.Timestamp, pd.Timestamp]]]


def load_firms(archive: Path) -> tuple[pd.DataFrame, Coverage, list[str]]:
    """Read every FIRMS snapshot in archive/firms/.

    Returns all records (duplicates across overlapping snapshots dropped, with an
    acq_utc column and the file prefix), the (earliest, latest) record time of each
    snapshot per FIRMS satellite code (a code with no records has no entry; Aqua and
    Terra share the MODIS files but are kept apart) and the snapshot folder names.

    SR: Čita sve FIRMS snimke iz archive/firms/. Vraća sve zapise (bez duplikata iz
    preklopljenih snimaka, sa kolonom acq_utc i prefiksom fajla), vreme prvog i
    poslednjeg zapisa svakog snimka po FIRMS oznaci satelita (oznaka bez zapisa nema
    unos; Aqua i Terra dele MODIS fajlove, ali se vode odvojeno) i nazive foldera snimaka.
    """
    frames, cov, snapshots = [], {}, []
    for f in sorted(Path(archive).glob("*/*.csv")):
        if f.parent.name not in snapshots:
            snapshots.append(f.parent.name)
        prefix = next((p for p in FIRMS_CODE if f.name.startswith(p)), None)
        if prefix is None:
            continue
        df = pd.read_csv(f, dtype={"acq_time": str, "satellite": str})
        if df.empty:
            continue
        df["acq_utc"] = pd.to_datetime(df.acq_date + " " + df.acq_time.str.zfill(4),
                                       format="%Y-%m-%d %H%M", utc=True)
        df["file_prefix"] = prefix
        for code, g in df.groupby("satellite"):
            cov.setdefault(code, []).append((g.acq_utc.min(), g.acq_utc.max()))
        frames.append(df)
    cols = ["latitude", "longitude", "acq_date", "acq_time", "satellite"]
    records = (pd.concat(frames, ignore_index=True).drop_duplicates(cols).reset_index(drop=True)
               if frames else pd.DataFrame(columns=cols + ["frp", "acq_utc", "file_prefix"]))
    return records, cov, snapshots


def match_passes(passes: pd.DataFrame, records: pd.DataFrame,
                 coverage: Coverage, snapshots: list[str],
                 since_utc: str = SINCE_UTC, radius_km: float = RADIUS_KM,
                 window_min: float = WINDOW_MIN) -> pd.DataFrame:
    """One row per VIIRS / MODIS pass after since_utc with detections near the site.

    passes: rows of baric_passes_in_swath.csv (satellite, instrument, time_utc,
    nadir_offset_km). coverage is "in_archive", "not_in_archive" or
    "no_data_for_satellite"; detections and max_frp_mw are empty unless in_archive.

    SR: Jedan red po VIIRS / MODIS preletu posle since_utc sa detekcijama blizu
    lokacije. coverage je "in_archive", "not_in_archive" ili
    "no_data_for_satellite"; detections i max_frp_mw su prazni osim za in_archive.
    """
    p = passes[passes.satellite.isin(FIRMS_FILE)].copy()
    p["t"] = pd.to_datetime(p.time_utc, utc=True)
    p = p[p.t >= pd.Timestamp(since_utc)].sort_values("t")
    near = records
    if len(records):
        d = haversine_km(SITE_LAT, SITE_LON, records.latitude, records.longitude)
        near = records[d <= radius_km]
    win = pd.Timedelta(minutes=window_min)
    rows = []
    for _, r in p.iterrows():
        prefix = FIRMS_FILE[r.satellite]
        codes = {MODIS_CODE[r.satellite]} if prefix == "MODIS" else FIRMS_CODE[prefix]
        periods = [p for c in codes for p in coverage.get(c, [])]
        last = max((b for _, b in periods), default=None)
        row = {"time_utc": r.t.strftime("%Y-%m-%dT%H:%M:%SZ"), "satellite": r.satellite,
               "instrument": r.instrument, "nadir_offset_km": r.nadir_offset_km,
               "detections": None, "max_frp_mw": None,
               "archive_end_utc": last.strftime("%Y-%m-%dT%H:%MZ") if last is not None else None,
               "snapshots": ";".join(snapshots)}
        if not periods:
            row["coverage"] = "no_data_for_satellite"
        # The whole ±window must lie inside one snapshot's period.
        # SR: Ceo ±prozor mora biti unutar perioda jednog snimka.
        elif not any(a <= r.t - win and r.t + win <= b for a, b in periods):
            row["coverage"] = "not_in_archive"
        else:
            hit = near[near.satellite.isin(codes) & ((near.acq_utc - r.t).abs() <= win)]
            row["coverage"] = "in_archive"
            row["detections"] = len(hit)
            row["max_frp_mw"] = round(float(hit.frp.max()), 2) if len(hit) else None
        rows.append(row)
    out = pd.DataFrame(rows, columns=COLUMNS)
    out["detections"] = out["detections"].astype("Int64")
    return out


def run(archive: Path, passes_csv: Path, out_dir: Path) -> pd.DataFrame:
    """Write out_dir/baric_firms_passes.csv and return it.

    SR: Upisuje out_dir/baric_firms_passes.csv i vraća tabelu.
    """
    records, cov, snapshots = load_firms(archive)
    table = match_passes(pd.read_csv(passes_csv), records, cov, snapshots)
    out_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_dir / "baric_firms_passes.csv", index=False)
    return table


if __name__ == "__main__":
    # CLI: python -m baric.firms_passes [archive/firms] [outputs/] / Komandna linija
    archive = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("archive/firms")
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("outputs")
    pd.set_option("display.width", 200)
    print(run(archive, out / "baric_passes_in_swath.csv", out).to_string(index=False))

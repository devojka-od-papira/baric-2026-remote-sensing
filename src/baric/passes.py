"""Ko je gledao Barič: preleti satelita za posmatranje Zemlje, 12-20. decembar 2026.

SGP4 iz zamrznutih GP elemenata (archive/gp/), look_angles i find_passes iz
orbit_explorer. Za svaki prelet: vreme najvećeg ugla (UTC i lokalno), najveća
elevacija, udaljenost Bariča od podsatelitske tačke i da li je Barič, grubo,
u traci snimanja instrumenta.

    python -m baric.passes archive/gp/2026-12-13T0354Z outputs/

Napomena: orbit_explorer za sada čita data/inputs/ relativno od radnog
direktorijuma, pa se ovo pokreće iz korena satellite-orbit-explorer-a ili uz
PYTHONPATH i taj radni direktorijum.
"""

import json
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sgp4.api import Satrec, jday

from orbit_explorer.frames import ecef_to_geodetic, eci_to_ecef, gmst_rad
from orbit_explorer.visibility import Station, find_passes, look_angles

BARIC = Station("Barič", 44.65, 20.25, 0.08)
START = datetime(2026, 12, 12, tzinfo=timezone.utc)
END = datetime(2026, 12, 21, tzinfo=timezone.utc)
STEP_S = 10.0
EARTH_R_KM = 6371.0
LOCAL = timezone(timedelta(hours=1))  # CET


@dataclass(frozen=True)
class Instrument:
    name: str
    min_offset_km: float  # najmanja udaljenost od podsatelitske tačke u traci
    max_offset_km: float  # najveća
    daylight_only: bool
    right_looking: bool = False  # SAR gleda samo desno od pravca kretanja


# Grubo, iz javnih specifikacija misija. Sentinel-1 IW: upadni ugao 29-46°, oko
# 340-625 km od podsatelitske tačke, desno. Ovo kaže gde je snimak MOGUĆ;
# da li je snimljen vidi se tek u katalogu (S1 ne snima na svakom preletu).
INSTRUMENTS = {
    "SENTINEL-1": Instrument("SAR IW", 340, 625, False, right_looking=True),
    "SENTINEL-2": Instrument("MSI (290 km)", 0, 145, True),
    "LANDSAT": Instrument("OLI/TIRS (185 km)", 0, 92, True),
    "NOAA": Instrument("VIIRS (3040 km)", 0, 1520, False),
    "SUOMI NPP": Instrument("VIIRS (3040 km)", 0, 1520, False),
}

WANTED = (
    "SENTINEL-1A", "SENTINEL-1C", "SENTINEL-1D",
    "SENTINEL-2A", "SENTINEL-2B", "SENTINEL-2C",
    "LANDSAT 8", "LANDSAT 9",
    "NOAA 20 (JPSS-1)", "NOAA 21 (JPSS-2)", "SUOMI NPP",
)


def instrument_for(name: str) -> Instrument:
    for prefix, inst in INSTRUMENTS.items():
        if name.startswith(prefix):
            return inst
    raise KeyError(name)


def load_tles(snapshot: Path) -> dict[str, Satrec]:
    sats = {}
    for path in sorted(snapshot.glob("*.tle")):
        lines = [ln.rstrip() for ln in path.read_text().splitlines() if ln.strip()]
        for i in range(0, len(lines) - 2, 3):
            name = lines[i].strip()
            if name in WANTED and name not in sats:
                sats[name] = Satrec.twoline2rv(lines[i + 1], lines[i + 2])
    missing = set(WANTED) - set(sats)
    if missing:
        raise SystemExit(f"Nema elemenata za: {sorted(missing)}")
    return sats


def propagate(sat: Satrec, t_s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    jd0, fr0 = jday(START.year, START.month, START.day, 0, 0, 0)
    err, r, v = sat.sgp4_array(np.full_like(t_s, jd0), fr0 + t_s / 86400)
    if np.any(err):
        raise RuntimeError(f"SGP4 greška {int(err[err != 0][0])}")
    return np.asarray(r), np.asarray(v)


def ground_distance_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dl = np.radians(lon2 - lon1)
    c = np.sin(p1) * np.sin(p2) + np.cos(p1) * np.cos(p2) * np.cos(dl)
    return EARTH_R_KM * np.arccos(np.clip(c, -1, 1))


def solar_elevation_deg(when: datetime, lat: float, lon: float) -> float:
    """Visina Sunca (NOAA aproksimacija), dovoljna za dan/noć."""
    doy = when.timetuple().tm_yday
    hour = when.hour + when.minute / 60 + when.second / 3600
    g = 2 * np.pi / 365 * (doy - 1 + (hour - 12) / 24)
    decl = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g)
            - 0.006758 * np.cos(2 * g) + 0.000907 * np.sin(2 * g)
            - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    eqt = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g)
                    - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    tst = hour * 60 + eqt + 4 * lon
    ha = np.radians(tst / 4 - 180)
    la = np.radians(lat)
    s = np.sin(la) * np.sin(decl) + np.cos(la) * np.cos(decl) * np.cos(ha)
    return float(np.degrees(np.arcsin(s)))


def compute(snapshot: Path) -> tuple[pd.DataFrame, dict]:
    t = np.arange(0, (END - START).total_seconds() + STEP_S, STEP_S)
    theta = gmst_rad(t, START)
    rows, tracks = [], {}
    for name, sat in load_tles(snapshot).items():
        r, v = propagate(sat, t)
        ecef = eci_to_ecef(r, theta)
        tracks[name] = ecef
        az, el, rng = look_angles(ecef, BARIC)
        sub_lat, sub_lon, _ = ecef_to_geodetic(ecef)
        offset = ground_distance_km(sub_lat, sub_lon, BARIC.lat_deg, BARIC.lon_deg)
        inst = instrument_for(name)
        for p in find_passes(t, el, az, mask=0.0):
            i = int(np.argmin(np.abs(t - p.max_s)))
            when = START + timedelta(seconds=float(t[i]))
            sun = solar_elevation_deg(when, BARIC.lat_deg, BARIC.lon_deg)
            # Strana: Barič desno od pravca kretanja ako (v x r) . (b - s) > 0
            vel_dir = v[i] / np.linalg.norm(v[i])
            right = np.cross(vel_dir, r[i] / np.linalg.norm(r[i]))
            site_eci = np.linalg.solve(
                np.array([[np.cos(theta[i]), np.sin(theta[i]), 0],
                          [-np.sin(theta[i]), np.cos(theta[i]), 0], [0, 0, 1]]),
                look_site_ecef(),
            )
            side = "desno" if np.dot(right, site_eci - r[i]) > 0 else "levo"
            in_swath = inst.min_offset_km <= offset[i] <= inst.max_offset_km
            if inst.right_looking:
                in_swath &= side == "desno"
            if inst.daylight_only:
                in_swath &= sun > 0
            rows.append({
                "satelit": name,
                "instrument": inst.name,
                "vreme_utc": when.strftime("%Y-%m-%d %H:%M:%S"),
                "vreme_lokalno": when.astimezone(LOCAL).strftime("%Y-%m-%d %H:%M"),
                "max_elevacija_deg": round(p.max_el_deg, 1),
                "udaljenost_od_nadira_km": round(float(offset[i])),
                "strana": side,
                "pravac": "uzlazni" if v[i][2] > 0 else "silazni",
                "sunce_deg": round(sun, 1),
                "barič_u_traci": bool(in_swath),
            })
    df = pd.DataFrame(rows).sort_values("vreme_utc").reset_index(drop=True)
    return df, {"t": t, "tracks": tracks}


def look_site_ecef() -> np.ndarray:
    from orbit_explorer.frames import geodetic_to_ecef
    return geodetic_to_ecef(BARIC.lat_deg, BARIC.lon_deg, BARIC.height_km)[0]


def to_czml(df: pd.DataFrame, data: dict, sample_every: int = 6) -> list[dict]:
    iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
    interval = f"{iso(START)}/{iso(END)}"
    doc = [{
        "id": "document", "name": "Ko je gledao Barič", "version": "1.0",
        "clock": {"interval": interval, "currentTime": iso(START),
                  "multiplier": 60, "range": "LOOP_STOP", "step": "SYSTEM_CLOCK_MULTIPLIER"},
    }, {
        "id": "baric", "name": "Barič",
        "position": {"cartesian": (look_site_ecef() * 1000).round(1).tolist()},
        "point": {"pixelSize": 10, "color": {"rgba": [230, 70, 40, 255]}},
        "label": {"text": "Barič", "pixelOffset": {"cartesian2": [0, -18]}},
    }]
    t = data["t"][::sample_every]
    for name, ecef in data["tracks"].items():
        pos = (ecef[::sample_every] * 1000).round(1)
        samples = np.column_stack([t, pos]).ravel().tolist()
        sat_passes = df[(df.satelit == name) & df["barič_u_traci"]]
        desc = "<br>".join(f"{r.vreme_lokalno} ({r.vreme_utc} UTC), {r.udaljenost_od_nadira_km} km"
                           for r in sat_passes.itertuples()) or "Barič nije bio u traci snimanja / Barič was not in the swath"
        doc.append({
            "id": name, "name": name, "availability": interval,
            "description": f"<b>{name}</b><br>Kada je Barič bio u traci snimanja (lokalno, UTC, udaljenost od nadira) / "
                           f"When Barič was in the swath (local, UTC, distance from nadir):<br>{desc}",
            "position": {"epoch": iso(START), "referenceFrame": "FIXED",
                         "interpolationAlgorithm": "LAGRANGE", "interpolationDegree": 5,
                         "cartesian": samples},
            "point": {"pixelSize": 6, "color": {"rgba": [255, 255, 255, 255]}},
            "label": {"text": name, "scale": 0.5, "pixelOffset": {"cartesian2": [0, -14]}},
            "path": {"leadTime": 0, "trailTime": 3000, "width": 1,
                     "material": {"solidColor": {"color": {"rgba": [120, 200, 255, 160]}}}},
        })
    return doc


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    snapshot, out = Path(argv[0]), Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    df, data = compute(snapshot)
    df.to_csv(out / "preleti_baric.csv", index=False)
    seen = df[df["barič_u_traci"]]
    seen.to_csv(out / "preleti_baric_u_traci.csv", index=False)
    (out / "preleti_baric.czml").write_text(json.dumps(to_czml(df, data)))
    print(f"{len(df)} preleta iznad horizonta, od toga {len(seen)} sa Baričem u traci")


if __name__ == "__main__":
    main()

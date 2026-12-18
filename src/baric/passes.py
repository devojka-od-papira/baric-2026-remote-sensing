"""Earth observation satellite passes over Barič, 12-20 December 2026.

Orbits are propagated with SGP4 from frozen GP elements (archive/gp/);
look angles and pass detection come from orbit_explorer. For every pass the
module reports the time of maximum elevation (UTC and local), the maximum
elevation, the distance of Barič from the sub-satellite point and whether
Barič was, approximately, inside the instrument swath.

    python -m baric.passes archive/gp/2026-12-13T0354Z outputs/

Outputs: baric_passes.csv, baric_passes_in_swath.csv and baric_passes.czml.
If archive/catalog/ exists next to the GP snapshot, baric.acquisitions then marks
which Sentinel-1/2 passes have a scene in the catalogue (columns acquired, scene_id).

Note: orbit_explorer currently reads data/inputs/ relative to the working
directory, so run this from the satellite-orbit-explorer root or set
PYTHONPATH accordingly.

SR: Preleti satelita za posmatranje Zemlje iznad Bariča, 12-20. decembar 2026.
Orbite se propagiraju modelom SGP4 iz zamrznutih GP elemenata (archive/gp/),
a uglovi posmatranja i detekcija preleta dolaze iz orbit_explorer-a. Za svaki
prelet modul daje vreme najveće elevacije (UTC i lokalno), najveću elevaciju,
udaljenost Bariča od podsatelitske tačke i procenu da li je Barič bio u traci
snimanja instrumenta. Izlaz: baric_passes.csv, baric_passes_in_swath.csv i
baric_passes.czml. Ako pored GP snimka postoji archive/catalog/, baric.acquisitions
zatim označava koji Sentinel-1/2 preleti imaju scenu u katalogu (kolone acquired,
scene_id). Napomena: orbit_explorer za sada čita data/inputs/ relativno
od radnog direktorijuma, pa se modul pokreće iz korena satellite-orbit-explorer-a.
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
STEP_S = 10.0  # propagation step, s / korak propagacije, s
EARTH_R_KM = 6371.0  # mean Earth radius / srednji poluprečnik Zemlje
LOCAL = timezone(timedelta(hours=1))  # CET, local time in Serbia / lokalno vreme u Srbiji


@dataclass(frozen=True)
class Instrument:
    """Simplified imaging geometry of one instrument.

    SR: Pojednostavljena geometrija snimanja jednog instrumenta.
    """

    name: str
    min_offset_km: float  # inner swath edge from the sub-satellite point / unutrašnja ivica trake
    max_offset_km: float  # outer swath edge from the sub-satellite point / spoljna ivica trake
    daylight_only: bool  # optical sensor, needs sunlight / optički senzor, treba mu dnevna svetlost
    right_looking: bool = False  # SAR looks right of the ground track / SAR gleda desno od putanje


# Approximate swath geometry from public mission specifications. Sentinel-1 IW:
# incidence angle 29-46°, about 340-625 km from the sub-satellite point, right-looking.
# This tells where an acquisition is POSSIBLE; whether one was actually made must
# be checked in the catalogue (Sentinel-1 does not acquire on every pass).
# SR: Približna geometrija trake iz javnih specifikacija misija. Sentinel-1 IW:
# upadni ugao 29-46°, oko 340-625 km od podsatelitske tačke, gleda udesno. Ovo
# pokazuje gde je snimak MOGUĆ; da li je zaista napravljen proverava se u katalogu
# (Sentinel-1 ne snima na svakom preletu).
INSTRUMENTS = {
    "SENTINEL-1": Instrument("SAR IW", 340, 625, False, right_looking=True),
    "SENTINEL-2": Instrument("MSI (290 km)", 0, 145, True),
    "LANDSAT": Instrument("OLI/TIRS (185 km)", 0, 92, True),
    "NOAA": Instrument("VIIRS (3040 km)", 0, 1520, False),
    "SUOMI NPP": Instrument("VIIRS (3040 km)", 0, 1520, False),
}

# Satellites included in the analysis (names as in the CelesTrak GP files).
# SR: Sateliti obuhvaćeni analizom (nazivi kao u CelesTrak GP fajlovima).
WANTED = (
    "SENTINEL-1A", "SENTINEL-1C", "SENTINEL-1D",
    "SENTINEL-2A", "SENTINEL-2B", "SENTINEL-2C",
    "LANDSAT 8", "LANDSAT 9",
    "NOAA 20 (JPSS-1)", "NOAA 21 (JPSS-2)", "SUOMI NPP",
)


def instrument_for(name: str) -> Instrument:
    """Return the instrument geometry for a satellite name, matched by prefix.

    SR: Vraća geometriju instrumenta za naziv satelita (poklapanje po prefiksu).
    """
    for prefix, inst in INSTRUMENTS.items():
        if name.startswith(prefix):
            return inst
    raise KeyError(name)


def load_tles(snapshot: Path) -> dict[str, Satrec]:
    """Read the wanted satellites from all three-line TLE files in a snapshot folder.

    SR: Učitava tražene satelite iz svih TLE fajlova (po tri reda) u folderu snimka.
    """
    sats = {}
    for path in sorted(snapshot.glob("*.tle")):
        lines = [ln.rstrip() for ln in path.read_text().splitlines() if ln.strip()]
        for i in range(0, len(lines) - 2, 3):
            name = lines[i].strip()
            if name in WANTED and name not in sats:
                sats[name] = Satrec.twoline2rv(lines[i + 1], lines[i + 2])
    missing = set(WANTED) - set(sats)
    if missing:
        raise SystemExit(f"No GP elements found for: {sorted(missing)}")
    return sats


def propagate(sat: Satrec, t_s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Propagate with SGP4; t_s are seconds from START. Returns TEME position and velocity (km, km/s).

    SR: Propagacija modelom SGP4; t_s su sekunde od START. Vraća položaj i brzinu u TEME (km, km/s).
    """
    jd0, fr0 = jday(START.year, START.month, START.day, 0, 0, 0)
    err, r, v = sat.sgp4_array(np.full_like(t_s, jd0), fr0 + t_s / 86400)
    if np.any(err):
        raise RuntimeError(f"SGP4 error {int(err[err != 0][0])}")
    return np.asarray(r), np.asarray(v)


def ground_distance_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    """Great-circle distance on a spherical Earth, km.

    SR: Rastojanje po velikom krugu na sfernoj Zemlji, km.
    """
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dl = np.radians(lon2 - lon1)
    c = np.sin(p1) * np.sin(p2) + np.cos(p1) * np.cos(p2) * np.cos(dl)
    return EARTH_R_KM * np.arccos(np.clip(c, -1, 1))


def solar_elevation_deg(when: datetime, lat: float, lon: float) -> float:
    """Solar elevation in degrees (NOAA approximation); sufficient for a day/night flag.

    SR: Visina Sunca u stepenima (NOAA aproksimacija); dovoljna za razlikovanje dana i noći.
    """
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
    """Find all passes above the horizon and classify whether Barič was in the swath.

    Returns the pass table and the sampled ECEF tracks used for the CZML export.

    SR: Pronalazi sve prelete iznad horizonta i procenjuje da li je Barič bio u traci
    snimanja. Vraća tabelu preleta i uzorkovane ECEF putanje za CZML izvoz.
    """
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
            # Side: Barič is right of the ground track if (v x r) . (site - sat) > 0.
            # SR: Barič je desno od pravca kretanja ako je (v x r) . (lokacija - satelit) > 0.
            vel_dir = v[i] / np.linalg.norm(v[i])
            right = np.cross(vel_dir, r[i] / np.linalg.norm(r[i]))
            site_eci = np.linalg.solve(
                np.array([[np.cos(theta[i]), np.sin(theta[i]), 0],
                          [-np.sin(theta[i]), np.cos(theta[i]), 0], [0, 0, 1]]),
                look_site_ecef(),
            )
            side = "right" if np.dot(right, site_eci - r[i]) > 0 else "left"
            in_swath = inst.min_offset_km <= offset[i] <= inst.max_offset_km
            if inst.right_looking:
                in_swath &= side == "right"
            if inst.daylight_only:
                in_swath &= sun > 0
            rows.append({
                "satellite": name,
                "instrument": inst.name,
                "time_utc": when.strftime("%Y-%m-%d %H:%M:%S"),
                "time_local": when.astimezone(LOCAL).strftime("%Y-%m-%d %H:%M"),
                "max_elevation_deg": round(p.max_el_deg, 1),
                "nadir_offset_km": round(float(offset[i])),
                "side": side,
                "direction": "ascending" if v[i][2] > 0 else "descending",
                "sun_elevation_deg": round(sun, 1),
                "in_swath": bool(in_swath),
            })
    df = pd.DataFrame(rows).sort_values("time_utc").reset_index(drop=True)
    return df, {"t": t, "tracks": tracks}


def look_site_ecef() -> np.ndarray:
    """ECEF position of Barič, km.

    SR: ECEF položaj Bariča, km.
    """
    from orbit_explorer.frames import geodetic_to_ecef
    return geodetic_to_ecef(BARIC.lat_deg, BARIC.lon_deg, BARIC.height_km)[0]


def to_czml(df: pd.DataFrame, data: dict, sample_every: int = 6) -> list[dict]:
    """Build a CZML document with satellite tracks and a bilingual pass list for CesiumJS.

    SR: Pravi CZML dokument sa putanjama satelita i dvojezičnim spiskom preleta za CesiumJS.
    """
    iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
    interval = f"{iso(START)}/{iso(END)}"
    doc = [{
        "id": "document", "name": "Satellite passes over Barič", "version": "1.0",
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
        sat_passes = df[(df.satellite == name) & df["in_swath"]]
        desc = "<br>".join(f"{r.time_local} ({r.time_utc} UTC), {r.nadir_offset_km} km"
                           for r in sat_passes.itertuples()) or "Barič was not in the swath / Barič nije bio u traci snimanja"
        doc.append({
            "id": name, "name": name, "availability": interval,
            "description": f"<b>{name}</b><br>When Barič was in the swath (local, UTC, distance from nadir) / "
                           f"Kada je Barič bio u traci snimanja (lokalno, UTC, udaljenost od nadira):<br>{desc}",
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
    """CLI: python -m baric.passes <gp_snapshot_dir> <output_dir>.

    SR: Komandna linija: python -m baric.passes <folder_gp_snimka> <izlazni_folder>.
    """
    argv = sys.argv[1:] if argv is None else argv
    snapshot, out = Path(argv[0]), Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    df, data = compute(snapshot)
    df.to_csv(out / "baric_passes.csv", index=False)
    seen = df[df["in_swath"]]
    seen.to_csv(out / "baric_passes_in_swath.csv", index=False)
    (out / "baric_passes.czml").write_text(json.dumps(to_czml(df, data)))
    print(f"{len(df)} passes above the horizon, {len(seen)} with Barič inside the swath")
    # Mark which Sentinel-1/2 passes have a scene in the catalogue (baric.acquisitions).
    # SR: Označava koji Sentinel-1/2 preleti imaju scenu u katalogu (baric.acquisitions).
    catalog = snapshot.parent.parent / "catalog"
    if catalog.is_dir():
        from baric.acquisitions import run as mark_acquisitions
        mark_acquisitions(out, catalog)


if __name__ == "__main__":
    main()

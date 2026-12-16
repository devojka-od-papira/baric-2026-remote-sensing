"""Faza 2: noć događaja minut po minut iz geostacionarne orbite (EUMETSAT).

SEVIRI (Meteosat, 15 min, 3 km) i FCI (MTG-I1, 10 min, 1-2 km): kanal 3,9 µm
"vidi" toplotu požara, a 10,8 µm služi kao pozadina. Za svaki snimak računamo
temperaturu sjaja (BT) na pikselu Bariča i u okolini, pa crtamo krivu kroz
vreme i pravimo animaciju isečka.

Pristup: EUMETSAT Data Store. Ključevi se čitaju iz okruženja ili iz lokalnog
fajla .env (koji je u .gitignore i nikad ne ide na GitHub):

    EUMETSAT_CONSUMER_KEY=...
    EUMETSAT_CONSUMER_SECRET=...

    pip install -e ".[eo]"   # eumdac, satpy, pyresample, pyproj, matplotlib
    python -m baric.meteosat collections          # provera pristupa i ID-jeva
    python -m baric.meteosat diagnose             # ako preuzimanje vraća 403
    python -m baric.meteosat download seviri      # 02:30-05:30 UTC, ~13 fajlova
    python -m baric.meteosat download fci         # samo deo diska oko Bariča
    python -m baric.meteosat analyze seviri       # kriva BT i animacija u outputs/
    python -m baric.meteosat download li          # MTG munje (LI) za istu noć
    python -m baric.meteosat analyze li           # munje u krugu 100 km od Bariča
"""

import math
import os
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

LAT, LON = 44.6548, 20.2656  # FIRMS tačka 12. 12. 10:34 UTC
# Prve eksplozije: "nešto posle 03:00 po lokalnom" (02:00 UTC); uzimamo i pola sata pre
START = datetime(2026, 12, 12, 1, 30, tzinfo=timezone.utc)
END = datetime(2026, 12, 12, 5, 30, tzinfo=timezone.utc)
DATA = Path("data/meteosat")
OUT = Path("outputs")
DOCS = Path("docs/data")
COLLECTIONS = {
    "seviri": "EO:EUM:DAT:MSG:HRSEVIRI",  # MSG 0°, 15 min, native
    "fci": "EO:EUM:DAT:0662",             # MTG FCI L1c FDHSI 0°, 10 min
    "li": "EO:EUM:DAT:0691",              # MTG LI L2 Lightning Flashes
}
LI_RADIUS_KM = 100
BBOX = (19.0, 43.6, 21.5, 45.7)  # lon/lat isečak za slike


def credentials() -> tuple[str, str]:
    env = Path(".env")
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    try:
        return os.environ["EUMETSAT_CONSUMER_KEY"], os.environ["EUMETSAT_CONSUMER_SECRET"]
    except KeyError:
        raise SystemExit("Nema EUMETSAT_CONSUMER_KEY / EUMETSAT_CONSUMER_SECRET u .env ili okruženju.")


def datastore():
    import eumdac
    return eumdac.DataStore(eumdac.AccessToken(credentials()))


def list_collections() -> None:
    ds = datastore()
    for c in ds.collections:
        t = str(c.title)
        if any(k in t for k in ("SEVIRI", "FCI", "Lightning", "LI ")):
            print(c, "|", t)


def diagnose() -> None:
    """Gde tačno puca preuzimanje: verzija, URL, preusmerenja, i da li je 403 po kolekciji."""
    import eumdac
    import requests
    ds = datastore()
    print("eumdac", eumdac.__version__)
    print("download osnova:", ds.urls.get("datastore", "download"))
    print("EUMDAC_* promenljive:", sorted(k for k in os.environ if k.startswith("EUMDAC")) or "nema")
    print("~/.eumdac postoji:", (Path.home() / ".eumdac").exists())
    tests = dict(COLLECTIONS, li="EO:EUM:DAT:0691", rss="EO:EUM:DAT:MSG:MSG15-RSS")
    for name, cid in tests.items():
        try:
            prod = next(iter(ds.get_collection(cid).search(dtstart=START, dtend=END)))
        except StopIteration:
            print(f"{name}: nema proizvoda u prozoru")
            continue
        url = ds.urls.get("datastore", "download product", vars={"collection_id": cid, "product_id": str(prod)})
        r = requests.get(url, auth=ds.token.auth, stream=True, allow_redirects=True, timeout=60)
        hops = " -> ".join(f"{h.status_code} {h.url.split('/data/')[-1][:40]}" for h in r.history)
        print(f"{name}: {r.status_code} {r.reason}  {('preusmerenja: ' + hops) if hops else ''}")
        if r.status_code >= 400:
            print("   server kaže:", r.text[:300].replace("\n", " "))
        r.close()


def fci_chunks(lat: float = LAT, lon: float = LON, n_chunks: int = 40, lines: int = 5568) -> list[int]:
    """Koji od 40 FCI delova (od juga ka severu) pokriva Barič, plus susedi."""
    from pyproj import Proj
    h = 35_786_400.0
    p = Proj(proj="geos", h=h, lon_0=0, sweep="y", ellps="WGS84")
    _, y = p(lon, lat)
    line_from_south = lines / 2 + y / (h * 5.58871e-5 * 1)  # ~2 km na nadiru
    c = math.ceil(line_from_south / (lines / n_chunks))
    return [k for k in (c - 1, c, c + 1) if 1 <= k <= n_chunks]


def _forbidden(exc: Exception) -> bool:
    return "403" in str(exc) or "Unauthorised" in str(exc) or "Forbidden" in str(exc)


FORBIDDEN_HELP = """
EUMETSAT odbija preuzimanje (403), iako pretraga radi. To znači da nalog još nema
aktivnu licencu za ove podatke. Na https://user.eumetsat.int proveri profil i
prihvati uslove korišćenja (Data Licence / Terms and Conditions), sačekaj nekoliko
minuta, pa pokreni ponovo. Ključevi su ispravni; ne treba ih menjati."""


def download(kind: str) -> None:
    try:
        _download(kind)
    except Exception as exc:  # eumdac.product.ProductError i sl.
        if _forbidden(exc):
            raise SystemExit(f"{exc}\n{FORBIDDEN_HELP}")
        raise


def _download(kind: str) -> None:
    ds = datastore()
    coll = ds.get_collection(COLLECTIONS[kind])
    out = DATA / kind
    out.mkdir(parents=True, exist_ok=True)
    products = list(coll.search(dtstart=START, dtend=END))
    print(f"{kind}: {len(products)} proizvoda {START:%H:%M}-{END:%H:%M} UTC")
    chunks = fci_chunks() if kind == "fci" else None
    for prod in sorted(products, key=lambda p: p.sensing_start):
        if kind in ("seviri", "li"):
            target = out / f"{prod}.zip"
            if target.exists():
                continue
            with prod.open() as src, open(target, "wb") as dst:
                while block := src.read(1 << 20):
                    dst.write(block)
            print("  ", prod.sensing_start.strftime("%H:%M"), target.name[:60], flush=True)
        else:
            # FCI: celo telo diska je ~40 delova; uzimamo samo delove oko Bariča i TRAIL
            pdir = out / str(prod)
            pdir.mkdir(exist_ok=True)
            for entry in prod.entries:
                name = Path(entry).name
                keep = "TRAIL" in name or any(f"_{k:04d}.nc" in name for k in chunks)
                if not keep or (pdir / name).exists():
                    continue
                with prod.open(entry=entry) as src, open(pdir / name, "wb") as dst:
                    while block := src.read(1 << 20):
                        dst.write(block)
            print("  ", pdir.name, sorted(p.name[-8:] for p in pdir.glob("*.nc")))


def scenes(kind: str):
    from satpy import Scene
    base = DATA / kind
    if kind == "seviri":
        for z in sorted(base.glob("*.zip")):
            nat = base / (z.stem + ".nat")
            if not nat.exists():
                with zipfile.ZipFile(z) as zf:
                    name = next(n for n in zf.namelist() if n.endswith(".nat"))
                    nat.write_bytes(zf.read(name))
            yield Scene(reader="seviri_l1b_native", filenames=[str(nat)]), ("IR_039", "IR_108")
    else:
        for d in sorted(p for p in base.iterdir() if p.is_dir()):
            yield Scene(reader="fci_l1c_nc", filenames=[str(f) for f in d.glob("*.nc")]), ("ir_38", "ir_105")


def analyze_li() -> None:
    """MTG LI bljeskovi u krugu od LI_RADIUS_KM oko Bariča i najbliža ostala aktivnost.

    LI je optički senzor: beleži svaki jak bljesak sa vrha oblaka ili sa tla, pa
    izolovan bljesak u noći bez oluje može biti eksplozija, a ne munja.
    """
    import csv
    import io
    import json

    import numpy as np
    import xarray as xr

    rows, far = [], None
    zips = sorted((DATA / "li").glob("*.zip"))
    if not zips:
        raise SystemExit(f"Nema LI fajlova u {DATA / 'li'}; prvo: python -m baric.meteosat download li")
    for k, z in enumerate(zips, 1):
        n_before = len(rows)
        with zipfile.ZipFile(z) as zf:
            for name in zf.namelist():
                if not name.endswith(".nc") or "TRAIL" in name.upper():
                    continue
                ds = xr.open_dataset(io.BytesIO(zf.read(name)), engine="h5netcdf")
                if ds["latitude"].size == 0:
                    continue
                lat, lon = ds["latitude"].values.astype(float), ds["longitude"].values.astype(float)
                d = np.hypot((lat - LAT) * 111, (lon - LON) * 111 * math.cos(math.radians(LAT)))
                t = ds["flash_time"].values
                for i in np.nonzero(d <= LI_RADIUS_KM)[0]:
                    rows.append({"vreme_utc": str(t[i])[:19],
                                 "lat": round(float(lat[i]), 4), "lon": round(float(lon[i]), 4),
                                 "udaljenost_km": round(float(d[i]), 1),
                                 "radijansa": int(ds["radiance"].values[i]),
                                 "trajanje_ms": int(ds["flash_duration"].values[i]),
                                 "grupa": int(ds["number_of_groups"].values[i]),
                                 "dogadjaja": int(ds["number_of_events"].values[i])})
                out = np.nonzero(d > LI_RADIUS_KM)[0]
                if out.size:
                    j = out[np.argmin(d[out])]
                    if far is None or d[j] < far[0]:
                        far = (float(d[j]), str(t[j])[:19], float(lat[j]), float(lon[j]))
        print(f"  [{k}/{len(zips)}] {z.name.split("_OPE_")[-1][8:12]} UTC: {len(rows) - n_before} u krugu", flush=True)
    rows.sort(key=lambda r: r["vreme_utc"])
    OUT.mkdir(exist_ok=True)
    path = OUT / "li_baric_noc.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["vreme_utc"])
        w.writeheader()
        w.writerows(rows)
    gj = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
         "properties": r} for r in rows]}
    (DOCS / "li_baric.geojson").write_text(json.dumps(gj, indent=1))
    print(f"REZULTAT: {len(zips)} LI fajlova; bljeskova u krugu {LI_RADIUS_KM} km: {len(rows)}")
    for r in rows:
        print(f"  {r['vreme_utc']} UTC  {r['lat']}, {r['lon']}  {r['udaljenost_km']} km  "
              f"radijansa {r['radijansa']}, {r['trajanje_ms']} ms")
    if far:
        print(f"Najbliži bljesak van kruga: {far[0]:.0f} km, {far[1]} UTC ({far[2]:.2f}, {far[3]:.2f})")
    print("Izlaz:", path, "i", DOCS / "li_baric.geojson")


def analyze(kind: str) -> None:
    if kind == "li":
        return analyze_li()
    import csv

    import matplotlib.pyplot as plt
    import numpy as np
    from pyresample import create_area_def

    area = create_area_def("baric", "EPSG:4326", area_extent=BBOX,
                           resolution=0.02 if kind == "seviri" else 0.01)
    lons, lats = area.get_lonlats()
    iy, ix = np.unravel_index(np.argmin((lats - LAT) ** 2 + (lons - LON) ** 2), lats.shape)
    dist = np.hypot((lats - LAT) * 111, (lons - LON) * 111 * math.cos(math.radians(LAT)))
    ring = (dist > 20) & (dist < 60)

    rows, frames = [], []
    for scn, (mir, tir) in scenes(kind):
        scn.load([mir, tir])
        loc = scn.resample(area, resampler="nearest", radius_of_influence=6000)
        a39 = loc[mir].values.astype(float)
        a108 = loc[tir].values.astype(float)
        t = scn.start_time
        win = a39[max(iy - 1, 0):iy + 2, max(ix - 1, 0):ix + 2]
        rows.append({
            "vreme_utc": f"{t:%H:%M}",
            "bt39_baric_K": round(float(np.nanmax(win)), 2),
            "bt39_okolina_K": round(float(np.nanmedian(a39[ring])), 2),
            "razlika39_K": round(float(np.nanmax(win) - np.nanmedian(a39[ring])), 2),
            "bt39_minus_bt108_K": round(float(np.nanmax(win - a108[max(iy - 1, 0):iy + 2, max(ix - 1, 0):ix + 2])), 2),
        })
        frames.append((t, a39 - np.nanmedian(a39[ring])))
        print(rows[-1])

    OUT.mkdir(exist_ok=True)
    with open(OUT / f"{kind}_baric_noc.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    fig, ax = plt.subplots(figsize=(9, 4), constrained_layout=True)
    x = [r["vreme_utc"] for r in rows]
    ax.plot(x, [r["razlika39_K"] for r in rows], "o-", color="orangered", label="3,9 µm: Barič − okolina")
    ax.plot(x, [r["bt39_minus_bt108_K"] for r in rows], "s--", color="gray", label="3,9 − 10,8 µm na Bariču")
    ax.axvspan("03:00", "05:00", color="orange", alpha=0.08)
    ax.set_ylabel("K")
    ax.set_title(f"{kind.upper()}: Barič, noć 12. decembra 2026. (UTC)")
    ax.tick_params(axis="x", rotation=60)
    ax.legend()
    fig.savefig(OUT / f"{kind}_baric_noc.png", dpi=130)

    # Animacija isečka: anomalija 3,9 µm u odnosu na okolinu
    from matplotlib.animation import FuncAnimation, PillowWriter
    fig, ax = plt.subplots(figsize=(6, 5.5), constrained_layout=True)
    im = ax.imshow(frames[0][1], extent=(BBOX[0], BBOX[2], BBOX[1], BBOX[3]),
                   cmap="inferno", vmin=-3, vmax=15)
    ax.plot(LON, LAT, "o", mfc="none", mec="cyan", ms=12)
    fig.colorbar(im, ax=ax, label="3,9 µm, K iznad okoline")
    title = ax.set_title("")

    def step(i):
        im.set_data(frames[i][1])
        title.set_text(f"{kind.upper()} 3,9 µm, {frames[i][0]:%d. %m. %H:%M} UTC")
        return im, title

    FuncAnimation(fig, step, frames=len(frames)).save(OUT / f"{kind}_baric_noc.gif",
                                                       writer=PillowWriter(fps=2))
    print("Izlaz:", OUT / f"{kind}_baric_noc.png", OUT / f"{kind}_baric_noc.gif")


if __name__ == "__main__":
    cmd = sys.argv[1]
    kind = sys.argv[2] if len(sys.argv) > 2 else "seviri"
    {"collections": lambda: list_collections(), "diagnose": lambda: diagnose(),
     "download": lambda: download(kind),
     "analyze": lambda: analyze(kind)}[cmd]()

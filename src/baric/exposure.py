"""Izloženost oko kompleksa „Prva iskra“ u Bariču.

Ovaj modul meri šta se nalazi u zonama od 500 m, 1 km i 2 km oko mesta
događaja od 12. decembra 2026: zgrade, osetljive objekte (škole, vrtići,
zdravstvo, verski objekti), procenjeni broj stanovnika i reljef.

Važno: sve brojke su **izloženost** (ko je živeo i šta je stajalo u zoni),
a ne procena žrtava ili štete. Za povređene i poginule koriste se isključivo
zvanični izvori.

Izvori (svi otvoreni, preuzimaju se bez naloga):

* Zgrade, namena zemljišta i mesta: Overture Maps Foundation, izdanje
  ``OVERTURE_RELEASE`` (zgrade iz OpenStreetMap-a, ODbL, i Microsoft ML
  Buildings, CDLA-Permissive-2.0; mesta pod CDLA-Permissive-2.0).
* Stanovništvo: Meta Data for Good / CIESIN, High Resolution Settlement
  Layer v1.5 (~30 m, procena za 2020), CC BY 4.0. Opciono GHSL GHS-POP
  ako se raster preuzme lokalno (``ghsl_path``).
* Reljef: Copernicus DEM GLO-30, © DLR e.V. 2010–2014 i © Airbus Defence
  and Space GmbH 2014–2018, uz licencu ESA/Copernicus.
* Tačka požara: NASA FIRMS VIIRS NOAA-21, 12. 12. 2026. u 10:34 UTC,
  arhivirano u ``archive/firms/``.
"""
from __future__ import annotations

import glob
import os
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from rasterio.mask import mask as rio_mask

OVERTURE_RELEASE = "2026-11-18.0"
OVERTURE_BUCKET = "overturemaps-us-west-2"
HRSL_URL = (
    "https://dataforgood-fb-data.s3.amazonaws.com/hrsl-cogs/{layer}/v1.5/"
    "cog_globallat_40_lon_20_{short}-v1.5.1.tif"
)
HRSL_LAYERS = {
    "stanovnici": ("hrsl_general", "general"),
    "stariji_60plus": ("hrsl_elderly_60_plus", "elderly_60_plus"),
    "deca_do_5": ("hrsl_children_under_five", "children_under_five"),
}
DEM_URL = (
    "https://copernicus-dem-30m.s3.amazonaws.com/"
    "Copernicus_DSM_COG_10_N44_00_E020_00_DEM/"
    "Copernicus_DSM_COG_10_N44_00_E020_00_DEM.tif"
)

CRS_M = "EPSG:32634"  # UTM 34N, metri
RINGS_M = (500, 1000, 2000)
# Područje analize: 2 km od granice kompleksa plus rezerva.
BBOX = (20.20, 44.62, 20.33, 44.69)
EVENT_DATE = "2026-12-12"
SITE_NAME = "Прва Искра"

# Ilustracija prema IATG 01.80 / NATO AASTP-1, HD 1.1:
# udaljenost do naseljenih zgrada (IBD) ≈ 22,2 · Q^(1/3) m, Q u kg NEQ,
# formula za veće količine (otprilike Q > 4 500 kg). Količine ispod su
# PRIMERI, nisu podatak o tome šta je stvarno bilo uskladišteno.
IATG_IBD_K = 22.2
IATG_EXAMPLE_NEQ_KG = (10_000, 50_000, 100_000)

RESIDENTIAL_CLASSES = {"house", "apartments", "residential", "houseboat",
                       "detached", "semidetached_house", "terrace", "bungalow"}


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


# --------------------------------------------------------------------- FIRMS
def firms_detections(root: Path | None = None) -> gpd.GeoDataFrame:
    """VIIRS/MODIS detekcije iz arhive unutar ``BBOX`` za dan događaja."""
    root = root or repo_root()
    frames = []
    for f in sorted(glob.glob(str(root / "archive/firms/*/*.csv"))):
        df = pd.read_csv(f)
        if df.empty:
            continue
        x0, y0, x1, y1 = BBOX
        df = df[(df.longitude.between(x0, x1)) & (df.latitude.between(y0, y1))
                & (df.acq_date == EVENT_DATE)]
        if len(df):
            df = df.assign(izvor=Path(f).name)
            frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    return gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.longitude, df.latitude),
                            crs="EPSG:4326")


def firms_center(det: gpd.GeoDataFrame) -> shapely.Point:
    """Težište detekcija ponderisano snagom požara (FRP)."""
    w = det.frp.to_numpy()
    return shapely.Point(np.average(det.longitude, weights=w),
                         np.average(det.latitude, weights=w))


# ------------------------------------------------------------------ Overture
def _overture_query(theme: str, typ: str, bbox, columns):
    import pyarrow.compute as pc
    import pyarrow.dataset as ds
    import pyarrow.fs as pafs

    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    kw = {"anonymous": True, "region": "us-west-2"}
    if proxy:
        kw["proxy_options"] = proxy
    fs = pafs.S3FileSystem(**kw)
    path = f"{OVERTURE_BUCKET}/release/{OVERTURE_RELEASE}/theme={theme}/type={typ}/"
    d = ds.dataset(path, filesystem=fs, format="parquet")
    x0, y0, x1, y1 = bbox
    f = ((pc.field("bbox", "xmin") < x1) & (pc.field("bbox", "xmax") > x0)
         & (pc.field("bbox", "ymin") < y1) & (pc.field("bbox", "ymax") > y0))
    df = d.to_table(filter=f, columns=columns).to_pandas()
    geom = shapely.from_wkb(df.pop("geometry"))
    if "names" in df:
        df["ime"] = df.pop("names").map(lambda n: n.get("primary") if n else None)
    if "sources" in df:
        df["izvor"] = df.pop("sources").map(lambda s: s[0]["dataset"] if s is not None and len(s) else None)
    return gpd.GeoDataFrame(df, geometry=geom, crs="EPSG:4326")


def load_overture(cache: Path, bbox=BBOX) -> dict[str, gpd.GeoDataFrame]:
    """Zgrade, namena zemljišta i mesta; keš u ``data/overture``."""
    cache.mkdir(parents=True, exist_ok=True)
    spec = {
        "zgrade": ("buildings", "building", ["id", "names", "class", "subtype", "height",
                                              "num_floors", "sources", "geometry"]),
        "namena": ("base", "land_use", ["id", "names", "class", "subtype", "geometry"]),
        "mesta": ("places", "place", ["id", "names", "basic_category", "geometry"]),
    }
    out = {}
    for key, (theme, typ, cols) in spec.items():
        p = cache / f"{key}_{OVERTURE_RELEASE}.parquet"
        if p.exists():
            out[key] = gpd.read_parquet(p)
        else:
            g = _overture_query(theme, typ, bbox, cols)
            g.to_parquet(p)
            out[key] = g
    return out


def site_polygon(namena: gpd.GeoDataFrame) -> shapely.Geometry:
    """Industrijski kompleks: poligon „Прва Искра“ i industrijski poligoni koji se
    na njega nadovezuju (OSM preko Overture ``land_use``)."""
    ind = namena[namena["class"] == "industrial"].to_crs(CRS_M)
    core = ind[ind.ime == SITE_NAME]
    if core.empty:
        raise ValueError("Poligon kompleksa nije pronađen u OSM namenama")
    site = core.union_all()
    # Spoji susedne industrijske poligone (dodir ili razmak do 30 m), iterativno.
    while True:
        touch = ind[ind.distance(site) <= 30]
        new = touch.union_all()
        if new.equals(site) or new.area <= site.area + 1:
            break
        site = shapely.union(site, new)
    return site


# ---------------------------------------------------------------- zones
@dataclass
class Zones:
    ref_name: str
    ref_geom: shapely.Geometry  # CRS_M
    gdf: gpd.GeoDataFrame        # anuli + kumulativne zone, CRS_M


def make_zones(ref_geom, ref_name: str, rings=RINGS_M) -> Zones:
    """Anuli 0–500, 500–1000, 1000–2000 m oko tačke ili od granice kompleksa.

    Za kompleks, unutrašnjost samog kompleksa se isključuje (meri se okolina)."""
    rows, inner = [], (ref_geom if ref_geom.area > 0 else shapely.Point())
    prev = inner
    for r in rings:
        outer = ref_geom.buffer(r, quad_segs=64)
        rows.append({"zona": f"{prev_label(rings, r)}–{r} m", "do_m": r,
                     "vrsta": "prsten", "geometry": outer.difference(prev)})
        rows.append({"zona": f"ukupno do {r} m", "do_m": r, "vrsta": "kumulativno",
                     "geometry": outer.difference(inner)})
        prev = outer
    return Zones(ref_name, ref_geom, gpd.GeoDataFrame(rows, crs=CRS_M))


def prev_label(rings, r):
    i = list(rings).index(r)
    return 0 if i == 0 else rings[i - 1]


# --------------------------------------------------------------- facilities
FACILITY_RULES = [
    # (kategorija, namena.class, zgrade.class, mesta.basic_category)
    ("škola", {"school"}, {"school"}, {"school", "elementary_school", "high_school"}),
    ("vrtić", {"kindergarten"}, {"kindergarten"}, {"kindergarten", "preschool", "day_care_preschool"}),
    ("zdravstvo", {"clinic", "hospital", "doctors"}, {"hospital"},
     {"hospital", "clinic", "doctor", "medical_center", "pharmacy"}),
    ("verski objekat", {"place_of_worship"}, {"church"},
     {"christian_place_of_worship", "religious_organization", "place_of_worship"}),
    ("pošta i javne službe", {"public"}, {"post_office", "public"},
     {"post_office", "shipping_or_delivery_service", "police_station", "fire_station"}),
]


def sensitive_facilities(ov: dict[str, gpd.GeoDataFrame]) -> gpd.GeoDataFrame:
    """Osetljivi objekti iz tri sloja, objedinjeni (isti tip u krugu 75 m = jedan objekat).

    Prednost: OSM namena zemljišta > OSM zgrada > Overture mesto."""
    pts = []
    for kat, lu_c, b_c, p_c in FACILITY_RULES:
        for layer, col, vals, rank in (("namena", "class", lu_c, 0),
                                       ("zgrade", "class", b_c, 1),
                                       ("mesta", "basic_category", p_c, 2)):
            g = ov[layer]
            sel = g[g[col].isin(vals)]
            for _, r in sel.iterrows():
                pts.append({"kategorija": kat, "ime": r.get("ime"), "sloj": layer,
                            "rang": rank, "geometry": r.geometry.representative_point()})
    f = gpd.GeoDataFrame(pts, crs="EPSG:4326").to_crs(CRS_M)
    f = f.sort_values(["rang"]).reset_index(drop=True)
    keep = []
    for i, r in f.iterrows():
        if any(k["kategorija"] == r.kategorija and k["geometry"].distance(r.geometry) < 75
               for k in keep):
            continue
        keep.append(r)
    return gpd.GeoDataFrame(keep, crs=CRS_M).drop(columns="rang").reset_index(drop=True)


# ---------------------------------------------------------------- rasters
def raster_sum(url: str, geoms_4326) -> list[float]:
    out = []
    with rasterio.open(url) as src:
        for g in geoms_4326:
            if g.is_empty:
                out.append(0.0)
                continue
            arr, _ = rio_mask(src, [g], crop=True, filled=True, nodata=np.nan)
            out.append(float(np.nansum(arr)))
    return out


def raster_stats(url: str, geoms_4326):
    out = []
    with rasterio.open(url) as src:
        for g in geoms_4326:
            arr, _ = rio_mask(src, [g], crop=True, filled=True, nodata=np.nan)
            a = arr[np.isfinite(arr)]
            out.append((float(a.min()), float(np.mean(a)), float(a.max())))
    return out


# --------------------------------------------------------------- exposure
def exposure_table(z: Zones, zgrade: gpd.GeoDataFrame, objekti: gpd.GeoDataFrame,
                   ghsl_path: str | None = None) -> pd.DataFrame:
    zones = z.gdf
    b = zgrade.to_crs(CRS_M)
    b = b.assign(povrsina_m2=b.area, geometry=b.representative_point())
    b["stambena_osm"] = b["class"].isin(RESIDENTIAL_CLASSES)
    j = gpd.sjoin(b, zones[["zona", "geometry"]], predicate="within")
    agg = j.groupby("zona").agg(zgrade=("id", "size"),
                                stambene_oznacene_osm=("stambena_osm", "sum"),
                                povrsina_zgrada_ha=("povrsina_m2", lambda s: s.sum() / 1e4))
    fo = gpd.sjoin(objekti, zones[["zona", "geometry"]], predicate="within")
    fac = fo.pivot_table(index="zona", columns="kategorija", values="ime",
                         aggfunc="size", fill_value=0)
    fac.columns = [f"objekti: {c}" for c in fac.columns]

    g4326 = list(zones.to_crs("EPSG:4326").geometry)
    pop = {k: raster_sum(HRSL_URL.format(layer=l, short=s), g4326)
           for k, (l, s) in HRSL_LAYERS.items()}
    if ghsl_path:
        geoms = list(zones.to_crs(rasterio.open(ghsl_path).crs).geometry)
        pop["stanovnici_GHSL"] = raster_sum(ghsl_path, geoms)
    dem = raster_stats(DEM_URL, g4326)

    t = zones[["zona", "do_m", "vrsta"]].copy()
    t["povrsina_km2"] = zones.area / 1e6
    t = t.join(agg, on="zona").join(fac, on="zona").fillna(0)
    for k, v in pop.items():
        t[k + "_HRSL" if k in HRSL_LAYERS else k] = np.round(v, -1)
    t["visina_min_m"] = [d[0] for d in dem]
    t["visina_sr_m"] = [d[1] for d in dem]
    t["visina_max_m"] = [d[2] for d in dem]
    t.insert(0, "referenca", z.ref_name)
    for c in ["zgrade", "stambene_oznacene_osm"] + [c for c in t if c.startswith("objekti")]:
        t[c] = t[c].astype(int)
    return t


def iatg_illustration(z: Zones, zgrade: gpd.GeoDataFrame, site,
                      neq_kg=IATG_EXAMPLE_NEQ_KG) -> pd.DataFrame:
    """ILUSTRACIJA: koliko zgrada van kompleksa leži unutar IBD = 22,2·Q^(1/3) od referentne tačke
    za primerne količine eksploziva. Nije podatak o stvarnim količinama."""
    b = zgrade.to_crs(CRS_M).representative_point()
    b = b[~b.within(site)]  # samo zgrade van kompleksa
    rows = []
    for q in neq_kg:
        d = IATG_IBD_K * q ** (1 / 3)
        rows.append({"primer_NEQ_t": q / 1000, "IBD_m": round(d),
                     "zgrada_van_kompleksa_unutar_IBD": int(b.within(z.ref_geom.buffer(d)).sum())})
    return pd.DataFrame(rows)


def nearest_distances(site, zgrade, objekti) -> pd.DataFrame:
    """Najbliže stambene zgrade i osetljivi objekti od granice kompleksa."""
    b = zgrade.to_crs(CRS_M)
    b = b[~b.representative_point().within(site)]
    rows = []
    res = b[b["class"].isin(RESIDENTIAL_CLASSES)]
    rows.append({"objekat": "najbliža zgrada (bilo koja, van kompleksa)",
                 "udaljenost_m": round(b.distance(site).min())})
    rows.append({"objekat": "najbliža zgrada označena kao stambena u OSM",
                 "udaljenost_m": round(res.distance(site).min())})
    for kat, g in objekti.groupby("kategorija"):
        d = g.distance(site)
        i = d.idxmin()
        rows.append({"objekat": f"najbliži objekat: {kat} ({g.loc[i, 'ime'] or 'bez imena'})",
                     "udaljenost_m": round(d.min())})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ run
def run(out_dir: Path | None = None, ghsl_path: str | None = None) -> dict:
    root = repo_root()
    out_dir = out_dir or root / "outputs/izlozenost"
    out_dir.mkdir(parents=True, exist_ok=True)
    ov = load_overture(root / "data/overture")
    det = firms_detections(root)
    center = gpd.GeoSeries([firms_center(det)], crs="EPSG:4326").to_crs(CRS_M).iloc[0]
    site = site_polygon(ov["namena"])
    objekti = sensitive_facilities(ov)
    zones_pt = make_zones(center, "tačka požara (FIRMS)")
    zones_site = make_zones(site, "granica kompleksa (OSM)")

    tab = pd.concat([exposure_table(zones_site, ov["zgrade"], objekti, ghsl_path),
                     exposure_table(zones_pt, ov["zgrade"], objekti, ghsl_path)],
                    ignore_index=True)
    tab.to_csv(out_dir / "izlozenost_po_zonama.csv", index=False)
    iatg = iatg_illustration(zones_pt, ov["zgrade"], site)
    iatg.to_csv(out_dir / "iatg_ilustracija.csv", index=False)
    near = nearest_distances(site, ov["zgrade"], objekti)
    near.to_csv(out_dir / "najblize_udaljenosti.csv", index=False)

    obj = objekti.copy()
    obj["udaljenost_od_granice_m"] = obj.distance(site).round()
    obj.to_crs("EPSG:4326").to_file(out_dir / "osetljivi_objekti.geojson", driver="GeoJSON")
    zl = pd.concat([zones_site.gdf.assign(referenca=zones_site.ref_name),
                    zones_pt.gdf.assign(referenca=zones_pt.ref_name)])
    gpd.GeoDataFrame(zl, crs=CRS_M).to_crs("EPSG:4326").to_file(
        out_dir / "zone.geojson", driver="GeoJSON")
    gpd.GeoDataFrame({"ime": ["kompleks Prva iskra (OSM)"]}, geometry=[site], crs=CRS_M) \
        .to_crs("EPSG:4326").to_file(out_dir / "kompleks.geojson", driver="GeoJSON")
    det[["latitude", "longitude", "acq_date", "acq_time", "satellite", "confidence", "frp",
         "izvor", "geometry"]].to_file(out_dir / "firms_detekcije.geojson", driver="GeoJSON")

    return dict(ov=ov, det=det, center=center, site=site, objekti=objekti,
                zones_pt=zones_pt, zones_site=zones_site, tabela=tab, iatg=iatg,
                najblize=near, out_dir=out_dir)


if __name__ == "__main__":
    r = run()
    pd.set_option("display.width", 250, "display.max_columns", 40)
    print(r["tabela"].to_string())
    print(r["najblize"].to_string())
    print(r["iatg"].to_string())

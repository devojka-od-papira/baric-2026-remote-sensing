"""Exposure around the Barič industrial complex (500 m, 1 km and 2 km zones).

Counts what was located in each zone: buildings, sensitive facilities (schools,
kindergartens, healthcare, places of worship, post and public services), modelled
resident population and terrain height.

All figures describe exposure (who lived and what stood in each zone). They are
not estimates of casualties or damage; those come only from official sources.

Zones are built in two ways:
  * from the boundary of the complex (OSM land use), excluding the complex itself,
    as in land-use planning around hazardous sites (Seveso III, Art. 13);
  * from the fire location, the FRP-weighted centroid of the FIRMS VIIRS
    detections of 12 Dec 2026 (in the current archive: two NOAA-21 pixels at
    10:34 UTC), including the complex.

Sources (all open, no account needed):
  * buildings, land use, places: Overture Maps Foundation, release OVERTURE_RELEASE
    (OpenStreetMap, ODbL; Microsoft ML Buildings, CDLA-Permissive-2.0);
  * population: Meta Data for Good / CIESIN High Resolution Settlement Layer v1.5
    (~30 m, 2020 estimate, CC BY 4.0); an optional local GHSL GHS-POP raster can be
    added for comparison (ghsl_path);
  * terrain: Copernicus DEM GLO-30 (© DLR 2010-2014, © Airbus 2014-2018, ESA licence);
  * fire location: NASA FIRMS VIIRS, archive/firms/.

    python -m baric.exposure [outputs/]

Outputs: outputs/baric_exposure_*.csv / .geojson (maps: baric.exposure_maps).

SR: Izloženost oko industrijskog kompleksa u Bariču (zone od 500 m, 1 km i 2 km).
Za svaku zonu broji šta se u njoj nalazilo: zgrade, osetljive objekte (škole,
vrtiće, zdravstvene ustanove, verske objekte, poštu i javne službe), modelovani
broj stanovnika i nadmorsku visinu terena.

Sve brojke opisuju izloženost (ko je živeo i šta je postojalo u zoni). To nisu
procene žrtava ili štete; takvi podaci dolaze samo iz zvaničnih izvora.

Zone se prave na dva načina:
  * od granice kompleksa (OSM namena zemljišta), bez samog kompleksa, kao u
    planiranju namene prostora oko opasnih postrojenja (Seveso III, čl. 13);
  * od lokacije požara, težišta FIRMS VIIRS detekcija od 12. 12. 2026. ponderisanog
    snagom zračenja požara (FRP; u trenutnoj arhivi: dva NOAA-21 piksela u 10:34 UTC),
    uključujući kompleks.

Izvori (svi otvoreni, bez naloga): zgrade, namena zemljišta i mesta iz Overture
Maps (OpenStreetMap, ODbL; Microsoft ML Buildings, CDLA-Permissive-2.0);
stanovništvo iz Meta Data for Good / CIESIN HRSL v1.5 (~30 m, procena za 2020,
CC BY 4.0), uz opcioni lokalni GHSL GHS-POP raster za poređenje (ghsl_path);
teren iz Copernicus DEM GLO-30; lokacija požara iz NASA FIRMS VIIRS (archive/firms/).
Izlaz: outputs/baric_exposure_*.csv / .geojson (karte pravi baric.exposure_maps).
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from rasterio.mask import mask as rio_mask

# Data sources (fixed release / tile for reproducibility).
# SR: Izvori podataka (fiksno izdanje i pločica radi ponovljivosti).
OVERTURE_RELEASE = "2026-11-18.0"
OVERTURE_BUCKET = "overturemaps-us-west-2"
HRSL_URL = (
    "https://dataforgood-fb-data.s3.amazonaws.com/hrsl-cogs/{layer}/v1.5/"
    "cog_globallat_40_lon_20_{short}-v1.5.1.tif"
)
HRSL_LAYERS = {  # output column -> (S3 folder, file infix) / izlazna kolona -> (S3 folder, deo imena fajla)
    "population_hrsl": ("hrsl_general", "general"),
    "population_60plus_hrsl": ("hrsl_elderly_60_plus", "elderly_60_plus"),
    "population_under5_hrsl": ("hrsl_children_under_five", "children_under_five"),
}
DEM_URL = (
    "https://copernicus-dem-30m.s3.amazonaws.com/"
    "Copernicus_DSM_COG_10_N44_00_E020_00_DEM/"
    "Copernicus_DSM_COG_10_N44_00_E020_00_DEM.tif"
)

CRS_M = "EPSG:32634"  # UTM 34N, metres / metri
RINGS_M = (500, 1000, 2000)  # zone radii / poluprečnici zona
BBOX = (20.20, 44.62, 20.33, 44.69)  # 2 km around the complex plus margin (lon/lat) / 2 km oko kompleksa uz rezervu
EVENT_DATE = "2026-12-12"
SITE_NAME = "Прва Искра"  # OSM name of the industrial land-use polygon / OSM naziv industrijskog poligona
SITE_MERGE_GAP_M = 30  # closer industrial polygons join the site / bliži industrijski poligoni pripajaju se kompleksu
DEDUP_DISTANCE_M = 75  # same facility type closer than this counts once / isti tip objekta bliži od ovoga broji se jednom

# Illustration only, after IATG 01.80 / NATO AASTP-1 for hazard division 1.1:
# inhabited building distance IBD ~ 22.2 * Q^(1/3) m, Q = net explosive quantity in kg
# (expression for larger quantities). The quantities are EXAMPLES, not information
# about what was stored on site.
# SR: Samo ilustracija, prema IATG 01.80 / NATO AASTP-1 za klasu opasnosti 1.1:
# rastojanje do naseljenih zgrada IBD ~ 22,2 * Q^(1/3) m, Q = neto eksplozivna masa u kg
# (izraz za veće količine). Količine su PRIMERI, a ne podatak o tome šta je bilo uskladišteno.
IATG_IBD_K = 22.2
IATG_EXAMPLE_NEQ_KG = (10_000, 50_000, 100_000)

# Overture building classes counted as residential. / Overture klase zgrada koje se broje kao stambene.
RESIDENTIAL_CLASSES = {"house", "apartments", "residential", "houseboat",
                       "detached", "semidetached_house", "terrace", "bungalow"}

# (category, land_use class, building class, place basic_category)
# SR: (kategorija, klasa namene zemljišta, klasa zgrade, osnovna kategorija mesta)
FACILITY_RULES = [
    ("school", {"school"}, {"school"}, {"school", "elementary_school", "high_school"}),
    ("kindergarten", {"kindergarten"}, {"kindergarten"},
     {"kindergarten", "preschool", "day_care_preschool"}),
    ("healthcare", {"clinic", "hospital", "doctors"}, {"hospital"},
     {"hospital", "clinic", "doctor", "medical_center", "pharmacy"}),
    ("place_of_worship", {"place_of_worship"}, {"church"},
     {"christian_place_of_worship", "religious_organization", "place_of_worship"}),
    ("post_public_service", {"public"}, {"post_office", "public"},
     {"post_office", "shipping_or_delivery_service", "police_station", "fire_station"}),
]
FACILITY_CATEGORIES = [r[0] for r in FACILITY_RULES]


def repo_root() -> Path:
    """Repository root (two levels above src/baric/). / Koren repozitorijuma (dva nivoa iznad src/baric/)."""
    return Path(__file__).resolve().parents[2]


# ----------------------------------------------------------------------------- FIRMS
def firms_detections(root: Path | None = None) -> gpd.GeoDataFrame:
    """FIRMS VIIRS (375 m) detections from archive/firms/ inside BBOX on the event date.

    MODIS (1 km) files are skipped. Rolling 7-day snapshots overlap, so detections
    repeated across snapshots are kept once.

    SR: FIRMS VIIRS (375 m) detekcije iz archive/firms/ unutar BBOX na dan događaja.
    MODIS (1 km) fajlovi se preskaču. Sedmodnevni snimci se preklapaju, pa se
    detekcije koje se ponavljaju računaju jednom.
    """
    root = root or repo_root()
    x0, y0, x1, y1 = BBOX
    frames = []
    for f in sorted((root / "archive/firms").glob("*/*VIIRS*.csv")):
        df = pd.read_csv(f)
        df = df[df.longitude.between(x0, x1) & df.latitude.between(y0, y1)
                & (df.acq_date == EVENT_DATE)]
        if len(df):
            frames.append(df.assign(source_file=f.name))
    if not frames:
        raise FileNotFoundError(f"no FIRMS detections for {EVENT_DATE} in {root / 'archive/firms'}")
    df = (pd.concat(frames, ignore_index=True)
          .drop_duplicates(["latitude", "longitude", "acq_date", "acq_time", "satellite"])
          .reset_index(drop=True))
    return gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.longitude, df.latitude),
                            crs="EPSG:4326")


def firms_center(det: gpd.GeoDataFrame) -> shapely.Point:
    """Centroid of the detections weighted by fire radiative power (FRP).

    SR: Težište detekcija ponderisano snagom zračenja požara (FRP).
    """
    w = det.frp.to_numpy()
    return shapely.Point(np.average(det.longitude, weights=w),
                         np.average(det.latitude, weights=w))


# -------------------------------------------------------------------------- Overture
def _overture_query(theme: str, typ: str, bbox, columns) -> gpd.GeoDataFrame:
    """Read one Overture theme/type for a bbox directly from the public S3 GeoParquet.

    SR: Čita jednu Overture temu/tip za zadati obuhvat direktno iz javnog S3 GeoParquet-a.
    """
    import pyarrow.compute as pc
    import pyarrow.dataset as ds
    import pyarrow.fs as pafs

    kw = {"anonymous": True, "region": "us-west-2"}
    # Honour an HTTPS proxy if one is configured. / Koristi HTTPS proksi ako je podešen.
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if proxy:
        kw["proxy_options"] = proxy
    fs = pafs.S3FileSystem(**kw)
    path = f"{OVERTURE_BUCKET}/release/{OVERTURE_RELEASE}/theme={theme}/type={typ}/"
    x0, y0, x1, y1 = bbox
    flt = ((pc.field("bbox", "xmin") < x1) & (pc.field("bbox", "xmax") > x0)
           & (pc.field("bbox", "ymin") < y1) & (pc.field("bbox", "ymax") > y0))
    df = ds.dataset(path, filesystem=fs, format="parquet").to_table(
        filter=flt, columns=columns).to_pandas()
    geom = shapely.from_wkb(df.pop("geometry"))
    if "names" in df:
        df["name"] = df.pop("names").map(lambda n: n.get("primary") if n else None)
    if "sources" in df:
        df["source"] = df.pop("sources").map(
            lambda s: s[0]["dataset"] if s is not None and len(s) else None)
    return gpd.GeoDataFrame(df, geometry=geom, crs="EPSG:4326")


def load_overture(cache: Path, bbox=BBOX) -> dict[str, gpd.GeoDataFrame]:
    """Buildings, land use and places, cached as GeoParquet in data/overture/.

    SR: Zgrade, namena zemljišta i mesta, keširani kao GeoParquet u data/overture/.
    """
    cache.mkdir(parents=True, exist_ok=True)
    spec = {
        "buildings": ("buildings", "building", ["id", "names", "class", "subtype", "height",
                                                 "num_floors", "sources", "geometry"]),
        "land_use": ("base", "land_use", ["id", "names", "class", "subtype", "geometry"]),
        "places": ("places", "place", ["id", "names", "basic_category", "geometry"]),
    }
    out = {}
    for key, (theme, typ, cols) in spec.items():
        p = cache / f"{key}_{OVERTURE_RELEASE}.parquet"
        if not p.exists():
            _overture_query(theme, typ, bbox, cols).to_parquet(p)
        out[key] = gpd.read_parquet(p)
    return out


def site_polygon(land_use: gpd.GeoDataFrame) -> shapely.Geometry:
    """The complex: the named OSM industrial polygon plus industrial polygons that
    touch it or lie within SITE_MERGE_GAP_M of it (repeated until nothing is added).

    SR: Kompleks: imenovani OSM industrijski poligon i industrijski poligoni koji ga
    dodiruju ili su na manje od SITE_MERGE_GAP_M (ponavlja se dok se ništa ne doda).
    """
    ind = land_use[land_use["class"] == "industrial"].to_crs(CRS_M)
    core = ind[ind["name"] == SITE_NAME]
    if core.empty:
        raise ValueError(f"industrial polygon {SITE_NAME!r} not found in Overture land use")
    site = core.union_all()
    while True:
        grown = shapely.union(site, ind[ind.distance(site) <= SITE_MERGE_GAP_M].union_all())
        if grown.area <= site.area + 1:
            return site
        site = grown


# ----------------------------------------------------------------------------- zones
@dataclass
class Zones:
    """A set of zones around one reference geometry. / Skup zona oko jedne referentne geometrije."""

    reference: str
    geom: shapely.Geometry  # in CRS_M / u CRS_M
    gdf: gpd.GeoDataFrame   # rings and cumulative zones, in CRS_M / prstenovi i kumulativne zone


def make_zones(ref_geom: shapely.Geometry, reference: str, rings=RINGS_M) -> Zones:
    """Rings 0-500, 500-1000, 1000-2000 m and cumulative zones around a point or polygon.
    For a polygon the polygon itself is excluded.

    SR: Prstenovi 0-500, 500-1000, 1000-2000 m i kumulativne zone oko tačke ili poligona.
    Kod poligona se sam poligon isključuje.
    """
    inner = ref_geom if ref_geom.area > 0 else shapely.Point()
    rows, prev, prev_r = [], inner, 0
    for r in rings:
        outer = ref_geom.buffer(r, quad_segs=64)
        rows.append({"zone": f"{prev_r}-{r} m", "to_m": r, "kind": "ring",
                     "geometry": outer.difference(prev)})
        rows.append({"zone": f"0-{r} m total", "to_m": r, "kind": "cumulative",
                     "geometry": outer.difference(inner)})
        prev, prev_r = outer, r
    return Zones(reference, ref_geom, gpd.GeoDataFrame(rows, crs=CRS_M))


# ------------------------------------------------------------------------ facilities
def sensitive_facilities(ov: dict[str, gpd.GeoDataFrame]) -> gpd.GeoDataFrame:
    """Sensitive facilities from three layers, one point each, in CRS_M.

    Priority: OSM land use > OSM building > Overture place; the same category within
    DEDUP_DISTANCE_M is counted once. Names are kept only for OSM features (public
    institutions); Overture places are mostly businesses and private practices, so
    their names are dropped.

    SR: Osetljivi objekti iz tri sloja, po jedna tačka, u CRS_M. Prioritet: OSM namena
    zemljišta > OSM zgrada > Overture mesto; ista kategorija na manje od DEDUP_DISTANCE_M
    broji se jednom. Nazivi se čuvaju samo za OSM objekte (javne ustanove); Overture
    mesta su uglavnom firme i privatne ordinacije, pa se njihovi nazivi izostavljaju.
    """
    pts = []
    for cat, lu_cls, b_cls, p_cls in FACILITY_RULES:
        for layer, col, vals, rank in (("land_use", "class", lu_cls, 0),
                                       ("buildings", "class", b_cls, 1),
                                       ("places", "basic_category", p_cls, 2)):
            g = ov[layer]
            for _, r in g[g[col].isin(vals)].iterrows():
                pts.append({"category": cat,
                            "name": r["name"] if layer != "places" else None,
                            "layer": layer, "rank": rank,
                            "geometry": r.geometry.representative_point()})
    f = gpd.GeoDataFrame(pts, crs="EPSG:4326").to_crs(CRS_M)
    f = f.sort_values("rank", kind="stable").reset_index(drop=True)
    keep = []
    for _, r in f.iterrows():
        if not any(k["category"] == r["category"]
                   and k.geometry.distance(r.geometry) < DEDUP_DISTANCE_M for k in keep):
            keep.append(r)
    return gpd.GeoDataFrame(keep, crs=CRS_M).drop(columns="rank").reset_index(drop=True)


# --------------------------------------------------------------------------- rasters
def _masked(src, geom):
    """Valid pixel values inside geom. / Važeće vrednosti piksela unutar geom."""
    arr, _ = rio_mask(src, [geom], crop=True, filled=True, nodata=np.nan)
    return arr[np.isfinite(arr)]


def raster_sum(url: str, zones: gpd.GeoDataFrame) -> list[float]:
    """Sum of pixels whose centre falls in each zone.

    SR: Zbir piksela čiji centar pada u svaku zonu.
    """
    with rasterio.open(url) as src:
        geoms = zones.to_crs(src.crs).geometry
        return [0.0 if g.is_empty else float(_masked(src, g).sum()) for g in geoms]


def raster_min_mean_max(url: str, zones: gpd.GeoDataFrame) -> list[tuple[float, float, float]]:
    """Minimum, mean and maximum pixel value per zone (NaN for an empty zone).

    SR: Najmanja, srednja i najveća vrednost piksela po zoni (NaN za praznu zonu).
    """
    with rasterio.open(url) as src:
        out = []
        for g in zones.to_crs(src.crs).geometry:
            a = _masked(src, g)
            out.append((float(a.min()), float(a.mean()), float(a.max())) if a.size
                       else (np.nan, np.nan, np.nan))
        return out


# -------------------------------------------------------------------------- exposure
def exposure_table(z: Zones, buildings: gpd.GeoDataFrame, facilities: gpd.GeoDataFrame,
                   ghsl_path: str | None = None) -> pd.DataFrame:
    """Per-zone counts of buildings and facilities, modelled population and terrain height.

    SR: Po zonama: broj zgrada i objekata, modelovano stanovništvo i visina terena.
    """
    zones = z.gdf
    b = buildings.to_crs(CRS_M)
    b = b.assign(footprint_m2=b.area, residential=b["class"].isin(RESIDENTIAL_CLASSES),
                 geometry=b.representative_point())
    j = gpd.sjoin(b, zones[["zone", "geometry"]], predicate="within")
    agg = j.groupby("zone").agg(buildings=("id", "size"),
                                buildings_tagged_residential=("residential", "sum"),
                                building_footprint_ha=("footprint_m2", lambda s: s.sum() / 1e4))
    fj = gpd.sjoin(facilities, zones[["zone", "geometry"]], predicate="within")
    fac = (fj.groupby(["zone", "category"]).size().unstack(fill_value=0)
           .reindex(columns=FACILITY_CATEGORIES, fill_value=0).add_prefix("facilities_"))

    t = zones[["zone", "to_m", "kind"]].copy()
    t["area_km2"] = zones.area / 1e6
    t = t.join(agg, on="zone").join(fac, on="zone")
    count_cols = ["buildings", "buildings_tagged_residential"] + list(fac.columns)
    t[count_cols] = t[count_cols].fillna(0).astype(int)
    t["building_footprint_ha"] = t["building_footprint_ha"].fillna(0.0)
    for col, (layer, short) in HRSL_LAYERS.items():
        t[col] = np.round(raster_sum(HRSL_URL.format(layer=layer, short=short), zones), -1)
    if ghsl_path:
        t["population_ghsl"] = np.round(raster_sum(ghsl_path, zones), -1)
    elev = raster_min_mean_max(DEM_URL, zones)
    t["elev_min_m"], t["elev_mean_m"], t["elev_max_m"] = zip(*elev)
    t.insert(0, "reference", z.reference)
    return t


def iatg_illustration(z: Zones, buildings: gpd.GeoDataFrame, site: shapely.Geometry,
                      neq_kg=IATG_EXAMPLE_NEQ_KG) -> pd.DataFrame:
    """ILLUSTRATION: buildings outside the complex within IBD = 22.2 * Q^(1/3) of the
    reference for example quantities. Not information about actual quantities.

    SR: ILUSTRACIJA: zgrade van kompleksa na rastojanju manjem od IBD = 22,2 * Q^(1/3)
    od reference, za primere količina. Nije podatak o stvarnim količinama.
    """
    pts = buildings.to_crs(CRS_M).representative_point()
    pts = pts[~pts.within(site)]
    rows = []
    for q in neq_kg:
        d = IATG_IBD_K * q ** (1 / 3)
        rows.append({"example_neq_t": q / 1000, "ibd_m": round(d),
                     "buildings_outside_site_within_ibd": int(pts.within(z.geom.buffer(d)).sum())})
    return pd.DataFrame(rows)


def nearest_distances(site: shapely.Geometry, buildings: gpd.GeoDataFrame,
                      facilities: gpd.GeoDataFrame) -> pd.DataFrame:
    """Distance from the boundary of the complex to the nearest building and to the
    nearest facility of each category.

    SR: Rastojanje od granice kompleksa do najbliže zgrade i najbližeg objekta svake kategorije.
    """
    b = buildings.to_crs(CRS_M)
    b = b[~b.representative_point().within(site)]
    res = b[b["class"].isin(RESIDENTIAL_CLASSES)]
    rows = [{"feature": "nearest building outside the complex", "category": "building",
             "name": None, "distance_m": round(b.distance(site).min())}]
    if len(res):
        rows.append({"feature": "nearest building tagged residential in OSM",
                     "category": "building", "name": None,
                     "distance_m": round(res.distance(site).min())})
    for cat, g in facilities.groupby("category"):
        d = g.distance(site)
        i = d.idxmin()
        rows.append({"feature": f"nearest {cat}", "category": cat, "name": g.loc[i, "name"],
                     "distance_m": round(d.min())})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------- run
def run(out_dir: Path | None = None, ghsl_path: str | None = None) -> dict:
    """Run the full exposure analysis, write outputs and return intermediate results for maps.

    SR: Pokreće celu analizu izloženosti, upisuje izlaze i vraća međurezultate za karte.
    """
    root = repo_root()
    out_dir = Path(out_dir or root / "outputs")
    out_dir.mkdir(parents=True, exist_ok=True)
    ov = load_overture(root / "data/overture")
    det = firms_detections(root)
    center = gpd.GeoSeries([firms_center(det)], crs="EPSG:4326").to_crs(CRS_M).iloc[0]
    site = site_polygon(ov["land_use"])
    facilities = sensitive_facilities(ov)
    zones_site = make_zones(site, "site boundary (OSM)")
    zones_fire = make_zones(center, "fire location (FIRMS)")

    table = pd.concat([exposure_table(zones_site, ov["buildings"], facilities, ghsl_path),
                       exposure_table(zones_fire, ov["buildings"], facilities, ghsl_path)],
                      ignore_index=True)
    iatg = iatg_illustration(zones_fire, ov["buildings"], site)
    nearest = nearest_distances(site, ov["buildings"], facilities)

    # Write tables and GeoJSON layers. / Upis tabela i GeoJSON slojeva.
    table.round(3).to_csv(out_dir / "baric_exposure_zones.csv", index=False)
    iatg.to_csv(out_dir / "baric_exposure_iatg_illustration.csv", index=False)
    nearest.to_csv(out_dir / "baric_exposure_nearest.csv", index=False)
    fac = facilities.assign(distance_to_site_m=facilities.distance(site).round())
    fac.to_crs("EPSG:4326").to_file(out_dir / "baric_exposure_facilities.geojson", driver="GeoJSON")
    zl = pd.concat([zones_site.gdf.assign(reference=zones_site.reference),
                    zones_fire.gdf.assign(reference=zones_fire.reference)], ignore_index=True)
    gpd.GeoDataFrame(zl, crs=CRS_M).to_crs("EPSG:4326").to_file(
        out_dir / "baric_exposure_zones.geojson", driver="GeoJSON")
    gpd.GeoDataFrame({"name": ["Prva Iskra complex (OSM land use)"]}, geometry=[site],
                     crs=CRS_M).to_crs("EPSG:4326").to_file(
        out_dir / "baric_exposure_site.geojson", driver="GeoJSON")

    return dict(ov=ov, det=det, center=center, site=site, facilities=facilities,
                zones_site=zones_site, zones_fire=zones_fire, table=table, iatg=iatg,
                nearest=nearest, out_dir=out_dir)


if __name__ == "__main__":
    # CLI: python -m baric.exposure [outputs/] / Komandna linija
    r = run(sys.argv[1] if len(sys.argv) > 1 else None)
    pd.set_option("display.width", 250, "display.max_columns", 40)
    print(r["table"].to_string())
    print(r["nearest"].to_string())
    print(r["iatg"].to_string())

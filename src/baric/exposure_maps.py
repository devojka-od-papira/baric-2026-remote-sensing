"""Exposure figures: static map (PNG), population per ring (PNG), interactive map (HTML).

    python -m baric.exposure_maps [outputs/]

Outputs: outputs/baric_exposure_map.png, outputs/baric_exposure_population.png,
outputs/baric_exposure_map.html.

SR: Slike izloženosti: statička karta (PNG), stanovništvo po prstenovima (PNG) i
interaktivna karta (HTML). Izlaz: outputs/baric_exposure_map.png,
outputs/baric_exposure_population.png, outputs/baric_exposure_map.html.
"""

from __future__ import annotations

import sys
from html import escape
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import LightSource
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT

from .exposure import CRS_M, DEM_URL, HRSL_URL, RINGS_M, run

# Map styling. / Stil karata.
RING_COLORS = {500: "#0f4a96", 1000: "#2370cd", 2000: "#6aabf1"}
SITE_COLOR = "#dc3c3d"
TEXT = "#191919"
TEXT2 = "#666666"
FACILITY_STYLE = {  # category -> (marker, colour, legend label) / kategorija -> (oznaka, boja, legenda)
    "school": ("s", "#191919", "school"),
    "kindergarten": ("D", "#191919", "kindergarten"),
    "healthcare": ("P", "#191919", "healthcare"),
    "place_of_worship": ("^", "#666666", "place of worship"),
    "post_public_service": ("o", "#666666", "post office / public service"),
}
LABEL_OFFSET = {"school": (8, 6), "kindergarten": (-8, -18)}  # points, avoids overlap / pomak natpisa da se ne preklapaju
# Source and disclaimer note printed on every figure. / Napomena o izvorima i ograničenjima na svakoj slici.
SOURCE_NOTE = (
    "Sources: buildings and land use © OpenStreetMap contributors (ODbL) and Microsoft ML "
    "Buildings via Overture Maps 2026-11-18; population: Meta/CIESIN HRSL v1.5 (CC BY 4.0, "
    "2020 estimate);\nterrain: Copernicus DEM GLO-30 © DLR/Airbus, ESA; fire: NASA FIRMS VIIRS "
    "NOAA-21, 12 Dec 2026 10:34 UTC. Figures show exposure, not estimates of casualties or damage."
)


def _name(feature, default: str) -> str:
    """Facility name, or default when the name is missing (None or NaN).

    SR: Naziv objekta, ili default kada naziv nedostaje (None ili NaN).
    """
    n = feature["name"]
    return n if isinstance(n, str) and n else default


def _label(r: int) -> str:
    """Distance label: 500 m, 1 km, 2 km. / Natpis rastojanja: 500 m, 1 km, 2 km."""
    return f"{r} m" if r < 1000 else f"{r // 1000} km"


def _read_warped(url: str, bounds_m, res: float) -> np.ndarray:
    """Raster resampled onto a CRS_M grid covering bounds_m at resolution res (m).

    SR: Raster prebačen na CRS_M mrežu koja pokriva bounds_m, sa rezolucijom res (m).
    """
    w = int((bounds_m[2] - bounds_m[0]) / res)
    h = int((bounds_m[3] - bounds_m[1]) / res)
    tr = from_origin(bounds_m[0], bounds_m[3], res, res)
    with rasterio.open(url) as src, WarpedVRT(src, crs=CRS_M, transform=tr, width=w, height=h,
                                              resampling=Resampling.bilinear,
                                              src_nodata=src.nodata, nodata=np.nan) as vrt:
        return vrt.read(1).astype(float)


def static_map(r: dict, path: Path, pad: float = 2600) -> None:
    """Static map: hillshade, HRSL population, buildings, site, zone rings, FIRMS and facilities.

    SR: Statička karta: senčeni reljef, HRSL stanovništvo, zgrade, kompleks, prstenovi zona,
    FIRMS detekcije i osetljivi objekti.
    """
    site = r["site"]
    x0, y0, x1, y1 = site.bounds
    b = (x0 - pad, y0 - pad, x1 + pad, y1 + pad)
    ext = (b[0], b[2], b[1], b[3])

    dem = _read_warped(DEM_URL, b, 15)
    pop = _read_warped(HRSL_URL.format(layer="hrsl_general", short="general"), b, 30)

    fig, ax = plt.subplots(figsize=(11, 10.5), dpi=150)
    hs = LightSource(azdeg=315, altdeg=40).hillshade(
        np.nan_to_num(dem, nan=np.nanmean(dem)), vert_exag=3, dx=15, dy=15)
    ax.imshow(hs, cmap="Greys_r", extent=ext, alpha=0.35, vmin=0, vmax=1)
    populated = np.nan_to_num(pop) > 0
    pim = ax.imshow(np.ma.masked_where(~populated, pop), cmap="Oranges", extent=ext,
                    alpha=0.75, vmin=0, vmax=np.nanpercentile(pop[populated], 98))

    # Buildings, site and zone rings with distance labels. / Zgrade, kompleks i prstenovi sa natpisima.
    r["ov"]["buildings"].to_crs(CRS_M).plot(ax=ax, color="#383838", linewidth=0, zorder=3)
    gpd.GeoSeries([site], crs=CRS_M).plot(ax=ax, facecolor=SITE_COLOR, alpha=0.18,
                                          edgecolor=SITE_COLOR, linewidth=1.5, zorder=4)
    for rad in RINGS_M:
        g = site.buffer(rad, quad_segs=64)
        gpd.GeoSeries([g.boundary], crs=CRS_M).plot(ax=ax, color=RING_COLORS[rad],
                                                    linewidth=2, zorder=5)
        ring = g.exterior if g.geom_type == "Polygon" else max(g.geoms, key=lambda p: p.area).exterior
        top = max(ring.coords, key=lambda c: c[1])
        ax.annotate(_label(rad), top, xytext=(0, 4), textcoords="offset points", ha="center",
                    fontsize=10, color=TEXT, weight="bold", zorder=7,
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.8))

    # FIRMS detections and facilities; schools and kindergartens labelled with distance.
    # SR: FIRMS detekcije i objekti; škole i vrtići označeni sa rastojanjem.
    det = r["det"].to_crs(CRS_M)
    ax.scatter(det.geometry.x, det.geometry.y, s=220, marker="*", color=SITE_COLOR,
               edgecolor="white", linewidth=1, zorder=8)

    fac = r["facilities"]
    fac = fac[fac.within(site.buffer(RINGS_M[-1] + 300))]
    for cat, (m, c, _) in FACILITY_STYLE.items():
        g = fac[fac.category == cat]
        ax.scatter(g.geometry.x, g.geometry.y, marker=m, s=60, color=c, edgecolor="white",
                   linewidth=1.2, zorder=9)
    for _, f in fac[fac.category.isin(["school", "kindergarten"])].iterrows():
        d = f.geometry.distance(site)
        if d <= RINGS_M[-1]:
            ax.annotate(f"{_name(f, FACILITY_STYLE[f.category][2])}\n{d:.0f} m from site boundary",
                        (f.geometry.x, f.geometry.y), xytext=LABEL_OFFSET[f.category],
                        textcoords="offset points", fontsize=8.5, color=TEXT, zorder=10,
                        ha="left" if LABEL_OFFSET[f.category][0] > 0 else "right",
                        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#cccccc",
                                  alpha=0.9))

    ax.set_xlim(b[0], b[2])
    ax.set_ylim(b[1], b[3])
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlabel("")
    ax.set_ylabel("")
    for s in ax.spines.values():
        s.set_color("#cccccc")
    sx, sy = b[0] + 300, b[1] + 300  # 1 km scale bar / razmernik od 1 km
    ax.plot([sx, sx + 1000], [sy, sy], color=TEXT, lw=3, solid_capstyle="butt")
    ax.text(sx + 500, sy + 80, "1 km", ha="center", fontsize=9, color=TEXT)

    # Legend, colour bar, title and source note. / Legenda, skala boja, naslov i izvori.
    handles = [
        Patch(facecolor=SITE_COLOR, alpha=0.3, edgecolor=SITE_COLOR,
              label="Prva Iskra complex (OSM land use)"),
        Line2D([], [], marker="*", ls="", color=SITE_COLOR, markersize=12,
               markeredgecolor="white", label="FIRMS VIIRS fire detections"),
        *[Line2D([], [], color=RING_COLORS[k], lw=2, label=f"{_label(k)} from site boundary")
          for k in RINGS_M],
        Patch(facecolor="#383838", label="buildings (OSM + Microsoft)"),
        *[Line2D([], [], marker=m, ls="", color=c, markeredgecolor="white", markersize=8,
                 label=lbl) for m, c, lbl in FACILITY_STYLE.values()],
    ]
    ax.legend(handles=handles, loc="upper left", fontsize=8.5, framealpha=0.92,
              edgecolor="#cccccc")
    cb = fig.colorbar(pim, ax=ax, fraction=0.03, pad=0.01, shrink=0.5)
    cb.set_label("modelled residents per ~30 m pixel (HRSL)", fontsize=8.5, color=TEXT2)
    cb.ax.tick_params(labelsize=8)
    ax.set_title("Barič, 12 Dec 2026: residents and facilities within 500 m, 1 km and 2 km",
                 fontsize=14, loc="left", color=TEXT, pad=10)
    ax.annotate(SOURCE_NOTE, (0, 0), xycoords="axes fraction", xytext=(0, -6),
                textcoords="offset points", fontsize=6.8, color=TEXT2, va="top")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def population_chart(table, path: Path) -> None:
    """Modelled residents per ring around the site boundary (single series).

    SR: Modelovani broj stanovnika po prstenu oko granice kompleksa (jedna serija).
    """
    t = table[table.reference.str.startswith("site") & (table.kind == "ring")]
    fig, ax = plt.subplots(figsize=(7, 3.4), dpi=150)
    y = np.arange(len(t))[::-1]
    ax.barh(y, t.population_hrsl, color=[RING_COLORS[d] for d in t.to_m], height=0.55)
    for yi, v, nb in zip(y, t.population_hrsl, t.buildings):
        ax.text(v + 60, yi, f"≈ {v:,.0f} residents · {nb:,} buildings", va="center",
                fontsize=9, color=TEXT)
    ax.set_yticks(y, t.zone + " from boundary")
    ax.set_xlim(0, t.population_hrsl.max() * 1.6)
    ax.xaxis.set_visible(False)
    for s in ("top", "right", "bottom"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#cccccc")
    ax.tick_params(axis="y", colors=TEXT, length=0)
    ax.set_title("Modelled residents per zone (exposure, not casualties)", loc="left",
                 fontsize=11, color=TEXT)
    fig.text(0.01, 0.01, "Source: Meta/CIESIN HRSL v1.5 (2020 estimate, CC BY 4.0); buildings: "
             "OSM + Microsoft via Overture Maps. Rounded to 10.", fontsize=6.5, color=TEXT2)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def interactive_map(r: dict, path: Path) -> None:
    """Folium map with both zone sets, the site, FIRMS detections and facilities as toggleable layers.

    SR: Folium karta sa oba skupa zona, kompleksom, FIRMS detekcijama i objektima kao slojevima.
    """
    import folium

    site = gpd.GeoSeries([r["site"]], crs=CRS_M).to_crs("EPSG:4326")
    c = site.iloc[0].centroid
    m = folium.Map(location=[c.y, c.x], zoom_start=14, tiles="OpenStreetMap",
                   control_scale=True)
    tab = r["table"].set_index(["reference", "zone"])
    for label, zs, dash in (("from site boundary", r["zones_site"], None),
                            ("from fire location (FIRMS)", r["zones_fire"], "6 6")):
        fg = folium.FeatureGroup(name=f"Zones {label}", show=dash is None)
        for rad in RINGS_M:
            g = gpd.GeoSeries([zs.geom.buffer(rad, quad_segs=64)], crs=CRS_M) \
                .to_crs("EPSG:4326").iloc[0]
            row = tab.loc[(zs.reference, f"0-{rad} m total")]
            tip = (f"<b>within {_label(rad)} {label}</b><br>"
                   f"≈ {row.population_hrsl:,.0f} residents (HRSL)<br>{row.buildings:,} buildings")
            folium.GeoJson(g.__geo_interface__, tooltip=tip,
                           style_function=lambda _, col=RING_COLORS[rad], d=dash: {
                               "color": col, "weight": 2, "fill": False, "dashArray": d}
                           ).add_to(fg)
        fg.add_to(m)
    folium.GeoJson(site.iloc[0].__geo_interface__, name="Prva Iskra complex (OSM)",
                   style_function=lambda _: {"color": SITE_COLOR, "fillColor": SITE_COLOR,
                                             "fillOpacity": 0.2, "weight": 2}).add_to(m)
    fg = folium.FeatureGroup(name="FIRMS detections")
    for _, d in r["det"].iterrows():
        folium.CircleMarker([d.latitude, d.longitude], radius=7, color="white",
                            fill_color=SITE_COLOR, fill_opacity=1,
                            tooltip=escape(f"{d.satellite} {d.acq_date} {int(d.acq_time):04d} UTC, "
                                           f"FRP {d.frp} MW, {d.confidence}")).add_to(fg)
    fg.add_to(m)
    fg = folium.FeatureGroup(name="Sensitive facilities")
    fac = r["facilities"].assign(d=lambda f: f.distance(r["site"]))
    for _, f in fac.to_crs("EPSG:4326").iterrows():
        folium.CircleMarker([f.geometry.y, f.geometry.x], radius=5, color="#191919",
                            fill_color="#ffffff", fill_opacity=1, weight=2,
                            tooltip=f"{escape(FACILITY_STYLE[f.category][2])}: {escape(_name(f, 'unnamed'))}"
                                    f"<br>{f.d:.0f} m from site boundary").add_to(fg)
    fg.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    m.get_root().html.add_child(folium.Element(
        "<div style='position:fixed;bottom:8px;left:8px;z-index:9999;background:white;"
        "padding:6px 8px;font:11px sans-serif;max-width:520px;border:1px solid #ccc'>"
        + SOURCE_NOTE.replace("\n", " ") + "</div>"))
    m.save(str(path))


def make_all(r: dict) -> None:
    """Write all three figures to r["out_dir"]. / Upisuje sve tri slike u r["out_dir"]."""
    out = r["out_dir"]
    static_map(r, out / "baric_exposure_map.png")
    population_chart(r["table"], out / "baric_exposure_population.png")
    interactive_map(r, out / "baric_exposure_map.html")


if __name__ == "__main__":
    # CLI: python -m baric.exposure_maps [outputs/] / Komandna linija
    make_all(run(sys.argv[1] if len(sys.argv) > 1 else None))

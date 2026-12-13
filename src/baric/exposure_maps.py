"""Mape i grafikon izloženosti (statička PNG mapa, interaktivna HTML mapa)."""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import LightSource
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT

from .exposure import CRS_M, DEM_URL, HRSL_LAYERS, HRSL_URL, RINGS_M

RING_COLORS = {500: "#0f4a96", 1000: "#2370cd", 2000: "#6aabf1"}
SITE_COLOR = "#dc3c3d"
TEXT = "#191919"
TEXT2 = "#666666"
FAC_STYLE = {
    "škola": ("s", "#191919"),
    "vrtić": ("D", "#191919"),
    "zdravstvo": ("P", "#191919"),
    "verski objekat": ("^", "#666666"),
    "pošta i javne službe": ("o", "#666666"),
}
SOURCE_NOTE = (
    "Izvori: zgrade i namena © OpenStreetMap saradnici (ODbL) i Microsoft ML Buildings, preko "
    "Overture Maps 2026-11-18; stanovništvo: Meta/CIESIN HRSL v1.5 (CC BY 4.0, procena 2020);\n"
    "reljef: Copernicus DEM GLO-30 © DLR/Airbus, ESA; požar: NASA FIRMS VIIRS NOAA-21, "
    "12.12.2026. 10:34 UTC. Brojke prikazuju izloženost, ne procenu žrtava ni štete."
)


def _read_warped(url, bounds_m, res=10.0):
    w = int((bounds_m[2] - bounds_m[0]) / res)
    h = int((bounds_m[3] - bounds_m[1]) / res)
    from rasterio.transform import from_origin
    tr = from_origin(bounds_m[0], bounds_m[3], res, res)
    with rasterio.open(url) as src, WarpedVRT(src, crs=CRS_M, transform=tr, width=w, height=h,
                                              resampling=Resampling.bilinear,
                                              src_nodata=src.nodata, nodata=np.nan) as vrt:
        a = vrt.read(1).astype(float)
    return a


def static_map(r: dict, path: Path, pad=2600):
    site, zs = r["site"], r["zones_site"]
    x0, y0, x1, y1 = site.bounds
    b = (x0 - pad, y0 - pad, x1 + pad, y1 + pad)
    ext = (b[0], b[2], b[1], b[3])

    dem = _read_warped(DEM_URL, b, 15)
    pop = _read_warped(HRSL_URL.format(layer="hrsl_general", short="general"), b, 30)

    fig, ax = plt.subplots(figsize=(11, 10.5), dpi=150)
    hs = LightSource(azdeg=315, altdeg=40).hillshade(np.nan_to_num(dem, nan=np.nanmean(dem)),
                                                     vert_exag=3, dx=15, dy=15)
    ax.imshow(hs, cmap="Greys_r", extent=ext, alpha=0.35, vmin=0, vmax=1)
    popm = np.ma.masked_where(~(pop > 0), pop)
    pim = ax.imshow(popm, cmap="Oranges", extent=ext, alpha=0.75, vmin=0,
                    vmax=np.nanpercentile(pop[pop > 0], 98))

    z = r["ov"]["zgrade"].to_crs(CRS_M)
    z.plot(ax=ax, color="#383838", linewidth=0, zorder=3)
    gpd.GeoSeries([site], crs=CRS_M).plot(ax=ax, facecolor=SITE_COLOR, alpha=0.18,
                                          edgecolor=SITE_COLOR, linewidth=1.5, zorder=4)
    for rad in RINGS_M:
        g = site.buffer(rad, quad_segs=64)
        gpd.GeoSeries([g.boundary], crs=CRS_M).plot(ax=ax, color=RING_COLORS[rad],
                                                    linewidth=2, zorder=5)
        top = max(g.exterior.coords, key=lambda c: c[1]) if g.geom_type == "Polygon" else None
        if top:
            ax.annotate(f"{rad if rad < 1000 else rad // 1000} {'m' if rad < 1000 else 'km'}",
                        top, xytext=(0, 4), textcoords="offset points", ha="center",
                        fontsize=10, color=TEXT, weight="bold", zorder=7,
                        bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.8))

    det = r["det"].to_crs(CRS_M)
    ax.scatter(det.geometry.x, det.geometry.y, s=220, marker="*", color=SITE_COLOR,
               edgecolor="white", linewidth=1, zorder=8)

    obj = r["objekti"]
    obj = obj[obj.within(site.buffer(RINGS_M[-1] + 300))]
    for kat, (m, c) in FAC_STYLE.items():
        g = obj[obj.kategorija == kat]
        ax.scatter(g.geometry.x, g.geometry.y, marker=m, s=60, color=c, edgecolor="white",
                   linewidth=1.2, zorder=9)
    for kat in ("škola", "vrtić"):
        g = obj[obj.kategorija == kat]
        for _, o in g.iterrows():
            d = o.geometry.distance(site)
            if d <= RINGS_M[-1]:
                ax.annotate(f"{o.ime}\n{d:.0f} m od granice", (o.geometry.x, o.geometry.y),
                            xytext=(8, -14), textcoords="offset points", fontsize=8.5,
                            color=TEXT, zorder=10,
                            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#cccccc",
                                      alpha=0.9))

    ax.set_xlim(b[0], b[2]); ax.set_ylim(b[1], b[3])
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_xlabel(""); ax.set_ylabel("")
    for s in ax.spines.values():
        s.set_color("#cccccc")
    # razmernik 1 km
    sx, sy = b[0] + 300, b[1] + 300
    ax.plot([sx, sx + 1000], [sy, sy], color=TEXT, lw=3, solid_capstyle="butt")
    ax.text(sx + 500, sy + 80, "1 km", ha="center", fontsize=9, color=TEXT)

    handles = [
        Patch(facecolor=SITE_COLOR, alpha=0.3, edgecolor=SITE_COLOR,
              label="kompleks „Prva iskra“ (OSM)"),
        Line2D([], [], marker="*", ls="", color=SITE_COLOR, markersize=12,
               markeredgecolor="white", label="FIRMS VIIRS detekcije požara"),
        *[Line2D([], [], color=RING_COLORS[k], lw=2,
                 label=f"{k} m od granice kompleksa") for k in RINGS_M],
        Patch(facecolor="#383838", label="zgrade (OSM + Microsoft)"),
        *[Line2D([], [], marker=m, ls="", color=c, markeredgecolor="white", markersize=8,
                 label=k) for k, (m, c) in FAC_STYLE.items()],
    ]
    ax.legend(handles=handles, loc="upper left", fontsize=8.5, framealpha=0.92,
              edgecolor="#cccccc")
    cb = fig.colorbar(pim, ax=ax, fraction=0.03, pad=0.01, shrink=0.5)
    cb.set_label("procena stanovnika po pikselu ~30 m (HRSL)", fontsize=8.5, color=TEXT2)
    cb.ax.tick_params(labelsize=8)
    ax.set_title("Barič, 12. 12. 2026: ko je živeo u zonama od 500 m, 1 km i 2 km",
                 fontsize=14, loc="left", color=TEXT, pad=10)
    ax.annotate(SOURCE_NOTE, (0, 0), xycoords="axes fraction", xytext=(0, -6),
                textcoords="offset points", fontsize=6.8, color=TEXT2, va="top")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def population_chart(tab, path: Path):
    """Jedna serija: procenjeni stanovnici po prstenu oko granice kompleksa."""
    t = tab[(tab.referenca.str.startswith("granica")) & (tab.vrsta == "prsten")]
    fig, ax = plt.subplots(figsize=(7, 3.4), dpi=150)
    y = np.arange(len(t))[::-1]
    ax.barh(y, t.stanovnici_HRSL, color=[RING_COLORS[d] for d in t.do_m], height=0.55)
    for yi, v, zg in zip(y, t.stanovnici_HRSL, t.zgrade):
        ax.text(v + 60, yi, f"≈ {v:,.0f} stanovnika · {zg:,} zgrada".replace(",", "."),
                va="center", fontsize=9, color=TEXT)
    ax.set_yticks(y, t.zona + " od granice")
    ax.set_xlim(0, t.stanovnici_HRSL.max() * 1.6)
    ax.xaxis.set_visible(False)
    for s in ("top", "right", "bottom"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#cccccc")
    ax.tick_params(axis="y", colors=TEXT, length=0)
    ax.set_title("Procenjeni stanovnici po zoni (izloženost, ne žrtve)", loc="left",
                 fontsize=11, color=TEXT)
    fig.text(0.01, 0.01, "Izvor: Meta/CIESIN HRSL v1.5 (procena 2020, CC BY 4.0); zgrade: OSM + "
             "Microsoft preko Overture Maps. Brojke zaokružene na 10.",
             fontsize=6.5, color=TEXT2)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def interactive_map(r: dict, path: Path):
    import folium

    site = gpd.GeoSeries([r["site"]], crs=CRS_M).to_crs("EPSG:4326")
    c = site.iloc[0].centroid
    m = folium.Map(location=[c.y, c.x], zoom_start=14, tiles="OpenStreetMap",
                   control_scale=True)
    tab = r["tabela"].set_index(["referenca", "zona"])
    for name, zs, dash in (("od granice kompleksa", r["zones_site"], None),
                           ("od tačke požara (FIRMS)", r["zones_pt"], "6 6")):
        fg = folium.FeatureGroup(name=f"Zone {name}", show=dash is None)
        for rad in RINGS_M:
            g = gpd.GeoSeries([zs.ref_geom.buffer(rad, quad_segs=64)], crs=CRS_M) \
                .to_crs("EPSG:4326").iloc[0]
            row = tab.loc[(zs.ref_name, f"ukupno do {rad} m")]
            tip = (f"<b>do {rad} m {name}</b><br>≈ {row.stanovnici_HRSL:,.0f} stanovnika (HRSL)"
                   f"<br>{row.zgrade:,} zgrada").replace(",", ".")
            folium.GeoJson(g.__geo_interface__, tooltip=tip,
                           style_function=lambda _, col=RING_COLORS[rad], d=dash: {
                               "color": col, "weight": 2, "fill": False, "dashArray": d}
                           ).add_to(fg)
        fg.add_to(m)
    folium.GeoJson(site.iloc[0].__geo_interface__, name="Kompleks „Prva iskra“ (OSM)",
                   style_function=lambda _: {"color": SITE_COLOR, "fillColor": SITE_COLOR,
                                             "fillOpacity": 0.2, "weight": 2}).add_to(m)
    fg = folium.FeatureGroup(name="FIRMS detekcije")
    for _, d in r["det"].iterrows():
        folium.CircleMarker([d.latitude, d.longitude], radius=7, color="white",
                            fill_color=SITE_COLOR, fill_opacity=1,
                            tooltip=f"{d.satellite} {d.acq_date} {d.acq_time:04d} UTC, "
                                    f"FRP {d.frp} MW, {d.confidence}").add_to(fg)
    fg.add_to(m)
    fg = folium.FeatureGroup(name="Osetljivi objekti")
    obj = r["objekti"].copy()
    obj["d"] = obj.distance(r["site"])
    for _, o in obj.to_crs("EPSG:4326").iterrows():
        folium.CircleMarker([o.geometry.y, o.geometry.x], radius=5, color="#191919",
                            fill_color="#ffffff", fill_opacity=1, weight=2,
                            tooltip=f"{o.kategorija}: {o.ime or 'bez imena'}<br>"
                                    f"{o.d:.0f} m od granice kompleksa").add_to(fg)
    fg.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    m.get_root().html.add_child(folium.Element(
        "<div style='position:fixed;bottom:8px;left:8px;z-index:9999;background:white;"
        "padding:6px 8px;font:11px sans-serif;max-width:520px;border:1px solid #ccc'>"
        + SOURCE_NOTE.replace("\n", " ") + "</div>"))
    m.save(str(path))


def make_all(r: dict):
    out = r["out_dir"]
    static_map(r, out / "mapa_izlozenosti.png")
    population_chart(r["tabela"], out / "stanovnici_po_zonama.png")
    interactive_map(r, out / "mapa_izlozenosti.html")

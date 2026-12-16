"""Sentinel-1 coherence loss around Barič (HyP3 INSAR_GAMMA, 40 m).

For each track the pre-event pair (6 days, no change expected) is compared with
the co-event pair (6 days, spanning 12 December). Coherence loss = pre - co:
where the ground or structures changed (collapse, fire, displaced material) the
radar return decorrelates and coherence drops.

    python -m baric.coherence data/hyp3/corr outputs/

Outputs: outputs/baric_coherence.png and outputs/baric_coherence.csv (mean
coherence within 300 m of the FIRMS detection and in a 2-5 km ring), plus
docs/data/coherence_loss_desc.png/.json for the web viewer when docs/data exists.

SR: Pad koherencije Sentinel-1 oko Bariča (HyP3 INSAR_GAMMA, 40 m). Za svaku
putanju poredi se par pre događaja (6 dana, bez očekivane promene) sa parom koji
obuhvata događaj (6 dana, uključuje 12. decembar). Pad koherencije = pre - co:
tamo gde su se teren ili objekti promenili (rušenje, požar, pomeren materijal),
radarski odraz se dekoreliše i koherencija opada. Izlaz: outputs/baric_coherence.png
i outputs/baric_coherence.csv (srednja koherencija u krugu od 300 m oko FIRMS
detekcije i u prstenu 2-5 km), kao i sloj za pregledač
docs/data/coherence_loss_desc.png/.json ako folder docs/data postoji.
"""

import csv
import glob
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.windows import from_bounds

# Analysis centre: NOAA-21 VIIRS fire pixel, 12 Dec 10:34 UTC, high confidence.
# SR: Centar analize: NOAA-21 VIIRS vatreni piksel, 12. 12. u 10:34 UTC, visoka pouzdanost.
FIRMS_LAT, FIRMS_LON = 44.65481, 20.26564
HALF_M = 4000  # half-width of the 8 x 8 km subset / polovina širine isečka 8 x 8 km
# Track -> (pre-event pair, co-event pair), matched by date substrings in HyP3 file names.
# SR: Putanja -> (par pre događaja, par preko događaja), prema datumima u imenima HyP3 fajlova.
PAIRS = {
    "descending 153": ("20261201T044530_20261207T044543", "20261207T044543_20261213T044536"),
    "ascending 175": ("20261202T163238_20261208T163300", "20261208T163300_20261214T163238"),
}


def crop(path: str, x: float, y: float) -> tuple[np.ndarray, tuple]:
    """Read an 8 x 8 km window centred on (x, y) in the raster CRS; 0 becomes NaN.

    SR: Čita prozor 8 x 8 km sa centrom u (x, y) u koordinatnom sistemu rastera; 0 postaje NaN.
    """
    with rasterio.open(path) as ds:
        win = from_bounds(x - HALF_M, y - HALF_M, x + HALF_M, y + HALF_M, ds.transform)
        a = ds.read(1, window=win, boundless=True, fill_value=0).astype(np.float32)
    a[a <= 0] = np.nan  # 0 = no data or water / nema podataka ili voda
    return a, (x - HALF_M, x + HALF_M, y - HALF_M, y + HALF_M)


def masks(shape: tuple[int, int], px_m: float = 40.0):
    """Boolean masks for the 300 m circle and the 2-5 km ring around the window centre.

    SR: Logičke maske za krug od 300 m i prsten 2-5 km oko centra prozora.
    """
    yy, xx = np.indices(shape)
    cy, cx = (shape[0] - 1) / 2, (shape[1] - 1) / 2
    r = np.hypot(yy - cy, xx - cx) * px_m
    return r <= 300, (r >= 2000) & (r <= 5000)


def overlay(pre_f: str, co_f: str, x: float, y: float, png: Path) -> list[float]:
    """Write coherence loss as a transparent EPSG:4326 PNG overlay for CesiumJS.

    Returns [west, south, east, north] in degrees.

    SR: Upisuje pad koherencije kao providnu PNG sliku u EPSG:4326 za CesiumJS.
    Vraća [zapad, jug, istok, sever] u stepenima.
    """
    from rasterio.transform import from_origin
    from rasterio.warp import Resampling, calculate_default_transform, reproject

    with rasterio.open(pre_f) as ds:
        src_crs = ds.crs
    pre, _ = crop(pre_f, x, y)
    co, _ = crop(co_f, x, y)
    drop = np.nan_to_num(pre - co, nan=-9)
    src_t = from_origin(x - HALF_M, y + HALF_M, 40, 40)
    h, w = drop.shape
    dst_t, dw, dh = calculate_default_transform(src_crs, "EPSG:4326", w, h,
                                                x - HALF_M, y - HALF_M, x + HALF_M, y + HALF_M)
    dst = np.full((dh, dw), -9, np.float32)
    reproject(drop, dst, src_transform=src_t, src_crs=src_crs, dst_transform=dst_t,
              dst_crs="EPSG:4326", resampling=Resampling.nearest, src_nodata=-9, dst_nodata=-9)
    rgba = plt.get_cmap("RdBu_r")(np.clip((dst + 0.6) / 1.2, 0, 1))
    rgba[..., 3] = np.where(dst > 0.3, 0.75, 0)  # strong loss only / samo jak pad, ostalo providno
    plt.imsave(png, rgba)
    west, north = dst_t.c, dst_t.f
    return [west, north + dst_t.e * dh, west + dst_t.a * dw, north]


def main(argv: list[str] | None = None) -> None:
    """CLI: python -m baric.coherence <corr_dir> <output_dir>.

    SR: Komandna linija: python -m baric.coherence <folder_corr> <izlazni_folder>.
    """
    argv = sys.argv[1:] if argv is None else argv
    corr_dir, out = Path(argv[0]), Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(glob.glob(str(corr_dir / "*_corr.tif")))
    with rasterio.open(files[0]) as ds:
        crs = ds.crs
    x, y = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(FIRMS_LON, FIRMS_LAT)

    fig, axes = plt.subplots(len(PAIRS), 3, figsize=(13, 4.4 * len(PAIRS)), constrained_layout=True)
    rows = []
    for row, (track, (pre_key, co_key)) in enumerate(PAIRS.items()):
        pre_f = next(f for f in files if pre_key in f)
        co_f = next(f for f in files if co_key in f)
        pre, ext = crop(pre_f, x, y)
        co, _ = crop(co_f, x, y)
        drop = pre - co
        near, ring = masks(pre.shape)
        for name, a in (("pre", pre), ("co", co), ("loss", drop)):
            rows.append({"track": track, "pair": name,
                         "circle_300m": round(float(np.nanmean(a[near])), 3),
                         "ring_2_5km": round(float(np.nanmean(a[ring])), 3)})
        km = [(e - (x if i < 2 else y)) / 1000 for i, e in enumerate(ext)]
        for col, (a, title, cmap, vmin, vmax) in enumerate((
            (pre, f"{track}: pre-event ({pre_key[:8]}–{pre_key[16:24]})", "gray", 0, 1),
            (co, f"{track}: co-event ({co_key[:8]}–{co_key[16:24]})", "gray", 0, 1),
            (drop, "coherence loss (pre − co)", "RdBu_r", -0.6, 0.6),
        )):
            ax = axes[row, col]
            im = ax.imshow(a, extent=km, cmap=cmap, vmin=vmin, vmax=vmax)
            ax.plot(0, 0, "o", mfc="none", mec="orange", ms=14, mew=2)
            ax.set_title(title, fontsize=10)
            ax.set_xlabel("km east of FIRMS detection")
            if col == 0:
                ax.set_ylabel("km north")
            fig.colorbar(im, ax=ax, shrink=0.8)
    pre_f = next(f for f in files if PAIRS["descending 153"][0] in f)
    co_f = next(f for f in files if PAIRS["descending 153"][1] in f)
    docs = out.parent / "docs" / "data"
    if docs.is_dir():
        bounds = overlay(pre_f, co_f, x, y, docs / "coherence_loss_desc.png")
        (docs / "coherence_loss_desc.json").write_text(json.dumps({"bounds": bounds}))
    fig.suptitle("Barič: Sentinel-1 coherence (VV, 40 m, ASF HyP3). Circle: FIRMS detection, 12 Dec 10:34 UTC",
                 fontsize=11)
    fig.savefig(out / "baric_coherence.png", dpi=130)
    with open(out / "baric_coherence.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    print(json.dumps(rows, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

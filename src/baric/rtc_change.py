"""Sentinel-1 backscatter change around Barič (HyP3 RTC, gamma0 dB, 10 m).

For each track a pre-event scene is compared with the first post-event scene on
the same relative orbit (same viewing geometry):

    descending 153: S1D 7 Dec 04:45 UTC  ->  S1C 13 Dec 04:45 UTC
    ascending 175:  S1D 8 Dec 16:33 UTC  ->  S1C 14 Dec 16:32 UTC

Change = post - pre in dB, for VV and VH. The mean change within 300 m of the
FIRMS detection is compared with (a) the mean change in a 2-5 km ring and (b) the
spread of the same 300 m mean computed for discs placed across that ring, which
shows how unusual the site value is for this scene pair.

    python -m baric.hyp3_jobs download rtc       # clips in data/hyp3/rtc/
    python -m baric.rtc_change data/hyp3/rtc outputs/

Outputs: outputs/baric_rtc_change.png and outputs/baric_rtc_change.csv.

Limits: a backscatter change shows that the radar return changed, not why.
Moisture, rain, frost, vegetation, field work and wind on water also change it;
pre and post scenes come from two satellites (S1D, S1C) of the same
constellation; layover/shadow is not masked; 10 m pixels cannot resolve single
small structures.

SR: Promena povratnog rasejanja Sentinel-1 oko Bariča (HyP3 RTC, gamma0 dB, 10 m).
Za svaku putanju poredi se scena pre događaja sa prvom scenom posle događaja na
istoj relativnoj orbiti (ista geometrija snimanja): silazna 153, S1D 7. 12. ->
S1C 13. 12.; uzlazna 175, S1D 8. 12. -> S1C 14. 12. Promena = posle - pre u dB,
za VV i VH. Srednja promena u krugu od 300 m oko FIRMS detekcije poredi se sa
(a) srednjom promenom u prstenu 2-5 km i (b) rasponom iste srednje vrednosti
izračunate za krugove od 300 m raspoređene po tom prstenu, što pokazuje koliko je
vrednost na lokaciji neobična za ovaj par scena. Izlaz:
outputs/baric_rtc_change.png i outputs/baric_rtc_change.csv.

Ograničenja: promena povratnog rasejanja pokazuje da se radarski odraz promenio,
ne i zašto. Menjaju ga i vlaga, kiša, mraz, vegetacija, radovi na poljima i vetar
na vodi; scene pre i posle potiču sa dva satelita (S1D, S1C) iste konstelacije;
zone preklapanja i senke (layover/shadow) nisu maskirane; pikseli od 10 m ne
razdvajaju pojedinačne male objekte.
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

from baric.coherence import FIRMS_LAT, FIRMS_LON

PX_M = 10.0
HALF_M = 5500  # half-width of the 11 x 11 km window, holds the 5 km ring / polovina širine prozora 11 x 11 km, obuhvata prsten od 5 km
SITE_R_M = 300
RING_M = (2000, 5000)
# Track -> (pre-event, post-event) acquisition times, matched in HyP3 file names.
# SR: Putanja -> (pre, posle) vremena snimanja, prema imenima HyP3 fajlova.
TRACKS = {
    "descending 153": ("20261207T044543", "20261213T044536"),
    "ascending 175": ("20261208T163300", "20261214T163238"),
}
POLS = ("VV", "VH")


def read_window(path: str, x: float, y: float, half_m: float = 5000) -> np.ndarray:
    """Read a square window centred on (x, y); NoData and non-finite values become NaN.

    SR: Čita kvadratni prozor sa centrom u (x, y); NoData i nekonačne vrednosti postaju NaN.
    """
    with rasterio.open(path) as ds:
        win = from_bounds(x - half_m, y - half_m, x + half_m, y + half_m, ds.transform)
        win = win.round_offsets().round_lengths()
        nodata = ds.nodata if ds.nodata is not None else np.nan
        a = ds.read(1, window=win, boundless=True, fill_value=nodata).astype(np.float32)
        if ds.nodata is not None:
            a[a == ds.nodata] = np.nan
    a[~np.isfinite(a)] = np.nan
    return a


def disc_means(a: np.ndarray, centres: list[tuple[float, float]], r_px: float) -> np.ndarray:
    """Mean of a within a disc of radius r_px around each (row, col) centre.

    SR: Srednja vrednost niza a u krugu poluprečnika r_px oko svakog centra (red, kolona).
    """
    yy, xx = np.indices(a.shape)
    out = []
    for cy, cx in centres:
        v = a[np.hypot(yy - cy, xx - cx) <= r_px]
        v = v[np.isfinite(v)]
        out.append(v.mean() if v.size else np.nan)  # NaN if the disc has no data / nema podataka
    return np.array(out)


def ring_disc_centres(shape: tuple[int, int], step_m: float = 600) -> list[tuple[float, float]]:
    """Centres of 300 m discs on a grid that lie fully inside the 2-5 km ring.

    SR: Centri krugova od 300 m na mreži koji su ceo unutar prstena 2-5 km.
    """
    cy, cx = (shape[0] - 1) / 2, (shape[1] - 1) / 2
    lo, hi = (RING_M[0] + SITE_R_M) / PX_M, (RING_M[1] - SITE_R_M) / PX_M
    step = step_m / PX_M
    out = []
    for dy in np.arange(-hi, hi + 1, step):
        for dx in np.arange(-hi, hi + 1, step):
            if lo <= np.hypot(dy, dx) <= hi:
                out.append((cy + dy, cx + dx))
    return out


def main(argv: list[str] | None = None) -> None:
    """CLI: python -m baric.rtc_change <rtc_dir> <output_dir>.

    SR: Komandna linija: python -m baric.rtc_change <folder_rtc> <izlazni_folder>.
    """
    argv = sys.argv[1:] if argv is None else argv
    rtc_dir, out = Path(argv[0]), Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(glob.glob(str(rtc_dir / "*_V[VH].tif")))
    if not files:
        sys.exit(f"No *_VV.tif / *_VH.tif in {rtc_dir}; run: python -m baric.hyp3_jobs download rtc")

    def find(stamp: str, pol: str) -> str:
        hits = [f for f in files if stamp in f and f.endswith(f"_{pol}.tif")]
        if not hits:
            sys.exit(f"Missing {pol} for {stamp} in {rtc_dir} / Nedostaje {pol} za {stamp}")
        if len(hits) > 1:  # clips from more than one job / isečci iz više poslova
            sys.exit(f"More than one product for {stamp} {pol}; keep one / Više proizvoda za "
                     f"{stamp} {pol}; zadrži jedan: " + ", ".join(Path(h).name for h in hits))
        return hits[0]

    rows = []
    fig, axes = plt.subplots(len(TRACKS), 4, figsize=(17, 4.4 * len(TRACKS)), constrained_layout=True)
    for r, (track, (pre_t, post_t)) in enumerate(TRACKS.items()):
        changes = {}
        for pol in POLS:
            pre_f, post_f = find(pre_t, pol), find(post_t, pol)
            with rasterio.open(pre_f) as a, rasterio.open(post_f) as b:
                # Windows are read by map coordinates, so only CRS and pixel size must match.
                # SR: Prozori se čitaju po koordinatama, pa moraju da se slažu samo CRS i veličina piksela.
                # ... and the origins must differ by whole pixels, or pixels would not line up.
                # SR: ... a ishodišta moraju da se razlikuju za cele piksele, inače se pikseli ne poklapaju.
                shift = ((b.transform.c - a.transform.c) / a.res[0], (b.transform.f - a.transform.f) / a.res[1])
                if a.crs != b.crs or a.res != b.res or any(abs(v - round(v)) > 1e-6 for v in shift):
                    sys.exit(f"{track} {pol}: pre and post grids do not line up / "
                             "mreže pre i posle se ne poklapaju")
                crs = a.crs
            x, y = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(FIRMS_LON, FIRMS_LAT)
            pre = read_window(pre_f, x, y, HALF_M)
            post = read_window(post_f, x, y, HALF_M)
            d = post - pre
            changes[pol] = (pre, post, d)
            c = ((d.shape[0] - 1) / 2, (d.shape[1] - 1) / 2)
            yy, xx = np.indices(d.shape)
            rr = np.hypot(yy - c[0], xx - c[1]) * PX_M
            ring = (rr >= RING_M[0]) & (rr <= RING_M[1])
            site = disc_means(d, [c], SITE_R_M / PX_M)[0]
            ref = disc_means(d, ring_disc_centres(d.shape), SITE_R_M / PX_M)
            ref = ref[np.isfinite(ref)]
            if not np.isfinite(site) or ref.size == 0:
                sys.exit(f"{track} {pol}: no valid data at the site or in the ring / "
                         "nema validnih podataka na lokaciji ili u prstenu")
            rows.append({
                "track": track, "pol": pol, "pre": pre_t, "post": post_t,
                "pre_db_circle_300m": round(float(np.nanmean(pre[rr <= SITE_R_M])), 2),
                "post_db_circle_300m": round(float(np.nanmean(post[rr <= SITE_R_M])), 2),
                "change_db_circle_300m": round(float(site), 2),
                "change_db_ring_2_5km": round(float(np.nanmean(d[ring])), 2),
                "ring_discs_n": int(ref.size),
                "ring_discs_p5_db": round(float(np.percentile(ref, 5)), 2),
                "ring_discs_p95_db": round(float(np.percentile(ref, 95)), 2),
                "site_percentile_in_ring": round(float((ref < site).mean() * 100), 1),
            })
        km = [-HALF_M / 1000, HALF_M / 1000, -HALF_M / 1000, HALF_M / 1000]
        pre_vv, post_vv, d_vv = changes["VV"]
        panels = (
            (pre_vv, f"{track}: VV pre ({pre_t[:8]})", "gray", -20, 0),
            (post_vv, f"{track}: VV post ({post_t[:8]})", "gray", -20, 0),
            (d_vv, "VV change, post − pre (dB)", "RdBu_r", -6, 6),
            (changes["VH"][2], "VH change, post − pre (dB)", "RdBu_r", -6, 6),
        )
        for col, (a, title, cmap, vmin, vmax) in enumerate(panels):
            ax = axes[r, col]
            im = ax.imshow(a, extent=km, cmap=cmap, vmin=vmin, vmax=vmax)
            ax.add_patch(plt.Circle((0, 0), SITE_R_M / 1000, fill=False, ec="orange", lw=1.5))
            for rad in RING_M:
                ax.add_patch(plt.Circle((0, 0), rad / 1000, fill=False, ec="orange", lw=0.6, ls="--"))
            ax.set_title(title, fontsize=10)
            ax.set_xlabel("km east of FIRMS detection")
            if col == 0:
                ax.set_ylabel("km north")
            fig.colorbar(im, ax=ax, shrink=0.8)
    fig.suptitle("Barič: Sentinel-1 RTC backscatter (gamma0, 10 m, ASF HyP3). "
                 "Circle: 300 m around FIRMS detection, 12 Dec 10:34 UTC; dashed: 2–5 km ring",
                 fontsize=11)
    fig.savefig(out / "baric_rtc_change.png", dpi=130)
    with open(out / "baric_rtc_change.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    print(json.dumps(rows, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
